#!/usr/bin/env python3
"""feedback.py [<manifest.json>] <decisions.json> : list every rejected item whose reviewer asked for another try.

Output: one block per item (id, page, section, the current line, the rejected proposal, the reviewer's
feedback), newest first. The decisions file is the one the review page exports (it carries its own
manifest) or the one kept in the workspace as decisions-<set>.json (the manifest beside it is used), so
the first argument can nearly always be left out. An item that a later
try has already replaced ("lamp-3" once "lamp-3-v2" is on the page) is skipped.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True   # leave no cache files in the skill folder
import settings

pos, opt = settings.args(__doc__)
if not 1 <= len(pos) <= 2: settings.die(__doc__.strip())
data = settings.read_json(pos[-1], "decisions file")
man = settings.read_json(pos[0], "manifest") if len(pos) > 1 else (data.get("manifest") if isinstance(data, dict) else None)
if not isinstance(data, dict) or not isinstance(data.get("decisions"), dict): settings.die(f"{pos[-1]} is not a decisions file: it needs a \"decisions\" entry, as the review page exports it")
if man is None and len(pos) == 1:   # a decisions file kept in the workspace: the manifest sits beside it
    m = re.fullmatch(r"decisions-(.+)\.json", os.path.basename(pos[0]))
    beside = os.path.join(os.path.dirname(os.path.abspath(pos[0])), f"review-manifest-{m.group(1)}.json") if m else ""
    if beside and os.path.isfile(beside): man = settings.read_json(beside, "manifest")
if not isinstance(man, dict) or not isinstance(man.get("items"), list): settings.die("this decisions file carries no manifest and none sits beside it: pass the review-manifest file first")
dec = data["decisions"]
items = {i["id"]: i for i in man["items"] if isinstance(i, dict) and "id" in i}

def parts(item_id):
    """("lamp-3", 2) for "lamp-3-v2"; a first try is version 1."""
    m = re.fullmatch(r"(.*)-v(\d+)", item_id)
    return (m.group(1), int(m.group(2))) if m else (item_id, 1)

tries = {}
for i in items: base, n = parts(i); tries[base] = max(tries.get(base, 0), n)
rows = [(d.get("at", ""), k, d["feedback"]) for k, d in dec.items() if isinstance(d, dict) and d.get("status") == "rejected" and d.get("feedback")]
shown = 0
for at, k, fb in sorted(rows, reverse=True):
    it = items.get(k)
    if not it:
        base, n = parts(k)
        if tries.get(base, 0) > n: continue   # a later try is already on the page
        print(f"== {k} (no longer in the manifest)\nFeedback: {fb}\n"); shown += 1
        continue
    shown += 1
    print(f"== {k}  [{it.get('tab', '')}] {it.get('section', '')}  ({str(at)[:16]})")
    print(f"Before:   {it.get('before', '')}")
    if it.get("kind") == "move": print("Move to: the end of the page" if it.get("to_end") else f"Move to above: {it.get('to', '')}")
    print(f"Proposed: {it.get('after', '')}")
    print(f"Feedback: {fb}\n")
if not shown:
    print("No feedback waiting.")
