#!/usr/bin/env python3
"""Flag the patterns that make a draft read as AI-written.

    python3 scan.py draft.md            scan a file
    python3 scan.py < draft.md          scan text from stdin
    python3 scan.py draft.md --json     machine-readable output

Exit code 0 means nothing was flagged; 1 means at least one flag.
Python 3 standard library only. Nothing is sent anywhere.

House rules (optional). Settings are read from, in this order, later ones adding to earlier ones:
    ~/.claude/house-rules/ai-tells.json      personal
    ./.claude/house-rules/ai-tells.json      the current project
    --config FILE                            an explicit file
and from the flags below. Keys:
    "allow_phrases":  ["Enhanced Mode"]   exact phrases that are never flagged (product names, UI labels)
    "review_words":   ["synergy"]         extra words to flag for review
    "us_spelling":    true                also flag British spellings (off by default)
    "em_dash":        "allow"             stop flagging em dashes ("flag" by default)
"""
import argparse
import json
import os
import re
import sys

# Words that show up far more often in model output than in edited human prose. Each one is
# flagged for review, never auto-banned: keep it when no clearer word exists.
REVIEW_WORDS = [
    r"\bdelve\b",
    r"\bpivotal\b",
    r"\bcrucial\b",
    r"\brobust\b",
    r"\bvibrant\b",
    r"\btestament\b",
    r"\bbolstered?\b",
    r"\bgarner(s|ed|ing)?\b",
    r"\benhance(s|d|ment|ments|ing)?\b",
    r"\bvaluable insights?\b",
    r"\balign(s|ed|ing)? with\b",
    r"\bresonate(s|d|ing)? with\b",
    r"\bin the heart of\b",
    r"\bnestled\b",
    r"\bgroundbreaking\b",
    r"\brenowned\b",
    r"\bdiverse array\b",
    r"\brich tapestry\b",
    r"\bkey\s+(features?|benefits?|advantages?|takeaways?|insights?|aspects?|components?|factors?|elements?|considerations?|highlights?|differentiators?)\b",
    r"\bmeticulous(ly)?\b",
    r"\bshowcas(e|es|ed|ing)\b",
    r"\bfoster(s|ed|ing)\b",
    r"\bintricate\b",
    r"\bintricacies\b",
    # Fine when literal, suspect when figurative.
    r"\btapestry\b",
    r"\blandscape\b",
    r"\bunderscore(s|d)?\b",
    r"\bemphasiz(e|es|ed|ing)\b",
    r"\benduring\b",
    r"\bhighlight(s|ed|ing)?\b",
    r"\bboast(s|ed|ing)?\b",
    # Sentence openers.
    r"^Additionally,",
    r"^Furthermore,",
    r"^Moreover,",
    r"^So,",
    r"^Now,",
    r"^In conclusion,",
    r"\.\s+Additionally,",
    r"\.\s+Furthermore,",
    r"\.\s+Moreover,",
]

US_SPELLING = [
    (r"(?i)\b\w*(colour|behaviour|favour|honour|neighbour|flavour|humour|labour)\w*\b", "British spelling: use US English (color, behavior, favor, ...)"),
    (r"(?i)\b(centre|centres|centred|centring|grey|greys|greyed|greyscale|labelled|labelling|modelled|modelling|cancelled|cancelling|travelled|travelling|signalled|signalling|judgement|acknowledgement|artefact|artefacts|whilst|amongst|learnt|aluminium|licence|defence|catalogue|programme)\b", "British spelling: use US English (center, gray, labeled, modeled, canceled, judgment, while, ...)"),
    (r"(?i)\b(organis|recognis|realis|emphasis|capitalis|normalis|standardis|summaris|optimis|minimis|maximis|customis|prioritis|categoris|initialis|serialis|synchronis|authoris|utilis|specialis|generalis|finalis|visualis|personalis|localis|italicis|criticis|apologis|harmonis|modernis|randomis|sanitis|stabilis)(e|ed|es|ing|ation|ations)\b|\b(analys)(e|ed|ing)\b", "British -ise/-yse spelling: use -ize/-yze (organize, recognize, optimize, analyze)"),
]

EM_DASH = [
    (r"—", "em dash (banned in prose)"),
    (r"\s--\s", "double-hyphen used as an em dash (banned in prose)"),
]

PATTERNS = [
    # Rhetorical flips
    (r"(?i)\b(this|that|it)\s+isn'?t\s+\S+[\.,].*?it'?s\s+\S+", "rhetorical flip: 'X isn't Y. It's Z.'"),
    (r"(?i)\b(this|that|it)\s+isn'?t\s+[^.!?\n]{1,60}[.!?;,]\s+(it|this|that)(?:'s|\s+is)\b", "rhetorical flip: 'This isn't an X. It's a Y.'"),
    (r"(?i)\b(this|that|it)\s+is\s+not\s+[^.!?]+[\.\!?]\s+(it|this|that)\s+(is|'s)\s+\S+", "rhetorical flip: 'This is not X. It is Y.' (non-contraction form)"),
    (r"(?i)\bnot\s+(?:about|because)\s+\S+\.\s+\S+\s+(?:about|because)", "rhetorical flip: 'Not about X. About Y.'"),
    (r"(?i)\bnot\s+\w+\.\s+\w+", "possible rhetorical flip: 'Not X. Y.'"),
    # Negative parallelism
    (r"(?i)\bnot\s+just\s+\S+,?\s+but\s+\S+", "negative parallelism: 'not just X, but Y'"),
    (r"(?i)\bnot\s+only\s+\S+\s+but\s+\S+", "negative parallelism: 'not only X but Y'"),
    (r"(?i)\bit'?s\s+not\s+just\s+\S+,?\s+it'?s\s+\S+", "negative parallelism: 'it's not just X, it's Y'"),
    # Verbs standing in for a plain "is"
    (r"(?i)\bserves?\s+as\s+(a|the|an)\b", "copulative avoidance: 'serves as a' — use 'is'"),
    (r"(?i)\bstands?\s+as\s+(a|the|an)\b", "copulative avoidance: 'stands as a' — use 'is'"),
    (r"(?i)\b(marks|represents)\s+(a|the|an)\s+(pivotal|crucial|significant|important)", "copulative + AI vocab combo"),
    # A comma, then an -ing clause bolted on as analysis
    (r",\s+(highlighting|emphasizing|reflecting|underscoring|showcasing|fostering|enhancing|representing|symbolizing|contributing to|cultivating|encompassing)\b", "present-participle ending — cut the clause or make it a sentence"),
    # Promotional tropes
    (r"(?i)\brich cultural heritage\b", "promotional trope"),
    (r"(?i)\bnatural beauty\b", "promotional trope"),
    (r"(?i)\bcaptivates? (visitors|audiences|readers)\b", "promotional trope"),
    (r"(?i)\bdeeply ingrained\b", "promotional trope"),
    (r"(?i)\bthriving \w+ scene\b", "promotional trope"),
    # "Despite... faces challenges"
    (r"(?i)\bdespite (its|these|their) [^.]*?\bfac(es?|ing)\s+(several\s+)?challenges?", "'despite X faces challenges' formula"),
    (r"(?i)\bdespite these challenges,", "'despite these challenges' formula"),
    # Sources nobody can check
    (r"(?i)\bindustry reports?\b", "vague attribution"),
    (r"(?i)\bobservers have (cited|noted|argued)\b", "vague attribution"),
    (r"(?i)\bexperts (argue|note|suggest|believe)\b", "vague attribution"),
    (r"(?i)\bsome critics argue\b", "vague attribution"),
    (r"(?i)\bseveral sources (suggest|indicate|note)\b", "vague attribution"),
    # Mic-drop enders
    (r"\n\s*That'?s (it\.|the \w+\.)", "mic-drop ender"),
    (r"\n\s*That'?s X\. That'?s Y\.", "stacked mic-drop"),
    # Hedging openers
    (r"(?i)\bit'?s worth noting that\b", "hedging opener"),
    (r"(?i)\bit'?s important to (note|remember|understand) that\b", "hedging opener"),
    (r"^Of course,", "hedging opener"),
    (r"^Generally speaking,", "hedging opener"),
]

CURLY_TO_STRAIGHT = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})

DEFAULTS = {"allow_phrases": [], "review_words": [], "us_spelling": False, "em_dash": "flag"}


def load_settings(explicit=None):
    """Merge personal, project, and explicit house-rule files. Lists add up; single values are replaced."""
    s = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULTS.items()}
    paths = [os.path.expanduser("~/.claude/house-rules/ai-tells.json"),
             os.path.join(os.getcwd(), ".claude", "house-rules", "ai-tells.json")]
    if explicit:
        paths.append(explicit)
    for p in paths:
        if not os.path.isfile(p):
            if p == explicit:
                raise SystemExit(f"house rules file not found: {p}")
            continue
        try:
            data = json.load(open(p, encoding="utf-8"))
        except ValueError as e:
            raise SystemExit(f"house rules file is not valid JSON: {p} ({e})")
        for k, v in data.items():
            if k not in DEFAULTS:
                raise SystemExit(f"unknown key {k!r} in {p}; known keys: {', '.join(DEFAULTS)}")
            if isinstance(DEFAULTS[k], list):
                s[k] += [x for x in v if x not in s[k]]
            else:
                s[k] = v
    return s


def detect_triple_parallel(text):
    """Three sentences in a row that share an opener, a negative verb pattern, or are all very short."""
    text = re.sub(r"```[\s\S]*?```", "", text)
    cleaned = []
    for line in text.splitlines():
        # Headings, list items, and quotes break the prose flow; treat them as paragraph breaks.
        cleaned.append("" if re.match(r"^\s*(#+|[-*+]|\d+[\.\)]|>)\s", line) else line)
    flags = []
    for para in re.split(r"\n\s*\n+", "\n".join(cleaned)):
        para = para.strip()
        if para:
            sentences = [s for s in re.split(r'(?<=[\.\?\!])\s+', para) if s.strip()]
            flags.extend(_triples(sentences))
    return flags


def _triples(sentences):
    flags = []

    def first_words(s, n=2):
        return tuple(re.findall(r"\w+", s.lower())[:n])

    def verb_signature(s):
        m = re.search(r"\b(\w+)\s+(does\s+not|is\s+not|was\s+not|are\s+not|will\s+not|cannot|can'?t)\s+\w+", s, re.IGNORECASE)
        if m:
            return ("neg-verb", m.group(2).lower().replace(" ", "-"))
        m = re.search(r"\b(\w+)\s+(is|are|was|were|does|did|will)\s+\w+", s, re.IGNORECASE)
        return ("verb", m.group(2).lower()) if m else None

    def wcount(s):
        return len(re.findall(r"\w+", s))

    for i in range(len(sentences) - 2):
        s1, s2, s3 = sentences[i:i + 3]
        w1, w2, w3 = first_words(s1), first_words(s2), first_words(s3)
        if w1 and w1 == w2 == w3:
            flags.append((s1, s2, s3, "triple-parallel: identical openers"))
            continue
        v1, v2, v3 = verb_signature(s1), verb_signature(s2), verb_signature(s3)
        if v1 and v1 == v2 == v3 and v1[0] == "neg-verb":
            flags.append((s1, s2, s3, "triple-parallel: shared negative verb pattern"))
            continue
        # 8 words is the ceiling for a "short" sentence; three in a row reads as machine cadence.
        if all(0 < wcount(s) <= 8 for s in (s1, s2, s3)):
            flags.append((s1, s2, s3, "three short fragments in a row (cadence AI tell)"))
    return flags


def detect_paired_declarations(text):
    """Two adjacent short 'The X is Y.' sentences with the same shape."""
    sentences = re.split(r'(?<=[\.\?\!])\s+', text)
    pattern = re.compile(r"^(The|This|That|These|Those)\s+(?:\w+\s+){1,3}(is|are|was|were)\s+(?:\w+\s*){1,4}\.?\s*$", re.IGNORECASE)

    def wcount(s):
        return len(re.findall(r"\w+", s))

    flags = []
    for i in range(len(sentences) - 1):
        s1, s2 = sentences[i].strip(), sentences[i + 1].strip()
        if pattern.match(s1) and pattern.match(s2) and wcount(s1) <= 8 and wcount(s2) <= 8:
            flags.append((f"{s1} / {s2}", "paired short copular declarations (rhetorical flip)"))
    return flags


def detect_short_punch_fragments(text):
    """Verbless two-part fragments: 'Three pieces, zero friction.'"""
    pattern = re.compile(r"^\s*\w+\s+\w+,\s+\w+\s+\w+\.?\s*$")
    has_verb = re.compile(r"\b(is|are|was|were|do|does|did|has|have|will|can|could|should|would|may|might)\b", re.IGNORECASE)
    out = []
    for s in re.split(r'(?<=[\.\?\!])\s+', text):
        s = s.strip()
        if pattern.match(s) and not has_verb.search(s):
            out.append((s, "verbless punch fragment (mic-drop pattern)"))
    return out


def detect_inline_header_lists(text):
    """Bullets that each start with a bold label and a colon."""
    return [(line, "inline-header list (bullet + bold + colon)") for line in text.splitlines()
            if re.match(r"^\s*[-*•]\s*\*\*[^*]+\*\*:", line)]


def detect_adjective_triples(text):
    """Three adjectives stacked on one noun."""
    adj = r"(\w+ly|\w+ic|\w+ous|\w+ed|\w+ive|\w+ant|\w+ent)"
    pattern = re.compile(rf"\b{adj},\s+{adj},?\s+(?:and\s+)?{adj}\s+\w+", re.IGNORECASE)
    return [(m.group(0), "rule of three adjective list") for m in pattern.finditer(text)]


def scan(text, settings=None):
    """Return a list of (line_number, text, reason). Line 0 means the flag spans more than one line."""
    s = dict(DEFAULTS)
    s.update(settings or {})
    words = REVIEW_WORDS + [rf"\b{re.escape(w)}\b" for w in s["review_words"]]
    patterns = (US_SPELLING if s["us_spelling"] else []) + PATTERNS + (EM_DASH if s["em_dash"] != "allow" else [])
    flags = []
    in_code = False
    # Word processors paste curly quotes; match on straight ones so "isn’t" is caught like "isn't".
    text = text.translate(CURLY_TO_STRAIGHT)
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if re.match(r"^ {4,}\S", line) and not re.match(r"^ {0,3}- ", line):
            continue  # indented code block
        # Allowed phrases are names, not word choices: mask them before the word check.
        masked = line
        for phrase in s["allow_phrases"]:
            masked = re.sub(re.escape(phrase), "█" * len(phrase), masked, flags=re.IGNORECASE)
        for pat in words:
            m = re.search(pat, masked, re.IGNORECASE | re.MULTILINE)
            if m:
                flags.append((i, line, f"review word (clearer alternative?): {m.group(0)}"))
        for pat, reason in patterns:
            if re.search(pat, line, re.IGNORECASE | re.DOTALL):
                flags.append((i, line, reason))
    for s1, s2, s3, reason in detect_triple_parallel(text):
        flags.append((0, f"{s1[:50]}... / {s2[:50]}... / {s3[:50]}...", reason))
    for snippet, reason in detect_paired_declarations(text):
        flags.append((0, snippet, reason))
    for detector in (detect_short_punch_fragments, detect_inline_header_lists, detect_adjective_triples):
        for snippet, reason in detector(text):
            flags.append((0, snippet, reason))
    return flags


def main(argv=None):
    ap = argparse.ArgumentParser(description="Flag the patterns that make a draft read as AI-written.")
    ap.add_argument("file", nargs="?", help="draft to scan; reads stdin when omitted")
    ap.add_argument("--config", help="a house-rules JSON file (see the top of this script)")
    ap.add_argument("--allow", action="append", default=[], metavar="PHRASE", help="a phrase that is never flagged; repeatable")
    ap.add_argument("--review-word", action="append", default=[], metavar="WORD", help="an extra word to flag; repeatable")
    ap.add_argument("--us-spelling", action="store_true", help="also flag British spellings")
    ap.add_argument("--allow-em-dash", action="store_true", help="do not flag em dashes")
    ap.add_argument("--json", action="store_true", help="print flags as JSON")
    a = ap.parse_args(argv)

    settings = load_settings(a.config)
    settings["allow_phrases"] += a.allow
    settings["review_words"] += a.review_word
    if a.us_spelling:
        settings["us_spelling"] = True
    if a.allow_em_dash:
        settings["em_dash"] = "allow"

    if a.file:
        try:
            text = open(a.file, encoding="utf-8").read()
        except OSError as e:
            raise SystemExit(f"cannot read {a.file}: {e.strerror}")
    else:
        text = sys.stdin.read()

    flags = scan(text, settings)
    if a.json:
        print(json.dumps([{"line": n, "text": t.strip(), "reason": r} for n, t, r in flags], ensure_ascii=False, indent=1))
    elif not flags:
        print("clean: nothing flagged.")
    else:
        print(f"{len(flags)} flag(s):\n")
        for n, t, r in flags:
            print(f"  [{'line ' + str(n) if n else 'across lines'}] {r}")
            print(f"    > {t.strip()[:120]}")
    return 1 if flags else 0


if __name__ == "__main__":
    sys.exit(main())
