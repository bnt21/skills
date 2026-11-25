#!/usr/bin/env python3
"""Mark what changed between two versions of a draft and tie every change to a reviewer comment.

    python3 redline.py plan  --comments comments.json [--original draft.txt]
        Print the interpretation table (one row per comment) before any editing, and a short
        plan code. The table is then written into the chat for the author. build will not run
        without the code, and refuses a revised draft that was written before the plan.

    python3 redline.py build --plan CODE --original draft.txt --revised revised.txt --comments comments.json
                             --out revision.html [--text revision-marked.txt] [--clean revision-clean.txt]
                             [--json changes.json] [--accept 2,5|all] [--title "Name"]
        Compare the two versions word by word, check the comment table against the real changes,
        and write the review page (changed text in red), a plain-text copy with the same marks,
        and a clean copy with no marks.

Exit code 0: every check passed. 1: problems are listed; fix them and run again. 2: bad input.
Python 3 standard library only. Nothing is sent anywhere.

The revised draft is plain text. Do not add change marks to it by hand: the marks come from the
comparison. The one mark written by hand is {?like this?} around text that is suggested or not
yet verified (shown in blue). A draft that has {+...+}, {-...-} or {?...?} in its own text (a page
about mark-up, a code sample) is fine: anything that is in the original word for word is treated
as part of the draft, never as a mark.

Nothing is written until every check passes.

comments.json:
{
  "title": "Spring newsletter",          optional
  "round": 1,                            optional
  "protect": ["a passage the author said to leave alone"],
  "comments": [
    {
      "id": "1",
      "reviewer": "Dana (legal)",
      "anchor": "the text the comment is attached to",
      "comment": "what the reviewer wrote",
      "replies": ["Sam: later replies in the thread, oldest first"],
      "theme": "Unsupported claim",
      "reading": "what the comment asks for, in one line",
      "status": "changed",               changed | declined | decision | question | noted
                                         (noted: praise or a remark that asks for nothing)
      "result": "what was done, the reason for declining, the choice to make, or the answer",
      "changes": ["new wording that this comment produced"],
      "removed": ["old wording that was cut with nothing put in its place"],
      "literal": "replacement text the reviewer quoted, to be used word for word",
      "gone": ["a claim that must not appear anywhere in the revised draft any more"],
      "check": ["text marked {?...?} in the draft that this comment is about"],
      "conflicts_with": ["4"],
      "settled_by": "who or what decided between conflicting comments"
    }
  ],
  "other_changes": [
    {"id": "S1", "because": "why this change was needed", "from": ["1"],
     "changes": ["..."], "removed": ["..."]}
  ],
  "resolved": [ ... comments already resolved; listed for the record and never acted on ... ]
}
"""
import argparse
import difflib
import html
import json
import os
import random
import re
import sys
import time

STATUSES = {
    "changed": "Changed",
    "declined": "Declined",
    "decision": "Needs your decision",
    "question": "Question answered, no edit",
    "noted": "Nothing to change",
}
PLAN_WORDS = {"changed": "Change", "declined": "Decline", "decision": "Ask the author",
              "question": "Answer, no edit", "noted": "Nothing to change"}
EXIT_OK, EXIT_PROBLEMS, EXIT_ERROR = 0, 1, 2
MAX_CHARS = 4_000_000      # per draft; past this, split the draft
PAIR_LIMIT = 150_000_000   # words in one rewritten stretch, old times new; past this it is shown as one change
QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', " ": " "})
TOKEN_RX = re.compile(r"https?://[^\s)>\]\"']*[^\s)>\]\"'.,;:!?]|\w+(?:['’\-]\w+)*|\s+|[^\w\s]")  # a link is one word
URL_RX = re.compile(r"https?://[^\s)>\]\"']*[^\s)>\]\"'.,;:!?]")
BLUE_RX = re.compile(r"\{\?(.+?)\?\}", re.S)
HEX_RX = re.compile(r"^#[0-9a-fA-F]{6}$")
SMALL_WORDS = {"a", "an", "the", "of", "to", "and", "or", "in", "on", "is", "it", "for", "as", "at", "by"}


def fail(message):
    print(f"redline.py: {message}", file=sys.stderr)
    sys.exit(EXIT_ERROR)


def read_file(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except UnicodeDecodeError:
        fail(f"{path} is not UTF-8 text; save it as UTF-8 and try again")
    except OSError as e:
        fail(f"cannot read {path}: {e}")


def read_text(path, what="file"):
    text = read_file(path).replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        fail(f"empty input: the {what} ({path}) has no text in it")
    return text


NEEDED = {"plan": ("id", "reviewer", "comment", "reading", "status"),
          "build": ("id", "reviewer", "comment", "reading", "status", "result")}


def load_comments(path, stage):
    try:
        data = json.loads(read_file(path))
    except json.JSONDecodeError as e:
        fail(f"{path} is not valid JSON: {e}")
    if not isinstance(data, dict):
        fail(f'{path}: the top level must be an object with a "comments" list, like {{"comments": [ ... ]}}. '
             f"Found a {type(data).__name__}")
    if not isinstance(data.get("comments"), list):
        fail(f'{path} has no "comments" list')
    if not data["comments"]:
        fail(f"{path} has no comments in it. With no comments to apply there is nothing to do")
    for key in ("comments", "other_changes", "resolved"):
        if not isinstance(data.setdefault(key, []), list):
            fail(f'{path}: "{key}" must be a list')
        for row in data[key]:
            if not isinstance(row, dict):
                fail(f'{path}: every entry in "{key}" must be an object in curly braces')
            row["id"] = str(row.get("id", "")).strip()
            for field in ("changes", "removed", "conflicts_with", "from", "replies", "gone", "check"):
                value = row.get(field) or []
                row[field] = [value] if isinstance(value, str) else list(value)
    missing = []
    for n, row in enumerate(data["comments"], 1):
        name = f'comment {row["id"]}' if row["id"] else f"comment number {n} in the list"
        for key in NEEDED[stage]:
            if not str(row.get(key) or "").strip():
                missing.append(f'{name} has no "{key}"')
    if missing:
        fail(f"{path} is not complete. " + "; ".join(missing))
    data["protect"] = [p for p in (data.get("protect") or []) if str(p).strip()]
    return data


def write_text(path, text):
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    except OSError as e:
        fail(f"cannot write {path}: {e}")


def as_list(value):
    return [str(v) for v in value if str(v).strip()]


def snippet_spans(snippet, text):
    """Every place a snippet occurs in text. Curly and straight quotes match each other,
    and any run of spaces or line breaks matches any other."""
    parts = [re.escape(p) for p in str(snippet).translate(QUOTES).split()]
    if not parts:
        return []
    return [m.span() for m in re.finditer(r"\s+".join(parts), text.translate(QUOTES))]


def strip_blue(text, original):
    """Remove {?...?} marks. Returns the plain text and the spans that were marked.
    A {?...?} that is in the original word for word is part of the draft (a page about mark-up,
    a code sample), not a mark, and is left as it is."""
    out, spans, pos = [], [], 0
    length = 0
    for m in BLUE_RX.finditer(text):
        if m.group(0) in original:
            continue
        before = text[pos:m.start()]
        out.append(before)
        length += len(before)
        inner = m.group(1)
        spans.append((length, length + len(inner)))
        out.append(inner)
        length += len(inner)
        pos = m.end()
    out.append(text[pos:])
    return "".join(out), spans


def tokenize(text):
    """Words and punctuation marks, each with its place in the text. Spaces and line breaks are
    not tokens, so a change in spacing alone is never a change."""
    return [(m.group().translate(QUOTES), m.start(), m.end()) for m in TOKEN_RX.finditer(text) if not m.group().isspace()]


def break_size(gap):
    """0 for a space, 1 for a line break, 2 for a blank line."""
    return min(gap.count("\n"), 2)


def compare(original, revised, notes=None):
    """Line up the two versions paragraph by paragraph, then compare word by word only inside the
    stretches that differ. Returns ops: dicts with same, a, b, a_start, b_start. Joining every b
    gives the revised text back exactly."""
    la, lb = original.splitlines(keepends=True), revised.splitlines(keepends=True)
    ia = [i for i, ln in enumerate(la) if ln.strip()]
    ib = [i for i, ln in enumerate(lb) if ln.strip()]
    starts_a, starts_b = [0], [0]
    for ln in la:
        starts_a.append(starts_a[-1] + len(ln))
    for ln in lb:
        starts_b.append(starts_b[-1] + len(ln))

    def a_at(k):
        return starts_a[ia[k]] if k < len(ia) else len(original)

    def b_at(k):
        return starts_b[ib[k]] if k < len(ib) else len(revised)

    ops = [{"same": True, "a": original[:a_at(0)], "b": revised[:b_at(0)]}]
    sm = difflib.SequenceMatcher(None, [la[i].strip() for i in ia], [lb[i].strip() for i in ib], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            ops.extend(word_compare(original[a_at(i1):a_at(i2)], revised[b_at(j1):b_at(j2)], notes))
            continue
        for k in range(i2 - i1):
            a, b = original[a_at(i1 + k):a_at(i1 + k + 1)], revised[b_at(j1 + k):b_at(j1 + k + 1)]
            a_body, b_body = len(a.rstrip()), len(b.rstrip())
            ops.append({"same": True, "a": a[:a_body], "b": b[:b_body]})
            last = i1 + k + 1 == len(ia) or j1 + k + 1 == len(ib)
            # Same paragraph on both sides; the break after it may have been added or removed.
            ops.append({"same": last or break_size(a[a_body:]) == break_size(b[b_body:]), "a": a[a_body:], "b": b[b_body:]})
    out, a_pos, b_pos = [], 0, 0
    for op in ops:
        if not op["a"] and not op["b"]:
            continue
        if out and out[-1]["same"] and op["same"]:
            out[-1]["a"] += op["a"]
            out[-1]["b"] += op["b"]
        else:
            out.append({"same": op["same"], "a": op["a"], "b": op["b"], "a_start": a_pos, "b_start": b_pos})
        a_pos += len(op["a"])
        b_pos += len(op["b"])
    return out


def word_compare(original, revised, notes=None):
    """Word-by-word comparison of one stretch of text. Same shape of result as compare()."""
    ta, tb = tokenize(original), tokenize(revised)
    if len(ta) * len(tb) > PAIR_LIMIT:
        if notes is not None:
            notes.append(f"a stretch of about {len(ta):,} words was rewritten so heavily that it is shown as one change, "
                         "not word by word. Check it by reading the two versions side by side")
        return [{"same": False, "a": original, "b": revised, "a_start": 0, "b_start": 0}]
    sm = difflib.SequenceMatcher(None, [t[0] for t in ta], [t[0] for t in tb], autojunk=False)
    raw = [[tag == "equal", i1, i2, j1, j2] for tag, i1, i2, j1, j2 in sm.get_opcodes()]
    # Join changes that are split only by one small word, so a rewritten phrase reads as one change.
    merged = []
    for k, (same, i1, i2, j1, j2) in enumerate(raw):
        if same and i2 - i1 == 1 and merged and not merged[-1][0] and k + 1 < len(raw) and ta[i1][0].lower() in SMALL_WORDS:
            same = False
        if merged and merged[-1][0] == same:
            merged[-1][2], merged[-1][4] = i2, j2
        else:
            merged.append([same, i1, i2, j1, j2])
    ends = []  # (same, where it ends in the original, where it ends in the revision)
    for same, i1, i2, j1, j2 in merged:
        if not same:
            ends.append((False, ta[i2 - 1][2] if i2 > i1 else None, tb[j2 - 1][2] if j2 > j1 else None))
            continue
        for k in range(i2 - i1 - 1):
            # Same words on both sides, but a paragraph break was added or removed between them.
            if break_size(original[ta[i1 + k][2]:ta[i1 + k + 1][1]]) != break_size(revised[tb[j1 + k][2]:tb[j1 + k + 1][1]]):
                ends.append((True, ta[i1 + k][2], tb[j1 + k][2]))
                ends.append((False, ta[i1 + k + 1][1], tb[j1 + k + 1][1]))
        ends.append((True, ta[i2 - 1][2], tb[j2 - 1][2]))
    ops, a_pos, b_pos = [], 0, 0
    for n, (same, a_end, b_end) in enumerate(ends):
        last = n == len(ends) - 1
        a_end = len(original) if last else (a_pos if a_end is None else a_end)
        b_end = len(revised) if last else (b_pos if b_end is None else b_end)
        ops.append({"same": same, "a": original[a_pos:a_end], "b": revised[b_pos:b_end], "a_start": a_pos, "b_start": b_pos})
        a_pos, b_pos = a_end, b_end
    if not ops:
        ops.append({"same": True, "a": original, "b": revised, "a_start": 0, "b_start": 0})
    return ops


def lift_moved(original, revised):
    """Find whole lines that sit in a new place, with their wording unchanged or lightly edited,
    and take them out of both texts so the comparison does not show them as cut and re-added.
    Returns (original without them, revised without them,
             [(place in the reduced revised text, the line, its old wording or None if unchanged)])."""
    la, lb = original.split("\n"), revised.split("\n")
    ia = [i for i, ln in enumerate(la) if ln.strip()]
    ib = [i for i, ln in enumerate(lb) if ln.strip()]
    sm = difflib.SequenceMatcher(None, [la[i].strip() for i in ia], [lb[i].strip() for i in ib], autojunk=False)
    loose_a, loose_b = [], []  # (line number, which block of the comparison it sits in)
    for block, (tag, i1, i2, j1, j2) in enumerate(sm.get_opcodes()):
        if tag != "equal":
            loose_a.extend((ia[k], block) for k in range(i1, i2))
            loose_b.extend((ib[k], block) for k in range(j1, j2))
    drop_a, pairs = set(), {}
    for j, _ in loose_b:  # same wording, new place
        twin = next((i for i, _ in loose_a if i not in drop_a and la[i].strip() == lb[j].strip()), None)
        if twin is not None:
            drop_a.add(twin)
            pairs[j] = None
    close_look = len(loose_a) * len(loose_b) <= 4000  # skipped on a heavy rewrite, where it would be slow
    for j, block_b in loose_b:  # new place and lightly edited: only for lines long enough to recognize
        if not close_look or j in pairs or len(lb[j].split()) < 5:
            continue
        words_b = [t[0] for t in tokenize(lb[j])]
        best, best_ratio = None, 0.6
        for i, block_a in loose_a:
            if i in drop_a or block_a == block_b:
                continue
            ratio = difflib.SequenceMatcher(None, [t[0] for t in tokenize(la[i])], words_b, autojunk=False).ratio()
            if ratio > best_ratio:
                best, best_ratio = i, ratio
        if best is not None:
            drop_a.add(best)
            pairs[j] = la[best]
    if not pairs:
        return original, revised, []
    reduced_a = "\n".join(ln for i, ln in enumerate(la) if i not in drop_a)
    kept, lifted, length = [], [], 0
    for j, ln in enumerate(lb):
        piece = ln + ("\n" if j < len(lb) - 1 else "")
        if j in pairs:
            lifted.append((length, piece, pairs[j]))
        else:
            kept.append(piece)
            length += len(piece)
    return reduced_a, "".join(kept), lifted


def put_back(ops, lifted):
    """Return the moved lines to their places in the revised draft. A line that only moved becomes
    one change. A line that moved and was edited shows its edits as changes and the rest as moved."""
    out = []
    queue = list(lifted)
    for n, op in enumerate(ops):
        start, text, last = op["b_start"], op["b"], n == len(ops) - 1
        pos, first = 0, True
        while queue and (queue[0][0] < start + len(text) or (last and queue[0][0] <= start + len(text))):
            at, line, old_line = queue.pop(0)
            cut = at - start
            if cut > pos or first:
                out.append(dict(op, a=op["a"] if first else "", b=text[pos:cut]))
                first = False
            if old_line is None:
                out.append({"same": False, "a": "", "b": line, "a_start": None, "moved": True})
            else:
                for sub in word_compare(old_line, line):
                    out.append(dict(sub, a_start=None, moved_text=sub["same"]))
            pos = cut
        if pos < len(text) or first:
            out.append(dict(op, a=op["a"] if first else "", b=text[pos:]))
    b_pos = 0
    for op in out:
        op["b_start"] = b_pos
        b_pos += len(op["b"])
    return [op for op in out if op["a"] or op["b"]]


def trim(op):
    """How much leading and trailing white space a change carries, so the mark hugs the words."""
    b = op["b"]
    if not b.strip():
        return 0, 0
    return len(b) - len(b.lstrip()), len(b) - len(b.rstrip())


def small_cut(h):
    """True for a cut small enough to belong to the wording around it: a few words, no link,
    no sentence end. A paragraph break counts as small."""
    cut = h["a"].strip()
    return len(cut.split()) <= 4 and not URL_RX.search(cut) and not re.search(r"[.!?](\s|$)", cut)


def overlaps(span, start, end):
    return span[0] < end and span[1] > start


def number_hunks(ops, accept):
    """Number the changes and flag the ones the author has already accepted."""
    hunks = [op for op in ops if not op["same"]]
    for n, h in enumerate(hunks, 1):
        h["n"] = n
        h["rows"] = []
        h["accepted"] = accept == "all" or n in accept
        h.setdefault("moved", False)
    return hunks


def check(data, original, reduced_a, revised, blue_spans, hunks):
    """Tie rows to changes and list every problem. Returns (problems, warnings).
    problems stop delivery. warnings go to the author to confirm. data["_notes"] are for the
    editor only. reduced_a is the original without the lines that only moved."""
    problems, warnings = [], []
    notes = data["_notes"] = []
    tally = data["_tally"] = {"literal": 0, "gone": 0, "conflicts": set()}
    blue_rows = data["_blue_rows"] = [[] for _ in blue_spans]

    def in_blue(span):
        return [k for k, b in enumerate(blue_spans) if overlaps(span, b[0], b[1])]
    rows = data["comments"]
    ids = [r["id"] for r in rows] + [r["id"] for r in data["other_changes"]]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        problems.append(f'id "{dup}" is used more than once')
    by_id = {r["id"]: r for r in rows}

    def tie(row, label):
        found_any = False
        for snip in as_list(row["changes"]):
            spans = snippet_spans(snip, revised)
            if not spans:
                problems.append(f'{label}: "{snip}" is not in the revised draft')
                continue
            hit = [h for h in hunks if h["b"].strip() and any(overlaps(s, h["b_start"], h["b_start"] + len(h["b"])) for s in spans)]
            # A word or two dropped from inside the new wording (or a paragraph break there) is part
            # of the same edit. Anything bigger has to be listed under removed.
            hit += [h for h in hunks if not h["b"].strip() and small_cut(h) and any(s[0] < h["b_start"] < s[1] for s in spans)]
            blue_hit = False
            for s in spans:
                for k in in_blue(s):
                    blue_hit = True
                    if row["id"] not in blue_rows[k]:
                        blue_rows[k].append(row["id"])
            if not hit and not blue_hit:
                problems.append(f'{label}: "{snip}" is in the revised draft but that text did not change')
            for h in hit:
                if row["id"] not in h["rows"]:
                    h["rows"].append(row["id"])
            found_any = found_any or bool(hit) or blue_hit
        for snip in as_list(row["removed"]):
            spans = snippet_spans(snip, reduced_a)
            in_moved_line = [h for h in hunks if h["a_start"] is None and snippet_spans(snip, h["a"])]
            for h in in_moved_line:
                h["cut_listed"] = True
                if row["id"] not in h["rows"]:
                    h["rows"].append(row["id"])
            if in_moved_line:
                found_any = True
                continue
            if not spans:
                where = "was moved, not removed: list it under changes" if snippet_spans(snip, original) else "is not in the original draft"
                problems.append(f'{label}: removed text "{snip}" {where}')
                continue
            hit = [h for h in hunks if h["a"].strip() and h["a_start"] is not None and any(overlaps(s, h["a_start"], h["a_start"] + len(h["a"])) for s in spans)]
            if not hit:
                problems.append(f'{label}: "{snip}" is listed as removed but is still in the draft')
            for h in hit:
                h["cut_listed"] = True
                if row["id"] not in h["rows"]:
                    h["rows"].append(row["id"])
            found_any = found_any or bool(hit)
        return found_any

    for row in rows:
        label = f'comment {row["id"] or "(no id)"}'
        if not row["id"]:
            problems.append("a comment has no id")
        status = str(row.get("status", "")).strip().lower()
        row["status"] = status
        if status not in STATUSES:
            problems.append(f'{label}: status must be one of {", ".join(STATUSES)} (found "{status}")')
            continue
        if not str(row.get("reading", "")).strip():
            problems.append(f"{label}: no reading. Say in one line what the comment asks for")
        if not str(row.get("result", "")).strip():
            need = {"changed": "what was changed", "declined": "the reason for declining",
                    "decision": "the choice the author has to make", "question": "the answer for the author",
                    "noted": "why nothing is asked for"}[status]
            problems.append(f"{label}: no result. Give {need}")
        tied = tie(row, label)
        if status == "changed" and not tied:
            problems.append(f"{label}: marked changed, but no change in the draft is tied to it (list the new wording under changes, or cut text under removed)")
        if status in ("declined", "question", "noted") and (as_list(row["changes"]) or as_list(row["removed"])):
            what = "A question gets an answer for the author, not an edit, so it" if status == "question" else "A comment with this status"
            problems.append(f"{label}: {what} cannot list changes")
        if status == "decision":
            for snip in as_list(row["changes"]):
                spans = snippet_spans(snip, revised)
                if spans and not any(overlaps(s, b[0], b[1]) for s in spans for b in blue_spans):
                    problems.append(f'{label}: waits on the author, so "{snip}" must be marked as a suggestion with {{?...?}} or left out')
            if as_list(row["removed"]):
                problems.append(f"{label}: waits on the author, so nothing can be cut for it yet")
        for snip in as_list(row["check"]):
            hits = [k for s in snippet_spans(snip, revised) for k in in_blue(s)]
            if not hits:
                problems.append(f'{label}: "{snip}" is listed under check, but it is not marked {{?...?}} in the revised draft')
            for k in hits:
                if row["id"] not in blue_rows[k]:
                    blue_rows[k].append(row["id"])
        for phrase in as_list(row["gone"]):
            left = snippet_spans(phrase, revised)
            unmarked = [s for s in left if not in_blue(s)]
            tally["gone"] += 1
            if unmarked:
                near = " ".join(revised[max(unmarked[0][0] - 40, 0):unmarked[0][1] + 20].split())
                problems.append(f'{label}: "{phrase}" was to go, and it is still in the draft (near "...{near}..."). Remove it there too, or mark it {{?...?}} and tell the author why it stays')
            elif left:
                warnings.append(f'comment {row["id"]}: "{phrase}" is still in the draft, marked blue for you to decide')
        anchor = " ".join(str(row.get("anchor", "")).split())
        if status == "changed" and not as_list(row["gone"]) and len(anchor.split()) >= 3 and any(not in_blue(s) for s in snippet_spans(anchor, revised)):
            notes.append(f'{label}: the text it was attached to ("{anchor[:60]}") is still in the revised draft, there or somewhere else. If the comment meant it to go, remove it everywhere and list it under gone')
        literal = str(row.get("literal", "")).strip()
        if literal and status == "changed":
            tally["literal"] += 1
            if literal not in revised:
                if snippet_spans(literal, revised):
                    warnings.append(f"{label}: the quoted replacement text is in the draft, with different quote marks or spacing")
                else:
                    problems.append(f'{label}: the reviewer quoted replacement text, and it is not in the revised draft word for word: "{literal}"')
        for other in as_list(row["conflicts_with"]):
            if other not in by_id:
                problems.append(f'{label}: conflicts_with names "{other}", which is not a comment id')
                continue
            tally["conflicts"].add(frozenset((row["id"], other)))
            if status != "decision" and not str(row.get("settled_by", "")).strip():
                problems.append(f"{label}: conflicts with comment {other}. Put the choice to the author (status decision) or say what settled it (settled_by)")
            if row["id"] not in as_list(by_id[other]["conflicts_with"]):
                warnings.append(f"{label}: conflicts with comment {other}, but comment {other} does not list it back")

    for row in data["other_changes"]:
        label = f'other change {row["id"] or "(no id)"}'
        if not row["id"]:
            problems.append("an other_changes entry has no id")
        if not str(row.get("because", "")).strip():
            problems.append(f"{label}: no reason given (because)")
        for cid in as_list(row["from"]):
            if cid not in by_id:
                problems.append(f'{label}: from names "{cid}", which is not a comment id')
        if not tie(row, label):
            problems.append(f"{label}: no change in the draft is tied to it")

    reasons = {r["id"] for r in data["other_changes"]}
    for h in hunks:
        # Added wording belongs on the words a comment is attached to. Anywhere else it needs a
        # stated reason (other_changes with because), or it is an edit nobody asked for.
        if not re.search(r"\w", h["b"]) or h["moved"] or h["a_start"] is None or not h["rows"] or reasons & set(h["rows"]):
            continue
        lo, hi = h["a_start"], h["a_start"] + len(h["a"])
        on_anchor, named = False, []
        for rid in h["rows"]:
            anchor = " ".join(str(by_id[rid].get("anchor", "")).split())
            spans = snippet_spans(anchor, reduced_a) if anchor else []
            if not anchor or not spans:  # a comment on the whole draft, or one whose text has moved
                on_anchor = True
                break
            named.append((rid, anchor))
            for s0, s1 in spans:
                gap = reduced_a[s1:lo] if s1 <= lo else (reduced_a[hi:s0] if hi <= s0 else "")
                if not re.search(r"\w", gap):
                    on_anchor = True
        if not on_anchor:
            rid, anchor = named[0]
            problems.append(f'change {h["n"]} adds "{" ".join(h["b"].split())[:70]}" away from the words comment {rid} is attached to '
                            f'("{anchor[:60]}"). If a comment-driven change makes it necessary, list it under other_changes with a '
                            "because that says what it would otherwise contradict. If not, undo it")
    for h in hunks:
        old_words, new_words = h["a"].split(), h["b"].split()
        if h["rows"] and not h.get("cut_listed") and len(old_words) - len(new_words) >= 8:
            problems.append(f"change {h['n']} cuts far more than it adds ({len(old_words)} words out, {len(new_words)} in): "
                            f'"{" ".join(old_words)[:90]}". List the cut wording under removed on the comment that asked for it, or put it back')
        if not h["rows"]:
            old, new = " ".join(h["a"].split()), " ".join(h["b"].split())
            shown = f'"{old}" became "{new}"' if old and new else (f'added "{new}"' if new else (f'cut "{old}"' if old else "a paragraph break was added or removed"))
            problems.append(f"change {h['n']} is not tied to any comment: {shown}. Undo it, or name the comment or reason it serves")

    for passage in data["protect"]:
        spans = snippet_spans(passage, revised)
        short = " ".join(str(passage).split())[:60]
        if not spans:
            problems.append(f'protected passage was changed or removed: "{short}"')
        elif all(any(overlaps(s, h["b_start"], h["b_start"] + len(h["b"])) for h in hunks if h["b"]) for s in spans):
            problems.append(f'protected passage was edited: "{short}"')

    for k, (b0, b1) in enumerate(blue_spans):
        if not blue_rows[k]:
            problems.append(f'"{" ".join(revised[b0:b1].split())[:60]}" is marked {{?...?}} but no comment says why. List it under check (or changes) on the comment it belongs to')
    data["_blue_text"] = [revised[b0:b1] for b0, b1 in blue_spans]
    links = set(URL_RX.findall(original))
    lost = sorted(links - set(URL_RX.findall(revised)))
    asked = " ".join(snip for row in rows + data["other_changes"] for snip in as_list(row["removed"])).translate(QUOTES)
    tally["links_kept"], tally["links_removed"] = len(links) - len(lost), 0
    for url in lost:
        if url.translate(QUOTES) in asked:
            tally["links_removed"] += 1
            warnings.append(f"link removed because a comment asked for it: {url}")
        else:
            problems.append(f"link in the original is gone from the revision and no comment asked for that: {url}. "
                            "Put it back, or list the cut wording with the link in it under removed on the comment that asked")
    return problems, warnings


def plan_table(data, original):
    """The interpretation table, as Markdown, plus anything that looks off before editing starts."""
    notes, lines = [], []
    lines.append("| # | Reviewer | About | Comment | Read as | Theme | Plan |")
    lines.append("|---|---|---|---|---|---|---|")
    ids = [r["id"] for r in data["comments"]]
    for row in data["comments"]:
        rid = row["id"] or "?"
        status = str(row.get("status", "")).strip().lower()
        if status not in STATUSES:
            notes.append(f'comment {rid}: plan must be one of {", ".join(STATUSES)}')
        if not str(row.get("reading", "")).strip():
            notes.append(f"comment {rid}: no reading yet")
        anchor = " ".join(str(row.get("anchor", "")).split())
        if anchor and original is not None and not snippet_spans(anchor, original):
            notes.append(f'comment {rid}: the text it points at ("{anchor[:60]}") is not in the draft. The draft may have changed since the comment was written; check before editing')
        for other in as_list(row["conflicts_with"]):
            if other not in ids:
                notes.append(f'comment {rid}: conflicts_with names "{other}", which is not a comment id')
            elif status != "decision" and not str(row.get("settled_by", "")).strip():
                notes.append(f"comment {rid}: conflicts with comment {other}. Put the choice to the author or say what settled it")
        plan = PLAN_WORDS.get(status, status or "?")
        if anchor and original is not None:
            places = snippet_spans(anchor, original)
            walls = [ps for p in data["protect"] for ps in snippet_spans(p, original)]
            guarded = [s for s in places if any(overlaps(s, w[0], w[1]) for w in walls)]
            if guarded and len(guarded) == len(places):
                plan += " (in a passage the author said to leave alone)"
                if status == "changed":
                    notes.append(f"comment {rid}: it points at a passage the author said to leave alone. Put it to the author (status decision) with suggested wording in the result")
            elif guarded:
                plan += " (the same words also sit in a passage the author said to leave alone)"
        if as_list(row["conflicts_with"]):
            plan += f" (conflicts with {', '.join(as_list(row['conflicts_with']))})"
        said = " ".join(str(row.get("comment", "")).split())
        said = (said[:140] + "...") if len(said) > 140 else said
        if row["replies"]:
            said += f" (+{len(row['replies'])} repl{'ies' if len(row['replies']) != 1 else 'y'})"
        cells = [rid, row.get("reviewer", ""), f'"{anchor[:70]}"' if anchor else "whole draft",
                 said, row.get("reading", ""), row.get("theme", ""), plan]
        lines.append("| " + " | ".join(" ".join(str(c).split()).replace("|", "/") for c in cells) + " |")
    if data["resolved"]:
        lines.append("")
        lines.append(f"Already resolved and left alone: {len(data['resolved'])} comment(s).")
    return "\n".join(lines), notes


# ---------------------------------------------------------------- output

def segments(ops, blue_spans):
    """Flatten the comparison into (kind, text, change number) pieces of the revised draft.
    kind: same, new, blue, moved, old (replaced wording), cut (removed outright),
    brk (a paragraph break added or removed), ref (where the change number goes)."""
    out = []
    for op in ops:
        if op["same"]:
            pieces = [("moved" if op.get("moved_text") else "same", op["b"], op["b_start"])]
        else:
            a_words, b_words = op["a"].strip(), op["b"].strip()
            show_old = bool(a_words) and not op["accepted"]
            kind = "same" if op["accepted"] else ("moved" if op["moved"] else "new")
            lead, tail = trim(op)
            b = op["b"]
            core_end = len(b) - tail
            if not b_words:
                kind = "same"
            pieces = [("same", b[:lead], op["b_start"]), ("old", "", 0), (kind, b[lead:core_end], op["b_start"] + lead),
                      ("ref", "", 0), ("same", b[core_end:], op["b_start"] + core_end)]
            if not b_words:  # nothing but spacing on the new side: the note goes before the spacing
                pieces = [pieces[3], pieces[2]]
        for kind, text, start in pieces:
            if kind == "old":
                if show_old and b_words:
                    out.append(("old", " ".join(op["a"].split()), op["n"]))
                continue
            if kind == "ref":
                if show_old and not b_words:
                    lead_space = " " if op["a"][:1].isspace() and "\n" not in op["a"][:len(op["a"]) - len(op["a"].lstrip())] else ""
                    out.append(("cut", lead_space + " ".join(op["a"].split()), op["n"]))
                elif not a_words and not b_words and not op["accepted"]:
                    out.append(("brk", "", op["n"]))
                if not op["accepted"]:
                    out.append(("ref", "", op["n"]))
                continue
            if not text:
                continue
            pos = 0
            for b0, b1 in blue_spans:
                lo, hi = max(b0 - start, 0), min(b1 - start, len(text))
                if lo < hi:
                    if lo > pos:
                        out.append((kind, text[pos:lo], op.get("n")))
                    out.append(("blue", text[lo:hi], op.get("n")))
                    pos = hi
            if pos < len(text):
                out.append((kind, text[pos:], op.get("n")))
    return join_blue(out)


def join_blue(segs):
    """Keep each blue passage in one piece. Where a blue passage runs across a change, the removed
    wording is shown just before it and the change number just after, so the passage is one
    continuous mark and no word inside it is marked on its own."""
    out, i = [], 0
    while i < len(segs):
        if segs[i][0] != "blue":
            out.append(segs[i])
            i += 1
            continue
        j = last = i
        while j < len(segs) and segs[j][0] in ("blue", "old", "cut", "ref", "brk"):
            if segs[j][0] == "blue":
                last = j
            j += 1
        run = segs[i:last + 1]
        out.extend(seg for seg in run if seg[0] in ("old", "cut", "brk"))
        out.append(("blue", "".join(seg[1] for seg in run if seg[0] == "blue"), run[0][2]))
        out.extend(seg for seg in run if seg[0] == "ref")
        i = last + 1
    return out


def marked_text(segs):
    wrap = {"new": "{+%s+}", "blue": "{?%s?}", "old": "{-%s-}"}
    out = []
    for kind, text, _ in segs:
        if kind == "ref":
            continue
        if kind == "brk":
            out.append("{+¶+}")
            continue
        kind = "old" if kind == "cut" else kind
        if kind in wrap:
            if kind == "old":
                out.append(wrap[kind] % text)
                continue
            lines = text.split("\n")
            out.append("\n".join((wrap[kind] % ln) if ln.strip() else ln for ln in lines))
        else:
            out.append(text)
    return "".join(out)


def thread_text(row):
    parts = [str(row.get("comment", "")).strip()]
    parts += [f"Reply: {r}" if not isinstance(r, dict) else f"Reply, {r.get('reviewer', '')}: {r.get('text', '')}" for r in row["replies"]]
    return [p for p in parts if p]


def needs_you(data, warnings):
    """What the author has to decide or check: a list of (lead, row ids, text, blue text)."""
    out, seen = [], set()
    by_id = {r["id"]: r for r in data["comments"]}
    for row in data["comments"]:
        if row.get("status") != "decision" or row["id"] in seen:
            continue
        group = [row["id"]] + [c for c in as_list(row["conflicts_with"]) if by_id.get(c, {}).get("status") == "decision"]
        seen.update(group)
        out.append(("Decide", group, str(row.get("result", "")), ""))
    for row in data["comments"]:
        if row.get("status") == "question":
            out.append(("Question answered", [row["id"]], str(row.get("result", "")), ""))
    for text, rows in zip(data.get("_blue_text", []), data.get("_blue_rows", [])):
        if not all(by_id.get(r, {}).get("status") == "decision" for r in rows) or not rows:
            out.append(("Check the blue text", rows, "", " ".join(text.split())))
    for w in warnings:
        out.append(("Confirm", [], w, ""))
    return out


def reply_lines(data, hunks, warnings):
    """The count line and the "Needs you" list for the reply, both built from the rows so they
    cannot disagree with each other or with the table."""
    rnd = data.get("round")
    lines = [(f"Round {rnd}: " if rnd else "") + summary_line(data, hunks), ""]
    needs = needs_you(data, warnings)
    if not needs:
        return lines + ["Needs you: nothing."]
    lines.append(f"Needs you ({len(needs)})")
    for lead, rows, text, blue in needs:
        who = f", comment{'s' if len(rows) > 1 else ''} {' and '.join(rows)}" if rows else ""
        lines.append(f"- {lead}{who}: " + (text or f"{{?{blue}?}}"))
    return lines


def summary_line(data, hunks):
    counts = {s: sum(1 for r in data["comments"] if r.get("status") == s) for s in STATUSES}
    bits = [f"{counts['changed']} changed", f"{counts['declined']} declined",
            f"{counts['decision']} need your decision", f"{counts['question']} answered as a question"]
    if counts["noted"]:
        bits.append(f"{counts['noted']} with nothing to change")
    marked = sum(1 for h in hunks if not h["accepted"])
    n = len(data["comments"])
    return f"{n} comment{'s' if n != 1 else ''}: {', '.join(bits)}. {marked} change{'s' if marked != 1 else ''} marked."


def text_report(data, hunks, segs, warnings):
    lines = ["KEY", "{+text+}  added or reworded this round ({+¶+} is a paragraph break added or removed)", "{-text-}  removed",
             "{?text?}  suggested or not yet verified: needs the author's check",
             "No mark    unchanged, or already approved", ""]
    if data.get("_own_braces"):
        lines[-1:] = ["Note: this draft has curly-brace marks of its own in its text. Those were in the original and are part of the draft.", ""]
    lines += ["SUMMARY"] + reply_lines(data, hunks, warnings) + [""]
    lines += ["COMMENTS", "",
              "| # | Reviewer | Comment | Outcome | What was done |", "|---|---|---|---|---|"]
    for row in data["comments"]:
        anchor = " ".join(str(row.get("anchor", "")).split())
        cells = [row["id"], row.get("reviewer", ""), (f'On "{anchor}": ' if anchor else "") + " / ".join(thread_text(row)),
                 STATUSES.get(row.get("status"), row.get("status", "")), row.get("result", "")]
        lines.append("| " + " | ".join(" ".join(str(c).split()).replace("|", "/") for c in cells) + " |")
    if data["other_changes"]:
        lines += ["", "OTHER CHANGES"]
        for row in data["other_changes"]:
            src = f" (follows comment {', '.join(as_list(row['from']))})" if as_list(row["from"]) else ""
            lines.append(f"- {row['id']}: {row.get('because', '')}{src}")
    lines += ["", "REVISED DRAFT", "", marked_text(segs)]
    return "\n".join(lines).rstrip() + "\n"


CSS = """
:root{color-scheme:light}
*{box-sizing:border-box}
body{margin:0;background:#fafaf8;color:#1a1a1a;font-family:system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;
font-size:17px;line-height:1.6;font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1}
main{max-width:920px;margin:0 auto;padding:48px 24px 96px}
h1{font-size:28px;line-height:1.25;font-weight:600;margin:0 0 8px;text-wrap:balance}
h2{font-size:20px;line-height:1.3;font-weight:600;margin:48px 0 12px;text-wrap:balance}
p{margin:0 0 16px}
.muted{color:#5c5a55}
.key{margin:16px 0 0;padding:0;list-style:none;display:flex;flex-wrap:wrap;gap:8px 24px;font-size:15px}
.new{color:__RED__;text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px}
.blue{color:__BLUE__;text-decoration:underline dashed;text-decoration-thickness:1px;text-underline-offset:3px}
.moved{text-decoration:underline dotted;text-decoration-thickness:1px;text-underline-offset:3px}
del{color:#6b6964;text-decoration:line-through}
.draft del.swap{margin-right:4px}
.ref{font-size:12px;line-height:0;vertical-align:super;margin-left:2px;user-select:none}
.ref a,td a,.needs a{color:#1a1a1a}
.vh{position:absolute;opacity:0;width:1px;height:1px}
.toggle{display:inline-block;font-size:15px;margin:0 0 16px;text-decoration:underline;text-underline-offset:3px;cursor:pointer}
.when-off{display:none}
#show-removed:not(:checked) ~ section .draft del{display:none}
#show-removed:not(:checked) ~ section .when-on{display:none}
#show-removed:not(:checked) ~ section .when-off{display:inline}
#show-removed:focus-visible ~ section .toggle{outline:2px solid #1a1a1a;outline-offset:2px}
.wrap{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.5}
th,td{text-align:left;vertical-align:top;padding:12px 16px 12px 0;border-bottom:1px solid #d4d2cc;word-break:normal;overflow-wrap:normal}
th{font-weight:600}
tr:last-child td{border-bottom:0}
td.num,th.num{width:40px}
td.out{min-width:140px}
td.said{min-width:240px}
td.done{min-width:240px}
.anchor{color:#5c5a55;display:block;margin-bottom:4px}
.reply{display:block;margin-top:4px}
.needs{margin:0;padding-left:20px}
.needs li{margin-bottom:8px}
.draft p{white-space:pre-wrap;margin:0}
.draft .h{font-weight:600}
.draft .gap{height:16px}
details{margin-top:48px}
summary{font-size:20px;font-weight:600;cursor:pointer}
details .draft{margin-top:16px;color:#5c5a55}
.draft p,.needs li{overflow-wrap:break-word}
@media (max-width:640px){
body{font-size:16px}main{padding:32px 16px 64px}
.wrap{overflow-x:visible}
table,tbody,tr,td{display:block;width:auto}
thead{display:none}
tr{padding:12px 0;border-bottom:1px solid #d4d2cc}
tr:last-child{border-bottom:0}
td,td.num,td.out,td.said,td.done{width:auto;min-width:0;padding:0 0 8px;border-bottom:0;overflow-wrap:break-word}
td::before{content:attr(data-label);display:block;font-size:13px;color:#5c5a55}
}
@media print{.toggle{display:none}details{display:none}}
"""


def draft_html(segs, row_anchor):
    """Turn the pieces into paragraphs. Text is shown as typed; heading lines are set in a heavier weight."""
    blocks, line, plain = [], [], []

    def flush():
        raw = "".join(plain)
        if not raw.strip() and not line:
            blocks.append('<p class="gap"></p>')
        else:
            cls = ' class="h"' if re.match(r"\s*#{1,6}\s", raw) else ""
            blocks.append(f"<p{cls}>{''.join(line)}</p>")
        line.clear()
        plain.clear()

    for kind, text, n in segs:
        if kind == "ref":
            rows = row_anchor.get(n, [])
            links = ", ".join(f'<a href="#row-{html.escape(r)}">{html.escape(r)}</a>' for r in rows)
            if links:
                line.append(f'<span class="ref" id="change-{n}">{links}</span>')
            continue
        if kind == "brk":
            line.append('<span class="new" title="A paragraph break was added or removed here.">¶</span>')
            continue
        if kind in ("old", "cut"):
            cls = ' class="swap"' if kind == "old" else ""
            line.append(f"<del{cls}>{html.escape(text)}</del>")
            continue
        parts = text.split("\n")
        for i, part in enumerate(parts):
            if i:
                flush()
            if not part:
                continue
            plain.append(part)
            esc = html.escape(part)
            if kind == "same":
                line.append(esc)
            elif kind == "moved":
                line.append(f'<span class="moved" title="Moved. The wording is unchanged.">{esc}</span>')
            else:
                line.append(f'<span class="{kind}">{esc}</span>')
    flush()
    out, last_gap = [], True
    for b in blocks:
        gap = b == '<p class="gap"></p>'
        if gap and last_gap:
            continue
        out.append(b)
        last_gap = gap
    return "\n".join(out)


def plain_html(text):
    return draft_html([("same", text, None)], {})


def page(data, title, original, hunks, segs, warnings, red, blue):
    e = html.escape
    row_anchor = {h["n"]: h["rows"] for h in hunks}
    changes_for = {}
    for h in hunks:
        if h["accepted"]:
            continue
        for rid in h["rows"]:
            changes_for.setdefault(rid, []).append(h["n"])

    def change_links(rid):
        ns = changes_for.get(rid, [])
        if not ns:
            return ""
        links = ", ".join(f'<a href="#change-{n}">{n}</a>' for n in ns)
        return f'<span class="reply muted">Change {links}</span>' if len(ns) == 1 else f'<span class="reply muted">Changes {links}</span>'

    rows_html = []
    for row in data["comments"]:
        thread = thread_text(row)
        said = ""
        anchor = " ".join(str(row.get("anchor", "")).split())
        if anchor:
            said += f'<span class="anchor">On: “{e(anchor)}”</span>'
        said += e(thread[0]) if thread else ""
        said += "".join(f'<span class="reply">{e(t)}</span>' for t in thread[1:])
        rid = row["id"]
        rows_html.append(
            f'<tr id="row-{e(rid)}"><td class="num" data-label="Comment">{e(rid)}</td><td data-label="Reviewer">{e(str(row.get("reviewer", "")))}</td>'
            f'<td class="said" data-label="Said">{said}</td><td class="out" data-label="Outcome">{e(STATUSES.get(row.get("status"), str(row.get("status", ""))))}</td>'
            f'<td class="done" data-label="What was done">{e(str(row.get("result", "")))}{change_links(rid)}</td></tr>')
    other_html = []
    for row in data["other_changes"]:
        rid = row["id"]
        src = f"Follows comment {', '.join(as_list(row['from']))}" if as_list(row["from"]) else "Not tied to one comment"
        other_html.append(
            f'<tr id="row-{e(rid)}"><td class="num" data-label="Change">{e(rid)}</td><td data-label="Source">{e(src)}</td>'
            f'<td class="done" data-label="Why">{e(str(row.get("because", "")))}{change_links(rid)}</td></tr>')

    needs = []
    for lead, rows, text, blue_text in needs_you(data, warnings):
        links = " and ".join(f'<a href="#row-{e(r)}">{e(r)}</a>' for r in rows)
        who = f", comment{'s' if len(rows) > 1 else ''} {links}" if rows else ""
        body = e(text) if text else f'<span class="blue">{e(blue_text)}</span>'
        needs.append(f"<li>{e(lead)}{who}: {body}</li>")

    rnd = data.get("round")
    lead = f"Round {e(str(rnd))}. " if rnd else ""
    parts = [
        "<!doctype html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{e(title)}</title>",
        "<style>" + CSS.replace("__RED__", red).replace("__BLUE__", blue) + "</style>",
        "</head>", "<body>", "<main>",
        '<input type="checkbox" id="show-removed" class="vh" checked>',
        "<section>", f"<h1>{e(title)}</h1>",
        f'<p class="muted">{lead}{e(summary_line(data, hunks))}</p>',
        '<ul class="key">',
        '<li><span class="new">Text like this</span> was added or reworded this round.</li>',
        '<li><span class="blue">Text like this</span> is suggested or not yet verified, and needs your check.</li>',
        "<li>Plain text is unchanged or already approved.</li>",
        "<li><del>Struck through</del> is text that was removed.</li>",
        "</ul>",
    ]
    parts.append("</section>")
    if needs:
        parts += ["<section>", "<h2>Needs you</h2>", '<ul class="needs">'] + needs + ["</ul>", "</section>"]
    parts += ["<section>", "<h2>Each comment and what was done</h2>", '<div class="wrap">', "<table>",
              '<thead><tr><th class="num">#</th><th>Reviewer</th><th>Comment</th><th>Outcome</th><th>What was done</th></tr></thead>',
              "<tbody>"] + rows_html + ["</tbody>", "</table>", "</div>", "</section>"]
    if other_html:
        parts += ["<section>", "<h2>Other changes</h2>",
                  '<p class="muted">Edits that follow from a comment but sit somewhere else in the draft, and wording cleanup of new text.</p>',
                  '<div class="wrap">', "<table>",
                  '<thead><tr><th class="num">#</th><th>Source</th><th>Why</th></tr></thead>', "<tbody>"]
        parts += other_html + ["</tbody>", "</table>", "</div>", "</section>"]
    parts += ["<section>", "<h2>Revised draft</h2>",
              '<label class="toggle" for="show-removed"><span class="when-on">Hide removed text</span>'
              '<span class="when-off">Show removed text</span></label>',
              '<div class="draft">', draft_html(segs, row_anchor), "</div>", "</section>",
              "<section>", "<details>", "<summary>Earlier version, untouched</summary>",
              '<div class="draft">', plain_html(original), "</div>", "</details>", "</section>",
              "</main>", "</body>", "</html>"]
    return "\n".join(parts) + "\n"


# ---------------------------------------------------------------- commands

def cmd_plan(args):
    data = load_comments(args.comments, "plan")
    original = read_text(args.original, "original draft") if args.original else None
    table, notes = plan_table(data, original)
    print(table)
    if notes:
        print("\nCheck before editing:")
        for n in notes:
            print(f"- {n}")
    stamp = read_stamp(args.comments)
    if stamp is None:
        stamp = {"code": "".join(random.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(4)), "time": time.time()}
        write_text(args.comments + ".plan", json.dumps(stamp))
    print(f"\nPlan code: {stamp['code']}")
    print("BEFORE ANY EDIT: the author cannot see what this script prints, and cannot see your reasoning either. "
          'Write the full table above as message text, under the heading "How each comment was read", every row '
          "written out. Then write the revised draft and pass "
          f"--plan {stamp['code']} to build. The final reply starts with this same table.")
    return EXIT_PROBLEMS if notes else EXIT_OK


def read_stamp(comments_path):
    """The note plan leaves beside the comment list: its code and when it first ran."""
    try:
        with open(comments_path + ".plan", encoding="utf-8") as f:
            stamp = json.load(f)
        return stamp if isinstance(stamp, dict) and "code" in stamp and "time" in stamp else None
    except (OSError, ValueError):
        return None


def parse_accept(value):
    if not value:
        return set()
    if value.strip().lower() == "all":
        return "all"
    try:
        return {int(v) for v in re.split(r"[,\s]+", value.strip()) if v}
    except ValueError:
        fail('--accept takes change numbers ("2,5") or "all"')


def cmd_build(args):
    for color in (args.changed_color, args.unverified_color):
        if not HEX_RX.match(color):
            fail(f'"{color}" is not a color like #CC0000')
    data = load_comments(args.comments, "build")
    original = read_text(args.original, "original draft")
    revised_raw = read_text(args.revised, "revised draft")
    stamp = read_stamp(args.comments)
    if stamp is None or not args.plan or args.plan.strip().upper() != str(stamp["code"]).upper():
        fail("build needs the code that plan prints (--plan CODE). Run plan, write its table in the chat for the author, "
             "and only then write the revised draft and build")
    if os.path.getmtime(args.revised) < float(stamp["time"]) - 1:
        fail(f"the revised draft ({args.revised}) was written before the interpretation table was made. The author sees "
             "the plan first: write the table in the chat, then write the revised draft again")
    if max(len(original), len(revised_raw)) > MAX_CHARS:
        fail(f"this draft is too long to compare in one go ({max(len(original), len(revised_raw)) // 1000:,} thousand characters; "
             f"the limit is {MAX_CHARS // 1000:,} thousand). Split it into chapters or sections and run each one")
    for m in re.finditer(r"\{\+.+?\+\}|\{-.+?-\}", revised_raw, re.S):
        if m.group(0) not in original:  # the same text in the original is part of the draft, not a mark
            fail(f"the revised draft has a change mark typed into it: {m.group(0)[:60]}. Give the plain revised text; "
                 "the marks are added here")
    revised, blue_spans = strip_blue(revised_raw, original)
    data["_own_braces"] = bool(re.search(r"\{[+?-].+?[+?-]\}", original, re.S))
    reduced_a, reduced_b, lifted = lift_moved(original, revised)
    diff_notes = []
    ops = put_back(compare(reduced_a, reduced_b, diff_notes), lifted)
    hunks = number_hunks(ops, parse_accept(args.accept))
    problems, warnings = check(data, original, reduced_a, revised, blue_spans, hunks)
    data["_notes"].extend(diff_notes)
    segs = segments(ops, blue_spans)
    print(summary_line(data, hunks))
    for h in hunks:
        old, new = " ".join(h["a"].split()), " ".join(h["b"].split())
        tag = " (accepted)" if h["accepted"] else (" (moved)" if h["moved"] else "")
        shown = f'"{old}" -> "{new}"' if old and new else (f'+ "{new}"' if new else (f'- "{old}"' if old else "paragraph break added or removed"))
        print(f"  change {h['n']}{tag} [{', '.join(h['rows']) or 'untied'}]: {shown}")
    if blue_spans:
        print(f"{len(blue_spans)} passage(s) marked blue for the author to check.")
    for w in warnings:
        print(f"for the author to confirm: {w}")
    for note in data.get("_notes", []):
        print(f"look again: {note}")
    wanted = [f for f in (args.out, args.text, args.clean, args.json) if f]
    if problems:
        print(f"\nNOT READY: {len(problems)} problem(s)")
        for p in problems:
            print(f"- {p}")
        print("\nNothing was written. Fix the problems and run the build again.")
        stale = [f for f in wanted if os.path.exists(f)]
        if stale:
            print("Out of date, from an earlier run: " + ", ".join(stale))
        return EXIT_PROBLEMS
    t = data["_tally"]
    print(f"All checks passed: {len(hunks)} change(s) each tied to a comment or reason, {t['literal']} quoted replacement(s) word for word, "
          f"{len(data['protect'])} protected passage(s) untouched, {t['gone']} removed claim(s) gone everywhere, "
          f"{len(t['conflicts'])} conflict(s) put to the author or settled, "
          f"{t['links_kept']} link(s) kept, {t['links_removed']} removed on request.")
    print('\nFOR THE REPLY. The first thing in the reply is the heading "How each comment was read" and the interpretation '
          "table, before any summary sentence. After the table, copy the lines below as they are. Do not write a count "
          "or a nothing-needs-you sentence of your own.\n")
    print("\n".join(reply_lines(data, hunks, warnings)))
    print()
    title = args.title or data.get("title") or "Revised draft"
    if args.out:
        write_text(args.out, page(data, str(title), original, hunks, segs, warnings, args.changed_color, args.unverified_color))
    if args.text:
        write_text(args.text, text_report(data, hunks, segs, warnings))
    if args.clean:
        write_text(args.clean, revised)
    if args.json:
        listing = {"changes": [{"n": h["n"], "old": h["a"].strip(), "new": h["b"].strip(), "start": h["b_start"] + trim(h)[0],
                                "end": h["b_start"] + len(h["b"]) - trim(h)[1], "moved": h["moved"], "accepted": h["accepted"],
                                "rows": h["rows"]} for h in hunks],
                   "to_check": [{"text": revised[b0:b1], "start": b0, "end": b1} for b0, b1 in blue_spans],
                   "to_confirm": warnings}
        write_text(args.json, json.dumps(listing, indent=2, ensure_ascii=False) + "\n")
    if wanted:
        print("Wrote: " + ", ".join(wanted))
    return EXIT_OK


def main():
    ap = argparse.ArgumentParser(description="Mark what changed in a revised draft and tie each change to a reviewer comment.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="print the interpretation table before editing")
    p.add_argument("--comments", required=True)
    p.add_argument("--original")
    b = sub.add_parser("build", help="check the revision and write the marked copies")
    b.add_argument("--plan", help="the code that plan printed")
    b.add_argument("--original", required=True)
    b.add_argument("--revised", required=True)
    b.add_argument("--comments", required=True)
    b.add_argument("--out", help="review page (one HTML file, opens from disk)")
    b.add_argument("--text", help="plain-text copy with {+added+} {-removed-} {?to check?} marks and the comment table")
    b.add_argument("--clean", help="the revised draft with no marks")
    b.add_argument("--json", help="the list of changes with their places in the clean text (for tools that color a document)")
    b.add_argument("--accept", help='change numbers the author approved ("2,5" or "all"); they go back to plain text')
    b.add_argument("--title")
    b.add_argument("--changed-color", default="#CC0000")
    b.add_argument("--unverified-color", default="#0B57D0")
    args = ap.parse_args()
    try:
        code = cmd_plan(args) if args.cmd == "plan" else cmd_build(args)
    except Exception as e:  # a readable line, never a traceback
        fail(f"unexpected error ({type(e).__name__}): {e}")
    sys.exit(code)


if __name__ == "__main__":
    main()
