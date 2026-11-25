#!/usr/bin/env python3
"""apply_decisions.py <workspace> [--set <set>] [--decisions <file>] [--go] [--project <folder>] : apply the reviewer's decisions.

Without --go this is a dry run: it prints every change, runs every check --go would run, and writes nothing.
If a check fails, both the dry run and --go say what is wrong and stop with exit code 1. With --go:
  a Markdown or text source   writes <workspace>/revised/page.md or page.txt: the source with the approved lines
                              changed and every other character left exactly as it was (blank lines, list
                              spacing, line endings), plus revised/changes.md listing each change.
  a .docx, .pdf, .html source or a web page
                              writes the page's text to revised/page.txt, one paragraph per block, with the
                              approved changes applied, plus revised/changes.md.
  a Google Doc (optional extra)   writes the approved lines into the doc in red through gdocs/ (google-docs.md).
The original file or page is never edited.
--decisions takes the file the review page exports (default: <workspace>/decisions-<set>.json, which is where
the optional local server saves and where a pasted export should be saved). Approved items use the proposed
line, "your version" items use the reviewer's text, rejected and undecided items are left alone.
--set defaults to the workspace's only set. Google Docs only: --trim narrows each edit to the changed words,
--no-boldfix skips the bold-label pass.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True   # leave no cache files in the skill folder
import settings

pos, opt = settings.args(__doc__, values=("--set", "--manifest", "--decisions", "--project"), switches=("--go", "--trim", "--no-boldfix"))
if len(pos) != 1: settings.die(__doc__.strip())
def given(flag):   # a path typed on the command line is relative to where the command was run, not to the workspace
    return os.path.abspath(os.path.expanduser(opt[flag])) if opt.get(flag) else None
MAN = given("--manifest"); DECF = given("--decisions"); GO = "--go" in opt; TRIM = "--trim" in opt
HERE = os.path.abspath(os.path.expanduser(pos[0])); CFG = settings.read_review(HERE)
S = settings.load(HERE, opt.get("--project")); os.chdir(HERE)
SETN = opt.get("--set") or (next(iter(CFG["sets"])) if len(CFG["sets"]) == 1 else None)
if SETN and SETN not in CFG["sets"]: settings.die(f"review.json has no set named {SETN!r} (it has: {', '.join(CFG['sets']) or 'none'})")
if not SETN and not MAN and len(CFG["sets"]) > 1: settings.die(f"this workspace has more than one set ({', '.join(CFG['sets'])}): pass --set <set>")
DOC = CFG.get("docId", ""); LABEL = settings.label_re(S); HAS_LABEL = settings.label_re(S, sep=False); MARKER = re.compile(r"^(#{1,6}|[-*+]|\d+[.)])\s+"); LIST = re.compile(r"^([-*+]|\d+[.)])\s")
SRC = CFG.get("source") or {"kind": "gdoc"}; FILE = SRC.get("kind", "gdoc") != "gdoc"
GDOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gdocs")   # optional Google Docs helpers
MAN = MAN or ((CFG["sets"][SETN].get("manifest") or f"review-manifest-{SETN}.json") if SETN else "review-manifest.json")
if DECF and not os.path.isfile(DECF): settings.die(f"decisions file not found: {DECF}")
DECF = DECF or (f"decisions-{SETN}.json" if SETN else "decisions.json")
if not os.path.exists(MAN): settings.die(f"no manifest at {os.path.join(HERE, MAN)}: build the page first (build_site.py)")
man = settings.read_json(MAN, "manifest")
if not isinstance(man, dict) or not isinstance(man.get("items"), list) or not isinstance(man.get("tabs"), dict): settings.die(f"{MAN} is not a review manifest: build the page again (build_site.py)")
dec = {}
if os.path.exists(DECF):
    raw = settings.read_json(DECF, "decisions file")
    dec = raw.get("decisions") if isinstance(raw, dict) else None
    if not isinstance(dec, dict): settings.die(f"{DECF} is not a decisions file: it needs a \"decisions\" entry, as the review page exports it")
if not dec: print(f"no decisions yet in {DECF} (nothing approved on the page so far)")
items = {i["id"]: i for i in man["items"]}
unknown = [k for k in dec if k not in items and k not in man.get("todos", [])]
if unknown: print("decisions for items that are not on this page (ignored):", ", ".join(unknown))

def typed(it, d):
    """The reviewer's own version, with the label or Markdown marker of the current line put back if they left it off."""
    if not isinstance(d.get("text"), str) or not d["text"].strip(): settings.die(f"the decision for {it['id']} is \"your version\" but carries no text")
    new = d["text"].strip()
    m = LABEL.match(it["before"])   # a reviewer types without the doc's label ("Body:", "H3:", "Sub:")
    if m and not HAS_LABEL.match(new): new = m.group(1) + new
    k = MARKER.match(it["before"])   # same for a Markdown heading or list marker ("## ", "- ", "1. ")
    if FILE and k and not MARKER.match(new): new = k.group(0) + new
    return new

# One plan per tab: lines to replace (or remove), lines to add above an anchor, lines to move.
plans = {}; skipped = []; undecided = []
for id_, it in items.items():
    d = dec.get(id_)
    if not d: undecided.append(id_); continue
    if not isinstance(d, dict) or d.get("status") not in ("approved", "modified", "rejected"): settings.die(f"unknown status for {id_} in {DECF}: {json.dumps(d)[:80]}")
    if d["status"] == "rejected": skipped.append(id_); continue
    if it["tab"] not in man["tabs"]: settings.die(f"{MAN} lists {id_} under a page it does not describe ({it['tab']!r}): build the page again")
    tabId = man["tabs"][it["tab"]][1]
    plan = plans.setdefault(tabId, {"docId": DOC, "tabId": tabId, "replace": [], "inserts": [], "_tab": man["tabs"][it["tab"]][0]})
    ok = d["status"] == "approved"
    if it["kind"] in ("insert_before", "append"):
        text = it["after"] if ok else d.get("text", "").strip()
        if not text: settings.die(f"the decision for {id_} is \"your version\" but carries no text")
        m = re.match(r"^Meta (title|description) \(\d+ characters\): ", it["after"])
        if m and not re.match(r"^Meta (title|description)", text):
            body = text; text = f"Meta {m.group(1)} ({len(body)} characters): {body}"   # the reviewer typed the bare value; put the label back
        plan["inserts"].append({"anchor": it["before"], "text": text, "_id": id_, "_status": d["status"], "_end": it["kind"] == "append"})
        continue
    if it["kind"] == "move":
        if not it.get("to") and not it.get("to_end"): settings.die(f"{MAN}: the move {id_} has no destination: build the page again")
        text = it["after"] if ok else typed(it, d)
        plan["replace"].append({"find": it["before"], "replace": S["remove_marker"], "_id": id_, "_status": d["status"], "_gone": True, "_move": True})
        plan["inserts"].append({"anchor": it["to"], "text": text, "_id": id_, "_status": d["status"], "_move": it["before"], "_end": bool(it.get("to_end"))})
        continue
    gone = ok and it["kind"] == "remove"
    new = S["remove_marker"] if gone else (it["after"] if ok else typed(it, d))
    find = it["before"]
    if TRIM and new and not FILE:
        a, b = find, new; i = 0
        while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
        i = a.rfind(" ", 0, i) + 1 if i < len(a) and i < len(b) else i   # back off to a word boundary
        j = 0
        while j < min(len(a) - i, len(b) - i) and a[-1 - j] == b[-1 - j]: j += 1
        k = a.find(" ", len(a) - j) if j else -1; j = len(a) - k if (j and k >= 0) else 0   # forward to a word boundary (keeps trailing punctuation inside the edit)
        find = a[i:len(a) - j]; new = b[i:len(b) - j]
        if not find.strip(): find, new = a, b
    plan["replace"].append({"find": find, "replace": new, "_id": id_, "_status": d["status"], "_gone": gone})

print(f"decided: {len(items)-len(undecided)}/{len(items)}  to write: {sum(len([r for r in p['replace'] if not r.get('_move')])+len(p['inserts']) for p in plans.values())}  rejected (no write): {len(skipped)}  undecided: {len(undecided)}")
if undecided: print("undecided:", ", ".join(undecided))
for tabId, p in plans.items():
    print(f"\n== {p['_tab']} ({tabId})")
    for r in p["replace"]:
        if r.get("_move"): continue
        print(f"  [{r['_status']:8}] {r['_id']}: {r['find'][:60]!r} -> " + ("(line removed)" if FILE and r["_gone"] else repr(r['replace'][:80])))
    for r in p["inserts"]:
        dest = "the end of the page" if r.get("_end") else f"above {r['anchor'][:40]!r}"
        if r.get("_move"): print(f"  [{r['_status']:8}] {r['_id']}: MOVE {r['_move'][:40]!r} to {dest}" + ("" if r["text"] == r["_move"] else f" as {r['text'][:60]!r}"))
        elif r.get("_end"): print(f"  [{r['_status']:8}] {r['_id']}: ADD at {dest}: {r['text'][:90]!r}")
        else: print(f"  [{r['_status']:8}] {r['_id']}: INSERT before {r['anchor'][:40]!r}: {r['text'][:90]!r}")

# Lines that move together (same destination) but were not all approved: say so, since the result may read oddly.
groups = {}
for it in man["items"]:
    if it.get("kind") == "move": groups.setdefault((it["tab"], "\x00end" if it.get("to_end") else it.get("to", "")), []).append(it)
for (tab, to), group in groups.items():
    going = [it for it in group if (dec.get(it["id"]) or {}).get("status") in ("approved", "modified")]
    staying = [it for it in group if it not in going]
    if going and staying:
        state = lambda it: (dec.get(it["id"]) or {}).get("status") or "undecided"
        print(f"\nnote: {len(group)} lines were proposed to move together to " + ("the end of the page" if to == "\x00end" else f"above {to[:50]!r}") + f": {len(going)} approved, {len(staying)} not.")
        print("  moving:        " + "; ".join(f"{it['id']} {it['before'][:50]!r}" for it in going))
        print("  left in place: " + "; ".join(f"{it['id']} {it['before'][:50]!r} ({state(it)})" for it in staying))
        print("  Check with the reviewer that the result reads right: a heading can arrive without its lines, or lines without their heading.")

problems = []   # everything that would stop a write; found the same way in a dry run and with --go

# ---- files, web pages, pasted text: build the revised copy in memory --------------------------------------
def splice(raw, old, new):
    """Put the changed words of a paragraph into its original text, keeping the line breaks around the words that did not change."""
    rt = [(m.start(), m.end()) for m in re.finditer(r"\S+", raw)]; ot, nt = old.split(), new.split()
    if [raw[a:b] for a, b in rt] != ot or not nt: return new
    p = 0
    while p < min(len(ot), len(nt)) and ot[p] == nt[p]: p += 1
    s = 0
    while s < min(len(ot), len(nt)) - p and ot[-1 - s] == nt[-1 - s]: s += 1
    mid = " ".join(nt[p:len(nt) - s])
    if p < len(ot) - s:   # some of the old words are replaced
        a, b = rt[p][0], rt[len(ot) - s - 1][1]
        if mid: return raw[:a] + mid + raw[b:]
        if s: b = rt[len(ot) - s][0]   # words only removed: take the gap with them
        elif p: a = rt[p - 1][1]
        return raw[:a] + raw[b:]
    if p == 0: return mid + " " + raw   # words only added
    a = rt[p - 1][1]
    return raw[:a] + " " + mid + raw[a:]

def revise(tabId, p):
    """Return (file name, revised text, paragraph count, change-list lines) for one tab, adding to problems on any conflict."""
    pj = f"dumps/{tabId}.json"; tj = f"dumps/{tabId}.txt"
    if os.path.exists(pj): P = [q["text"] for q in settings.read_json(pj)["paras"] if q["text"].strip()]
    elif os.path.exists(tj): P = [l for l in open(tj, encoding="utf-8").read().replace("\x0b", "\n").split("\n") if l.strip()]
    else: problems.append(f"the current text for {tabId} is missing ({tj}): run new_workspace.py again"); return None
    def at(line, id_, prefix=False):
        hits = [k for k, l in enumerate(P) if l.strip() == line.strip()]   # an exact full line wins
        if len(hits) != 1: hits = [k for k, l in enumerate(P) if (l.startswith(line) if prefix else line in l)]
        if len(hits) != 1: problems.append(f"{id_}: its line matches {len(hits)} lines of the current text (need 1): {line[:70]!r}"); return None
        return hits[0]
    ins = {}; rem = {}; rep = {}; touched = {}; log = []
    for r in p["inserts"]:
        k = len(P) if r.get("_end") else at(r["anchor"], r["_id"], prefix=True)   # len(P): after the last line
        if k is None: continue
        origin = [x for x, l in enumerate(P) if l.strip() == r["_move"].strip()] if r.get("_move") else []
        ins.setdefault(k, []).append((r["text"], origin[0] if len(origin) == 1 else None))   # a moved line remembers where it came from
        if r.get("_end"): log += ([f"- Move: {r['_move']}", "  To the end of the page"] + ([] if r["text"] == r["_move"] else [f"  As: {r['text']}"]) if r.get("_move") else ["- Add at the end of the page:", f"  {r['text']}"]) + [""]
        elif r.get("_move"): log += [f"- Move: {r['_move']}", f"  To above: {P[k]}"] + ([] if r["text"] == r["_move"] else [f"  As: {r['text']}"]) + [""]
        else: log += [f"- Add above “{r['anchor'][:80]}”:", f"  {r['text']}", ""]
    for r in p["replace"]:
        k = at(r["find"], r["_id"])
        if k is None: continue
        if k in rem or (r["_gone"] and k in touched): problems.append(f"{r['_id']} and {touched[k]} both change the same line: {P[k][:70]!r}"); continue
        cur = rep.get(k, P[k])
        if r["_gone"]:
            rem[k] = r["_id"]; touched[k] = r["_id"]
            if not r.get("_move"): log += [f"- Remove: {P[k]}", ""]
            continue
        if cur.count(r["find"]) != 1: problems.append(f"{r['_id']} and {touched.get(k, 'another edit')} both change the same line: {P[k][:70]!r}"); continue
        rep[k] = cur.replace(r["find"], r["replace"], 1); touched[k] = r["_id"]
        log += [f"- Change: {cur}", f"  To: {rep[k]}", ""]
    ext = ".md" if str(SRC.get("ref", "")).lower().endswith((".md", ".markdown")) else ".txt"
    sj = f"dumps/{tabId}.src.json"
    src = settings.read_json(sj) if os.path.exists(sj) else None
    if not src or len(src.get("spans", [])) != len(P):
        # No source text to edit in place (.docx, .pdf, .html, a web page): one paragraph per block.
        out = []
        for k, line in enumerate(P):
            out += [t for t, _ in ins.get(k, [])]
            if k not in rem: out.append(rep.get(k, line))
        out += [t for t, _ in ins.get(len(P), [])]
        return f"revised/{tabId}{ext}", "\n\n".join(out) + "\n", len(out), log
    # Markdown and text: rebuild the source line by line, so every line nobody approved stays exactly as it was.
    text, spans = src["text"], src["spans"]; nl = "\r\n" if "\r\n" in text else "\n"
    lines = re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$", text)   # physical lines, each with its own line break
    starts = []; n = 0
    for l in lines: starts.append(n); n += len(l)
    def line_of(i):   # index of the physical line holding character i
        lo, hi = 0, len(starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if starts[mid] <= i: lo = mid
            else: hi = mid - 1
        return lo
    where = [(line_of(a), line_of(max(a, b - 1))) for a, b in spans]   # first and last line of each paragraph
    def gap_is_loose(k):   # is paragraph k set off from the one above by a blank line (for the first: from the one below)
        if k: between = lines[where[k - 1][1] + 1:where[k][0]]
        elif len(where) > 1: between = lines[where[0][1] + 1:where[1][0]]
        else: between = []
        return any(not l.strip() for l in between)
    def together(a, b):   # two new lines in a row sit with no blank line between them when ...
        if LIST.match(a[0]) and LIST.match(b[0]): return True   # ... both are list items, or
        return a[1] is not None and b[1] == a[1] + 1 and not gap_is_loose(b[1])   # ... they were neighbors with none between them before the move
    recs = []   # (kind, text): keep, blank, cut, new, or newblank
    def plain(l0, l1):
        for l in lines[l0:l1]: recs.append(("keep" if l.strip() else "blank", l))
    cursor = 0
    for k, (l0, l1) in enumerate(where):
        plain(cursor, l0); cursor = l1 + 1
        texts = ins.get(k, []); a, b = spans[k]; indent = text[starts[l0]:a]
        for j, (t, _) in enumerate(texts):
            recs.append(("new", indent + t + nl))
            if gap_is_loose(k) and not (j + 1 < len(texts) and together(texts[j], texts[j + 1])): recs.append(("newblank", nl))
        if k in rem:
            for l in lines[l0:l1 + 1]: recs.append(("cut", l))
        elif k in rep:
            end = starts[l1] + len(lines[l1])
            for l in re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$", indent + splice(text[a:b], P[k], rep[k]) + text[b:end]): recs.append(("keep", l))
        else: plain(l0, l1 + 1)
    texts = ins.get(len(P), [])   # lines that go after the last line
    if texts:
        last = len(where) - 1
        loose = gap_is_loose(last) if last > 0 else True   # set the new lines off the way the last line is set off
        indent = "" if loose else text[starts[where[last][0]]:spans[last][0]]
        for j, (t, _) in enumerate(texts):
            if loose and not (j > 0 and together(texts[j - 1], texts[j])): recs.append(("newblank", nl))
            recs.append(("new", indent + t + nl))
        if not re.search(r"(\r\n|\r|\n)$", text): recs[-1] = ("new", recs[-1][1][:-len(nl)])   # the file did not end with a line break: keep it so
    plain(cursor, len(lines))
    # Where lines were cut, tidy the blank lines around the cut: none at the top or bottom of the file, one stretch elsewhere.
    out = []; i = 0
    def emit(t):
        if out and not out[-1].endswith(("\n", "\r")): out.append(nl)   # the source's last line had no line break and something now follows it
        out.append(t)
    while i < len(recs):
        if recs[i][0] not in ("cut", "blank", "newblank"): emit(recs[i][1]); i += 1; continue
        j = i
        while j < len(recs) and recs[j][0] in ("cut", "blank", "newblank"): j += 1
        group = recs[i:j]
        if not any(kind == "cut" for kind, _ in group): [emit(t) for _, t in group]
        elif out and j < len(recs):   # between two lines that stay: keep the first stretch of blank lines, if there was one
            first = next((x for x, (kind, _) in enumerate(group) if kind != "cut"), None)
            if first is not None:
                x = first
                while x < len(group) and group[x][0] != "cut": emit(group[x][1]); x += 1
        i = j
    return f"revised/{tabId}{ext}", "".join(out), len(P) - len(rem) + sum(len(v) for v in ins.values()), log

# ---- Google Docs: rehearse the write against the last read of the doc --------------------------------------
def rehearse(tabId, p):
    """Split a tab's plan into the three writes --go makes, checking each against the text as it will stand."""
    tj = f"dumps/{tabId}.txt"
    if not os.path.exists(tj): problems.append(f"the last read of tab {tabId} is missing ({tj}): run new_workspace.py again"); return [], [], []
    T = open(tj, encoding="utf-8").read().replace("\x0b", "\n")
    anchors = {x["anchor"] for x in p["inserts"]}
    first = [r for r in p["replace"] if r.get("_move") and r["find"] not in anchors]   # moved lines leave before their copy arrives
    last = [r for r in p["replace"] if r not in first]
    def swap(batch):
        nonlocal T
        for r in batch:
            n = T.count(r["find"])
            if n != 1: problems.append(f"{r['_id']}: its text would be found {n} times in the doc at that point (need 1): {r['find'][:70]!r}")
        for r in batch:
            if T.count(r["find"]) == 1: T = T.replace(r["find"], r["replace"], 1)
    swap(first)
    L = T.split("\n"); spots = []
    for x in p["inserts"]:
        if x.get("_end"): problems.append(f"{x['_id']}: a line cannot be added after the last line of a Google Doc tab from here: place it above an existing line, or put it in the page's notes"); continue
        hits = [k for k, l in enumerate(L) if l.startswith(x["anchor"])]
        if len(hits) != 1: problems.append(f"{x['_id']}: the line it goes above matches {len(hits)} paragraphs (need 1): {x['anchor'][:70]!r}")
        else: spots.append((hits[0], x["text"]))
    for k, t in sorted(spots, key=lambda s: s[0], reverse=True): L.insert(k, t)
    T = "\n".join(L); swap(last)
    return first, p["inserts"], last

if FILE: results = [(t, revise(t, p)) for t, p in plans.items()]
else: results = [(t, rehearse(t, p)) for t, p in plans.items()]
if problems:
    print("\nCANNOT APPLY. Nothing was written:")
    for x in problems: print("  -", x)
    print("Fix the edits (or the decisions) and build the page again; if the source changed, run new_workspace.py again first.")
    sys.exit(1)
if not GO:
    print("\nDRY RUN: every check passed. Re-run with --go to write " + ("the revised copy to revised/ (the original is never edited)." if FILE else "to the doc.")); sys.exit(0)

if FILE:
    os.makedirs("revised", exist_ok=True)
    log = ["# Approved changes", ""]
    for tabId, (out, text, n, lines) in results:
        open(out, "w", encoding="utf-8", newline="").write(text); log += lines
        print(f"wrote {os.path.join(HERE, out)} ({n} paragraphs)")
    if not plans: log += ["No approved changes.", ""]
    open("revised/changes.md", "w", encoding="utf-8").write("\n".join(log) + "\n"); print(f"wrote {os.path.join(HERE, 'revised/changes.md')}")
    sys.exit(0)

# Google Doc: approved lines are written into the doc in red. Plan files live in the system's temporary folder and are deleted.
if not os.path.isdir(os.path.join(GDOCS, "node_modules")): settings.die(f"Google Docs write-back is an optional extra that is not set up here (see google-docs.md). Run once: cd {GDOCS} && npm install")
def node(script, payload):
    fd, pf = tempfile.mkstemp(prefix="before-after-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(payload, f, ensure_ascii=False)
        r = subprocess.run(["node", os.path.join(GDOCS, script), pf], capture_output=True, text=True)
    except FileNotFoundError: settings.die("writing to a Google Doc needs Node.js, which is not installed here (see google-docs.md)")
    finally: os.unlink(pf)
    print(r.stdout.strip())
    if r.returncode: settings.die(f"the Google Doc write stopped in {script}; earlier steps may already be in the doc: " + " ".join(r.stderr.split())[-600:])
    return r
def body(tabId, batch):
    b = {"docId": DOC, "tabId": tabId, "replace": [{"find": r["find"], "replace": r["replace"]} for r in batch]}
    if TRIM: b["unbold"] = True
    return b
for tabId, (first, inserts, last) in results:
    p = plans[tabId]
    if first: print(f"\n-- marking moved lines in {p['_tab']}"); node("apply-red-edits.mjs", body(tabId, first))
    if inserts: print(f"\n-- inserting into {p['_tab']}"); node("insert-red-paras.mjs", {"docId": DOC, "tabId": tabId, "inserts": [{"anchor": x["anchor"], "text": x["text"]} for x in inserts]})
    if not last: continue
    print(f"\n-- writing {p['_tab']}"); node("apply-red-edits.mjs", body(tabId, last))
    if "--no-boldfix" in opt or not S["gdoc_bold_first_sentence"]: continue
    # House rule "gdoc_bold_first_sentence": the doc's bullets open with a bold label sentence, so re-bold it on each changed line.
    bold = [{"text": x["replace"], "label": (x["_id"].split("-") + [""])[1] not in ("h2", "sub", "eyebrow", "chip")} for x in last]
    node("fix-bold-labels.mjs", {"docId": DOC, "tabId": tabId, "items": bold})
