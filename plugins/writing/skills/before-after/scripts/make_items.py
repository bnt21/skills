#!/usr/bin/env python3
"""make_items.py <workspace> [<spec.json>] [--set <set>] [--project <folder>] : turn an edit spec into validated review items.

The spec defaults to <workspace>/spec.json, which is where it belongs. One file, one or more pages:
{
 "items_dir": "items",                      # optional, default "items"
 "pages": [
  {"slug": "lamp", "tab": "page", "title": "Desk lamp product page",
   "label": "Lamp",                                                  # optional tab label on the review page
   "kws": [["led desk lamp", 2400, 18, 5200, "primary"]],            # optional evidence table shown above the items
   "kws_headers": ["Term", "Searches per month", "Difficulty", "Traffic potential", "Role on this page"],   # optional
   "kws_source": "Keyword tool export, US, March 2025",              # optional caption under the table
   "notes": ["free-text notes shown under the items"],               # optional
   "plan": [{"group": "Before launch", "items": [{"id": "lamp-todo-1", "text": "Confirm the warranty length", "who": "Product lead"}]}],   # optional to-dos with no copy
   "edits": [
     {"kind": "replace", "anchor": "H2: Learn what it can do.", "new": "H2: What the desk lamp does.", "why": "..."},
     {"kind": "swap",    "anchor": "Sub: The lamp keeps", "old": "keeps your desk bright", "new": "lights a full desk", "why": "..."},
     {"kind": "remove",  "anchor": "Card 3 (Old model):", "why": "..."},
     {"kind": "insert",  "anchor": "CTA (primary): Buy now", "new": "Body: Ships in two days.", "why": "..."},
     {"kind": "move",    "anchor": "Card 2: Five-year warranty.", "above": "Card 1: Dims to 1%.", "why": "..."},
     {"kind": "insert",  "after_last": true, "new": "CTA (secondary): Compare all lamps", "why": "..."},
     {"kind": "meta",    "anchor": "H1: Light that follows your work.", "title": "60 characters or fewer", "desc": "155 characters or fewer"}
   ]}
 ]
}
"tab" is the id of the text being edited: "page" for a file, web page, or pasted text; the tab id from
dumps/index.json for a Google Doc. "anchor" is the START of a line and must match exactly one line of
<workspace>/dumps/<tab>.txt (the exact current text).
  replace   needs the full new line in "new".
  swap      replaces the fragment "old" with "new" inside the line.
  remove    strikes the line.
  insert    adds the line "new" above the anchor line (to add a section, insert its lines above the heading
            of the section that follows, in reading order).
  move      takes the anchor line out and puts it above the line that starts with "above". It is one item,
            so the reviewer approves or rejects the whole move. Add "new" to reword the line as it moves.
            To move a section, move its heading and each of its lines, in order, above the same line.
  "after_last": true   on an insert (in place of "anchor") or a move (in place of "above") puts the line after
            the last line of the page: a closing call to action, or a section moved to the end.
A line takes one change: one of replace, swap, remove, or move. Two of them on the same line are refused; to
reword a line as it moves give the move a "new", and fold two swaps into one replace.
  meta      adds "Meta title" / "Meta description" lines above the anchor.
Ids are "<slug>-<n>" in list order; an edit may carry its own "id" (any kind but meta), which is how a
second try after feedback gets "<old id>-v2" without renumbering the rest.
Output: <workspace>/<items_dir>/<slug>.json for every page, written only when every page passes validation.
New slugs are added to the set's tab order in review.json (the only set that uses that items folder, or the
one named with --set). Exit code 0 means every item passed and the files were written, 1 means an item
failed validation and nothing was written, 2 means the spec could not be read or applied.
"""
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True   # leave no cache files in the skill folder
import settings
import validate_items

pos, opt = settings.args(__doc__, values=("--project", "--set"))
if not 1 <= len(pos) <= 2: settings.die(__doc__.strip())
WS = os.path.abspath(os.path.expanduser(pos[0])); CFG = settings.read_review(WS)
SPEC_PATH = os.path.abspath(os.path.expanduser(pos[1])) if len(pos) > 1 else os.path.join(WS, "spec.json")
SPEC = settings.read_json(SPEC_PATH, "spec")
S = settings.load(WS, opt.get("--project")); os.chdir(WS)
if not isinstance(SPEC, dict) or not isinstance(SPEC.get("pages"), list) or not SPEC["pages"]: settings.die(f"the spec needs a \"pages\" list with at least one page: {SPEC_PATH}")
ITEMS_DIR = SPEC.get("items_dir", "items")
if not isinstance(ITEMS_DIR, str) or os.path.isabs(ITEMS_DIR) or ".." in ITEMS_DIR.split("/"): settings.die("\"items_dir\" names a folder inside the workspace")
TITLE_MAX, DESC_MAX = S["meta_title_max"], S["meta_desc_max"]   # search results cut titles near 60 characters and descriptions near 155
CHANGES = ("replace", "swap", "remove", "move")   # kinds that change the anchor line itself
NEEDS = {"replace": ("new",), "swap": ("old", "new"), "remove": (), "insert": ("new",), "move": ("above",), "meta": ()}

def lines(tab):
    p = f"dumps/{tab}.txt"
    if not os.path.exists(p): settings.die(f"no current text for {tab}: {os.path.join(WS, p)} is missing (run new_workspace.py first)")
    return open(p, encoding="utf-8").read().replace("\x0b", "\n").split("\n")

def find(tab, prefix, who="anchor"):
    exact = [l.strip() for l in lines(tab) if l.strip() == prefix.strip()]
    if len(exact) == 1: return exact[0]   # an exact full line wins over prefix matches ("Sub:" left empty)
    hits = [l.strip() for l in lines(tab) if l.strip().startswith(prefix)]
    if len(hits) != 1: settings.die(f"{tab}: {who} {prefix!r} matched {len(hits)} lines (need exactly 1)")
    return hits[0]

def mark(before, after):
    """after_html: <mark> around the changed span, expanded to word boundaries."""
    a, b = before, after; i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
    i = a.rfind(" ", 0, i) + 1 if i < len(b) else i
    j = 0
    while j < min(len(a) - i, len(b) - i) and a[-1 - j] == b[-1 - j]: j += 1
    k = b.find(" ", len(b) - j) if j else -1
    j = len(b) - k if (j and k >= 0) else 0
    return html.escape(b[:i]) + "<mark>" + html.escape(b[i:len(b) - j]) + "</mark>" + html.escape(b[len(b) - j:])

def heads(tab):
    """Texts of heading paragraphs from the tab's paragraph dump."""
    p = f"dumps/{tab}.json"
    if not os.path.exists(p): return set()
    return {q["text"].strip() for q in json.load(open(p, encoding="utf-8"))["paras"] if q.get("style", "").startswith("HEADING") or q.get("style") == "TITLE"}

def section_for(tab, line):
    sec = "Top of page"; H = heads(tab)
    for l in lines(tab):
        s = l.strip()
        if s.startswith("Section ") or s in H: sec = s
        if s == line: return sec
    return sec

def last_section(tab):
    """The section the page's last line sits in."""
    last = [l.strip() for l in lines(tab) if l.strip()]
    return section_for(tab, last[-1]) if last else "Top of page"

built = []
for pn, page in enumerate(SPEC["pages"], 1):
    if not isinstance(page, dict): settings.die(f"page {pn} in the spec is not a {{...}} entry")
    for k in ("slug", "tab", "title"):
        if not isinstance(page.get(k), str) or not page[k]: settings.die(f"page {pn} in the spec needs \"{k}\"")
    tab, slug = page["tab"], page["slug"]; items = []; n = 0; changed = {}
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", slug): settings.die(f"page {pn}: a slug uses letters, digits, - and _ only, not {slug!r}")
    if not isinstance(page.get("edits", []), list): settings.die(f"page {slug}: \"edits\" must be a list")
    for en, e in enumerate(page.get("edits", []), 1):
        where = f"page {slug}, edit {en}"
        if not isinstance(e, dict): settings.die(f"{where} is not a {{...}} entry")
        kind = e.get("kind")
        if kind not in NEEDS: settings.die(f"{where}: unknown kind {kind!r} (use replace, swap, remove, insert, move, or meta)")
        at_end = e.get("after_last") is True   # the line goes after the last line of the page
        if at_end and (CFG.get("source") or {}).get("kind") == "gdoc": settings.die(f"{where}: \"after_last\" is not available for a Google Doc: place the line above an existing line, or put it in the page's notes")
        if "after_last" in e and (not at_end or kind not in ("insert", "move")): settings.die(f"{where}: \"after_last\" is true or left out, and only an insert or a move takes it")
        clash = "anchor" if kind == "insert" else "above"
        if at_end and e.get(clash): settings.die(f"{where} ({kind}) has both \"after_last\" and \"{clash}\": keep one")
        for k in ("anchor",) + NEEDS[kind]:
            if at_end and k == clash: continue
            if not isinstance(e.get(k), str) or not e[k]: settings.die(f"{where} ({kind}) needs \"{k}\"" + (" or \"after_last\": true" if k == clash and kind in ("insert", "move") else ""))
        line = "" if (at_end and kind == "insert") else find(tab, e["anchor"]); n += 1
        if kind in CHANGES:   # one change per line
            if line in changed: settings.die(f"page {slug}: edits {changed[line][0]} ({changed[line][1]}) and {en} ({kind}) both change the line {line[:70]!r}. A line takes one change: keep one, give a move a \"new\" to reword it, or fold two swaps into one replace")
            changed[line] = (en, kind)
        iid = e["id"] if e.get("id") and kind != "meta" else f"{slug}-{n}"   # "id" pins an id, e.g. "lamp-3-v2" for a second try
        if kind == "replace":
            after = e["new"]
            if after == line: settings.die(f"{iid}: new text equals the current line")
            items.append(dict(id=iid, section=section_for(tab, line), kind="replace", before=line, after=after, after_html=mark(line, after), why=e.get("why", "")))
        elif kind == "swap":
            if line.count(e["old"]) != 1: settings.die(f"{iid}: fragment {e['old']!r} occurs {line.count(e['old'])} times in the line (need 1)")
            after = line.replace(e["old"], e["new"], 1)
            items.append(dict(id=iid, section=section_for(tab, line), kind="replace", before=line, after=after, after_html=mark(line, after), why=e.get("why", "")))
        elif kind == "remove":
            items.append(dict(id=iid, section=section_for(tab, line), kind="remove", before=line, after="", after_html="<s>" + html.escape(line) + "</s>", why=e.get("why", "")))
        elif kind == "insert" and at_end:
            after = e["new"]
            items.append(dict(id=iid, section=last_section(tab), kind="append", before="", after=after, after_html="<mark>" + html.escape(after) + "</mark>", why=e.get("why", "")))
        elif kind == "insert":
            after = e["new"]
            items.append(dict(id=iid, section=section_for(tab, line), kind="insert_before", before=line, after=after, after_html="<mark>" + html.escape(after) + "</mark>", why=e.get("why", "")))
        elif kind == "move":
            dest = "" if at_end else find(tab, e["above"], "\"above\""); after = e.get("new") or line
            if dest == line: settings.die(f"{iid}: a line cannot move above itself")
            item = dict(id=iid, section=last_section(tab) if at_end else section_for(tab, dest), kind="move", before=line, to=dest, from_section=section_for(tab, line), after=after, after_html="<mark>" + html.escape(after) + "</mark>", why=e.get("why", ""))
            if at_end: item["to_end"] = True
            items.append(item)
        elif kind == "meta":
            if not e.get("title") and not e.get("desc"): settings.die(f"{where} (meta) needs \"title\", \"desc\", or both")
            for label, key, cap in (("title", "title", TITLE_MAX), ("description", "desc", DESC_MAX)):
                val = e.get(key)
                if not val: continue
                if len(val) > cap: settings.die(f"{iid}: meta {label} is {len(val)} chars (max {cap}): {val}")
                if key == "title" and any(re.search(r"\|\s*" + re.escape(name) + r"\s*$", val) for name in S["site_names"]): settings.die(f"{iid}: never append a site-name suffix to the title")
                text = f"Meta {label} ({len(val)} characters): {val}"
                items.append(dict(id=iid, section="Meta", kind="insert_before", before=line, after=text, after_html="<mark>" + html.escape(text) + "</mark>",
                                  why=e.get("why") or (f"Title tag {len(val)}/{TITLE_MAX} chars, primary term first." if key == "title" else f"Meta description {len(val)} chars (target ~{S['meta_desc_target']}, max {DESC_MAX}).")))
                if key == "title" and e.get("desc"): n += 1; iid = f"{slug}-{n}"
    out = dict(tab=tab, title=page["title"], slug=slug, items=items)
    for k in ("kws", "kws_headers", "kws_source", "notes", "plan"):
        if page.get(k): out[k] = page[k]
    built.append((f"{ITEMS_DIR}/{slug}.json", out, page.get("label") or page["title"]))

# Validate every page in memory. Files are written only when all of them pass.
results = [(path, out, validate_items.check_data(out, WS, S, path)) for path, out, _ in built]
failed = any(errs for _, _, (errs, _) in results)
if failed:
    for path, out, (errs, notes) in results:
        print(f"{out['slug']:16} {len(out['items']):3} items (not written)"); validate_items.report(path, errs, notes)
    print("nothing was written: fix the errors above and run this again"); sys.exit(1)
os.makedirs(ITEMS_DIR, exist_ok=True)
for path, out, (errs, notes) in results:
    tmp = path + ".tmp"; json.dump(out, open(tmp, "w", encoding="utf-8"), indent=1, ensure_ascii=False); os.replace(tmp, path)
    print(f"{out['slug']:16} {len(out['items']):3} items -> {path}")
for path, out, (errs, notes) in results: validate_items.report(path, errs, notes)

# Add new pages to the tab order of the set that shows this items folder.
users = [k for k, v in CFG["sets"].items() if isinstance(v, dict) and v.get("items", "items") == ITEMS_DIR]
setn = opt.get("--set") or (users[0] if len(users) == 1 else None)
if opt.get("--set") and setn not in CFG["sets"]: settings.die(f"review.json has no set named {setn!r} (it has: {', '.join(CFG['sets']) or 'none'}); the items were written")
if setn:
    order = CFG["sets"][setn].setdefault("order", []); have = {x[0] for x in order if isinstance(x, list) and x}
    new = [[out["slug"], label] for _, out, label in built if out["slug"] not in have]
    if new:
        order.extend(new); json.dump(CFG, open("review.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print(f"added to the '{setn}' tabs: " + ", ".join(s for s, _ in new))
else:
    print(f"note: {len(users)} sets show the '{ITEMS_DIR}' folder, so no tab order was changed. Add the pages to a set's \"order\" in review.json, or pass --set <set>.")
others = sorted(f for f in os.listdir(ITEMS_DIR) if f.endswith(".json") and f"{ITEMS_DIR}/{f}" not in {p for p, _, _ in built})
if others: print(f"also in {ITEMS_DIR}/ from earlier runs: " + ", ".join(others) + " (delete any that this spec replaces)")
