#!/usr/bin/env python3
"""List exactly what changed between a file and its revised copy, line by line.

    python3 changes.py --before original.md --after revised.md
    python3 changes.py --before backup_folder --after project_folder
    python3 changes.py --before original.md --after revised.md --findings findings.json

Run it after fixes are applied, so the change list in the report is the real one and not one
written from memory. Every line that is not listed is the same in both files, byte for byte.

With --findings (the JSON that audit.py printed for the original), each changed line is also
checked against the audit, one line at a time: a changed or deleted line that had no finding
on it, and any added line, is marked "no finding". Being next to a flagged line does not count.
A fix is meant to touch only what the audit flagged, so each marked line is explained or undone.

With two folders, every file in the "before" folder is compared with the file at the same
place in the "after" folder.

Exit code 0: ran, and every change is tied to a finding (or no --findings was given).
1: ran, and at least one change has no finding, or a file has no counterpart.
2: could not run; there is no result.
Python 3 standard library only. Nothing is written to disk and nothing is sent anywhere.
"""
import argparse
import difflib
import json
import os
import sys

ME = "changes.py"
EXIT_OK, EXIT_FOUND, EXIT_ERROR = 0, 1, 2


def fail(message):
    """Stop with one readable line. Exit code 2 keeps an error apart from a result."""
    print(f"{ME}: {message}", file=sys.stderr)
    sys.exit(EXIT_ERROR)


def read_lines(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        fail(f"file not found: {path}")
    except OSError as e:
        fail(f"cannot read {path}: {e.strerror}")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        fail(f"{path} is not plain text (UTF-8). Word and PDF files must be saved or pasted as text first.")
    return text.splitlines(keepends=True)


def pair_up(before, after):
    """Return ([(before_path, after_path, shown)], [paths with no counterpart])."""
    for p, name in ((before, "--before"), (after, "--after")):
        if not os.path.exists(p):
            fail(f"{name} not found: {p}")
    if os.path.isfile(before) and os.path.isfile(after):
        return [(before, after, after)], []
    if os.path.isdir(before) and os.path.isdir(after):
        pairs, missing = [], []
        for d, dirs, names in os.walk(before):
            dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in ("node_modules", "__pycache__"))
            for n in sorted(names):
                if n.startswith("."):
                    continue
                rel = os.path.relpath(os.path.join(d, n), before)
                other = os.path.join(after, rel)
                if os.path.isfile(other):
                    pairs.append((os.path.join(d, n), other, other))
                else:
                    missing.append(other)
        if not pairs and not missing:
            fail(f"no files found in {before}")
        return pairs, missing
    fail("--before and --after must be two files or two folders, not one of each")


def load_findings(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        fail(f"findings file not found: {path}")
    except IsADirectoryError:
        fail(f"{path} is a folder; --findings takes the JSON file that audit.py printed")
    except (ValueError, UnicodeDecodeError) as e:
        fail(f"findings file is not valid JSON: {path} ({e})")
    except OSError as e:
        fail(f"cannot read {path}: {e.strerror}")
    rows = data.get("findings") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        fail(f"{path} does not look like audit.py output: it needs a \"findings\" list")
    out = {}
    for k, row in enumerate(rows):
        if not isinstance(row, dict) or not isinstance(row.get("file"), str) or not isinstance(row.get("line"), int) \
                or isinstance(row.get("line"), bool):
            fail(f"finding {k + 1} in {path} needs a \"file\" (text) and a \"line\" (a whole number)")
        last = row.get("end_line", row["line"])
        if not isinstance(last, int) or isinstance(last, bool):
            fail(f"finding {k + 1} in {path} has an \"end_line\" that is not a whole number")
        if row["line"] > 0:   # line 0 is a finding about the whole file; it covers no single line
            out.setdefault(row["file"], set()).update(range(row["line"], max(row["line"], last) + 1))
    return out


def lines_for(findings, before, after, only_pair):
    """The finding lines that belong to this pair of files."""
    if findings is None:
        return None
    wanted = {os.path.abspath(before), os.path.abspath(after)}
    hit = set()
    for name, lines in findings.items():
        full = os.path.abspath(name)
        if full in wanted or any(w.endswith(os.sep + os.path.normpath(name)) for w in wanted):
            hit |= lines
    if not hit and only_pair and len(findings) == 1:
        hit = next(iter(findings.values()))   # pasted text: one file audited, one file compared
    return hit


def pair_lines(old, new):
    """Line up the lines of one changed block. Returns [(index in old or None, index in new or None)], in order.
    A line that was reworded is paired with its new wording; the rest are deletions and additions."""
    n, m = len(old), len(new)
    if n == m:
        return [(k, k) for k in range(n)]
    if n * m > 20000:   # a very large rewrite: pair in order, the remainder is added or deleted
        k = min(n, m)
        return [(i, i) for i in range(k)] + [(i, None) for i in range(k, n)] + [(None, j) for j in range(k, m)]
    score = [[0.0] * (m + 1) for _ in range(n + 1)]
    alike = [[difflib.SequenceMatcher(None, old[i], new[j], autojunk=False).ratio() for j in range(m)] for i in range(n)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best = max(score[i + 1][j], score[i][j + 1])
            if alike[i][j] >= 0.5:
                best = max(best, alike[i][j] + score[i + 1][j + 1])
            score[i][j] = best
    pairs, i, j = [], 0, 0
    while i < n and j < m:
        if alike[i][j] >= 0.5 and score[i][j] == alike[i][j] + score[i + 1][j + 1]:
            pairs.append((i, j))
            i, j = i + 1, j + 1
        elif score[i + 1][j] >= score[i][j + 1]:
            pairs.append((i, None))
            i += 1
        else:
            pairs.append((None, j))
            j += 1
    return pairs + [(k, None) for k in range(i, n)] + [(None, k) for k in range(j, m)]


def compare(before, after, finding_lines):
    """Every changed, deleted, and added line, each judged alone against the audit's findings."""
    a, b = read_lines(before), read_lines(after)
    changes = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        for oi, nj in pair_lines(a[i1:i2], b[j1:j2]):
            old = a[i1 + oi] if oi is not None else None
            new = b[j1 + nj] if nj is not None else None
            if old is not None and new is not None and old == new:
                continue
            line = i1 + oi + 1 if oi is not None else None
            has = None
            if finding_lines is not None:
                has = line is not None and line in finding_lines   # an added line has no line in the original, so no finding
            changes.append({
                "kind": "changed" if old is not None and new is not None else ("deleted" if new is None else "added"),
                "line": line, "after_line": j1 + nj + 1 if nj is not None else None,
                "before": None if old is None else old.rstrip("\r\n"), "after": None if new is None else new.rstrip("\r\n"),
                "spacing_only": old is not None and new is not None and old.strip() == new.strip(),
                "has_finding": has,
            })
    return changes


def main(argv=None):
    ap = argparse.ArgumentParser(description="List exactly what changed between a file and its revised copy.")
    ap.add_argument("--before", required=True, metavar="PATH", help="the original file, or a folder of originals")
    ap.add_argument("--after", required=True, metavar="PATH", help="the revised file, or the folder that was edited")
    ap.add_argument("--findings", metavar="FILE", help="the JSON that audit.py printed for the original; each change is checked against it")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    a = ap.parse_args(argv)

    pairs, missing = pair_up(a.before, a.after)
    findings = load_findings(a.findings) if a.findings else None
    report, total, loose = [], 0, 0
    for before, after, shown in pairs:
        changes = compare(before, after, lines_for(findings, before, after, len(pairs) == 1))
        if changes:
            report.append({"file": shown, "changes": changes})
            total += len(changes)
            loose += sum(1 for c in changes if c["has_finding"] is False)
    s = lambda n: "" if n == 1 else "s"   # noqa: E731
    if not total:
        summary = f"No lines changed in {len(pairs)} file{s(len(pairs))}."
    else:
        summary = f"{total} line{s(total)} changed in {len(report)} of {len(pairs)} file{s(len(pairs))}."
        if findings is not None:
            summary += (" Every changed line is one the audit flagged." if not loose else
                        f" {loose} of them had no finding: explain each one or undo it.")
    if missing:
        summary += f" {len(missing)} file{s(len(missing))} from the before folder ha{'s' if len(missing) == 1 else 've'} no counterpart."
    problem = bool(loose) or bool(missing)

    if a.json:
        print(json.dumps({"summary": summary, "lines_changed": total, "changes_with_no_finding": loose,
                          "no_counterpart": missing, "files": report}, ensure_ascii=False, indent=1))
        return EXIT_FOUND if problem else EXIT_OK
    for entry in report:
        print(entry["file"])
        for c in entry["changes"]:
            tag = ""
            if c["has_finding"] is False:
                tag = "  [no finding on this line]" if c["kind"] != "added" else "  [added line: no finding]"
            if c["spacing_only"]:
                tag += "  [only spacing or line endings differ]"
            where = {"changed": f"line {c['line']}", "deleted": f"line {c['line']}, deleted",
                     "added": f"added as line {c['after_line']} of the revised file"}[c["kind"]]
            print(f"  {where}{tag}")
            if c["before"] is not None:
                print(f"    - {c['before']}")
            if c["after"] is not None:
                print(f"    + {c['after']}")
        print()
    for m in missing:
        print(f"No counterpart (renamed or deleted?): {m}")
    print(summary)
    audit = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit.py")
    print("\nReport: a fix or a rename gets the same report as any audit. It opens with two fixed lines; print them with:\n"
          f"  python3 {audit} --report-head --copy \"<what was audited>\" --guide \"<which rules>\" --mode fix --high N --medium N --low N --kept N\n"
          "and paste what it prints at the very top of the reply. Then the findings table, the corrected copy, this change list, "
          "Kept as written, Needs you, Clean, Not checked.")
    return EXIT_FOUND if problem else EXIT_OK


if __name__ == "__main__":
    try:
        code = main()
    except SystemExit:
        raise
    except KeyboardInterrupt:
        fail("stopped before it finished; no result was produced")
    except BrokenPipeError:
        sys.exit(EXIT_ERROR)
    except Exception as e:  # a bug in the script must still read as an error, never as a result
        fail(f"could not finish ({type(e).__name__}: {e}). No result was produced; do this step by hand and say so.")
    sys.exit(code)
