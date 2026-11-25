#!/usr/bin/env python3
"""new_workspace.py <workspace_dir> --source <file|-|link> [--title "Copy review"] [--set review] [--project <folder>] [--rules rules.json]

--source takes a local file (.docx .pdf .html .md .txt), - for text piped in, a web page link (needs network
access), or a Google Doc link or id (an optional extra, see google-docs.md). --doc <googleDocId> also works.

Creates a before/after review workspace. Everything the review needs lives in this one folder:
  <workspace>/review.json     settings read by the other scripts (source, project folder, sets, optional rules)
  <workspace>/dumps/          the exact current text (one "tab" called page; a Google Doc has one per tab)
  <workspace>/<items>/        empty; make_items.py fills it
  <workspace>/BRIEF.md        the item-writing brief, with the guideline files to read first
  <workspace>/source.md       the pasted text, when --source is -
The source is read and every setting is checked before anything is created: on an error nothing is written.
Running it again on an existing workspace re-reads the source and adds the set if missing; nothing else is
overwritten. --project names the user's project folder, whose .claude/house-rules/ files apply (default: the
folder this is run from); the workspace remembers it for the later steps. --rules FILE copies a house-rules
JSON (keys listed in settings.py) into review.json for this review only. With --no-dump nothing is read:
write dumps/<id>.txt (one paragraph per line), dumps/<id>.json and dumps/index.json yourself. Other options:
--items <dir> (default items), --port <n> (default 8199, used only by the optional local server).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True   # leave no cache files in the skill folder
import ingest
import settings

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(SKILL_DIR, "scripts")
GDOCS = os.path.join(SKILL_DIR, "gdocs"); DUMP_TOOL = os.path.join(GDOCS, "dump-all-tabs-paras.mjs")
pos, opt = settings.args(__doc__, values=("--source", "--doc", "--set", "--title", "--items", "--port", "--rules", "--project"), switches=("--no-dump",))
if len(pos) != 1 or (not opt.get("--doc") and not opt.get("--source") and "--no-dump" not in opt): settings.die(__doc__.strip())
WS = os.path.abspath(os.path.expanduser(pos[0]))
if os.path.isfile(WS): settings.die(f"the workspace must be a folder, and {WS} is a file")
NO_DUMP = "--no-dump" in opt

# 1. Check everything first. Nothing is created until the source and the settings are known to be good.
src = opt.get("--source") or opt.get("--doc")
kind, ref = ingest.kind_of(src) if src else ("none", "")
existing = settings.read_review(WS) if os.path.exists(os.path.join(WS, "review.json")) else None
project = settings.project_dir(WS if existing else None, opt.get("--project"))
rules = None
if opt.get("--rules"):
    rf = os.path.abspath(os.path.expanduser(opt["--rules"]))
    rules = settings.read_json(rf, "rules file"); settings.check_layer(rules, rf)
    rules = settings.absolute(rules, os.path.dirname(rf))
try: port = int(opt.get("--port", "8199"))
except ValueError: settings.die(f"--port needs a number, not {opt['--port']!r}")
setn = opt.get("--set", "review"); title = opt.get("--title", "Copy review"); items = opt.get("--items", "items")
if not all(c.isalnum() or c in "-_" for c in setn) or not setn: settings.die(f"a set name uses letters, digits, - and _ only, not {setn!r}")
if os.path.isabs(items) or ".." in items.split(os.sep): settings.die(f"--items names a folder inside the workspace, not {items!r}")

cfg = existing or {"docId": "", "port": port, "id": uuid.uuid4().hex[:8], "sets": {}}
doc = ref if kind == "gdoc" else ""
if doc: cfg["docId"] = doc
cfg["project"] = project
if rules: cfg["rules"] = {**(cfg.get("rules") or {}), **rules}
source_kind = kind if src else cfg.get("source", {}).get("kind", "gdoc" if cfg.get("docId") else "none")

pasted = None; read = None; tmp = None
if not NO_DUMP and kind in ("url", "file", "stdin"):
    read = ingest.read(kind, ref)
    if kind == "stdin": pasted = read["text"]; kind, ref = "file", os.path.join(WS, "source.md"); read["title"] = "Pasted text"
elif not NO_DUMP and source_kind == "gdoc":
    if not cfg.get("docId"): settings.die("this workspace has no Google Doc id: pass --source with the doc's link")
    if not os.path.isdir(os.path.join(GDOCS, "node_modules")): settings.die(f"Google Docs is an optional extra that is not set up here (see google-docs.md). Without it, paste the doc's text or export it as .docx and pass that file. To set it up, run once: cd {GDOCS} && npm install")
    tmp = tempfile.mkdtemp(prefix="before-after-")
    try: r = subprocess.run(["node", DUMP_TOOL, cfg["docId"], tmp], capture_output=True, text=True)
    except FileNotFoundError: shutil.rmtree(tmp, ignore_errors=True); settings.die("reading a Google Doc needs Node.js, which is not installed here: paste the doc's text or export it as .docx instead")
    if r.returncode: shutil.rmtree(tmp, ignore_errors=True); settings.die("could not read the Google Doc (see google-docs.md): " + " ".join(r.stderr.split())[-600:])
    gdoc_log = r.stdout.strip()[-1200:]
if src: cfg["source"] = {"kind": kind, "ref": ref}
cfg.setdefault("source", {"kind": source_kind, "ref": cfg.get("docId", "")})
cfg["sets"].setdefault(setn, {"items": items, "out": f"{setn}-review.html", "manifest": f"review-manifest-{setn}.json", "title": title,
    "intro": "", "empty": f"No changes proposed for this {'tab' if cfg['source']['kind'] == 'gdoc' else 'page'}.", "notes_label": "Not expressible as a line edit (for discussion):", "order": []})
items = cfg["sets"][setn].get("items", items)

# The merged settings, as the later steps will see them, with this run's rules included.
probe = tempfile.mkdtemp(prefix="before-after-")
try:
    json.dump(cfg, open(os.path.join(probe, "review.json"), "w", encoding="utf-8"))
    S = settings.load(probe, project, review_name=opt.get("--rules") and os.path.abspath(os.path.expanduser(opt["--rules"])) or os.path.join(WS, "review.json"))
finally: shutil.rmtree(probe, ignore_errors=True)
settings.need_files(S, theme=True, guides=True)

# 2. Everything checked: write.
os.makedirs(os.path.join(WS, items), exist_ok=True); os.makedirs(os.path.join(WS, "dumps"), exist_ok=True); os.chdir(WS)
if pasted is not None: open("source.md", "w", encoding="utf-8", newline="").write(pasted)
json.dump(cfg, open("review.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
if not os.path.exists("BRIEF.md"):
    guides = settings.rule_files(S) + [g for g in S["guidelines_files"] if g not in settings.rule_files(S)]
    listing = "\n".join(f"   - `{g}`" for g in guides) or "   - No guideline files are set. Use the rules given in the conversation or in an attached style guide. With neither, propose only edits whose reason can be stated plainly: clarity, length, accuracy, consistency."
    brief = open(os.path.join(SKILL_DIR, "brief-template.md"), encoding="utf-8").read().replace("{{GUIDELINES_LIST}}", listing).replace("{{SCRIPTS}}", SCRIPTS).replace("{{WORKSPACE}}", WS)
    open("BRIEF.md", "w", encoding="utf-8").write(brief)
if read: ingest.write(read, "dumps")
elif tmp:
    for f in os.listdir(tmp): shutil.move(os.path.join(tmp, f), os.path.join("dumps", f))
    shutil.rmtree(tmp, ignore_errors=True); print(gdoc_log)
idx = settings.read_json("dumps/index.json") if os.path.exists("dumps/index.json") else []
print(f"\nworkspace {WS}\n  set '{setn}' -> {cfg['sets'][setn]['out']}  items dir: {items}\n  project (house rules): {project}\n  tabs dumped: {len(idx)}")
for t in idx[:60]: print(f"   {t['id']:16} {t.get('paras',''):>4} paras  {t['title']}")
print(f"\nnext: read {os.path.join(WS, 'dumps', '<tab>.txt')} and {os.path.join(WS, 'BRIEF.md')}, write the spec as {os.path.join(WS, 'spec.json')} (format at the top of make_items.py), then:\n  python3 {os.path.join(SCRIPTS, 'make_items.py')} {WS} {os.path.join(WS, 'spec.json')}")
