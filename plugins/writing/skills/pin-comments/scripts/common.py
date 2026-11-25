#!/usr/bin/env python3
"""Shared pieces for the pin-comments scripts. Python 3 standard library only.

Every script works with no settings file at all. House rules (optional) are read from, in this
order, later ones replacing earlier ones:

    ~/.claude/house-rules/pin-comments.json              personal
    <project>/.claude/house-rules/pin-comments.json      the user's project
    the file given with --rules                          this one review

<project> is the folder given with --project, else the folder the script is run from.

Keys (all optional):
    "theme_css":           ""        path to a CSS file added after the page's own styles
    "assistant_name":      "Claude"  name shown on proposed changes and replies the assistant writes
    "return_instructions": ""        one line in the Export box that says where to send the file
    "shared_api":          ""        address of a comments endpoint, for one shared thread (see hosting.md)
    "lang":                "en"      language code of the page
    "show_help":           true      show the how-to card on a reviewer's first visit
    "max_comments":        500       most comments one page or one read will take; more is refused
    "max_file_mb":         5         largest comments file, in megabytes, that is read; larger is refused

A relative path in "theme_css" is read relative to the file that names it. A value of the wrong
kind, an unknown key, or a theme file that does not exist stops the run with one line that names
the key and the file (exit code 2).

Exit codes for every script: 0 success. 1 the script ran and found problems; nothing was written.
2 the script could not run as asked; the reason is one plain line.
"""
import json
import os
import re
import sys

PROG = os.path.basename(sys.argv[0]) if sys.argv and sys.argv[0] else "pin-comments"
SKILL = "pin-comments"
FORMAT = "pin-comments"


def die(message):
    """Stop with a readable message. Exit code 2 means an error, never a result."""
    sys.stdout.flush()
    print(f"{PROG}: {' '.join(str(message).split())}", file=sys.stderr)
    sys.exit(2)


def _readable(kind, err, tb):
    """Uncaught errors print one plain line instead of a traceback."""
    if isinstance(err, FileNotFoundError):
        msg = f"file not found: {err.filename}"
    elif isinstance(err, OSError):
        msg = f"cannot read or write {err.filename or 'a file'}: {err.strerror or err}"
    elif isinstance(err, UnicodeDecodeError):
        msg = "a file is not UTF-8 text; save it as UTF-8 and try again"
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


def parse_args(usage, values=(), switches=(), repeat=()):
    """Split the command line into (positional arguments, options). An unknown or incomplete option stops the run."""
    pos, opt, argv, i = [], {}, sys.argv[1:], 0
    while i < len(argv):
        a = argv[i]
        if a in values or a in repeat:
            if i + 1 >= len(argv):
                die(f"{a} needs a value. Run with --help to see the options.")
            if a in repeat:
                opt.setdefault(a, []).append(argv[i + 1])
            else:
                opt[a] = argv[i + 1]
            i += 2
        elif a in switches:
            opt[a] = True
            i += 1
        elif a in ("-h", "--help"):
            print(usage.strip())
            sys.exit(0)
        elif a.startswith("--"):
            die(f"unknown option {a}. Run with --help to see the options.")
        else:
            pos.append(a)
            i += 1
    return pos, opt


def read_text(path, what="file"):
    """Read a UTF-8 text file exactly as it is (line endings kept), or stop with one line."""
    if not os.path.isfile(path):
        die(f"{what} not found: {path}")
    try:
        with open(path, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        die(f"{what} is not UTF-8 text: {path}. Save it as UTF-8 and try again.")
    except OSError as e:
        die(f"cannot read {what} {path}: {e.strerror}")
    return text


def read_json(path, what="file"):
    text = read_text(path, what)
    if not text.strip():
        die(f"{what} is empty: {path}")
    try:
        return json.loads(text)
    except ValueError as e:
        die(f"{what} is not valid JSON: {path} ({e})")


def write_atomic(path, text):
    """Write the whole file or nothing: a temporary file beside it, then one rename."""
    folder = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(folder, "." + os.path.basename(path) + ".tmp")
    try:
        os.makedirs(folder, exist_ok=True)
        with open(tmp, "wb") as f:
            f.write(text.encode("utf-8"))
        os.replace(tmp, path)
    except OSError as e:
        die(f"cannot write {path}: {e.strerror or e}. Choose a place that can be written to.")
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def norm(s):
    """Text with every run of white space as one space, the way the page indexes it."""
    return re.sub(r"[\s ]+", " ", str(s if s is not None else "")).strip()


def clip(s, n):
    s = norm(s)
    return s if len(s) <= n else s[: n - 1] + "…"


# ---------------------------------------------------------------- settings

DEFAULTS = {
    "theme_css": "",
    "assistant_name": "Claude",
    "return_instructions": "",
    "shared_api": "",
    "lang": "en",
    "show_help": True,
    "max_comments": 500,
    "max_file_mb": 5,
}


def _check_settings(data, path):
    if not isinstance(data, dict):
        die(f"settings file must hold one JSON object: {path}")
    out = {}
    for key, value in data.items():
        if key not in DEFAULTS:
            die(f'unknown setting "{key}" in {path}. Known settings: {", ".join(sorted(DEFAULTS))}.')
        want = type(DEFAULTS[key])
        if want is int:
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100000:
                die(f'setting "{key}" in {path} must be a whole number from 1 to 100000.')
        elif not isinstance(value, want) or (want is not bool and isinstance(value, bool)):
            die(f'setting "{key}" in {path} must be {"true or false" if want is bool else "text in quotes"}.')
        if key == "theme_css" and value:
            value = value if os.path.isabs(value) else os.path.join(os.path.dirname(os.path.abspath(path)), value)
            if not os.path.isfile(value):
                die(f'setting "theme_css" in {path} names a file that does not exist: {value}')
        if key == "shared_api" and value:
            check_api(value, f'setting "shared_api" in {path}')
        if key == "lang" and not re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*", value):
            die(f'setting "lang" in {path} must be a language code such as "en" or "pt-BR".')
        out[key] = value
    return out


def check_api(value, where):
    if not re.match(r"^(https?://[^\s\"'<>]+|/[^\s\"'<>]*)$", value):
        die(f"{where} must be a web address that starts with https:// (or a path that starts with /).")


def project_dir(opt):
    folder = opt.get("--project") or os.getcwd()
    if not os.path.isdir(folder):
        die(f"project folder not found: {folder}")
    return os.path.abspath(folder)


def load_settings(opt):
    """Defaults, then personal, project, and --rules settings. Returns (settings, files read)."""
    project = project_dir(opt)
    files = [
        os.path.join(os.path.expanduser("~"), ".claude", "house-rules", SKILL + ".json"),
        os.path.join(project, ".claude", "house-rules", SKILL + ".json"),
    ]
    cfg, used = dict(DEFAULTS), []
    for path in files:
        if os.path.isfile(path):
            cfg.update(_check_settings(read_json(path, "settings file"), path))
            used.append(path)
    rules = opt.get("--rules")
    if rules:
        cfg.update(_check_settings(read_json(rules, "rules file"), rules))
        used.append(rules)
    return cfg, used


# ---------------------------------------------------------------- comment files

KINDS = ("comment", "suggest")
STATUSES = ("open", "resolved")
PROPOSAL_STATUSES = ("proposed", "approved", "rejected", "applied")


def read_comments_json(path, cfg, what="comments file"):
    """Load a comments (or notes) file, refusing one too large to be a review round's worth."""
    if not os.path.isfile(path):
        die(f"{what} not found: {path}")
    size, cap = os.path.getsize(path), cfg["max_file_mb"] * 1048576
    if size > cap:
        die(f'{what} is {size / 1048576:.1f} MB and the limit is {cfg["max_file_mb"]} MB: {path}. '
            'Nothing was read. If the file is right, raise "max_file_mb" in the house-rules settings.')
    return read_json(path, what)


def check_count(n, cfg, where):
    if n > cfg["max_comments"]:
        die(f'{where} holds {n} comments and the limit is {cfg["max_comments"]}. Nothing was read. '
            'If that is right, raise "max_comments" in the house-rules settings.')


def check_comments_file(data, path):
    """Stop unless this is a comments file the page exported (or this skill's scripts wrote)."""
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        die(f'not a comments file from a review page (no "format": "{FORMAT}"): {path}')
    if data.get("version") != 1:
        die(f"comments file is from a newer version of this skill than these scripts understand: {path}")
    page = data.get("page")
    if not isinstance(page, dict) or not isinstance(page.get("id"), str) or not page["id"]:
        die(f'comments file has no page id ("page": {{"id": ...}}): {path}')
    comments = data.get("comments")
    if not isinstance(comments, list):
        die(f'comments file has no "comments" list: {path}')
    for i, c in enumerate(comments, 1):
        where = f"comment {i} in {path}"
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not c["id"]:
            die(f'{where} has no "id".')
        if c.get("deleted"):
            continue
        if c.get("kind", "comment") not in KINDS:
            die(f'{where} has "kind" {c.get("kind")!r}; it must be "comment" or "suggest".')
        if c.get("status", "open") not in STATUSES:
            die(f'{where} has "status" {c.get("status")!r}; it must be "open" or "resolved".')
        for key in ("text", "author", "replace"):
            if not isinstance(c.get(key, ""), str):
                die(f'{where}: "{key}" must be text.')
        for key in ("created", "updated"):
            if not isinstance(c.get(key, 0), (int, float)) or isinstance(c.get(key, 0), bool):
                die(f'{where}: "{key}" must be a number.')
        anchor = c.get("anchor", {})
        if not isinstance(anchor, dict) or not isinstance(anchor.get("quote", ""), str):
            die(f'{where}: "anchor" must be an object and its "quote" must be text.')
        if not isinstance(c.get("replies", []), list) or any(not isinstance(r, dict) for r in c.get("replies", [])):
            die(f'{where}: "replies" must be a list of objects.')
        p = c.get("proposal")
        if p is not None:
            if not isinstance(p, dict) or not isinstance(p.get("before", ""), str) or not isinstance(p.get("after", ""), str):
                die(f'{where}: "proposal" must be an object with text "before" and "after".')
            if p.get("status", "proposed") not in PROPOSAL_STATUSES:
                die(f'{where}: proposal "status" must be one of {", ".join(PROPOSAL_STATUSES)}.')
    return data


def merge_comment(cur, new):
    """Two copies of one comment: the newer one wins, replies are joined, a newer delete stays a delete."""
    base, other = (new, cur) if (new.get("updated") or 0) > (cur.get("updated") or 0) else (cur, new)
    out = json.loads(json.dumps(base))
    if out.get("deleted"):
        return out
    seen, replies = set(), []
    for r in (base.get("replies") or []) + (other.get("replies") or []):
        if r.get("id") and r["id"] not in seen:
            seen.add(r["id"])
            replies.append(r)
    replies.sort(key=lambda r: r.get("at") or 0)
    out["replies"] = replies
    pa, pb = base.get("proposal"), other.get("proposal")
    if pb and (not pa or (pb.get("updated") or 0) > (pa.get("updated") or 0)):
        out["proposal"] = pb
    return out


def live_sorted(comments):
    """Comments that are not deleted, oldest first: the order the page numbers them in."""
    return sorted((c for c in comments if not c.get("deleted")), key=lambda c: (c.get("created") or 0, c["id"]))
