#!/usr/bin/env python3
"""Pull the checkable parts of a draft into a claims worksheet.

    python3 claims.py draft.md                 print the worksheet
    python3 claims.py draft.md --out sheet.md  write it to a file instead
    python3 claims.py draft.md --json          machine-readable output
    python3 claims.py < draft.md               read the draft from standard input (pasted text
                                               needs no file)

The worksheet lists, with line numbers:
  - every sentence that carries something a checker can look up: a number, a date, an absolute
    word (always, never, only), a comparison or superlative, a named source, a named standard or
    law, a product or status claim, a cause-and-effect phrase, or a house watch phrase
  - every quoted passage
  - every link, with the words it sits on
  - the same thing given two different numbers in different places
  - arithmetic it can recompute ("from 40 to 60, a 50% increase", "312 of 1,200 (26%)")
  - acronyms that are not spelled out where they first appear

It finds where to look. It does not decide what is true, and it cannot see a claim that has no
signal word ("the app stores files on the phone"). Read the unlisted sentences by hand.

Exit code 0: worksheet produced. 1: worksheet produced and the script itself found a problem
(arithmetic that does not add up, or a link to a site the house rules do not accept as a
citation). 2: the script could not run; there is no worksheet.
Python 3 standard library only. Nothing is sent anywhere.

House rules (optional). Settings are read from, in this order, later ones adding to earlier ones:
    ~/.claude/house-rules/fact-check.json      personal
    ./.claude/house-rules/fact-check.json      the current project (or the folder given with --project)
    --config FILE                              an explicit file
and from the flags below. Every key is a list:
    "watch_phrases":        ["bank-grade"]      phrases that always get a sentence listed (known
                                                mistakes in your field, risky wording)
    "not_citable_domains":  ["example-news.com"] sites that may not be used as a citation link
    "own_domains":          ["acme.com"]        your own sites: a link to them is a claim, not proof
    "known_acronyms":       ["ACME"]            acronyms that never need spelling out
    "standard_prefixes":    ["NFPA"]            how your field names its numbered standards, so that
                                                "NFPA 70" is listed as a named standard
"""
import argparse
import json
import os
import re
import sys

sys.dont_write_bytecode = True  # never write a cache folder into the skill's own folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (BREAK, CURLY_TO_STRAIGHT, EXIT_FOUND, EXIT_OK, LINK_BARE, LINK_MD, domain_matches,  # noqa: E402
                    fail, find_links, host_of, load_settings, read_text, run)

ME = "claims.py"

MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|"
         r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)")
UNIT = r"%|percent(?:age points?)?\b|x\b|k\b|bn\b|million\b|billion\b|trillion\b|thousand\b|hundred\b"
NUM = re.compile(rf"(?<![\w.,/#-])(?:[$€£]\s?)?\d[\d,]*(?:\.\d+)?(?:\s?(?:{UNIT}))?", re.IGNORECASE)
YEAR = re.compile(r"^(?:1[5-9]\d\d|20\d\d)$")
AMOUNT_WORDS = re.compile(
    r"\b(?:half|halved|halves|doubl(?:e|ed|es|ing)|tripl(?:e|ed|es|ing)|quadrupl(?:e|ed|es|ing)|twice|"
    r"tenfold|\w+fold|two-thirds|one-third|a third|a quarter|three-quarters|a dozen|dozens|hundreds|"
    r"thousands|millions|billions|majority|most of|(?:one|two|three|four|five|six|seven|eight|nine|ten)"
    r"\s+(?:times|percent|million|billion|thousand|in (?:two|three|four|five|ten)))\b", re.IGNORECASE)
DATE = re.compile(
    rf"\b{MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?\b|\b\d{{1,2}}\s+{MONTH}\.?(?:\s+\d{{4}})?\b|"
    rf"\b{MONTH}\s+\d{{4}}\b|\bQ[1-4]\s+\d{{4}}\b|\b(?:1[5-9]\d\d|20\d\d)s?\b|\b\d{{4}}-\d{{2}}-\d{{2}}\b")
TIME_WORDS = re.compile(
    r"\b(?:last|this|next|past)\s+(?:year|month|week|quarter|decade)\b|\b(?:recently|currently|today|"
    r"nowadays|to date|so far|as of|at the time of writing|right now|these days|still|no longer|"
    r"latest|newest|upcoming|soon)\b", re.IGNORECASE)
ABSOLUTE = re.compile(
    r"\b(?:always|never|every|everyone|everything|none|no one|nobody|only|guarantee[sd]?|guaranteed|"
    r"impossible|exactly|completely|entirely|unlimited|forever|proven|proves|zero|no other|the first|"
    r"100%|risk-free|unbreakable|bulletproof|foolproof)(?!\w)", re.IGNORECASE)
COMPARE = re.compile(
    r"\b(?:fastest|largest|biggest|smallest|cheapest|safest|strongest|lowest|highest|best|worst|leading|"
    r"top-rated|number one|no\. ?1|world's|industry-leading|best-in-class|first-ever|unmatched|"
    r"unrivaled|most\s+\w+|least\s+\w+|faster|slower|cheaper|safer|quicker|easier|stronger|smaller|larger|"
    r"bigger|higher|lower|better|worse|more\s+(?:secure|accurate|reliable|efficient|popular|effective))\b|#1\b|"
    r"\b\w+er\s+than\b|"
    r"\b(?:more|less|fewer|better|worse)\s+(?:\w+\s+)?than\b|\bcompared\s+(?:to|with)\b|\bunlike\b|"
    r"\bversus\b|\bvs\.?(?!\w)|\boutperform\w*\b|\btwice\s+as\b|\b\d+(?:\.\d+)?x\s+\w+", re.IGNORECASE)
SOURCE = re.compile(
    r"\baccording\s+to\b|\b(?:study|studies|survey|report|research|analysis|data|poll|paper|audit|"
    r"benchmark|review|trial|census)s?\b[^.!?]{0,60}?\b(?:show|shows|showed|shown|found|finds|suggests?|"
    r"reveals?|revealed|says?|confirms?|confirmed|indicates?)\b|\b(?:said|says|told|wrote|stated|"
    r"announced|confirmed|reported|estimates?|estimated|claims?|claimed)\b|\b(?:experts?|analysts?|"
    r"researchers?|scientists?|critics|observers|sources?)\b", re.IGNORECASE)
CAUSE = re.compile(
    r"\b(?:led\s+to|leads\s+to|caused|causes|resulted\s+in|results\s+in|as\s+a\s+result|thanks\s+to|"
    r"due\s+to|because\s+of|driven\s+by|followed\s+by|prior\s+to|in\s+response\s+to|which\s+is\s+why|"
    r"that\s+is\s+why|responsible\s+for|paved\s+the\s+way|because|so\s+that)\b", re.IGNORECASE)
STATUS = re.compile(
    r"\b(?:now\s+(?:available|live|supports?|offers?|includes?|ships?)|is\s+(?:now\s+)?(?:available|live)|"
    r"launch(?:ed|es|ing)?|released?|shipped|ships|rolled\s+out|rolling\s+out|coming\s+soon|"
    r"will\s+(?:launch|ship|support|be\s+available|release|add|include)|in\s+beta|generally\s+available|"
    r"certified|audited|approved|compliant|patented|award-winning|trusted\s+by|used\s+by|backed\s+by|"
    r"partner(?:s|ed|ship)?\s+with|integrat(?:es|ed|ion)\s+with|supports?|works\s+with|compatible\s+with|"
    r"endorsed\s+by|recommended\s+by)\b", re.IGNORECASE)
SPEC_PREFIXES = ["RFC", "ISO", "IEC", "IEEE", "NIST", "SOC", "PCI", "FIPS", "WCAG", "Section", "Article", "Rule",
                 "Regulation", "Directive", "Title", "Chapter"]


def spec_pattern(extra=()):
    """Named standards, laws, and specs. House rules add a field's own prefixes (standard_prefixes)."""
    names = "|".join(re.escape(p.strip()) for p in SPEC_PREFIXES + [x for x in extra if x.strip()])
    return re.compile(
        rf"\b(?:{names})[ -]?\d[\w.\-/]*|§\s?\d[\w.]*|\b[A-Z]{{2,6}}-\d{{1,5}}\b|\bAct\s+of\s+\d{{4}}\b|"
        r"\b(?:HIPAA|GDPR|CCPA|COPPA|FERPA)\b")


SPEC = spec_pattern()
QUOTE = re.compile(r'"([^"]{2,800}?)"')
ACRONYM = re.compile(r"\b[A-Z][A-Z0-9]{1,5}s?\b")
COMMON_ACRONYMS = {
    "US", "USA", "UK", "EU", "UN", "CEO", "CFO", "CTO", "COO", "VP", "FAQ", "PDF", "URL", "TV", "AM", "PM",
    "OK", "ID", "AI", "IT", "HR", "PR", "USD", "EUR", "GBP", "DIY", "ASAP", "ATM", "GPS", "DNA", "HTML",
    "CSS", "API", "APIS", "APP", "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII", "AD", "BC", "PS",
    "TBD", "NA", "FYI", "PC", "DVD", "USB", "WIFI", "SMS", "PIN", "NASA", "FBI", "CIA", "IRS", "NYC", "LA",
    "H1", "H2", "H3", "H4", "Q1", "Q2", "Q3", "Q4", "B2B", "B2C", "CTA", "SEO", "KPI", "ROI", "CRM", "SAAS",
}
ABBREV = re.compile(
    r"\b(?:Mr|Mrs|Ms|Dr|Prof|Inc|Ltd|Corp|vs|etc|St|Jr|Sr|approx|est|Fig|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|"
    r"Sept|Oct|Nov|Dec)\.|\bNo\.(?=\s?\d)|\b(?:e\.g|i\.e|a\.m|p\.m|U\.S|U\.K)\.?")
BOUNDARY = re.compile(r"[.!?]+[\"')\]]*\s+(?=[\"'(\[]?[A-Z0-9$€£])")
MARKER = re.compile(r"^\s*(?:(?:#{1,6}|[-*+•]|\d+[.)]|>)\s+)+")
SCALE = {"k": 1e3, "thousand": 1e3, "hundred": 1e2, "million": 1e6, "bn": 1e9, "billion": 1e9, "trillion": 1e12}
HEDGE = re.compile(r"\b(?:about|around|roughly|nearly|almost|approximately|over|more\s+than|up\s+to|"
                   r"close\s+to|some|at\s+least|just\s+under|under)\b|~", re.IGNORECASE)
NOUN_SKIP = {
    "and", "or", "to", "in", "on", "at", "the", "per", "for", "from", "with", "by", "than", "is", "are",
    "was", "were", "has", "have", "had", "more", "less", "times", "that", "this", "but", "when", "while",
    "after", "before", "since", "until", "will", "can", "could", "would", "should", "not", "its", "our",
    "their", "you", "your", "they", "she", "his", "her", "who", "which", "increase", "decrease", "drop",
    "rise", "growth", "jump", "gain", "fall", "boost", "reduction", "higher", "lower", "faster", "slower",
}


def blank_code(text):
    """Blank out fenced code so commands and samples are not read as claims. Line numbers stay."""
    out, fenced = [], False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            fenced = not fenced
            out.append("")
        else:
            out.append("" if fenced else line)
    return "\n".join(out)


def sentences(text):
    """Return [(line_number, sentence)] in order. Headings, list items, table rows, and quoted
    lines each start a new block, so a sentence never runs across them."""
    blocks, cur = [], []
    pieces = []
    for n, raw in enumerate(text.split("\n"), 1):
        parts = raw.split(BREAK)
        for i, part in enumerate(parts):
            pieces.append((n, part, i < len(parts) - 1))
    for n, line, ends_block in pieces:
        starts = bool(re.match(r"^\s*(?:#{1,6}\s|[-*+•]\s|\d+[.)]\s|>|\|)", line))
        if not line.strip():
            if cur:
                blocks.append(cur)
                cur = []
            continue
        if starts and cur:
            blocks.append(cur)
            cur = []
        cur.append((n, MARKER.sub("", line).strip()))
        if ends_block or re.match(r"^\s*(?:#{1,6}\s|\|)", line):
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)

    out = []
    for block in blocks:
        joined, starts_at = "", []
        for n, t in block:
            if joined:
                joined += " "
            starts_at.append((len(joined), n))
            joined += t
        guarded = ABBREV.sub(lambda m: m.group(0).replace(".", "\x00"), joined)
        pos = 0
        cuts = [m.end() for m in BOUNDARY.finditer(guarded)] + [len(joined)]
        for end in cuts:
            s = joined[pos:end].strip()
            if s and re.search(r"\w", s):
                lead = pos + (len(joined[pos:end]) - len(joined[pos:end].lstrip()))
                line = [n for off, n in starts_at if off <= lead][-1]
                out.append((line, s))
            pos = end
    return out


def strip_links(s):
    """Sentence text with link addresses removed, so numbers inside an address are not counted."""
    s = LINK_MD.sub(lambda m: m.group(1), s)
    return LINK_BARE.sub("", s)


def numbers_in(s):
    """Return (numbers, years): amounts with their unit, and bare four-digit years apart."""
    nums, years = [], []
    named = [(m.start(), m.end()) for m in SPEC.finditer(s)]  # the 2 in "SOC 2" is a name, not an amount
    for m in NUM.finditer(s):
        if any(a <= m.start() < b for a, b in named):
            continue
        tok = m.group(0).strip().rstrip(",")
        if YEAR.match(tok):
            years.append(tok)
        elif tok:
            nums.append(tok)
    return nums, years


def signals(sentence, watch):
    """Return a list of 'kind: what was seen' for one sentence."""
    s = strip_links(sentence)
    found = []
    nums, _years = numbers_in(s)
    if nums:
        found.append("number " + ", ".join(dict.fromkeys(nums)))
    words = [m.group(0) for m in AMOUNT_WORDS.finditer(s)]
    if words:
        found.append("amount in words " + ", ".join(dict.fromkeys(w.lower() for w in words)))
    dates = [m.group(0) for m in DATE.finditer(s)]
    if dates:
        found.append("date " + ", ".join(dict.fromkeys(dates)))
    for label, rx in (("time-sensitive wording", TIME_WORDS), ("absolute", ABSOLUTE),
                      ("comparison or superlative", COMPARE), ("named or implied source", SOURCE),
                      ("cause or sequence", CAUSE), ("product or status claim", STATUS),
                      ("standard, law, or spec", SPEC)):
        hits = [re.sub(r"\s+", " ", m.group(0)).strip() for m in rx.finditer(s)]
        if hits:
            shown = list(dict.fromkeys(h if label == "standard, law, or spec" else h.lower() for h in hits))[:4]
            found.append(f'{label} "' + '", "'.join(shown) + '"')
    low = s.lower()
    hit = [w for w in watch if w and w.lower() in low]
    if hit:
        found.append('house watch phrase "' + '", "'.join(hit) + '"')
    return found


def to_value(num, unit):
    v = float(num.replace(",", "").lstrip("$€£ "))
    return v * SCALE.get((unit or "").lower(), 1)


def fmt(v):
    if abs(v - round(v)) < 1e-9:
        return f"{int(round(v)):,}"
    return f"{v:,.2f}".rstrip("0").rstrip(".")


NUM_PART = r"[$€£]?\d[\d,]*(?:\.\d+)?"
SCALE_PART = r"%|percent|k\b|million|billion|trillion|thousand|bn\b"
FROM_TO = re.compile(
    rf"\bfrom\s+(?:\w+\s+){{0,2}}?(?P<a>{NUM_PART})\s?(?P<au>{SCALE_PART})?(?:\s+[A-Za-z][\w'-]*){{0,5}}?\s+to\s+"
    rf"(?:\w+\s+){{0,2}}?(?P<b>{NUM_PART})\s?(?P<bu>{SCALE_PART})?", re.IGNORECASE)
OF = re.compile(r"(?<![\w.,$])(?P<a>\d[\d,]*)\s+(?:out\s+)?of\s+(?:the\s+|all\s+|our\s+)?(?P<b>\d[\d,]*)(?![\w%.]|,\d)",
                re.IGNORECASE)
PCT = re.compile(r"(?<![\w.,])(\d[\d,]*(?:\.\d+)?)\s?(?:%|percent\b)(?!age)", re.IGNORECASE)
POINTS = re.compile(r"(?<![\w.,])(\d+(?:\.\d+)?)\s?(?:%|percent(?:age)?)?[\s-]*points?\b", re.IGNORECASE)
TIMES = re.compile(r"(?<![\w.,])(\d+(?:\.\d+)?)\s?(?:x\b|times\b|-?fold\b)", re.IGNORECASE)
WORD_TIMES = [(r"\bdoubl(?:e|ed|es|ing)\b|\btwice\b|\btwofold\b", 2.0), (r"\btripl(?:e|ed|es|ing)\b|\bthreefold\b", 3.0),
              (r"\bquadrupl(?:e|ed|es|ing)\b|\bfourfold\b", 4.0), (r"\bhalved\b|\bhalf\b|\bhalves\b", 0.5),
              (r"\btenfold\b", 10.0)]


def near(stated, real, hedged):
    """Is a stated figure a fair rounding of the real one?"""
    tol = 0.5 if abs(stated - round(stated)) < 1e-9 else 0.05
    if hedged:
        tol = max(tol, 2.0, abs(real) * 0.1)
    return abs(stated - real) <= tol + 1e-9


def arithmetic(line, sentence):
    """Recompute what the sentence lets us recompute. Returns [(verdict, text)], verdict OK/MISMATCH/CHECK."""
    s = strip_links(sentence)
    out = []
    for m in FROM_TO.finditer(s):
        au, bu = (m.group("au") or "").lower(), (m.group("bu") or "").lower()
        both_pct = au in ("%", "percent") and bu in ("%", "percent") or (not au and bu in ("%", "percent"))
        try:
            a_raw = float(m.group("a").replace(",", "").lstrip("$€£"))
            if both_pct:
                a, b = a_raw, float(m.group("b").replace(",", "").lstrip("$€£"))
            else:
                a_unit = au or (bu if a_raw < 1000 else "")
                a, b = to_value(m.group("a"), a_unit), to_value(m.group("b"), bu)
        except ValueError:
            continue
        if a == 0:
            out.append(("CHECK", f'L{line} "{m.group(0).strip()}": starts from zero, so no percent change can be worked out.'))
            continue
        change, ratio = (b - a) / a * 100, b / a
        rest = s[:m.start()] + " " + s[m.end():]
        hedged = bool(HEDGE.search(s))
        facts = f"{fmt(a)} to {fmt(b)} is {change:+.1f}% ({ratio:.2f} times the start)"
        if both_pct:
            facts = (f"{fmt(a)}% to {fmt(b)}% is {b - a:+.1f} percentage points, "
                     f"which is {change:+.1f}% in relative terms")
        stated = []
        pts = [float(x.group(1)) for x in POINTS.finditer(rest)]
        for p in pts:
            ok = both_pct and near(p, abs(b - a), hedged)
            stated.append((ok, f"{fmt(p)} points"))
        for x in PCT.finditer(rest):
            p = float(x.group(1).replace(",", ""))
            if any(abs(p - q) < 1e-9 for q in pts):
                continue
            ok = near(p, abs(change), hedged)
            note = ""
            if not ok and both_pct and near(p, abs(b - a), hedged):
                note = " (that figure is the gap in percentage points, not a percent change)"
            elif not ok and near(p, ratio * 100, hedged):
                note = " (that figure is the end value as a percent of the start, not the increase)"
            stated.append((ok, f"{fmt(p)}%{note}"))
        for x in TIMES.finditer(rest):
            t = float(x.group(1))
            ok = abs(t - ratio) <= ratio * (0.15 if hedged else 0.05) or (ratio < 1 and abs(t - 1 / ratio) <= (1 / ratio) * 0.1)
            stated.append((ok, f"{fmt(t)}x"))
        for rx, t in WORD_TIMES:
            w = re.search(rx, rest, re.IGNORECASE)
            if w:
                ok = abs(t - ratio) <= t * (0.15 if hedged else 0.05)
                stated.append((ok, f'"{w.group(0)}"'))
        if not stated:
            out.append(("CHECK", f"L{line} {facts}. The sentence gives no figure for the change; use this if one is added."))
        for ok, what in stated:
            out.append(("OK" if ok else "MISMATCH", f"L{line} {facts}. The sentence says {what}."))
    for m in OF.finditer(s):
        try:
            a, b = float(m.group("a").replace(",", "")), float(m.group("b").replace(",", ""))
        except ValueError:
            continue
        if b == 0 or a > b:
            continue
        real = a / b * 100
        rest = s[:m.start()] + " " + s[m.end():]
        for x in PCT.finditer(rest):
            p = float(x.group(1).replace(",", ""))
            ok = near(p, real, bool(HEDGE.search(s)))
            out.append(("OK" if ok else "MISMATCH",
                        f"L{line} {fmt(a)} of {fmt(b)} is {real:.1f}%. The sentence says {fmt(p)}%."))
    return out


QUANTITY = re.compile(
    rf"(?<![\w.,/#-])(?P<num>[$€£]?\d[\d,]*(?:\.\d+)?)\s?(?P<unit>%|percent\b|million\b|billion\b|trillion\b|thousand\b|k\b)?"
    r"\s+(?:(?:of|a|an|per|the|our|all|new|active|paying|monthly|daily|total)\s+){0,3}(?P<noun>[A-Za-z][A-Za-z-]{2,})")


def quantities(sents):
    """Group number + noun pairs by noun. Returns {label: [(value_text, line)]} for nouns with 2+ different values."""
    seen = {}
    for line, sentence in sents:
        s = strip_links(sentence)
        for m in QUANTITY.finditer(s):
            num, unit, noun = m.group("num").rstrip(","), (m.group("unit") or "").lower(), m.group("noun").lower()
            if noun in NOUN_SKIP or YEAR.match(num):
                continue
            if noun.endswith("s") and not noun.endswith("ss") and len(noun) > 3:
                noun = noun[:-1]
            money = num[0] in "$€£"
            pct = unit in ("%", "percent")
            label = ("percent of " if pct else "") + noun + (" (money)" if money else "")
            try:
                value = float(num.replace(",", "").lstrip("$€£")) * (1 if pct else SCALE.get(unit, 1))
            except ValueError:
                continue
            shown = num + ("%" if pct else (" " + unit if unit else ""))
            seen.setdefault(label, []).append((value, shown, line))
    out = {}
    for label, items in seen.items():
        if len({round(v, 6) for v, _, _ in items}) > 1:
            out[label] = [(shown, line) for _, shown, line in items]
    return out


def quoted(text):
    """Return [(line, passage, words)] for text inside double quotes and for quoted blocks ('> ' lines)."""
    out = []
    for m in QUOTE.finditer(text):
        body = m.group(1)
        if "\n\n" in body or not re.search(r"[A-Za-z]", body):
            continue
        body = re.sub(r"\s+", " ", body).strip()
        out.append((text.count("\n", 0, m.start()) + 1, body, len(body.split())))
    block, start = [], 0
    for n, line in enumerate(text.split("\n") + [""], 1):
        q = re.match(r"^\s*>\s?(.*)$", line)
        if q and q.group(1).strip():
            if not block:
                start = n
            block.append(q.group(1).strip())
        elif block:
            body = re.sub(r"\s+", " ", " ".join(block)).strip().strip('"')
            if not any(body == b for _, b, _ in out):
                out.append((start, body, len(body.split())))
            block = []
    return sorted(out)


def acronyms(text, known):
    """Return [(acronym, first_line)] for acronyms not spelled out where they first appear."""
    skip = COMMON_ACRONYMS | {k.upper() for k in known}
    first = {}
    for n, line in enumerate(text.split("\n"), 1):
        letters = re.sub(r"[^A-Za-z]", "", line)
        if len(letters) > 3 and letters.isupper():
            continue  # a line in capitals is styling, not acronyms
        for m in ACRONYM.finditer(line):
            tok = m.group(0)
            base = tok[:-1] if tok.endswith("s") and tok[:-1].isupper() else tok
            if base in first or base.upper() in skip or tok.upper() in skip or base.isdigit():
                continue
            before, after = line[:m.start()], line[m.end():]
            spelled = bool(re.search(r"\(\s*$", before) and re.match(r"\s*\)", after)) or bool(
                re.match(r"\s*\((?:[A-Za-z][\w'-]*[\s,]*){2,}\)", after)) or bool(
                re.match(r"\s*(?:,\s*(?:or|short for)|stands for|means|is short for)\s", after))
            first[base] = (n, spelled)
    return [(a, n) for a, (n, spelled) in first.items() if not spelled]


def build(text, settings):
    global SPEC
    SPEC = spec_pattern(settings.get("standard_prefixes", []))
    text = blank_code(text.translate(CURLY_TO_STRAIGHT))
    sents = sentences(text)
    text = text.replace(BREAK, " ")
    rows = []
    for line, s in sents:
        sig = signals(s, settings["watch_phrases"])
        if sig:
            rows.append({"line": line, "sentence": s, "signals": sig})
    links = []
    for line, anchor, url in find_links(text):
        host = host_of(url)
        note = ""
        if any(domain_matches(host, d) for d in settings["not_citable_domains"]):
            note = "house rules: not accepted as a citation. Find the original it reports on."
        elif any(domain_matches(host, d) for d in settings["own_domains"]):
            note = "own site: a link here is a claim, not proof."
        links.append({"line": line, "text": anchor, "url": url, "note": note})
    sums = []
    for line, s in sents:
        sums += [{"verdict": v, "text": t} for v, t in arithmetic(line, s)]
    same = quantities(sents)
    quotes = quoted(text)
    return {
        "sentences_total": len(sents),
        "rows": rows,
        "quotes": [{"line": n, "text": q, "words": w} for n, q, w in quotes],
        "links": links,
        "different_numbers": [{"thing": k, "values": [{"value": v, "line": n} for v, n in vals]} for k, vals in same.items()],
        "arithmetic": sums,
        "acronyms": [{"acronym": a, "line": n} for a, n in acronyms(text, settings["known_acronyms"])],
    }


def render(data, name):
    rows, total = data["rows"], data["sentences_total"]
    L = [f"# Claims worksheet: {name}", ""]
    if not total:
        return "\n".join(L + ["The draft is empty: nothing to check."]) + "\n"
    L.append(f"{total} sentence(s). {len(rows)} carry a signal the script can see and are listed below.")
    if total - len(rows):
        L.append(f"The other {total - len(rows)} still need a read: the script cannot see a claim about how something "
                 "works, who did what, or what was left out.")
    L += ["Each listed sentence may hold several claims. Split them, one per line, in the claim list.", ""]
    L.append("## Sentences to check")
    if not rows:
        L.append("None found by the script. Read the draft sentence by sentence.")
    for r in rows:
        L.append(f"L{r['line']}  {' | '.join(r['signals'])}")
        L.append(f"    > {r['sentence']}")
    L += ["", "## Quoted passages"]
    if not data["quotes"]:
        L.append("None.")
    for q in data["quotes"]:
        kind = "" if q["words"] >= 4 else "  (short: may be a title or a term, not a quotation)"
        L.append(f'L{q["line"]}  "{q["text"]}"{kind}')
    if data["quotes"]:
        L.append("Each needs its source, word for word. With the source saved as a text file, run quotes.py.")
    L += ["", "## Links"]
    if not data["links"]:
        L.append("None.")
    for k in data["links"]:
        L.append(f'L{k["line"]}  "{k["text"]}" -> {k["url"]}' + (f'\n    ! {k["note"]}' if k["note"] else ""))
    if data["links"]:
        L.append("Open and read each one. A page that loads is not a pass: it must be the right page and say what the sentence says.")
    L += ["", "## Same thing, different numbers"]
    if not data["different_numbers"]:
        L.append("None found.")
    for d in data["different_numbers"]:
        L.append(f'{d["thing"]}: ' + "; ".join(f'{v["value"]} (L{v["line"]})' for v in d["values"]))
    if data["different_numbers"]:
        L.append("These may be different things that share a word. Check each pair.")
    L += ["", "## Arithmetic"]
    if not data["arithmetic"]:
        L.append("Nothing the script could recompute. Percentages, totals, and multiples still need a check by hand.")
    for a in data["arithmetic"]:
        L.append(f'{a["verdict"]:<9}{a["text"]}')
    L += ["", "## Acronyms not spelled out at first use"]
    if not data["acronyms"]:
        L.append("None found.")
    else:
        L.append(", ".join(f'{a["acronym"]} (L{a["line"]})' for a in data["acronyms"]))
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Pull the checkable parts of a draft into a claims worksheet.")
    ap.add_argument("file", nargs="?", help="the draft (text, Markdown, or HTML); reads stdin when omitted")
    ap.add_argument("--out", metavar="FILE", help="write the worksheet to this file instead of printing it")
    ap.add_argument("--json", action="store_true", help="output JSON instead of a readable worksheet")
    ap.add_argument("--config", help="a house-rules JSON file (see the top of this script)")
    ap.add_argument("--project", metavar="DIR", help="the project folder whose .claude/house-rules/fact-check.json applies (default: the current folder)")
    ap.add_argument("--watch", action="append", default=[], metavar="PHRASE", help="a phrase that always gets its sentence listed; repeatable")
    ap.add_argument("--not-citable", action="append", default=[], metavar="DOMAIN", help="a site that may not be used as a citation; repeatable")
    ap.add_argument("--own-domain", action="append", default=[], metavar="DOMAIN", help="one of your own sites; repeatable")
    ap.add_argument("--known-acronym", action="append", default=[], metavar="ACRONYM", help="an acronym that never needs spelling out; repeatable")
    ap.add_argument("--standard-prefix", action="append", default=[], metavar="PREFIX", help="a prefix your field uses for numbered standards (NFPA for \"NFPA 70\"); repeatable")
    a = ap.parse_args(argv)

    settings = load_settings(ME, a.config, a.project)
    settings["watch_phrases"] += a.watch
    settings["not_citable_domains"] += a.not_citable
    settings["own_domains"] += a.own_domain
    settings["known_acronyms"] += a.known_acronym
    settings["standard_prefixes"] += a.standard_prefix

    text = read_text(ME, a.file or "-", "draft", keep_breaks=True)

    data = build(text, settings)
    name = os.path.basename(a.file) if a.file and a.file != "-" else "pasted text"
    body = json.dumps(data, ensure_ascii=False, indent=1) + "\n" if a.json else render(data, name)
    bad_sums = sum(1 for x in data["arithmetic"] if x["verdict"] == "MISMATCH")
    bad_links = sum(1 for k in data["links"] if k["note"].startswith("house rules"))
    if a.out:
        try:
            with open(a.out, "w", encoding="utf-8") as f:
                f.write(body)
        except OSError as e:
            fail(ME, f"cannot write {a.out}: {e.strerror}")
        print(f"worksheet written: {a.out} ({len(data['rows'])} sentence(s) to check, {len(data['quotes'])} quoted, "
              f"{len(data['links'])} link(s), {bad_sums} arithmetic mismatch(es), {bad_links} link(s) the house rules reject)")
    else:
        sys.stdout.write(body)
    return EXIT_FOUND if (bad_sums or bad_links) else EXIT_OK


if __name__ == "__main__":
    run(ME, main)
