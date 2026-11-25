#!/usr/bin/env python3
"""ingest.py <source> [outdir] : turn any source into the dumps/ format the rest of the skill reads.

Sources: a local file (.docx .pdf .html/.htm .md .txt or any text file), "-" for text piped on stdin (pasted
copy), a web page URL (needs network access), or a Google Doc link or id (handled by new_workspace.py through
gdocs/, an optional extra). Python 3 standard library only; a PDF also needs the pdftotext program.
Writes dumps/<id>.json ({id,title,depth,paras:[{text,style,bullet,table,red,boldPrefix}]}), dumps/<id>.txt
(one paragraph per line, the exact text anchors are matched against) and dumps/index.json. Style is
HEADING_1..6 / TITLE / NORMAL_TEXT, so build_site.py can group lines under their headings.
For a Markdown or text source it also writes dumps/<id>.src.json: the source text exactly as read and where
each paragraph sits in it, so apply_decisions.py can change approved lines and leave every other character alone.
Text is read as UTF-8; a file that is not UTF-8 is read as Windows-1252 with a printed note.
"""
import codecs, html, json, os, re, subprocess, sys, urllib.request, zipfile
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True   # leave no cache files in the skill folder
from settings import die

GDOC_RE = re.compile(r"docs\.google\.com/document/d/([A-Za-z0-9_-]{20,})")
LIST_RE = re.compile(r"^\s*([-*+]|\d+[.)])\s")

def kind_of(src):
    """Return (kind, ref): gdoc | url | file | stdin."""
    if src == "-": return "stdin", "-"
    m = GDOC_RE.search(src)
    if m: return "gdoc", m.group(1)
    if re.match(r"^https?://", src): return "url", src
    p = os.path.expanduser(src)
    if os.path.isfile(p): return "file", os.path.abspath(p)
    if os.path.isdir(p): die(f"the source is a folder, not a file: {src}")
    if re.fullmatch(r"[A-Za-z0-9_-]{30,}", src): return "gdoc", src   # bare Google Doc id
    die(f"source not found: {src!r} (expected a file path, a link, or - for pasted text)")

def para(text, style="NORMAL_TEXT", bullet=False, table=False):
    return {"text": text, "style": style, "bullet": bullet, "table": table, "red": 0, "boldPrefix": ""}

def clean(s):
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()

def decode(data, name, declared=None):
    """Bytes to text without losing a character: UTF-8 (or the declared charset), else Windows-1252 with a note."""
    for bom, enc in ((codecs.BOM_UTF8, "utf-8-sig"), (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16")):
        if data.startswith(bom):
            try: return data.decode(enc)
            except UnicodeDecodeError: die(f"{name} starts like {enc} text but does not decode as it: save it as UTF-8 and try again")
    for enc in ([declared] if declared else []) + ["utf-8"]:
        try: return data.decode(enc)
        except (UnicodeDecodeError, LookupError): pass
    try: text = data.decode("cp1252")
    except UnicodeDecodeError: die(f"{name} is not UTF-8 or Windows-1252 text, so its characters cannot be read safely: save it as UTF-8 and try again")
    if "\x00" in text: die(f"{name} does not look like a text file: save it as UTF-8 text, or paste its text instead")
    print(f"note: {name} is not UTF-8; it was read as Windows-1252. Check accented letters and quote marks on the page before reviewing.")
    return text

# ---- HTML (web pages and saved .html files) -------------------------------------------------------------
class _Blocks(HTMLParser):
    BLOCK = {"p": "NORMAL_TEXT", "li": "NORMAL_TEXT", "td": "NORMAL_TEXT", "th": "NORMAL_TEXT", "blockquote": "NORMAL_TEXT",
             "figcaption": "NORMAL_TEXT", "dt": "NORMAL_TEXT", "dd": "NORMAL_TEXT", "button": "NORMAL_TEXT",
             "h1": "HEADING_1", "h2": "HEADING_2", "h3": "HEADING_3", "h4": "HEADING_4", "h5": "HEADING_5", "h6": "HEADING_6"}
    SKIP = {"script", "style", "noscript", "svg", "template", "head"}
    def __init__(self):
        super().__init__(convert_charrefs=True); self.out = []; self.stack = []; self.skip = 0; self.buf = []; self.cur = None
    def _flush(self):
        t = clean("".join(self.buf)); self.buf = []
        if t and self.cur: self.out.append(para(t, self.BLOCK[self.cur], bullet=self.cur == "li", table=self.cur in ("td", "th")))
    def handle_starttag(self, tag, a):
        if tag in self.SKIP: self.skip += 1; return
        if tag in self.BLOCK: self._flush(); self.stack.append(self.cur); self.cur = tag
        elif tag == "br": self.buf.append(" ")
    def handle_endtag(self, tag):
        if tag in self.SKIP: self.skip = max(0, self.skip - 1); return
        if tag in self.BLOCK and self.cur == tag: self._flush(); self.cur = self.stack.pop() if self.stack else None
    def handle_data(self, d):
        if not self.skip and self.cur: self.buf.append(d)

def from_html(text):
    p = _Blocks(); p.feed(text); p._flush()
    out, seen = [], set()
    for q in p.out:   # drop exact repeats of short UI strings (menus rendered twice), keep body repeats
        key = (q["text"], q["style"])
        if len(q["text"]) < 40 and key in seen: continue
        seen.add(key); out.append(q)
    return out

# ---- Word (.docx) --------------------------------------------------------------------------------------
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
def from_docx(path):
    try: root = ET.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError): die(f"{path} is not a readable Word file: save it as .docx again, or paste its text instead")
    out = []
    for p in root.iter(W + "p"):
        t = "".join(n.text or "" if n.tag == W + "t" else ("\t" if n.tag == W + "tab" else " ") for n in p.iter() if n.tag in (W + "t", W + "tab", W + "br"))
        t = clean(t)
        if not t: continue
        st = p.find(f"{W}pPr/{W}pStyle"); sv = st.get(W + "val") if st is not None else ""
        m = re.match(r"(?i)heading\s?(\d)", sv or "")
        style = f"HEADING_{m.group(1)}" if m else ("TITLE" if (sv or "").lower() == "title" else "NORMAL_TEXT")
        out.append(para(t, style, bullet=p.find(f"{W}pPr/{W}numPr") is not None))
    return out

# ---- PDF ------------------------------------------------------------------------------------------------
def from_pdf(path):
    try: r = subprocess.run(["pdftotext", "-enc", "UTF-8", path, "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError: die("reading a PDF needs the pdftotext program (part of poppler), which is not installed here: paste the PDF's text instead")
    if r.returncode: die("pdftotext could not read the PDF (paste its text instead): " + r.stderr.strip()[-400:])
    return from_plain(r.stdout.replace("\f", "\n\n"))[0]

# ---- Markdown and plain text ----------------------------------------------------------------------------
# Both return (paragraphs, spans): spans[i] is where paragraph i sits in the text, first to last visible character.
def _lines(text):
    """(start, end) of every line, end before its line break."""
    out = []
    for m in re.finditer(r"([^\r\n]*)(\r\n|\r|\n|\Z)", text):
        if m.start() == len(text) and not m.group(1): break
        out.append((m.start(1), m.end(1)))
    return out

def _blocks(text):
    """Runs of non-blank lines, each a list of trimmed (start, end) line spans."""
    out, cur = [], []
    for s, e in _lines(text):
        raw = text[s:e]
        if not raw.strip():
            if cur: out.append(cur); cur = []
            continue
        a = s + len(raw) - len(raw.lstrip()); b = s + len(raw.rstrip())
        cur.append((a, b))
    if cur: out.append(cur)
    return out

def from_markdown(text):
    paras, spans = [], []
    def add(a, b, t, style="NORMAL_TEXT", bullet=False):
        paras.append(para(t, style, bullet)); spans.append([a, b])
    for block in _blocks(text):
        lines = [(a, b, text[a:b]) for a, b in block]
        loose = lines[0][2].startswith("#")   # a block that opens with a heading: one paragraph per line
        open_para = None   # index of the paragraph a wrapped line may continue
        for a, b, l in lines:
            m = re.match(r"^(#{1,6})\s", l); item = bool(LIST_RE.match(l))
            if m or item or loose or open_para is None:   # headings and list items keep their markup so the output stays valid Markdown
                add(a, b, l, f"HEADING_{len(m.group(1))}" if m else "NORMAL_TEXT", item)
                open_para = None if (m or loose) else len(paras) - 1
            else:   # a wrapped line continues the paragraph or list item above it
                paras[open_para]["text"] += " " + l; spans[open_para][1] = b
    return paras, spans

def from_plain(text):
    paras, spans = [], []
    blocks = _blocks(text)
    if len(blocks) <= 1:   # no blank lines: treat every line as its own paragraph
        for a, b in (blocks[0] if blocks else []):
            paras.append(para(clean(text[a:b]))); spans.append([a, b])
    else:
        for block in blocks:
            a, b = block[0][0], block[-1][1]
            paras.append(para(clean(text[a:b]))); spans.append([a, b])
    keep = [i for i, q in enumerate(paras) if q["text"]]
    return [paras[i] for i in keep], [spans[i] for i in keep]

# ---- entry point ----------------------------------------------------------------------------------------
def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return decode(r.read(), url, r.headers.get_content_charset())
    except (OSError, ValueError) as e:
        die(f"could not fetch {url} ({e}). If there is no network access here, save the page as HTML or paste its text instead")

def read(kind, ref, title=None):
    """Read a source into memory. Returns {"id", "title", "paras", "text", "spans"}; text and spans are None unless
    the source is Markdown or plain text. Nothing is written."""
    text = spans = None
    if kind == "url":
        raw = fetch(ref); paras = from_html(raw)
        m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I); name = clean(html.unescape(m.group(1))) if m else ref
    elif kind == "stdin":
        text = decode(sys.stdin.buffer.read(), "the pasted text"); paras, spans = from_markdown(text); name = "Pasted text"
    else:
        ext = os.path.splitext(ref)[1].lower(); name = os.path.basename(ref)
        if ext == ".docx": paras = from_docx(ref)
        elif ext == ".pdf": paras = from_pdf(ref)
        else:
            with open(ref, "rb") as f: raw = decode(f.read(), name)
            if ext in (".html", ".htm"): paras = from_html(raw)
            elif ext in (".md", ".markdown"): text = raw; paras, spans = from_markdown(raw)
            else: text = raw; paras, spans = from_plain(raw)
    if spans is not None:
        keep = [i for i, q in enumerate(paras) if q["text"]]; paras = [paras[i] for i in keep]; spans = [spans[i] for i in keep]
    else: paras = [q for q in paras if q["text"]]
    if not paras: die(f"no text found in {'the pasted text' if kind == 'stdin' else ref}" + (" (the page may build its text with JavaScript: save the page or paste its text instead)" if kind == "url" else ""))
    return {"id": "page", "title": title or name, "paras": paras, "text": text, "spans": spans, "short": kind == "url"}

def write(doc, outdir="dumps"):
    """Write what read() returned into the dumps/ folder."""
    tid, name, paras = doc["id"], doc["title"], doc["paras"]
    os.makedirs(outdir, exist_ok=True)
    text = "".join(q["text"] + "\n" for q in paras)
    json.dump({"id": tid, "title": name, "depth": 0, "paras": paras}, open(f"{outdir}/{tid}.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(f"{outdir}/{tid}.txt", "w", encoding="utf-8", newline="").write(text)
    src = f"{outdir}/{tid}.src.json"
    if doc["spans"] is not None: json.dump({"text": doc["text"], "spans": doc["spans"]}, open(src, "w", encoding="utf-8"), ensure_ascii=False)
    elif os.path.exists(src): os.remove(src)
    json.dump([{"id": tid, "title": name, "depth": 0, "paras": len(paras), "chars": len(text), "redShare": 0}], open(f"{outdir}/index.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    words = len(text.split())
    print(f"{name} [{tid}] paras={len(paras)} words={words}" + ("  (short: if the page looks incomplete, it may load text with JavaScript; paste the text instead)" if doc.get("short") and words < 150 else ""))
    return tid, name

def ingest(kind, ref, outdir="dumps", title=None):
    return write(read(kind, ref, title), outdir)

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("--"): die(__doc__.strip())
    k, r = kind_of(sys.argv[1])
    if k == "gdoc": die("a Google Doc is read through new_workspace.py (see google-docs.md)")
    ingest(k, r, sys.argv[2] if len(sys.argv) > 2 else "dumps")
