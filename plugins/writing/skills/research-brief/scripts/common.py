"""Shared helpers for the research-brief scripts. Python 3 standard library only."""
import difflib
import html
import json
import os
import re
import sys

EXIT_OK, EXIT_FOUND, EXIT_ERROR = 0, 1, 2

CURLY_TO_STRAIGHT = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})
DASHES = str.maketrans({"\u2014": "-", "\u2013": "-", "\u2011": "-", "\u00a0": " "})

SETTINGS_FILE = "research-brief.json"
DEFAULTS = {"stale_years": 2, "min_sources": 3, "not_citable_domains": []}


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


def read_text(script, path, what="file"):
    """Read a UTF-8 text file ("-" is standard input), or stop with a readable message. HTML becomes text."""
    if path != "-" and os.path.isdir(path):
        fail(script, f"{path} is a folder; give one {what} at a time")
    try:
        if path == "-":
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
    if path.lower().endswith((".html", ".htm")) or re.match(r"\s*(<!doctype html|<html[\s>])", text[:400], re.IGNORECASE):
        text = html_to_text(text)
    return text


def html_to_text(src):
    """Turn HTML into plain text: scripts, styles, and tags removed, blocks on their own lines."""
    src = re.sub(r"(?is)<!--.*?-->", " ", src)
    src = re.sub(r"(?is)<(script|style|noscript|template|svg)\b.*?</\1\s*>", " ", src)
    src = re.sub(r"(?i)<(br|/p|/div|/li|/h[1-6]|/tr|/blockquote|/section|/article)\b[^>]*>", "\n", src)
    src = re.sub(r"(?s)<[^>]+>", " ", src)
    text = html.unescape(src)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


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


# ---------- word-for-word matching of a quote against source text ----------

GAP = re.compile(r"\[\s*(?:\.\.\.|…)\s*\]|\.\.\.+|…")
BRACKET = re.compile(r"\[[^\]\n]{1,80}\]")
TOKEN = re.compile(r"[A-Za-z0-9]+(?:['.,][A-Za-z0-9]+)*%?|[$€£]\d[\d,.]*")
PASSES = ("EXACT", "CASE", "PUNCTUATION", "CUT")


def clean(s):
    return re.sub(r"\s+", " ", s.translate(CURLY_TO_STRAIGHT).translate(DASHES)).strip()


def tokens(s):
    return [(m.group(0).lower(), m.start(), m.end()) for m in TOKEN.finditer(s)]


class Source:
    def __init__(self, name, text):
        self.name = name
        self.text = clean(text)
        self.toks = tokens(self.text)
        self.words = [w for w, _, _ in self.toks]

    def find(self, words, start=0):
        n = len(words)
        if not n:
            return -1
        first = words[0]
        for i in range(start, len(self.words) - n + 1):
            if self.words[i] == first and self.words[i:i + n] == words:
                return i
        return -1

    def span(self, i, n):
        return self.text[self.toks[i][1]:self.toks[i + n - 1][2]]


def match_quote(passage, sources):
    """Compare one passage with a list of Source objects.

    Returns {"result": EXACT | CASE | PUNCTUATION | CUT | ALTERED | NOT FOUND, "source": name,
    "in_source": the source's wording, "differences": [...]}.
    EXACT, CASE, PUNCTUATION, and CUT all mean the same words in the same order."""
    passage = clean(passage)
    parts = [p for p in (clean(x) for x in re.split(GAP.pattern + "|" + BRACKET.pattern, passage)) if tokens(p)]
    if not parts:
        return {"result": "NOT FOUND", "differences": ["there are no words to match"]}
    for src in sources:  # every part present, in order, in one source
        pos, spans, ok = 0, [], True
        for p in parts:
            w = [t for t, _, _ in tokens(p)]
            i = src.find(w, pos)
            if i < 0:
                ok = False
                break
            spans.append((i, len(w), p))
            pos = i + len(w)
        if not ok:
            continue
        if len(parts) > 1:
            return {"result": "CUT", "source": src.name, "in_source": src.span(spans[0][0], pos - spans[0][0])}
        i, n, p = spans[0]
        found = src.span(i, n)
        core, got = p.strip(" .,;:!?\"'"), found.strip(" .,;:!?\"'")
        if got == core:
            return {"result": "EXACT", "source": src.name, "in_source": found}
        if got.lower() == core.lower():
            return {"result": "CASE", "source": src.name, "in_source": found}
        return {"result": "PUNCTUATION", "source": src.name, "in_source": found}

    whole = [t for t, _, _ in tokens(" ".join(parts))]
    best = None
    for src in sources:  # nothing word for word: look for the closest wording
        if not src.words:
            continue
        sm = difflib.SequenceMatcher(None, src.words, whole, autojunk=False)
        a, b, size = sm.find_longest_match(0, len(src.words), 0, len(whole))
        if size < min(3, len(whole)):
            continue
        lo, hi = max(0, a - b - 4), min(len(src.words), a - b + len(whole) + 4)
        window = src.words[lo:hi]
        blocks = [x for x in difflib.SequenceMatcher(None, window, whole, autojunk=False).get_matching_blocks() if x.size]
        score = sum(x.size for x in blocks) / max(len(whole), 1)
        if score < 0.6 or not blocks:
            continue
        first, last = blocks[0].a, blocks[-1].a + blocks[-1].size
        diffs = []
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, window[first:last], whole, autojunk=False).get_opcodes():
            theirs, ours = " ".join(window[first:last][i1:i2]), " ".join(whole[j1:j2])
            if tag == "replace":
                diffs.append(f'the source says "{theirs}" where the quote says "{ours}"')
            elif tag == "delete":
                diffs.append(f'the source has "{theirs}", missing from the quote')
            elif tag == "insert":
                diffs.append(f'the quote adds "{ours}"')
        if best is None or score > best[0]:
            best = (score, {"result": "ALTERED", "source": src.name,
                            "in_source": src.span(lo + first, last - first), "differences": diffs})
    return best[1] if best else {"result": "NOT FOUND", "differences": []}


# ---------- house rules ----------

def load_settings(script, explicit=None, project_dir=None):
    """Merge personal, project, and explicit research-brief.json files.
    Lists add up; for a number, the more specific file wins."""
    s = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULTS.items()}
    if project_dir and not os.path.isdir(project_dir):
        fail(script, f"project folder not found: {project_dir}")
    paths = [os.path.join(os.path.expanduser("~"), ".claude", "house-rules", SETTINGS_FILE),
             os.path.join(project_dir or os.getcwd(), ".claude", "house-rules", SETTINGS_FILE)]
    if explicit:
        paths.append(explicit)
    known = ", ".join(DEFAULTS)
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
            fail(script, f"house rules file must hold one JSON object with keys {known}: {p}")
        for k, v in data.items():
            if k not in s:
                fail(script, f"unknown key {k!r} in {p}; known keys: {known}")
            if k == "not_citable_domains":
                if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v):
                    fail(script, f"{k!r} in {p} must be a list of site names, like [\"example-news.com\"]")
                s[k] += [x for x in v if x not in s[k]]
            else:
                if isinstance(v, bool) or not isinstance(v, int) or v < 1:
                    fail(script, f"{k!r} in {p} must be a whole number, 1 or more, like 2")
                s[k] = v
    return s
