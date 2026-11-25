"""Shared helpers for the fact-check scripts. Python 3 standard library only."""
import html
import json
import os
import re
import sys

EXIT_OK, EXIT_FOUND, EXIT_ERROR = 0, 1, 2

CURLY_TO_STRAIGHT = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})

SETTING_KEYS = ("watch_phrases", "not_citable_domains", "own_domains", "known_acronyms", "standard_prefixes")


def fail(script, message):
    """Stop with one readable line. Exit code 2 keeps an error apart from a result."""
    print(f"{script}: {message}", file=sys.stderr)
    sys.exit(EXIT_ERROR)


def run(script, main):
    """Run a script's main() so that nothing ever ends in a traceback."""
    try:
        code = main()
    except SystemExit:
        raise
    except KeyboardInterrupt:
        fail(script, "stopped before it finished; no result was produced")
    except Exception as e:  # a bug in the script must still read as an error, not a result
        fail(script, f"could not finish ({type(e).__name__}: {e}). No result was produced; do this step by hand and say so.")
    sys.exit(code)


BREAK = "\x1e"  # marks the end of an HTML block (a heading, a paragraph) inside a line


def read_text(script, path, what="file", keep_breaks=False):
    """Read a UTF-8 text file, or stop with a readable message. HTML is turned into text."""
    if os.path.isdir(path):
        fail(script, f"{path} is a folder; give one {what} at a time")
    try:
        if path == "-":  # "-" means: read the text from standard input, so pasted text needs no file
            text = sys.stdin.read()
        else:
            with open(path, encoding="utf-8") as f:
                text = f.read()
    except FileNotFoundError:
        fail(script, f"{what} not found: {path}")
    except OSError as e:
        fail(script, f"cannot read {path}: {e.strerror}")
    except UnicodeDecodeError:
        shown = "the input" if path == "-" else path
        fail(script, f"{shown} is not plain text (UTF-8). Word and PDF files must be saved or pasted as text first.")
    if looks_like_html(path, text):
        text = html_to_text(text)
    return text if keep_breaks else text.replace(BREAK, " ")


def looks_like_html(path, text):
    if path.lower().endswith((".html", ".htm")):
        return True
    return bool(re.match(r"\s*(<!doctype html|<html[\s>])", text[:400], re.IGNORECASE))


def html_to_text(src, keep_links=True):
    """Turn HTML into plain text and keep every line on its original line number.
    Links become [text](address) so they are still listed, unless keep_links is False."""
    def blank(m):
        return "\n" * m.group(0).count("\n")

    src = re.sub(r"(?is)<!--.*?-->", blank, src)
    src = re.sub(r"(?is)<(script|style|noscript|template)\b.*?</\1\s*>", blank, src)

    def link(m):
        inner = re.sub(r"(?s)<[^>]+>", "", m.group(3))
        inner = re.sub(r"\s+", " ", inner).strip()
        pad = "\n" * m.group(0).count("\n")
        if not keep_links:
            return inner + pad
        return f"[{inner or m.group(2)}]({m.group(2)}){pad}"

    src = re.sub(r"(?is)<a\b[^>]*?\bhref\s*=\s*([\"'])(.*?)\1[^>]*>(.*?)</a\s*>", link, src)
    src = re.sub(r"(?i)<(br|/p|/div|/li|/h[1-6]|/tr|/blockquote)\b[^>]*>", lambda m: BREAK + blank(m), src)
    src = re.sub(r"(?s)<[^>]+>", blank, src)
    return html.unescape(src)


def host_of(url):
    m = re.match(r"(?i)[a-z][a-z0-9+.\-]*://([^/?#]+)", url.strip())
    if not m:
        return ""
    h = m.group(1).lower().split("@")[-1].split(":")[0]
    return h[4:] if h.startswith("www.") else h


def domain_matches(host, domain):
    d = domain.lower().strip().lstrip(".")
    d = d[4:] if d.startswith("www.") else d
    return bool(d) and (host == d or host.endswith("." + d))


LINK_MD = re.compile(r"\[([^\]\n]{1,300})\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
LINK_BARE = re.compile(r"(?<![\(\"=\w])https?://[^\s<>\)\]\"']+")


def find_links(text):
    """Return [(line_number, link_text, address)] for Markdown links and bare addresses."""
    out, taken = [], []
    for m in LINK_MD.finditer(text):
        out.append((text.count("\n", 0, m.start()) + 1, re.sub(r"\s+", " ", m.group(1)).strip(), m.group(2)))
        taken.append((m.start(), m.end()))
    for m in LINK_BARE.finditer(text):
        if any(a <= m.start() < b for a, b in taken):
            continue
        out.append((text.count("\n", 0, m.start()) + 1, "(bare address)", m.group(0).rstrip(".,;:!?")))
    return sorted(out)


def load_settings(script, explicit=None, project_dir=None):
    """Merge personal, project, and explicit fact-check.json files. Every key is a list; lists add up."""
    s = {k: [] for k in SETTING_KEYS}
    if project_dir and not os.path.isdir(project_dir):
        fail(script, f"project folder not found: {project_dir}")
    paths = [os.path.expanduser("~/.claude/house-rules/fact-check.json"),
             os.path.join(project_dir or os.getcwd(), ".claude", "house-rules", "fact-check.json")]
    if explicit:
        paths.append(explicit)
    for p in paths:
        if not os.path.isfile(p):
            if p == explicit:
                fail(script, f"house rules file not found: {p}")
            continue
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
        except (ValueError, UnicodeDecodeError) as e:
            fail(script, f"house rules file is not valid JSON: {p} ({e})")
        except OSError as e:
            fail(script, f"cannot read house rules file {p}: {e.strerror}")
        if not isinstance(data, dict):
            fail(script, f"house rules file must hold one JSON object with keys {', '.join(SETTING_KEYS)}: {p}")
        for k, v in data.items():
            if k not in s:
                fail(script, f"unknown key {k!r} in {p}; known keys: {', '.join(SETTING_KEYS)}")
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                fail(script, f"{k!r} in {p} must be a list of text items, like [\"example.com\"]")
            s[k] += [x for x in v if x not in s[k]]
    return s
