#!/usr/bin/env python3
"""Flag the patterns that make a draft read as AI-written.

    python3 scan.py draft.md            scan a file
    python3 scan.py < draft.md          scan text from stdin
    python3 scan.py draft.md --json     machine-readable output

Exit code 0 means nothing was flagged, 1 means at least one flag, and 2 means the scan
could not run (unreadable file, broken house-rules file).
Python 3 standard library only. Nothing is sent anywhere.

House rules (optional). Settings are read from, in this order, later ones adding to earlier ones:
    ~/.claude/house-rules/copy-slop-purge.json      personal
    ./.claude/house-rules/copy-slop-purge.json      the current project (or the folder given with --project)
    --config FILE                            an explicit file
and from the flags below. Keys:
    "allow_phrases":  ["Enhanced Mode"]   exact phrases that are never flagged (product names, UI labels)
    "review_words":   ["synergy"]         extra words to flag for review
    "us_spelling":    true                also flag British spellings (off by default)
    "em_dash":        "allow"             stop flagging em dashes ("flag" by default)
    "strict_cadence": true                flag any three short sentences in a row (off by default,
                                          because quick emails and notes are written that way)
"""
import argparse
import json
import os
import re
import sys

# Words that show up far more often in model output than in edited human prose. Each one is
# flagged for review, never auto-banned: keep it when no clearer word exists.
REVIEW_WORDS = [
    r"\bdelv(e|es|ed|ing)\b",
    r"\bpivotal\b",
    r"\bcrucial\b",
    r"\brobust\b",
    r"\bvibrant\b",
    r"\btestament\b",
    r"\bbolster(s|ed|ing)?\b",
    r"\bgarner(s|ed|ing)?\b",
    r"\benhanc(e|es|ed|ing|ement|ements)\b",
    r"\bvaluable insights?\b",
    r"\balign(s|ed|ing)? with\b",
    r"\bresonat(e|es|ed|ing) with\b",
    r"\bin the heart of\b",
    r"\bnestled\b",
    r"\bgroundbreaking\b",
    r"\brenowned\b",
    r"\bdiverse array\b",
    r"\brich tapestry\b",
    r"\bkey\s+(features?|benefits?|advantages?|takeaways?|insights?|aspects?|components?|factors?|elements?|considerations?|highlights?|differentiators?)\b",
    r"\bmeticulous(ly)?\b",
    r"\bshowcas(e|es|ed|ing)\b",
    r"\bfoster(s|ed|ing)?\b",
    r"\bintricate\b",
    r"\bintricacies\b",
    # Fine when literal, suspect when figurative.
    r"\btapestry\b",
    r"\blandscape\b",
    r"\bunderscor(e|es|ed|ing)\b",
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
    (r"—", "em dash in running prose (use a comma, colon, or period)"),
    (r"\s--\s", "double hyphen used as an em dash (use a comma, colon, or period)"),
]

PATTERNS = [
    # Rhetorical flips with "Not" opening a sentence ("X isn't Y. It's Z." is handled by flip_reason below).
    (r"(?:^|[.!?]\s+)not\s+(?:about|because)\s+[^.!?\n]{1,40}\.\s+(?:\S+\s+)?(?:about|because)\b", "rhetorical flip: 'Not about X. About Y.'"),
    (r"(?:^|[.!?]\s+)not\s+(?!(?:yet|sure|really|now|today|anymore|exactly|quite|always|necessarily|bad|great|much|many|far|long)\b)\w+(?:\s+\w+){0,3}\.\s+\w+", "possible rhetorical flip: 'Not X. Y.'"),
    # Negative parallelism
    (r"\bnot\s+just\s+[^.!?\n]{1,40}?,?\s+but\b", "negative parallelism: 'not just X, but Y'"),
    (r"\bnot\s+only\s+[^.!?\n]{1,40}?\s+but\b", "negative parallelism: 'not only X but Y'"),
    (r"\bit'?s\s+not\s+just\s+[^.!?\n]{1,40}?,\s+it'?s\b", "negative parallelism: 'it's not just X, it's Y'"),
    # Verbs standing in for a plain "is"
    (r"(?i)\bserves?\s+as\s+(a|the|an)\b", "'serves as a' standing in for 'is'"),
    (r"(?i)\bstands?\s+as\s+(a|the|an)\b", "'stands as a' standing in for 'is'"),
    (r"(?i)\b(marks|represents)\s+(a|the|an)\s+(pivotal|crucial|significant|important)", "'marks a pivotal...': say plainly what happened"),
    # A comma, then an -ing clause bolted on as analysis
    (r",\s+(highlighting|emphasizing|reflecting|underscoring|showcasing|fostering|enhancing|representing|symbolizing|contributing to|cultivating|encompassing)\b", "bolted-on -ing clause: cut it or make it its own sentence"),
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
    # Hedging openers
    (r"(?i)\bit'?s worth noting that\b", "hedging opener"),
    (r"(?i)\bit'?s important to (note|remember|understand) that\b", "hedging opener"),
    (r"^Of course,", "hedging opener"),
    (r"^Generally speaking,", "hedging opener"),
]

CURLY_TO_STRAIGHT = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})

DEFAULTS = {"allow_phrases": [], "review_words": [], "us_spelling": False, "em_dash": "flag", "strict_cadence": False}

FLIP = re.compile(r"(?:\bisn't|\bis not|'s not|\baren't|\bare not|'re not|\bwasn't|\bwas not)\s+[^.!?\n]{1,60}[.!?;,]\s+"
                  r"(?:it|this|that|they)(?:'s|'re|\s+is|\s+are)\b(?P<rest>[^.!?\n]*)", re.IGNORECASE)
PLAIN_CORRECTION = re.compile(r"^\s+(?:why|how|when|where|because|still|also|on|in|at)\b", re.IGNORECASE)


def flip_reason(line):
    """'X isn't Y. It's Z.' A plain correction of fact (a date, a number, a name, 'that's why') is left alone."""
    for m in FLIP.finditer(line):
        rest = m.group("rest")
        if PLAIN_CORRECTION.match(rest) or re.search(r"\d|\b[A-Z][a-z]+", rest):
            continue
        return "possible rhetorical flip: 'X isn't Y. It's Z.'"
    return None

EXIT_CLEAN, EXIT_FLAGGED, EXIT_ERROR = 0, 1, 2


def fail(message):
    """Stop with a readable message. Exit code 2 keeps an error distinct from 'flags found' (1)."""
    print(f"scan.py: {message}", file=sys.stderr)
    sys.exit(EXIT_ERROR)


def load_settings(explicit=None, project_dir=None):
    """Merge personal, project, and explicit house-rule files. Lists add up; single values are replaced."""
    s = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULTS.items()}
    if project_dir and not os.path.isdir(project_dir):
        fail(f"project folder not found: {project_dir}")
    paths = [os.path.expanduser("~/.claude/house-rules/copy-slop-purge.json"),
             os.path.join(project_dir or os.getcwd(), ".claude", "house-rules", "copy-slop-purge.json")]
    if explicit:
        paths.append(explicit)
    for p in paths:
        if not os.path.isfile(p):
            if p == explicit:
                fail(f"house rules file not found: {p}")
            continue
        try:
            data = json.load(open(p, encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as e:
            fail(f"house rules file is not valid JSON: {p} ({e})")
        if not isinstance(data, dict):
            fail(f"house rules file must hold one JSON object with keys {', '.join(DEFAULTS)}: {p}")
        for k, v in data.items():
            if k not in DEFAULTS:
                fail(f"unknown key {k!r} in {p}; known keys: {', '.join(DEFAULTS)}")
            if isinstance(DEFAULTS[k], list):
                if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                    fail(f"{k!r} in {p} must be a list of phrases, like [\"Enhanced Mode\"]")
                s[k] += [x for x in v if x not in s[k]]
            elif isinstance(DEFAULTS[k], bool):
                if not isinstance(v, bool):
                    fail(f"{k!r} in {p} must be true or false")
                s[k] = v
            else:
                if v not in ("flag", "allow"):
                    fail(f"{k!r} in {p} must be \"flag\" or \"allow\"")
                s[k] = v
    return s


def blank_out(text, allow_phrases):
    """Return the text with everything that is not the writer's prose replaced by filler of the
    same length: fenced and indented code, inline `code`, and allowed phrases. Line numbers and
    character positions stay the same, so a hit can be shown from the original text."""
    out, in_code = [], False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
            out.append("")
            continue
        if in_code or (re.match(r"^ {4,}\S", line) and not re.match(r"^ {0,3}- ", line)):
            out.append("")
            continue
        line = re.sub(r"`[^`\n]+`", lambda m: "█" * len(m.group(0)), line)
        for phrase in allow_phrases:
            if phrase:
                line = re.sub(re.escape(phrase), lambda m: "█" * len(m.group(0)), line, flags=re.IGNORECASE)
        out.append(line)
    return "\n".join(out)


def split_sentences(para):
    return [x for x in re.split(r'(?<=[\.\?\!])\s+', para.strip()) if x.strip()]


def paragraphs(text):
    """Prose paragraphs. Headings, list items, and quotes break the flow, so each ends a paragraph."""
    cleaned = ["" if re.match(r"^\s*(#+|[-*+•]|\d+[\.\)]|>)\s", line) else line for line in text.split("\n")]
    return [p.strip() for p in re.split(r"\n\s*\n+", "\n".join(cleaned)) if p.strip()]


def wcount(s):
    return len(re.findall(r"\w+", s))


def detect_triple_parallel(text, strict=False):
    """Three sentences in a row with the same shape: a shared opener, a shared negative verb, or three
    fragments of equal length. With strict=True any three short sentences in a row are flagged."""
    def first_words(s, n=2):
        return tuple(re.findall(r"\w+", s.lower())[:n])

    def neg_verb(s):
        m = re.search(r"\b\w+\s+(does\s+not|is\s+not|was\s+not|are\s+not|will\s+not|cannot|can'?t)\s+\w+", s, re.IGNORECASE)
        return m.group(1).lower().replace(" ", "-") if m else None

    flags = []
    for para in paragraphs(text):
        sentences = split_sentences(para)
        for i in range(len(sentences) - 2):
            s1, s2, s3 = sentences[i:i + 3]
            w1 = first_words(s1)
            if w1 and w1 == first_words(s2) == first_words(s3):
                flags.append((s1, "triple-parallel: three sentences with the same opener"))
                continue
            v1 = neg_verb(s1)
            if v1 and v1 == neg_verb(s2) == neg_verb(s3):
                flags.append((s1, "triple-parallel: three sentences with the same negative verb"))
                continue
            counts = [wcount(x) for x in (s1, s2, s3)]
            firsts = {first_words(x, 1) for x in (s1, s2, s3)}
            # A fragment is 4 words or fewer; "short" is 8 or fewer.
            if all(0 < c <= 8 for c in counts) and len(firsts) == 1:
                flags.append((s1, "triple-parallel: three short sentences with the same first word"))
            elif all(0 < c <= 4 for c in counts) and len(set(counts)) == 1:
                flags.append((s1, "three matching fragments in a row"))
            elif strict and all(0 < c <= 8 for c in counts):
                flags.append((s1, "three short sentences in a row (machine cadence)"))
    return flags


def detect_paired_declarations(text):
    """Two adjacent short 'The X is Y.' sentences with the same shape."""
    pattern = re.compile(r"^(The|This|That|These|Those)\s+(?:\w+\s+){1,3}(is|are|was|were)\s+(?:\w+\s*){1,4}\.?\s*$", re.IGNORECASE)
    flags = []
    for para in paragraphs(text):
        sentences = split_sentences(para)
        for i in range(len(sentences) - 1):
            s1, s2 = sentences[i].strip(), sentences[i + 1].strip()
            if pattern.match(s1) and pattern.match(s2) and wcount(s1) <= 8 and wcount(s2) <= 8:
                flags.append((s1, "paired short declarations with the same shape"))
    return flags


COUNT = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
CONTRAST = r"(?:zero|no|all|every|same|different|more|less|fewer)"
SLOGAN = re.compile(
    r"^(?:and\s+)?that'?s\s+(?:the\s+(?:real|whole|true|actual|entire)\s+[\w ]{1,20}"
    r"|the\s+(?:point|difference|magic|secret|power|beauty|promise|future|shift|win|takeaway|lesson)"
    r"|what\s+(?:matters|counts|makes\s+[\w ]{1,25}|sets\s+[\w ]{1,25}apart))\.$", re.IGNORECASE)


def detect_mic_drops(text):
    """Slogan sentences: 'That's the real value.' and verbless pairs like 'Four pieces, zero friction.'"""
    changes = re.compile(r"^(?:and\s+)?that\s+changes\s+everything\.$", re.IGNORECASE)
    pair = re.compile(rf"^(?:{COUNT}|{CONTRAST})\s+\w+,\s+(?:{COUNT}|{CONTRAST})\s+\w+\.$", re.IGNORECASE)
    has_contrast = re.compile(rf"\b{CONTRAST}\b", re.IGNORECASE)
    flags = []
    for para in paragraphs(text):
        for sent in split_sentences(para):
            sent = sent.strip()
            if SLOGAN.match(sent) or changes.match(sent):
                flags.append((sent, "mic-drop ending: a slogan that restates the point"))
            elif pair.match(sent) and has_contrast.search(sent):
                flags.append((sent, "mic-drop ending: verbless punch fragment"))
    return flags


def detect_inline_header_lists(text):
    """Bullets that each start with a bold label and a colon."""
    return [(line, "bold-label bullet (bullet + bold + colon)") for line in text.split("\n")
            if re.match(r"^\s*[-*•]\s*\*\*[^*]+\*\*:", line)]


ADJ_SUFFIX = re.compile(r"\w{2,}(?:ly|ic|ous|ive|ant|ent|ful|less|able|ible)$", re.IGNORECASE)
DETERMINERS = {"a", "an", "the", "its", "our", "their", "this", "that"}
BEFORE_ADJ = {"a", "an", "is", "are", "was", "were", "be", "feels", "looks", "seems", "sounds", "remains", "truly", "so", "very"}


def detect_adjective_triples(text):
    """Three describing words in a row: 'fast, flexible, and powerful'. A list of nouns or verbs is not flagged."""
    flags = []
    for m in re.finditer(r"(?:\b(\w+)\s+)?\b(\w+),\s+(\w+),?\s+and\s+(\w+)\b", text):
        before, words = (m.group(1) or "").lower(), m.group(2, 3, 4)
        n = sum(1 for w in words if ADJ_SUFFIX.match(w))
        ed = sum(1 for w in words if w.lower().endswith("ed"))
        if n >= 2 or (n >= 1 and before in BEFORE_ADJ) or (n + ed >= 2 and before in DETERMINERS):
            flags.append((m.group(0), "three stacked describing words"))
    return flags


def scan(text, settings=None):
    """Return a list of (line_number, text, reason), in line order."""
    s = dict(DEFAULTS)
    s.update(settings or {})
    # Word processors paste curly quotes; match on straight ones so "isn’t" is caught like "isn't".
    text = text.translate(CURLY_TO_STRAIGHT)
    lines = text.split("\n")
    prose = blank_out(text, s["allow_phrases"])
    prose_lines = prose.split("\n")
    words = REVIEW_WORDS + [rf"(?<!\w){re.escape(w)}(?!\w)" for w in s["review_words"] if w]
    patterns = (US_SPELLING if s["us_spelling"] else []) + PATTERNS + (EM_DASH if s["em_dash"] != "allow" else [])

    flags = []
    for i, pline in enumerate(prose_lines, 1):
        if not pline.strip():
            continue
        for pat in words:
            m = re.search(pat, pline, re.IGNORECASE | re.MULTILINE)
            if m:
                flags.append((i, lines[i - 1], f"review word (is there a clearer one?): {m.group(0)}"))
        for pat, reason in patterns:
            if re.search(pat, pline, re.IGNORECASE | re.DOTALL):
                flags.append((i, lines[i - 1], reason))
        reason = flip_reason(pline)
        if reason:
            flags.append((i, lines[i - 1], reason))

    def line_of(snippet):
        probe = snippet.strip()[:60]
        for i, pline in enumerate(prose_lines, 1):
            if probe and probe in pline:
                return i, lines[i - 1]
        first = probe.split("\n")[0]
        for i, pline in enumerate(prose_lines, 1):
            if first and first in pline:
                return i, lines[i - 1]
        return 0, snippet

    detectors = (lambda t: detect_triple_parallel(t, s["strict_cadence"]), detect_paired_declarations,
                 detect_mic_drops, detect_inline_header_lists, detect_adjective_triples)
    for detector in detectors:
        for snippet, reason in detector(prose):
            n, shown = line_of(snippet)
            flags.append((n, shown, reason))
    return sorted(set(flags), key=lambda f: (f[0] or 10**9, f[2]))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Flag the patterns that make a draft read as AI-written.")
    ap.add_argument("file", nargs="?", help="draft to scan; reads stdin when omitted")
    ap.add_argument("--config", help="a house-rules JSON file (see the top of this script)")
    ap.add_argument("--project", metavar="DIR", help="the project folder whose .claude/house-rules/copy-slop-purge.json applies (default: the current folder)")
    ap.add_argument("--allow", action="append", default=[], metavar="PHRASE", help="a phrase that is never flagged; repeatable")
    ap.add_argument("--review-word", action="append", default=[], metavar="WORD", help="an extra word to flag; repeatable")
    ap.add_argument("--us-spelling", action="store_true", help="also flag British spellings")
    ap.add_argument("--allow-em-dash", action="store_true", help="do not flag em dashes")
    ap.add_argument("--json", action="store_true", help="print flags as JSON")
    a = ap.parse_args(argv)

    settings = load_settings(a.config, a.project)
    settings["allow_phrases"] += a.allow
    settings["review_words"] += a.review_word
    if a.us_spelling:
        settings["us_spelling"] = True
    if a.allow_em_dash:
        settings["em_dash"] = "allow"

    try:
        text = open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    except OSError as e:
        fail(f"cannot read {a.file}: {e.strerror}")
    except UnicodeDecodeError:
        fail(f"{a.file or 'the input'} is not UTF-8 text; save it as plain text (UTF-8) and try again")

    flags = scan(text, settings)
    if a.json:
        print(json.dumps([{"line": n, "text": t.strip(), "reason": r} for n, t, r in flags], ensure_ascii=False, indent=1))
    elif not text.strip():
        print("empty input: nothing to scan.")
    elif not flags:
        print("clean: nothing flagged.")
    else:
        print(f"{len(flags)} flag(s):\n")
        for n, t, r in flags:
            print(f"  [{'line ' + str(n) if n else 'across lines'}] {r}")
            print(f"    > {t.strip()[:120]}")
    return EXIT_FLAGGED if flags else EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(main())
