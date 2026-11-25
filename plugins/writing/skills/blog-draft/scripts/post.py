#!/usr/bin/env python3
"""Check a blog post draft, then write it as a Markdown file and a clean HTML file.

    python3 post.py check post.md --source notes.txt
    python3 post.py build post.md --source notes.txt --out FOLDER [--name my-post] [--replace] [--fragment]
    python3 post.py types                      print the post types, word ranges, and metadata limits in force

Exit code 0: every check passed (build wrote the files). 1: the draft has problems, listed one per
line, and build wrote nothing. 2: the script could not run as asked; the reason is on one line.
Python 3 standard library only. Nothing is sent anywhere.

Every run needs --source FILE (the brief, notes, and anything the user confirmed, as plain text; repeat
it for several files) or --no-source (the user gave a topic and no material). With --source, every
number and every quotation in the draft must be in the source. `check` does everything `build` does
except write the files.

A post in a person's own voice (a talk, an interview, a speaker's script) is `type: transcript`, or any
type with --transcript. Then every sentence must closely match a sentence in the source, every heading
must be the speaker's or the slides' own words, and the post may not be longer than the source.

THE DRAFT FILE (post.md): a metadata block between two lines of three dashes, then the post in Markdown.

    ---
    type: announcement
    title: Northwind imports invoices overnight
    description: Import now runs overnight. In the March pilot, 212 of 240 accounts needed no manual fixes.
    slug: overnight-invoice-import
    excerpt: New customers used to wait two weeks to send a first invoice. Here is what changed.
    tags: product, onboarding
    image_alt: Import runs overnight title with visual of a spreadsheet turning into an invoice
    ---

    # Northwind imports invoices overnight

    The post, in Markdown.

One `name: value` per line. A value with a colon or a leading bracket in it goes in double quotes.
`type` is one of the names `post.py types` prints. `title` is the title as search results show it.
Any other name (author, image_brief, status) is kept and shown in the metadata block, in the order written.
`lang` sets the page language (en by default) and is not shown.

Markdown that is converted: headings (#), paragraphs, bullet and numbered lists (nested too), links
written inline as [text](address), **bold**, *italic*, > quotes, `code` and fenced code blocks, simple
pipe tables, and a line of three dashes as a rule. Everything else is shown as plain text, never run as HTML.
An image ![alt](file) becomes the placeholder [IMAGE: alt], because the page makes no network requests.
Any text in square brackets that is not a link is a placeholder: [IMAGE], [SOURCE NEEDED: pilot size].

SETTINGS (house rules, optional). Read from, in this order, later ones winning:
    ~/.claude/house-rules/blog-draft.json      personal
    ./.claude/house-rules/blog-draft.json      the current project (or the folder given with --project)
    --config FILE                              an explicit file
Lists marked (adds) are joined across files; everything else is replaced by the later file.
Keys:
    "lengths":           {"explainer": [800, 2000], "case-study": [600, 1200]}   words per type; a new name adds a type
    "heading_case":      "sentence" | "title" | "any"            the title and every heading ("sentence" by default)
    "proper_nouns":      ["Northwind", "Smart Import"]          (adds) names that keep their capitals in headings
    "opening_links":     "first-paragraph" | "opening-section" | "allow"   where a link is not wanted
    "repeat_links":      "never" | "closing" | "allow"           "closing": the last section may link a page again
    "not_citable_domains": ["example-news.com"]                  (adds) sites never linked as a source
    "own_domains":       ["northwind.example"]                   (adds) the publisher's own sites
    "link_tag":          "ref=blog.northwind.example"            every link to an outside site must carry this
    "known_acronyms":    ["CRM"]                                 (adds) acronyms that need no spelling out
    "also_flag":         ["synergy"]                             (adds) extra words to flag
    "em_dash":           "flag" | "allow"
    "contractions":      "prefer" | "any"                        "prefer" lists spelled-out forms (it is, do not)
    "metadata_required": ["title", "description", "slug", "excerpt", "tags", "image_alt"]
    "metadata_limits":   {"title": 60, "description": [110, 155], "excerpt": 300, "image_alt": 150,
                          "slug_words": 6, "tags": [1, 5]}       a number is a maximum; a pair is [least, most]
    "metadata_labels":   {"title": "Meta title"}                 the label shown for a field
    "type_names":        {"product-update": "Product update"}    how a post type is written in the metadata block
    "metadata_block":    "front-matter" | "top"                  "top": a bulleted block above the post in both files
    "links_new_tab":     true                                    links in the HTML open in a new tab
    "bold_h2":           true                                    second-level headings are bold in the HTML
    "skip":              ["percent"]                             (adds) checks to turn off, by the name in
                                                                 brackets on a "look again" line
"""
import argparse
import difflib
import html
import json
import os
import re
import sys
import tempfile
from html.parser import HTMLParser

sys.dont_write_bytecode = True
EXIT_OK, EXIT_PROBLEMS, EXIT_FAILED = 0, 1, 2
NAME = "blog-draft"


class Stop(Exception):
    pass


# name: ([least, most] words, what it is). Working defaults, not rules: house rules change them.
TYPES = {
    "explainer": ([800, 2000], "a standard post: an explainer, a how-to, a deep dive"),
    "product-update": ([800, 1500], "a new feature or version, for the people who use the product"),
    "announcement": ([500, 1200], "company news: a partnership, a hire, funding, an acquisition"),
    "launch": ([250, 400], "a launch, relaunch, or redesign being shown off"),
    "periodic-update": ([1200, 4000], "a monthly, quarterly, or yearly roundup"),
    "incident-notice": ([300, 450], "a security or incident notice the reader has to act on"),
    "incident-report": ([1500, 3500], "the full account after an incident"),
    "release-notes": ([400, 2000], "a version release for a technical or community audience"),
    "opinion": ([700, 1500], "a bylined argument about news or a trend"),
    "recap": ([500, 1200], "an event, community, or project recap"),
    "transcript": (None, "a talk, an interview, or a script published in the speaker's own words"),
}
META_LIMITS = {"title": [0, 60], "description": [110, 155], "excerpt": [0, 300], "image_alt": [0, 150],
               "slug_words": [1, 6], "tags": [1, 5]}
META_LABELS = {"type": "Post type", "title": "Title", "description": "Description", "slug": "URL slug",
               "excerpt": "Excerpt", "tags": "Tags", "image_alt": "Image alt text"}
META_ALIASES = {"meta_title": "title", "meta_description": "description", "url_slug": "slug", "url": "slug",
                "alt": "image_alt", "alt_text": "image_alt", "image_alt_text": "image_alt", "post_type": "type",
                "tag": "tags", "language": "lang"}
SKIPPABLE = ["image-placeholders", "word-count", "heading-case", "duplicate-heading", "opening-link", "front-page-link", "link-text",
             "bare-address", "closing-link", "acronyms", "contractions", "percent", "em-dash", "flagged-words",
             "scenarios", "launch-tells", "notice-tells", "metadata-style"]
DEFAULTS = {
    "lengths": {}, "heading_case": "sentence", "proper_nouns": [], "opening_links": "first-paragraph",
    "repeat_links": "never", "not_citable_domains": [], "own_domains": [], "link_tag": "", "known_acronyms": [],
    "also_flag": [], "em_dash": "flag", "contractions": "prefer",
    "metadata_required": ["title", "description", "slug", "excerpt", "tags", "image_alt"],
    "metadata_limits": {}, "metadata_labels": {}, "type_names": {}, "metadata_block": "front-matter", "links_new_tab": False,
    "bold_h2": False, "skip": [],
}
ADDS = ("proper_nouns", "not_citable_domains", "own_domains", "known_acronyms", "also_flag", "skip")
CHOICES = {"heading_case": ("sentence", "title", "any"),
           "opening_links": ("first-paragraph", "opening-section", "allow"),
           "repeat_links": ("never", "closing", "allow"), "em_dash": ("flag", "allow"),
           "contractions": ("prefer", "any"), "metadata_block": ("front-matter", "top")}

HYPE = ["revolutionary", "game-changing", "game changer", "cutting-edge", "world-class", "best-in-class",
        "next-level", "unleash", "supercharge", "mind-blowing", "excited to announce", "thrilled to",
        "proud to announce", "incredibly", "amazing", "let's dive in", "industry-leading"]
VAGUE_LINK = {"here", "click here", "this", "this link", "link", "read more", "learn more", "more", "this page",
              "this article", "this post", "check it out"}
ACRONYMS_OK = {"US", "USA", "UK", "EU", "UN", "AI", "CEO", "CFO", "CTO", "COO", "CMO", "VP", "HR", "PR", "IT",
               "FAQ", "PDF", "URL", "HTML", "CSS", "CSV", "ID", "OK", "TV", "AM", "PM", "UTC", "GMT", "USD",
               "EUR", "GBP", "PS", "DIY", "ASAP", "FYI", "PC", "SMS", "GPS", "API", "IOS", "TL", "DR", "NEW", "II",
               "III", "IV"}
SPELLED_OUT = re.compile(
    r"\b(it is|that is|here is|there is|what is|do not|does not|did not|is not|are not|was not|were not|cannot|"
    r"can not|will not|would not|should not|could not|have not|has not|we are|you are|they are|we have|you have|"
    r"they have|we will|you will|it will|let us)\b", re.IGNORECASE)
SCENARIO = re.compile(r"^(let[’']?s say|imagine |picture this|picture a |say you|suppose )", re.IGNORECASE)
LAUNCH_TELLS = ["leads with", "a subhead that", "sits under", "further down the page", "scrolling deeper",
                "the page opens with", "the navigation is organized", "the old ", "used to ", "no longer ",
                "is now framed", "the headline change", "changed completely"]
NOTICE_TELLS = ["rest assured", "security seriously", "privacy seriously", "abundance of caution",
                "no need to panic", "no need to worry", "nothing to worry about", "apologize for any inconvenience"]
SMALL_WORDS = {"a", "an", "the", "and", "but", "or", "nor", "for", "so", "yet", "as", "at", "by", "in", "of", "off",
               "on", "per", "to", "up", "via", "vs", "with", "from", "into", "over", "than", "is", "it", "be", "if"}
WORD_NUMS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
             "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12", "thirteen": "13",
             "fourteen": "14", "fifteen": "15", "sixteen": "16", "seventeen": "17", "eighteen": "18",
             "nineteen": "19", "twenty": "20", "thirty": "30", "forty": "40", "fifty": "50", "sixty": "60",
             "seventy": "70", "eighty": "80", "ninety": "90", "hundred": "100", "thousand": "1000"}
NUM_RE = re.compile(r"(?<![\w.,])\$?\d[\d,]*(?:\.\d+)?%?")
QUOTE_RE = re.compile(r"[\"“]([^\"“”]{12,})[\"”]")
SAFE_HREF = re.compile(r"(?i)^(https?://|mailto:|tel:|/|#|\./|\.\./)")
ALLOWED_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "ul", "ol", "li", "a", "strong", "em", "code", "pre",
                "blockquote", "hr", "br", "mark", "table", "thead", "tbody", "tr", "th", "td"}
CSS = """
:root{color-scheme:light}
body{margin:0;background:#ffffff;color:#1a1a1a;font-family:Arial,Helvetica,sans-serif;font-size:16px;line-height:1.6}
article,.meta{max-width:680px;margin:0 auto;padding:48px 24px}
.meta{padding-bottom:0}
.meta ul{margin:0;padding-left:20px}
h1{font-size:32px;line-height:1.2;margin:0 0 24px}
h2{font-size:24px;line-height:1.3;margin:40px 0 12px}
h3{font-size:19px;line-height:1.4;margin:32px 0 8px}
h4,h5,h6{font-size:16px;line-height:1.5;margin:24px 0 8px}
p,ul,ol,blockquote,pre,table{margin:0 0 16px}
li{margin:0 0 4px}
a{color:#0b57d0}
blockquote{border-left:3px solid #c8c6c0;padding-left:16px;color:#3d3c38}
code,pre{font-family:"Courier New",Courier,monospace;font-size:15px}
pre{background:#f4f3ef;padding:16px;overflow-x:auto}
mark{background:#ffe44d;color:#1a1a1a}
table{border-collapse:collapse;width:100%}
th,td{text-align:left;vertical-align:top;padding:8px 12px 8px 0;border-bottom:1px solid #d4d2cc}
hr{border:0;border-top:1px solid #d4d2cc;margin:32px 0}
""".strip()


# ---------------------------------------------------------------- reading files and settings

def read_text(path, what):
    if not os.path.exists(path):
        raise Stop(f"{what} not found: {path}")
    if os.path.isdir(path):
        raise Stop(f"{what} is a folder, not a file: {path}")
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    except UnicodeDecodeError:
        raise Stop(f"{what} is not UTF-8 text: {path}. Save it as plain text (UTF-8) and try again")
    except OSError as e:
        raise Stop(f"cannot read {what} {path}: {e.strerror}")
    if not text.strip():
        raise Stop(f"{what} is empty: {path}")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _pair(v, key, path):
    """A limit is a whole number (a maximum) or [least, most]."""
    if isinstance(v, bool):
        v = None
    if isinstance(v, int) and v >= 0:
        return [0, v]
    if (isinstance(v, list) and len(v) == 2 and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0
                                                    for x in v) and v[0] <= v[1]):
        return list(v)
    raise Stop(f'"{key}" in {path} must be a whole number or a pair like [800, 1500]')


def validate_settings(data, path):
    if not isinstance(data, dict):
        raise Stop(f"house rules file must hold one object of settings in curly braces: {path}")
    out = {}
    for k, v in data.items():
        if k not in DEFAULTS:
            raise Stop(f'unknown setting "{k}" in {path}. The settings are: {", ".join(DEFAULTS)}')
        if k in CHOICES:
            if v not in CHOICES[k]:
                raise Stop(f'"{k}" in {path} must be one of: {", ".join(CHOICES[k])}')
        elif k in ("links_new_tab", "bold_h2"):
            if not isinstance(v, bool):
                raise Stop(f'"{k}" in {path} must be true or false')
        elif k == "link_tag":
            if not isinstance(v, str) or (v and not re.fullmatch(r"[\w.~-]+=[\w.~%-]+", v)):
                raise Stop(f'"link_tag" in {path} must look like "ref=blog.example.com"')
        elif k in ("lengths", "metadata_limits"):
            if not isinstance(v, dict):
                raise Stop(f'"{k}" in {path} must be an object in curly braces, like {{"explainer": [800, 2000]}}')
            if k == "metadata_limits":
                for name in v:
                    if name not in META_LIMITS:
                        raise Stop(f'unknown name "{name}" under "metadata_limits" in {path}. '
                                   f'The names are: {", ".join(META_LIMITS)}')
            else:
                for name in v:
                    if name == "transcript":
                        raise Stop(f'"lengths" in {path} cannot set a range for "transcript": a transcript post '
                                   f"is as long as what was said, and never longer")
                    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
                        raise Stop(f'the type name "{name}" under "lengths" in {path} must be lowercase words '
                                   f"joined by hyphens")
            v = {name: _pair(x, f"{k}.{name}", path) for name, x in v.items()}
        elif k in ("metadata_labels", "type_names"):
            if not isinstance(v, dict) or not all(isinstance(a, str) and isinstance(b, str) and b.strip()
                                                  for a, b in v.items()):
                raise Stop(f'"{k}" in {path} must pair names with labels, like {{"title": "Meta title"}}')
            v = {(norm_key(a) if k == "metadata_labels" else a.strip().lower()): b.strip() for a, b in v.items()}
        else:  # a list of strings
            if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v):
                raise Stop(f'"{k}" in {path} must be a list of words in square brackets, like ["one", "two"]')
            v = [x.strip() for x in v]
            if k == "skip":
                for x in v:
                    if x not in SKIPPABLE:
                        raise Stop(f'"{x}" under "skip" in {path} is not a check that can be turned off. '
                                   f'Those are: {", ".join(SKIPPABLE)}')
            if k == "metadata_required":
                v = [norm_key(x) for x in v]
        out[k] = v
    return out


def load_settings(config=None, project=None):
    if project and not os.path.isdir(project):
        raise Stop(f"project folder not found: {project}")
    s = json.loads(json.dumps(DEFAULTS))
    paths = [os.path.expanduser(f"~/.claude/house-rules/{NAME}.json"),
             os.path.join(project or os.getcwd(), ".claude", "house-rules", f"{NAME}.json")]
    if config:
        if not os.path.isfile(config):
            raise Stop(f"house rules file not found: {config}")
        paths.append(config)
    used = []
    for p in paths:
        if not os.path.isfile(p):
            continue
        try:
            data = json.loads(read_text(p, "house rules file"))
        except ValueError as e:
            raise Stop(f"house rules file is not valid JSON: {p} ({e})")
        for k, v in validate_settings(data, p).items():
            if k in ADDS:
                s[k] = s[k] + [x for x in v if x not in s[k]]
            elif isinstance(v, dict):
                s[k].update(v)
            else:
                s[k] = v
        used.append(p)
    s["_files"] = used
    s["_lengths"] = {k: (list(v[0]) if v[0] else None) for k, v in TYPES.items()}
    s["_lengths"].update(s["lengths"])
    s["_limits"] = {k: list(v) for k, v in META_LIMITS.items()}
    s["_limits"].update(s["metadata_limits"])
    s["_labels"] = dict(META_LABELS)
    s["_labels"].update(s["metadata_labels"])
    return s


# ---------------------------------------------------------------- the metadata block

def norm_key(k):
    k = re.sub(r"[\s-]+", "_", k.strip().lower())
    return META_ALIASES.get(k, k)


def split_front_matter(text):
    """Return (metadata as an ordered dict, body lines as [(line number, text)])."""
    lines = text.split("\n")
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    meta = {}
    if i < len(lines) and lines[i].strip() == "---":
        j = i + 1
        while j < len(lines) and lines[j].strip() != "---":
            j += 1
        if j >= len(lines):
            raise Stop(f"the metadata block that opens on line {i + 1} never closes: end it with a line of "
                       f"three dashes")
        for n in range(i + 1, j):
            raw = lines[n]
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            m = re.match(r"^([A-Za-z][\w -]*?)\s*:(?:\s+(.*))?$", raw)
            if not m or raw[0] in " \t":
                raise Stop(f"line {n + 1} of the metadata block is not `name: value` on one line: {raw.strip()[:60]}")
            key, val = norm_key(m.group(1)), (m.group(2) or "").strip()
            if key in meta:
                raise Stop(f'the metadata block gives "{key}" twice (line {n + 1})')
            if val[:1] in ('"', "["):
                try:
                    val = json.loads(val)
                except ValueError:
                    if val[:1] == '"':
                        raise Stop(f'line {n + 1} of the metadata block: the quoted value for "{key}" is not closed '
                                   f'properly. Use straight double quotes and put a backslash before any quote inside')
                    if key == "tags" and val.endswith("]"):
                        val = [x.strip().strip("\"'") for x in val[1:-1].split(",") if x.strip()]
                if isinstance(val, list):
                    if not all(isinstance(x, str) for x in val):
                        raise Stop(f'line {n + 1} of the metadata block: "{key}" must be a list of plain words')
                elif not isinstance(val, str):
                    raise Stop(f'line {n + 1} of the metadata block: "{key}" must be text')
            elif len(val) > 1 and val[0] == "'" and val[-1] == "'":
                val = val[1:-1]
            if key == "tags" and isinstance(val, str):
                val = [x.strip() for x in val.split(",") if x.strip()]
            elif isinstance(val, list) and key != "tags":
                val = ", ".join(val)
            meta[key] = val
        i = j + 1
    body = [(n + 1, lines[n].replace("\t", "    ")) for n in range(i, len(lines))]
    return meta, body


# ---------------------------------------------------------------- Markdown to a tree

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*([^`]*)$")
ATX = re.compile(r"^ {0,3}(#{1,6})(?:\s+(.*?))?\s*$")
HR = re.compile(r"^ {0,3}([-*_])(?: *\1){2,} *$")
LIST = re.compile(r"^( *)(?:([-*+])|(\d{1,9})[.)])(?: +|$)")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$")
REF_DEF = re.compile(r"^ {0,3}\[[^\]]+\]:\s+\S+")
ESCAPABLE = set("\\`*_{}[]()#+-.!|<>~\"'")


def lead(s):
    return len(s) - len(s.lstrip(" "))


def block_start(text):
    return bool(FENCE.match(text) or ATX.match(text) or HR.match(text) or text.lstrip().startswith(">")
                or re.match(r"^ {0,3}(?:[-*+]|1[.)]) +\S", text))


def split_row(text):
    t = text.strip()
    if t.startswith("|"):
        t = t[1:]
    if t.endswith("|") and not t.endswith("\\|"):
        t = t[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", t)]


def parse_blocks(lines):
    """lines: [(line number, text)]. Returns a list of block dicts."""
    out, i, n = [], 0, len(lines)
    while i < n:
        no, text = lines[i]
        if not text.strip():
            i += 1
            continue
        m = FENCE.match(text)
        if m:
            mark, body, j = m.group(1), [], i + 1
            while j < n and not re.match(rf"^ {{0,3}}{re.escape(mark[0])}{{{len(mark)},}}\s*$", lines[j][1]):
                body.append(lines[j][1])
                j += 1
            out.append({"t": "code", "v": "\n".join(body), "line": no})
            i = j + 1
            continue
        m = ATX.match(text)
        if m:
            raw = re.sub(r"\s+#+\s*$", "", m.group(2) or "").strip()
            out.append({"t": "h", "level": len(m.group(1)), "c": parse_inline(raw, no), "line": no, "raw": raw})
            i += 1
            continue
        if HR.match(text):
            out.append({"t": "hr", "line": no})
            i += 1
            continue
        if text.lstrip().startswith(">") and lead(text) <= 3:
            inner = []
            while i < n and lines[i][1].lstrip().startswith(">") and lead(lines[i][1]) <= 3:
                inner.append((lines[i][0], re.sub(r"^ {0,3}> ?", "", lines[i][1])))
                i += 1
            out.append({"t": "quote", "c": parse_blocks(inner), "line": no})
            continue
        m = LIST.match(text)
        if m and lead(text) <= 3:
            indent, ordered = len(m.group(1)), m.group(3) is not None
            block = {"t": "ol" if ordered else "ul", "items": [], "line": no,
                     "start": int(m.group(3)) if ordered else 1}
            while i < n:
                m = LIST.match(lines[i][1])
                if not m or len(m.group(1)) != indent or (m.group(3) is not None) != ordered:
                    break
                width = len(m.group(0)) if lines[i][1][len(m.group(0)):].strip() else indent + 2
                need = min(width, indent + 2)
                item = [(lines[i][0], lines[i][1][len(m.group(0)):])]
                i += 1
                while i < n:
                    l = lines[i][1]
                    if not l.strip():
                        j = i
                        while j < n and not lines[j][1].strip():
                            j += 1
                        if j < n and lead(lines[j][1]) >= need:
                            item.append((lines[i][0], ""))
                            i += 1
                            continue
                        break
                    if lead(l) >= need:
                        item.append((lines[i][0], l[min(lead(l), width):]))
                        i += 1
                        continue
                    if LIST.match(l) or block_start(l):
                        break
                    item.append((lines[i][0], l.strip()))  # a paragraph line carried on without its indent
                    i += 1
                block["items"].append(parse_blocks(item))
                j = i
                while j < n and not lines[j][1].strip():
                    j += 1
                if j < n and j != i:
                    m2 = LIST.match(lines[j][1])
                    if m2 and len(m2.group(1)) == indent and (m2.group(3) is not None) == ordered:
                        i = j
            out.append(block)
            continue
        if "|" in text and i + 1 < n and TABLE_SEP.match(lines[i + 1][1]) and "-" in lines[i + 1][1]:
            head = split_row(text)
            if len(split_row(lines[i + 1][1])) == len(head):
                rows, j = [], i + 2
                while j < n and lines[j][1].strip() and "|" in lines[j][1]:
                    cells = split_row(lines[j][1])
                    cells = (cells + [""] * len(head))[:len(head)]
                    rows.append([parse_inline(c, lines[j][0]) for c in cells])
                    j += 1
                out.append({"t": "table", "head": [parse_inline(c, no) for c in head], "rows": rows, "line": no})
                i = j
                continue
        if REF_DEF.match(text):
            out.append({"t": "p", "c": [{"t": "ref", "v": text.strip(), "line": no}], "line": no})
            i += 1
            continue
        para = [text.strip() if not text.endswith("  ") else text.lstrip()]
        j = i + 1
        while j < n and lines[j][1].strip() and not block_start(lines[j][1]):
            if re.match(r"^ {0,3}=+\s*$", lines[j][1]):  # a title underlined with ===
                raw = " ".join(p.strip() for p in para)
                out.append({"t": "h", "level": 1, "c": parse_inline(raw, no), "line": no, "raw": raw})
                para, j = None, j + 1
                break
            nxt = lines[j][1]
            para.append(nxt.strip() if not nxt.endswith("  ") else nxt.lstrip())
            j += 1
        if para is not None:
            joined = "\n".join(para).rstrip()
            out.append({"t": "p", "c": parse_inline(joined, no), "line": no})
        i = j
    return out


def _skip_code(text, k):
    """If a code span opens at k, return the index just past it; else k + the length of the backtick run."""
    m = re.match(r"`+", text[k:])
    run = m.group(0)
    j = k + len(run)
    while True:
        j = text.find(run, j)
        if j == -1:
            return k + len(run), None
        end = j + len(run)
        if (end < len(text) and text[end] == "`") or text[j - 1] == "`":
            while end < len(text) and text[end] == "`":
                end += 1
            j = end
            continue
        return end, text[k + len(run):j]


def match_bracket(text, i):
    depth, k = 0, i
    while k < len(text):
        c = text[k]
        if c == "\\":
            k += 2
            continue
        if c == "`":
            k, _ = _skip_code(text, k)
            continue
        if c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return k
        k += 1
    return -1


def link_dest(text, pos):
    """text[pos] should be '('. Return (address, index past the closing paren) or None."""
    if pos >= len(text) or text[pos] != "(":
        return None
    k = pos + 1
    while k < len(text) and text[k] in " \n":
        k += 1
    if k < len(text) and text[k] == "<":
        end = text.find(">", k)
        if end == -1 or "\n" in text[k:end]:
            return None
        href, k = text[k + 1:end], end + 1
    else:
        start, depth = k, 0
        while k < len(text) and text[k] not in " \n":
            if text[k] == "\\" and k + 1 < len(text):
                k += 2
                continue
            if text[k] == "(":
                depth += 1
            elif text[k] == ")":
                if depth == 0:
                    break
                depth -= 1
            k += 1
        href = re.sub(r"\\(.)", r"\1", text[start:k])
    while k < len(text) and text[k] in " \n":
        k += 1
    if k < len(text) and text[k] in "\"'":
        end = text.find(text[k], k + 1)
        if end == -1:
            return None
        k = end + 1
        while k < len(text) and text[k] in " \n":
            k += 1
    if k < len(text) and text[k] == ")":
        return href.strip(), k + 1
    return None


def find_closer(text, start, c, run):
    k, n = start, len(text)
    while k < n:
        ch = text[k]
        if ch == "\\":
            k += 2
            continue
        if ch == "`":
            k, _ = _skip_code(text, k)
            continue
        if ch == c:
            j = k
            while j < n and text[j] == c:
                j += 1
            r = j - k
            closes = k > start and not text[k - 1].isspace() and (c == "*" or j >= n or not text[j].isalnum())
            if closes and r == run:
                return k
            if closes and r > run and not (run == 1 and r == 2):
                return k + r - run
            if run == 1 and r == 2:  # bold inside italic: step over it
                inner = text.find(c * 2, j)
                k = inner + 2 if inner != -1 else j
                continue
            k = j
            continue
        k += 1
    return -1


def parse_inline(text, line):
    out, buf, i, n = [], [], 0, len(text)

    def flush():
        if buf:
            out.append({"t": "text", "v": "".join(buf)})
            buf.clear()

    def ln(pos):
        return line + text.count("\n", 0, pos)

    while i < n:
        c = text[i]
        if c == "\\" and i + 1 < n:
            if text[i + 1] in ESCAPABLE:
                buf.append(text[i + 1])
                i += 2
                continue
            if text[i + 1] == "\n":
                flush()
                out.append({"t": "br"})
                i += 2
                continue
        if c == " " and re.match(r" {2,}\n", text[i:]):
            flush()
            out.append({"t": "br"})
            i += len(re.match(r" {2,}\n", text[i:]).group(0))
            continue
        if c == "`":
            end, code = _skip_code(text, i)
            if code is not None:
                flush()
                code = code.replace("\n", " ")
                if len(code) > 2 and code[0] == " " and code[-1] == " " and code.strip():
                    code = code[1:-1]
                out.append({"t": "code", "v": code})
            else:
                buf.append(text[i:end])
            i = end
            continue
        if c == "!" and text.startswith("![", i):
            close = match_bracket(text, i + 1)
            dest = link_dest(text, close + 1) if close != -1 else None
            if dest:
                flush()
                alt = re.sub(r"\s+", " ", text[i + 2:close]).strip()
                out.append({"t": "ph", "v": f"[IMAGE: {alt}]" if alt else "[IMAGE]", "line": ln(i)})
                i = dest[1]
                continue
        if c == "[":
            close = match_bracket(text, i)
            if close != -1:
                dest = link_dest(text, close + 1)
                if dest:
                    flush()
                    out.append({"t": "link", "href": dest[0], "c": parse_inline(text[i + 1:close], ln(i + 1)),
                                "line": ln(i)})
                    i = dest[1]
                    continue
                inner = text[i + 1:close]
                if text[close + 1:close + 2] == "[" and match_bracket(text, close + 1) != -1:
                    flush()
                    end = match_bracket(text, close + 1) + 1
                    out.append({"t": "ref", "v": text[i:end].replace("\n", " "), "line": ln(i)})
                    i = end
                    continue
                if inner.strip() and inner.strip().lower() != "x" and not inner.startswith("^"):
                    flush()
                    out.append({"t": "ph", "v": re.sub(r"\s+", " ", text[i:close + 1]), "line": ln(i)})
                    i = close + 1
                    continue
            buf.append(c)
            i += 1
            continue
        if c == "<":
            m = re.match(r"<((?:https?://|mailto:)[^\s<>]+)>", text[i:])
            if m:
                flush()
                out.append({"t": "link", "href": m.group(1), "c": [{"t": "text", "v": m.group(1)}], "line": ln(i),
                            "bare": True})
                i += len(m.group(0))
                continue
        if c in "hH" and re.match(r"(?i)https?://\S", text[i:]) and (i == 0 or not (text[i - 1].isalnum()
                                                                                  or text[i - 1] in "/=\"'")):
            url = re.match(r"[^\s<>\"]+", text[i:]).group(0)
            while url and (url[-1] in ".,;:!?'*_" or (url[-1] == ")" and url.count(")") > url.count("("))):
                url = url[:-1]
            flush()
            out.append({"t": "link", "href": url, "c": [{"t": "text", "v": url}], "line": ln(i), "bare": True})
            i += len(url)
            continue
        if c in "*_":
            j = i
            while j < n and text[j] == c:
                j += 1
            run = j - i
            prev = text[i - 1] if i else " "
            if run <= 3 and j < n and not text[j].isspace() and (c == "*" or not prev.isalnum()):
                end = find_closer(text, j, c, run)
                if end > j:
                    inner = parse_inline(text[j:end], ln(j))
                    node = {"t": "em", "c": inner} if run == 1 else {"t": "strong", "c": inner}
                    if run == 3:
                        node = {"t": "strong", "c": [{"t": "em", "c": inner}]}
                    flush()
                    out.append(node)
                    i = end + run
                    continue
            buf.append(text[i:j])
            i = j
            continue
        buf.append(c)
        i += 1
    flush()
    return out


# ---------------------------------------------------------------- the tree as text and as HTML

def e(s):
    return html.escape(s, quote=True)


def itext(nodes, links=True, ph=True, code=True):
    """Visible text of inline nodes."""
    out = []
    for nd in nodes:
        t = nd["t"]
        if t == "text":
            out.append(nd["v"].replace("\n", " "))
        elif t == "code":
            out.append(nd["v"] if code else " ")
        elif t in ("strong", "em"):
            out.append(itext(nd["c"], links, ph, code))
        elif t == "link":
            out.append(itext(nd["c"], links, ph, code) if (links or not nd.get("bare")) else " ")
        elif t in ("ph", "ref"):
            out.append(nd["v"] if ph else " ")
        elif t == "br":
            out.append(" ")
    return "".join(out)


def ihtml(nodes, s):
    out = []
    for nd in nodes:
        t = nd["t"]
        if t == "text":
            out.append(e(nd["v"]).replace("\n", " "))
        elif t == "code":
            out.append(f"<code>{e(nd['v'])}</code>")
        elif t == "strong":
            out.append(f"<strong>{ihtml(nd['c'], s)}</strong>")
        elif t == "em":
            out.append(f"<em>{ihtml(nd['c'], s)}</em>")
        elif t == "link":
            inner = ihtml(nd["c"], s)
            if SAFE_HREF.match(nd["href"]) and not re.search(r"[\x00-\x20<>\"]", nd["href"]):
                extra = ' target="_blank" rel="noopener noreferrer"' if s["links_new_tab"] else ""
                out.append(f'<a href="{e(nd["href"])}"{extra}>{inner}</a>')
            else:
                out.append(inner)
        elif t == "ph":
            out.append(f"<mark>{e(nd['v'])}</mark>")
        elif t == "ref":
            out.append(e(nd["v"]))
        elif t == "br":
            out.append("<br>")
    return "".join(out)


def bhtml(blocks, s, tight=False):
    out = []
    for b in blocks:
        t = b["t"]
        if t == "h":
            inner = ihtml(b["c"], s)
            if b["level"] == 2 and s["bold_h2"]:
                inner = f"<strong>{inner}</strong>"
            out.append(f"<h{b['level']}>{inner}</h{b['level']}>")
        elif t == "p":
            out.append(ihtml(b["c"], s) if tight else f"<p>{ihtml(b['c'], s)}</p>")
        elif t in ("ul", "ol"):
            start = f' start="{b["start"]}"' if t == "ol" and b["start"] != 1 else ""
            out.append(f"<{t}{start}>")
            for item in b["items"]:
                kinds = [x["t"] for x in item]
                is_tight = kinds[:1] == ["p"] and all(k in ("ul", "ol") for k in kinds[1:])
                if is_tight:
                    parts = [ihtml(item[0]["c"], s)] + ([bhtml(item[1:], s)] if item[1:] else [])
                    out.append("<li>" + "\n".join(parts) + "</li>")
                else:
                    out.append("<li>" + bhtml(item, s) + "</li>")
            out.append(f"</{t}>")
        elif t == "quote":
            out.append("<blockquote>\n" + bhtml(b["c"], s) + "\n</blockquote>")
        elif t == "code":
            out.append(f"<pre><code>{e(b['v'])}</code></pre>")
        elif t == "hr":
            out.append("<hr>")
        elif t == "table":
            rows = ["<table>", "<thead>", "<tr>" + "".join(f"<th>{ihtml(c, s)}</th>" for c in b["head"]) + "</tr>",
                    "</thead>", "<tbody>"]
            rows += ["<tr>" + "".join(f"<td>{ihtml(c, s)}</td>" for c in r) + "</tr>" for r in b["rows"]]
            out.append("\n".join(rows + ["</tbody>", "</table>"]))
    return "\n".join(out)


def btext(blocks, **kw):
    """Visible text of blocks, one chunk per block."""
    out = []
    for b in blocks:
        t = b["t"]
        if t in ("h", "p"):
            out.append(itext(b["c"], **kw))
        elif t in ("ul", "ol"):
            for item in b["items"]:
                out.append(btext(item, **kw))
        elif t == "quote":
            out.append(btext(b["c"], **kw))
        elif t == "code":
            out.append(b["v"] if kw.get("code", True) else " ")
        elif t == "table":
            for row in [b["head"]] + b["rows"]:
                out.append(" ".join(itext(c, **kw) for c in row))
    return "\n".join(out)


def leaves(blocks, depth=0):
    """Yield (block, inline nodes, kind) for every piece of running text, in reading order."""
    for b in blocks:
        t = b["t"]
        if t in ("h", "p"):
            yield b, b["c"], t
        elif t in ("ul", "ol"):
            for item in b["items"]:
                yield from leaves(item, depth + 1)
        elif t == "quote":
            yield from leaves(b["c"], depth + 1)
        elif t == "table":
            for row in [b["head"]] + b["rows"]:
                for cell in row:
                    yield b, cell, "cell"


def nodes_of(nodes, kind):
    for nd in nodes:
        if nd["t"] == kind:
            yield nd
        if "c" in nd:
            yield from nodes_of(nd["c"], kind)


def words(text):
    return re.findall(r"[^\W_](?:[\w'’-]|(?<=\d)[.,](?=\d))*", text)


def count_words(text):
    """The one word count used everywhere a number of words is printed or compared."""
    return len(words(text))


def norm(text):
    t = text.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", t.replace("\u2013", "-").replace("\u2014", "-")).strip()


def bare_number(tok):
    t = tok.strip("$%").replace(",", "")
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return t


def thousands(n):
    return f"{n:,}"


def host_of(url):
    m = re.match(r"(?i)https?://([^/?#]+)", url.strip())
    if not m:
        return ""
    h = m.group(1).lower().split("@")[-1].split(":")[0]
    return h[4:] if h.startswith("www.") else h


def on_domain(host, domains):
    for d in domains:
        d = d.lower().strip().lstrip(".")
        d = d[4:] if d.startswith("www.") else d
        if d and (host == d or host.endswith("." + d)):
            return True
    return False


def destination(url):
    """The page a link leads to, for telling whether two links go to the same place."""
    u = url.strip().split("#")[0]
    path, _, query = u.partition("?")
    keep = [q for q in query.split("&") if q and not re.match(r"(?i)(utm_\w+|ref|source)=", q)]
    m = re.match(r"(?i)(https?://)(www\.)?([^/]+)(.*)", path)
    if m:
        path = m.group(3).lower() + m.group(4)
    return path.rstrip("/") + ("?" + "&".join(keep) if keep else "")


# ---------------------------------------------------------------- a post in the speaker's own words

SPEAKER_SKIPS = {"word-count", "heading-case", "duplicate-heading", "closing-link", "contractions", "percent",
                 "acronyms", "flagged-words", "scenarios"}
IMAGE_WORDS = re.compile(r"(?i)\b(image|images|screenshot|screenshots|screen shot|photo|photos|picture|pictures|"
                         r"diagram|diagrams|chart|charts|figure|figures|illustration|graphic|graphics|video)\b")


def word_list(text):
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", norm(text))


def split_sentences(text):
    return [x for x in re.split(r"(?<=[.!?])[\"'”’)\]]*\s+", text.strip()) if x.strip()]


def has_run(needle, hay_text):
    """True when the words of needle appear together, in order, in the source."""
    return bool(needle) and (" " + " ".join(needle) + " ") in hay_text


class SpeakerSource:
    """The source cut into sentences, for finding the sentence a draft sentence came from."""

    def __init__(self, sources):
        self.sents = []
        for src in sources:
            for line in src.split("\n"):
                for sent in split_sentences(line):
                    t = word_list(sent)
                    if t:
                        self.sents.append(t)
        self.all = [w for t in self.sents for w in t]
        self.text = " " + " ".join(self.all) + " "
        self.windows = []
        for i in range(len(self.sents)):
            run = []
            for j in range(i, min(i + 3, len(self.sents))):
                run = run + self.sents[j]
                self.windows.append((set(run), run))

    def closeness(self, d):
        """The share of a draft sentence's words that sit, in runs of two or more, in one stretch of the source."""
        if has_run(d, self.text):
            return 1.0
        dset, best = set(d), 0.0
        for wset, w in self.windows:
            if len(dset & wset) < 0.5 * len(dset):
                continue
            blocks = difflib.SequenceMatcher(None, d, w, autojunk=False).get_matching_blocks()
            got = sum(b.size for b in blocks if b.size >= 2) / len(d)
            if got > best:
                best = got
                if best >= 0.95:
                    break
        return best


# ---------------------------------------------------------------- the checks

def check(meta, blocks, s, sources, type_override=None, words_override=None, transcript=False):
    """Return (problems, look-agains, placeholders, facts) as lists of strings, plus a dict of facts."""
    P, L, PH = [], [], []
    skip = set(s["skip"])
    ptype0 = (type_override or meta.get("type") or "").strip().lower()
    speaker = transcript or ptype0 == "transcript"
    if speaker:
        skip |= SPEAKER_SKIPS

    def on(name):
        return name not in skip

    def look(name, msg):
        if on(name):
            L.append(f"{msg} [{name}]")

    all_leaves = list(leaves(blocks))
    heads = [b for b in blocks if b["t"] == "h"]
    every_head = [b for b, _, k in all_leaves if k == "h"]
    ptype = (type_override or meta.get("type") or "").strip().lower()

    # ----- structure
    h1 = [b for b in every_head if b["level"] == 1]
    if not h1:
        P.append("the post has no title: start it with one line that begins with a single # ")
    elif len(h1) > 1:
        P.append(f"the post has {len(h1)} top-level headings (lines {', '.join(str(b['line']) for b in h1)}): "
                 f"keep one # line, the title, and make the rest ## ")
    elif blocks and blocks[0] is not h1[0]:
        P.append(f"the title (line {h1[0]['line']}) is not the first thing in the post: move it to the top")
    prev = 0
    for b in every_head:
        if not b["raw"].strip():
            P.append(f"line {b['line']}: a heading with no words")
        if prev and b["level"] > prev + 1:
            P.append(f"line {b['line']}: the heading \"{b['raw'][:50]}\" jumps from level {prev} to level "
                     f"{b['level']}: do not skip a level")
        prev = b["level"]
    seen = {}
    for b in every_head:
        key = norm(itext(b["c"]))
        if key and key in seen:
            look("duplicate-heading", f"line {b['line']}: the heading \"{b['raw'][:50]}\" also appears on line "
                                      f"{seen[key]}")
        seen.setdefault(key, b["line"])

    # ----- where the opening and the closing are
    top = [b for b in blocks if not (b["t"] == "h" and b["level"] == 1)]
    first_h2 = next((k for k, b in enumerate(top) if b["t"] == "h"), len(top))
    last_h2 = max((k for k, b in enumerate(top) if b["t"] == "h" and b["level"] == 2), default=None)
    opening = top[:first_h2]
    first_para = next((b for b in opening if b["t"] == "p" and words(itext(b["c"], ph=False))), None)
    closing = top[last_h2:] if last_h2 is not None else top[-1:]
    closing_ids = {id(b) for b, _, _ in leaves(closing)}
    if s["opening_links"] == "opening-section":
        opening_ids = {id(b) for b, _, _ in leaves(opening)}
    else:
        opening_ids = {id(first_para)} if first_para else set()
    if top and not first_para and not speaker:
        L.append("the post has no opening paragraph before its first section: open with what happened or what "
                 "the reader gets [opening]")

    # ----- words
    body_words = count_words(btext(top, links=False, ph=False, code=False))
    rng = None
    if words_override and not speaker:
        rng = words_override
    elif ptype in s["_lengths"]:
        rng = s["_lengths"][ptype]
    if not ptype:
        P.append(f"the metadata block has no type. Add a line such as `type: explainer`. The types are: "
                 f"{', '.join(s['_lengths'])}")
    elif ptype not in s["_lengths"]:
        P.append(f'"{ptype}" is not a post type. The types are: {", ".join(s["_lengths"])}')
    if rng and not rng[0] <= body_words <= rng[1]:
        side = "under" if body_words < rng[0] else "over"
        look("word-count", f"{thousands(body_words)} words is {side} the range for this type "
                           f"({thousands(rng[0])} to {thousands(rng[1])}). Cut what the reader does not need, or "
                           f"keep it short when there is less to say. Never pad")

    # ----- headings: case
    mid_caps = set()
    for b, nodes, kind in all_leaves:
        if kind == "h":
            continue
        txt = itext(nodes, links=False, ph=False, code=False)
        for m in re.finditer(r"[A-Za-z][A-Za-z'’-]*", txt):
            before = txt[:m.start()].rstrip(" \"'“‘(")
            if m.group(0)[0].isupper() and before and before[-1] not in ".!?:":
                mid_caps.add(m.group(0))
    proper = set()
    for name in s["proper_nouns"]:
        proper.update(re.findall(r"[A-Za-z][A-Za-z'’-]*", name))
    if s["heading_case"] != "any" and on("heading-case"):
        targets = [(b["line"], itext(b["c"], ph=False, code=False), "heading") for b in every_head]
        for line, txt, what in targets:
            odd = []
            toks = list(re.finditer(r"[A-Za-z][A-Za-z'’-]*", txt))
            for k, m in enumerate(toks):
                w = m.group(0)
                if (w.isupper() and len(w) > 1) or any(ch.isupper() for ch in w[1:]):
                    continue
                before = txt[:m.start()].rstrip(" \"'“‘(")
                starts = k == 0 or (before and before[-1] in ".!?:")
                if s["heading_case"] == "sentence":
                    if (w[0].isupper() and not starts and w not in proper and w not in mid_caps
                            and w not in ("I", "I'm", "I'll", "I've", "I'd")):
                        odd.append(w)
                elif w[0].islower() and (starts or (len(w) >= 4 and w.lower() not in SMALL_WORDS)):
                    odd.append(w)
            if odd:
                want = ("sentence case: capitals only on the first word and on names"
                        if s["heading_case"] == "sentence" else "title case")
                look("heading-case", f"line {line}: the {what} \"{txt.strip()[:60]}\" may not be in {want}. "
                                     f"Look at: {', '.join(dict.fromkeys(odd))}")

    # ----- links
    link_tag = s["link_tag"]
    seen_dest, later_text = {}, ""
    after_opening = [(b, nodes) for b, nodes, _ in all_leaves if id(b) not in opening_ids
                     and not (b["t"] == "h" and b["level"] == 1)]
    later_text = norm(" ".join(itext(nodes, ph=False) for _, nodes in after_opening))
    closing_has_link = False
    for b, nodes, kind in all_leaves:
        alone = kind == "p" and len(nodes) == 1 and nodes[0]["t"] == "link" and nodes[0].get("bare")
        for ref in nodes_of(nodes, "ref"):
            P.append(f"line {ref['line']}: a reference-style link ({ref['v'][:40]}). Write every link inline as "
                     f"[text](address)")
        if id(b) in closing_ids and (list(nodes_of(nodes, "link")) or
                                     any("LINK" in ph["v"].upper() for ph in nodes_of(nodes, "ph"))):
            closing_has_link = True
        for lk in nodes_of(nodes, "link"):
            href, text = lk["href"], re.sub(r"\s+", " ", itext(lk["c"])).strip()
            where = f"line {lk['line']}"
            if not href:
                P.append(f"{where}: the link \"{text[:40]}\" has no address. Give it one, or write "
                         f"[LINK NEEDED: what it should lead to] with no link")
                continue
            if not SAFE_HREF.match(href) or re.search(r"[\x00-\x20<>\"]", href):
                P.append(f"{where}: the address \"{href[:50]}\" is not a web, email, or phone link, so the link "
                         f"was left out of the HTML. Use a full address that starts with https://")
                continue
            if not text:
                P.append(f"{where}: a link with no words to click ({href[:50]})")
            host = host_of(href)
            if host and on_domain(host, s["not_citable_domains"]):
                P.append(f"{where}: links {host}, which the house rules say never to link as a source. Link the "
                         f"original it reports on, or drop the link and name the outlet in the sentence")
            if alone:
                continue  # a bare address on its own line is an embed
            if host and link_tag and not on_domain(host, s["own_domains"]):
                if not re.search(rf"[?&]{re.escape(link_tag)}(&|#|$)", href):
                    P.append(f"{where}: the link to {host} is missing the house tag ({link_tag})")
            if lk.get("bare"):
                look("bare-address", f"{where}: a bare address in a sentence ({href[:50]}). Put the link on the "
                                     f"words that say what it is")
            elif norm(text).strip(" .!:>") in VAGUE_LINK:
                look("link-text", f"{where}: the link text \"{text}\" does not say where it leads. Link the words "
                                  f"that name the destination")
            if host and re.fullmatch(r"(?i)https?://[^/?#]+/?(\?[^#]*)?(#.*)?", href) and not text.lower().endswith(host):
                look("front-page-link", f"{where}: \"{text[:40]}\" links a front page ({host}). Fine for naming an "
                                        f"organization. If the sentence points at one article, video, or product, "
                                        f"link that page")
            if href.lower().startswith(("mailto:", "tel:", "#")):
                continue
            dest = destination(href)
            in_closing = id(b) in closing_ids
            if id(b) in opening_ids and s["opening_links"] != "allow" and on("opening-link"):
                region = "opening paragraph" if s["opening_links"] == "first-paragraph" else "opening section"
                if len(norm(text)) >= 3 and norm(text) in later_text:
                    P.append(f"{where}: a link in the {region} (\"{text[:40]}\"). The opening keeps the reader in "
                             f"the post: take the link off here and put it on the later mention of the same words")
                else:
                    L.append(f"{where}: a link in the {region} (\"{text[:40]}\"). Allowed only because those words "
                             f"appear nowhere later. Keep it only if the reader needs it here [opening-link]")
            if s["repeat_links"] != "allow":
                first = seen_dest.get(dest)
                if first and not (s["repeat_links"] == "closing" and in_closing and not first[1]):
                    P.append(f"{where}: links {dest[:60]} again (first linked on line {first[0]}). Link each page "
                             f"once, on its first mention after the opening")
                elif first:
                    seen_dest[dest] = (first[0], True)
                else:
                    seen_dest[dest] = (lk["line"], in_closing)
    if top and not closing_has_link:
        look("closing-link", "the last section has no link. Give the reader one concrete next step: the page to "
                             "try, buy, read, or report to")

    # ----- prose habits a script can count
    prose = [(b, itext(nodes, links=False, ph=False, code=False)) for b, nodes, kind in all_leaves
             if not (b["t"] == "h" and b["level"] == 1)]
    meta_texts = [(k, v if isinstance(v, str) else ", ".join(v)) for k, v in meta.items() if k not in ("lang",)]
    everything = prose + [(None, v) for k, v in meta_texts if k not in ("slug", "type")]
    title_text = itext(h1[0]["c"], ph=False) if h1 else ""
    if s["em_dash"] == "flag" and on("em-dash"):
        hits = [f"line {b['line']}" if b else "the metadata block" for b, t in everything + [(h1[0] if h1 else None, title_text)]
                if "\u2014" in t]
        if hits:
            P.append(f"em dash in {', '.join(dict.fromkeys(hits))}. Use a comma, a colon, or two sentences [em-dash]")
    if on("flagged-words"):
        for w in HYPE + s["also_flag"]:
            hits = [f"line {b['line']}" if b else "the metadata block" for b, t in everything
                    if re.search(rf"(?<!\w){re.escape(w.lower())}(?!\w)", norm(t))]
            if hits:
                L.append(f"{', '.join(dict.fromkeys(hits))}: uses \"{w}\". Say what the thing does instead "
                         f"[flagged-words]")
    if s["contractions"] == "prefer" and on("contractions"):
        found = []
        for b, t in prose:
            if b["t"] == "h":
                continue
            for m in SPELLED_OUT.finditer(QUOTE_RE.sub(" ", t)):
                found.append((b["line"], m.group(0).lower()))
        if len(found) >= 3:
            sample = ", ".join(f'"{w}" (line {n})' for n, w in found[:5])
            L.append(f"{len(found)} spelled-out forms such as {sample}. Blog prose uses contractions (it's, "
                     f"doesn't) unless the two words carry stress on purpose [contractions]")
    for b, t in prose:
        m = re.search(r"\b\d[\d,.]*\s+percent\b", t)
        if m:
            look("percent", f"line {b['line']}: \"{m.group(0)}\". Write statistics with numerals and the % sign")
    scen = [b["line"] for b, nodes, kind in all_leaves if kind == "p" and SCENARIO.match(itext(nodes).strip())]
    if len(scen) > 1:
        look("scenarios", f"{len(scen)} paragraphs open a staged scenario (lines {', '.join(map(str, scen))}). "
                          f"Keep at most one, for the main feature, and fold the rest into plain description")
    tells = LAUNCH_TELLS if ptype == "launch" else NOTICE_TELLS if ptype.startswith("incident") else []
    name = "launch-tells" if ptype == "launch" else "notice-tells"
    for b, t in prose:
        for tell in tells:
            if tell in " " + norm(t) + " ":
                why = ("it narrates the page or talks down the old version. Show the new thing and say why it matters"
                       if ptype == "launch" else "it reassures instead of informing. State what happened and what to do")
                look(name, f"line {b['line']}: \"{tell.strip()}\": {why}")

    # ----- acronyms
    if on("acronyms"):
        known = ACRONYMS_OK | {a.upper() for a in s["known_acronyms"]}
        first_bare, spelled = {}, {}
        for b, nodes, kind in all_leaves:
            txt = itext(nodes, links=True, ph=False, code=False)
            for m in re.finditer(r"(?<![\w$#@/.-])([A-Z]{2,6})s?(?![\w-])", txt):
                a = m.group(1)
                if a in known or (kind == "h" and txt.strip().isupper()):
                    continue
                if txt[max(0, m.start() - 1):m.start()] == "(" and count_words(txt[:m.start()]) >= 2:
                    spelled.setdefault(a, b["line"])
                else:
                    first_bare.setdefault(a, (b["line"], len(spelled)))
        order = {}
        for b, nodes, kind in all_leaves:
            txt = itext(nodes, ph=False, code=False)
            for m in re.finditer(r"(?<![\w$#@/.-])([A-Z]{2,6})s?(?![\w-])", txt):
                order.setdefault(m.group(1), []).append(
                    (b["line"], txt[max(0, m.start() - 1):m.start()] == "(" and count_words(txt[:m.start()]) >= 2))
        for a, uses in order.items():
            if a in known or a not in first_bare:
                continue
            if not any(sp for _, sp in uses):
                L.append(f"line {uses[0][0]}: \"{a}\" is never spelled out. On first mention write the full term "
                         f"with the acronym in parentheses, or list it under known_acronyms [acronyms]")
            elif not uses[0][1]:
                line_sp = next(n for n, sp in uses if sp)
                L.append(f"line {uses[0][0]}: \"{a}\" is used before it is spelled out on line {line_sp}. Spell it "
                         f"out on the first mention [acronyms]")

    # ----- placeholders
    for b, nodes, kind in all_leaves:
        for ph in nodes_of(nodes, "ph"):
            PH.append(f"line {ph['line']}: {ph['v']}")
    for k, v in meta_texts:
        for m in re.finditer(r"\[[^\]\n]+\]", v):
            PH.append(f"metadata, {k}: {m.group(0)}")

    # ----- metadata
    limits = s["_limits"]
    for k in s["metadata_required"]:
        v = meta.get(k)
        if v is None or (isinstance(v, str) and not v.strip()) or v == []:
            P.append(f'the metadata block is missing "{k}"')
    for k in ("title", "description", "excerpt", "image_alt"):
        v = meta.get(k)
        if isinstance(v, str) and v.strip():
            lo, hi = limits[k]
            n = len(v.strip())
            if n > hi:
                P.append(f'metadata "{k}" is {n} characters; the most is {hi}. Shorten it by {n - hi}')
            elif n < lo:
                look("metadata-style", f'metadata "{k}" is {n} characters; aim for {lo} to {hi}')
    slug = meta.get("slug")
    if isinstance(slug, str) and slug.strip():
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug.strip()):
            P.append(f'metadata "slug" must be lowercase words joined by hyphens, with no spaces, capitals, or '
                     f'other marks: "{slug.strip()[:50]}"')
        else:
            lo, hi = limits["slug_words"]
            n = len(slug.strip().split("-"))
            if not lo <= n <= hi:
                look("metadata-style", f'metadata "slug" has {n} words; aim for {lo} to {hi}')
    tags = meta.get("tags")
    if isinstance(tags, list) and tags:
        lo, hi = limits["tags"]
        if not lo <= len(tags) <= hi:
            look("metadata-style", f'{len(tags)} tags; aim for {lo} to {hi}')
        if len({t.lower() for t in tags}) < len(tags):
            look("metadata-style", "the same tag is listed twice")
    d, x = meta.get("description"), meta.get("excerpt")
    if isinstance(d, str) and isinstance(x, str) and d.strip() and norm(d) == norm(x):
        look("metadata-style", "the excerpt repeats the description word for word. The description states the "
                               "fact for a searcher; the excerpt makes a reader want the post")
    alt = meta.get("image_alt")
    if isinstance(alt, str) and re.match(r"(?i)\s*(an? )?(image|picture|photo|graphic) of\b", alt):
        look("metadata-style", 'metadata "image_alt" opens with "image of" or similar. Start with what the image '
                               "shows, and with the words on the image if it has any")

    # ----- numbers and quotations against the source
    facts = {"unsourced_numbers": [], "checked_source": bool(sources)}
    where_texts = [(f"line {b['line']}", t) for b, t in
                   [(b, itext(nodes, links=False, ph=False, code=False)) for b, nodes, _ in all_leaves]]
    where_texts += [(f"metadata, {k}", v) for k, v in meta_texts if k in ("title", "description", "excerpt",
                                                                         "image_alt")]
    if sources:
        src = "\n".join(sources)
        src_norm = norm(src)
        nums = {bare_number(t) for t in NUM_RE.findall(src)}
        nums |= {dg for w, dg in WORD_NUMS.items() if re.search(rf"\b{w}\b", src_norm)}
        for where, t in where_texts:
            missing = []
            for tok in NUM_RE.findall(t):
                b_ = bare_number(tok)
                if b_ and b_ not in nums and tok not in missing:
                    missing.append(tok)
            if missing:
                P.append(f"{where}: number{'s' if len(missing) > 1 else ''} not in the source material: "
                         f"{', '.join(missing)}. Use the source's figure, cut it, or write [SOURCE NEEDED: what] and "
                         f"ask the user. Once the user confirms a figure, add it to the source file")
            for q in QUOTE_RE.findall(t):
                if count_words(q) >= 4 and norm(q).strip(" .,!?;:") not in src_norm:
                    P.append(f'{where}: quotes words that are not in the source material: "{q[:70]}". A quotation is '
                             f"copied exactly, or the quote marks come off and it is a paraphrase")
    else:
        for where, t in where_texts:
            for tok in NUM_RE.findall(t):
                facts["unsourced_numbers"].append(f"{tok} ({where})")
            for q in QUOTE_RE.findall(t):
                if count_words(q) >= 4:
                    P.append(f'{where}: a quotation with no source material to check it against: "{q[:60]}". Replace '
                             f"it with [QUOTE NEEDED: who, about what] and ask the user. If the user gave these "
                             f"words in the conversation, save them in a source file and pass --source")

    # ----- image placeholders
    images = [ph for _, nodes, _ in all_leaves for ph in nodes_of(nodes, "ph") if ph["v"].upper().startswith("[IMAGE")]
    section, per_section = 0, {}
    for b in top:
        if b["t"] == "h" and b["level"] == 2:
            section += 1
        for _, nodes, _ in leaves([b]):
            for ph in nodes_of(nodes, "ph"):
                if ph["v"].upper().startswith("[IMAGE"):
                    per_section.setdefault(section, []).append(ph["line"])
    for sec, lines in per_section.items():
        if len(lines) > 1:
            look("image-placeholders", f"{len(lines)} image placeholders in one section (lines "
                                       f"{', '.join(map(str, lines))}). Keep at most one per section")
    if len(images) > 1 + body_words // 150:
        look("image-placeholders", f"{len(images)} image placeholders in {thousands(body_words)} words. Keep the "
                                   f"cover placeholder and only the ones the notes name, and say in the report "
                                   f"where other images would fit")
    if sources and len(images) > 1 and not IMAGE_WORDS.search("\n".join(sources)):
        look("image-placeholders", f"{len(images)} image placeholders, and the source material names no image. "
                                   f"Keep the cover placeholder under the title and cut the rest")

    # ----- a post in the speaker's own words
    facts["speaker"] = None
    if speaker and sources:
        src = SpeakerSource(sources)
        for b in every_head:
            t = word_list(itext(b["c"], ph=False))
            if not t or has_run(t, src.text):
                continue
            if b["level"] == 1:
                L.append(f"line {b['line']}: the title \"{b['raw'][:60]}\" is not in the speaker's words. Use the "
                         f"talk's own title or the speaker's main claim, word for word, if one fits [speaker-title]")
            else:
                P.append(f"line {b['line']}: the heading \"{b['raw'][:60]}\" is not in the source. In a post in "
                         f"the speaker's own words, a heading is a slide title or a phrase the speaker said, "
                         f"word for word. Use one of those, or drop the heading")
        for b, nodes, kind in all_leaves:
            txt = itext(nodes, links=False, ph=False, code=False)
            if kind == "h":
                continue
            for sent in split_sentences(txt):
                d = word_list(sent)
                if not d:
                    continue
                short = sent.strip()[:80]
                if len(d) <= 3:
                    if not has_run(d, src.text):
                        P.append(f"line {b['line']}: \"{short}\" is not in the source. Keep the speaker's own "
                                 f"sentence, or cut this one")
                    continue
                c = src.closeness(d)
                if c < 0.6:
                    P.append(f"line {b['line']}: no sentence in the source is close to \"{short}\". Add no sentence "
                             f"the speaker did not say: cut it, and if the post needs the bridge, write "
                             f"[SOURCE NEEDED: what the speaker should add] or list it under Needs you")
                elif c < 0.8:
                    L.append(f"line {b['line']}: \"{short}\" is partly reworded from the source. Put the speaker's "
                             f"wording back unless this fixes a transcription error [speaker-wording]")
        source_words = sum(count_words(x) for x in sources)
        if body_words > source_words:
            P.append(f"the post is {thousands(body_words)} words and the source is {thousands(source_words)}. A "
                     f"cleaned transcript is never longer than what was said: cut what was added")
        facts["speaker"] = (body_words, source_words)

    facts.update(words=body_words, range=rng, type=ptype or "no type",
                 headings=[(b["level"], itext(b["c"]).strip(), b["line"]) for b in every_head])
    return P, L, PH, facts


# ---------------------------------------------------------------- building the files

def label_for(key, s):
    return s["_labels"].get(key) or key.replace("_", " ").capitalize()


def meta_items(meta, s):
    out = []
    for k, v in meta.items():
        if k == "lang":
            continue
        v = ", ".join(v) if isinstance(v, list) else v
        out.append((label_for(k, s), s["type_names"].get(v.strip().lower(), v) if k == "type" else v))
    return out


def front_matter(meta):
    lines = ["---"]
    for k, v in meta.items():
        lines.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
    return "\n".join(lines + ["---"])


def render(meta, body_lines, blocks, s, fragment=False):
    """Return (markdown text, html text, article html)."""
    body_md = "\n".join(t for _, t in body_lines).strip("\n") + "\n"
    article = bhtml(blocks, s)
    h1 = next((b for b in blocks if b["t"] == "h" and b["level"] == 1), None)
    title = itext(h1["c"]).strip() if h1 else (meta.get("title") or "Blog post")
    meta_html = ""
    if s["metadata_block"] == "top" and meta:
        md = "\n".join(f"- **{lab}:** {val}" for lab, val in meta_items(meta, s)) + "\n\n---\n\n" + body_md
        meta_html = ('<section class="meta">\n<ul>\n' +
                     "\n".join(f"<li><strong>{e(lab)}:</strong> {mark_placeholders(val)}</li>"
                               for lab, val in meta_items(meta, s)) + "\n</ul>\n<hr>\n</section>\n")
    else:
        md = (front_matter(meta) + "\n\n" if meta else "") + body_md
    if fragment:
        page = (meta_html + article + "\n") if meta_html else article + "\n"
    else:
        lang = meta.get("lang") if re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*", str(meta.get("lang", ""))) else "en"
        page = "\n".join([
            "<!doctype html>", f'<html lang="{lang}">', "<head>", '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">', f"<title>{e(title)}</title>",
            f"<style>\n{CSS}\n</style>", "</head>", "<body>",
            meta_html + "<article>", article, "</article>", "</body>", "</html>"]) + "\n"
    return md, page, article


def mark_placeholders(val):
    out, pos = [], 0
    for m in re.finditer(r"\[[^\]\n]+\]", val):
        out.append(e(val[pos:m.start()]))
        out.append(f"<mark>{e(m.group(0))}</mark>")
        pos = m.end()
    return "".join(out) + e(val[pos:])


class ReadBack(HTMLParser):
    """Reads the finished HTML the way a browser would, to confirm it shows what the draft says."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text, self.tags, self.hrefs, self.heads, self.stack, self.bad = [], set(), [], [], [], []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        if tag not in ("br", "hr"):
            self.stack.append(tag)
        for k, v in attrs:
            if k.startswith("on") or k in ("src", "style"):
                self.bad.append(f"{tag} {k}")
            if tag == "a" and k == "href":
                self.hrefs.append(v or "")
        if re.fullmatch(r"h[1-6]", tag):
            self.heads.append(int(tag[1]))

    def handle_endtag(self, tag):
        if tag in ("br", "hr"):
            return
        if not self.stack or self.stack[-1] != tag:
            self.bad.append(f"</{tag}> closes out of order")
        else:
            self.stack.pop()

    def handle_data(self, data):
        self.text.append(data)


def squeeze(text):
    return re.sub(r"\s+", "", text)


def read_back(article, blocks, s):
    """Compare what the HTML shows with what the draft says. Returns a reason, or '' when they match."""
    rb = ReadBack()
    rb.feed(article)
    rb.close()
    if rb.bad or rb.stack:
        return "the HTML is not well formed (" + ", ".join(rb.bad or rb.stack) + ")"
    extra = rb.tags - ALLOWED_TAGS
    if extra:
        return f"the HTML holds tags that should not be there ({', '.join(sorted(extra))})"
    if squeeze("".join(rb.text)) != squeeze(btext(blocks)):
        return "the text of the HTML does not match the text of the draft"
    want_heads = [b["level"] for b, _, k in leaves(blocks) if k == "h"]
    if rb.heads != want_heads:
        return "the headings in the HTML do not match the draft"
    want = [lk["href"] for _, nodes, _ in leaves(blocks) for lk in nodes_of(nodes, "link")
            if SAFE_HREF.match(lk["href"]) and not re.search(r"[\x00-\x20<>\"]", lk["href"])]
    if rb.hrefs != want:
        return "the links in the HTML do not match the draft"
    return ""


def slugify(text):
    t = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return "-".join(t.split("-")[:8]) or "post"


def parse_range(text):
    m = re.fullmatch(r"\s*(\d+)\s*(?:-|to)\s*(\d+)\s*", text or "")
    if not m or int(m.group(1)) > int(m.group(2)):
        raise Stop(f'--words takes a range such as 400-600, not "{text}"')
    return [int(m.group(1)), int(m.group(2))]


def cmd_check(a, build=False):
    s = load_settings(a.config, a.project)
    if a.metadata:
        s["metadata_block"] = {"top": "top", "none": "front-matter"}[a.metadata]
    if not a.source and not a.no_source:
        raise Stop("say where the facts come from: --source FILE (the brief, the notes, and anything the user "
                   "confirmed, saved as text) or --no-source (the user gave a topic and no material)")
    if a.source and a.no_source:
        raise Stop("give --source or --no-source, not both")
    text = read_text(a.draft, "draft")
    sources = [read_text(p, "source file") for p in (a.source or [])]
    meta, body = split_front_matter(text)
    blocks = parse_blocks(body)
    if not blocks:
        raise Stop(f"the draft has a metadata block and no post under it: {a.draft}")
    rng = parse_range(a.words) if a.words else None
    ptype = (a.type or meta.get("type") or "").strip().lower()
    if (a.transcript or ptype == "transcript") and not sources:
        raise Stop("a post in the speaker's own words needs the transcript: pass it with --source FILE")
    P, L, PH, facts = check(meta, blocks, s, sources, a.type, rng, transcript=a.transcript)
    if a.type:
        meta = dict(meta, type=a.type.strip().lower())
    md, page, article = render(meta, body, blocks, s, fragment=getattr(a, "fragment", False))
    why = read_back(article, blocks, s)
    if why:
        raise Stop(f"{why}, so nothing was written. This is a fault in the script, not in the draft: deliver the "
                   f"Markdown, say the HTML could not be made, and report the line that breaks it")
    if re.search(r"(?i)<(script|link|img|iframe|object|embed|form|input)\b", page):
        raise Stop("the HTML page would load something from outside itself, so nothing was written")

    print(f"Draft: {a.draft}")
    if s["_files"]:
        print("House rules read: " + ", ".join(s["_files"]))
    print("Headings, to read as a set:")
    for level, txt, line in facts["headings"]:
        print(f"  {'#' * level} {txt}")
    for msg in P:
        print(f"problem: {msg}")
    for msg in L:
        print(f"look again: {msg}")
    for msg in PH:
        print(f"placeholder: {msg}")
    if not facts["checked_source"]:
        nums = facts["unsourced_numbers"]
        print("No source material was given, so no number in the draft has been checked against anything."
              + (f" Numbers to confirm with the user or mark [SOURCE NEEDED]: {'; '.join(nums[:40])}" if nums
                 else " The draft states no numbers."))
    rng = facts["range"]
    rng_text = f"{facts['type']}: {thousands(rng[0])} to {thousands(rng[1])}" if rng else facts["type"]
    if facts.get("speaker"):
        print("Speaker's own words: every sentence and heading was compared with the source.")
        rng_text = f"{facts['type']}, in the speaker's words: the source is {thousands(facts['speaker'][1])}"

    def n_of(n, one, many):
        return f"{n} {one if n == 1 else many}"

    print("Paste the next line into the report unchanged, as plain text on a line of its own: no bullet, no bold, "
          "no label in front, nothing added after it.")
    print(f"Draft check: {n_of(len(P), 'problem', 'problems')}, {len(L)} to look at, "
          f"{n_of(len(PH), 'placeholder', 'placeholders')} left, {thousands(facts['words'])} words ({rng_text}).")
    if P:
        if build:
            print("Nothing was written. Fix every problem line and run build again.")
        return EXIT_PROBLEMS
    if not build or a.dry_run:
        return EXIT_OK

    name = slugify(a.name or (meta.get("slug") if isinstance(meta.get("slug"), str) else "") or
                   next((t for lv, t, _ in facts["headings"] if lv == 1), "post"))
    out = os.path.abspath(a.out)
    if os.path.exists(out) and not os.path.isdir(out):
        raise Stop(f"--out is a file, not a folder: {out}")
    targets = [(os.path.join(out, name + ".md"), md), (os.path.join(out, name + ".html"), page)]
    for path, content in targets:
        if os.path.exists(path) and not a.replace:
            try:
                same = open(path, encoding="utf-8").read() == content
            except (OSError, UnicodeDecodeError):
                same = False
            if not same:
                raise Stop(f"{path} already exists and differs from this draft, so nothing was written. If the user "
                           f"may have edited that file, read it first and carry their edits over. Then pass "
                           f"--replace to overwrite it, or --name to write under a new name")
    try:
        os.makedirs(out, exist_ok=True)
        temps = []
        for path, content in targets:
            fd, tmp = tempfile.mkstemp(dir=out, prefix=".blog-draft-", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
            temps.append((tmp, path))
        for tmp, path in temps:
            os.replace(tmp, path)
    except OSError as err:
        for tmp, _ in locals().get("temps", []):
            if os.path.exists(tmp):
                os.remove(tmp)
        raise Stop(f"could not write into {out}: {err.strerror}")
    for path, _ in targets:
        print(f"Wrote {path}")
    return EXIT_OK


def cmd_types(a):
    s = load_settings(a.config, a.project)
    print("Post types and their word ranges (defaults unless house rules changed them):")
    for name, rng in s["_lengths"].items():
        what = TYPES[name][1] if name in TYPES else "added by house rules"
        mark = "  (set by house rules)" if name in s["lengths"] else ""
        size = f"{thousands(rng[0])} to {thousands(rng[1])} words" if rng else "never longer than its source"
        print(f"  {name}: {size}. {what[0].upper() + what[1:]}.{mark}")
    print("Metadata limits (defaults, not platform rules; Google publishes no character limit for titles or "
          "descriptions):")
    units = {"slug_words": "words", "tags": "tags"}
    for name, rng in s["_limits"].items():
        mark = "  (set by house rules)" if name in s["metadata_limits"] else ""
        print(f"  {name}: {rng[0]} to {rng[1]} {units.get(name, 'characters')}{mark}")
    print(f"Required metadata: {', '.join(s['metadata_required'])}")
    print(f"heading_case: {s['heading_case']}  opening_links: {s['opening_links']}  repeat_links: "
          f"{s['repeat_links']}  em_dash: {s['em_dash']}  contractions: {s['contractions']}  metadata_block: "
          f"{s['metadata_block']}")
    return EXIT_OK


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Stop(f"{message}. Usage: post.py check DRAFT.md --source NOTES.txt, post.py build DRAFT.md "
                   f"--source NOTES.txt --out FOLDER, post.py types")


def main(argv=None):
    ap = Parser(description="Check a blog post draft and write it as Markdown and clean HTML.")
    sub = ap.add_subparsers(dest="cmd", parser_class=Parser)
    common = Parser(add_help=False)
    common.add_argument("--config", help="a house-rules JSON file (keys at the top of this script)")
    common.add_argument("--project", metavar="DIR",
                        help=f"the project folder whose .claude/house-rules/{NAME}.json applies")
    for name in ("check", "build"):
        p = sub.add_parser(name, parents=[common])
        p.add_argument("draft")
        p.add_argument("--source", action="append", metavar="FILE",
                       help="the brief, notes, and confirmed facts as plain text; repeatable")
        p.add_argument("--no-source", action="store_true", help="the user gave a topic and no material")
        p.add_argument("--type", help="the post type, when the metadata block does not give one")
        p.add_argument("--words", metavar="LEAST-MOST", help="a word range the user asked for, such as 400-600")
        p.add_argument("--transcript", action="store_true",
                       help="the post is in a person's own voice: compare every sentence with the source")
        p.add_argument("--metadata", choices=("top", "none"),
                       help="top: put the metadata block above the post in both files")
        p.add_argument("--fragment", action="store_true",
                       help="write only the post's HTML, with no page around it, for a CMS HTML box")
        p.add_argument("--dry-run", action="store_true", help="run every check and write nothing")
        if name == "build":
            p.add_argument("--out", required=True, help="the folder to write the two files into")
            p.add_argument("--name", help="the file name to use (default: the slug)")
            p.add_argument("--replace", action="store_true", help="overwrite files this skill wrote earlier")
    sub.add_parser("types", parents=[common])
    a = ap.parse_args(argv)
    if a.cmd in ("check", "build"):
        return cmd_check(a, build=a.cmd == "build")
    if a.cmd == "types":
        return cmd_types(a)
    raise Stop("say what to do: post.py check, build, or types (the top of the script shows each)")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Stop as err:
        print(f"post.py: {err}", file=sys.stderr)
        sys.exit(EXIT_FAILED)
    except KeyboardInterrupt:
        print("post.py: stopped", file=sys.stderr)
        sys.exit(EXIT_FAILED)
    except Exception as err:  # never show a traceback: say what happened in one line
        print(f"post.py: could not finish ({type(err).__name__}: {err}). Nothing was written. The draft format is "
              f"at the top of scripts/post.py", file=sys.stderr)
        sys.exit(EXIT_FAILED)
