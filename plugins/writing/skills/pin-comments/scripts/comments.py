#!/usr/bin/env python3
"""Read the comments reviewers exported from a review page, attach proposed changes, apply the approved ones.

Usage:
    python3 comments.py read FILE [FILE ...] [--source SRC] [--out MERGED.json]
        Check one or more exported comment files, merge them (several reviewers, or several
        exports from one reviewer), and print every comment with the words it is about.
        --source SRC says where in the source each comment's words are. --out saves the merged file.

    python3 comments.py propose MERGED.json PROPOSALS.json --source SRC --out FILE.json [--partial]
        Attach the assistant's answers to the comments. PROPOSALS.json holds one answer per comment:
          {"proposals": [
            {"id": "c_1a2b3c4d5e6f", "before": "exact words in the source", "after": "new words", "why": "one sentence"},
            {"id": "c_0f9e8d7c6b5a", "reply": "an answer or a question, when no words should change"}
          ]}
        Every open comment needs an answer unless --partial is given. Nothing is written if any check fails.

    python3 comments.py apply FILE.json --source SRC --out REVISED [--approve ID ...] [--reject ID ...]
                              [--comments-out NEXT.json] [--go]
        Put the approved changes into a copy of the source. Without --go it only previews, running
        every check the real run does. --approve and --reject record a decision the reviewer gave in
        the chat. The source itself is never changed. Every character outside an approved change is
        kept as it was. --comments-out saves the comments with applied ones marked, for the next round.

    --rules FILE and --project FOLDER work as in build_page.py.

Python 3 standard library only. No network use.
Exit codes: 0 done. 1 the script ran and found problems; nothing was written. 2 the script could
not run as asked.
"""
import os
import sys

sys.dont_write_bytecode = True
# Find the sibling file common.py however Python was started (python3 -I leaves the script folder off the path).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import datetime
import hashlib
import html
import json
import os
import re
import time

from common import (FORMAT, check_comments_file, check_count, clip, die, live_sorted, load_settings, merge_comment,
                    norm, parse_args, read_comments_json, read_json, read_text, write_atomic)


def now_ms():
    return int(time.time() * 1000)


def day(ts):
    if not isinstance(ts, (int, float)) or ts < 1e11:
        return ""
    return datetime.datetime.fromtimestamp(ts / 1000).strftime("%Y-%m-%d")


def count(n, word, many=None):
    return f"{n} {word if n == 1 else (many or word + 's')}"


def load_many(paths, cfg):
    """Merge comment files for one page. Returns (page info, comments list)."""
    page, merged, order = None, {}, []
    for path in paths:
        data = read_comments_json(path, cfg)
        if isinstance(data, dict) and isinstance(data.get("comments"), list):
            check_count(len(data["comments"]), cfg, path)
        data = check_comments_file(data, path)
        if page is None:
            page = dict(data["page"])
            first = path
        elif data["page"]["id"] != page["id"]:
            die(f'these files are for different pages: {first} is for "{page["id"]}", {path} is for "{data["page"]["id"]}". Read one page at a time.')
        for c in data["comments"]:
            c = {k: v for k, v in c.items() if k not in ("n", "found")}
            if c["id"] in merged:
                merged[c["id"]] = merge_comment(merged[c["id"]], c)
            else:
                merged[c["id"]] = c
                order.append(c["id"])
    check_count(len(order), cfg, "these files together" if len(paths) > 1 else paths[0])
    return page, [merged[i] for i in order]


def as_file(page, comments):
    numbered, out = {c["id"]: n for n, c in enumerate(live_sorted(comments), 1)}, []
    for c in comments:
        c = dict(c)
        if c["id"] in numbered:
            c["n"] = numbered[c["id"]]
        out.append(c)
    out.sort(key=lambda c: c.get("n", 10 ** 9))
    return {"format": FORMAT, "version": 1, "page": page, "exported": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "exported_by": "", "comments": out}


def count_line(comments, files):
    """The one line that says how many comments were read. Copy it as it is."""
    live = live_sorted(comments)
    opened = sum(1 for c in live if c.get("status", "open") == "open")
    people = sorted({c.get("author") or "(no name)" for c in live})
    return (f"comments: {len(live)} total ({opened} open, {len(live) - opened} resolved, {len(comments) - len(live)} deleted) "
            f"from {count(files, 'file')}; reviewers: {', '.join(people) if people else 'none'}")


# ---------------------------------------------------------------- finding a comment's words in the source

def loose_index(text, is_html):
    """The source as plain words with single spaces, and for each character the place it came from.
    Markdown marks and HTML tags are left out, so words copied from the page can be found in the file."""
    chars, where, i, n, last_space = [], [], 0, len(text), True
    while i < n:
        ch = text[i]
        if is_html and ch == "<":
            j = text.find(">", i)
            if j < 0:
                break
            tag = text[i + 1:j].lower()
            if re.match(r"(script|style)\b", tag):
                close = re.search(r"</\s*" + tag.split()[0].rstrip("/") + r"\s*>", text[j:], re.I)
                j = j + close.end() - 1 if close else n - 1
            i = j + 1
            if not last_space:
                chars.append(" ")
                where.append(i - 1)
                last_space = True
            continue
        if is_html and ch == "&":
            m = re.match(r"&(#\d+|#x[0-9a-fA-F]+|\w+);", text[i:])
            if m:
                for c in html.unescape(m.group(0)):
                    if c.isspace() or c == " ":
                        if not last_space:
                            chars.append(" ")
                            where.append(i)
                            last_space = True
                    else:
                        chars.append(c)
                        where.append(i)
                        last_space = False
                i += len(m.group(0))
                continue
        if not is_html:
            if ch in "*`" or (ch == "_" and (i == 0 or not text[i - 1].isalnum() or i + 1 >= n or not text[i + 1].isalnum())):
                i += 1
                continue
            if ch == "]" and text[i + 1:i + 2] == "(":
                j = text.find(")", i)
                if 0 < j - i < 2000 and "\n" not in text[i:j]:
                    i = j + 1
                    continue
            if ch in "[!" and (ch == "[" or text[i + 1:i + 2] == "["):
                i += 1
                continue
            if ch in "#>-|" and (i == 0 or text[i - 1] == "\n" or text[:i].rsplit("\n", 1)[-1].strip(" #>-|") == ""):
                i += 1
                continue
        if ch.isspace() or ch == " ":
            if not last_space:
                chars.append(" ")
                where.append(i)
                last_space = True
        else:
            chars.append(ch)
            where.append(i)
            last_space = False
        i += 1
    return "".join(chars), where


def find_lines(quote, loose, where, text):
    """Line numbers (1-based) where the quoted words start in the source."""
    q, out, at = norm(quote), [], -1
    if not q:
        return out
    while len(out) < 20:
        at = loose.find(q, at + 1)
        if at < 0:
            break
        out.append(text.count("\n", 0, where[at]) + 1)
    return out


def numbers_in(s):
    return {m.rstrip(".,") for m in re.findall(r"\d[\d.,]*", s or "")}


# ---------------------------------------------------------------- read

def cmd_read(pos, opt, cfg):
    if not pos:
        die("give at least one exported comments file. Run with --help to see the options.")
    page, comments = load_many(pos, cfg)
    source = read_text(opt["--source"], "source") if opt.get("--source") else None
    loose = where = None
    if source is not None:
        loose, where = loose_index(source, opt["--source"].lower().endswith((".html", ".htm")))
    print(count_line(comments, len(pos)))
    print("(Start the reply with the line above, exactly as printed.)")
    print(f'page: {page["id"]}' + (f'  "{clip(page.get("title", ""), 80)}"' if page.get("title") else ""))
    lost = 0
    for n, c in enumerate(live_sorted(comments), 1):
        a = c.get("anchor") or {}
        print()
        print(f'[{n}] {c["id"]}  {c.get("kind", "comment")}  {c.get("status", "open")}  {c.get("author") or "(no name)"}  {day(c.get("created"))}'.rstrip())
        if a.get("quote"):
            print(f'  words:    "{clip(a["quote"], 300)}"' + (f'  ({a["side"]} side)' if a.get("side") else ""))
        elif a.get("selector"):
            print(f'  about:    {"a picture" if a.get("tag") == "img" else "part of the page"}' + (f' ({a["label"]})' if a.get("label") else "") + f'  [{a["selector"]}]')
        else:
            print("  about:    a spot on the page, not tied to any words")
        if a.get("block") and norm(a["block"]) != norm(a.get("quote", "")):
            print(f'  in:       "{clip(a["block"], 300)}"')
        if a.get("heading"):
            print(f'  under:    {clip(a["heading"], 120)}')
        if c.get("text"):
            print(f'  says:     {clip(c["text"], 2000)}')
        if c.get("replace"):
            print(f'  replace:  "{clip(c["replace"], 2000)}"  (the reviewer\'s own wording)')
        if a.get("quote") and source is not None and c.get("status", "open") == "open":
            lines = find_lines(a["quote"], loose, where, source)
            if lines:
                print("  source:   line " + ", ".join(str(x) for x in lines) + (" (the words appear more than once; use the text around them to tell which)" if len(lines) > 1 else ""))
            else:
                lost += 1
                print("  source:   NOT FOUND in the source. The words may have changed since the page was built.")
        p = c.get("proposal")
        if p:
            print(f'  proposal: {p.get("status", "proposed")}  "{clip(p.get("before", ""), 200)}" -> "{clip(p.get("after", ""), 200)}"')
        for r in c.get("replies") or []:
            print(f'  reply:    {r.get("author") or "(no name)"}: {clip(r.get("text", ""), 500)}')
    if opt.get("--out"):
        write_atomic(opt["--out"], json.dumps(as_file(page, comments), ensure_ascii=False, indent=1) + "\n")
        print(f"\nsaved: {opt['--out']}")
    if lost:
        print(f"\n{count(lost, 'open comment points', 'open comments point')} at words that are not in the source. Check that --source is the file the page was built from.")
        return 1
    return 0


# ---------------------------------------------------------------- propose

def cmd_propose(pos, opt, cfg):
    if len(pos) != 2 or not opt.get("--source") or not opt.get("--out"):
        die("propose needs the comments file, the proposals file, --source, and --out. Run with --help to see the options.")
    page, comments = load_many([pos[0]], cfg)
    data = read_json(pos[1], "proposals file")
    if not isinstance(data, dict) or not isinstance(data.get("proposals"), list):
        die(f'the proposals file must hold {{"proposals": [...]}}: {pos[1]}')
    source = read_text(opt["--source"], "source")
    by_id = {c["id"]: c for c in comments}
    numbers = {c["id"]: n for n, c in enumerate(live_sorted(comments), 1)}
    errors, reviews, seen, spans = [], [], set(), []
    stamp = now_ms()
    for i, p in enumerate(data["proposals"], 1):
        where = f"proposal {i}"
        if not isinstance(p, dict) or not isinstance(p.get("id"), str):
            die(f'{where} in {pos[1]} needs an "id" copied from the comments.')
        unknown = set(p) - {"id", "before", "after", "why", "reply", "remove"}
        if unknown:
            die(f'{where} in {pos[1]} has an unknown key "{sorted(unknown)[0]}".')
        for key in ("before", "after", "why", "reply"):
            if not isinstance(p.get(key, ""), str):
                die(f'{where} in {pos[1]}: "{key}" must be text.')
        c = by_id.get(p["id"])
        tag = f'[{numbers.get(p["id"], "?")}] {p["id"]}'
        if c is None or c.get("deleted"):
            errors.append(f'{where}: no comment has the id {p["id"]}.')
            continue
        if p["id"] in seen:
            errors.append(f"{tag}: answered twice. One answer per comment.")
            continue
        seen.add(p["id"])
        has_change = "before" in p or "after" in p
        if not has_change and not p.get("reply", "").strip():
            errors.append(f'{tag}: needs either "before" and "after", or a "reply".')
            continue
        if p.get("reply", "").strip():
            rid = "r_" + hashlib.sha1((p["id"] + "\0" + p["reply"]).encode("utf-8")).hexdigest()[:12]
            c.setdefault("replies", [])
            if not any(r.get("id") == rid for r in c["replies"]):
                c["replies"].append({"id": rid, "author": cfg["assistant_name"], "text": p["reply"].strip(), "at": stamp})
            c["updated"] = stamp
        if not has_change:
            continue
        before, after = p.get("before", ""), p.get("after", "")
        if not before:
            errors.append(f'{tag}: "before" is empty. Copy the exact words from the source.')
            continue
        found = source.count(before)
        if found == 0:
            errors.append(f'{tag}: "before" is not in the source exactly as written: "{clip(before, 80)}". Copy it from the source file, character for character.')
            continue
        if found > 1:
            errors.append(f'{tag}: "before" appears {found} times in the source: "{clip(before, 80)}". Make it longer so it matches one place.')
            continue
        if after == before:
            errors.append(f'{tag}: "after" is the same as "before".')
            continue
        if not after and not p.get("remove"):
            errors.append(f'{tag}: "after" is empty. To remove the words, add "remove": true.')
            continue
        # Never add a number the source and the reviewer did not give.
        said = " ".join([c.get("text", ""), c.get("replace", "")] + [r.get("text", "") for r in c.get("replies") or [] if r.get("author") != cfg["assistant_name"]])
        extra = sorted(n for n in numbers_in(after) if n not in numbers_in(source) and n not in numbers_in(said))
        if extra:
            errors.append(f'{tag}: "after" adds {", ".join(extra)}, which neither the source nor the reviewer states. Take it out, or ask for the figure in a reply.')
            continue
        if c.get("replace", "").strip() and norm(c["replace"]) not in norm(after):
            reviews.append(f'{tag}: the reviewer gave their own wording ("{clip(c["replace"], 80)}") and the proposal uses other words. Use theirs, or say why in "why".')
        if not p.get("why", "").strip():
            reviews.append(f'{tag}: no "why". One sentence that says how this answers the comment.')
        at = source.index(before)
        spans.append((at, at + len(before), tag))
        c["proposal"] = {"before": before, "after": after, "why": p.get("why", "").strip(), "status": "proposed", "by": cfg["assistant_name"], "updated": stamp}
        c["updated"] = stamp
    spans.sort()
    for (a1, b1, t1), (a2, b2, t2) in zip(spans, spans[1:]):
        if a2 < b1:
            errors.append(f"{t1} and {t2} change overlapping words. Fold them into one proposal on one of the comments and reply on the other.")
    waiting = [c for c in live_sorted(comments) if c.get("status", "open") == "open" and c["id"] not in seen and not (c.get("proposal") or {}).get("status") in ("approved", "applied")]
    if waiting and not opt.get("--partial"):
        for c in waiting:
            errors.append(f'[{numbers[c["id"]]}] {c["id"]}: no answer. Give every open comment a proposal or a reply (or pass --partial).')
    for r in reviews:
        print("review: " + r)
    if errors:
        for e in errors:
            print("error: " + e)
        print(f"proposals: FAILED with {count(len(errors), 'error')}. Nothing was written.")
        return 1
    write_atomic(opt["--out"], json.dumps(as_file(page, comments), ensure_ascii=False, indent=1) + "\n")
    changes = sum(1 for p in data["proposals"] if "before" in p or "after" in p)
    replies = sum(1 for p in data["proposals"] if p.get("reply", "").strip())
    print(f"proposals: {count(changes, 'change')} and {count(replies, 'reply', 'replies')} attached; "
          f"{count(len(waiting) if opt.get('--partial') else 0, 'open comment')} unanswered; saved {opt['--out']}")
    return 0


# ---------------------------------------------------------------- apply

def cmd_apply(pos, opt, cfg):
    if len(pos) != 1 or not opt.get("--source") or not opt.get("--out"):
        die("apply needs the comments file, --source, and --out. Run with --help to see the options.")
    src_path, out_path = opt["--source"], opt["--out"]
    page, comments = load_many([pos[0]], cfg)
    source = read_text(src_path, "source")
    is_html = src_path.lower().endswith((".html", ".htm"))
    if os.path.abspath(src_path) == os.path.abspath(out_path) or (os.path.exists(out_path) and os.path.samefile(src_path, out_path)):
        die("--out is the source file. The original is never changed; give the revised copy another name.")
    if opt.get("--comments-out") and os.path.abspath(opt["--comments-out"]) in (os.path.abspath(src_path), os.path.abspath(out_path)):
        die("--comments-out must be a file of its own.")
    by_id = {c["id"]: c for c in comments}
    numbers = {c["id"]: n for n, c in enumerate(live_sorted(comments), 1)}
    stamp = now_ms()
    for flag, status in (("--approve", "approved"), ("--reject", "rejected")):
        for cid in opt.get(flag, []):
            c = by_id.get(cid)
            if c is None or c.get("deleted"):
                die(f"{flag} {cid}: no comment has that id. Copy ids from the comments file.")
            if not c.get("proposal"):
                die(f"{flag} {cid}: that comment has no proposed change to decide on.")
            if c["proposal"].get("status") != "applied":
                c["proposal"]["status"] = status
                c["proposal"]["updated"] = stamp
                c["updated"] = stamp
    approved = [c for c in live_sorted(comments) if (c.get("proposal") or {}).get("status") == "approved"]
    rejected = sum(1 for c in live_sorted(comments) if (c.get("proposal") or {}).get("status") == "rejected")
    waiting = sum(1 for c in live_sorted(comments) if (c.get("proposal") or {}).get("status", "") == "proposed")
    problems, spans = [], []
    for c in approved:
        p, tag = c["proposal"], f'[{numbers[c["id"]]}] {c["id"]}'
        found = source.count(p["before"]) if p.get("before") else 0
        if found != 1:
            problems.append(f'{tag}: "{clip(p.get("before", ""), 80)}" is in the source {found} times, not once. The source changed since the proposal was written; propose it again.')
            continue
        at = source.index(p["before"])
        spans.append((at, at + len(p["before"]), c))
    spans.sort(key=lambda s: s[0])
    for (a1, b1, c1), (a2, b2, c2) in zip(spans, spans[1:]):
        if a2 < b1:
            problems.append(f'[{numbers[c1["id"]]}] and [{numbers[c2["id"]]}] change overlapping words. Decide them together.')
    if problems:
        for p in problems:
            print("CANNOT APPLY: " + p)
        print(f"apply: FAILED with {count(len(problems), 'problem')}. Nothing was written.")
        return 1
    revised = source
    for a, b, c in reversed(spans):
        revised = revised[:a] + c["proposal"]["after"] + revised[b:]
    for a, b, c in spans:
        p = c["proposal"]
        print(f'[{numbers[c["id"]]}] {c["id"]}  line {source.count(chr(10), 0, a) + 1}')
        print(f'  - "{clip(p["before"], 400)}"')
        print(f'  + "{clip(p["after"], 400)}"' if p["after"] else "  + (removed)")
    summary = f"{count(len(spans), 'approved change')}; {rejected} rejected; {waiting} waiting for a decision"
    if not opt.get("--go"):
        print(f"apply: preview only, nothing written. {summary}. Add --go to write {out_path}")
        return 0
    if not spans:
        print(f"apply: nothing to write. {summary}.")
        return 0
    write_atomic(out_path, revised)
    if opt.get("--comments-out"):
        for a, b, c in spans:
            c["proposal"]["status"] = "applied"
            c["proposal"]["updated"] = stamp
            c["status"] = "resolved"
            c["updated"] = stamp
            # The old words are gone from the revised copy, so tie the comment to the new ones.
            anchor = dict(c.get("anchor") or {})
            plain = norm(loose_index(c["proposal"]["after"], is_html)[0])
            anchor.update({"was": anchor.get("quote", ""), "quote": plain[:80].rsplit(" ", 1)[0] if len(plain) > 80 else plain, "prefix": "", "suffix": ""})
            anchor.pop("pos", None)
            c["anchor"] = anchor
        write_atomic(opt["--comments-out"], json.dumps(as_file(page, comments), ensure_ascii=False, indent=1) + "\n")
    print(f"applied: {summary}. Wrote {out_path}" + (f" and {opt['--comments-out']}" if opt.get("--comments-out") else "") + ". The source was not changed.")
    return 0


def main():
    pos, opt = parse_args(__doc__, values=("--source", "--out", "--rules", "--project", "--comments-out"),
                          switches=("--partial", "--go"), repeat=("--approve", "--reject"))
    if not pos or pos[0] not in ("read", "propose", "apply"):
        die("say what to do first: read, propose, or apply. Run with --help to see the options.")
    cfg, _ = load_settings(opt)
    if pos[0] == "read":
        return cmd_read(pos[1:], opt, cfg)
    if pos[0] == "propose":
        return cmd_propose(pos[1:], opt, cfg)
    return cmd_apply(pos[1:], opt, cfg)


if __name__ == "__main__":
    sys.exit(main())
