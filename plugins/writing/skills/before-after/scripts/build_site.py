#!/usr/bin/env python3
"""build_site.py <workspace> [<set>] [--project <folder>] : build the before/after review page from <workspace>/<items dir>/*.json.

The page is one HTML file with its styles and script inside it. It needs no server and makes no network
requests: open it from disk. Decisions are kept in the browser, and the Export decisions button downloads
them as a JSON file and copies them to the clipboard. When the page is opened through serve_review.py it
also saves every click to disk.

Every items file is validated again before anything is built. If one fails, the errors are printed, nothing
is built, and the exit code is 1. <set> defaults to the workspace's only set.

Settings: <workspace>/review.json
  {"sets": {"<set>": {"items": "items", "out": "review.html", "manifest": "review-manifest-<set>.json",
    "title": "...", "intro": "...", "empty": "...", "notes_label": "...", "kws_source": "...",
    "keep_empty_pages": false,
    "order": [["slug", "Nav label"], ["__group", "Group label"], ...]}}}
"order" lists the pages in nav order; an entry whose slug starts with "__" is a group label. make_items.py
adds new pages to it. An items file that is not in the order is not shown, and the build says so. With no
order at all, every items file is shown in name order. A page with nothing to decide is left out of the nav
unless "keep_empty_pages" is true. House rules (settings.py) can add a theme CSS file, line labels, the
table headings, and the name used in the feedback labels.
"""
import html
import json
import os
import re
import sys
from collections import OrderedDict
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True   # leave no cache files in the skill folder
import settings
import validate_items

pos, opt = settings.args(__doc__, values=("--project",))
if not 1 <= len(pos) <= 2: settings.die(__doc__.strip())
WS = os.path.abspath(os.path.expanduser(pos[0])); CFG = settings.read_review(WS); SETS = CFG["sets"]
S = settings.load(WS, opt.get("--project")); settings.need_files(S); os.chdir(WS)
def esc(s): return html.escape(s)
SET = pos[1] if len(pos) > 1 else (next(iter(SETS)) if len(SETS) == 1 else None)
if SET is None: settings.die(f"this workspace has {len(SETS)} sets ({', '.join(SETS) or 'none'}): name the one to build")
if SET not in SETS or not isinstance(SETS[SET], dict): settings.die(f"review.json has no set named {SET!r} (it has: {', '.join(SETS) or 'none'})")
C = SETS[SET]
GDOC = (CFG.get("source") or {"kind": "gdoc" if CFG.get("docId") else "none"}).get("kind") == "gdoc"
C.setdefault("manifest", f"review-manifest-{SET}.json"); C.setdefault("intro", ""); C.setdefault("empty", f"No changes proposed for this {'tab' if GDOC else 'page'}."); C.setdefault("notes_label", "Not expressible as a line edit (for discussion):")
C.setdefault("items", "items"); C.setdefault("out", f"{SET}-review.html"); C.setdefault("title", "Copy review")
for k in ("manifest", "intro", "empty", "notes_label", "items", "out", "title"):
    if not isinstance(C[k], str): settings.die(f"\"{k}\" of set {SET!r} in review.json must be text in quotes")
ORDER = C.get("order") or []
if not isinstance(ORDER, list) or not all(isinstance(x, (list, tuple)) and len(x) == 2 and all(isinstance(y, str) for y in x) for x in ORDER): settings.die(f"\"order\" of set {SET!r} in review.json must look like [[\"slug\", \"Tab label\"], ...]")
ORDER = [tuple(x) for x in ORDER]
on_disk = sorted(f[:-5] for f in os.listdir(C["items"]) if f.endswith(".json")) if os.path.isdir(C["items"]) else []
def load_page(slug):
    return settings.read_json(f"{C['items']}/{slug}.json", "items file")
if not ORDER:   # no order given: every items file, in name order
    for slug in on_disk:
        d = load_page(slug)
        ORDER.append((slug, (d.get("title") if isinstance(d, dict) else None) or slug))
    if ORDER: print(f"no tab order is set for {SET!r}: showing every file in {C['items']}/ ({', '.join(on_disk)})")
listed = [slug for slug, _ in ORDER if not slug.startswith("__")]
unlisted = [f for f in on_disk if f not in listed]
if unlisted: print(f"note: not shown, because the set's \"order\" in review.json does not list them: " + ", ".join(f"{C['items']}/{f}.json" for f in unlisted) + " (add them to the order, or delete them if they are left over)")
gone = [slug for slug in listed if slug not in on_disk]
if gone: print("note: listed in the set's \"order\" but there is no items file: " + ", ".join(gone))
if not [slug for slug in listed if slug in on_disk]: settings.die(f"no items: run make_items.py first (set {SET!r} has no items file to show in {os.path.join(WS, C['items'])})")
# Validate again: a file that failed make_items.py, or was edited by hand since, must not reach the reviewer.
failed = 0
for slug in listed:
    if slug not in on_disk: continue
    path = f"{C['items']}/{slug}.json"; errs, notes = validate_items.check(path, WS, S)
    if errs: failed += 1; validate_items.report(path, errs, notes)
if failed:
    print(f"CHECK FAILED: {failed} items file(s) did not validate. Nothing was built. Fix the spec and run make_items.py again."); sys.exit(1)
NAME = S["assistant_name"]
pages = []
for slug, label in ORDER:
    if slug.startswith("__"): continue   # nav group label, not a page
    if slug not in on_disk: continue
    d = load_page(slug); d["label"] = label; d.setdefault("slug", slug); d.setdefault("title", label)
    if d.get("html"): d["_paras"] = []; d.setdefault("items", []); pages.append(d); continue   # free-form page (method notes, a map)
    if not C.get("keep_empty_pages") and not d["items"] and not d.get("plan"): continue   # nothing left to decide: off the nav
    paras = settings.read_json(f"dumps/{d['tab']}.json", "current text")["paras"]
    d["_paras"] = paras; pages.append(d)
BY = {p["slug"]: p for p in pages}
CSS = '''
/* Neutral light theme. Every color, the font, and the corner radius are variables, so a theme file (house rules: "theme_css") can restyle the page by redefining them. */
:root{--ink:#1F2328;--ink-2:#4A4F57;--ink-3:#5F6670;--line:#D8DADD;--bg:#FFFFFF;--bg-2:#F5F6F7;--brand:#1F2328;--hover:#5F6670;--link-line:underline;--btn:#1F2328;--btn-hover:#4A4F57;--on:#FFFFFF;--after-bg:#F4FBF5;--chg:#DCF3DE;--chg-ink:#1B6B2F;--cut:#FBE9E7;--cut-ink:#8A2E24;--ok:#477F52;--ok-bg:#BFE6C5;--no:#BC5245;--mod:#2977B4;--mod-bg:#D7E8F7;--radius:4px;--radius-s:2px;--font:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:var(--font);color:var(--ink);background:var(--bg);line-height:1.55;font-size:15px;font-variant-numeric:tabular-nums}
main{max-width:1180px;margin:0 auto;padding:0 32px 120px}
.top{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line)}
.topin{max-width:1180px;margin:0 auto;padding:14px 32px 0}
h1{font-size:22px;font-weight:500;letter-spacing:-0.01em;display:inline-block;margin-right:24px}
.bar{display:inline-flex;gap:20px;align-items:center;flex-wrap:wrap;font-size:13px;color:var(--ink-3);vertical-align:middle}
.bar b{color:var(--ink);font-weight:600;display:inline-block;min-width:3ch;text-align:right}
.saved{color:var(--chg-ink)}.err{color:var(--cut-ink)}
.ex{font:inherit;font-size:13px;line-height:1;padding:8px 12px;border-radius:var(--radius);border:1px solid var(--btn);background:var(--btn);color:var(--on);cursor:pointer}
.ex:hover{background:var(--btn-hover);border-color:var(--btn-hover)}
.ex:focus-visible{outline:2px solid var(--mod);outline-offset:2px}
.exbox{display:none;margin-top:12px;font-size:13px;color:var(--ink-2)}
.exbox.on{display:block}
.exbox textarea{min-height:120px;margin-top:8px;font-size:12px}
nav{display:flex;gap:2px;overflow-x:auto;margin-top:10px;scrollbar-width:thin}
nav a{flex:0 0 auto;padding:9px 12px 10px;font-size:13px;color:var(--ink-2);text-decoration:none;border-bottom:2px solid transparent;white-space:nowrap}
nav a:hover{color:var(--ink);background:var(--bg-2)}
nav a.on{color:var(--ink);border-bottom-color:var(--ink);font-weight:600}
nav a .n{font-size:11px;color:var(--ink-3);margin-left:5px}
nav a .n.done{color:var(--chg-ink)}
section.page{display:none;padding-top:36px}section.page.on{display:block}
.lede{color:var(--ink-2);max-width:760px;margin-bottom:28px}
.lede a{color:var(--brand);text-decoration:var(--link-line)}.lede a:hover{color:var(--hover)}
.empty{color:var(--ink-3);padding:24px 0}
h2{font-size:20px;font-weight:500;letter-spacing:-0.01em;margin:44px 0 14px}
h2:first-of-type{margin-top:0}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:28px}
.col{border:1px solid var(--line);border-radius:var(--radius);padding:20px 22px;background:var(--bg)}
.col.after{background:var(--after-bg)}
.label{font-size:11px;font-weight:600;letter-spacing:0.08em;text-transform:uppercase;color:var(--ink-3);margin-bottom:12px}
.col.after .label{color:var(--chg-ink)}
.ln{margin:8px 0}.ln b{font-weight:600}
.ln.same{color:var(--ink-3)}.ln.same b{color:var(--ink-2)}
.ln.gap{color:var(--ink-3);font-size:12px;border:1px dashed var(--line);border-radius:var(--radius);padding:6px 8px}
mark{background:var(--chg);color:inherit;border-radius:var(--radius-s);padding:0 2px}
s{background:var(--cut);color:var(--cut-ink);border-radius:var(--radius-s);padding:0 2px}
.why{grid-column:1 / -1;font-size:13px;color:var(--ink-2);background:var(--bg-2);border-radius:var(--radius);padding:12px 16px}
.why b{font-weight:600;color:var(--ink)}
.itm{position:relative;display:block}
.itm .ctl{display:none;position:absolute;left:0;bottom:100%;margin-bottom:8px;gap:4px;background:var(--bg);border:1px solid var(--line);border-radius:var(--radius);padding:3px;box-shadow:0 2px 8px rgba(0,0,0,.08);z-index:3;white-space:nowrap}
.itm .ctl::before{content:"";position:absolute;left:0;right:0;top:100%;height:12px}
.itm .ctl::after{content:"";position:absolute;left:14px;top:100%;border:6px solid transparent;border-top-color:var(--line)}
.itm:hover .ctl,.itm.open .ctl{display:inline-flex}
.ctl button{font:inherit;font-size:12px;line-height:1;padding:5px 9px;border-radius:var(--radius-s);border:1px solid transparent;background:transparent;color:var(--ink-2);cursor:pointer}
.ctl button:hover{background:var(--bg-2)}
.ctl .a.on{background:var(--ok);color:var(--on)}.ctl .r.on{background:var(--no);color:var(--on)}
.itm.approved mark{background:var(--ok-bg);outline:2px solid var(--ok);outline-offset:0}
.itm.rejected mark,.itm.rejected s{background:var(--cut);text-decoration:line-through;color:var(--cut-ink)}
.itm.modified mark{background:var(--mod-bg);outline:2px solid var(--mod);outline-offset:0}
.itm.approved s{outline:2px solid var(--ok)}
.tag{font-size:11px;color:var(--ink-3);margin-left:6px}
.itm.approved .tag::after{content:"approved";color:var(--ok)}
.itm.rejected .tag::after{content:"rejected";color:var(--no)}
.itm.modified .tag::after{content:"your version";color:var(--mod)}
.itm.feedback .tag::after{content:"__FEEDBACK_TAG__";color:var(--mod)}
.mod{display:none;margin:6px 0 2px;gap:6px;flex-direction:column}
.itm.rejected .mod,.itm.modified .mod{display:flex}
textarea{font:inherit;font-size:14px;width:100%;min-height:64px;padding:8px 10px;border:1px solid var(--line);border-radius:var(--radius);resize:vertical;background:var(--bg);color:var(--ink)}
.modrow{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:12px;color:var(--ink-3)}
.modrow button{font:inherit;font-size:12px;padding:5px 10px;border-radius:var(--radius-s);border:1px solid var(--line);background:var(--bg);color:var(--ink);cursor:pointer}
.modv{font-size:14px;color:var(--mod)}
.mv{font-size:11px;color:var(--ink-3);margin-left:6px}
.gone.approved s,.gone.modified s{outline:2px solid var(--ok)}
.gone.rejected s{background:transparent;color:inherit;text-decoration:none}
.gone.rejected .mv{display:none}
.notes{margin-top:40px;font-size:13px;color:var(--ink-2);border-top:1px solid var(--line);padding-top:16px}
.notes li{margin:6px 0 6px 18px}
.col.plan{margin-bottom:8px}
.col.plan .ln{margin:12px 0;padding-bottom:12px;border-bottom:1px solid var(--line)}
.col.plan .ln:last-child{border-bottom:none;padding-bottom:0}
.itm.todo mark{background:transparent;padding:0}
.itm.todo .who{font-size:12px;color:var(--ink-3);margin-left:8px;white-space:nowrap}
.itm.todo.approved mark{background:transparent;outline:none;color:var(--ink-3);text-decoration:line-through}
.itm.todo.rejected mark{background:transparent;outline:none;color:var(--ink-3);text-decoration:line-through}
.itm.todo.modified mark{background:transparent;outline:none}
.itm.todo.approved .tag::after{content:"done"}
.itm.todo.rejected .tag::after{content:"skipped"}
.itm.todo.modified .tag::after{content:"note"}
nav .grp{flex:0 0 auto;align-self:center;padding:0 10px 0 18px;margin-left:8px;border-left:1px solid var(--line);font-size:11px;font-weight:600;letter-spacing:0.08em;text-transform:uppercase;color:var(--ink-3);white-space:nowrap}
.ln.anchor{color:var(--ink-3);font-size:13px}.ln.anchor .cap{display:block;font-size:11px;letter-spacing:0.06em;text-transform:uppercase;color:var(--ink-3);margin-bottom:2px}
.kwwrap{overflow-x:auto;margin:0 0 28px}
table.kw{border-collapse:collapse;font-size:13px;min-width:640px}table.kw th,table.kw td{text-align:left;padding:6px 14px 6px 0;border-bottom:1px solid var(--line);vertical-align:top}
table.kw th{font-size:11px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:var(--ink-3)}table.kw td:nth-child(2),table.kw td:nth-child(3),table.kw td:nth-child(4){white-space:nowrap}
.kwsrc{font-size:12px;color:var(--ink-3);margin-top:8px;max-width:760px}
.method{max-width:820px}.method h3{font-size:16px;font-weight:500;letter-spacing:-0.01em;margin:28px 0 8px}.method p,.method li{font-size:14px;color:var(--ink-2)}.method li{margin:5px 0 5px 18px}.method b{color:var(--ink);font-weight:600}
.method table{border-collapse:collapse;font-size:13px;margin:8px 0 16px;min-width:640px}.method th,.method td{text-align:left;padding:6px 14px 6px 0;border-bottom:1px solid var(--line);vertical-align:top}.method th{font-size:11px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:var(--ink-3)}
.method .wrap{overflow-x:auto}
@media (max-width:820px){.pair{grid-template-columns:1fr}main{padding:0 16px 96px}.top{position:static}.topin{padding:12px 16px 0}h1{display:block;font-size:18px;margin:0 0 8px}.bar{gap:6px 14px}}
@media (max-width:480px){.top{position:static}.topin{padding:8px 16px 0}h1{font-size:16px;margin:0 0 4px}.bar{font-size:12px;gap:2px 8px}.ex{font-size:12px;padding:6px 10px}nav{margin-top:4px}nav a{padding:6px 10px 8px}}
'''.replace("__FEEDBACK_TAG__", ("feedback for " + NAME).replace("\\", "\\\\").replace('"', '\\"'))
THEME = open(S["theme_css"], encoding="utf-8").read().replace("</", "<\\/") if S.get("theme_css") else ""
HOW_DISK = "Every click is saved in this browser. When you are done, click Export decisions and send the file, or the copied text, back in the chat."
HOW_SERVER = "Every click saves to disk."
H = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>' + esc(C["title"]) + '</title>',
     f'<style>{CSS}</style>' + (f'<style>{THEME}</style>' if THEME else '') + '</head><body>',
     '<div class="top"><div class="topin"><h1>' + esc(C["title"]) + '</h1><span class="bar"><span>Approved <b id="n-a">0</b></span><span>Rejected <b id="n-r">0</b></span><span>Your version <b id="n-m">0</b></span><span>Undecided <b id="n-u">0</b></span><span id="sv">saved</span><button class="ex" id="ex" type="button">Export decisions</button><span id="exn"></span></span>'
     '<div class="exbox" id="exbox">Copy all of this text and paste it into the chat.<textarea readonly aria-label="Decisions as text"></textarea></div><nav id="nav">']
for slug, label in ORDER:
    if slug.startswith("__"): H.append(f'<span class="grp">{esc(label)}</span>'); continue
    if slug not in BY: continue
    p = BY[slug]; H.append(f'<a href="#{p["slug"]}" data-slug="{p["slug"]}">{esc(p["label"])}<span class="n" data-n="{p["slug"]}"></span></a>')
H.append('</nav></div></div><main>' + (f'<p class="lede" style="padding-top:36px;margin-bottom:0">{esc(C["intro"])}</p>' if C["intro"] else ''))
if not pages: H.append(f'<p class="empty" style="padding-top:36px">{esc(C["empty"])}</p>')
total = 0
LABEL = settings.label_re(S)
for p in pages:
    H.append(f'<section class="page" id="{p["slug"]}" data-slug="{p["slug"]}">')
    if p.get("html"):
        H.append(f'<p class="lede"><b>{esc(p["title"])}</b></p>' + p["html"] + '</section>'); continue
    H.append(f'<p class="lede"><b>{esc(p["title"])}</b>' + (" tab. Before is the doc's current text." if GDOC else ". Before is the current text.")
             + f' Hover a green or red passage on the right for Approve / Reject; a rejected line opens a box for your own version. <span class="how">{HOW_DISK}</span> '
             + ("Nothing is written to the doc until you say go." if GDOC else "The original is not changed: approved lines go into a revised copy.") + '</p>')
    if p.get("kws"):
        heads_ = list(p.get("kws_headers") or S["kws_headers"]); n = len(heads_)
        H.append('<div class="kwwrap"><table class="kw"><thead><tr>' + ''.join(f'<th>{esc(str(h))}</th>' for h in heads_) + '</tr></thead><tbody>')
        fmt = lambda x: "" if x is None else (f"{x:,}" if isinstance(x, int) else esc(str(x)))
        for row in p["kws"]:
            cells = (list(row) + [None] * n)[:n]
            H.append('<tr>' + ''.join(f'<td>{esc(str(c if c is not None else "")) if k in (0, n - 1) else fmt(c)}</td>' for k, c in enumerate(cells)) + '</tr>')
        src = p.get("kws_source") or C.get("kws_source") or S["kws_source"]
        H.append('</tbody></table>' + (f'<p class="kwsrc">{esc(src)}</p>' if src else '') + '</div>')
    items = p["items"]; total += len(items)
    for g in p.get("plan") or []:
        H.append(f'<h2>{esc(g["group"])}</h2><div class="col plan">')
        for it in g["items"]:
            total += 1
            H.append(f'''<div class="ln"><span class="itm todo" data-id="{it["id"]}"><mark>{esc(it["text"])}</mark> <span class="who">{esc(it.get("who",""))}</span><span class="tag"></span><span class="ctl"><button class="a" title="Done">Done</button><button class="r" title="Skip">Skip</button></span>
<div class="mod"><div class="modv"></div><textarea placeholder="Note, if you want one"></textarea><div class="modrow"><button class="m">Save note</button><button class="u">Undo</button><span class="mnote"></span></div></div></span></div>''')
        H.append('</div>')
    if not items and not p.get("plan"): H.append(f'<p class="empty">{esc(C["empty"])}</p>')
    groups = OrderedDict()
    for it in items:
        groups.setdefault(it["section"], []).append(it)
        if it["kind"] == "move":   # a moved line also shows, struck, where it sits today
            groups.setdefault(it.get("from_section") or it["section"], []).append({"kind": "origin", "id": it["id"], "before": it["before"], "to_section": it["section"]})
    paras = [q for q in p["_paras"] if q["text"].strip()]
    def sec_paras(sec):
        out = []; on = (sec == "Top of page")   # lines before the first heading belong to "Top of page"
        for q in paras:
            if q["style"].startswith("HEADING") or q["style"] == "TITLE" or q["text"].strip().startswith("Section "):   # same test make_items.py uses to name sections
                if on: break
                on = (q["text"].strip() == sec.strip()); continue
            if on: out.append(q)
        return out
    def label_len(text, bp):
        # leading characters of `text` shown bold, mirroring the bold start of the source paragraph
        m = LABEL.match(text); L = len(m.group(1)) if m else 0
        b = (bp or "").strip()
        if b.endswith("."):
            k = text.find(". ", L)
            if k != -1 and k + 2 - L <= 100: return k + 2
        elif b.endswith(":") and b.count(":") >= 2:
            k = text.find(":", L); k2 = text.find(":", k + 1) if k != -1 else -1
            if k2 != -1 and k2 < 120: return k2 + 1
        elif b and text.startswith(b): return len(b)
        return L
    def bold_of(q):
        # bold start of a source line: the doc's own bold run, else (outside Google Docs, which carry no bold) its label
        t = q["text"]; bp = q["boldPrefix"] or ""
        if bp and t.startswith(bp): return len(bp)
        m = None if GDOC else LABEL.match(t)
        return len(m.group(1)) if m else 0
    def span(a, b):
        i = 0
        while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
        i = a.rfind(" ", 0, i) + 1 if i < len(b) else i
        j = 0
        while j < min(len(a) - i, len(b) - i) and a[-1 - j] == b[-1 - j]: j += 1
        k = b.find(" ", len(b) - j) if j else -1
        j = len(b) - k if (j and k >= 0) else 0
        return i, len(b) - j
    def render(text, bold_end=0, marks=(), strikes=()):
        pts = {0, len(text), bold_end}
        for a, b in list(marks) + list(strikes): pts.update((a, b))
        pts = sorted(x for x in pts if 0 <= x <= len(text)); out = []
        for a, b in zip(pts, pts[1:]):
            seg = esc(text[a:b]).replace("\x0b", "<br>").replace("\n", "<br>")
            if any(x <= a and b <= y for x, y in marks): seg = "<mark>" + seg + "</mark>"
            if any(x <= a and b <= y for x, y in strikes): seg = "<s>" + seg + "</s>"
            if b <= bold_end: seg = "<b>" + seg + "</b>"
            out.append(seg)
        return "".join(out)
    CTL = ('<span class="tag"></span><span class="ctl"><button class="a" title="Approve">Approve</button><button class="r" title="Reject">Reject</button></span>'
           f'<div class="mod"><div class="modv"></div><textarea placeholder="Your version, or feedback for {esc(NAME)} to try again"></textarea><div class="modrow"><button class="m">Save my version</button><button class="f">Send as feedback to {esc(NAME)}</button><button class="u">Undo</button><span class="mnote"></span></div></div>')
    def sec_name(sec): return re.sub(r"^#{1,6}\s+", "", sec)
    def shown_at(it): return it["to"] if it["kind"] == "move" else it["before"]   # the line an item is drawn at
    def moved(it):   # small note on a moved line at its new home
        if it["kind"] != "move": return ""
        src = it.get("from_section") or it["section"]
        return f' <span class="mv">{esc("moved from " + sec_name(src) if src != it["section"] else "moved within this section")}</span>'
    def leaving(it, sec):   # small note on a moved line where it sits today
        return f' <span class="mv">{esc("moves to " + sec_name(it["to_section"]) if it["to_section"] != sec else "moves within this section")}</span>'
    for sec, its in groups.items():
        sp = sec_paras(sec); used = set()
        by_para = OrderedDict((id(q), {"rep": None, "rem": [], "ins": [], "gone": []}) for q in sp)
        tail = [it for it in its if it["kind"] == "append" or (it["kind"] == "move" and it.get("to_end"))]   # lines that go after the last line of the page
        for it in its:
            if any(it is t for t in tail): used.add(id(it)); continue
            q = next((q for q in sp if shown_at(it) in q["text"]), None)
            if q is None: continue
            used.add(id(it)); slot = by_para[id(q)]
            if it["kind"] in ("insert_before", "move"): slot["ins"].append(it)
            elif it["kind"] == "remove": slot["rem"].append(it)
            elif it["kind"] == "origin": slot["gone"].append(it)
            else: slot["rep"] = it
        orphans = [it for it in its if id(it) not in used]
        heads = [it for it in orphans if shown_at(it).strip() == sec.strip()]   # edits on the section heading itself show at the top
        orphans = [it for it in orphans if all(it is not h for h in heads)]
        head_ins = [it for it in heads if it["kind"] in ("insert_before", "move")]   # new lines that go above the heading
        head_chg = [it for it in heads if it["kind"] in ("replace", "remove")]
        head_gone = [it for it in heads if it["kind"] == "origin"]
        H.append(f'<h2>{esc(sec_name(sec))}</h2><div class="pair"><div class="col"><div class="label">Before</div>')
        for _ in head_ins: H.append('<div class="ln gap">No line here yet.</div>')
        for it in head_chg: H.append(f'<div class="ln"><b>{esc(it["before"])}</b></div>')
        if heads and not head_chg: H.append(f'<div class="ln{"" if head_gone else " same"}"><b>{esc(sec)}</b></div>')
        for q in sp:
            slot = by_para[id(q)]; t = q["text"]; bp = q["boldPrefix"] or ""
            for _ in slot["ins"]: H.append('<div class="ln gap">No line here yet.</div>')
            cls = "ln" if (slot["rep"] or slot["rem"] or slot["gone"]) else "ln same"
            H.append(f'<div class="{cls}">{render(t, bold_of(q))}</div>')
        for it in orphans:
            if it["kind"] not in ("insert_before", "move"): H.append(f'<div class="ln">{esc(it["before"])}</div>')
        for _ in tail: H.append('<div class="ln gap">No line here yet (end of the page).</div>')
        H.append('</div><div class="col after"><div class="label">After</div>')
        for it in head_ins: H.append(f'<div class="ln"><span class="itm" data-id="{it["id"]}">{render(it["after"], label_len(it["after"], ""), marks=[(0,len(it["after"]))])}{moved(it)}{CTL}</span></div>')
        for it in head_chg: H.append(f'<div class="ln"><span class="itm" data-id="{it["id"]}"><b>{it["after_html"]}</b>{CTL}</span></div>')
        for it in head_gone: H.append(f'<div class="ln gone" data-ref="{it["id"]}"><b><s>{esc(sec)}</s></b>{leaving(it, sec)}</div>')
        if head_ins and not head_chg and not head_gone: H.append(f'<div class="ln same"><b>{esc(sec)}</b></div>')
        for q in sp:
            slot = by_para[id(q)]; t = q["text"]; bp = q["boldPrefix"] or ""
            for it in slot["ins"]:
                H.append(f'<div class="ln"><span class="itm" data-id="{it["id"]}">{render(it["after"], label_len(it["after"], bp if not LABEL.match(t) else ""), marks=[(0,len(it["after"]))])}{moved(it)}{CTL}</span></div>')
            for it in slot["rem"]:
                k = t.find(it["before"])
                H.append(f'<div class="ln"><span class="itm" data-id="{it["id"]}">{render(t, bold_of(q), strikes=[(k,k+len(it["before"]))])}{CTL}</span></div>')
            if slot["rem"]: pass
            elif slot["gone"]:
                it = slot["gone"][0]
                H.append(f'<div class="ln gone" data-ref="{it["id"]}">{render(t, bold_of(q), strikes=[(0,len(t))])}{leaving(it, sec)}</div>')
            elif slot["rep"]:
                it = slot["rep"]; new = t.replace(it["before"], it["after"], 1) if it["before"] != t else it["after"]
                H.append(f'<div class="ln"><span class="itm" data-id="{it["id"]}">{render(new, label_len(new,bp), marks=[span(t,new)])}{CTL}</span></div>')
            else:
                H.append(f'<div class="ln same">{render(t, bold_of(q))}</div>')
        for it in orphans:
            if it["kind"] == "origin": H.append(f'<div class="ln gone" data-ref="{it["id"]}"><s>{esc(it["before"])}</s>{leaving(it, sec)}</div>')
            else: H.append(f'<div class="ln"><span class="itm" data-id="{it["id"]}">{it["after_html"]}{moved(it)}{CTL}</span></div>')
        for it in tail: H.append(f'<div class="ln"><span class="itm" data-id="{it["id"]}">{render(it["after"], label_len(it["after"], ""), marks=[(0,len(it["after"]))])}{moved(it)}{CTL}</span></div>')
        H.append('</div>')
        whys = [it["why"] for it in its if it.get("why")]
        if whys: H.append('<div class="why"><b>Why:</b> ' + ' '.join(esc(w) for w in whys) + '</div>')
        H.append('</div>')
    notes = p.get("notes") or []
    if notes: H.append(f'<div class="notes"><b>{esc(C["notes_label"])}</b><ul>' + ''.join(f'<li>{esc(n)}</li>' for n in notes) + '</ul></div>')
    H.append('</section>')
MAN = {"tabs": {p["slug"]: [p["title"], p.get("tab", "")] for p in pages},
       "items": [dict(id=i["id"], tab=p["slug"], section=i["section"], kind=i["kind"], before=i["before"], after=i["after"], **({"to": i["to"]} if i["kind"] == "move" else {}), **({"to_end": True} if i.get("to_end") else {})) for p in pages for i in p["items"]]}
TODOS = [it["id"] for p in pages for g in p.get("plan") or [] for it in g["items"]]
if TODOS: MAN["todos"] = TODOS   # to-do rows carry a decision but no copy change
def js(v): return json.dumps(v, ensure_ascii=False).replace("</", "<\\/")
JS = '''</main>
<script>
const SET=__SET__,RID=__RID__,KEY=SET+"-review-decisions-v1"+(RID?":"+RID:""),MAN=__MAN__;
let D={},SERVER=false,LS=true;try{D=JSON.parse(localStorage.getItem(KEY)||"{}")||{};localStorage.setItem(KEY+":ok","1")}catch(e){D={};LS=false}
const items=[...document.querySelectorAll(".itm")];
const pages=[...document.querySelectorAll("section.page")];
const refs=[...document.querySelectorAll("[data-ref]")];
const sv=document.getElementById("sv");
function show(slug){if(!pages.length)return;if(!slug||!document.getElementById(slug))slug=pages[0].id;for(const s of pages)s.classList.toggle("on",s.id===slug);for(const a of document.querySelectorAll("nav a"))a.classList.toggle("on",a.dataset.slug===slug);try{localStorage.setItem(KEY+":tab",slug)}catch(e){}}
window.addEventListener("hashchange",()=>show(location.hash.slice(1)));
function paint(){let a=0,r=0,m=0,u=0;const per={};for(const el of items){const id=el.dataset.id,d=D[id];const slug=el.closest("section").id;per[slug]=per[slug]||{n:0,d:0};per[slug].n++;el.classList.remove("approved","rejected","modified","feedback");
 const ba=el.querySelector(".a"),br=el.querySelector(".r"),ta=el.querySelector("textarea"),mv=el.querySelector(".modv");ba.classList.remove("on");br.classList.remove("on");mv.textContent="";
 if(!d){u++;continue}
 per[slug].d++;
 if(d.status==="approved"){el.classList.add("approved");ba.classList.add("on");a++}
 else if(d.status==="modified"){el.classList.add("modified");br.classList.add("on");m++;mv.textContent=d.text;if(ta.value!==d.text)ta.value=d.text}
 else{el.classList.add("rejected");br.classList.add("on");r++;if(d.feedback){el.classList.add("feedback");mv.textContent="Feedback: "+d.feedback;if(ta.value!==d.feedback)ta.value=d.feedback}}}
 for(const el of refs){const d=D[el.dataset.ref];el.classList.remove("approved","rejected","modified");if(d)el.classList.add(d.status)}
 document.getElementById("n-a").textContent=a;document.getElementById("n-r").textContent=r;document.getElementById("n-m").textContent=m;document.getElementById("n-u").textContent=u;
 for(const sp of document.querySelectorAll("nav .n")){const s=per[sp.dataset.n]||{n:0,d:0};sp.textContent=s.n?`${s.d}/${s.n}`:"0";sp.classList.toggle("done",s.n>0&&s.d===s.n)}}
function say(text,cls){sv.textContent=text;sv.className=cls||""}
async function persist(){let kept=true;try{localStorage.setItem(KEY,JSON.stringify(D))}catch(e){kept=false}
 if(!SERVER){if(kept)say("saved in this browser","saved");else say("not saved here: export before closing this page","err");return}
 say("saving");
 try{const res=await fetch("/decisions?f="+encodeURIComponent(SET),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({updated:new Date().toISOString(),decisions:D,cleared:window.__cleared||[]})});
  if(!res.ok)throw new Error(res.status);say("saved to disk","saved");window.__cleared=[]}
 catch(e){say(kept?"saved in this browser only (the local server stopped)":"NOT saved (the local server stopped): export now","err")}}
function set(id,obj){if(obj===null){delete D[id];(window.__cleared=window.__cleared||[]).push(id)}else D[id]=Object.assign({at:new Date().toISOString()},obj);paint();persist()}
for(const el of items){const id=el.dataset.id;
 el.querySelector(".a").onclick=(e)=>{e.stopPropagation();set(id,{status:"approved"})};
 el.querySelector(".r").onclick=(e)=>{e.stopPropagation();const c=D[id];if(c&&c.status==="modified")return;set(id,{status:"rejected"});el.querySelector("textarea").focus()};
 el.querySelector(".m").onclick=()=>{const v=el.querySelector("textarea").value.trim();const n=el.querySelector(".mnote");if(v){set(id,{status:"modified",text:v});n.textContent="saved"}else{set(id,{status:"rejected"});n.textContent="empty: rejected, no replacement"}};
 el.querySelector(".u").onclick=()=>{el.querySelector("textarea").value="";set(id,null)};
 const fb=el.querySelector(".f");if(fb)fb.onclick=()=>{const v=el.querySelector("textarea").value.trim();const n=el.querySelector(".mnote");if(v){set(id,{status:"rejected",feedback:v});n.textContent="feedback saved"}else{n.textContent="type the feedback first"}};}
function exportText(){return JSON.stringify({set:SET,title:document.title,updated:new Date().toISOString(),decisions:D,manifest:MAN},null,1)}
document.getElementById("ex").onclick=async()=>{const text=exportText(),name="decisions-"+SET+".json",note=document.getElementById("exn"),box=document.getElementById("exbox"),ta=box.querySelector("textarea");let got=false,copied=false;
 try{const u=URL.createObjectURL(new Blob([text],{type:"application/json"}));const a=document.createElement("a");a.href=u;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),2000);got=true}catch(e){}
 try{await navigator.clipboard.writeText(text);copied=true}catch(e){try{ta.value=text;box.classList.add("on");ta.focus();ta.select();copied=document.execCommand("copy")}catch(e2){copied=false}}
 ta.value=text;box.classList.toggle("on",!copied);if(!copied){ta.focus();ta.select()}
 note.textContent=(got?"Downloaded "+name+". ":"")+(copied?"Copied to the clipboard: paste it into the chat, or attach the file.":"Copy the text below and paste it into the chat.")};
async function findServer(){if(!/^https?:$/.test(location.protocol))return false;
 try{const r=await fetch(location.pathname,{method:"HEAD",cache:"no-store"});return r.ok&&r.headers.get("X-Before-After-Server")==="1"}catch(e){return false}}
(async()=>{SERVER=await findServer();
 if(SERVER){for(const el of document.querySelectorAll(".how"))el.textContent=__HOW_SERVER__;
  try{const r=await fetch("/decisions?f="+encodeURIComponent(SET),{cache:"no-store"});if(r.ok){const j=await r.json();if(j&&j.decisions)D=Object.assign({},j.decisions,D)}}catch(e){}}
 if(SERVER)say("saves to disk","saved");else if(LS)say("saves in this browser","saved");else say("cannot save here: export before closing this page","err");
 let t=location.hash.slice(1);if(!t){try{t=localStorage.getItem(KEY+":tab")||""}catch(e){}}show(t);paint()})();
</script></body></html>'''
H.append(JS.replace("__SET__", js(SET)).replace("__RID__", js(CFG.get("id", ""))).replace("__HOW_SERVER__", js(HOW_SERVER)).replace("__MAN__", js(MAN)))
PAGE = "\n".join(H)
open(C["out"], "w", encoding="utf-8").write(PAGE)
json.dump(MAN, open(C["manifest"], "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("built", len(pages), "pages,", total, "items")
print("pages: " + (", ".join(f"{p['slug']} ({len(p['items']) + sum(len(g['items']) for g in p.get('plan') or [])})" for p in pages) or "none"))

# Self-check: tags balance, every item is on the page, and the page asks the network for nothing.
class _Balance(HTMLParser):
    VOID = {"meta", "br", "hr", "img", "input", "link", "col", "area", "base", "embed", "source", "track", "wbr"}
    LOOSE = {"p", "li", "td", "th", "tr", "thead", "tbody", "dt", "dd", "option"}   # HTML lets these go unclosed
    def __init__(self): super().__init__(convert_charrefs=True); self.stack = []; self.bad = []; self.ids = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "span" and "itm" in (a.get("class") or "").split(): self.ids.append(a.get("data-id"))
        if tag not in self.VOID: self.stack.append(tag)
    def handle_endtag(self, tag):
        if tag in self.VOID: return
        while self.stack and self.stack[-1] != tag and self.stack[-1] in self.LOOSE: self.stack.pop()
        if self.stack and self.stack[-1] == tag: self.stack.pop()
        else: self.bad.append(tag)
chk = _Balance(); chk.feed(PAGE); chk.close()
problems = []
if chk.bad or chk.stack: problems.append(f"unbalanced HTML (stray closing tags: {chk.bad[:5]}, never closed: {chk.stack[:5]})")
missing = [i["id"] for i in MAN["items"] if i["id"] not in chk.ids]
if missing: problems.append("items not shown on the page: " + ", ".join(missing))
outside = re.findall(r'''\bsrc\s*=\s*["'](https?://[^"']+)|<link[^>]*\bhref\s*=\s*["'](https?://[^"']+)|url\(\s*["']?(https?://[^"')\s]+)|@import\s+["'](https?://[^"']+)''', PAGE)
outside = sorted({x for t in outside for x in t if x})
if outside: print("note: the page loads from the network (theme file or page content): " + ", ".join(outside[:5]))
if problems:
    for x in problems: print("CHECK FAILED:", x)
    sys.exit(1)
print(f"check: ok ({len(chk.ids)} decision controls, tags balanced" + ("" if outside else ", no network requests") + f") -> {os.path.join(WS, C['out'])}")
