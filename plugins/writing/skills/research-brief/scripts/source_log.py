#!/usr/bin/env python3
"""Keep the source log for a research brief, and check the brief against it.

    python3 source_log.py new
        Start a working folder in the system's temporary folder. Prints its full path.

    python3 source_log.py add --work DIR --title "Title" --address https://example.org/report \\
            --tier 1 --published 2024-03-09 --by "Who published it" \\
            --text page.txt --quote "the exact words used"
        Log one source as soon as it has been read. --quote can be repeated. With --text (a saved
        copy of the source's text; "-" reads it from standard input) every quote must appear in
        that text word for word, or nothing is logged.
        --supplied         the user pasted or attached this source (no web access was used)
        --set-aside "why"  the source was read and rejected; it needs no quote
        --id S2            add more quotes to a source that is already logged

    python3 source_log.py check --work DIR --report brief.md
        Check the log and the brief. Prints the problems, the count line to copy into the brief,
        and the Source log table to paste into it. "-" reads the brief from standard input.
        Leave --report off to check the log alone and print the table.

    python3 source_log.py clean --work DIR
        Delete the working folder when the job is done.

What "check" looks at:
  - every quote in the log still appears word for word in its saved source text
  - every finding carries a label (Found, Reported, Inferred) and a confidence level
  - every Found and Reported finding cites a logged source, like [S1]
  - a Found finding rests on at least one tier 1 or tier 2 source
  - a Reported finding is not marked high confidence
  - an Inferred finding names the findings or sources it rests on
  - every quotation in a finding appears word for word in a source that finding cites
  - every logged source is cited, or set aside with a reason
  - the first line, the count line, the sections, and the Source log table match the log
  - the Confidence section has one "Overall:" line with exactly one word: high, medium, or low
  - a deep brief says, in fixed words, how the work was split and how the skeptic pass was run
  - with no web access, every source is one the user supplied
It also lists, as notes: sources older than the stale limit, undated sources, quotes that could
not be checked against saved text, and findings with no date in them.

It checks that the brief and the log agree. It cannot tell whether a source is right.

Tiers: 1 Primary, 2 Expert secondhand, 3 Reporting and reference, 4 Community.
Dates: 2024-03-09, 2024-03, 2024, or the word undated.

Exit code 0: done, nothing to fix. 1: done, and there are problems to fix (for "add": nothing was
logged). 2: the script could not run; there is no result.
Python 3 standard library only. Nothing is sent anywhere.

House rules (optional). Settings are read from, in this order, the later ones winning:
    ~/.claude/house-rules/research-brief.json      personal
    ./.claude/house-rules/research-brief.json      the current project (or the folder given with --project)
    --config FILE                                  an explicit file
Keys:
    "stale_years": 2                 note any source published more than this many years before it was read
    "min_sources": 3                 note when fewer sources than this were used
    "not_citable_domains": ["example-news.com"]   sites that may never support a finding (lists add up)
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True  # never write a cache folder into the skill's own folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (CURLY_TO_STRAIGHT, EXIT_FOUND, EXIT_OK, PASSES, Source, clean, domain_matches, fail, host_of,  # noqa: E402
                    load_settings, match_quote, read_text, run, tokens)

ME = "source_log.py"
MARK = "research-brief"
LOG = "sources.json"
TIERS = {1: "1 Primary", 2: "2 Expert secondhand", 3: "3 Reporting and reference", 4: "4 Community"}
TIER_WORDS = {1: "primary", 2: "expert secondhand", 3: "reporting and reference", 4: "community"}
DATE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")
SOURCE_KEYS = {"id": str, "title": str, "address": str, "supplied": bool, "tier": int, "published": str,
               "read": str, "by": str, "quotes": list, "text_file": str, "set_aside": str, "note": str}
CHECKED, UNCHECKED = "matches saved text", "not machine-checked"
SECONDARY = "secondary reports only, primary not read"
NO_WEB = "not researched: no web access"
LEVELS = ("high", "medium", "low")
OVERALL = re.compile(r"^[\s>-]*Overall:\s*(high|medium|low)\.(?:\s|$)", re.IGNORECASE)
SPLIT_LINES = ("Split: by sub-question, read in parallel by separate readers.",
               "Split: by sub-question, read one after another in this conversation.",
               "Split: by angle, read in parallel by separate readers.",
               "Split: by angle, read one after another in this conversation.")
SKEPTIC_LINES = ("Skeptic pass: run by a separate reader that saw only the finding.",
                 "Skeptic pass: run in this conversation, which is weaker than a separate reader.")

FIRST_LINE = re.compile(r"^[#*\s]*Research brief:\s*(.+?)\s*\((lite|deep),\s*(with web access|no web access)\)[*\s]*$")
FINDING = re.compile(r"^\s*(\d+)[.)]\s+\**(Found|Reported|Inferred)\**,\s+(high|medium|low)\s+confidence\**[.:]\**\s*(.*)$")
NUMBERED = re.compile(r"^\s*(\d+)[.)]\s+\S")
CITE = re.compile(r"\[(S\d+)\]")
QUOTED = re.compile(r'"([^"\n]{2,1200}?)"')
HEADINGS = ("Scope", "Short answer", "Findings", "Could not find", "Not researched", "Where sources disagree",
            "Confidence", "Source log", "How this was researched")
NEEDED = ("Short answer", "Findings", "Could not find", "Confidence", "Source log", "How this was researched")


# ---------- dates ----------

def parse_date(value):
    """Return (year, month, day) with 0 for a missing part, or None."""
    m = DATE.match(value or "")
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0)
    try:
        datetime.date(y, mo or 1, d or 1)
    except ValueError:
        return None
    return (y, mo, d) if 1000 <= y else None


def check_published(value, read):
    if value == "undated":
        return
    p = parse_date(value)
    if not p:
        fail(ME, f"--published {value!r} is not a date. Use 2024-03-09, 2024-03, 2024, or the word undated.")
    r = parse_date(read)
    if datetime.date(p[0], p[1] or 1, p[2] or 1) > datetime.date(r[0], r[1], r[2]):
        fail(ME, f"--published {value} is after the day the source was read ({read}). Check the date.")


def years_between(published, read):
    p, r = parse_date(published), parse_date(read)
    if not p or not r:
        return None
    return (datetime.date(r[0], r[1] or 1, r[2] or 1) - datetime.date(p[0], p[1] or 12, p[2] or 28)).days / 365.25


# ---------- the log ----------

def log_path(work):
    return os.path.join(work, LOG)


def load_log(work):
    if not work:
        fail(ME, "give the working folder with --work DIR (the path that 'new' printed)")
    if not os.path.isdir(work):
        fail(ME, f"working folder not found: {work}. Start one with: source_log.py new")
    p = log_path(work)
    if not os.path.isfile(p):
        fail(ME, f"{work} has no {LOG}, so it is not a research-brief working folder. Start one with: source_log.py new")
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except (ValueError, UnicodeDecodeError) as e:
        fail(ME, f"the source log is not valid JSON: {p} ({e})")
    except OSError as e:
        fail(ME, f"cannot read {p}: {e.strerror}")
    if not isinstance(data, dict) or data.get("made_by") != MARK or not isinstance(data.get("sources"), list):
        fail(ME, f"{p} is not a source log made by this script (it needs \"made_by\": \"{MARK}\" and a \"sources\" list)")
    seen = set()
    for n, s in enumerate(data["sources"], 1):
        where = f"source {n} in {p}"
        if not isinstance(s, dict):
            fail(ME, f"{where} must be an object with keys {', '.join(SOURCE_KEYS)}")
        for k, kind in SOURCE_KEYS.items():
            if k not in s:
                fail(ME, f"{where} has no {k!r}")
            if not isinstance(s[k], kind) or (kind is int and isinstance(s[k], bool)):
                fail(ME, f"{k!r} in {where} must be {'text' if kind is str else 'true or false' if kind is bool else 'a whole number' if kind is int else 'a list'}")
        for k in s:
            if k not in SOURCE_KEYS:
                fail(ME, f"unknown key {k!r} in {where}; known keys: {', '.join(SOURCE_KEYS)}")
        if not re.fullmatch(r"S[1-9]\d*", s["id"]) or s["id"] in seen:
            fail(ME, f"'id' in {where} must be S1, S2, ... and used once (found {s['id']!r})")
        seen.add(s["id"])
        if s["tier"] not in TIERS:
            fail(ME, f"'tier' in {where} ({s['id']}) must be 1, 2, 3, or 4")
        if s["published"] != "undated" and not parse_date(s["published"]):
            fail(ME, f"'published' in {where} ({s['id']}) must be a date like 2024-03-09, 2024-03, 2024, or the word undated")
        if not parse_date(s["read"]) or not parse_date(s["read"])[2]:
            fail(ME, f"'read' in {where} ({s['id']}) must be a full date like 2025-06-30")
        if not s["title"].strip():
            fail(ME, f"'title' in {where} ({s['id']}) is empty")
        for q in s["quotes"]:
            if not isinstance(q, dict) or set(q) != {"text", "check"} or not all(isinstance(q[k], str) for k in q):
                fail(ME, f"each quote in {where} ({s['id']}) must be an object with \"text\" and \"check\"")
    return data


def save_log(work, data):
    p = log_path(work)
    tmp = p + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write("\n")
        os.replace(tmp, p)
    except OSError as e:
        fail(ME, f"cannot write {p}: {e.strerror}")


def saved_text(work, s):
    """Return the saved text of a source, or None when there is none. A missing file is an error for the caller."""
    if not s["text_file"]:
        return None
    p = os.path.join(work, os.path.basename(s["text_file"]))
    if not os.path.isfile(p):
        return False
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return False


def cell(text):
    return re.sub(r"\s+", " ", text).replace("|", "\\|").strip()


def table(data):
    """The Source log as Markdown: one table of the sources used, then the ones set aside."""
    used = [s for s in data["sources"] if not s["set_aside"]]
    aside = [s for s in data["sources"] if s["set_aside"]]
    out = ["| # | Source | Tier | Published | Read | Quote used | Quote check |", "|---|---|---|---|---|---|---|"]
    for s in used:
        name = s["title"] + (f", {s['by']}" if s["by"] else "")
        where = s["address"] or "supplied by the user"
        if s["supplied"] and s["address"] and "supplied" not in s["address"].lower():
            where += " (supplied by the user)"
        quotes = " / ".join(f'"{q["text"]}"' for q in s["quotes"])
        checks = {q["check"] for q in s["quotes"]}
        check = CHECKED if checks == {CHECKED} else UNCHECKED
        out.append(f"| {s['id']} | {cell(name)}. {cell(where)} | {TIERS[s['tier']]} | {s['published']} | {s['read']} | {cell(quotes)} | {check} |")
    if not used:
        out.append("| | No source was used. | | | | | |")
    for s in aside:
        where = s["address"] or "supplied by the user"
        out.append(f"Set aside: {s['id']} {cell(s['title'])} ({cell(where)}), {TIERS[s['tier']]}, {'undated' if s['published'] == 'undated' else 'published ' + s['published']}, read {s['read']}: {cell(s['set_aside'])}")
    return out


# ---------- commands ----------

def cmd_new(a):
    try:
        work = tempfile.mkdtemp(prefix="research-brief-")
    except OSError as e:
        fail(ME, f"cannot make a working folder in the system's temporary folder: {e.strerror}")
    save_log(work, {"made_by": MARK, "sources": []})
    print(work)
    print("Working folder made. Write this path down: every later command takes it as --work, and 'clean' deletes it.")
    return EXIT_OK


def cmd_add(a):
    data = load_log(a.work)
    today = datetime.date.today().isoformat()
    read = a.read or today
    if not parse_date(read) or not parse_date(read)[2]:
        fail(ME, f"--read {read!r} must be a full date like 2025-06-30")
    quotes = [clean(q) for q in a.quote if clean(q)]
    if len(quotes) != len(a.quote):
        fail(ME, "a --quote is empty. Give the exact words used from the source.")

    existing = None
    if a.id:
        existing = next((s for s in data["sources"] if s["id"] == a.id), None)
        if not existing:
            fail(ME, f"no source {a.id} in the log. Logged so far: {', '.join(s['id'] for s in data['sources']) or 'none'}")
        if not quotes:
            fail(ME, f"nothing to add to {a.id}. Give at least one --quote.")
        if a.set_aside is not None:
            fail(ME, "--set-aside cannot be combined with --id. To set a logged source aside, edit its \"set_aside\" reason in sources.json.")
    else:
        if not (a.title or "").strip():
            fail(ME, "give the source's title with --title")
        if a.tier is None:
            fail(ME, "give the source's tier with --tier: 1 Primary, 2 Expert secondhand, 3 Reporting and reference, 4 Community")
        if not a.published:
            fail(ME, "give the date the source was published or last updated with --published (2024-03-09, 2024-03, 2024), or the word undated")
        check_published(a.published, read)
        address = (a.address or "").strip()
        if not address and not a.supplied:
            fail(ME, "give the page's address with --address, or --supplied when the user pasted or attached the source")
        if address and not a.supplied and not re.match(r"(?i)https?://[^\s/]+\.[^\s/]+", address):
            fail(ME, f"--address {address!r} is not a web address. It must start with http:// or https://")
        if a.set_aside is not None and not a.set_aside.strip():
            fail(ME, "--set-aside needs the reason the source was rejected")
        if a.set_aside is None and not quotes:
            fail(ME, "give at least one --quote: the exact words used from this source. A source that was read and rejected takes --set-aside \"why\" instead.")
        if address:
            dup = next((s for s in data["sources"] if s["address"].rstrip("/").lower() == address.rstrip("/").lower()), None)
            if dup:
                fail(ME, f"this address is already logged as {dup['id']}. Add more quotes to it with: add --work DIR --id {dup['id']} --quote \"...\"")

    # the saved text: a new file given now, or the one already stored for this source
    text, text_name = None, existing["text_file"] if existing else ""
    if a.text:
        text = read_text(ME, a.text, "saved source text")
        if not tokens(text):
            fail(ME, "the saved source text has no readable words. A scanned PDF or an image must be typed or pasted as text first.")
    elif existing and existing["text_file"]:
        text = saved_text(a.work, existing)
        if text is False:
            fail(ME, f"the saved text for {existing['id']} is missing from the working folder ({existing['text_file']}). Give it again with --text.")

    results = []
    if text is not None:
        src = [Source("the saved text", text)]
        bad = []
        for q in quotes:
            r = match_quote(q, src)
            results.append(r)
            if r["result"] not in PASSES:
                bad.append((q, r))
        if bad:
            for q, r in bad:
                print(f'{r["result"]}: "{q}"')
                if r.get("in_source"):
                    print(f'    the saved text says: "{r["in_source"]}"')
                for d in r.get("differences", []):
                    print(f"    - {d}")
            print(f"\nNothing was logged. {len(bad)} quote(s) do not appear word for word in the saved text. "
                  "Copy the words from the source, or drop the quote.")
            return EXIT_FOUND
    marks = [{"text": q, "check": CHECKED if text is not None else UNCHECKED} for q in quotes]

    if existing:
        s = existing
        have = {q["text"] for q in s["quotes"]}
        s["quotes"] += [m for m in marks if m["text"] not in have]
        if a.text:
            for q in s["quotes"]:  # the text is new: every earlier quote must hold against it too
                if match_quote(q["text"], [Source("the saved text", text)])["result"] not in PASSES:
                    print(f'NOT FOUND: "{q["text"]}"\n\nNothing was logged. A quote already logged for {s["id"]} is not in this saved text.')
                    return EXIT_FOUND
                q["check"] = CHECKED
    else:
        nxt = max([int(x["id"][1:]) for x in data["sources"]] or [0]) + 1
        s = {"id": f"S{nxt}", "title": cell(a.title), "address": address, "supplied": bool(a.supplied), "tier": a.tier,
             "published": a.published, "read": read, "by": cell(a.by or ""), "quotes": marks, "text_file": "",
             "set_aside": cell(a.set_aside or ""), "note": cell(a.note or "")}
        data["sources"].append(s)
    if a.text:
        text_name = f"{s['id']}.txt"
        try:
            with open(os.path.join(a.work, text_name), "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            fail(ME, f"cannot save the source text in {a.work}: {e.strerror}")
        s["text_file"] = text_name
    save_log(a.work, data)

    n = len(quotes)
    how = ("set aside: " + s["set_aside"]) if s["set_aside"] else \
        (f"{n} quote(s) match the saved text" if text is not None else
         f"{n} quote(s) logged, not machine-checked (no saved text was given)")
    cut = [q for q, r in zip(quotes, results) if r["result"] == "CUT"]
    when = "undated" if s["published"] == "undated" else f"published {s['published']}"
    print(f"{s['id']} {'updated' if existing else 'logged'}: tier {TIERS[s['tier']]}, {when}, read {s['read']}. {how}.")
    if cut:
        print(f"Note: {len(cut)} quote(s) leave words out at \"...\". Read the full passage and confirm the cut keeps the meaning.")
    return EXIT_OK


def heading_of(line):
    """Return the section name when the line is one of the brief's headings."""
    bare = re.sub(r"^[#*\s]+|[*\s:]+$", "", line)
    for h in HEADINGS:
        if bare.lower() == h.lower():
            return h
    m = re.match(r"^[#*\s]*(Scope)\**:", line)  # "Scope: ..." is written on one line
    return m.group(1) if m else None


def count_line(findings, cnf, nr, data):
    used = [s for s in data["sources"] if not s["set_aside"]]
    aside = len(data["sources"]) - len(used)
    by = {t: sum(1 for s in used if s["tier"] == t) for t in TIERS}
    kinds = {k: sum(1 for f in findings if f["label"] == k) for k in ("Found", "Reported", "Inferred")}
    n = len(findings)
    return (f"{n} finding{'' if n == 1 else 's'}: {kinds['Found']} found, {kinds['Reported']} reported, {kinds['Inferred']} inferred. "
            f"Could not find: {cnf}. Not researched: {nr}. "
            f"Sources: {len(used)} used ({', '.join(f'{by[t]} {TIER_WORDS[t]}' for t in TIERS)}), {aside} set aside.")


def squash(line):
    return re.sub(r"\s+", " ", line.translate(CURLY_TO_STRAIGHT)).strip()


def cmd_check(a):
    data = load_log(a.work)
    settings = load_settings(ME, a.config, a.project)
    if a.stale_years is not None:
        if a.stale_years < 1:
            fail(ME, "--stale-years must be 1 or more")
        settings["stale_years"] = a.stale_years
    settings["not_citable_domains"] += [d for d in a.not_citable if d not in settings["not_citable_domains"]]
    report = read_text(ME, a.report, "brief") if a.report else None
    if report is not None and not report.strip():
        fail(ME, "the brief is empty. Nothing was checked.")

    problems, notes = [], []
    by_id = {s["id"]: s for s in data["sources"]}
    used = [s for s in data["sources"] if not s["set_aside"]]
    texts = {}

    # --- the log itself ---
    for s in data["sources"]:
        text = saved_text(a.work, s)
        if text is False:
            problems.append(f"{s['id']}: its saved text ({s['text_file']}) is missing from the working folder. Save the text again, or the quotes cannot be checked.")
            text = None
        texts[s["id"]] = text
        if s["set_aside"]:
            continue
        if not s["quotes"]:
            problems.append(f"{s['id']} has no quote. Log the exact words used from it, or set it aside with a reason.")
        for q in s["quotes"]:
            if text is not None:
                r = match_quote(q["text"], [Source(s["id"], text)])
                if r["result"] not in PASSES:
                    detail = "; ".join(r.get("differences", [])) or "it is not in the saved text"
                    problems.append(f'{s["id"]}: the logged quote "{q["text"]}" does not appear word for word in the saved text ({detail}).')
            elif q["check"] == CHECKED:
                problems.append(f'{s["id"]}: the quote "{q["text"]}" is marked as checked, and there is no saved text to check it against.')
        if any(q["check"] == UNCHECKED for q in s["quotes"]) and text is None:
            notes.append(f"{s['id']}: its quotes were not checked against saved text. Compare them with the page by eye, and leave \"{UNCHECKED}\" in the Source log.")
        host = host_of(s["address"])
        for d in settings["not_citable_domains"]:
            if host and domain_matches(host, d):
                problems.append(f"{s['id']} is on {d}, which the house rules do not accept as a source. Find the original it points to, or set it aside.")
        if s["published"] == "undated":
            notes.append(f"{s['id']} is undated. Say so beside every finding that rests on it; an undated page cannot support a figure that changes.")
        else:
            age = years_between(s["published"], s["read"])
            if age is not None and age > settings["stale_years"]:
                notes.append(f"{s['id']} was published in {s['published']}, more than {settings['stale_years']} year(s) before it was read. "
                             "If the subject moves fast, look for a newer version, a correction, or a retraction.")
    if len(used) < settings["min_sources"]:
        notes.append(f"{len(used)} source(s) used. A research pass reads at least {settings['min_sources']}; say why if this one could not.")

    findings, cnf, nr = [], 0, 0
    if report is not None:
        lines = report.replace("\r\n", "\n").split("\n")
        first = next((n for n, l in enumerate(lines) if l.strip()), 0)
        m = FIRST_LINE.match(lines[first])
        depth, web = (m.group(2), m.group(3) == "with web access") if m else (None, True)
        if not m:
            problems.append('Line 1 must read: Research brief: <the question> (lite, with web access). '
                            'The depth is lite or deep; the access is "with web access" or "no web access".')

        # sections
        section, starts, blocks = None, {}, {}
        for n, line in enumerate(lines):
            h = heading_of(line)
            if h and h != "Scope":
                section = h
                starts.setdefault(h, n + 1)
                blocks.setdefault(h, [])
            elif section:
                blocks[section].append((n + 1, line))
        need = list(NEEDED) + (["Where sources disagree"] if depth == "deep" else []) + ([] if web else ["Not researched"])
        for h in need:
            if h not in starts:
                problems.append(f'The brief has no "{h}" section. Add it, on a line by itself, even when there is little to put in it.')

        # findings
        cur = None
        for n, line in blocks.get("Findings", []):
            fm = FINDING.match(line)
            if fm:
                cur = {"n": int(fm.group(1)), "label": fm.group(2), "conf": fm.group(3), "line": n, "text": [fm.group(4)], "against": None}
                findings.append(cur)
            elif NUMBERED.match(line):
                problems.append(f'Line {n}: a finding must start like "1. Found, high confidence." The label is Found, Reported, or Inferred; '
                                f'the confidence is high, medium, or low. Got: {squash(line)[:80]}')
                cur = None
            elif cur is not None and line.strip():
                am = re.match(r"^\s*[-*]?\s*\**Against\**:\**\s*(.*)$", line)
                if am:
                    cur["against"] = am.group(1).strip()
                cur["text"].append(line.strip())
        for i, f in enumerate(findings, 1):
            if f["n"] != i:
                problems.append(f"Line {f['line']}: findings must be numbered 1, 2, 3 in order (found {f['n']} where {i} belongs).")
                break
        numbers = {f["n"] for f in findings}
        cited_anywhere = set(CITE.findall(report))
        for f in findings:
            body = " ".join(f["text"])
            name = f"Finding {f['n']} ({f['label']})"
            cites = list(dict.fromkeys(CITE.findall(body)))
            real = [by_id[c] for c in cites if c in by_id and not by_id[c]["set_aside"]]
            if f["label"] in ("Found", "Reported"):
                if not cites:
                    problems.append(f"{name} cites no source. Add the source it rests on, like [S1], or mark it Inferred and name what it rests on.")
                if f["label"] == "Found" and real and not any(s["tier"] in (1, 2) for s in real):
                    problems.append(f"{name} rests only on tier 3 and tier 4 sources. Read the primary source and cite it, or mark the finding Reported.")
                if f["label"] == "Reported":
                    if f["conf"] == "high":
                        problems.append(f"{name} is marked high confidence. A finding that rests on reports alone is medium at most.")
                    if real and all(s["tier"] == 3 for s in real) and SECONDARY not in body.lower():
                        problems.append(f'{name} rests on reporting alone. Add the words "Secondary reports only, primary not read" and name the primary source that would settle it.')
                if depth == "deep" and not f["against"]:
                    problems.append(f'{name} has no "Against:" line. Say what argues against it and cite it, or say that nothing was found and what was searched.')
            else:
                refs = {int(x) for grp in re.findall(r"(?i)\bfindings?\s+((?:\d+[\s,&-]*(?:and\s+|to\s+)?)+)", body) for x in re.findall(r"\d+", grp)}
                refs.discard(f["n"])
                if not cites and not refs:
                    problems.append(f'{name} does not say what it rests on. Add "Rests on findings 1 and 2" or the sources, like [S1].')
                for r in sorted(refs - numbers):
                    problems.append(f"{name} rests on finding {r}, and there is no finding {r}.")
            # quotations inside the finding must be in a source it cites
            body = body.translate(str.maketrans({"“": '"', "”": '"'}))
            for qm in QUOTED.finditer(body):
                q = clean(qm.group(1))
                sentence = body[body.rfind(". ", 0, qm.start()) + 1:qm.start()]  # a search wording is not a quotation
                if len(tokens(q)) < a.min_words or re.search(r"(?i)\bsearch|\bquer(?:y|ies)\b|\blooked for\b", sentence) \
                        or q.lower().rstrip(".") in (SECONDARY, NO_WEB):
                    continue
                pool = [Source(s["id"], "\n".join(x["text"] for x in s["quotes"]) + "\n" + (texts.get(s["id"]) or "")) for s in real]
                if not pool:
                    problems.append(f'{name} quotes "{q}" and cites no logged source for it. A quotation needs its source.')
                    continue
                r = match_quote(q, pool)
                if r["result"] not in PASSES:
                    detail = "; ".join(r.get("differences", [])) or "no cited source has these words"
                    problems.append(f'{name} quotes "{q}", which is not word for word in {", ".join(s["id"] for s in real)} ({detail}).')
        if depth == "lite" and any(f["label"] != "Inferred" for f in findings) and not any(f["against"] for f in findings):
            problems.append('No finding has an "Against:" line. Even a lite pass searches for the case against its main findings and says what turned up.')

        # citations and the log
        for c in sorted(cited_anywhere, key=lambda x: int(x[1:])):
            if c not in by_id:
                problems.append(f"The brief cites [{c}], which is not in the source log. Log the source, or remove the citation.")
            elif by_id[c]["set_aside"]:
                problems.append(f"The brief cites [{c}], which was set aside ({by_id[c]['set_aside']}). A source that was rejected cannot support a finding.")
        for s in used:
            if s["id"] not in cited_anywhere:
                problems.append(f"{s['id']} is in the log and the brief never cites it. Cite it where it is used, like [{s['id']}], or set it aside with a reason.")
            if not web and not s["supplied"]:
                problems.append(f"{s['id']} is not a source the user supplied, and line 1 says there was no web access. Remove it, or correct line 1.")

        # could not find / not researched
        bullets = lambda h: [l for _, l in blocks.get(h, []) if re.match(r"^\s*[-*]\s+\S", l)]
        cnf, nr = len(bullets("Could not find")), len(bullets("Not researched"))
        if not web:
            for l in bullets("Not researched"):
                if NO_WEB not in l.lower():
                    problems.append(f'A "Not researched" item does not say why. End it with "Not researched: no web access." Got: {squash(l)[:80]}')
        for f in findings:
            if f["label"] != "Inferred" and not re.search(r"\b(?:1[5-9]|20)\d\d\b|\bas of\b|\bundated\b", " ".join(f["text"]), re.IGNORECASE):
                notes.append(f"Finding {f['n']} has no date in it. Add \"as of\" and the date, or the year of the source, unless the fact never changes.")

        # confidence: one Overall line, one level
        if "Confidence" in starts:
            conf = [squash(l).replace("*", "") for _, l in blocks["Confidence"]]
            overall = [l for l in conf if re.match(r"^[\s>-]*Overall\b", l, re.IGNORECASE)]
            if len(overall) != 1 or not OVERALL.match(overall[0]):
                got = f" Got: {overall[0][:80]}" if overall else ""
                problems.append('The Confidence section needs one line that reads "Overall: medium. <why>", with exactly one of high, medium, or low '
                                "before the period. A split view belongs in the confidence of each finding, not on this line." + got)
            for l in conf:
                cells = [c.strip() for c in l.strip().strip("|").split("|")] if l.strip().startswith("|") else []
                if len(cells) >= 2 and cells[0] and cells[1].lower() != "rating" and not re.fullmatch(r"[-: ]*", cells[1]) \
                        and cells[1].lower() not in LEVELS:
                    problems.append(f'In the confidence table, the rating for "{cells[0][:40]}" must be High, Medium, or Low alone. Got: {cells[1][:40]}')

        # a deep brief says how independent its passes were, in fixed words
        if depth == "deep" and "How this was researched" in starts:
            how = [re.sub(r"^[\s>*-]+", "", squash(l).replace("*", "")) for _, l in blocks["How this was researched"]]
            for label, choices in (("Split:", SPLIT_LINES), ("Skeptic pass:", SKEPTIC_LINES)):
                mine = [l for l in how if l.lower().startswith(label.lower())]
                if len(mine) != 1 or not any(mine[0].lower().startswith(c.lower()) for c in choices):
                    problems.append(f'"How this was researched" in a deep brief needs one line starting "{label}", copied from these, whichever is true: '
                                    + " / ".join(f'"- {c}"' for c in choices))

        # the count line and the table
        want = count_line(findings, cnf, nr, data)
        have = next((squash(l).strip("*") for l in lines if re.match(r"^[*\s]*\d+ findings?:", l)), None)
        if have is None:
            problems.append("The brief has no count line. Put the count line printed below on line 2.")
        elif have != want:
            problems.append(f"The count line does not match the brief and the log. It says: {have}")
        body_lines = {squash(l) for _, l in blocks.get("Source log", [])}
        missing = [row for row in table(data) if squash(row) not in body_lines]
        if "Source log" in starts and missing:
            problems.append(f"The Source log in the brief differs from the log in {len(missing)} line(s). Paste the table printed below, unchanged.")
    else:
        want = None

    if problems:
        print(f"{len(problems)} problem(s) to fix:")
        for p in problems:
            print(f"- {p}")
    else:
        print("No problems found." + ("" if report is not None else " Only the log was checked: give --report to check the brief."))
    if notes:
        print(f"\n{len(notes)} note(s) to read:")
        for n in notes:
            print(f"- {n}")
    if want:
        print("\nCount line (copy as it is, onto line 2):")
        print(want)
    print("\nSource log (paste as it is):")
    print("\n".join(table(data)))
    return EXIT_FOUND if problems else EXIT_OK


def cmd_clean(a):
    load_log(a.work)  # refuses any folder this script did not make
    work = os.path.realpath(a.work)
    if not os.path.basename(work).startswith("research-brief-"):
        fail(ME, f"{a.work} was not made by 'new' (its name does not start with research-brief-). Nothing was deleted.")
    try:
        shutil.rmtree(work)
    except OSError as e:
        fail(ME, f"cannot delete {work}: {e.strerror}")
    print(f"Deleted {work}")
    return EXIT_OK


def main(argv=None):
    ap = argparse.ArgumentParser(description="Keep the source log for a research brief, and check the brief against it.")
    sub = ap.add_subparsers(dest="cmd", metavar="{new,add,check,clean}")
    sub.add_parser("new", help="start a working folder in the system's temporary folder")

    p = sub.add_parser("add", help="log one source that has been read")
    p.add_argument("--work", metavar="DIR", help="the working folder that 'new' printed")
    p.add_argument("--id", metavar="S1", help="add quotes to a source that is already logged")
    p.add_argument("--title", help="the source's title")
    p.add_argument("--address", help="the page's web address")
    p.add_argument("--supplied", action="store_true", help="the user pasted or attached this source")
    p.add_argument("--tier", type=int, choices=sorted(TIERS), help="1 Primary, 2 Expert secondhand, 3 Reporting and reference, 4 Community")
    p.add_argument("--published", metavar="DATE", help="2024-03-09, 2024-03, 2024, or undated")
    p.add_argument("--read", metavar="DATE", help="the day the source was read (default: today)")
    p.add_argument("--by", help="who wrote or published it")
    p.add_argument("--text", metavar="FILE", help="a saved copy of the source's text; - reads standard input")
    p.add_argument("--quote", action="append", default=[], metavar="TEXT", help="exact words used from the source; repeatable")
    p.add_argument("--set-aside", metavar="WHY", help="the source was read and rejected, with the reason")
    p.add_argument("--note", help="anything else worth keeping about the source")

    p = sub.add_parser("check", help="check the log, and the brief against it")
    p.add_argument("--work", metavar="DIR", help="the working folder that 'new' printed")
    p.add_argument("--report", metavar="FILE", help="the brief to check; - reads standard input")
    p.add_argument("--project", metavar="DIR", help="the user's project folder, for its house rules (default: the current folder)")
    p.add_argument("--config", metavar="FILE", help="a house rules settings file to load as well")
    p.add_argument("--stale-years", type=int, metavar="N", help="note sources older than this many years (default 2)")
    p.add_argument("--not-citable", action="append", default=[], metavar="DOMAIN", help="a site that may never support a finding; repeatable")
    p.add_argument("--min-words", type=int, default=4, metavar="N", help="shortest quotation in a finding to check (default 4)")

    p = sub.add_parser("clean", help="delete the working folder")
    p.add_argument("--work", metavar="DIR", help="the working folder that 'new' printed")

    a = ap.parse_args(argv)
    if not a.cmd:
        fail(ME, "say what to do: new, add, check, or clean. Example: source_log.py new")
    if a.cmd == "check" and a.min_words < 1:
        fail(ME, "--min-words must be 1 or more")
    return {"new": cmd_new, "add": cmd_add, "check": cmd_check, "clean": cmd_clean}[a.cmd](a)


if __name__ == "__main__":
    run(ME, main)
