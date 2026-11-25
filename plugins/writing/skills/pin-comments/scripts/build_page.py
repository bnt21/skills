#!/usr/bin/env python3
"""Build a review page people can pin comments on: one HTML file that opens straight from disk.

Usage:
    python3 build_page.py --source FILE --out PAGE.html [options]

    --source FILE      what goes on the page: .md or .txt (shown as a document), or .html (shown as it is)
    --before FILE      an earlier version of the text; the page then shows Before and After side by side
    --out PAGE.html    the page to write. Put it in a folder of its own: earlier versions are kept beside it
    --title "..."      page title (default: the first heading, the HTML <title>, or the file name)
    --id NAME          the page's id, lowercase letters, digits, hyphens (default: from the file name).
                       Comments belong to this id. Keep it to keep the comments; change it to start a clean round
    --label "..."      a few words naming this version ("after round 1"), shown in Earlier versions
    --comments FILE    comments to put on the page from the start: an exported or merged comments file,
                       or the assistant's own notes ({"notes": [{"quote": "...", "text": "..."}]})
    --replace          rebuild a page that already exists (the old one is kept in versions/ if the text changed)
    --shared-api URL   optional extra: one live comment thread on the user's own host (see hosting.md)
    --rules FILE       house-rule settings for this one review (keys are listed in common.py)
    --project FOLDER   the user's project, where project house rules are looked for (default: current folder)
    --dry-run          do every check and say what would be written, without writing

Python 3 standard library only. No network use. A failed build writes nothing.
Exit codes: 0 built. 1 a check failed (a note written by the assistant quotes words that are not
on the page). 2 the script could not run as asked.
"""
import os
import sys

sys.dont_write_bytecode = True
# Find the sibling file common.py however Python was started (python3 -I leaves the script folder off the path).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import base64
import datetime
import difflib
import hashlib
import html
import json
import mimetypes
import os
import re
import shutil
from html.parser import HTMLParser

from common import (FORMAT, check_api, check_comments_file, check_count, clip, die, load_settings, norm, parse_args,
                    read_comments_json, read_json, read_text, write_atomic)

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")
START, END = "<!-- pin-comments:start -->", "<!-- pin-comments:end -->"
CONFIG_OPEN = '<script type="application/json" id="pin-comments-config">'
MAX_PAGE_BYTES = 15 * 1024 * 1024
MAX_VERSIONS = 8
BLOCK_TAGS = {"p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "tr", "table", "section",
              "article", "main", "aside", "header", "footer", "nav", "blockquote", "pre", "figure", "figcaption", "dt",
              "dd", "dl", "form", "body", "details", "summary", "button", "label", "br"}
SKIP_TAGS = {"script", "style", "noscript", "template", "textarea", "select", "option", "head", "title"}
APP_MARKS = ("/_next/", "__NEXT_DATA__", "data-reactroot", 'id="__nuxt"', "ng-version=", "data-server-rendered",
             'id="___gatsby"', "__remixContext", "data-sveltekit", 'id="__next"')

notes = []


def note(msg):
    notes.append(msg)


def esc(s):
    return html.escape(s, quote=True)


# ---------------------------------------------------------------- text and Markdown

def _data_uri(path):
    kind = mimetypes.guess_type(path)[0] or "application/octet-stream"
    with open(path, "rb") as f:
        return f"data:{kind};base64," + base64.b64encode(f.read()).decode("ascii")


def _is_remote(ref):
    return bool(re.match(r"^(https?:)?//", ref.strip(), re.I))


def _local_file(ref, base):
    ref = ref.strip()
    if not ref or _is_remote(ref) or re.match(r"^(data|mailto|tel|javascript|blob|about):", ref, re.I) or ref.startswith(("#", "/")):
        return None
    path = os.path.normpath(os.path.join(base, ref.split("#")[0].split("?")[0]))
    return path if os.path.isfile(path) else None


def inline_md(text, base):
    """Inline Markdown to HTML. Everything is escaped first, so source text can never add markup of its own."""
    out = []
    for i, part in enumerate(re.split(r"(`[^`\n]+`)", text)):
        if i % 2:
            out.append("<code>" + esc(part[1:-1]) + "</code>")
            continue
        s = esc(part)

        def img(m):
            alt, ref = m.group(1), html.unescape(m.group(2))
            path = _local_file(ref, base)
            if path and (mimetypes.guess_type(path)[0] or "").startswith("image/"):
                return f'<img alt="{alt}" src="{_data_uri(path)}">'
            note(f'picture not put on the page ("{clip(ref, 60)}"): only picture files that sit beside the source are embedded.')
            return f"[picture: {alt or clip(ref, 40)}]"

        def link(m):
            label, ref = m.group(1), html.unescape(m.group(2))
            if re.match(r"^(https?://|mailto:)", ref, re.I):
                return f'<a href="{esc(ref)}" target="_blank" rel="noopener">{label}</a>'
            return label

        s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;[^)]*&quot;)?\)", img, s)
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+&quot;[^)]*&quot;)?\)", link, s)
        s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", s)
        s = re.sub(r"(?<!\w)_(?=[^\s_])(.+?)(?<=[^\s_])_(?!\w)", r"<em>\1</em>", s)
        out.append(s.replace("\n", "<br>\n"))
    return "".join(out)


def plain_md(text):
    """The words a reader sees, with the Markdown marks gone: what the page indexes and what a diff compares."""
    s = re.sub(r"`([^`\n]+)`", r"\1", text)
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^)]*\")?\)", lambda m: f"[picture: {m.group(1) or clip(m.group(2), 40)}]", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^)]*\")?\)", r"\1", s)
    s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"\1", s)
    s = re.sub(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", r"\1", s)
    s = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"\1", s)
    s = re.sub(r"(?<!\w)_(?=[^\s_])(.+?)(?<=[^\s_])_(?!\w)", r"\1", s)
    return norm(s)


def parse_blocks(text, markdown):
    """Split a text or Markdown source into blocks: headings, paragraphs, list items, quotes, code, tables."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff").split("\n")
    blocks, para, i = [], [], 0

    def flush():
        if para:
            # Hard-wrapped prose is joined; short lines (labelled copy, addresses, verse) keep their breaks.
            wrapped = markdown and len(para) > 1 and all(len(x) >= 60 for x in para[:-1])
            blocks.append({"t": "p", "text": (" " if wrapped else "\n").join(x.strip() for x in para)})
            para.clear()

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            flush()
            i += 1
            continue
        if not markdown:
            para.append(line)
            i += 1
            continue
        m = re.match(r"^\s{0,3}(```|~~~)", line)
        if m:
            flush()
            fence, body = m.group(1), []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence):
                body.append(lines[i])
                i += 1
            i += 1
            blocks.append({"t": "code", "text": "\n".join(body)})
            continue
        m = re.match(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if m:
            flush()
            blocks.append({"t": "h", "level": len(m.group(1)), "text": m.group(2)})
            i += 1
            continue
        if re.match(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$", line):
            flush()
            blocks.append({"t": "hr"})
            i += 1
            continue
        m = re.match(r"^\s*(?:([-*+])|(\d{1,9})[.)])\s+(.*)$", line)
        if m:
            flush()
            item = [m.group(3)]
            i += 1
            while i < len(lines) and lines[i].strip() and re.match(r"^\s{2,}\S", lines[i]) and not re.match(r"^\s*(?:[-*+]|\d{1,9}[.)])\s+", lines[i]):
                item.append(lines[i].strip())
                i += 1
            blocks.append({"t": "li", "ordered": bool(m.group(2)), "num": int(m.group(2) or 0), "text": " ".join(item)})
            continue
        if line.lstrip().startswith(">"):
            flush()
            body = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                body.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            blocks.append({"t": "quote", "text": "\n".join(body)})
            continue
        if "|" in line and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", lines[i + 1]):
            flush()
            rows = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                if not re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", lines[i]):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            blocks.append({"t": "table", "rows": rows})
            continue
        para.append(line)
        i += 1
    flush()
    return blocks


def block_plain(b, markdown):
    if b["t"] == "hr":
        return ""
    if b["t"] == "table":
        return norm(" ".join(" ".join(plain_md(c) for c in row) for row in b["rows"]))
    if b["t"] == "code" or not markdown:
        return norm(b["text"])
    return plain_md(b["text"])


def render_blocks(blocks, markdown, base):
    """Blocks to HTML for a document page."""
    out, i = [], 0
    text = (lambda s: inline_md(s, base)) if markdown else (lambda s: esc(s).replace("\n", "<br>\n"))
    while i < len(blocks):
        b = blocks[i]
        if b["t"] == "h":
            out.append(f'<h{b["level"]}>{text(b["text"])}</h{b["level"]}>')
        elif b["t"] == "p":
            out.append(f"<p>{text(b['text'])}</p>")
        elif b["t"] == "quote":
            out.append(f"<blockquote><p>{text(b['text'])}</p></blockquote>")
        elif b["t"] == "code":
            out.append(f"<pre><code>{esc(b['text'])}</code></pre>")
        elif b["t"] == "hr":
            out.append("<hr>")
        elif b["t"] == "table":
            rows = []
            for r, row in enumerate(b["rows"]):
                cell = "th" if r == 0 else "td"
                rows.append("<tr>" + "".join(f"<{cell}>{text(c)}</{cell}>" for c in row) + "</tr>")
            out.append("<table>" + "".join(rows) + "</table>")
        elif b["t"] == "li":
            tag = "ol" if b["ordered"] else "ul"
            start = f' start="{b["num"]}"' if b["ordered"] and b["num"] != 1 else ""
            items = []
            while i < len(blocks) and blocks[i]["t"] == "li" and blocks[i]["ordered"] == b["ordered"]:
                items.append(f"<li>{text(blocks[i]['text'])}</li>")
                i += 1
            out.append(f"<{tag}{start}>" + "".join(items) + f"</{tag}>")
            continue
        i += 1
    return "\n".join(out)


# ---------------------------------------------------------------- before and after

def tokens(s):
    return re.findall(r"\s+|[^\W_]+|[\W_]", s)


def word_diff(a, b):
    """(before HTML, after HTML) with removed words in <del> and added words in <ins>."""
    ta, tb = tokens(a), tokens(b)
    left, right = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
        x, y = esc("".join(ta[i1:i2])), esc("".join(tb[j1:j2]))
        if op == "equal":
            left.append(x)
            right.append(y)
        else:
            if x.strip():
                left.append(f"<del>{x}</del>")
            else:
                left.append(x)
            if y.strip():
                right.append(f"<ins>{y}</ins>")
            else:
                right.append(y)
    return "".join(left), "".join(right)


def pair_blocks(a, b):
    """Line up two lists of block texts: (before index or None, after index or None) per row."""
    rows = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            rows += [(i1 + k, j1 + k) for k in range(i2 - i1)]
        elif op == "delete":
            rows += [(i, None) for i in range(i1, i2)]
        elif op == "insert":
            rows += [(None, j) for j in range(j1, j2)]
        else:
            i, j = i1, j1
            while i < i2 and j < j2:
                if difflib.SequenceMatcher(None, a[i], b[j], autojunk=False).ratio() >= 0.4:
                    rows.append((i, j))
                    i += 1
                    j += 1
                elif (i2 - i) > (j2 - j):
                    rows.append((i, None))
                    i += 1
                else:
                    rows.append((None, j))
                    j += 1
            rows += [(k, None) for k in range(i, i2)] + [(None, k) for k in range(j, j2)]
    return rows


def _wrap(b, inner):
    if b["t"] == "h":
        return f'<h{b["level"]}>{inner}</h{b["level"]}>'
    if b["t"] == "li":
        return f"<ol start=\"{b['num']}\"><li>{inner}</li></ol>" if b["ordered"] else f"<ul><li>{inner}</li></ul>"
    if b["t"] == "quote":
        return f"<blockquote><p>{inner}</p></blockquote>"
    if b["t"] == "code":
        return f"<pre><code>{inner}</code></pre>"
    return f"<p>{inner}</p>"


def render_compare(before, after, md_before, md_after):
    """Two columns, one row per paragraph, changed words marked on both sides."""
    before = [b for b in before if b["t"] != "hr"]
    after = [b for b in after if b["t"] != "hr"]
    ta = [block_plain(b, md_before) for b in before]
    tb = [block_plain(b, md_after) for b in after]
    out = ['<div class="pc-cols-head" data-pin-comments-skip><div>Before</div><div>After</div></div>']
    changed = 0
    for i, j in pair_blocks(ta, tb):
        if i is not None and j is not None:
            left, right = word_diff(ta[i], tb[j])
            changed += ta[i] != tb[j]
            lcell, rcell = _wrap(before[i], left), _wrap(after[j], right)
        elif i is not None:
            changed += 1
            lcell, rcell = _wrap(before[i], f"<del>{esc(ta[i])}</del>"), '<p class="pc-none" data-pin-comments-skip>(removed)</p>'
        else:
            changed += 1
            lcell, rcell = '<p class="pc-none" data-pin-comments-skip>(new)</p>', _wrap(after[j], f"<ins>{esc(tb[j])}</ins>")
        out.append('<div class="pc-row">'
                   f'<div class="pc-cell" data-side="before"><div class="pc-side" data-pin-comments-skip>Before</div>{lcell}</div>'
                   f'<div class="pc-cell" data-side="after"><div class="pc-side" data-pin-comments-skip>After</div>{rcell}</div>'
                   "</div>")
    return "\n".join(out), [t for t in ta if t] + [t for t in tb if t], changed


# ---------------------------------------------------------------- HTML sources

class _Text(HTMLParser):
    """The text a reader sees, block by block, the same way the page's own index reads it."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.cur, self.skip, self.title, self.in_title = [], [], 0, "", False

    def flush(self):
        t = norm("".join(self.cur))
        if t:
            self.blocks.append(t)
        self.cur = []

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag in SKIP_TAGS:
            self.skip += 1
        if tag in BLOCK_TAGS:
            self.flush()

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in SKIP_TAGS and self.skip:
            self.skip -= 1
        if tag in BLOCK_TAGS:
            self.flush()

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if not self.skip:
            self.cur.append(data)


def html_text(source):
    p = _Text()
    p.feed(source)
    p.close()
    p.flush()
    return p.blocks, norm(p.title)


def _attrs(tag):
    return {m.group(1).lower(): html.unescape(m.group(3) if m.group(3) is not None else (m.group(4) if m.group(4) is not None else (m.group(5) or "")))
            for m in re.finditer(r"([\w:-]+)(\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+)))?", tag[tag.find(" "):] if " " in tag else "")}


def _css_urls(css, base, remote, missing):
    def repl(m):
        ref = m.group(2).strip()
        if _is_remote(ref):
            remote.append(ref)
            return m.group(0)
        path = _local_file(ref, base)
        if path:
            return f'url("{_data_uri(path)}")'
        if ref and not re.match(r"^(data:|#)", ref, re.I):
            missing.append(ref)
        return m.group(0)
    css = re.sub(r"url\(\s*(['\"]?)([^)'\"]+)\1\s*\)", repl, css)
    for m in re.finditer(r"@import\s+(?:url\()?\s*['\"]?([^'\")\s;]+)", css):
        (remote if _is_remote(m.group(1)) else missing).append(m.group(1))
    return css


def inline_assets(source, base):
    """Fold the page's own local files (styles, scripts, pictures) into the page so it is one file.
    Files on the internet are left as they are and counted, never fetched."""
    remote, missing = [], []

    def link(m):
        a = _attrs(m.group(0))
        ref = a.get("href", "")
        if "stylesheet" not in a.get("rel", "").lower():
            if _is_remote(ref) and re.search(r"preload|icon|font|modulepreload", a.get("rel", ""), re.I):
                remote.append(ref)
            return m.group(0)
        if _is_remote(ref):
            remote.append(ref)
            return m.group(0)
        path = _local_file(ref, base)
        if not path:
            missing.append(ref)
            return m.group(0)
        css = _css_urls(read_text(path, "style file"), os.path.dirname(path), remote, missing)
        media = f' media="{esc(a["media"])}"' if a.get("media") else ""
        return f"<style{media}>\n" + css.replace("</style", "<\\/style") + "\n</style>"

    def script(m):
        a = _attrs("<script " + m.group(1) + ">")
        ref = a.get("src", "")
        if not ref:
            return m.group(0)
        if _is_remote(ref):
            remote.append(ref)
            return m.group(0)
        path = _local_file(ref, base)
        if not path:
            missing.append(ref)
            return m.group(0)
        rest = re.sub(r"\bsrc\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", "", m.group(1)).strip()
        code = read_text(path, "script file")
        return f"<script{(' ' + rest) if rest else ''}>\n" + re.sub(r"</(script)", r"<\\/\1", code, flags=re.I) + "\n</script>"

    def media(m):
        tag = m.group(0)
        a = _attrs(tag)
        for key in ("src", "poster"):
            ref = a.get(key, "")
            if not ref:
                continue
            if _is_remote(ref):
                remote.append(ref)
                continue
            path = _local_file(ref, base)
            if path:
                tag = re.sub(r"(\b" + key + r"\s*=\s*)(\"[^\"]*\"|'[^']*'|[^\s>]+)", lambda x: x.group(1) + '"' + _data_uri(path) + '"', tag, count=1)
            elif not re.match(r"^(data:|blob:|#|about:)", ref, re.I):
                missing.append(ref)
        if a.get("srcset") and any(_is_remote(p.strip().split(" ")[0]) for p in a["srcset"].split(",")):
            remote.append(a["srcset"].split(",")[0].strip().split(" ")[0])
        return tag

    def style_block(m):
        return m.group(1) + _css_urls(m.group(2), base, remote, missing) + m.group(3)

    out = re.sub(r"<link\b[^>]*>", link, source, flags=re.I)
    out = re.sub(r"<script\b([^>]*)>\s*</script\s*>", script, out, flags=re.I)
    out = re.sub(r"<(?:img|source|video|audio|iframe|embed|input)\b[^>]*>", media, out, flags=re.I)
    out = re.sub(r"(<style\b[^>]*>)(.*?)(</style\s*>)", style_block, out, flags=re.I | re.S)
    return out, sorted(set(remote)), sorted(set(missing))


# ---------------------------------------------------------------- earlier versions

def diff_html(old_blocks, new_blocks):
    """What changed from an earlier version to this one, as escaped HTML: changed paragraphs only."""
    out, changed = [], 0
    for i, j in pair_blocks(old_blocks, new_blocks):
        if i is not None and j is not None:
            if old_blocks[i] == new_blocks[j]:
                continue
            a, b = tokens(old_blocks[i]), tokens(new_blocks[j])
            parts = []
            for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
                x, y = esc("".join(a[i1:i2])), esc("".join(b[j1:j2]))
                if op == "equal":
                    parts.append(y)
                else:
                    parts.append((f"<del>{x}</del>" if x.strip() else "") + (f"<ins>{y}</ins>" if y.strip() else y))
            out.append("<p>" + "".join(parts) + "</p>")
        elif i is not None:
            out.append(f"<p><del>{esc(old_blocks[i])}</del></p>")
        else:
            out.append(f"<p><ins>{esc(new_blocks[j])}</ins></p>")
        changed += 1
    head = f'<p class="gone">{changed} of {max(len(new_blocks), 1)} paragraphs differ.</p>'
    return head + "".join(out)


def read_old_page(path):
    """The settings block of a page this script built earlier, or stop: never overwrite anything else."""
    text = read_text(path, "existing page")
    m = re.search(re.escape(CONFIG_OPEN) + r"(.*?)</script>", text, re.S)
    if not m or START not in text:
        die(f"{path} already exists and is not a review page built by this skill. Choose another name for --out.")
    try:
        return json.loads(m.group(1))
    except ValueError:
        die(f"{path} already exists but its settings block cannot be read. Choose another name for --out.")


# ---------------------------------------------------------------- comments put on the page from the start

def seed_comments(path, cfg, page_text):
    """Comments to embed. Returns (records, how many quote words that are not on the page, how many of those the assistant wrote)."""
    data, assistant = read_comments_json(path, cfg), cfg["assistant_name"]
    out, missing, own_missing = [], 0, 0
    for key in ("notes", "comments"):
        if isinstance(data, dict) and isinstance(data.get(key), list):
            check_count(len(data[key]), cfg, path)
    if isinstance(data, dict) and "notes" in data and "format" not in data:
        if not isinstance(data["notes"], list):
            die(f'"notes" must be a list in {path}')
        for i, n in enumerate(data["notes"], 1):
            where = f"note {i} in {path}"
            if not isinstance(n, dict) or not isinstance(n.get("quote"), str) or not norm(n["quote"]):
                die(f'{where} needs a "quote": the exact words on the page it is about.')
            if not isinstance(n.get("text"), str) or not n["text"].strip():
                die(f'{where} needs a "text": the comment itself.')
            if n.get("kind", "comment") not in ("comment", "suggest"):
                die(f'{where}: "kind" must be "comment" or "suggest".')
            for key in ("replace", "author", "side"):
                if not isinstance(n.get(key, ""), str):
                    die(f'{where}: "{key}" must be text.')
            unknown = set(n) - {"quote", "text", "kind", "replace", "author", "side"}
            if unknown:
                die(f"{where} has an unknown key: {sorted(unknown)[0]}.")
            author = n.get("author") or assistant
            cid = "c_" + hashlib.sha1("\0".join([author, norm(n["quote"]), n["text"]]).encode("utf-8")).hexdigest()[:12]
            anchor = {"quote": norm(n["quote"])}
            if n.get("side"):
                anchor["side"] = n["side"]
            rec = {"id": cid, "kind": n.get("kind", "comment"), "text": n["text"].strip(), "replace": n.get("replace", ""),
                   "author": author, "created": i, "updated": i, "status": "open", "anchor": anchor, "replies": []}
            if anchor["quote"] not in page_text:
                own_missing += 1
                missing += 1
                print(f'not found: note {i} quotes words that are not on the page: "{clip(n["quote"], 80)}"')
            out.append(rec)
        return out, missing, own_missing
    check_comments_file(data, path)
    for c in data["comments"]:
        c = dict(c)
        c.pop("n", None)
        c.pop("found", None)
        if not c.get("deleted"):
            q = norm((c.get("anchor") or {}).get("quote", ""))
            if q and q not in page_text:
                missing += 1
                note(f'a comment by {c.get("author") or "someone"} is tied to words that are not on this page: "{clip(q, 60)}". It will be listed under "Not on this page", with no pin.')
        out.append(c)
    return out, missing, own_missing


# ---------------------------------------------------------------- the page

def js_json(obj):
    """JSON that is safe inside an HTML <script>: no character that could end the script or start a comment."""
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def main():
    pos, opt = parse_args(__doc__, values=("--source", "--before", "--out", "--title", "--id", "--label", "--comments",
                                           "--shared-api", "--rules", "--project"), switches=("--replace", "--dry-run"))
    if pos:
        die(f"unexpected argument {pos[0]!r}. Run with --help to see the options.")
    if not opt.get("--source") or not opt.get("--out"):
        die("both --source and --out are needed. Run with --help to see the options.")
    cfg, _ = load_settings(opt)
    source_path, out_path = opt["--source"], os.path.abspath(opt["--out"])
    if not out_path.lower().endswith((".html", ".htm")):
        die("--out must end in .html")
    for label, path in (("--source", source_path), ("--before", opt.get("--before", ""))):
        if os.path.splitext(path)[1].lower() in (".docx", ".doc", ".pdf", ".rtf", ".pages", ".odt"):
            die(f"{label} is a Word, PDF, or similar file ({path}). Save its text as a .md or .txt file and build from that.")
    source = read_text(source_path, "source")
    if not source.strip():
        die(f"the source is empty: {source_path}")
    if os.path.exists(out_path) and os.path.samefile(source_path, out_path):
        die("--out is the source file itself. The original is never changed; choose another name for the page.")
    base = os.path.dirname(os.path.abspath(source_path))
    ext = os.path.splitext(source_path)[1].lower()
    is_html = ext in (".html", ".htm")
    markdown = ext in (".md", ".markdown", ".mdown")
    page_id = opt.get("--id") or re.sub(r"[^a-z0-9]+", "-", os.path.splitext(os.path.basename(out_path))[0].lower()).strip("-")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", page_id or ""):
        die("the page id must be lowercase letters, digits, and hyphens (64 at most). Give one with --id.")
    api = opt.get("--shared-api") or cfg["shared_api"]
    if opt.get("--shared-api"):
        check_api(api, "--shared-api")

    css = read_text(os.path.join(ASSETS, "overlay.css"), "skill file")
    shell = read_text(os.path.join(ASSETS, "shell.css"), "skill file")
    js = read_text(os.path.join(ASSETS, "overlay.js"), "skill file")
    if re.search(r"</script|<!--", js, re.I):
        die("assets/overlay.js contains text that cannot sit inside a page. Restore the skill's own copy.")
    theme = read_text(cfg["theme_css"], "theme file") if cfg["theme_css"] else ""
    if re.search(r"</style", theme, re.I):
        die(f'the theme file contains "</style", which cannot sit inside a page: {cfg["theme_css"]}')
    if re.search(r"@import|url\(\s*['\"]?(https?:)?//", theme, re.I):
        note("the theme loads files from the internet (a web font or an image), so the page needs a connection to look right.")

    settle, remote, missing, mode = 0, [], [], "document"
    title = opt.get("--title", "")
    if opt.get("--before"):
        mode = "compare"
        before_src = read_text(opt["--before"], "before file")
        if not before_src.strip():
            die(f"the before file is empty: {opt['--before']}")
        b_ext = os.path.splitext(opt["--before"])[1].lower()

        def as_blocks(text, e):
            if e in (".html", ".htm"):
                return [{"t": "p", "text": t} for t in html_text(text)[0]], False
            md = e in (".md", ".markdown", ".mdown")
            return parse_blocks(text, md), md
        bb, md_b = as_blocks(before_src, b_ext)
        ab, md_a = as_blocks(source, ext)
        body, blocks, changed = render_compare(bb, ab, md_b, md_a)
        if not changed:
            note("the before and after texts are the same, so nothing is marked.")
        title = title or next((block_plain(b, md_a) for b in ab if b["t"] == "h"), "") or os.path.splitext(os.path.basename(source_path))[0]
    elif is_html:
        mode = "page"
        blocks, found_title = html_text(source)
        title = title or found_title or os.path.splitext(os.path.basename(source_path))[0]
        if START in source or CONFIG_OPEN in source:
            die("the source is already a review page. Give the original file as --source.")
        if any(mark in source for mark in APP_MARKS):
            settle = 600
            note("this page is drawn by a web app (React, Next.js, or similar). The comment tools start after the app has finished; "
                 "if the page shows up blank from disk, the app needs its own site to run: ask for the text instead, or see hosting.md.")
    else:
        parsed = parse_blocks(source, markdown)
        blocks = [t for t in (block_plain(b, markdown) for b in parsed) if t]
        body = render_blocks(parsed, markdown, base)
        title = title or next((block_plain(b, markdown) for b in parsed if b["t"] == "h"), "") or os.path.splitext(os.path.basename(source_path))[0]
    if not blocks:
        die(f"no readable text was found in the source: {source_path}")
    page_text = " ".join(blocks)
    digest = hashlib.sha256("\n".join(blocks).encode("utf-8")).hexdigest()[:12]
    today = datetime.date.today().isoformat()

    seeds, not_found, own_missing = [], 0, 0
    if opt.get("--comments"):
        seeds, not_found, own_missing = seed_comments(opt["--comments"], cfg, page_text)
        if api and seeds:
            note("with a shared thread the embedded comments are not used: open the page and add them once with More, Import comments.")

    # Earlier versions: a rebuild keeps the old page whole when the text changed. It compares the
    # text only, so a change to the tools or the theme never makes a phantom version.
    versions, snapshot = [], None
    if os.path.exists(out_path):
        old = read_old_page(out_path)
        if not opt.get("--replace"):
            die(f"{out_path} already exists. Add --replace to rebuild it (comments stay, because they belong to the page id), "
                "or choose a new file name and --id for a rewrite, so the reviewed page stays as people saw it.")
        versions = [v for v in old.get("versions", []) if isinstance(v, dict) and isinstance(v.get("blocks"), list)]
        if old.get("hash") != digest and isinstance(old.get("blocks"), list):
            n = max([v.get("n", 0) for v in versions] + [0]) + 1
            versions.append({"n": n, "label": old.get("label", ""), "built": old.get("built", ""), "hash": old.get("hash", ""), "blocks": old["blocks"]})
            stem = os.path.splitext(os.path.basename(out_path))[0]
            snapshot = os.path.join(os.path.dirname(out_path), "versions", f"{stem}-v{n}.html")
    versions = versions[-MAX_VERSIONS:]
    for v in versions:
        v["diff"] = diff_html(v["blocks"], blocks)

    config = {"id": page_id, "title": title, "hash": digest, "built": today, "label": opt.get("--label", ""), "mode": mode,
              "api": api, "assistant": cfg["assistant_name"], "returnNote": cfg["return_instructions"], "settle": settle,
              "quiet": not cfg["show_help"], "maxComments": cfg["max_comments"], "maxFileMb": cfg["max_file_mb"], "css": css, "seed": seeds, "versions": versions, "blocks": blocks}
    inject = (START + "\n" + CONFIG_OPEN + js_json(config) + "</script>\n<script>\n" + js + "\n</script>\n" + END + "\n")

    if mode == "page":
        page, remote, missing = inline_assets(source, base)
        if theme:
            # On someone's own page a theme may only set variables for the comment tools (and declare a font).
            # Any other rule in the theme file is left out here, so the page's own styles are never touched.
            safe = "\n".join(re.findall(r"@font-face\s*\{[^}]*\}|:root\s*\{[^}]*\}", theme))
            if safe:
                inject = inject.replace(START + "\n", START + "\n<style>\n" + safe + "\n</style>\n", 1)
        ends = [m.start() for m in re.finditer(r"</body\s*>", page, re.I)]
        if ends:
            # The last </body>: an earlier one can sit inside a script as text.
            head, tail = page[:ends[-1]], page[ends[-1]:]
        else:
            note("the source is a piece of HTML, not a whole page, so it was wrapped in a plain page.")
            head = (f'<!doctype html>\n<html lang="{esc(cfg["lang"])}">\n<head>\n<meta charset="utf-8">\n'
                    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
                    f"<title>{esc(title)}</title>\n</head>\n<body>\n{page}\n")
            tail = "</body>\n</html>\n"
        final = head + inject + tail
        # The page is the source plus one block, and nothing else: its own markup is never edited.
        if final.replace(inject, "", 1) != head + tail or (ends and head + tail != page):
            die("the page did not come out as the source plus the comment tools. Nothing was written.")
    else:
        strip = f'<div class="pc-strip" data-pin-comments-skip>Review copy of {esc(title)}, built {today}' + (f" ({esc(opt['--label'])})" if opt.get("--label") else "") + "</div>"
        final = ("<!doctype html>\n"
                 f'<html lang="{esc(cfg["lang"])}">\n<head>\n<meta charset="utf-8">\n'
                 '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
                 f"<title>{esc(title)} (review)</title>\n<style>\n{shell}\n{theme}\n</style>\n</head>\n<body>\n{strip}\n"
                 f'<main class="pc-doc{" pc-compare" if mode == "compare" else ""}">\n{body}\n</main>\n'
                 + inject + "</body>\n</html>\n")

    # The same checks run on a dry run. Nothing is written until all of them pass.
    if final.count(START) != 1 or final.count(END) != 1 or final.count(CONFIG_OPEN) != 1:
        die("the comment tools did not land on the page exactly once. Nothing was written.")
    m = re.search(re.escape(CONFIG_OPEN) + r"(.*?)</script>", final, re.S)
    try:
        back = json.loads(m.group(1))
    except (ValueError, AttributeError):
        die("the page's settings block cannot be read back. Nothing was written.")
    if back.get("id") != page_id or back.get("blocks") != blocks or not back.get("css") or js not in final:
        die("the page's settings block did not survive the build. Nothing was written.")
    size = len(final.encode("utf-8"))
    if size > MAX_PAGE_BYTES:
        die(f"the page would be {size / 1048576:.0f} MB, mostly embedded pictures. Use smaller pictures and build again.")
    if remote:
        note(f"{len(remote)} {'file on the page loads' if len(remote) == 1 else 'files on the page load'} from the internet ({', '.join(clip(r, 50) for r in remote[:3])}{', ...' if len(remote) > 3 else ''}). "
             "Left as found, so the page needs a connection to look right.")
    if missing:
        note(f"{len(missing)} {'file the page names was' if len(missing) == 1 else 'files the page names were'} not found beside the source ({', '.join(clip(r, 50) for r in missing[:3])}{', ...' if len(missing) > 3 else ''}) and will not show.")
    if api:
        note(f"shared thread: this page reads and writes comments at {api}. It is no longer a no-network file.")

    for n in notes:
        print("note: " + n)
    summary = (f"page={out_path}  id={page_id}  mode={mode}  blocks={len(blocks)}  comments={len([c for c in seeds if not c.get('deleted')])}"
               f"  not_found={not_found}  versions={len(versions)}  internet_files={len(remote)}")
    if own_missing:
        print("check: FAILED  " + summary)
        print(f"{own_missing} {'note quotes' if own_missing == 1 else 'notes quote'} words that are not on the page. Copy each quote from the source exactly, then build again. Nothing was written.")
        return 1
    if opt.get("--dry-run"):
        print("check: ok (dry run, nothing written)  " + summary)
        return 0
    if snapshot:
        try:
            os.makedirs(os.path.dirname(snapshot), exist_ok=True)
            shutil.copyfile(out_path, snapshot)
        except OSError as e:
            die(f"cannot save the earlier version as {snapshot}: {e.strerror or e}. Nothing was changed.")
        print(f"kept: the earlier version is saved whole as {snapshot}")
    write_atomic(out_path, final)
    with open(out_path, "rb") as f:
        if len(f.read()) != size:
            die(f"the page on disk is not the page that was built: {out_path}")
    print("check: ok  " + summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
