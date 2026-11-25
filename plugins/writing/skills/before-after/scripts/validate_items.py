#!/usr/bin/env python3
"""validate_items.py <workspace> items/<slug>.json ... [--project <folder>] : check review items against <workspace>/dumps.

Errors (the file fails, exit code 1):
    a missing field, a repeated id, a "before" that is not exactly one line of the current text or spans
    a line break, a bad kind, markup that does not strip back to "after", a replacement equal to the
    original, a label ("H2:") dropped from a replacement, a move with no unique destination line, a meta
    title or description over its limit or with a wrong character count, a meta title ending in a site
    name from the house rules.
Review lines (printed, the file still passes unless house rules set the check to "error"):
    a proposal longer than the line it replaces, a line over the word ceiling for its type, an item
    with no reason. Fix the line, or keep it and say why in the item's "why".
Limits and lists come from settings.py and can be changed by house rules. make_items.py and build_site.py
run these same checks themselves.
"""
import html
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True   # leave no cache files in the skill folder
import settings

META = re.compile(r"^Meta (title|description) \((\d+) characters\): (.*)$")
KINDS = ("replace", "remove", "insert_before", "move", "append")
CHANGES = ("replace", "remove", "move")   # kinds that change the "before" line itself: one per line


def strip_tags(s):
    return html.unescape(re.sub(r"</?(mark|s)>", "", s))


def words(text, label_sep):
    """Word count of a line without its label or list/heading marker."""
    t = label_sep.sub("", text.strip(), count=1)
    t = re.sub(r"^(#{1,6}|[-*+]|\d+[.)])\s+", "", t)
    return len(t.split())


def line_type(text, para, label_sep):
    """Name used to look up the word ceiling: the label's first word, else the paragraph's style."""
    m = label_sep.match(text.strip())
    if m:
        return re.match(r"[A-Za-z]+\d?", m.group(1)).group(0)
    style = (para or {}).get("style", "")
    if style in ("HEADING_1", "HEADING_2"):
        return "H" + style[-1]
    return "bullet" if (para or {}).get("bullet") else ""


def count(txt, line):
    """How many times a line occurs in the current text; an exact, unique full line counts as one."""
    if not line: return 0
    n = txt.count(line)
    if n != 1 and sum(1 for l in txt.replace("\x0b", "\n").split("\n") if l.strip() == line) == 1: n = 1
    return n


def check_data(d, workspace, S, name="items"):
    """Return (errors, review lines) for one page of items (the parsed JSON of an items file)."""
    errs = []; notes = []
    LABEL = settings.label_re(S, sep=False); LABEL_SEP = settings.label_re(S)
    if not isinstance(d, dict): return [f"{name}: not an items file (expected {{...}})"], notes
    if d.get("html") and not d.get("items"):
        return errs, notes   # free-form page, nothing to anchor
    if not isinstance(d.get("items"), list) or not isinstance(d.get("tab"), str): return [f"{name}: an items file needs \"tab\" and a list of \"items\""], notes
    tp = os.path.join(workspace, "dumps", d["tab"] + ".txt")
    if not os.path.isfile(tp): return [f"{name}: no current text for tab {d['tab']!r} ({tp} is missing)"], notes
    txt = open(tp, encoding="utf-8").read()
    pj = os.path.join(workspace, "dumps", d["tab"] + ".json")
    paras = json.load(open(pj, encoding="utf-8"))["paras"] if os.path.exists(pj) else []
    soft = {"warn": notes, "error": errs}
    ids = set(); changed = {}
    for it in d["items"]:
        if not isinstance(it, dict): errs.append("an item is not a {...} entry"); continue
        i = it.get("id", "?")
        for k in ("id", "section", "kind", "before", "after", "after_html", "why"):
            if k not in it: errs.append(f"{i}: missing {k}")
        if i in ids: errs.append(f"{i}: duplicate id")
        ids.add(i)
        b = it.get("before", ""); after = it.get("after", ""); kind = it.get("kind")
        if not all(isinstance(it.get(k, ""), str) for k in ("id", "section", "before", "after", "after_html", "why", "to")): errs.append(f"{i}: every field must be text"); continue
        if not isinstance(it.get("to_end", False), bool): errs.append(f"{i}: \"to_end\" is true or left out"); continue
        if "\n" in b: errs.append(f"{i}: before spans a newline")
        n = count(txt, b)
        if kind == "append":
            if b: errs.append(f"{i}: a line added at the end has an empty \"before\"")
        elif n != 1: errs.append(f"{i}: before occurs {n} times in tab (need 1): {b[:70]!r}")
        if kind in CHANGES and b:
            if b in changed: errs.append(f"{i} and {changed[b]} both change the same line (one change per line): {b[:70]!r}")
            else: changed[b] = i
        if kind not in KINDS: errs.append(f"{i}: bad kind")
        meta = None
        if kind in ("insert_before", "move", "append"):
            if not after: errs.append(f"{i}: {kind} needs non-empty after")
            if strip_tags(it.get("after_html", "")) != after: errs.append(f"{i}: after_html stripped != after")
            meta = META.match(after or "") if kind == "insert_before" else None
            if meta:
                n = len(meta.group(3))
                if int(meta.group(2)) != n: errs.append(f"{i}: meta char count says {meta.group(2)}, text is {n}")
                if meta.group(1) == "title" and n > S["meta_title_max"]: errs.append(f"{i}: meta title {n} > {S['meta_title_max']}")
                if meta.group(1) == "description" and n > S["meta_desc_max"]: errs.append(f"{i}: meta description {n} > {S['meta_desc_max']}")
                if meta.group(1) == "title":
                    for site in S["site_names"]:
                        if re.search(r"[|\-–—:]\s*" + re.escape(site) + r"\s*$", meta.group(3), re.I):
                            errs.append(f"{i}: meta title ends in the site name {site!r}")
            if kind == "move":
                to = it.get("to", "")
                if it.get("to_end") is True:
                    if to: errs.append(f"{i}: a move to the end has an empty \"to\"")
                elif not to: errs.append(f"{i}: move needs \"to\", the line it goes above")
                elif to == b: errs.append(f"{i}: a line cannot move above itself")
                elif count(txt, to) != 1: errs.append(f"{i}: move destination occurs {count(txt, to)} times in tab (need 1): {to[:70]!r}")
        elif kind == "remove":
            if after != "": errs.append(f"{i}: remove needs after=''")
            if strip_tags(it.get("after_html", "")) != b: errs.append(f"{i}: remove after_html must be <s>before</s>")
        else:
            if strip_tags(it.get("after_html", "")) != after: errs.append(f"{i}: after_html stripped != after")
            if "<mark>" not in it.get("after_html", ""): errs.append(f"{i}: after_html has no <mark>")
            if after == b: errs.append(f"{i}: after == before")
            if kind == "replace" and LABEL.match(b) and not LABEL.match(after): errs.append(f"{i}: label prefix dropped in after")
        # Review checks: length and reason.
        out = soft.get(S["length_check"])
        rewrite = kind == "replace" or (kind == "move" and after != b)
        if out is not None and after and not meta and (rewrite or kind in ("insert_before", "append")):
            para = next((q for q in paras if b and b in q["text"]), None)
            aw = words(after, LABEL_SEP)
            if rewrite:
                bw = words(b, LABEL_SEP); cap = math.floor(bw * (1 + S["length_allowance"]) + 1e-9)
                if aw > max(bw, cap): out.append(f"{i}: proposal is {aw} words, the line it replaces is {bw} (limit {max(bw, cap)})")
            kind_of_line = line_type(after, para if rewrite else None, LABEL_SEP)
            ceiling = S["word_ceilings"].get(kind_of_line)
            if ceiling and aw > ceiling: out.append(f"{i}: {kind_of_line} line is {aw} words (ceiling {ceiling})")
        out = soft.get(S["why_check"])
        if out is not None and not str(it.get("why", "")).strip():
            out.append(f"{i}: no reason given (name the rule or the data point behind the edit)")
    return errs, notes


def check(path, workspace, S):
    """Return (errors, review lines) for one items file."""
    try:
        with open(path, encoding="utf-8") as f: d = json.load(f)
    except OSError as e: return [f"cannot read the file ({e.strerror})"], []
    except (ValueError, UnicodeDecodeError) as e: return [f"not valid JSON ({e})"], []
    return check_data(d, workspace, S, os.path.basename(path))


def report(label, errs, notes):
    """Print one file's result the way every script shows it. Returns True when the file passed."""
    if errs: print(label); [print("  ", x) for x in errs]
    else: print(label, "OK")
    for x in notes: print("   review:", x)
    return not errs


if __name__ == "__main__":
    pos, opt = settings.args(__doc__, values=("--project",))
    if len(pos) < 2: settings.die(__doc__.strip())
    HERE = os.path.abspath(os.path.expanduser(pos[0]))
    if not os.path.isdir(HERE): settings.die(f"workspace folder not found: {pos[0]}")
    S = settings.load(HERE, opt.get("--project"))
    bad = 0
    for p in pos[1:]:
        full = p if os.path.isabs(p) or os.path.exists(p) else os.path.join(HERE, p)
        if not report(p, *check(full, HERE, S)): bad += 1
    sys.exit(1 if bad else 0)
