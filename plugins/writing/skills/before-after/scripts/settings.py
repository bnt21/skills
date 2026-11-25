#!/usr/bin/env python3
"""Shared settings for the before-after scripts. Python 3 standard library only.

Every script works with no settings file at all. House rules (optional) are read from, in this order,
later ones adding to or replacing earlier ones:

    ~/.config/before-after/config.json           an optional per-user config file
    ~/.claude/house-rules/before-after.json      personal
    <project>/.claude/house-rules/before-after.json   the user's project
    <workspace>/review.json  ->  "rules"         this one review (new_workspace.py --rules FILE fills it)

<project> is the folder given with --project, else the one the workspace remembers (review.json "project",
set when the workspace was made), else the folder the script is run from.

Keys (all optional):
    "assistant_name":   "Claude"     name used in the page's feedback labels
    "guidelines_files": []           style guides the author reads first; listed in the workspace BRIEF.md
    "label_prefixes":   []           extra line labels a copy doc uses, added to LABELS below ("Tagline", "Footer[^:]*")
    "site_names":       []           a meta title ending in "| <site name>" is an error ("Acme")
    "meta_title_max":   60           characters
    "meta_desc_max":    155          characters
    "meta_desc_target": 145          characters, quoted in the default reason
    "length_check":     "warn"       "warn" prints a review line, "error" fails validation, "off" skips the check
    "length_allowance": 0.10         how much longer than the line it replaces a proposal may run (0.10 = 10%)
    "word_ceilings":    {...}        most words allowed by line type; see WORD_CEILINGS below
    "why_check":        "warn"       an item with no reason: "warn", "error", or "off"
    "theme_css":        ""           path to a CSS file added after the page's own styles
    "kws_headers":      [...]        column headings of the evidence table; a page can set its own
    "kws_source":       ""           default caption under the evidence table; a page can set its own
    "remove_marker":    "[Proposed: remove this line]"   text written in place of a removed line (Google Docs only)
    "gdoc_bold_first_sentence": false   after writing to a Google Doc, bold the first sentence of each changed line
The Google Docs helpers read one more key, "google_auth_dir" (where the Google sign-in files live), from
~/.config/before-after/config.json only; see google-docs.md.

List keys add up across files, "word_ceilings" merges by name, everything else is replaced by the later file.
A relative path in "theme_css" or "guidelines_files" is read relative to the file that names it.
A value of the wrong kind, an unknown key, or a theme file that does not exist stops the run with one line
that names the key and the file (exit code 2).
"""
import json
import os
import re
import sys

PROG = os.path.basename(sys.argv[0]) if sys.argv and sys.argv[0] else "before-after"


def die(message):
    """Stop with a readable message. Exit code 2 means an error, never a result."""
    sys.stdout.flush()
    print(f"{PROG}: {message}", file=sys.stderr)
    sys.exit(2)


def _readable(kind, err, tb):
    """Uncaught errors print one plain line instead of a traceback."""
    if isinstance(err, FileNotFoundError):
        msg = f"file not found: {err.filename}"
    elif isinstance(err, (IsADirectoryError, NotADirectoryError, PermissionError)):
        msg = f"cannot read or write {err.filename}: {err.strerror}"
    elif isinstance(err, KeyError):
        msg = f"missing entry {err} (check review.json, the spec, and the items files)"
    elif isinstance(err, json.JSONDecodeError):
        msg = f"a file is not valid JSON: {err}"
    elif isinstance(err, KeyboardInterrupt):
        msg = "stopped"
    else:
        msg = f"unexpected problem ({kind.__name__}): {err}"
    sys.stdout.flush()
    print(f"{PROG}: {' '.join(str(msg).split())}", file=sys.stderr)
    sys.stderr.flush()
    os._exit(2)


sys.excepthook = _readable


def args(usage, values=(), switches=()):
    """Split the command line into (positional arguments, options). An unknown or incomplete option stops the run."""
    pos, opt, argv, i = [], {}, sys.argv[1:], 0
    while i < len(argv):
        a = argv[i]
        if a in values:
            if i + 1 >= len(argv): die(f"{a} needs a value\n\n{usage.strip()}")
            opt[a] = argv[i + 1]; i += 2
        elif a in switches:
            opt[a] = True; i += 1
        elif a in ("-h", "--help"):
            print(usage.strip()); sys.exit(0)
        elif a.startswith("--"):
            die(f"unknown option {a}\n\n{usage.strip()}")
        else:
            pos.append(a); i += 1
    return pos, opt


def read_json(path, what="file"):
    """Load a JSON file, or stop with one line saying which file and why."""
    if not os.path.isfile(path): die(f"{what} not found: {path}")
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (ValueError, UnicodeDecodeError) as e:
        die(f"{what} is not valid JSON: {path} ({e})")


def read_review(workspace):
    """Load <workspace>/review.json, or stop if the folder is not a workspace."""
    if not os.path.isdir(workspace): die(f"workspace folder not found: {workspace}")
    cfg = read_json(os.path.join(workspace, "review.json"), "workspace settings (run new_workspace.py first)")
    if not isinstance(cfg, dict) or not isinstance(cfg.get("sets"), dict): die(f"{os.path.join(workspace, 'review.json')} has no \"sets\" entry: it is not a review workspace")
    return cfg


# Line labels a copy doc may put in front of a line ("H2: Plans that grow with you"). Each entry is a regular
# expression fragment; "[^:]*" allows anything up to the colon ("CTA (primary)").
LABELS = [r"H[123]", "Sub", "Body", "Eyebrow", "Label", "Title", "Kicker", r"CTA[^:]*", r"Card \d+[^:]*",
          r"Step \d+", r"Row \d+", "What", "How", "When", r"Meta[^:]*"]

# Most words a proposed line may have, by label or line type. "bullet" covers list items with no label.
WORD_CEILINGS = {"H1": 6, "H2": 10, "Card": 25, "bullet": 25, "Body": 30, "What": 20, "How": 20, "When": 20}

DEFAULTS = {
    "assistant_name": "Claude",
    "guidelines_files": [],
    "label_prefixes": [],
    "site_names": [],
    "meta_title_max": 60,
    "meta_desc_max": 155,
    "meta_desc_target": 145,
    "length_check": "warn",
    "length_allowance": 0.10,
    "word_ceilings": dict(WORD_CEILINGS),
    "why_check": "warn",
    "theme_css": "",
    "kws_headers": ["Term", "Searches per month", "Difficulty", "Traffic potential", "Role on this page"],
    "kws_source": "",
    "remove_marker": "[Proposed: remove this line]",
    "gdoc_bold_first_sentence": False,
}
LIST_KEYS = ("guidelines_files", "label_prefixes", "site_names")
PATH_KEYS = ("theme_css", "guidelines_files")
CONFIG = os.path.expanduser("~/.config/before-after/config.json")
PERSONAL_DIR = os.path.expanduser("~/.claude/house-rules")
MODES = ("warn", "error", "off")


def _is_text_list(v): return isinstance(v, list) and all(isinstance(x, str) and x for x in v)
def _is_count(v): return isinstance(v, int) and not isinstance(v, bool) and v > 0


# key -> (test, what a good value looks like)
CHECKS = {
    "assistant_name": (lambda v: isinstance(v, str) and v.strip(), 'a name in quotes, like "Claude"'),
    "guidelines_files": (_is_text_list, 'a list of file paths, like ["style-guide.md"]'),
    "guidelines_file": (lambda v: isinstance(v, str), "one file path in quotes"),
    "label_prefixes": (_is_text_list, 'a list of labels, like ["Tagline"]'),
    "site_names": (_is_text_list, 'a list of names, like ["Acme"]'),
    "meta_title_max": (_is_count, "a whole number above 0"),
    "meta_desc_max": (_is_count, "a whole number above 0"),
    "meta_desc_target": (_is_count, "a whole number above 0"),
    "length_check": (lambda v: v in MODES, '"warn", "error", or "off"'),
    "why_check": (lambda v: v in MODES, '"warn", "error", or "off"'),
    "length_allowance": (lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 5, "a number from 0 up, like 0.1 for 10%"),
    "word_ceilings": (lambda v: isinstance(v, dict) and all(isinstance(k, str) and _is_count(n) for k, n in v.items()), 'line types and word counts, like {"H1": 8}'),
    "theme_css": (lambda v: isinstance(v, str), "one file path in quotes"),
    "kws_headers": (_is_text_list, "a list of column headings"),
    "kws_source": (lambda v: isinstance(v, str), "text in quotes"),
    "remove_marker": (lambda v: isinstance(v, str) and v.strip(), "text in quotes"),
    "gdoc_bold_first_sentence": (lambda v: isinstance(v, bool), "true or false"),
    "google_auth_dir": (lambda v: isinstance(v, str), "one folder path in quotes"),
}


def check_layer(layer, where, strict=True):
    """Stop on a rules file whose shape or values are wrong. `where` names the file in the message."""
    if not isinstance(layer, dict): die(f"{where} must be a set of \"key\": value pairs inside {{ }}, not a {type(layer).__name__}")
    for k, v in layer.items():
        if k not in CHECKS:
            if strict: die(f"unknown key \"{k}\" in {where} (the keys are listed at the top of scripts/settings.py)")
            continue
        test, want = CHECKS[k]
        if not test(v): die(f"\"{k}\" in {where} must be {want}; it is {json.dumps(v)[:60]}")
        if k == "label_prefixes":
            for frag in v:
                try: re.compile(frag)
                except re.error as e: die(f"\"label_prefixes\" in {where}: {frag!r} is not a usable pattern ({e})")


def _abs(p, base):
    p = os.path.expanduser(p)
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(base, p))


def absolute(layer, base):
    """Copy of a rules layer with its paths made absolute against the folder of the file that named them."""
    out = {}
    for k, v in layer.items():
        if k == "guidelines_file" and v:   # single-file spelling
            k, v = "guidelines_files", [v]
        if k in PATH_KEYS and v:
            v = [_abs(x, base) for x in v] if isinstance(v, list) else _abs(v, base)
        out[k] = v
    return out


def _merge(out, layer, base, where):
    for k, v in absolute(layer, base).items():
        if k in LIST_KEYS:
            out[k] = out.get(k, []) + [x for x in (v or []) if x not in out.get(k, [])]
        elif k == "word_ceilings":
            out[k] = {**out.get(k, {}), **(v or {})}
        else:
            out[k] = v
        out["_from"][k] = where


def project_dir(workspace=None, explicit=None):
    """The user's project folder: --project, else the one the workspace remembers, else the current folder."""
    if explicit:
        p = os.path.abspath(os.path.expanduser(explicit))
        if not os.path.isdir(p): die(f"project folder not found: {explicit}")
        return p
    if workspace:
        rj = os.path.join(workspace, "review.json")
        if os.path.isfile(rj):
            try: p = json.load(open(rj, encoding="utf-8")).get("project")
            except (ValueError, AttributeError, UnicodeDecodeError): p = None
            if isinstance(p, str) and os.path.isdir(p): return p
    return os.getcwd()


def load(workspace=None, project=None, review_name=None):
    """Return the merged settings. A missing file is skipped; a bad one stops the run with a readable line.
    review_name is the path to show in messages about the workspace's own rules (default: its review.json)."""
    out = {k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    out["_from"] = {}
    proj = project_dir(workspace, project); out["_project"] = proj
    files = [(CONFIG, False), (os.path.join(PERSONAL_DIR, "before-after.json"), True), (os.path.join(proj, ".claude", "house-rules", "before-after.json"), True)]
    for f, strict in files:
        if not os.path.isfile(f): continue
        layer = read_json(f, "house rules file"); check_layer(layer, f, strict)
        _merge(out, layer, os.path.dirname(f), f)
    if workspace:
        rj = os.path.join(workspace, "review.json")
        if os.path.isfile(rj):
            rules = read_json(rj, "workspace settings")
            rules = rules.get("rules") if isinstance(rules, dict) else None
            if rules is not None:
                where = f'"rules" in {review_name or rj}'; check_layer(rules, where); _merge(out, rules, workspace, where)
    try: label_re(out)
    except re.error as e: die(f"the label_prefixes in the house rules do not combine into a usable pattern ({e})")
    return out


def need_files(settings, theme=True, guides=False):
    """Stop when a file the house rules name does not exist."""
    t = settings.get("theme_css")
    if theme and t and not os.path.isfile(t): die(f"\"theme_css\" names a file that does not exist: {t} (set in {settings['_from'].get('theme_css', 'the house rules')})")
    if guides:
        for g in settings.get("guidelines_files") or []:
            if not os.path.isfile(g): die(f"\"guidelines_files\" names a file that does not exist: {g} (set in {settings['_from'].get('guidelines_files', 'the house rules')})")


def rule_files(settings):
    """House-rules prose files that exist, most specific first. They are guidelines too."""
    cands = [os.path.join(settings["_project"], ".claude", "house-rules", "before-after.md"), os.path.join(PERSONAL_DIR, "before-after.md")]
    return [c for c in cands if os.path.isfile(c)]


def label_re(settings, sep=True):
    """Regex matching a line's label. With sep, group 1 is the label, its colon, and one following space."""
    body = "|".join(LABELS + list(settings.get("label_prefixes") or []))
    return re.compile(rf"^((?:{body}): ?)") if sep else re.compile(rf"^(?:{body}):")
