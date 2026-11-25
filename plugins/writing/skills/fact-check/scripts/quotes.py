#!/usr/bin/env python3
"""Check that every quoted passage appears word for word in a source.

    python3 quotes.py --draft draft.md interview.txt report.txt
        Check every passage in double quotes (and every "> " quoted block) in the draft
        against the source files.

    python3 quotes.py --draft - interview.txt < draft.md
        The same, with the draft read from standard input (pasted text needs no file).

    python3 quotes.py --quote "the exact words to find" page.txt
        Check one passage. Repeat --quote for more. Use this for the supporting quote
        recorded against a claim, so the evidence is the source's wording and not a paraphrase.

Sources are plain text, Markdown, or saved HTML pages. Each passage gets one result:
    EXACT       the passage is in a source, word for word
    CASE        matches, ignoring case: the same words and punctuation, with capitals changed
    PUNCTUATION the same words in the same order; only punctuation or spacing differs
    CUT         every part is in the source, in order, with words left out at "..." or "[...]"
    ALTERED     the source has something close; the differing words are shown
    NOT FOUND   no source has it

A match shows the words are in the source. It does not show who said them or whether the
passage keeps its meaning out of context. Those need a read.

Exit code 0: every passage is EXACT, CASE, PUNCTUATION, or CUT. 1: at least one is ALTERED or NOT FOUND.
2: the script could not run; there is no result.
Python 3 standard library only. Nothing is sent anywhere.
"""
import argparse
import difflib
import json
import os
import re
import sys

sys.dont_write_bytecode = True  # never write a cache folder into the skill's own folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CURLY_TO_STRAIGHT, EXIT_FOUND, EXIT_OK, fail, read_text, run  # noqa: E402

ME = "quotes.py"
QUOTE = re.compile(r'"([^"]{2,1200}?)"')
GAP = re.compile(r"\[\s*(?:\.\.\.|…)\s*\]|\.\.\.+|…")
BRACKET = re.compile(r"\[[^\]\n]{1,80}\]")
TOKEN = re.compile(r"[A-Za-z0-9]+(?:['’.,][A-Za-z0-9]+)*%?|[$€£]\d[\d,.]*")
DASHES = str.maketrans({"\u2014": "-", "\u2013": "-", "\u2011": "-", "\u00a0": " "})


def clean(s):
    return re.sub(r"\s+", " ", s.translate(CURLY_TO_STRAIGHT).translate(DASHES)).strip()


def tokens(s):
    """Return [(lowercase word, start, end)]."""
    return [(m.group(0).lower().replace("’", "'"), m.start(), m.end()) for m in TOKEN.finditer(s)]


def quotes_in(text):
    """Return [(line, passage)] for double-quoted passages and '> ' blocks in a draft."""
    text = text.translate(CURLY_TO_STRAIGHT)
    out = []
    for m in QUOTE.finditer(text):
        body = m.group(1)
        if "\n\n" in body or not re.search(r"[A-Za-z]", body):
            continue
        out.append((text.count("\n", 0, m.start()) + 1, clean(body)))
    block, start = [], 0
    for n, line in enumerate(text.split("\n") + [""], 1):
        q = re.match(r"^\s*>\s?(.*)$", line)
        if q and q.group(1).strip():
            if not block:
                start = n
            block.append(q.group(1).strip())
        elif block:
            body = clean(" ".join(block)).strip('"').strip()
            if body and not any(body == b for _, b in out):
                out.append((start, body))
            block = []
    return sorted(out)


class Source:
    def __init__(self, name, text):
        self.name = name
        self.text = clean(text)
        self.toks = tokens(self.text)
        self.words = [w for w, _, _ in self.toks]

    def find(self, words, start=0):
        """Index of the first place the word list appears at or after token `start`, or -1."""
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

    def context(self, i, n, pad=6):
        a, b = max(0, i - pad), min(len(self.toks), i + n + pad)
        return ("... " if a else "") + self.text[self.toks[a][1]:self.toks[b - 1][2]] + (" ..." if b < len(self.toks) else "")


def same_but_marks(a, b):
    """True when two strings differ only in capitals, punctuation, or spacing."""
    strip = lambda s: re.sub(r"[^a-z0-9]+", "", s.lower())
    return strip(a) == strip(b)


def check(passage, sources):
    """Return a result dict for one passage."""
    had_brackets = bool(BRACKET.search(GAP.sub(" ", passage)))
    parts = [p for p in (clean(x) for x in re.split(GAP.pattern + "|" + BRACKET.pattern, passage)) if tokens(p)]
    if not parts:
        return {"result": "NOT FOUND", "note": "nothing left to match once the cuts and brackets are removed"}
    notes = []
    if had_brackets:
        notes.append("has words in [brackets] added by the writer: confirm they do not change the meaning")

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
            gap = spans[-1][0] - (spans[0][0] + spans[0][1])
            notes.append(f"words were cut ({gap} word(s) apart in the source): read the full passage and confirm the cut keeps the meaning")
            return {"result": "CUT", "source": src.name, "note": "; ".join(notes),
                    "in_source": src.context(spans[0][0], pos - spans[0][0], pad=3)}
        i, n, p = spans[0]
        found = src.span(i, n)
        core, got = p.strip(" .,;:!?\"'"), found.strip(" .,;:!?\"'")
        if got == core:
            return {"result": "EXACT", "source": src.name, "note": "; ".join(notes)}
        if got.lower() == core.lower():
            notes.append("matches, ignoring case")
            return {"result": "CASE", "source": src.name, "note": "; ".join(notes), "in_source": found}
        if same_but_marks(found, core):
            notes.append("only punctuation or spacing differs" if re.sub(r"[^A-Za-z0-9]+", "", found) == re.sub(r"[^A-Za-z0-9]+", "", core)
                         else "only punctuation and capitals differ")
            return {"result": "PUNCTUATION", "source": src.name, "note": "; ".join(notes), "in_source": found}

    whole = [t for t, _, _ in tokens(" ".join(parts))]
    best = None
    for src in sources:  # nothing exact: look for the closest wording
        if not src.words:
            continue
        sm = difflib.SequenceMatcher(None, src.words, whole, autojunk=False)
        a, b, size = sm.find_longest_match(0, len(src.words), 0, len(whole))
        if size < min(3, len(whole)):
            continue
        lo, hi = max(0, a - b - 4), min(len(src.words), a - b + len(whole) + 4)
        window = src.words[lo:hi]
        ops = difflib.SequenceMatcher(None, window, whole, autojunk=False)
        blocks = [x for x in ops.get_matching_blocks() if x.size]
        matched = sum(x.size for x in blocks)
        score = matched / max(len(whole), 1)
        if score < 0.6 or not blocks:
            continue
        first, last = blocks[0].a, blocks[-1].a + blocks[-1].size
        diffs = []
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, window[first:last], whole, autojunk=False).get_opcodes():
            src_words, draft_words = " ".join(window[first:last][i1:i2]), " ".join(whole[j1:j2])
            if tag == "replace":
                diffs.append(f'the source says "{src_words}" where the draft says "{draft_words}"')
            elif tag == "delete":
                diffs.append(f'the source has "{src_words}", missing from the draft')
            elif tag == "insert":
                diffs.append(f'the draft adds "{draft_words}"')
        if best is None or score > best[0]:
            best = (score, {"result": "ALTERED", "source": src.name, "in_source": src.span(lo + first, last - first),
                            "differences": diffs, "note": "; ".join(notes)})
    if best:
        return best[1]
    return {"result": "NOT FOUND", "note": "; ".join(notes)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check that every quoted passage appears word for word in a source.")
    ap.add_argument("sources", nargs="*", metavar="SOURCE", help="one or more source files (text, Markdown, or saved HTML)")
    ap.add_argument("--draft", metavar="FILE", help="the draft whose quoted passages are checked; - reads standard input")
    ap.add_argument("--quote", action="append", default=[], metavar="TEXT", help="one passage to check; repeatable")
    ap.add_argument("--min-words", type=int, default=4, metavar="N", help="shortest passage from the draft to check (default 4)")
    ap.add_argument("--json", action="store_true", help="output JSON")
    a = ap.parse_args(argv)

    if not a.sources:
        fail(ME, "no source given. Save the source as a text file and name it: quotes.py --draft draft.md source.txt")
    if not a.draft and not a.quote:
        fail(ME, "nothing to check. Give --draft FILE, or --quote \"the passage\"")
    if a.min_words < 1:
        fail(ME, "--min-words must be 1 or more")

    sources = [Source(os.path.basename(p), read_text(ME, p, "source")) for p in a.sources]
    empty = [s.name for s in sources if not s.words]
    if len(empty) == len(sources):
        fail(ME, f"the source has no readable text ({', '.join(empty)}). A scanned PDF or an image must be typed or pasted as text first.")

    passages, short = [], []
    if a.draft:
        for line, q in quotes_in(read_text(ME, a.draft, "draft")):
            (passages if len(tokens(q)) >= a.min_words else short).append((f"L{line}", q))
    passages += [("--quote", clean(q)) for q in a.quote if clean(q)]

    results = []
    for where, q in passages:
        r = check(q, sources)
        r.update({"where": where, "passage": q})
        results.append(r)

    bad = [r for r in results if r["result"] in ("ALTERED", "NOT FOUND")]
    if a.json:
        print(json.dumps({"results": results, "short_not_checked": [{"where": w, "passage": q} for w, q in short],
                          "empty_sources": empty}, ensure_ascii=False, indent=1))
        return EXIT_FOUND if bad else EXIT_OK

    names = ", ".join(s.name for s in sources)
    if not results:
        print(f"No quoted passages of {a.min_words} or more words found in the draft. Nothing was checked against {names}.")
    else:
        print(f"{len(results)} quoted passage(s) checked against {len(sources)} source(s): {names}\n")
    for r in results:
        print(f'{r["result"]:<12}{r["where"]}  "{r["passage"]}"' + (f'  (in {r["source"]})' if r.get("source") else ""))
        if r["result"] in ("ALTERED", "CASE", "PUNCTUATION", "CUT"):
            print(f'            source: "{r["in_source"]}"')
        for d in r.get("differences", []):
            print(f"            - {d}")
        if r.get("note"):
            print(f"            note: {r['note']}")
    if short:
        print("\nShort quoted phrases, not checked (titles, terms, or a word or two of speech): "
              + "; ".join(f'"{q}" ({w})' for w, q in short))
    if empty:
        print("\nNo readable text in: " + ", ".join(empty))
    if results:
        print("\nA match shows the words are in the source. Who said them, and whether the passage keeps its meaning "
              "out of context, still need a read.")
    return EXIT_FOUND if bad else EXIT_OK


if __name__ == "__main__":
    run(ME, main)
