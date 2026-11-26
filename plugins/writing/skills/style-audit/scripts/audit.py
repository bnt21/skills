#!/usr/bin/env python3
"""Check copy against the mechanical rules of a style guide.

    python3 audit.py draft.md --rules rules.md        one file
    python3 audit.py site/ docs/ --rules rules.md     folders (text, Markdown, and HTML files)
    python3 audit.py --rules rules.md < draft.txt     pasted text on standard input
    python3 audit.py draft.md --json                  machine-readable output
    python3 audit.py --rules rules.md --show-rules    check a rules file and list what it holds
    python3 audit.py --report-head --copy "pasted text" --guide "the rename in the message" \
        --mode fix --high 2 --medium 0 --low 0 --kept 1
                                                      print the two fixed lines that open every report

It reads every surface of a file, not only the paragraphs: headings, buttons, labels, table
cells, alt text, tooltips, link text, page titles and descriptions, front matter, and the file
name. Each finding carries the file, the line, where on the page it sits, the text, the rule,
a suggested fix, and a severity.

What it finds, from the rules file:
  - banned terms
  - retired or renamed terms, with the replacement; also phrases that describe the retired
    thing, and the old name inside file names, link addresses, and code
  - terms that must be written one exact way (capitals, hyphens, spacing), with exceptions
  - phrases to flag for a person's judgment
  - heading case and closing punctuation, by surface
  - page title and description lengths, and required tags
And always, unless switched off in the rules file: doubled words, two articles in a row,
"a" or "an" before the wrong sound, a sentence that starts lowercase, one word spelled two
ways, "click here" link text, images with no alt text, more than one top heading, and links
to local files that are not there.

It finds candidates. It does not decide. A term can be right in one sentence and wrong in the
next, so nothing is replaced: every hit is for a reader to judge.

Exit code 0: ran, nothing found. 1: ran, findings listed. 2: could not run; there is no result.
Python 3 standard library only. Nothing is written to disk and nothing is sent anywhere.

Rules files are Markdown: tables under the headings Banned terms, Retired terms, Casing,
Flag for judgment, Leave alone, Names that keep capitals, Surfaces, Metadata, General checks.
The format, with a filled example, is in rules-format.md beside this skill's SKILL.md.
Rules are read from, in this order, a later file winning where two files name the same term:
    ~/.claude/house-rules/style-audit.md      personal
    ./.claude/house-rules/style-audit.md      the current project (or the folder given with --project)
    --rules FILE                              an explicit file (repeatable)
"""
import argparse
import bisect
import difflib
import fnmatch
import json
import os
import re
import sys
import urllib.parse
from html.parser import HTMLParser

ME = "audit.py"
EXIT_CLEAN, EXIT_FOUND, EXIT_ERROR = 0, 1, 2
SEVERITIES = ("high", "medium", "low", "review")
RANK = {s: i for i, s in enumerate(SEVERITIES)}
HOUSE_FILE = "style-audit.md"
TEXT_EXTS = (".md", ".markdown", ".mdx", ".txt", ".text", ".html", ".htm")
HTML_EXTS = (".html", ".htm")
SKIP_DIRS = {"node_modules", "__pycache__"}

FILL = chr(0xFFFC)   # stands in for code, addresses, and phrases to leave alone, one for each character replaced
BREAK = chr(0x2028)  # a hard line break inside a block: the next word starts a new piece of text
# Curly quotes, the no-break space, and the two odd hyphens, each mapped to the plain character of the same width.
CURLY = {0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0xA0: " ", 0x2010: "-", 0x2011: "-"}

DEFAULT_CHECKS = {
    "doubled words": True, "articles": True, "sentence starts": True, "inconsistent spelling": True,
    "link text": True, "alt text": True, "one h1": True, "local links": True, "mixed heading case": True,
}
DEFAULT_CHECKS_PLAIN = ("doubled words, two articles in a row, \"a\" or \"an\" before the wrong sound, sentences that "
                        "start lowercase, one word spelled two ways, heading case that is mixed, \"click here\" link "
                        "text, images with no alt text, more than one top heading, page titles over 60 characters or "
                        "missing, descriptions over 160 characters or missing, and links to local files that are not there")
META_TEXT_FIELDS = ("title", "description", "og:title", "og:description", "twitter:title", "twitter:description")
META_PRESENCE_FIELDS = ("canonical", "og:type", "og:image", "twitter:card")
DEFAULT_META = {"title": {"min": None, "max": 60, "required": None, "suffix": None},
                "description": {"min": None, "max": 160, "required": None, "suffix": None}}
GENERIC_LINK_TEXT = {"click here", "here", "this", "this link", "link", "this page", "click", "tap here", "click this link"}
ABBREV = {"e.g", "i.e", "eg", "ie", "etc", "vs", "approx", "ca", "cf", "no", "al", "inc", "ltd", "co", "st", "mr", "mrs",
          "ms", "dr", "prof", "jr", "sr", "ed", "eds", "est", "min", "max", "dept", "vol", "pp", "fig", "figs", "esp"}
MINOR_WORDS = {"a", "an", "the", "and", "but", "or", "nor", "for", "so", "yet", "as", "at", "by", "in", "of", "on", "per",
               "to", "up", "via", "vs", "with", "from", "into", "onto", "over", "than", "that", "upon", "amid", "is", "are",
               "be", "it", "if", "off", "out", "its", "your", "you", "our", "we", "my", "not"}
CALENDAR = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "january", "february", "march",
            "april", "may", "june", "july", "august", "september", "october", "november", "december"}

SECTIONS = {
    "banned": ("banned terms", "banned words", "banned", "banned language", "words to avoid"),
    "retired": ("retired terms", "renamed terms", "retired and renamed terms", "retired or renamed terms", "retired", "old names"),
    "casing": ("casing", "capitalization", "required casing", "exact spelling", "capitals"),
    "flag": ("flag for judgment", "flag for review", "judgment calls", "check in context"),
    "leave": ("leave alone", "never flag", "allowed"),
    "names": ("names that keep capitals", "names that keep their capitals", "names", "proper nouns"),
    "surfaces": ("surfaces",),
    "metadata": ("metadata", "metadata lengths"),
    "checks": ("general checks",),
}
SECTION_TITLE = {"banned": "Banned terms", "retired": "Retired terms", "casing": "Casing", "flag": "Flag for judgment",
                 "leave": "Leave alone", "names": "Names that keep capitals", "surfaces": "Surfaces",
                 "metadata": "Metadata", "checks": "General checks"}
COMMON_COLS = {
    "except": ("except", "exceptions", "except in", "allowed in", "fine in"),
    "severity": ("severity", "level", "priority"),
    "skip_on": ("skip on", "not on", "skip"),
    "only_on": ("only on", "applies on", "on surfaces"),
}
COLS = {
    "banned": dict(COMMON_COLS,
                   term=("term", "terms", "word", "words", "phrase", "banned term", "banned", "don't use", "do not use", "avoid", "find"),
                   use=("use instead", "instead", "fix", "suggestion", "replace with", "use", "say instead"),
                   note=("note", "notes", "why", "reason", "rule")),
    "retired": dict(COMMON_COLS,
                    term=("old term", "old terms", "old", "old name", "retired term", "retired", "term", "terms", "find",
                          "don't use", "do not use", "avoid", "was"),
                    use=("use instead", "new term", "new name", "new", "replace with", "use", "now", "instead"),
                    also=("also look for", "also search for", "describes it", "described as", "descriptions", "what it does"),
                    note=("note", "notes", "why", "reason", "rule")),
    "casing": dict(COMMON_COLS,
                   term=("write it as", "write as", "correct form", "term", "terms", "use", "spelling", "form"),
                   note=("note", "notes", "why", "reason", "rule")),
    "flag": dict(COMMON_COLS,
                 term=("phrase", "phrases", "term", "terms", "word", "words", "find"),
                 note=("question", "question to ask", "ask", "check", "what to check", "note", "notes", "why", "rule")),
    "surfaces": {"surface": ("surface", "name"), "files": ("files", "file", "applies to", "paths"),
                 "case": ("heading case", "headings", "case"),
                 "end": ("headings end with", "heading ends with", "ends with", "end", "closing punctuation")},
    "metadata": {"field": ("field", "tag"), "min": ("shortest", "min", "minimum", "at least"),
                 "max": ("longest", "max", "maximum", "at most", "limit"),
                 "required": ("required", "must have", "needed"),
                 "suffix": ("ignore suffix after", "ignore site name after", "stop counting at")},
    "checks": {"check": ("check", "name"), "setting": ("setting", "on or off", "on/off", "value", "state")},
    "leave": {"phrase": ("phrase", "phrases", "term", "terms", "leave alone", "never flag", "allowed")},
    "names": {"phrase": ("name", "names", "phrase", "term", "terms", "proper noun")},
}
REQUIRED_COLS = {"banned": ("term",), "retired": ("term", "use"), "casing": ("term",), "flag": ("term",),
                 "surfaces": ("surface",), "metadata": ("field",), "checks": ("check", "setting"),
                 "leave": ("phrase",), "names": ("phrase",)}
DEFAULT_SEVERITY = {"banned": "high", "retired": "high", "casing": "medium", "flag": "review"}
START_WORDS = {"start of sentence", "start of a sentence", "sentence start", "start of sentences", "first word",
               "start of a sentence or heading"}
SUFFIX_WORDS = {"pipe": r"\s*\|\s*", "dash": r"\s+[-–—]\s+", "colon": r"\s*:\s+"}


def fail(message):
    """Stop with one readable line. Exit code 2 keeps an error apart from a result."""
    print(f"{ME}: {message}", file=sys.stderr)
    sys.exit(EXIT_ERROR)


# ---------------------------------------------------------------- rules file

def norm_key(s):
    return re.sub(r"\s+", " ", s.translate(CURLY).strip().lower())


def norm_heading(s):
    s = re.sub(r"[*_`]", "", s.translate(CURLY))
    s = re.sub(r"^\s*\d+[.)]\s*", "", s)
    return re.sub(r"\s+", " ", s).strip(" :.").lower()


def section_kind(title):
    t = norm_heading(title)
    for kind, names in SECTIONS.items():
        if t in names:
            return kind
    return None


def near_section(title):
    t = norm_heading(title)
    every = [n for names in SECTIONS.values() for n in names]
    close = difflib.get_close_matches(t, every, n=1, cutoff=0.8)
    if not close:
        return None
    for kind, names in SECTIONS.items():
        if close[0] in names:
            return SECTION_TITLE[kind]
    return None


def looks_like_rules(header):
    """The table kind whose columns this header row fits completely, or None. Used to catch a rule table under the wrong heading."""
    names = [norm_heading(c) for c in header if c.strip()]
    for kind in ("banned", "retired", "casing", "flag", "surfaces", "metadata", "checks"):
        known = [n for group in COLS[kind].values() for n in group]
        needed = [COLS[kind][k] for k in REQUIRED_COLS[kind]]
        if names and all(n in known for n in names) and all(any(n in group for n in names) for group in needed):
            return SECTION_TITLE[kind]
    return None


def clean_cell(c):
    c = re.sub(r"(?i)<br\s*/?>", ", ", c).strip()
    for mark in ("**", "__", "`", "*", "_"):
        if len(c) > 2 * len(mark) and c.startswith(mark) and c.endswith(mark) and mark not in c[len(mark):-len(mark)]:
            c = c[len(mark):-len(mark)].strip()
    return c


def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells, cur, i, in_code = [], [], 0, False
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    cells.append("".join(cur))
    return [clean_cell(c) for c in cells]


def is_separator(line):
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return bool(cells) and "-" in line and all(re.fullmatch(r":?-+:?", c) for c in cells)


def split_items(cell):
    """Split a cell into its items at commas. A pattern (/.../) or a "quoted item" is kept whole."""
    cell = cell.strip()
    if not cell:
        return []
    if re.fullmatch(r"/.+/i?", cell):
        return [(cell, False)]
    items, cur, quoted = [], [], False
    for ch in cell.translate(CURLY):
        if ch == '"':
            quoted = not quoted
            cur.append(ch)
        elif ch == "," and not quoted:
            items.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    items.append("".join(cur))
    out = []
    for it in items:
        it = it.strip()
        was_quoted = len(it) > 1 and it.startswith('"') and it.endswith('"')
        it = it.strip('"').strip("`").strip()
        if it:
            out.append((it, was_quoted))
    return out


def literal_regex(term, kind):
    """A term as typed. A space or hyphen in it matches either one, and a plain plural is matched too.
    A term that must be written one exact way (kind "casing") is also found closed up, so the
    one right form can be told from every other form."""
    t = term.translate(CURLY)
    if not re.search(r"\w", t):
        return re.compile("(?P<t>" + re.escape(t) + ")")
    tokens = [x for x in re.split(r"[\s\-]+", t) if x]
    if kind == "casing":   # PayLink is also looked for as "Pay Link" and "pay-link"
        tokens = [y for x in tokens for y in re.split(r"(?<=[a-z])(?=[A-Z])", x) if y]
    sep = r"[\s\-_]*" if kind == "casing" else r"[\s\-_*]+"
    body = sep.join(re.escape(x) for x in tokens)
    if kind != "casing" and re.search(r"[^aeiou\W\d_]y$", t, re.IGNORECASE):   # synergy also finds synergies
        body = body[:-1] + "(?:y|ies)"
    pre = r"(?<!\w)" if re.match(r"\w", t) else ""
    plural = r"(?P<pl>e?s)?" if t[-1].isalpha() else ""
    post = r"(?!\w)" if re.search(r"\w$", t) else ""
    return re.compile(pre + "(?P<t>" + body + ")" + plural + post, re.IGNORECASE)


def slug_regex(term):
    """The term as it would sit in a file name, a link address, or code: quick-pay, quick_pay, QuickPay."""
    tokens = [x for x in re.split(r"[\s\-]+", term.translate(CURLY)) if x]
    if len("".join(tokens)) < 5 or not all(re.fullmatch(r"\w+", x) for x in tokens):
        return None
    return re.compile(r"[-_./ ]?".join(re.escape(x) for x in tokens), re.IGNORECASE)


class Rules:
    def __init__(self):
        self.terms = {}        # key -> rule
        self.leave = []
        self.names = []
        self.surfaces = {}     # name -> {"files": [...], "case": ..., "end": ...}, in file order
        self.metadata = {}
        self.checks = dict(DEFAULT_CHECKS)
        self.sources = []      # {"label", "path", "counts"}
        self.notices = []      # things a person should know on every run (a rules section that held nothing)
        self.unread = []       # tables outside any rules section: listed by --show-rules, otherwise quiet

    def count(self, kind):
        return sum(1 for r in self.terms.values() if r["kind"] == kind)

    def total(self):
        return len(self.terms) + len(self.surfaces) + len(self.metadata) + len(self.leave) + len(self.names)


def read_utf8(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().lstrip(chr(0xFEFF))
    except FileNotFoundError:
        fail(f"{what} not found: {path}")
    except IsADirectoryError:
        fail(f"{path} is a folder; {what} must be one file")
    except UnicodeDecodeError:
        fail(f"{path} is not plain text (UTF-8). Word and PDF files must be saved or pasted as text first.")
    except OSError as e:
        fail(f"cannot read {path}: {e.strerror}")


def load_rules_file(rules, path, label, explicit):
    """Read one Markdown rules file into `rules`. Rows in this file replace earlier rows for the same term."""
    text = read_utf8(path, "rules file")
    if path.lower().endswith(".json"):
        fail(f"{path} is a JSON file. Rules files are Markdown tables: see rules-format.md in this skill.")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    counts = {k: 0 for k in SECTIONS}
    stack, in_fence, seen_here, i = [], None, {}, 0
    section_has_rows, section_line = {}, {}

    def current():
        for level, kind, title in reversed(stack):
            if kind:
                return kind, title
        return None, (stack[-1][2] if stack else "")

    def where(row_line):
        return f"{path}, line {row_line}"

    while i < len(lines):
        line = lines[i]
        fence = re.match(r"^\s{0,3}(```|~~~)", line)
        if fence:
            in_fence = None if in_fence == fence.group(1) else (in_fence or fence.group(1))
            i += 1
            continue
        if in_fence:
            i += 1
            continue
        h = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if h:
            level = len(h.group(1))
            while stack and stack[-1][0] >= level:
                stack.pop()
            kind = section_kind(h.group(2))
            stack.append((level, kind, h.group(2).strip()))
            if kind:
                section_line.setdefault((kind, h.group(2).strip()), i + 1)
            i += 1
            continue
        kind, title = current()
        bullet = re.match(r"^\s*[-*+•]\s+(.*\S)\s*$", line)
        if bullet and kind in ("leave", "names"):
            phrase = clean_cell(bullet.group(1)).strip('"“”')
            if phrase:
                target = rules.leave if kind == "leave" else rules.names
                if phrase not in target:
                    target.append(phrase)
                counts[kind] += 1
                section_has_rows[kind] = True
            i += 1
            continue
        if "|" in line and i + 1 < len(lines) and is_separator(lines[i + 1]) and "|" in lines[i + 1]:
            header = split_row(line)
            j = i + 2
            body = []
            while j < len(lines) and "|" in lines[j] and lines[j].strip():
                body.append((j + 1, split_row(lines[j])))
                j += 1
            if kind is None:
                guess = near_section(title) if title else None
                if guess:
                    fail(f"the table under \"{title}\" ({where(i + 1)}) is not read: no rules section has that name. "
                         f"Did you mean \"{guess}\"?")
                noted = any(norm_heading(t).startswith("note") for _, _, t in stack)
                fits = looks_like_rules(header)
                if fits and not noted:
                    shown = " | ".join(c for c in header if c.strip())
                    above = f"the heading above it, \"{title}\", is not a rules section" if title else "it has no rules heading above it"
                    fail(f"columns not recognized: the table \"{shown}\" ({where(i + 1)}) looks like a {fits} table, but {above}, "
                         f"so its rows would be skipped. Put it under one of these headings: {', '.join(SECTION_TITLE.values())}. "
                         f"If it is not a rule table, put it under a heading that starts with \"Notes\".")
                rules.unread.append(f"{label}: the table under \"{title or 'the top of the file'}\" (line {i + 1}) is not a "
                                    f"rules table and was not read. Rules sections are: {', '.join(SECTION_TITLE.values())}.")
            else:
                load_table(rules, kind, title, header, body, path, i + 1, counts, seen_here)
                section_has_rows[kind] = True
            i = j
            continue
        if line.strip().startswith("|") and kind:
            fail(f"the table under \"{title}\" ({where(i + 1)}) needs a header row with a row of dashes under it, "
                 f"like | Term | Note | then |---|---|")
        i += 1

    for (kind, title), ln in section_line.items():
        if not section_has_rows.get(kind):
            rules.notices.append(f"{label}: \"{title}\" (line {ln}) has no table under it, so nothing was read from it.")
    loaded = sum(counts.values())
    if explicit and not loaded:
        fail(f"no rules found in {path}. Rules go in tables under headings such as "
             f"\"Banned terms\", \"Retired terms\", \"Casing\": see rules-format.md in this skill.")
    rules.sources.append({"label": label, "path": path, "counts": {k: v for k, v in counts.items() if v}})


def map_columns(kind, title, header, path, line_no):
    cols, known = {}, COLS[kind]
    for idx, raw in enumerate(header):
        name = norm_heading(raw)
        if not name:
            continue
        for key, names in known.items():
            if name in names:
                if key in cols:
                    fail(f"the table under \"{title}\" ({path}, line {line_no}) has two columns that mean \"{names[0]}\"")
                cols[key] = idx
                break
        else:
            shown = ", ".join(v[0].capitalize() for v in known.values())
            fail(f"column not recognized: \"{raw}\" in the table under \"{title}\" ({path}, line {line_no}). "
                 f"Columns for this table: {shown}.")
    for need in REQUIRED_COLS[kind]:
        if need not in cols:
            fail(f"the table under \"{title}\" ({path}, line {line_no}) needs a \"{known[need][0].capitalize()}\" column")
    return cols


def cell(row, cols, key):
    idx = cols.get(key)
    return row[idx].strip() if idx is not None and idx < len(row) else ""


def load_table(rules, kind, title, header, body, path, line_no, counts, seen_here):
    cols = map_columns(kind, title, header, path, line_no)
    for row_line, row in body:
        at = f"{path}, line {row_line}"
        if not any(c.strip() for c in row):
            continue
        if kind in ("leave", "names"):
            phrase = cell(row, cols, "phrase").strip('"“”')
            if phrase:
                target = rules.leave if kind == "leave" else rules.names
                if phrase not in target:
                    target.append(phrase)
                counts[kind] += 1
            continue
        if kind == "surfaces":
            load_surface(rules, row, cols, at)
            counts[kind] += 1
            continue
        if kind == "metadata":
            load_meta(rules, row, cols, at)
            counts[kind] += 1
            continue
        if kind == "checks":
            name, setting = norm_key(cell(row, cols, "check")), norm_key(cell(row, cols, "setting"))
            if name not in DEFAULT_CHECKS:
                fail(f"unknown check \"{cell(row, cols, 'check')}\" ({at}). Checks: {', '.join(DEFAULT_CHECKS)}.")
            if setting not in ("on", "off"):
                fail(f"\"{cell(row, cols, 'check')}\" ({at}) must be set to on or off, not \"{cell(row, cols, 'setting')}\"")
            rules.checks[name] = setting == "on"
            counts[kind] += 1
            continue
        items = split_items(cell(row, cols, "term"))
        if not items:
            fail(f"a row in the table under \"{title}\" has no term ({at})")
        severity = norm_key(cell(row, cols, "severity")) or DEFAULT_SEVERITY[kind]
        if severity not in SEVERITIES:
            fail(f"severity \"{cell(row, cols, 'severity')}\" ({at}) must be one of: {', '.join(SEVERITIES)}")
        use = cell(row, cols, "use")
        if kind == "retired" and not use:
            fail(f"\"{items[0][0]}\" ({at}) is listed as retired with nothing to use instead. "
                 f"Fill in \"Use instead\", or move the row to \"Banned terms\".")
        excepts, start_ok = [], False
        for it, _ in split_items(cell(row, cols, "except")):
            if norm_key(it) in START_WORDS:
                if kind != "casing":
                    fail(f"\"{it}\" ({at}) only means something in the \"Casing\" table")
                start_ok = True
            else:
                excepts.append(it.translate(CURLY))
        skip_on = {norm_key(it) for it, _ in split_items(cell(row, cols, "skip_on"))}
        only_on = {norm_key(it) for it, _ in split_items(cell(row, cols, "only_on"))}
        if skip_on and only_on:
            fail(f"\"{items[0][0]}\" ({at}) has both \"Skip on\" and \"Only on\"; use one of them")
        also = []
        for it, _ in split_items(cell(row, cols, "also")):
            also.append((it, compile_item(it, "also", at)[0]))
        for term, was_quoted in items:
            rx, is_pattern = compile_item(term, kind, at, was_quoted)
            key = ("/" + term) if is_pattern else norm_key(term)
            if key in seen_here:
                fail(f"\"{term}\" is listed twice in {path} (lines {seen_here[key]} and {row_line}). Keep one row.")
            seen_here[key] = row_line
            rules.terms[key] = {
                "kind": kind, "term": term, "rx": rx, "pattern": is_pattern, "use": use, "also": also,
                "except": excepts, "start_ok": start_ok, "severity": severity, "skip_on": skip_on, "only_on": only_on,
                "note": cell(row, cols, "note"), "file": path, "line": row_line,
                "slug": None if is_pattern or kind != "retired" else slug_regex(term),
            }
            counts[kind] += 1


def compile_item(term, kind, at, was_quoted=False):
    m = re.fullmatch(r"/(.+)/(i?)", term)
    if m:
        try:
            return re.compile(m.group(1), re.IGNORECASE if m.group(2) else 0), True
        except re.error as e:
            fail(f"the pattern {term} ({at}) is not a valid pattern: {e}")
    note = re.search(r"\(([^()]*\s[^()]*\s[^()]*)\)", term)
    if note and not was_quoted:
        fail(f"the term \"{term}\" ({at}) has a note in brackets, \"({note.group(1)})\", so it would never match. "
             f"Move the note to the Note column, or put the whole term in double quotes if the brackets belong to it.")
    return literal_regex(term, kind), False


def load_surface(rules, row, cols, at):
    name = norm_key(cell(row, cols, "surface"))
    if not name:
        fail(f"a row in the \"Surfaces\" table has no surface name ({at})")
    case = norm_key(cell(row, cols, "case")).replace(" case", "") or "any"
    case = {"off": "any", "not enforced": "any", "either": "any"}.get(case, case)
    if case not in ("sentence", "title", "any"):
        fail(f"heading case \"{cell(row, cols, 'case')}\" for surface \"{name}\" ({at}) must be sentence, title, or any")
    end = norm_key(cell(row, cols, "end")) or "any"
    end = {"a period": "period", "full stop": "period", "none": "no period", "no closing period": "no period",
           "no full stop": "no period", "either": "any"}.get(end, end)
    if end not in ("period", "no period", "any"):
        fail(f"\"{cell(row, cols, 'end')}\" for surface \"{name}\" ({at}) must be period, no period, or any")
    files = [it for it, _ in split_items(cell(row, cols, "files"))]
    rules.surfaces[name] = {"files": files, "case": case, "end": end}


def load_meta(rules, row, cols, at):
    raw = cell(row, cols, "field")
    field = norm_key(raw)
    field = {"meta description": "description", "page title": "title", "meta title": "title", "title tag": "title",
             "canonical link": "canonical", "canonical url": "canonical"}.get(field, field)
    if field not in META_TEXT_FIELDS + META_PRESENCE_FIELDS:
        fail(f"unknown metadata field \"{raw}\" ({at}). Fields: {', '.join(META_TEXT_FIELDS + META_PRESENCE_FIELDS)}.")
    entry = {"min": None, "max": None, "required": None, "suffix": None}
    for key, label in (("min", "Shortest"), ("max", "Longest")):
        val = cell(row, cols, key)
        if val:
            if field in META_PRESENCE_FIELDS:
                fail(f"\"{raw}\" ({at}) has no length to measure; leave {label} empty and use the Required column")
            if not re.fullmatch(r"\d+", val):
                fail(f"{label} for \"{raw}\" ({at}) must be a whole number of characters, not \"{val}\"")
            entry[key] = int(val)
    if entry["min"] is not None and entry["max"] is not None and entry["min"] > entry["max"]:
        fail(f"\"{raw}\" ({at}): Shortest ({entry['min']}) is larger than Longest ({entry['max']})")
    req = norm_key(cell(row, cols, "required"))
    if req:
        if req not in ("yes", "no"):
            fail(f"Required for \"{raw}\" ({at}) must be yes or no, not \"{cell(row, cols, 'required')}\"")
        entry["required"] = req == "yes"
    suffix = norm_key(cell(row, cols, "suffix"))
    if suffix:
        if suffix not in SUFFIX_WORDS:
            fail(f"\"{cell(row, cols, 'suffix')}\" for \"{raw}\" ({at}) must be one of: {', '.join(SUFFIX_WORDS)}")
        entry["suffix"] = suffix
    rules.metadata[field] = entry


def load_all_rules(args):
    rules = Rules()
    project = args.project or os.getcwd()
    if args.project and not os.path.isdir(args.project):
        fail(f"project folder not found: {args.project}")
    if not args.no_house_rules:
        for label, p in (("personal rules", os.path.join(os.path.expanduser("~"), ".claude", "house-rules", HOUSE_FILE)),
                         ("project rules", os.path.join(project, ".claude", "house-rules", HOUSE_FILE))):
            if os.path.isfile(p):
                load_rules_file(rules, p, label, explicit=False)
    for p in args.rules or []:
        if not os.path.isfile(p):
            fail(f"rules file not found: {p}" if not os.path.isdir(p) else f"{p} is a folder; --rules takes one file")
        load_rules_file(rules, p, os.path.basename(p), explicit=True)
    for phrase in args.allow or []:
        if phrase and phrase not in rules.leave:
            rules.leave.append(phrase)
    known = set(rules.surfaces) | {"default"}
    for r in rules.terms.values():
        for s in sorted(r["skip_on"] | r["only_on"]):
            if s not in known:
                fail(f"\"{r['term']}\" ({r['file']}, line {r['line']}) names the surface \"{s}\", "
                     f"which is not in a \"Surfaces\" table. Surfaces: {', '.join(sorted(known))}.")
    if args.surface and norm_key(args.surface) not in known:
        fail(f"surface \"{args.surface}\" is not in a \"Surfaces\" table. Surfaces: {', '.join(sorted(known))}.")
    return rules


# ---------------------------------------------------------------- reading files

class Seg:
    """A run of text from one place in a file: a paragraph, a heading, a button, an alt text."""
    __slots__ = ("where", "raw", "text", "offsets", "linenos", "count_nl", "spans", "level", "match", "links")

    def __init__(self, where, raw, chunks, text=None, count_nl=False, spans=None, level=0):
        self.where, self.raw = where, raw
        self.text = raw if text is None else text
        self.offsets = [c[0] for c in chunks]
        self.linenos = [c[1] for c in chunks]
        self.count_nl, self.spans, self.level, self.match = count_nl, spans or [], level, None
        self.links = []   # (start, end) of each stretch of link text

    def where_at(self, off):
        """The surface at this position: link text is reported as its own surface."""
        if not self.where.startswith("heading") and any(a <= off < b for a, b in self.links):
            return "link text"
        return self.where

    def end_line(self, s, e):
        return self.line_at(max(s, e - 1))

    def line_at(self, off):
        k = max(0, bisect.bisect_right(self.offsets, off) - 1)
        line = self.linenos[k]
        if self.count_nl:
            line += self.raw.count("\n", self.offsets[k], off)
        return line

    def excerpt(self, s, e, pad=48):
        a, b = max(0, s - pad), min(len(self.raw), e + pad)
        out = re.sub(r"\s+", " ", self.raw[a:b].replace(FILL, " ").replace(BREAK, " ")).strip()
        return ("…" if a > 0 else "") + out + ("…" if b < len(self.raw) else "")


class Doc:
    def __init__(self, path, shown, kind):
        self.path, self.shown, self.kind = path, shown, kind
        self.segs, self.headings, self.links, self.images, self.code = [], [], [], [], []
        self.addresses = []   # (line, text): web addresses, emails, and file names written out in running text
        self.meta, self.ids, self.is_page, self.has_front_matter, self.surface = {}, set(), False, False, "default"


BLOCK_TAGS = {"address", "article", "aside", "blockquote", "body", "button", "caption", "dd", "details", "dialog", "div",
              "dl", "dt", "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "head",
              "header", "hr", "html", "label", "legend", "li", "main", "nav", "ol", "optgroup", "option", "p", "pre",
              "section", "select", "summary", "table", "tbody", "td", "textarea", "tfoot", "th", "thead", "title", "tr", "ul"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "math"}
CODE_TAGS = {"code", "pre", "kbd", "samp", "var", "tt"}
EMPH_TAGS = {"b", "strong", "em", "i", "mark", "q", "u", "cite"}
WHERE_TAGS = (({"title"}, "page title"), ({"button"}, "button"), ({"label", "legend", "option", "summary"}, "label"),
              ({"th"}, "table header"), ({"td"}, "table"), ({"figcaption", "caption"}, "caption"),
              ({"blockquote"}, "quote"), ({"li", "dt", "dd"}, "list item"))


class Page(HTMLParser):
    def __init__(self, doc):
        super().__init__(convert_charrefs=True)
        self.doc, self.stack = doc, []
        self.buf, self.buf_len, self.where, self.level, self.spans, self.emph, self.link = [], 0, None, 0, [], [], None
        self.link_spans = []

    def line(self):
        return self.getpos()[0]

    def skipping(self):
        return any(t in SKIP_TAGS for t in self.stack)

    def flush(self):
        text = "".join(c[0] for c in self.buf)
        if text.replace(FILL, "").replace(BREAK, "").strip():
            offsets, pos = [], 0
            for chunk, ln in self.buf:
                offsets.append((pos, ln))
                pos += len(chunk)
            where = self.where or "body"
            seg = Seg(where, text, offsets, count_nl=True, spans=self.spans, level=self.level)
            seg.links = self.link_spans
            seg.text = blank_addresses(self.doc, text, seg.line_at)
            self.doc.segs.append(seg)
            clean = re.sub(r"\s+", " ", text.replace(FILL, " ").replace(BREAK, " ")).strip()
            first_line = seg.line_at(len(text) - len(text.lstrip()))
            if where.startswith("heading"):
                self.doc.headings.append({"level": self.level, "text": clean, "line": first_line, "seg": seg})
            elif where == "page title":
                self.doc.meta["title"] = (clean, first_line)
        self.buf, self.buf_len, self.where, self.level, self.spans, self.emph = [], 0, None, 0, [], []
        self.link_spans = []
        if self.link is not None:
            self.link["start"] = 0

    def add(self, text, line):
        if not self.buf and not text.strip():
            return
        if self.where is None:
            self.where, self.level = "body", 0
            for t in reversed(self.stack):
                if re.fullmatch(r"h[1-6]", t):
                    self.where, self.level = f"heading (H{t[1]})", int(t[1])
                    break
                hit = next((name for tags, name in WHERE_TAGS if t in tags), None)
                if hit:
                    self.where = hit
                    break
        self.buf.append((text, line))
        self.buf_len += len(text)

    def attr_seg(self, where, value, line):
        value = (value or "").strip()
        if value:
            seg = Seg(where, value, [(0, line)])
            seg.text = blank_addresses(self.doc, value, seg.line_at)
            self.doc.segs.append(seg)

    def handle_decl(self, decl):
        if decl.lower().startswith("doctype"):
            self.doc.is_page = True

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        line = self.line()
        raw = self.get_starttag_text() or ""

        def at(value):
            pos = raw.find(value) if value else -1
            return line + (raw.count("\n", 0, pos) if pos > 0 else 0)

        if tag in ("html", "head"):
            self.doc.is_page = True
        if self.skipping():
            if tag not in VOID_TAGS:
                self.stack.append(tag)
            return
        for key in ("id", "name"):
            if a.get(key) and (key == "id" or tag == "a"):
                self.doc.ids.add(a[key])
        if tag == "meta":
            key = (a.get("name") or a.get("property") or "").strip().lower()
            if key in META_TEXT_FIELDS + META_PRESENCE_FIELDS and key != "title":
                content = re.sub(r"\s+", " ", a.get("content", "")).strip()
                self.doc.meta[key] = (content, at(a.get("content")))
                if key in META_TEXT_FIELDS:
                    self.attr_seg(f"metadata: {key}", content, at(a.get("content")))
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.doc.meta["canonical"] = (a.get("href", "").strip(), line)
        if tag in ("img", "area") or (tag == "input" and a.get("type", "").lower() == "image"):
            self.doc.images.append({"alt": a["alt"] if "alt" in a else None, "line": line, "src": a.get("src", ""),
                                    "decorative": a.get("role") == "presentation" or a.get("aria-hidden") == "true"})
            self.attr_seg("alt text", a.get("alt"), at(a.get("alt")))
            if self.link is not None and a.get("alt"):
                self.link["parts"].append(a["alt"])
        if tag == "input" and a.get("type", "").lower() in ("submit", "button", "reset"):
            self.attr_seg("button", a.get("value"), at(a.get("value")))
        self.attr_seg("title attribute", a.get("title"), at(a.get("title")))
        self.attr_seg("aria-label", a.get("aria-label"), at(a.get("aria-label")))
        self.attr_seg("placeholder", a.get("placeholder"), at(a.get("placeholder")))
        if tag in BLOCK_TAGS:
            self.flush()
        if tag == "br":
            if self.buf:
                self.add(BREAK, line)
        elif tag == "a" and "href" in a:
            self.link = {"href": a["href"].strip(), "line": line, "parts": [], "start": self.buf_len,
                         "labeled": bool(a.get("aria-label") or a.get("title"))}
        elif tag in EMPH_TAGS:
            self.emph.append(self.buf_len)
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag not in self.stack:
            return
        if tag in EMPH_TAGS and self.emph:
            self.spans.append((self.emph.pop(), self.buf_len))
        if tag == "a" and self.link is not None and not self.skipping():
            text = re.sub(r"\s+", " ", "".join(self.link["parts"])).strip()
            self.doc.links.append({"text": text, "href": self.link["href"], "line": self.link["line"],
                                   "labeled": self.link["labeled"]})
            if self.buf_len > self.link["start"]:
                self.link_spans.append((self.link["start"], self.buf_len))
            self.link = None
        skipping = self.skipping()
        while self.stack:
            t = self.stack.pop()
            if t in BLOCK_TAGS and not skipping:
                self.flush()
            if t == tag:
                break

    def handle_data(self, data):
        if self.skipping():
            return
        line = self.line()
        if any(t in CODE_TAGS for t in self.stack):
            self.doc.code.append((line, data))
            if self.buf:
                self.add(FILL, line)
            return
        self.add(data, line)
        if self.link is not None:
            self.link["parts"].append(data)


def read_html(doc, text):
    page = Page(doc)
    try:
        page.feed(text)
        page.close()
    except Exception as e:  # html.parser is forgiving; anything it still rejects is reported, not guessed at
        fail(f"could not read {doc.shown} as HTML ({type(e).__name__}: {e})")
    page.flush()
    if re.search(r"(?is)<html[\s>]|<head[\s>]", text[:5000]):
        doc.is_page = True


MD_CODE = re.compile(r"(`+)(.{1,400}?)\1")
MD_IMAGE = re.compile(r"!\[([^\]\n]*)\]\(\s*<?([^)\s>]*)>?(?:\s+\"[^\"]*\"|\s+'[^']*')?\s*\)")
MD_LINK = re.compile(r"\[([^\]\n]+)\]\(\s*<?([^)\s>]*)>?(?:\s+\"[^\"]*\"|\s+'[^']*')?\s*\)")
MD_REF_LINK = re.compile(r"\[([^\]\n]+)\]\[[^\]\n]*\]")
MD_TAG = re.compile(r"</?[A-Za-z][^<>\n]*>")
ADDRESS = re.compile(
    r"(?:https?://|www\.)[^\s<>\")\]" + FILL + r"]+"      # a web address
    r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)+")                    # an email address
# example.com/page, notes.md: blanked later, once the rules are known, so that a term such as "Node.js" can still be checked
BARE_ADDRESS = re.compile(r"(?<![\w.@/-])(?:[A-Za-z0-9_-]+\.)+[a-z][a-z0-9]{1,5}(?![\w-])(?:/[^\s<>\")\]" + FILL + r"]*)?")
# aria-label="...", alt='...', title={"..."}, placeholder={`...`}: words a reader sees or hears, wherever the tag sits
TEXT_ATTR = re.compile(r"(?<![\w-])(aria-label|alt|title|placeholder)\s*=\s*(?:\{\s*)?(?:\"([^\"\n]*)\"|'([^'\n]*)'|`([^`\n]*)`)(?:\s*\})?")
ATTR_SURFACE = {"aria-label": "aria-label", "alt": "alt text", "title": "title attribute", "placeholder": "placeholder"}
MD_EMPH = re.compile(r"(\*\*|__)(?=\S)(.{1,200}?)(?<=\S)\1")
MD_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
MD_LIST = re.compile(r"^(\s*)(?:[-*+•]|\d{1,3}[.)])\s+(?:\[[ xX]\]\s+)?(.*)$")
MD_HR = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
MD_REFDEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s+<?(\S+?)>?(?:\s+.*)?$")
FM_KEYS_TITLE = ("seo_title", "meta_title", "seotitle", "metatitle", "seo.title", "meta.title", "title")
FM_KEYS_DESC = ("meta_description", "seo_description", "metadescription", "seodescription", "seo.description",
                "meta.description", "description")
FM_SKIP = {"slug", "url", "permalink", "layout", "date", "image", "draft", "id", "weight", "template", "type", "lang",
           "aliases", "redirect_from", "canonical", "updated", "lastmod", "cover", "thumbnail", "author_url"}


def html_attr(tag, name):
    m = re.search(r"(?is)\b" + name + r"\s*=\s*(\"([^\"]*)\"|'([^']*)')", tag)
    return None if not m else (m.group(2) if m.group(2) is not None else m.group(3))


def md_inline(doc, raw, line_at):
    """Blank what is not prose (code, addresses, tags) with filler of the same length, and note links and images.
    Returns (text, bold spans, link-text spans)."""
    link_spans = []

    def fill(m):
        return FILL * len(m.group(0))

    def code(m):
        doc.code.append((line_at(m.start()), m.group(2)))
        return fill(m)

    def image(m):
        alt, ln = m.group(1), line_at(m.start())
        doc.images.append({"alt": alt.strip(), "line": ln, "src": m.group(2), "decorative": False, "markdown": True})
        if alt.strip():
            doc.segs.append(Seg("alt text", alt, [(0, ln)]))
        return fill(m)

    def link(m):
        label = m.group(1)
        doc.links.append({"text": re.sub(r"[*_" + FILL + r"]", "", label).strip(), "href": m.group(2),
                          "line": line_at(m.start()), "labeled": FILL in label})
        link_spans.append((m.start() + 1, m.start() + 1 + len(label)))
        return FILL + label + FILL * (len(m.group(0)) - len(label) - 1)

    def ref_link(m):
        label = m.group(1)
        link_spans.append((m.start() + 1, m.start() + 1 + len(label)))
        return FILL + label + FILL * (len(m.group(0)) - len(label) - 1)

    def tag(m):
        t = m.group(0)
        name = re.match(r"</?([A-Za-z0-9]+)", t).group(1).lower()
        if name == "img":
            alt = html_attr(t, "alt")
            doc.images.append({"alt": alt, "line": line_at(m.start()), "src": html_attr(t, "src") or "", "decorative": False})
        elif name == "a" and not t.startswith("</") and html_attr(t, "href") is not None:
            doc.links.append({"text": None, "href": html_attr(t, "href"), "line": line_at(m.start()), "labeled": True})
        return fill(m)

    text = MD_CODE.sub(code, raw)
    text = MD_IMAGE.sub(image, text)
    text = MD_LINK.sub(link, text)
    text = MD_REF_LINK.sub(ref_link, text)
    text = MD_TAG.sub(tag, text)
    text = TEXT_ATTR.sub(fill, text)   # an attribute left over from a tag that spans lines; read_attributes has it
    text = blank_addresses(doc, text, line_at)
    spans = [(m.start(2), m.end(2)) for m in MD_EMPH.finditer(text)]
    return text, spans, link_spans


def blank_addresses(doc, text, line_at):
    """Web addresses, emails, and file names are not prose. Blank them, and keep them for the retired-name search."""
    def address(m):
        doc.addresses.append((line_at(m.start()), m.group(0)))
        return FILL * len(m.group(0))
    return ADDRESS.sub(address, text)


def read_attributes(doc, line, ln):
    """Text held in the attributes of a tag (in Markdown, MDX, or a code file read as text) is copy too."""
    if "=" not in line:
        return
    in_code = [m.span() for m in MD_CODE.finditer(line)] if doc.kind == "markdown" else []
    for m in TEXT_ATTR.finditer(line):
        value = next((g for g in m.groups()[1:] if g is not None), "")
        if value.strip() and not any(a <= m.start() < b for a, b in in_code):
            doc.segs.append(Seg(ATTR_SURFACE[m.group(1)], value, [(0, ln)]))


def parse_front_matter(lines, doc):
    """Read simple front matter (--- YAML or +++ TOML) into text runs. Returns the index of the first body line."""
    if not lines or lines[0].strip() not in ("---", "+++"):
        return 0
    fence = lines[0].strip()
    closers = (fence, "...") if fence == "---" else (fence,)
    end = next((k for k in range(1, min(len(lines), 400)) if lines[k].strip() in closers), None)
    if end is None:
        return 0
    doc.has_front_matter = True
    pair = re.compile(r"^\s*([A-Za-z0-9_.\-]+)\s*" + (r":(?:\s+(.*)|\s*)$" if fence == "---" else r"=\s*(.*)$"))
    stack, scalar = [], None   # scalar: [key, indent, [(line number, text)]] while a folded value is being read

    def keep(key, value, ln):
        value = value.strip().strip("\"'").strip()
        if not value or re.fullmatch(r"(true|false|null|~|\d[\d\-:.TZ+ ]*)", value, re.IGNORECASE):
            return
        base = key.split(".")[-1].lower()
        address = base in FM_SKIP or re.match(r"(https?:)?/", value)
        doc.segs.append(Seg("link address" if address else f"front matter: {key}", value, [(0, ln)]))
        low = key.lower()
        for field, keys in (("title", FM_KEYS_TITLE), ("description", FM_KEYS_DESC)):
            if low in keys and (field not in doc.meta or keys.index(low) < doc.meta[field][2]):
                doc.meta[field] = (re.sub(r"\s+", " ", value), ln, keys.index(low))

    def flush_scalar():
        nonlocal scalar
        if scalar and scalar[2]:
            keep(scalar[0], " ".join(t for _, t in scalar[2]), scalar[2][0][0])
        scalar = None

    for k in range(1, end):
        line, ln = lines[k], k + 1
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        if scalar and indent > scalar[1]:
            scalar[2].append((ln, line.strip()))
            continue
        flush_scalar()
        if line.lstrip().startswith("#"):
            continue
        item = re.match(r"^\s*-\s+(.*)$", line)
        while stack and (stack[-1][0] > indent if item else stack[-1][0] >= indent):
            stack.pop()
        if item:
            if stack:
                keep(".".join(key for _, key in stack), item.group(1), ln)
            continue
        m = pair.match(line)
        if not m:
            continue
        key, value = m.group(1), (m.group(2) or "").strip()
        full = ".".join([key2 for _, key2 in stack] + [key])
        if fence == "---" and value in (">", "|", ">-", "|-", ">+", "|+"):
            scalar = [full, indent, []]
        elif value == "":
            stack.append((indent, key))
        else:
            keep(full, value, ln)
    flush_scalar()
    return end + 1


def read_markdown(doc, text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    start = parse_front_matter(lines, doc)
    body = MD_COMMENT.sub(lambda m: re.sub(r"[^\n]", FILL, m.group(0)), "\n".join(lines[start:]))
    blines = body.split("\n")
    block = None
    fence = None

    def close():
        nonlocal block
        if not block:
            return
        parts, chunks, pos = [], [], 0
        for k, (ln, t) in enumerate(block["lines"]):
            if k:
                parts.append("\n" if len(block["lines"][k - 1][1]) >= 50 else BREAK)
                pos += 1
            chunks.append((pos, ln))
            parts.append(t)
            pos += len(t)
        raw = "".join(parts)
        if raw.replace(FILL, "").strip():
            seg = Seg(block["where"], raw, chunks, level=block.get("level", 0))
            seg.text, seg.spans, seg.links = md_inline(doc, raw, seg.line_at)
            doc.segs.append(seg)
            if block["where"].startswith("heading"):
                clean = re.sub(r"\s+", " ", re.sub(r"[*_`" + FILL + BREAK + r"]", " ", seg.text)).strip()
                doc.headings.append({"level": block["level"], "text": clean, "line": block["lines"][0][0], "seg": seg})
        block = None

    in_table = False
    for i, line in enumerate(blines):
        ln = start + i + 1
        stripped = line.strip()
        f = re.match(r"^\s{0,3}(```|~~~)", line)
        if f:
            if fence is None:
                close()
                fence = f.group(1)
            elif fence == f.group(1):
                fence = None
            in_table = False
            continue
        if fence:
            doc.code.append((ln, line))
            continue
        if not stripped.replace(FILL, ""):
            close()
            in_table = False
            continue
        read_attributes(doc, line, ln)
        if block and len(block["lines"]) == 1 and block["where"] == "body" and re.match(r"^\s{0,3}(=+|-+)\s*$", line):
            level = 1 if stripped.startswith("=") else 2
            block["where"], block["level"] = f"heading (H{level})", level
            close()
            continue
        if MD_HR.match(line):
            close()
            continue
        h = re.match(r"^\s{0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$", line)
        if h:
            close()
            level = len(h.group(1))
            block = {"where": f"heading (H{level})", "level": level, "lines": [(ln, h.group(2))]}
            close()
            continue
        ref = MD_REFDEF.match(line)
        if ref:
            close()
            doc.links.append({"text": None, "href": ref.group(1), "line": ln, "labeled": True})
            continue
        next_sep = i + 1 < len(blines) and "|" in blines[i + 1] and is_separator(blines[i + 1])
        if "|" in line and (stripped.startswith("|") or in_table or next_sep):
            close()
            in_table = True
            if is_separator(line):
                continue
            for c in split_row(line):
                if c.strip():
                    block = {"where": "table", "lines": [(ln, c.strip())]}
                    close()
            continue
        in_table = False
        where = "body"
        if re.match(r"^\s{0,3}>", line):
            line = re.sub(r"^(\s{0,3}>\s?)+", "", line)
            where = "quote"
        li = MD_LIST.match(line)
        if li and li.group(2).strip():
            close()
            block = {"where": "list item" if where == "body" else where, "lines": [(ln, li.group(2).strip())]}
            continue
        if block and (block["where"] == where or block["where"] == "list item"):
            block["lines"].append((ln, line.strip()))
        else:
            close()
            block = {"where": where, "lines": [(ln, line.strip())]}
    close()
    if doc.has_front_matter:
        for key in ("title", "description"):
            if key in doc.meta:
                doc.meta[key] = doc.meta[key][:2]


def looks_like_html(path, text):
    if path.lower().endswith(HTML_EXTS):
        return True
    return bool(re.match(r"\s*(<!doctype html|<html[\s>])", text[:400], re.IGNORECASE))


def read_doc(path, shown, text):
    kind = "html" if looks_like_html(path, text) else ("markdown" if path.lower().endswith((".md", ".markdown", ".mdx")) else "text")
    doc = Doc(path, shown, kind)
    if kind == "html":
        read_html(doc, text)
    else:
        read_markdown(doc, text)
    return doc


def collect_files(args):
    """Return ([(path, shown)], skipped_counts). A folder is walked for text, Markdown, and HTML files."""
    exts = set(TEXT_EXTS) | {"." + e.lower().lstrip(".") for e in (args.include_ext or [])}
    files, skipped = [], {}
    for p in args.paths:
        if p == "-":
            files.append(("-", "(pasted text)"))
        elif os.path.isdir(p):
            found = False
            for d, dirs, names in os.walk(p):
                dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in SKIP_DIRS)
                for n in sorted(names):
                    full = os.path.join(d, n)
                    rel = os.path.relpath(full, p)
                    if n.startswith(".") or any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(n, g) for g in (args.exclude or [])):
                        continue
                    ext = os.path.splitext(n)[1].lower()
                    if ext in exts:
                        files.append((full, full))
                        found = True
                    else:
                        skipped[ext or "(no extension)"] = skipped.get(ext or "(no extension)", 0) + 1
            if not found:
                fail(f"no text, Markdown, or HTML files found in {p}"
                     + (f" ({sum(skipped.values())} other files were not read; add --include-ext to read a type as plain text)" if skipped else ""))
        elif os.path.isfile(p):
            files.append((p, p))
        else:
            fail(f"file or folder not found: {p}")
    return files, skipped


# ---------------------------------------------------------------- checks

class Audit:
    def __init__(self, rules, args):
        self.rules, self.args = rules, args
        self.findings = []
        self.sweep = {}   # retired term key -> counts
        self.leave_rx = [re.compile(re.escape(p.translate(CURLY)), re.IGNORECASE) for p in rules.leave if p]
        self.name_phrases = self.build_names()
        self.lower_names = {norm_key(r["term"]) for r in rules.terms.values()
                            if r["kind"] == "casing" and not r["pattern"] and r["term"][:1].islower() and not r["start_ok"]}
        self.casing_keys = {norm_key(r["term"]).replace("-", "").replace(" ", "") for r in rules.terms.values() if not r["pattern"]}
        self.midcap, self.lowseen = {}, {}
        self.forms, self.hyphens, self.closed = {}, {}, {}
        self.heading_styles = []

    def build_names(self):
        names = set(self.rules.names) | set(self.rules.leave)
        for r in self.rules.terms.values():
            if r["pattern"]:
                continue
            if r["kind"] in ("casing", "retired") and re.search(r"[A-Z]", r["term"]):
                names.add(r["term"])
            names.update(e for e in r["except"] if re.search(r"[A-Z]", e))
            use = r["use"]
            if r["kind"] == "retired" and re.search(r"[A-Z]", use) and len(use.split()) <= 4 and not re.search(r"[/,(]", use):
                names.add(use)
        return sorted((n.translate(CURLY) for n in names if n.strip()), key=len, reverse=True)

    def add(self, doc, line, where, text, match, kind, rule, fix, severity, note="", end_line=0):
        f = {"file": doc.shown, "line": line, "where": where, "text": text, "match": match, "kind": kind,
             "rule": rule, "fix": fix, "severity": severity}
        if end_line > line:
            f["end_line"] = end_line   # the hit runs over a line break; changes.py counts every line it touches
        if note:
            f["note"] = note
        self.findings.append(f)

    def prepare(self, doc):
        dotted = [norm_key(r["term"]) for r in self.rules.terms.values() if not r["pattern"] and "." in r["term"]]
        for seg in doc.segs:
            t = seg.text.translate(CURLY)
            for rx in self.leave_rx:
                t = rx.sub(lambda m: FILL * len(m.group(0)), t)
            if seg.where != "link address":
                def bare(m, seg=seg):
                    if any(d in m.group(0).lower() for d in dotted):
                        return m.group(0)
                    doc.addresses.append((seg.line_at(m.start()), m.group(0)))
                    return FILL * len(m.group(0))
                t = BARE_ADDRESS.sub(bare, t)
            seg.match = t

    def surface_for(self, doc):
        if self.args.surface:
            return norm_key(self.args.surface)
        rel = doc.shown.replace(os.sep, "/")
        for name, s in self.rules.surfaces.items():
            for g in s["files"]:
                g = g.replace(os.sep, "/")
                if fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(rel, "*/" + g) or fnmatch.fnmatch(os.path.basename(rel), g):
                    return name
        return "default"

    # ---- terms

    def run_terms(self, doc):
        active = [r for r in self.rules.terms.values()
                  if doc.surface not in r["skip_on"] and (not r["only_on"] or doc.surface in r["only_on"])]
        for r in active:
            if r["kind"] == "retired":
                self.sweep.setdefault(r["term"], {"use": r["use"], "by_name": 0, "by_description": 0, "in_names": 0,
                                                  "phrases": [p for p, _ in r["also"]]})
        for seg in doc.segs:
            if seg.where == "link address":
                continue
            hits = []
            for r in active:
                for m in r["rx"].finditer(seg.match):
                    if m.end() > m.start():
                        f = self.judge(doc, seg, r, m)
                        if f:
                            hits.append(f)
                for phrase, rx in r["also"]:
                    for m in rx.finditer(seg.match):
                        if m.end() > m.start() and not self.inside(seg, m.span(), r["except"]):
                            hits.append((m.start(), m.end(), 3, r, {
                                "kind": "retired-described", "severity": "review", "match": seg.raw[m.start():m.end()],
                                "rule": f"may describe the retired \"{r['term']}\"",
                                "fix": f"if it means the old thing, use \"{r['use']}\"; if not, leave it", "note": r["note"]}))
            hits.sort(key=lambda h: (h[0], -(h[1] - h[0]), h[2]))
            last_end = -1
            for s, e, _, r, f in hits:
                if s < last_end:
                    continue
                last_end = e
                if f["kind"] == "retired":
                    self.sweep[r["term"]]["by_name"] += 1
                elif f["kind"] == "retired-described":
                    self.sweep[r["term"]]["by_description"] += 1
                self.add(doc, seg.line_at(s), seg.where_at(s), seg.excerpt(s, e), f["match"], f["kind"], f["rule"], f["fix"],
                         f["severity"], f.get("note", ""), end_line=seg.end_line(s, e))
        self.run_slugs(doc, active)

    def inside(self, seg, span, phrases, exact=True):
        """True when the span sits inside an occurrence of one of the phrases."""
        s, e = span
        hay = seg.match if exact else seg.match.lower()
        for p in phrases:
            if not p:
                continue
            p = p if exact else p.lower()
            start = hay.find(p)
            while start != -1:
                if start <= s and e <= start + len(p):
                    return True
                start = hay.find(p, start + 1)
        return False

    def judge(self, doc, seg, r, m):
        s, e = m.span()
        if FILL in seg.match[s:e]:
            return None
        found = seg.match[s:e]
        kind, note = r["kind"], r["note"]
        if self.inside(seg, (s, e), r["except"]):
            return None
        out = {"kind": kind, "severity": r["severity"], "match": seg.raw[s:e], "note": note}
        if r["pattern"]:
            core, plural = found, ""
        else:
            core, plural = m.group("t"), (m.groupdict().get("pl") or "")
        if kind in ("banned", "retired") and not r["pattern"] and re.fullmatch(r"\w+", r["term"]):
            t = seg.match
            if (s >= 2 and t[s - 1] == "-" and re.match(r"\w", t[s - 2])) or (t[e:e + 1] == "-" and re.match(r"\w", t[e + 1:e + 2])):
                a, b = s, e
                while a > 0 and re.match(r"[\w-]", t[a - 1]):
                    a -= 1
                while b < len(t) and re.match(r"[\w-]", t[b]):
                    b += 1
                out.update(kind="compound", severity="review", note="",
                           rule=f"{kind} term \"{r['term']}\" sits inside the hyphenated word \"{seg.raw[a:b]}\"",
                           fix="most likely a different word: leave it, unless the compound really means the term")
                return (s, e, 2, r, out)
        if kind == "banned":
            out["rule"] = "banned term"
            out["fix"] = f"use \"{r['use']}\"" if r["use"] else "cut it, or say the specific thing it stood in for"
        elif kind == "retired":
            use = r["use"].translate(CURLY)
            case_only = norm_key(r["term"]) == norm_key(use)   # the rule is about capitals alone
            same = (lambda x, y: x == y) if case_only else (lambda x, y: x.lower() == y.lower())
            if same(found, use) or same(core, use) or self.inside(seg, (s, e), [use], exact=case_only):
                return None
            out["rule"] = "retired term"
            out["fix"] = f"use \"{r['use']}\"" + (" (the text is plural)" if plural else "")
        elif kind == "flag":
            out["rule"] = "flagged for judgment" + (f": {note}" if note else "")
            out["fix"] = "judge in context: fix it, or keep it and say why"
            out["note"] = ""
        else:  # casing
            canon = r["term"].translate(CURLY)
            if r["pattern"] or core == canon:
                return None
            line_s = max(seg.match.rfind("\n", 0, s), seg.match.rfind(BREAK, 0, s)) + 1
            ends = [x for x in (seg.match.find("\n", e), seg.match.find(BREAK, e)) if x != -1]
            line_text = seg.match[line_s:min(ends) if ends else len(seg.match)]
            if core.isupper() and not any(c.islower() for c in line_text):
                return None
            first_cap = canon[:1].upper() + canon[1:]
            if r["start_ok"] and core == first_cap and at_text_start(seg.match, s):
                return None
            surface = self.rules.surfaces.get(doc.surface, {})
            if seg.where.startswith("heading") and surface.get("case") == "title" and core == title_form(canon):
                return None
            out["rule"] = "exact form"
            out["fix"] = f"write it as \"{r['term']}{plural}\""
            if any(a == s and b == e for a, b in seg.spans) or is_quoted(seg.match, s, e):
                out["severity"] = "review"
                out["rule"] = "exact form (it stands alone in bold or quotes: it may be quoting a label on screen)"
        return (s, e, {"retired": 0, "banned": 0, "casing": 1, "flag": 2}[kind], r, out)

    def run_slugs(self, doc, active):
        places = []
        if doc.path != "-":
            places.append(("file name", 0, doc.shown.replace(os.sep, "/")))
        places += [("link address", l["line"], l["href"]) for l in doc.links if l.get("href")]
        places += [("link address", im["line"], im["src"]) for im in doc.images if im.get("src")]
        places += [("link address", seg.line_at(0), seg.raw) for seg in doc.segs if seg.where == "link address"]
        places += [("link address", ln, t) for ln, t in doc.addresses]
        places += [("code", ln, t) for ln, t in doc.code]
        for r in active:
            if not r["slug"]:
                continue
            found = {}
            for where, ln, text in places:
                n = len(r["slug"].findall(text))
                if n:
                    entry = found.setdefault(where, {"count": 0, "lines": [], "sample": text.strip()[:90]})
                    entry["count"] += n
                    if ln and ln not in entry["lines"]:
                        entry["lines"].append(ln)
            for where, entry in found.items():
                self.sweep[r["term"]]["in_names"] += entry["count"]
                entry["lines"].sort()
                lines = ", ".join(str(x) for x in entry["lines"][:10]) + (" and more" if len(entry["lines"]) > 10 else "")
                count = f"{entry['count']} time" + ("" if entry["count"] == 1 else "s")
                place = {"file name": "the file name", "link address": "link addresses", "code": "code"}[where]
                self.add(doc, entry["lines"][0] if entry["lines"] else 0, where, entry["sample"], r["term"], "retired-in-name",
                         f"retired \"{r['term']}\" appears {count} in {place}" + (f" (lines {lines})" if len(entry["lines"]) > 1 else ""),
                         "decide: rename it and update or redirect everything that points to it, or keep it and say why",
                         "review", r["note"])

    # ---- headings

    def heading_tokens(self, text):
        """Return (tokens, exempt_spans). A token is (word, start, is_sentence_start)."""
        t = text.translate(CURLY)
        exempt = []
        for name in self.name_phrases:
            for m in re.finditer(r"(?<!\w)" + re.escape(name) + r"(?!\w)", t):
                exempt.append(m.span())
        tokens, new_sentence = [], True
        for m in re.finditer(r"\S+", t):
            word = m.group(0)
            core = word.strip("\"'()[]{}.,:;!?…*_`")
            if re.fullmatch(r"[-–—|/&+•·]+", word):
                new_sentence = word in ("–", "—", "|", "•", "·", "-")
                continue
            if core and re.search(r"[A-Za-z]", core):
                start = m.start() + word.find(core)
                tokens.append((core, start, new_sentence))
                new_sentence = False
            if re.search(r"[:.!?]['\")\]]*$", word):
                new_sentence = True
        return tokens, exempt

    def classify_heading(self, text):
        """Sort the words of a heading: capitals that look like Title Case, and lowercase major words."""
        tokens, exempt = self.heading_tokens(text)
        caps, lows, majors, first_low = [], [], 0, None

        def exempted(core, start):
            if any(a <= start and start + len(core) <= b for a, b in exempt):
                return True
            head = core.split("-")[0].split("'")[0]
            if sum(1 for c in head if c.isupper()) >= 2 or re.search(r"\d", head) or head == "I":
                return True
            if re.search(r"[a-z][A-Z]", head):
                return True
            low = head.lower()
            if low in CALENDAR and low != "may" and low != "march":
                return True
            return self.midcap.get(low, 0) >= 1 and self.lowseen.get(low, 0) == 0

        for k, (core, start, sent_start) in enumerate(tokens):
            head = core.split("-")[0].split("'")[0]
            if not head or not head[0].isalpha():
                continue
            if sent_start:
                if k == 0 and head[0].islower() and head.islower() and head.lower() not in self.lower_names \
                        and not any(a <= start < b for a, b in exempt):
                    first_low = core
                continue
            if exempted(core, start):
                continue
            is_minor = head.lower() in MINOR_WORDS
            if not is_minor:
                majors += 1
            if head[0].isupper() and head[1:].islower() and len(head) > 1:
                caps.append((core, start))
            elif head.islower() and not is_minor and len(head) >= 4 and head.lower() not in self.lower_names:
                lows.append((core, start))
        letters = [c for c in text if c.isalpha()]
        all_caps = len(letters) >= 4 and not any(c.islower() for c in letters) and len(tokens) >= 2 \
            and not all(any(a <= st and st + len(c) <= b for a, b in exempt) for c, st, _ in tokens)
        return {"caps": caps, "lows": lows, "majors": majors, "first_low": first_low, "all_caps": all_caps,
                "tokens": tokens}

    def run_headings(self, doc):
        surface = self.rules.surfaces.get(doc.surface) or self.rules.surfaces.get("default")
        for h in doc.headings:
            text, c = h["text"], self.classify_heading(h["text"])
            where = h["seg"].where
            looks_title = len(c["caps"]) >= 2 and len(c["caps"]) * 2 >= c["majors"]
            if not surface or surface["case"] == "any":
                if not self.rules.surfaces and self.rules.checks["mixed heading case"]:
                    style = "title" if looks_title else ("sentence" if c["majors"] >= 2 and not c["caps"] else None)
                    if style:
                        self.heading_styles.append((style, doc, h))
            elif c["all_caps"]:
                self.add(doc, h["line"], where, text, text, "heading-case", "heading typed in all capitals",
                         f"type it in {surface['case']} case", "medium")
            elif surface["case"] == "sentence":
                if looks_title:
                    fixed = text.translate(CURLY)
                    for core, start in sorted(c["caps"], key=lambda x: -x[1]):
                        fixed = fixed[:start] + core[0].lower() + core[1:] + fixed[start + len(core):]
                    self.add(doc, h["line"], where, text, text, "heading-case",
                             f"Title Case heading; the {doc.surface} surface uses sentence case",
                             f"\"{fixed}\" (check that no name lost its capital)", "medium")
                elif c["caps"]:
                    words = ", ".join(f"\"{w}\"" for w, _ in c["caps"])
                    self.add(doc, h["line"], where, text, text, "heading-case",
                             f"capital mid-heading on {words}; the {doc.surface} surface uses sentence case",
                             "a name keeps its capital; any other word goes lowercase", "review")
                if c["first_low"]:
                    self.add(doc, h["line"], where, text, c["first_low"], "heading-case", "heading starts with a lowercase letter",
                             "capitalize the first word", "medium")
            elif surface["case"] == "title":
                if c["lows"] or c["first_low"]:
                    words = ", ".join(f"\"{w}\"" for w, _ in c["lows"]) or f"\"{c['first_low']}\""
                    self.add(doc, h["line"], where, text, text, "heading-case",
                             f"lowercase on {words}; the {doc.surface} surface uses Title Case",
                             "capitalize each main word", "medium")
            if surface and surface["end"] != "any":
                tail = text.rstrip("\"')]*_` ")
                if surface["end"] == "period" and tail and tail[-1] not in ".?!":
                    self.add(doc, h["line"], where, text, text, "heading-end",
                             f"heading has no closing period; the {doc.surface} surface ends headings with one",
                             "add the period (a question keeps its question mark)", "low")
                elif surface["end"] == "no period" and tail.endswith(".") and not tail.endswith("..."):
                    self.add(doc, h["line"], where, text, text, "heading-end",
                             f"heading ends in a period; the {doc.surface} surface uses none", "remove the period", "low")
        if self.rules.checks["one h1"]:
            h1 = [h for h in doc.headings if h["level"] == 1]
            for extra in h1[1:]:
                self.add(doc, extra["line"], extra["seg"].where, extra["text"], extra["text"], "h1",
                         f"more than one top heading (H1) in this file; the first is on line {h1[0]['line']}",
                         "keep one H1 and make the others H2", "medium")
            if doc.kind == "html" and doc.is_page and not h1:
                self.add(doc, 0, "page", "", "", "h1", "page has no top heading (H1)", "add one H1 that names the page", "medium")

    def finish_headings(self):
        styles = [s for s, _, _ in self.heading_styles]
        n_title, n_sent = styles.count("title"), styles.count("sentence")
        if not n_title or not n_sent:
            return
        odd = "title" if n_title <= n_sent else "sentence"
        name = {"title": "Title Case", "sentence": "sentence case"}
        other = "sentence" if odd == "title" else "title"
        for style, doc, h in self.heading_styles:
            if style == odd:
                self.add(doc, h["line"], h["seg"].where, h["text"], h["text"], "heading-case",
                         f"headings mix two styles: {styles.count(other)} are in {name[other]}, and this one is in {name[odd]}",
                         f"pick one style; the more common one here is {name[other]}", "review")

    # ---- metadata

    def run_metadata(self, doc):
        fields = {k: dict(v) for k, v in DEFAULT_META.items()}
        for k, v in self.rules.metadata.items():
            fields[k] = v
        page = doc.kind == "html" and doc.is_page
        if not page and not doc.has_front_matter:
            return
        for field, spec in fields.items():
            value, line = doc.meta.get(field, ("", 0))[:2]
            where = f"metadata: {field}"
            if not value:
                required = spec["required"]
                default_required = field in ("title", "description") and required is None and page
                explicit = required is True and (page or field in ("title", "description"))   # front matter holds only these two
                if default_required or explicit:
                    kind = "front matter" if doc.kind != "html" else "<head>"
                    self.add(doc, 0, where, "", "", "metadata", f"no {field} in the {kind}", f"add a {field}", "medium")
                continue
            if field in META_PRESENCE_FIELDS:
                continue
            measured, shown = value, ""
            if spec["suffix"]:
                cuts = list(re.finditer(SUFFIX_WORDS[spec["suffix"]], value))
                if cuts and cuts[-1].start() > 0:
                    measured = value[:cuts[-1].start()].rstrip()
                    shown = f" before the site name ({len(value)} with it)"
            n = len(measured)
            if spec["max"] is not None and n > spec["max"]:
                self.add(doc, line, where, value, measured, "metadata",
                         f"{field} is {n} characters{shown}; the longest allowed is {spec['max']}",
                         f"cut {n - spec['max']} characters", "medium")
            elif spec["min"] is not None and n < spec["min"]:
                self.add(doc, line, where, value, measured, "metadata",
                         f"{field} is {n} characters{shown}; the shortest allowed is {spec['min']}",
                         f"add at least {spec['min'] - n} characters", "medium")

    # ---- general checks

    def run_general(self, doc):
        checks = self.rules.checks
        for seg in doc.segs:
            if seg.where == "link address" or seg.where.startswith("front matter") and len(seg.raw.split()) < 2:
                continue
            t = seg.match
            if checks["doubled words"]:
                for m in re.finditer(r"(?<![\w'-])([A-Za-z]+)(\s+)\1(?![\w'-])", t, re.IGNORECASE):
                    if BREAK in m.group(2) or m.group(1).isupper() and len(m.group(1)) > 1:
                        continue
                    sev = "review" if m.group(1).lower() in ("had", "that") else "medium"
                    self.add(doc, seg.line_at(m.start()), seg.where_at(m.start()), seg.excerpt(*m.span()), seg.raw[m.start():m.end()],
                             "doubled-word", "the same word twice in a row", f"keep one \"{m.group(1)}\"", sev)
            if checks["articles"]:
                for m in re.finditer(r"(?<![\w'-])(a|an|the)(\s+)(a|an|the)(?![\w'-])", t, re.IGNORECASE):
                    if m.group(1).lower() == m.group(3).lower() or BREAK in m.group(2) or m.group(3) == "A":
                        continue
                    self.add(doc, seg.line_at(m.start()), seg.where_at(m.start()), seg.excerpt(*m.span()), seg.raw[m.start():m.end()],
                             "article", "two articles in a row", "keep the one that fits", "medium")
                for m in re.finditer(r"(?<![\w'-])(an?)[ \n]+([A-Za-z][\w'-]*)", t, re.IGNORECASE):
                    art, word = m.group(1), m.group(2)
                    if art[0].isupper() and not at_text_start(t, m.start()):
                        continue
                    wrong = wrong_article(art.lower(), word)
                    if wrong:
                        self.add(doc, seg.line_at(m.start()), seg.where_at(m.start()), seg.excerpt(*m.span()), seg.raw[m.start():m.end()],
                                 "article", f"\"{art}\" before \"{word}\"", f"\"{wrong} {word}\", if that is how it is said aloud", "review")
            if checks["sentence starts"]:
                for m in re.finditer(r"([A-Za-z]+(?:\.[A-Za-z]+)?)\.[ \n]+([a-z][a-z'-]+)\b", t):
                    prev, word = m.group(1).lower(), m.group(2)
                    if prev in ABBREV or len(prev.split(".")[-1]) == 1 or word in self.lower_names:
                        continue
                    self.add(doc, seg.line_at(m.start(2)), seg.where, seg.excerpt(m.start(2), m.end(2)), word, "sentence-start",
                             "a sentence starts with a lowercase letter", f"capitalize \"{word}\", unless the period before it is not a full stop", "review")
            if checks["inconsistent spelling"] and not seg.where.startswith(("front matter", "metadata")):
                self.count_forms(doc, seg)
        if checks["link text"]:
            for l in doc.links:
                if l["text"] is None:
                    continue
                plain = re.sub(r"[^\w ]", "", l["text"].translate(CURLY)).strip().lower()
                if plain in GENERIC_LINK_TEXT:
                    self.add(doc, l["line"], "link text", l["text"], l["text"], "link-text",
                             "link text says nothing about where the link goes", "use words that name the destination", "medium")
                elif not plain and not l["labeled"]:
                    self.add(doc, l["line"], "link text", l["href"], "", "link-text", "link has no text",
                             "give the link words that name the destination", "medium")
        if checks["alt text"]:
            for im in doc.images:
                if im.get("decorative"):
                    continue
                if im["alt"] is None:
                    self.add(doc, im["line"], "alt text", im["src"], "", "alt-text", "image has no alt text",
                             "describe what the image shows, or mark it as decoration with an empty alt", "medium")
                elif not im["alt"].strip():
                    sev = "medium" if im.get("markdown") else "review"
                    self.add(doc, im["line"], "alt text", im["src"], "", "alt-text", "image has empty alt text",
                             "fine for pure decoration; describe it if the image carries meaning", sev)
        if checks["local links"] and doc.path != "-":
            self.run_links(doc)

    def run_links(self, doc):
        base = os.path.dirname(os.path.abspath(doc.path))
        for l in doc.links:
            href = (l.get("href") or "").strip()
            if not href or re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*:", href) or href.startswith(("//", "/", "{", "<", "$")) or "{{" in href:
                continue
            if href.startswith("#"):
                if doc.kind == "html" and len(href) > 1 and urllib.parse.unquote(href[1:]) not in doc.ids and href[1:] != "top":
                    self.add(doc, l["line"], "link address", href, href, "local-link",
                             f"link points to \"{href}\", and nothing on this page has that id", "fix the link or add the id", "medium")
                continue
            target = urllib.parse.unquote(re.split(r"[?#]", href)[0])
            if not target:
                continue
            full = os.path.normpath(os.path.join(base, target))
            if any(os.path.exists(full + tail) for tail in ("", ".html", ".htm", ".md", os.sep + "index.html", os.sep + "index.md")):
                continue
            self.add(doc, l["line"], "link address", href, href, "local-link",
                     f"link points to \"{target}\", and no such file is beside this one",
                     "fix the address, or confirm the page is built somewhere this check cannot see", "medium")

    def count_forms(self, doc, seg):
        all_caps = not any(c.islower() for c in seg.match)
        for m in re.finditer(r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*", seg.match):
            word = m.group(0)
            where = (doc, seg, m.start(), m.end())
            if "-" in word:
                key = word.lower().replace("-", "")
                entry = self.hyphens.setdefault(key, {"count": 0, "form": word, "at": where})
                entry["count"] += 1
                continue
            low = word.lower()
            if len(low) >= 5:
                entry = self.closed.setdefault(low, {"count": 0, "form": word, "at": where})
                entry["count"] += 1
            if all_caps or len(word) < 3:
                continue
            forms = self.forms.setdefault(low, {})
            entry = forms.setdefault(word, {"count": 0, "at": where})
            entry["count"] += 1

    def finish_forms(self):
        if not self.rules.checks["inconsistent spelling"]:
            return
        for key, hy in sorted(self.hyphens.items()):
            cl = self.closed.get(key)
            if not cl or key in self.casing_keys:
                continue
            few, many = (hy, cl) if hy["count"] <= cl["count"] else (cl, hy)
            doc, seg, s, e = few["at"]
            self.add(doc, seg.line_at(s), seg.where, seg.excerpt(s, e), seg.raw[s:e], "inconsistent",
                     f"one word, two spellings: \"{few['form']}\" ({few['count']}) and \"{many['form']}\" ({many['count']})",
                     "use one spelling everywhere; the style guide decides which", "review")
        for low, forms in sorted(self.forms.items()):
            if len(forms) < 2 or low in self.casing_keys:
                continue
            if not any(re.search(r"[a-z]", f) and re.search(r"[A-Z]", f[1:]) for f in forms):
                continue
            ranked = sorted(forms.items(), key=lambda kv: -kv[1]["count"])
            top = ranked[0]
            for form, entry in ranked[1:]:
                doc, seg, s, e = entry["at"]
                self.add(doc, seg.line_at(s), seg.where, seg.excerpt(s, e), form, "inconsistent",
                         f"one word, two spellings: \"{form}\" ({entry['count']}) and \"{top[0]}\" ({top[1]['count']})",
                         "use one spelling everywhere; the style guide decides which", "review")

    def gather_stats(self, doc):
        """Count which words are only ever capitalized mid-sentence: those are treated as names in headings."""
        for seg in doc.segs:
            if seg.where not in ("body", "list item", "quote", "table"):
                continue
            for m in re.finditer(r"[A-Za-z][A-Za-z'’]*", seg.match):
                w = m.group(0)
                low = w.lower()
                if w.islower():
                    self.lowseen[low] = self.lowseen.get(low, 0) + 1
                elif w[0].isupper() and w[1:].islower() and not at_text_start(seg.match, m.start()):
                    self.midcap[low] = self.midcap.get(low, 0) + 1


def at_text_start(text, index):
    """True when the word at `index` opens a piece of text: a sentence, a heading, a bullet, a label."""
    i = index - 1
    while i >= 0 and (text[i] in " \t\n\"'([{*_~#>+-•" or text[i] == FILL):
        i -= 1
    if i < 0 or text[i] in "!?:" + BREAK:
        return True
    if text[i] == ".":
        m = re.search(r"([A-Za-z.]+)\.$", text[max(0, i - 12):i + 1])
        return not (m and m.group(1).lower() in ABBREV)
    return False


def is_quoted(text, s, e):
    before, after = text[s - 1:s], text[e:e + 1]
    return (before == '"' and after == '"') or (text[s - 2:s] in ("**", "__") and text[e:e + 2] == text[s - 2:s])


def title_form(term):
    return re.sub(r"[A-Za-z]+", lambda m: m.group(0)[0].upper() + m.group(0)[1:], term)


NOT_NOUNS = {"and", "are", "also", "about", "above", "across", "after", "again", "against", "all", "already", "although",
             "always", "among", "any", "each", "either", "even", "ever", "every", "if", "in", "into", "is", "it", "its",
             "of", "off", "often", "on", "once", "one", "only", "onto", "or", "other", "our", "out", "over", "under",
             "until", "up", "upon", "us", "use", "used", "using", "usually", "as", "at", "an", "i"}


def wrong_article(art, word):
    """Return the other article when `art` plainly does not fit `word`, else None. Cautious on purpose:
    it stays quiet about words that start with u, eu, or one, and about most abbreviations."""
    head = re.split(r"[-']", word)[0]
    low = head.lower()
    if not low or low in NOT_NOUNS:
        return None
    acronym = head.isupper()
    if art == "a":
        if acronym:
            return "an" if len(head) >= 2 and head[0] in "AEIO" else None
        if low[0] in "aeio" and len(low) >= 3 and not re.match(r"(one|once|ouija|eu|ewe)", low):
            return "an"
        return None
    if acronym or low[0] in "aeiou" or len(low) < 3:
        return None
    if re.match(r"(hour|honest|honor|honour|heir|homage|herb|histor)", low):
        return None
    return "a"


# ---------------------------------------------------------------- output

def rules_line(rules):
    if not rules.total() and rules.checks == DEFAULT_CHECKS:
        return "Rules: none loaded. Only the general checks ran: " + DEFAULT_CHECKS_PLAIN + "."
    parts = []
    for kind, label in (("banned", "banned"), ("retired", "retired"), ("casing", "exact form"), ("flag", "to judge")):
        n = rules.count(kind)
        if n:
            parts.append(f"{n} {label}")
    if rules.leave:
        parts.append(f"{len(rules.leave)} left alone")
    if rules.names:
        parts.append(f"{len(rules.names)} names")
    if rules.surfaces:
        parts.append("surfaces: " + ", ".join(rules.surfaces))
    if rules.metadata:
        parts.append("metadata: " + ", ".join(rules.metadata))
    off = [k for k, v in rules.checks.items() if not v]
    if off:
        parts.append("general checks off: " + ", ".join(off))
    files = ", ".join(f"{s['path']} ({s['label']})" if s["label"] in ("personal rules", "project rules") else s["path"] for s in rules.sources)
    if not rules.terms:
        return f"Rules: no term rules loaded ({', '.join(parts) or 'nothing'}; from {files or 'no file'}). Terms were not checked."
    return f"Rules: {', '.join(parts)}. From {files}."


def limit_line(n_files, kinds, skipped):
    read = ", ".join(f"{k} {v}" for k, v in sorted(kinds.items()))
    line = f"Limit: {n_files} file{'s' if n_files != 1 else ''} read ({read})"
    if skipped:
        line += f"; {sum(skipped.values())} not read (" + ", ".join(f"{k} {v}" for k, v in sorted(skipped.items())) + ")"
    line += (". The search matches the exact terms and phrases in the rules. A rewording outside them, text inside images, "
             "and files that were not read are not covered.")
    return line


def sweep_lines(sweep):
    out = []
    for term, s in sweep.items():
        angles = "name" + (f", description ({len(s['phrases'])} phrase{'s' if len(s['phrases']) != 1 else ''})" if s["phrases"] else "")
        line = (f"  \"{term}\" -> \"{s['use']}\": {s['by_name']} by name, "
                + (f"{s['by_description']} by description, " if s["phrases"] else "")
                + f"{s['in_names']} in file names, link addresses, or code. Searched by: {angles}.")
        if not s["phrases"]:
            line += " One angle only: add an \"Also look for\" phrase before saying none remain."
        out.append(line)
    return out


def show_rules(rules):
    print(rules_line(rules))
    for kind, label in (("banned", "Banned terms"), ("retired", "Retired terms"), ("casing", "Exact form (casing)"), ("flag", "Flag for judgment")):
        rows = [r for r in rules.terms.values() if r["kind"] == kind]
        if not rows:
            continue
        print(f"\n{label}")
        for r in rows:
            bits = [f"\"{r['term']}\"" + (" (pattern)" if r["pattern"] else "")]
            if r["use"]:
                bits.append(f"-> \"{r['use']}\"")
            if r["also"]:
                bits.append("also look for: " + ", ".join(f"\"{p}\"" for p, _ in r["also"]))
            if r["except"] or r["start_ok"]:
                bits.append("except: " + ", ".join((["start of sentence"] if r["start_ok"] else []) + [f"\"{e}\"" for e in r["except"]]))
            if r["skip_on"]:
                bits.append("skipped on: " + ", ".join(sorted(r["skip_on"])))
            if r["only_on"]:
                bits.append("only on: " + ", ".join(sorted(r["only_on"])))
            bits.append(f"[{r['severity']}]")
            print("  " + "  ".join(bits))
    if rules.leave:
        print("\nLeave alone\n  " + ", ".join(f"\"{p}\"" for p in rules.leave))
    if rules.names:
        print("\nNames that keep capitals\n  " + ", ".join(f"\"{p}\"" for p in rules.names))
    if rules.surfaces:
        print("\nSurfaces")
        for name, s in rules.surfaces.items():
            print(f"  {name}: headings in {s['case']} case, ending: {s['end']}" + (f"; files: {', '.join(s['files'])}" if s["files"] else ""))
    if rules.metadata:
        print("\nMetadata")
        for field, m in rules.metadata.items():
            bits = [f"shortest {m['min']}" if m["min"] is not None else "", f"longest {m['max']}" if m["max"] is not None else "",
                    {True: "required", False: "not required", None: ""}[m["required"]],
                    f"ignores the site name after a {m['suffix']}" if m["suffix"] else ""]
            print(f"  {field}: " + ", ".join(b for b in bits if b))
    for n in rules.notices + rules.unread:
        print(f"\nNote: {n}")


REPORT_ORDER = ("the findings table (| # | Where | Text | Rule | Fix | Severity |), Kept as written, Needs you, Clean, Not checked")


def report_reminder(mode):
    """What every text run ends with: how to get the two lines that open the report."""
    return ("Report: every reply from this skill opens with two fixed lines, a rename or a fix included. After judging the hits, print them with:\n"
            f"  python3 {os.path.abspath(__file__)} --report-head --copy \"<what was audited>\" --guide \"<which rules>\" "
            f"--mode {mode} --high N --medium N --low N --kept N\n"
            "and paste what it prints at the very top of the reply.")


def report_head(a):
    """Print the first line and the count line of a report, word for word, for the reply to open with."""
    numbers = {}
    for key in ("high", "medium", "low", "kept"):
        raw = getattr(a, key)
        if raw is None or not re.fullmatch(r"\d+", raw.strip()):
            fail(f"--report-head needs --{key} as a whole number (0 when there are none), not {raw!r}")
        numbers[key] = int(raw)
    for key in ("copy", "guide"):
        if not (getattr(a, key) or "").strip():
            fail(f"--report-head needs --{key}: " + ("what was audited, such as \"pasted text\" or a file name" if key == "copy"
                                                      else "which rules, such as \"the rename in the message\" or the guide's name"))
    if a.mode not in ("check", "fix"):
        fail(f"--report-head needs --mode check or --mode fix, not {a.mode!r}")
    total = numbers["high"] + numbers["medium"] + numbers["low"]
    one_line = lambda t: re.sub(r"\s+", " ", t).strip()   # noqa: E731
    first = f"Style audit: {one_line(a.copy)} against {one_line(a.guide)} ({a.mode} mode)"
    count = (f"{total} finding{'' if total == 1 else 's'}: {numbers['high']} high, {numbers['medium']} medium, {numbers['low']} low. "
             f"{numbers['kept']} hit{'' if numbers['kept'] == 1 else 's'} kept as written.")
    if a.json:
        print(json.dumps({"first_line": first, "count_line": count}, ensure_ascii=False, indent=1))
        return EXIT_CLEAN
    print("Paste the next two lines at the very top of the reply, unchanged, as plain text. Nothing goes before them: "
          "no greeting, no summary, no heading marks.")
    print(first)
    print(count)
    print(f"Then, in this order: {REPORT_ORDER}." + (" In fix mode the corrected copy and the change list follow the table." if a.mode == "fix" else ""))
    return EXIT_CLEAN


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check copy against the mechanical rules of a style guide.")
    ap.add_argument("paths", nargs="*", help="files or folders to audit; reads standard input when none is given, or for \"-\"")
    ap.add_argument("--rules", action="append", metavar="FILE", help="a Markdown rules file (see rules-format.md); repeatable")
    ap.add_argument("--project", metavar="DIR", help="the project folder whose .claude/house-rules/style-audit.md applies (default: the current folder)")
    ap.add_argument("--no-house-rules", action="store_true", help="use only the files given with --rules")
    ap.add_argument("--surface", metavar="NAME", help="treat every file as this surface from the rules file's Surfaces table")
    ap.add_argument("--allow", action="append", metavar="PHRASE", help="a phrase to leave alone in this run; repeatable")
    ap.add_argument("--include-ext", action="append", metavar="EXT", help="in a folder, also read files of this type as plain text (for example: tsx); repeatable")
    ap.add_argument("--exclude", action="append", metavar="GLOB", help="in a folder, skip files that match (for example: 'drafts/*'); repeatable")
    ap.add_argument("--fail-on", choices=SEVERITIES, default="review", help="exit 1 only for findings at this severity or above (default: any finding)")
    ap.add_argument("--show-rules", action="store_true", help="check the rules files and list what they hold, then stop")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    ap.add_argument("--report-head", action="store_true", help="print the two fixed lines that open a report; needs --copy, --guide, --mode, --high, --medium, --low, --kept")
    ap.add_argument("--copy", metavar="WHAT", help="with --report-head: what was audited (\"pasted text\", a file name)")
    ap.add_argument("--guide", metavar="RULES", help="with --report-head: which rules (\"the rename in the message\", the guide's name)")
    ap.add_argument("--mode", metavar="MODE", help="with --report-head: check or fix")
    for level in ("high", "medium", "low", "kept"):
        ap.add_argument("--" + level, metavar="N", help=f"with --report-head: how many findings are {level}" if level != "kept" else "with --report-head: how many hits were kept as written")
    a = ap.parse_args(argv)

    if a.report_head:
        return report_head(a)
    rules = load_all_rules(a)
    if a.show_rules:
        if a.json:
            print(json.dumps({"rules": [{k: r[k] for k in ("kind", "term", "use", "severity", "note")} for r in rules.terms.values()],
                              "surfaces": rules.surfaces, "metadata": rules.metadata, "leave_alone": rules.leave,
                              "names": rules.names, "notices": rules.notices + rules.unread}, ensure_ascii=False, indent=1))
        else:
            show_rules(rules)
        return EXIT_CLEAN

    if not a.paths:
        if sys.stdin.isatty():
            fail("nothing to audit: name a file or folder, or pass the text on standard input")
        a.paths = ["-"]
    files, skipped = collect_files(a)
    audit, docs, kinds = Audit(rules, a), [], {}
    for path, shown in files:
        if path == "-":
            try:
                text = sys.stdin.read()
            except UnicodeDecodeError:
                fail("the input is not plain text (UTF-8). Word and PDF files must be saved or pasted as text first.")
        else:
            text = read_utf8(path, "file")
        if "\x00" in text:
            fail(f"{shown} is not a text file. Word and PDF files must be saved or pasted as text first.")
        if not text.strip():
            if len(files) == 1:
                fail(f"{shown} is empty: nothing to audit")
            continue
        doc = read_doc(path, shown, text)
        doc.surface = audit.surface_for(doc)
        audit.prepare(doc)
        docs.append(doc)
        ext = os.path.splitext(path)[1].lower() if path != "-" else "pasted text"
        kinds[ext or "(no extension)"] = kinds.get(ext or "(no extension)", 0) + 1
    if not docs:
        fail("every file given is empty: nothing to audit")
    for doc in docs:
        audit.gather_stats(doc)
    for doc in docs:
        audit.run_terms(doc)
        audit.run_headings(doc)
        audit.run_metadata(doc)
        audit.run_general(doc)
    audit.finish_headings()
    audit.finish_forms()

    order = {d.shown: i for i, d in enumerate(docs)}
    findings = sorted(audit.findings, key=lambda f: (order.get(f["file"], 0), f["line"], RANK[f["severity"]], f["kind"]))
    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in SEVERITIES}
    n_files = len({f["file"] for f in findings})
    count_line = (f"{len(findings)} finding{'s' if len(findings) != 1 else ''} in {n_files} of {len(docs)} file{'s' if len(docs) != 1 else ''}: "
                  f"{counts['high']} high, {counts['medium']} medium, {counts['low']} low, {counts['review']} to review.")
    limit = limit_line(len(docs), kinds, skipped)
    failing = [f for f in findings if RANK[f["severity"]] <= RANK[a.fail_on]]

    if a.json:
        print(json.dumps({
            "summary": {"count_line": count_line, "findings": len(findings), **counts, "files_read": len(docs),
                        "files_not_read": skipped, "rules": rules_line(rules), "term_rules_loaded": len(rules.terms),
                        "defaults_only": not rules.total(), "notices": rules.notices,
                        "tables_not_read": rules.unread, "limit": limit},
            "findings": findings,
            "retired_sweep": [{"old": t, **{k: v for k, v in s.items()}, "angles": 2 if s["phrases"] else 1} for t, s in audit.sweep.items()],
        }, ensure_ascii=False, indent=1))
        return EXIT_FOUND if failing else EXIT_CLEAN

    print(rules_line(rules))
    for n in rules.notices:
        print(f"Note: {n}")
    print(count_line)
    current = None
    for f in findings:
        if f["file"] != current:
            current = f["file"]
            print(f"\n{current}")
        loc = f"line {f['line']}" if f["line"] else "whole file"
        print(f"  {loc}  {f['severity']}  [{f['where']}]  {f['rule']}")
        if f["text"]:
            print(f"      > {f['text'][:200]}")
        print(f"      fix: {f['fix']}")
        if f.get("note"):
            print(f"      note: {f['note']}")
    if audit.sweep:
        print("\nRetired terms sweep")
        print("\n".join(sweep_lines(audit.sweep)))
    print("\n" + limit)
    print("\n" + report_reminder("check"))
    return EXIT_FOUND if failing else EXIT_CLEAN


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
