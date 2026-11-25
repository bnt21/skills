#!/usr/bin/env python3
"""Check a repurposing plan, then write it as a spreadsheet file (CSV) and a Markdown file.

    python3 plan.py check plan.json --source source.txt
    python3 plan.py build plan.json --source source.txt --out FOLDER [--name my-post] [--split]
    python3 plan.py count x-post draft.txt        count the way the platform counts (or pipe the text in)
    python3 plan.py limits                         print the limits in force after house rules

Exit code 0: every check passed (build wrote the files). 1: the plan has problems, listed one per
line, and build wrote nothing. 2: the script could not run as asked; the reason is on one line.
Python 3 standard library only. Nothing is sent anywhere.

THE PLAN FILE (plan.json)

    {
      "title": "How we cut onboarding from two weeks to two days",
      "source_url": "https://example.com/blog/onboarding",       optional
      "day0": "2026-03-02",                                      optional: the publish date; adds real dates
      "ideas": [
        {"id": "A", "kind": "main", "idea": "Onboarding now takes two days, down from two weeks."},
        {"id": "B", "kind": "step", "idea": "Data import runs by itself overnight."}
      ],
      "items": [ ...one object per row, see below... ],
      "skipped": [{"format": "glossary", "reason": "The post introduces no new terms."}],
      "settings": {"handles": ["@northwind"]}                    optional: house rules given in the chat
    }

Every format on the checklist (see "formats" under SETTINGS) must appear in "items" or in "skipped".

An item:

    {"format": "x-post",            a built-in format (below) or any name of your own
     "idea": "B",                   the id of the idea it carries
     "account": "@northwind",       who posts it, or the channel ("Newsletter")
     "pattern": "scenario",         social posts only: the post shape. An item with a pattern is a social post
     "day": 3,                      days after publish day (0 = publish day, -7 = a week before). Optional
     "hook": "the opening line or the angle, in one line",
     "draft": "...",                optional: leave out for a plan-only row. Shapes per format are below
     "reply": "Full write-up: https://example.com/blog/onboarding",     the reply that carries the link
     "media": "None",               or what the image or video shows
     "priority": "now",             now | if-resourced
     "audience": "Finance leads",   optional
     "post_as": "Dana Reyes",       optional: whose name it goes out under
     "notes": "",
     "confirmed": ["40%"],          numbers, quotes, or handles the user confirmed that are not in the source
     "limit": 300}                  own formats only: a character limit to count the draft against

Draft shapes for the built-in formats:

    x-post         "text"
    x-thread       ["first post", "second post", "third post"]
    linkedin-post  "text"
    email          {"subject": "...", "preview": "...", "body": "paragraphs separated by blank lines", "from": "..."}
    short-video    "lines that start with [VISUAL], [SPOKEN], or [ON-SCREEN TEXT]"
    slides         [{"title": "...", "bullets": ["..."], "notes": "..."}]
    glossary       {"term": "...", "definition": "...", "example": "...", "status": "new" or "update"}
    help-article   {"title": "...", "prerequisites": ["..."], "sections": ["..."]}
    ad             {"headline": "...", "body": "...", "visual": "...", "platform": "google-search"}
                   platform is optional: google-search, linkedin, or meta
    outreach       {"connection": ["..."], "follow_up": ["..."], "email": "..."}
    engagement     no draft. Needs "category", "mechanic", and "description"
    big-idea       no draft. Needs "category", "description", "connection", "effort" (Low, Medium, High),
                   "priority" (P1, P2, P3), and optionally "assets"

SETTINGS (house rules, optional). Read from, in this order, later ones winning:
    ~/.claude/house-rules/repurpose.json      personal
    ./.claude/house-rules/repurpose.json      the current project (or the folder given with --project)
    --config FILE                             an explicit file
    "settings" inside plan.json               rules given in the conversation
Keys:
    "formats":        ["x-thread", "linkedin-post"]   the checklist: each must be produced or skipped with a reason
    "limits":         {"x_post_target": 200}          any of the names printed by `plan.py limits`
    "account_targets": {"@northwindapp": 200}         a target length for one account's short posts
    "link_placement": "any"                           stop requiring links in the reply ("reply" by default)
    "em_dash":        "allow"                         stop flagging em dashes ("flag" by default)
    "handles":        ["@northwind"]                  handles that may appear in drafts
    "also_flag":      ["synergy"]                     extra words to flag in drafts
    "pattern_max":    2                               how many times one post pattern may be used
    "per_account_per_day": 1                          posts one account may carry on one day
"""
import argparse
import csv
import datetime
import json
import os
import re
import sys
import unicodedata

EXIT_OK, EXIT_PROBLEMS, EXIT_FAILED = 0, 1, 2

# name: (value, where it comes from). "platform" limits were read from the platform's own help or
# developer pages in November 2026. "default" values are working defaults, not platform rules.
LIMITS = {
    "x_post": (280, "platform: X counts a link as 23 characters and an emoji as 2"),
    "x_post_target": (250, "default: the length to aim under for a short post"),
    "thread_posts": ([3, 5], "default"),
    "linkedin_post": (3000, "platform: LinkedIn posts"),
    "linkedin_words": ([150, 300], "default: the top is a ceiling; the floor applies only to a long source"),
    "linkedin_floor_source_words": (600, "default: a source at least this long is expected to fill the floor"),
    "hashtags": (3, "default: per post"),
    "email_subject_words": (5, "default: fewer than 6 words"),
    "email_preview": ([40, 90], "default: characters"),
    "email_paragraphs": ([3, 5], "default"),
    "video_seconds": ([30, 60], "default: YouTube accepts Shorts up to 180 seconds"),
    "video_words_per_second": (2.5, "default: speaking pace used to estimate length"),
    "slides": ([3, 5], "default"),
    "slide_bullets": ([3, 4], "default"),
    "glossary_sentences": (2, "default: sentences in a definition"),
    "help_sections": ([3, 5], "default"),
    "ad_headline": (30, "platform: Google responsive search ad headline; the default for any ad"),
    "ad_body": (90, "platform: Google responsive search ad description; the default for any ad"),
    "ad_linkedin_intro": (150, "platform: LinkedIn cuts introductory text off after this (3,000 is the cap)"),
    "ad_meta_primary": (150, "platform: Meta recommends 50 to 150 characters of primary text"),
    "ad_meta_headline": (27, "platform: Meta's recommended headline length"),
    "invite_note": (200, "platform: LinkedIn invitation note"),
    "social_posts": ([8, 15], "default: short social posts in a full plan"),
    "engagement_ideas": ([3, 5], "default"),
    "big_ideas": ([4, 6], "default"),
}
DEFAULTS = {
    "formats": ["x-thread", "x-post", "linkedin-post", "email", "short-video", "slides", "glossary",
                "help-article", "ad", "outreach"],
    "limits": {},
    "account_targets": {},
    "link_placement": "reply",
    "em_dash": "flag",
    "handles": [],
    "also_flag": [],
    "pattern_max": 2,
    "per_account_per_day": 1,
}
LABELS = {"x-thread": "X thread", "x-post": "X post", "linkedin-post": "LinkedIn post", "email": "Email",
          "short-video": "Short video script", "slides": "Slide outline", "glossary": "Glossary entry",
          "help-article": "Help article outline", "ad": "Ad copy", "outreach": "Outreach templates",
          "engagement": "Engagement idea", "big-idea": "Bigger idea"}
HYPE = ["revolutionary", "game-changing", "game changer", "cutting-edge", "world-class", "best-in-class",
        "next-level", "unleash", "supercharge", "to the moon", "mind-blowing"]
LEANS = re.compile(r"\b(as (we |i )?(mentioned|discussed|covered|explained|said|noted)|"
                   r"(in|from) (the|our|my) (post|article|blog|piece) above|see above|as (the|our) (post|article|blog) "
                   r"(says|explains|shows|notes)|earlier in (the|this) (post|article|piece)|as you (read|saw))\b", re.I)
BAIT = re.compile(r"\b((like|retweet|repost|share|follow) if you\b|tag (a|two|three|\d+) friends?\b|"
                  r"(smash|hit) (that|the) like\b)", re.I)
RISKY = re.compile(r"\b(home address|where you live|your (address|location|salary|income|balance|net worth|password|"
                   r"diagnosis)|how much (you|do you) (earn|make|own|have)|photo of your (home|house|desk|office|"
                   r"setup|kids|children|badge|id)|show (us )?your (home|house|desk|office|setup|badge|id))\b", re.I)
URL_RE = re.compile(r"https?://[^\s<>\"']+|(?<![@\w.])(?:[a-z0-9-]+\.)+(?:com|org|net|io|co|ai|app|dev|edu|gov|me|ly|us|uk)"
                    r"\b(?:/[^\s<>\"']*)?", re.I)
NUM_RE = re.compile(r"(?<![\w.,])\$?\d[\d,]*(?:\.\d+)?%?")
WORD_NUMS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
             "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12", "twenty": "20",
             "thirty": "30", "forty": "40", "fifty": "50", "hundred": "100", "thousand": "1000"}
EMPTY_REASONS = {"not applicable here", "not applicable to this", "no reason given", "to be decided", "to be determined",
                 "reason goes here", "skip for now", "skip this one", "skipped for now", "does not apply", "does not apply here",
                 "not needed here", "not needed for this", "lorem ipsum dolor"}
# Characters that can make a spreadsheet read a cell as a formula, from OWASP's CSV Injection page:
# = + - @, tab, carriage return, line feed, and the full-width forms of the first four.
FORMULA_STARTS = "=+-@\t\r\n\uff1d\uff0b\uff0d\uff20"
TEXT_FIELDS = ("idea", "account", "pattern", "hook", "reply", "media", "audience", "post_as", "notes", "category",
               "mechanic", "description", "connection", "assets", "effort")
SETTINGS_HELP = "the keys are listed at the top of scripts/plan.py"


class Stop(Exception):
    """The script cannot run as asked. Carries the one line to print."""


def read_text(path, what):
    try:
        return open(path, encoding="utf-8").read()
    except OSError as e:
        raise Stop(f"cannot read {what} {path}: {e.strerror or e}")
    except UnicodeDecodeError:
        raise Stop(f"{what} {path} is not plain text (UTF-8); save it as plain text and try again")


def read_json(path, what):
    text = read_text(path, what)
    try:
        return json.loads(text)
    except ValueError as e:
        raise Stop(f"{what} {path} is not valid JSON ({e})")


def load_settings(config=None, project=None, plan=None):
    s = json.loads(json.dumps(DEFAULTS))
    if project and not os.path.isdir(project):
        raise Stop(f"project folder not found: {project}")
    layers = []
    for p in (os.path.expanduser("~/.claude/house-rules/repurpose.json"),
              os.path.join(project or os.getcwd(), ".claude", "house-rules", "repurpose.json")):
        if os.path.isfile(p):
            layers.append((p, read_json(p, "house-rules file")))
    if config:
        if not os.path.isfile(config):
            raise Stop(f"settings file not found: {config}")
        layers.append((config, read_json(config, "settings file")))
    if plan is not None and plan.get("settings") is not None:
        layers.append(('"settings" in the plan file', plan["settings"]))
    for where, data in layers:
        if not isinstance(data, dict):
            raise Stop(f"{where} must hold one JSON object; {SETTINGS_HELP}")
        for k, v in data.items():
            if k not in DEFAULTS:
                raise Stop(f"unknown setting {k!r} in {where}; known settings: {', '.join(DEFAULTS)}")
            want = DEFAULTS[k]
            if isinstance(want, list):
                if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                    raise Stop(f"setting {k!r} in {where} must be a list of text values")
                s[k] = list(v) if k == "formats" else s[k] + [x for x in v if x not in s[k]]
            elif k == "account_targets":
                if not isinstance(v, dict) or not all(isinstance(n, int) and not isinstance(n, bool) and n > 0 for n in v.values()):
                    raise Stop(f"setting 'account_targets' in {where} must be an object such as {{\"@northwindapp\": 200}}")
                s[k].update({str(name).lower(): n for name, n in v.items()})
            elif isinstance(want, dict):
                if not isinstance(v, dict):
                    raise Stop(f"setting 'limits' in {where} must be an object such as {{\"x_post_target\": 200}}")
                for name, val in v.items():
                    if name not in LIMITS:
                        raise Stop(f"unknown limit {name!r} in {where}; run `plan.py limits` for the names")
                    ref = LIMITS[name][0]
                    ok = (isinstance(val, list) and len(val) == 2 and all(isinstance(x, (int, float)) for x in val)
                          and val[0] <= val[1]) if isinstance(ref, list) else \
                         (isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0)
                    if not ok:
                        shape = "a [low, high] pair" if isinstance(ref, list) else "a number above 0"
                        raise Stop(f"limit {name!r} in {where} must be {shape}")
                    s["limits"][name] = val
            elif isinstance(want, int):
                if not isinstance(v, int) or isinstance(v, bool) or v < 1:
                    raise Stop(f"setting {k!r} in {where} must be a whole number, 1 or more")
                s[k] = v
            else:
                allowed = {"link_placement": ("reply", "any"), "em_dash": ("flag", "allow")}[k]
                if v not in allowed:
                    raise Stop(f"setting {k!r} in {where} must be one of: {', '.join(allowed)}")
                s[k] = v
    return s


def lim(s, name):
    return s["limits"].get(name, LIMITS[name][0])


# ---------- counting ----------

def _x_weight(text):
    """Weighted length the way X counts: most Latin text 1, everything else 2, an emoji sequence 2.
    The one-character ranges are the ones in the open twitter-text configuration X's own page points to."""
    n, joined, flag_open = 0, False, False
    for ch in text:
        c = ord(ch)
        if c == 0x200D:                      # zero-width joiner: the next emoji belongs to this one
            joined = True
            continue
        if c in (0xFE0E, 0xFE0F) or 0x1F3FB <= c <= 0x1F3FF or 0xE0020 <= c <= 0xE007F:
            continue                         # variation selectors, skin tones, tag characters
        if joined:
            joined = False
            continue
        if 0x1F1E6 <= c <= 0x1F1FF:          # a flag is two regional letters and counts once
            flag_open = not flag_open
            if not flag_open:
                continue
        else:
            flag_open = False
        one = c <= 4351 or 8192 <= c <= 8205 or 8208 <= c <= 8223 or 8242 <= c <= 8247
        n += 1 if one else 2
    return n


def x_len(text):
    text = unicodedata.normalize("NFC", text)
    n, pos = 0, 0
    for m in URL_RE.finditer(text):
        n += _x_weight(text[pos:m.start()]) + 23
        pos = m.end()
    return n + _x_weight(text[pos:])


def words(text):
    return re.findall(r"[^\W_]+(?:['’.-][^\W_]+)*", text)


def sentences(text):
    return [x for x in re.split(r"(?<=[.!?])\s+", text.strip()) if x]


# ---------- reading an item ----------

def strings(v):
    if isinstance(v, str):
        return [v]
    if isinstance(v, list):
        return [s for x in v for s in strings(x)]
    if isinstance(v, dict):
        return [s for k, x in v.items() if k not in ("platform", "status") for s in strings(x)]
    return []


def render(draft):
    """A draft of any shape as plain text for the files."""
    if isinstance(draft, str):
        return draft.strip()
    if isinstance(draft, list):
        if all(isinstance(x, dict) for x in draft):
            out = []
            for i, d in enumerate(draft, 1):
                lines = [f"Slide {i}: {d.get('title', '')}".rstrip()]
                lines += [f"- {b}" for b in strings(d.get("bullets", []))]
                if d.get("notes"):
                    lines.append(f"Notes: {render(d['notes'])}")
                out.append("\n".join(lines))
            return "\n\n".join(out)
        return "\n\n".join(f"[{i}/{len(draft)}]\n{render(x)}" for i, x in enumerate(draft, 1))
    if isinstance(draft, dict):
        out = []
        for k, v in draft.items():
            label = k.replace("_", " ").capitalize()
            if isinstance(v, list):
                out.append(f"{label}:\n" + "\n".join(f"{i}. {x if isinstance(x, str) else render(x)}" for i, x in enumerate(v, 1)))
            elif k == "body" and "subject" in draft:
                out.append("\n" + render(v))
            else:
                out.append(f"{label}: {render(v)}")
        return "\n".join(out).strip()
    return "" if draft is None else str(draft)


def label_of(fmt):
    return LABELS.get(fmt, fmt.replace("-", " ").capitalize())


def is_post(it):
    return bool(it.get("pattern")) or it.get("format") in ("x-post", "x-thread")


def section_of(it):
    f = it.get("format")
    return "Engagement" if f == "engagement" else "Bigger idea" if f == "big-idea" else \
        "Post" if is_post(it) else "Derivative"


def when_label(day):
    if day is None:
        return ""
    if day < 0:
        return f"{-day} day{'s' if day != -1 else ''} before"
    if day <= 1:
        return f"Day {day}"
    if day <= 7:
        return "Week 1"
    if day <= 14:
        return "Week 2"
    if day <= 28:
        return "Weeks 3-4"
    return f"Week {(day - 1) // 7 + 1}"


def opening(it):
    d = it.get("draft")
    first = d[0] if isinstance(d, list) and d and isinstance(d[0], str) else d if isinstance(d, str) else ""
    text = first or it.get("hook") or ""
    return " ".join(w.lower() for w in words(URL_RE.sub("", text))[:5])


def norm(text):
    t = text.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", t)


def bare_number(tok):
    t = tok.strip("$%").replace(",", "")
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return t


def char_cell(it, s):
    f, d = it.get("format"), it.get("draft")
    if d is None:
        return ""
    if f == "x-post" and isinstance(d, str):
        return f"{x_len(d)} of {lim(s, 'x_post')}"
    if f == "x-thread" and isinstance(d, list):
        return " / ".join(str(x_len(p)) for p in d if isinstance(p, str))
    if f == "ad" and isinstance(d, dict):
        return f"headline {len(str(d.get('headline', '')))}, body {len(str(d.get('body', '')))}"
    if f == "email" and isinstance(d, dict):
        return f"subject {len(words(str(d.get('subject', ''))))} words, preview {len(str(d.get('preview', '')))}"
    if f == "short-video" and isinstance(d, str):
        return f"about {spoken_seconds(d, s)} seconds spoken"
    if f == "linkedin-post" and isinstance(d, str):
        return f"{len(d)} characters, {len(words(d))} words"
    if isinstance(it.get("limit"), int) and isinstance(d, str):
        return f"{len(d)} of {it['limit']}"
    return ""


def spoken_seconds(script, s):
    spoken = " ".join(re.sub(r"^\s*\[SPOKEN[^\]]*\]", "", ln, flags=re.I) for ln in script.splitlines()
                      if re.match(r"\s*\[SPOKEN", ln, re.I))
    return round(len(words(spoken)) / lim(s, "video_words_per_second"))


# ---------- the checks ----------

def check(plan, s, source):
    """Return (problems, look_again). A problem blocks the build. A look-again line asks for a second read."""
    P, L = [], []
    if not isinstance(plan.get("title"), str) or not plan["title"].strip():
        P.append('the plan has no "title" (the source piece\'s title)')
    ideas = plan.get("ideas")
    if not isinstance(ideas, list) or not ideas:
        P.append('the plan has no "ideas": list the distinct ideas found in the source before planning rows')
        ideas = []
    idea_ids = set()
    for i, idea in enumerate(ideas, 1):
        if not isinstance(idea, dict) or not str(idea.get("id", "")).strip() or not str(idea.get("idea", "")).strip():
            P.append(f'idea {i} needs an "id" and an "idea" (one sentence)')
            continue
        if str(idea["id"]) in idea_ids:
            P.append(f'two ideas share the id {idea["id"]!r}')
        idea_ids.add(str(idea["id"]))
    if ideas and not any(isinstance(i, dict) and i.get("kind") == "main" for i in ideas):
        L.append('no idea is marked "kind": "main": every source has one main point, and the anchor piece carries it')

    items = plan.get("items")
    if not isinstance(items, list) or not items:
        P.append('the plan has no "items": each planned piece is one item')
        items = []
    skipped = plan.get("skipped") or []
    if not isinstance(skipped, list):
        P.append('"skipped" must be a list of {"format": ..., "reason": ...}')
        skipped = []
    have = {it.get("format") for it in items if isinstance(it, dict)}
    skip_names = set()
    for sk in skipped:
        if not isinstance(sk, dict) or not sk.get("format") or not str(sk.get("reason", "")).strip():
            P.append('every skipped format needs a "format" and a "reason" that names what the source lacks')
            continue
        reason = str(sk["reason"]).strip()
        if len(words(reason)) < 3 or " ".join(w.lower() for w in words(reason)) in EMPTY_REASONS:
            P.append(f'{label_of(str(sk["format"]))}: the skip reason "{reason[:40]}" does not say why. Write a few words '
                     f'that name what the source lacks ("The post introduces no new terms.")')
        skip_names.add(sk["format"])
        if sk["format"] in have:
            P.append(f'{label_of(sk["format"])} is both planned and skipped: pick one')
    for f in s["formats"]:
        if f not in have and f not in skip_names:
            P.append(f"{label_of(f)} ({f}) is neither planned nor skipped: every format on the checklist gets a "
                     f"row or a skip with its reason")

    src_norm = norm(source) if source else ""
    src_nums = set()
    if source:
        meta = " ".join(str(plan.get(k, "")) for k in ("title", "source_url", "day0"))
        src_nums = {bare_number(t) for t in NUM_RE.findall(source + " " + meta)}
        src_nums |= {d for w, d in WORD_NUMS.items() if re.search(rf"\b{w}\b", src_norm)}
    else:
        L.append("no --source was given, so numbers, quotes, and handles were not checked against the source")
    accounts = {str(it.get("account", "")).lower() for it in items if isinstance(it, dict)}
    known_handles = {h.lower() for h in s["handles"]} | accounts

    used_ideas, openings, patterns, cal = set(), {}, {}, []
    counts = {"post": 0, "engagement": 0, "big": 0}
    eng_cats, big_cats = {}, set()

    for n, it in enumerate(items, 1):
        if not isinstance(it, dict):
            P.append(f"item {n} in the plan must be an object with a format, an idea, and the fields listed at the top of plan.py")
            continue
        f = it.get("format")
        tag = f"row {it.get('_n', n)} ({label_of(f) if isinstance(f, str) and f else 'no format'})"
        if not isinstance(f, str) or not f:
            P.append(f'row {it.get("_n", n)} has no "format"')
            continue
        for k in TEXT_FIELDS:
            if k in it and not isinstance(it[k], str):
                if isinstance(it[k], (int, float)) and not isinstance(it[k], bool):
                    it[k] = str(it[k])
                else:
                    P.append(f'{tag}: "{k}" must be text')
                    it[k] = ""
        if it.get("draft") is not None and not isinstance(it["draft"], (str, list, dict)):
            P.append(f'{tag}: "draft" must be text, a list, or an object (the shapes are at the top of plan.py)')
            it["draft"] = None
        idea = str(it.get("idea", ""))
        if not idea:
            P.append(f"{tag}: no \"idea\". Every row carries one idea from the source, by its id")
        elif idea_ids and idea not in idea_ids:
            P.append(f"{tag}: idea {idea!r} is not in the ideas list")
        used_ideas.add(idea)
        day = it.get("day")
        if day is not None and (not isinstance(day, int) or isinstance(day, bool)):
            P.append(f'{tag}: "day" must be a whole number of days after publish day (0 is publish day)')
            day = None
        if it.get("priority") not in (None, "now", "if-resourced", "P1", "P2", "P3"):
            P.append(f'{tag}: "priority" must be now or if-resourced (P1, P2, or P3 on a bigger idea)')
        d = it.get("draft")
        confirmed = {norm(str(c)) for c in it.get("confirmed", [])} if isinstance(it.get("confirmed"), list) else set()

        # ----- per-format shape and limits -----
        if f == "engagement":
            counts["engagement"] += 1
            for k in ("category", "mechanic", "description"):
                if not str(it.get(k, "")).strip():
                    P.append(f'{tag}: needs "{k}"')
            cat = str(it.get("category", "")).lower()
            if cat and cat in eng_cats:
                P.append(f"{tag}: a second engagement idea in the category {it['category']!r}; each one comes from "
                         f"a different category")
            eng_cats[cat] = True
            m = RISKY.search(" ".join(strings([it.get("mechanic"), it.get("description"), it.get("hook")])))
            if m:
                P.append(f'{tag}: asks the audience for "{m.group(0)}". Replace the idea: never ask people to '
                         f"reveal something that could expose or embarrass them")
        elif f == "big-idea":
            counts["big"] += 1
            for k in ("category", "description", "connection"):
                if not str(it.get(k, "")).strip():
                    P.append(f'{tag}: needs "{k}"' + (" (one sentence tying it to the source)" if k == "connection" else ""))
            if it.get("effort") not in ("Low", "Medium", "High"):
                P.append(f'{tag}: "effort" must be Low, Medium, or High')
            if it.get("priority") not in ("P1", "P2", "P3"):
                P.append(f'{tag}: "priority" must be P1, P2, or P3')
            big_cats.add(str(it.get("category", "")).lower())
        elif d is not None:
            check_draft(tag, it, f, d, s, P, L, len(words(source)))
        if is_post(it):
            counts["post"] += 1
            if not str(it.get("account", "")).strip():
                P.append(f'{tag}: no "account" (who posts it)')
            pat = str(it.get("pattern", "")).lower()
            if pat:
                patterns.setdefault(pat, []).append(tag)
            if not str(it.get("media", "")).strip():
                L.append(f'{tag}: no "media". Write None when the post is text only, or say what the image or video shows')
        if is_post(it) or f == "engagement":
            op = opening(it)
            if op and op in openings:
                P.append(f"{tag}: opens with the same words as {openings[op]} (\"{op}\"). No two posts share a hook")
            elif op:
                openings[op] = tag
        if day is not None and f != "big-idea":
            cal.append((day, str(it.get("account", "")), idea, tag))
        if not str(it.get("hook", "")).strip() and f not in ("big-idea",) and d is None:
            P.append(f'{tag}: a row with no draft needs a "hook" (the opening line or the angle)')

        # ----- checks on every piece of text -----
        texts = strings([it.get("hook"), d, it.get("reply"), it.get("description"), it.get("mechanic"),
                         it.get("connection")])
        blob = "\n".join(texts)
        if not blob.strip():
            continue
        if s["em_dash"] == "flag" and "\u2014" in blob:
            P.append(f"{tag}: has an em dash. Use a comma, a colon, or two sentences")
        low = norm(blob)
        for w in HYPE + s["also_flag"]:
            if re.search(rf"(?<!\w){re.escape(w.lower())}(?!\w)", low):
                L.append(f'{tag}: uses "{w}". Say what the thing does instead')
        m = LEANS.search(blob)
        if m:
            P.append(f'{tag}: leans on the original ("{m.group(0)}"). Each piece must make sense to someone who '
                     f"never saw the source")
        m = BAIT.search(blob)
        if m:
            L.append(f'{tag}: reads as engagement bait ("{m.group(0)}")')
        clean = re.sub(r"\[[^\]]*\]", " ", URL_RE.sub(" ", blob))
        clean = re.sub(r"(?m)^\s*\d+\s*[/.)]\s*(\d+\b)?", " ", clean)
        if source:
            missing = []
            for tok in NUM_RE.findall(clean):
                b = bare_number(tok)
                if b and b not in src_nums and norm(tok) not in confirmed and b not in confirmed and tok not in missing:
                    missing.append(tok)
            if missing and f in ("engagement", "big-idea"):
                L.append(f"{tag}: number{'s' if len(missing) > 1 else ''} not in the source: {', '.join(missing)}. Fine "
                         f"as part of the proposal (a prize, a length of time). Not fine as a fact about the product, "
                         f"the results, or a platform")
            elif missing:
                P.append(f"{tag}: number{'s' if len(missing) > 1 else ''} not in the source: {', '.join(missing)}. "
                         f"Use the source's figure, cut it, or list it under \"confirmed\" once the user confirms it")
            for q in re.findall(r"[\"“]([^\"“”]{12,})[\"”]", blob):
                if len(words(q)) >= 4 and norm(q).strip(" .,!?") not in src_norm and norm(q) not in confirmed:
                    P.append(f'{tag}: quotes words that are not in the source: "{q[:70]}". A quotation is copied '
                             f"exactly or not used")
            for h in set(re.findall(r"(?<![\w.])@\w{2,}", clean)):
                if h.lower() not in src_norm and h.lower() not in known_handles and h.lower() not in confirmed:
                    P.append(f"{tag}: the handle {h} is not in the source or the house rules. Never guess a handle")

    # ----- across the plan -----
    for pat, tags in patterns.items():
        if len(tags) > s["pattern_max"]:
            P.append(f'the pattern "{pat}" is used {len(tags)} times ({", ".join(tags)}); the limit is {s["pattern_max"]}')
    for idea in ideas:
        if isinstance(idea, dict) and str(idea.get("id")) not in used_ideas and str(idea.get("id", "")).strip():
            L.append(f'idea {idea["id"]} is not used by any row: left out on purpose, or missed?')
    lo, hi = lim(s, "social_posts")
    if counts["post"] and not lo <= counts["post"] <= hi:
        L.append(f"{counts['post']} social post{'s' if counts['post'] != 1 else ''}; the default for a full plan is {lo} to {hi}. Fine when fewer were "
                 f"asked for or the source has fewer distinct ideas")
    lo, hi = lim(s, "engagement_ideas")
    if counts["engagement"] and not lo <= counts["engagement"] <= hi:
        L.append(f"{counts['engagement']} engagement idea{'s' if counts['engagement'] != 1 else ''}; the default is {lo} to {hi}")
    lo, hi = lim(s, "big_ideas")
    if counts["big"]:
        if not lo <= counts["big"] <= hi:
            L.append(f"{counts['big']} bigger idea{'s' if counts['big'] != 1 else ''}; the default is {lo} to {hi}")
        if counts["big"] >= 3 and len(big_cats) < 3:
            P.append(f"the bigger ideas cover {len(big_cats)} categor{'y' if len(big_cats) == 1 else 'ies'}; "
                     f"spread them over at least 3")
    if cal:
        days = sorted({c[0] for c in cal})
        if len(cal) >= 3 and len(days) == 1:
            P.append(f"all {len(cal)} dated rows are on one day. Spread them across the rollout")
        if 0 not in days:
            L.append("nothing is scheduled for day 0; the anchor piece normally goes out on publish day")
        if len(cal) >= lim(s, "social_posts")[0] and days[-1] - days[0] < 14:
            L.append(f"{len(cal)} dated rows in {days[-1] - days[0] + 1} days; a plan this size normally runs two weeks or more")
        per = {}
        for day, account, idea, tag in cal:
            per.setdefault((day, account), []).append(tag)
        for (day, account), tags in sorted(per.items()):
            if len(tags) > s["per_account_per_day"]:
                L.append(f"{account or 'one account'} has {len(tags)} pieces on day {day} ({', '.join(tags)})")
        by_account = {}
        for day, account, idea, tag in sorted(cal):
            prev = by_account.get(account)
            if prev and prev[0] == idea and idea:
                L.append(f"{tag} follows {prev[1]} on the same account with the same idea ({idea}); put another idea between them")
            by_account[account] = (idea, tag)
    return P, L


def check_draft(tag, it, f, d, s, P, L, src_words=0):
    def need_str(v, what):
        if not isinstance(v, str) or not v.strip():
            P.append(f"{tag}: {what}")
            return False
        return True

    def in_range(n, pair, what):
        if not pair[0] <= n <= pair[1]:
            L.append(f"{tag}: {n} {what}; the default is {pair[0]} to {pair[1]}")

    target = s["account_targets"].get(str(it.get("account", "")).lower(), lim(s, "x_post_target"))

    def x_post(text, name):
        n = x_len(text)
        if n > lim(s, "x_post"):
            P.append(f"{tag}: {name} is {n} characters; X allows {lim(s, 'x_post')} (a link counts as 23, an emoji as 2)")
        elif n > target:
            L.append(f"{tag}: {name} is {n} characters; the target is {target} or fewer")
        if s["link_placement"] == "reply" and URL_RE.search(text):
            P.append(f'{tag}: {name} carries a link. Put the link in "reply" (or set link_placement to any)')

    def hashtags(text):
        n = len(re.findall(r"(?<!\w)#\w+", text))
        if n > lim(s, "hashtags"):
            L.append(f"{tag}: {n} hashtags; the default is {lim(s, 'hashtags')} or fewer")

    if f == "x-post":
        if need_str(d, 'the draft of an X post is one piece of text'):
            x_post(d, "the post")
            hashtags(d)
    elif f == "x-thread":
        if not isinstance(d, list) or not d or not all(isinstance(p, str) and p.strip() for p in d):
            P.append(f'{tag}: the draft of a thread is a list of posts, ["first", "second", ...]')
            return
        in_range(len(d), lim(s, "thread_posts"), "posts in the thread")
        for i, p in enumerate(d, 1):
            x_post(p, f"post {i}")
        hashtags("\n".join(d))
    elif f == "linkedin-post":
        if need_str(d, "the draft of a LinkedIn post is one piece of text"):
            if len(d) > lim(s, "linkedin_post"):
                P.append(f"{tag}: {len(d)} characters; LinkedIn allows {lim(s, 'linkedin_post')}")
            n, (floor, top) = len(words(d)), lim(s, "linkedin_words")
            if n > top:
                L.append(f"{tag}: {n} words; the default is {top} or fewer")
            elif n < floor and src_words >= lim(s, "linkedin_floor_source_words"):
                L.append(f"{tag}: {n} words from a source of {src_words}. A source that long usually carries {floor} "
                         f"or more. Leave it short if the idea is fully said, and never pad it to reach a count")
            hashtags(d)
    elif f == "email":
        if not isinstance(d, dict):
            P.append(f'{tag}: the draft of an email is {{"subject": ..., "preview": ..., "body": ...}}')
            return
        ok = [need_str(d.get(k), f'the email needs "{k}"') for k in ("subject", "preview", "body")]
        if ok[0] and len(words(d["subject"])) > lim(s, "email_subject_words"):
            L.append(f"{tag}: the subject line is {len(words(d['subject']))} words; the default is "
                     f"{lim(s, 'email_subject_words')} or fewer")
        if ok[1]:
            in_range(len(d["preview"]), lim(s, "email_preview"), "characters in the preview text")
        if ok[2]:
            in_range(len([p for p in re.split(r"\n\s*\n", d["body"].strip()) if p.strip()]),
                     lim(s, "email_paragraphs"), "paragraphs in the body")
            links = {u.rstrip(".,)") for u in URL_RE.findall(d["body"])}
            if len(links) > 1:
                L.append(f"{tag}: {len(links)} different links in the body; an email carries one call to action")
    elif f == "short-video":
        if need_str(d, "the draft of a short video is a script, one beat per line"):
            for mark in ("VISUAL", "SPOKEN"):
                if not re.search(rf"\[{mark}", d, re.I):
                    P.append(f"{tag}: the script has no [{mark}] lines. Each beat says what is seen and what is said")
            if not re.search(r"\[ON-SCREEN", d, re.I):
                L.append(f"{tag}: the script has no [ON-SCREEN TEXT] lines")
            in_range(spoken_seconds(d, s), lim(s, "video_seconds"), "estimated seconds of speech")
    elif f == "slides":
        if not isinstance(d, list) or not d or not all(isinstance(x, dict) for x in d):
            P.append(f'{tag}: the draft of a slide outline is a list of {{"title": ..., "bullets": [...], "notes": ...}}')
            return
        in_range(len(d), lim(s, "slides"), "slides")
        for i, sl in enumerate(d, 1):
            if need_str(sl.get("title"), f"slide {i} needs a title") and len(words(sl["title"])) < 3:
                L.append(f'{tag}: slide {i} title "{sl["title"]}" reads as a label. Write the point as a statement')
            if not isinstance(sl.get("bullets"), list):
                P.append(f"{tag}: slide {i} needs a list of bullets")
            else:
                in_range(len(sl["bullets"]), lim(s, "slide_bullets"), f"bullets on slide {i}")
            need_str(sl.get("notes"), f"slide {i} needs speaker notes")
    elif f == "glossary":
        if not isinstance(d, dict):
            P.append(f'{tag}: the draft of a glossary entry is {{"term": ..., "definition": ..., "example": ..., "status": ...}}')
            return
        need_str(d.get("term"), 'the entry needs a "term"')
        if need_str(d.get("definition"), 'the entry needs a "definition"') and \
                len(sentences(d["definition"])) > lim(s, "glossary_sentences"):
            L.append(f"{tag}: the definition runs {len(sentences(d['definition']))} sentences; the default is "
                     f"{lim(s, 'glossary_sentences')} or fewer")
        need_str(d.get("example"), 'the entry needs an "example" sentence that uses the term')
        if d.get("status") not in ("new", "update"):
            P.append(f'{tag}: "status" must be new or update. Check whether the term already has an entry')
    elif f == "help-article":
        if not isinstance(d, dict):
            P.append(f'{tag}: the draft of a help article outline is {{"title": ..., "prerequisites": [...], "sections": [...]}}')
            return
        if need_str(d.get("title"), 'the outline needs a "title"') and re.match(r"\s*how to\b", d["title"], re.I):
            L.append(f'{tag}: the title starts with "How to". The default is the action itself ("Export a report")')
        if not isinstance(d.get("sections"), list) or not d["sections"]:
            P.append(f'{tag}: the outline needs "sections"')
        else:
            in_range(len(d["sections"]), lim(s, "help_sections"), "sections")
        if "prerequisites" not in d:
            L.append(f'{tag}: no "prerequisites". List what the reader needs first, or give an empty list')
    elif f == "ad":
        if not isinstance(d, dict):
            P.append(f'{tag}: the draft of an ad is {{"headline": ..., "body": ..., "visual": ...}}')
            return
        plat = d.get("platform")
        if plat not in (None, "google-search", "linkedin", "meta"):
            P.append(f'{tag}: "platform" must be google-search, linkedin, or meta, or be left out')
        h_ok = need_str(d.get("headline"), 'the ad needs a "headline"')
        b_ok = need_str(d.get("body"), 'the ad needs a "body"')
        if plat == "linkedin":
            if b_ok and len(d["body"]) > lim(s, "ad_linkedin_intro"):
                L.append(f"{tag}: the introductory text is {len(d['body'])} characters; LinkedIn cuts it off after "
                         f"{lim(s, 'ad_linkedin_intro')}")
        elif plat == "meta":
            if b_ok and len(d["body"]) > lim(s, "ad_meta_primary"):
                L.append(f"{tag}: the primary text is {len(d['body'])} characters; Meta recommends "
                         f"{lim(s, 'ad_meta_primary')} or fewer")
            if h_ok and len(d["headline"]) > lim(s, "ad_meta_headline"):
                L.append(f"{tag}: the headline is {len(d['headline'])} characters; Meta recommends "
                         f"{lim(s, 'ad_meta_headline')}")
        else:
            if h_ok and len(d["headline"]) > lim(s, "ad_headline"):
                P.append(f"{tag}: the headline is {len(d['headline'])} characters; the limit is {lim(s, 'ad_headline')}")
            if b_ok and len(d["body"]) > lim(s, "ad_body"):
                P.append(f"{tag}: the body is {len(d['body'])} characters; the limit is {lim(s, 'ad_body')}")
        if not str(d.get("visual", "")).strip():
            L.append(f'{tag}: no "visual". Say in a sentence or two what the image or video shows')
    elif f == "outreach":
        if not isinstance(d, dict):
            P.append(f'{tag}: the draft of outreach templates is {{"connection": [...], "follow_up": [...], "email": ...}}')
            return
        for note in strings(d.get("connection", [])):
            if len(note) > lim(s, "invite_note"):
                P.append(f"{tag}: a connection note is {len(note)} characters; LinkedIn allows {lim(s, 'invite_note')}")
        for part in strings(d):
            if not re.search(r"\[[A-Z][A-Z _]+\]", part):
                P.append(f'{tag}: a template has no placeholder such as [NAME] or [COMPANY]: "{part[:50]}". These are '
                         f"written for a person to finish, never to send as they are")
                break
    else:
        if isinstance(it.get("limit"), int) and isinstance(d, str) and len(d) > it["limit"]:
            P.append(f"{tag}: {len(d)} characters; the limit given for this format is {it['limit']}")


# ---------- writing the files ----------

def cell(v):
    v = "" if v is None else str(v)
    # OWASP's guidance for a cell that starts with a formula character: prepend a single quote, wrap the
    # field in double quotes, and double any double quote inside it (write_csv does the last two).
    return "'" + v if v and v[0] in FORMULA_STARTS else v


def rows_for(plan, s):
    day0 = None
    if plan.get("day0"):
        try:
            day0 = datetime.date.fromisoformat(str(plan["day0"]))
        except ValueError:
            raise Stop(f'"day0" must be a date written like 2026-03-02, not {plan["day0"]!r}')
    idea_text = {str(i.get("id")): str(i.get("idea", "")) for i in plan.get("ideas", []) if isinstance(i, dict)}
    items = [it for it in plan.get("items", []) if isinstance(it, dict)]
    rows = []
    for n, it in enumerate(items, 1):
        n = it.get("_n", n)
        day = it.get("day") if isinstance(it.get("day"), int) else None
        date = day0 + datetime.timedelta(days=day) if day0 and day is not None else None
        f = it["format"]
        draft = render(it.get("draft")) if it.get("draft") is not None else \
            "\n".join(x for x in (it.get("description", ""), f"How people take part: {it['mechanic']}" if it.get("mechanic") else "",
                                  it.get("connection", "")) if x)
        notes = it.get("notes", "")
        if it.get("assets"):
            notes = (notes + " " if notes else "") + f"Existing assets: {it['assets']}"
        rows.append({
            "#": n, "Section": section_of(it), "When": when_label(day), "Date": date.isoformat() if date else "",
            "Weekday": date.strftime("%A") if date else "", "Account": it.get("account", ""),
            "Format": label_of(f), "Idea": f"{it.get('idea', '')}: {idea_text.get(str(it.get('idea')), '')}".strip(": "),
            "Pattern or category": it.get("pattern") or it.get("category", ""), "Hook or title": it.get("hook", ""),
            "Draft": draft, "Reply": it.get("reply", ""), "Count": char_cell(it, s), "Media": it.get("media", ""),
            "Audience": it.get("audience", ""), "Post as": it.get("post_as", ""),
            "Priority": {"now": "Produce now", "if-resourced": "Produce if resourced"}.get(it.get("priority"), it.get("priority") or ""),
            "Effort": it.get("effort", ""),
            "Status": "Drafted" if it.get("draft") is not None else "Planned", "Notes": notes})
    for sk in plan.get("skipped") or []:
        rows.append(dict({c: "" for c in COLUMNS}, **{"#": len(rows) + 1, "Section": "Derivative",
                         "Format": label_of(sk["format"]), "Status": "Skipped", "Notes": sk["reason"]}))
    return rows


COLUMNS = ["#", "Section", "When", "Date", "Weekday", "Account", "Format", "Idea", "Pattern or category",
           "Hook or title", "Draft", "Reply", "Count", "Media", "Audience", "Post as", "Priority", "Effort",
           "Status", "Notes"]


def write_csv(path, rows, columns=COLUMNS):
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, quoting=csv.QUOTE_ALL)
        w.writerow(columns)
        for r in rows:
            w.writerow([cell(r.get(c, "")) for c in columns])


def md_cell(v):
    return str("" if v is None else v).replace("|", "\\|").replace("\n", "<br>")


def md_table(rows, columns):
    out = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    out += ["| " + " | ".join(md_cell(r.get(c, "")) for c in columns) + " |" for r in rows]
    return "\n".join(out)


def calendar_table(rows):
    cal = [r for r in rows if r["When"]]
    cols = ["#", "When"] + (["Date"] if any(r["Date"] for r in cal) else []) + ["Account", "Format", "Idea", "Hook or title", "Count"]
    short = [dict(r, Idea=str(r["Idea"]).split(":")[0]) for r in cal]
    return md_table(short, cols) if cal else ""


def markdown(plan, rows, look):
    posts = [r for r in rows if r["Section"] == "Post"]
    eng = [r for r in rows if r["Section"] == "Engagement"]
    der = [r for r in rows if r["Section"] == "Derivative"]
    big = [r for r in rows if r["Section"] == "Bigger idea"]
    out = [f"# Repurposing plan: {plan['title']}", ""]
    if plan.get("source_url"):
        out += [f"Source: {plan['source_url']}", ""]
    made = [r for r in der if r["Status"] != "Skipped"]
    out += [f"Social posts: {len(posts)}. Engagement ideas: {len(eng)}. Other formats: {len(made)} planned, "
            f"{len(der) - len(made)} skipped. Bigger ideas: {len(big)}.", ""]
    out += ["## Ideas found in the source", "",
            md_table([{"Id": i.get("id"), "Kind": i.get("kind", ""), "Idea": i.get("idea")} for i in plan["ideas"]],
                     ["Id", "Kind", "Idea"]), ""]
    if calendar_table(rows):
        out += ["## Calendar", "", calendar_table(rows), ""]
    if der:
        out += ["## Formats", "", md_table(der, ["#", "Format", "Status", "Priority", "Audience", "Post as", "Hook or title", "Notes"]), ""]
    if eng:
        out += ["## Engagement ideas", "", md_table(eng, ["#", "When", "Account", "Pattern or category", "Hook or title", "Draft"]), ""]
    if big:
        out += ["## Bigger ideas", "", md_table(big, ["#", "Hook or title", "Pattern or category", "Effort", "Priority", "Draft", "Notes"]), ""]
    drafted = [r for r in rows if r["Status"] == "Drafted"]
    if drafted:
        out += ["## Drafts", ""]
        for r in drafted:
            head = f"### {r['#']}. {r['Format']}" + (f", {r['Account']}" if r["Account"] else "") + (f", {r['When']}" if r["When"] else "")
            out += [head, ""]
            if r["Post as"]:
                out += [f"Post as: {r['Post as']}", ""]
            out += [r["Draft"], ""]
            if r["Reply"]:
                out += [f"Reply: {r['Reply']}", ""]
            if r["Media"]:
                out += [f"Media: {r['Media']}", ""]
            if r["Count"]:
                out += [f"Count: {r['Count']}", ""]
    if look:
        out += ["## Worth a second look", ""] + [f"- {x}" for x in look] + [""]
    return "\n".join(out)


def slug(text):
    return "-".join(w.lower() for w in re.findall(r"[A-Za-z0-9]+", text)[:6]) or "plan"


# ---------- commands ----------

def load_plan(path):
    plan = read_json(path, "plan file")
    if not isinstance(plan, dict):
        raise Stop(f"plan file {path} must hold one JSON object; the format is at the top of scripts/plan.py")
    items = plan.get("items")
    if isinstance(items, list) and all(isinstance(it, dict) for it in items):
        # Dated rows first in date order, then the undated formats, then the bigger ideas. The row
        # numbers given here are the ones the checks name and the files show.
        def key(it):
            dated = isinstance(it.get("day"), int) and not isinstance(it.get("day"), bool)
            return (2 if it.get("format") == "big-idea" else 0 if dated else 1, it["day"] if dated else 0)
        items.sort(key=key)
        for n, it in enumerate(items, 1):
            it["_n"] = n
    return plan


def report(P, L):
    for x in P:
        print(f"problem: {x}")
    for x in L:
        print(f"look again: {x}")


def cmd_check(a, build=False):
    plan = load_plan(a.plan)
    s = load_settings(a.config, a.project, plan)
    source = read_text(a.source, "source file") if a.source else ""
    if a.source and not source.strip():
        raise Stop(f"source file {a.source} is empty")
    P, L = check(plan, s, source)
    report(P, L)
    if P:
        print(f"\n{len(P)} problem(s). Fix them and run this again." + (" Nothing was written." if build else ""))
        return EXIT_PROBLEMS
    rows = rows_for(plan, s)
    if not build:
        print(f"all checks passed: {len(rows)} rows" + (f", {len(L)} to look at again." if L else "."))
        return EXIT_OK
    out = os.path.abspath(a.out)
    try:
        os.makedirs(out, exist_ok=True)
        name = slug(a.name or plan["title"])
        written = []
        if a.split:
            parts = (("calendar", lambda r: r["When"] or r["Section"] in ("Post", "Engagement")),
                     ("formats", lambda r: r["Section"] == "Derivative"), ("ideas", lambda r: r["Section"] == "Bigger idea"))
            for part, keep in parts:
                sub = [r for r in rows if keep(r)]
                if sub:
                    written.append(os.path.join(out, f"{name}-{part}.csv"))
                    write_csv(written[-1], sub)
        else:
            written.append(os.path.join(out, f"{name}-plan.csv"))
            write_csv(written[-1], rows)
        written.append(os.path.join(out, f"{name}-plan.md"))
        with open(written[-1], "w", encoding="utf-8") as fh:
            fh.write(markdown(plan, rows, L))
    except OSError as e:
        raise Stop(f"cannot write to {out}: {e.strerror or e}")
    table = calendar_table(rows)
    if table:
        print("\n" + table)
    print(f"\nall checks passed: {len(rows)} rows" + (f", {len(L)} to look at again." if L else "."))
    for w in written:
        print(f"wrote: {w}")
    return EXIT_OK


def cmd_count(a):
    text = read_text(a.file, "file") if a.file else sys.stdin.read()
    text = text.strip()
    if not text:
        raise Stop("nothing to count: give a file or pipe the text in")
    s = load_settings(a.config, a.project)
    if a.format in ("x-post", "x-thread"):
        n, cap = x_len(text), lim(s, "x_post")
        print(f"{n} of {cap} characters the way X counts (a link is 23, an emoji is 2)" + ("" if n <= cap else f": {n - cap} over"))
        return EXIT_OK if n <= cap else EXIT_PROBLEMS
    if a.format == "linkedin-post":
        n, cap = len(text), lim(s, "linkedin_post")
        print(f"{n} of {cap} characters, {len(words(text))} words" + ("" if n <= cap else f": {n - cap} over"))
        return EXIT_OK if n <= cap else EXIT_PROBLEMS
    print(f"{len(text)} characters, {len(words(text))} words")
    return EXIT_OK


def cmd_limits(a):
    s = load_settings(a.config, a.project)
    print("checklist formats: " + ", ".join(s["formats"]))
    for name, (val, note) in LIMITS.items():
        v = lim(s, name)
        shown = f"{v[0]} to {v[1]}" if isinstance(v, list) else str(v)
        changed = "  (set by house rules)" if name in s["limits"] else ""
        print(f"{name}: {shown}{changed}  [{note}]")
    for name, n in s["account_targets"].items():
        print(f"account target for {name}: {n}  (set by house rules)")
    print(f"link_placement: {s['link_placement']}  em_dash: {s['em_dash']}  pattern_max: {s['pattern_max']}  "
          f"per_account_per_day: {s['per_account_per_day']}")
    return EXIT_OK


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Stop(f"{message}. Usage: plan.py check|build PLAN.json [--source FILE] [--out FOLDER], "
                   f"plan.py count FORMAT [FILE], plan.py limits")


def main(argv=None):
    ap = Parser(description="Check a repurposing plan and write it as CSV and Markdown.")
    sub = ap.add_subparsers(dest="cmd", parser_class=Parser)
    common = Parser(add_help=False)
    common.add_argument("--config", help="a house-rules JSON file (keys at the top of this script)")
    common.add_argument("--project", metavar="DIR", help="the project folder whose .claude/house-rules/repurpose.json applies")
    for name in ("check", "build"):
        p = sub.add_parser(name, parents=[common])
        p.add_argument("plan")
        p.add_argument("--source", help="the source piece as plain text, to check numbers, quotes, and handles against")
        if name == "build":
            p.add_argument("--out", default=".", help="folder to write the files into (default: the current folder)")
            p.add_argument("--name", help="start of the file names (default: the first words of the title)")
            p.add_argument("--split", action="store_true", help="write calendar, formats, and ideas as three CSV files")
    p = sub.add_parser("count", parents=[common])
    p.add_argument("format")
    p.add_argument("file", nargs="?")
    sub.add_parser("limits", parents=[common])
    a = ap.parse_args(argv)
    if a.cmd in ("check", "build"):
        return cmd_check(a, build=a.cmd == "build")
    if a.cmd == "count":
        return cmd_count(a)
    if a.cmd == "limits":
        return cmd_limits(a)
    raise Stop("say what to do: plan.py check, build, count, or limits (the top of the script shows each)")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Stop as e:
        print(f"plan.py: {e}", file=sys.stderr)
        sys.exit(EXIT_FAILED)
    except KeyboardInterrupt:
        print("plan.py: stopped", file=sys.stderr)
        sys.exit(EXIT_FAILED)
    except Exception as e:  # never show a traceback: say what happened in one line
        print(f"plan.py: could not finish ({type(e).__name__}: {e}). A field in the plan file is probably the wrong "
              f"shape; the format is at the top of scripts/plan.py", file=sys.stderr)
        sys.exit(EXIT_FAILED)
