#!/usr/bin/env python3
"""Pull the draft text, the reviewer comments, and the tracked changes out of a Word file.

    python3 docx_comments.py review.docx --draft draft.txt --comments comments.json
    python3 docx_comments.py review.docx --draft draft.txt --comments comments.json --author "Sam Ortiz"

Writes the draft as plain text and the comments in the format redline.py reads, with the
reading, status, and result of each comment left blank to fill in.

- A comment thread is kept together: the first comment, then its replies in order.
- Resolved threads go in a separate "resolved" list and are not to be acted on.
- Each tracked change becomes an entry of its own ("replace X with Y"), because a tracked
  change is a reviewer's suggestion. The draft text is the text before those suggestions.
- --author names the draft's own author. That person's tracked changes are their own edits,
  so they are applied to the draft text and not listed as suggestions. Repeat for more names.

Exit code 0: done. 2: the file could not be read.
Python 3 standard library only. Nothing is sent anywhere.
"""
import argparse
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
W15 = "{http://schemas.microsoft.com/office/word/2012/wordml}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def fail(message):
    print(f"docx_comments.py: {message}", file=sys.stderr)
    sys.exit(2)


def read_part(z, name):
    try:
        return ET.fromstring(z.read(name))
    except KeyError:
        return None
    except ET.ParseError as e:
        fail(f"{name} inside the file is damaged: {e}")


def plain(el):
    """All the text under an element, one line per paragraph."""
    lines = []
    for p in el.iter(W + "p"):
        parts = []
        for node in p.iter():
            if node.tag in (W + "t", W + "delText"):
                parts.append(node.text or "")
            elif node.tag == W + "tab":
                parts.append("\t")
            elif node.tag in (W + "br", W + "cr"):
                parts.append("\n")
        lines.append("".join(parts))
    return "\n".join(lines).strip()


class Reader:
    def __init__(self, links, own_authors):
        self.links = links
        self.own = {a.strip().lower() for a in own_authors}
        self.paragraphs = []      # finished lines of the draft
        self.events = []          # the paragraph being read: (kind, author, text)
        self.open = []            # comment ranges open right now
        self.anchors = {}         # comment id -> the text it is attached to
        self.order = []           # comment ids in the order they appear
        self.changes = []         # tracked changes by other people
        self.own_applied = 0

    def emit(self, text, kind="text", author=""):
        if not text:
            return
        self.events.append((kind, author, text))
        in_draft = kind == "text" or (kind == "del" and not self.is_own(author)) or (kind == "ins" and self.is_own(author))
        for cid in self.open:
            if in_draft or not self.anchors.get(cid):
                self.anchors[cid] = self.anchors.get(cid, "") + text

    def is_own(self, author):
        return author.strip().lower() in self.own

    def walk(self, el, kind="text", author=""):
        for child in el:
            tag = child.tag
            if tag == W + "p":
                self.paragraph(child)
            elif tag in (W + "ins", W + "moveTo"):
                self.walk(child, "ins", child.get(W + "author", ""))
            elif tag in (W + "del", W + "moveFrom"):
                self.walk(child, "del", child.get(W + "author", ""))
            elif tag == W + "hyperlink":
                url = self.links.get(child.get(R + "id", ""))
                mark = len(self.events)
                self.walk(child, kind, author)
                if url and len(self.events) > mark:
                    k, a, _ = self.events[mark]
                    self.events[mark] = (k, a, "[" + self.events[mark][2])
                    k, a, t = self.events[-1]
                    self.events[-1] = (k, a, t + f"]({url})")
            elif tag in (W + "t", W + "delText"):
                self.emit(child.text or "", kind, author)
            elif tag == W + "tab":
                self.emit("\t", kind, author)
            elif tag in (W + "br", W + "cr"):
                self.emit(" ", kind, author)
            elif tag == W + "noBreakHyphen":
                self.emit("-", kind, author)
            elif tag == W + "commentRangeStart":
                cid = child.get(W + "id", "")
                self.open.append(cid)
                if cid not in self.order:
                    self.order.append(cid)
            elif tag == W + "commentRangeEnd":
                cid = child.get(W + "id", "")
                if cid in self.open:
                    self.open.remove(cid)
            elif tag == W + "commentReference":
                cid = child.get(W + "id", "")
                if cid not in self.order:
                    self.order.append(cid)
            elif tag in (W + "pPr", W + "rPr", W + "sectPr", W + "tblPr", W + "tblGrid", W + "trPr", W + "tcPr"):
                continue
            else:
                self.walk(child, kind, author)

    def paragraph(self, p):
        self.events = []
        prefix = ""
        ppr = p.find(W + "pPr")
        if ppr is not None:
            style = ppr.find(W + "pStyle")
            name = style.get(W + "val", "") if style is not None else ""
            m = re.match(r"(?i)heading\s*(\d)", name)
            if m:
                prefix = "#" * int(m.group(1)) + " "
            elif name.lower() == "title":
                prefix = "# "
            elif ppr.find(W + "numPr") is not None or "list" in name.lower():
                prefix = "- "
        self.walk(p)
        base = []
        i = 0
        while i < len(self.events):
            kind, author, text = self.events[i]
            if kind == "text":
                base.append(text)
                i += 1
                continue
            # A run of insertions and deletions by one person is one suggestion.
            deleted, inserted, j = "", "", i
            while j < len(self.events) and self.events[j][0] != "text" and self.events[j][1] == author:
                if self.events[j][0] == "del":
                    deleted += self.events[j][2]
                else:
                    inserted += self.events[j][2]
                j += 1
            if self.is_own(author):
                base.append(inserted)
                self.own_applied += 1
            else:
                before = "".join(base)
                base.append(deleted)
                self.changes.append({"author": author or "Unknown", "delete": deleted, "insert": inserted,
                                     "before": " ".join(before.split()[-8:])})
            i = j
        line = "".join(base).strip()
        self.paragraphs.append(prefix + line if line else "")


def quote(text, limit=160):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rstrip() + "..."


def main():
    ap = argparse.ArgumentParser(description="Pull the draft, the comments, and the tracked changes out of a Word file.")
    ap.add_argument("docx")
    ap.add_argument("--draft", required=True, help="where to write the draft text")
    ap.add_argument("--comments", required=True, help="where to write the comments (JSON for redline.py)")
    ap.add_argument("--author", action="append", default=[], help="the draft's own author; their tracked changes are applied, not listed")
    args = ap.parse_args()

    try:
        z = zipfile.ZipFile(args.docx)
    except (OSError, zipfile.BadZipFile) as e:
        fail(f"cannot open {args.docx} as a Word file: {e}. Paste the draft and the comments instead")
    with z:
        doc = read_part(z, "word/document.xml")
        if doc is None:
            fail(f"{args.docx} has no document text in it. Is it a .docx file? Older .doc files need saving as .docx first")
        rels = read_part(z, "word/_rels/document.xml.rels")
        links = {r.get("Id"): r.get("Target") for r in (rels if rels is not None else []) if r.get("TargetMode") == "External"}
        comments_xml = read_part(z, "word/comments.xml")
        extended = read_part(z, "word/commentsExtended.xml")

    reader = Reader(links, args.author)
    body = doc.find(W + "body")
    reader.walk(body if body is not None else doc)

    notes = {}       # comment id -> details
    by_para = {}     # id of a comment's last paragraph -> comment id
    for c in (comments_xml if comments_xml is not None else []):
        if c.tag != W + "comment":
            continue
        cid = c.get(W + "id", "")
        notes[cid] = {"author": c.get(W + "author", "") or "Unknown", "text": plain(c)}
        paras = list(c.iter(W + "p"))
        if paras and paras[-1].get(W14 + "paraId"):
            by_para[paras[-1].get(W14 + "paraId")] = cid
    parent_of, resolved_ids = {}, set()
    for ex in (extended if extended is not None else []):
        cid = by_para.get(ex.get(W15 + "paraId", ""))
        if cid is None:
            continue
        parent = by_para.get(ex.get(W15 + "paraIdParent", ""))
        if parent is not None:
            parent_of[cid] = parent
        if ex.get(W15 + "done") in ("1", "true"):
            resolved_ids.add(cid)

    def root(cid):
        seen = set()
        while cid in parent_of and cid not in seen:
            seen.add(cid)
            cid = parent_of[cid]
        return cid

    ordered = [c for c in reader.order if c in notes] + [c for c in notes if c not in reader.order]
    threads = {}
    for cid in ordered:
        threads.setdefault(root(cid), []).append(cid)

    blank = {"theme": "", "reading": "", "status": "", "result": "", "changes": [], "removed": []}
    live, resolved, n = [], [], 0
    for top, members in threads.items():
        if top not in notes:
            continue
        replies = [f"{notes[m]['author']}: {notes[m]['text']}" for m in members if m != top]
        entry = {"reviewer": notes[top]["author"], "anchor": quote(reader.anchors.get(top, "")),
                 "comment": notes[top]["text"], "replies": replies}
        if any(root(m) in resolved_ids or m in resolved_ids for m in members):
            resolved.append(entry)
            continue
        n += 1
        live.append({"id": str(n), **entry, **blank})
    for k, ch in enumerate(reader.changes, 1):
        old, new = quote(ch["delete"]), quote(ch["insert"])
        if old and new:
            said = f'Tracked change: replace "{old}" with "{new}"'
        elif new:
            said = f'Tracked change: insert "{new}"' + (f' after "{ch["before"]}"' if ch["before"] else "")
        else:
            said = f'Tracked change: delete "{old}"'
        entry = {"id": f"T{k}", "reviewer": ch["author"], "anchor": old or ch["before"], "comment": said, "replies": [], **blank}
        if ch["insert"].strip():
            entry["literal"] = ch["insert"].strip()
        live.append(entry)

    draft = re.sub(r"\n{3,}", "\n\n", "\n\n".join(reader.paragraphs)).strip() + "\n"
    if not draft.strip():
        fail(f"empty input: no text was found in {args.docx}")
    out = {"title": os.path.splitext(os.path.basename(args.docx))[0], "protect": [], "comments": live,
           "other_changes": [], "resolved": resolved}
    try:
        with open(args.draft, "w", encoding="utf-8") as f:
            f.write(draft)
        with open(args.comments, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
            f.write("\n")
    except OSError as e:
        fail(f"cannot write the output: {e}")

    n_comments = sum(1 for c in live if not c["id"].startswith("T"))
    n_replies = sum(len(c["replies"]) for c in live)
    def count(n, one, many):
        return f"{n} {one if n == 1 else many}"

    print(f"Draft: {count(len(draft.split()), 'word', 'words')} -> {args.draft}")
    print(f"Open: {count(n_comments, 'comment thread', 'comment threads')} (with {count(n_replies, 'reply', 'replies')}). "
          f"Resolved and set aside: {len(resolved)}.")
    print(f"Tracked changes listed as suggestions: {len(reader.changes)}." + (f" Applied as the author's own: {reader.own_applied}." if args.author else ""))
    people = sorted({c["reviewer"] for c in live})
    if people:
        print("Reviewers: " + ", ".join(people))
    if not live and not resolved:
        print("No comments or tracked changes were found in this file. If the reviewers did comment, ask for the comments as text.")
    print(f"Comments -> {args.comments}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # a readable line, never a traceback
        fail(f"unexpected error ({type(e).__name__}): {e}")
