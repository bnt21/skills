#!/usr/bin/env python3
"""Optional extra: open every link in a draft and report where each one really leads.

    python3 links.py draft.md                       check every link in the draft ("-" reads the draft
                                                    from standard input)
    python3 links.py --url https://example.org/a    check one address (repeatable)
    python3 links.py draft.md --save-text DIR       also save each page's text in DIR, one .txt per
                                                    page, to read or to pass to quotes.py

THIS SCRIPT USES THE NETWORK. It requests each linked page from this computer, so each site sees
a visit from this computer's address. Nothing from the draft is sent except the addresses
themselves. It needs internet access from wherever the code runs. Where the code cannot reach
the internet, it stops with a message; check the links with web fetch or by hand instead.

Each link gets one result:
    LIVE          the page loaded. This is NOT a pass: the page still has to be read.
    DEAD          the site answered with an error (404, 410, 500 ...)
    UNREACHABLE   no answer (no such site, timeout, certificate problem)
    MOVED         the address redirects to a different site
    HOME          a deep address redirects to the site's front page (the page is probably gone)
    BLOCKED       the site refuses scripts (401, 403, 429); open it in a browser
    MISSING FILE  a relative link to a file that is not on disk
    SKIPPED       a link this script cannot check (a path that starts with "/")

For a LIVE page it also prints the page title and whether the figures in the link's sentence appear
on the page, as a hint about where to look. A figure that is on the page can still mean something
else there.

Exit code 0: no dead, moved, or missing links (every LIVE page still needs reading).
1: at least one link is DEAD, UNREACHABLE, MOVED, HOME, or MISSING FILE.
2: the script could not run, or no link could be reached at all; there is no result.
Python 3 standard library only.
"""
import argparse
import html
import json
import os
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True  # never write a cache folder into the skill's own folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import EXIT_ERROR, EXIT_FOUND, EXIT_OK, fail, find_links, host_of, html_to_text, read_text, run  # noqa: E402

ME = "links.py"
AGENT = "Mozilla/5.0 (compatible; link-check)"
MAX_BYTES = 3_000_000
SAME_SITE = {frozenset(("twitter.com", "x.com"))}
PROBLEMS = ("DEAD", "UNREACHABLE", "MOVED", "HOME", "MISSING FILE")
FIGURE = re.compile(r"(?<![\w.,/#-])[$€£]?\d[\d,]*(?:\.\d+)?%?")


def fetch(url, timeout):
    """Return (status, final_url, content_type, body_text, error)."""
    safe = urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%~")
    req = urllib.request.Request(safe, headers={"User-Agent": AGENT, "Accept": "text/html,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ctype = r.headers.get("Content-Type", "")
            raw = r.read(MAX_BYTES)
            charset = r.headers.get_content_charset() or "utf-8"
            try:
                body = raw.decode(charset, errors="replace")
            except LookupError:
                body = raw.decode("utf-8", errors="replace")
            return r.status, r.geturl(), ctype, body, ""
    except urllib.error.HTTPError as e:
        return e.code, e.geturl() or url, "", "", f"HTTP {e.code}"
    except urllib.error.URLError as e:
        reason = e.reason
        if isinstance(reason, ssl.SSLError):
            return 0, url, "", "", "certificate problem"
        if isinstance(reason, socket.timeout):
            return 0, url, "", "", "timed out"
        return 0, url, "", "", f"no answer ({reason})"
    except (socket.timeout, TimeoutError):
        return 0, url, "", "", "timed out"
    except ssl.SSLError:
        return 0, url, "", "", "certificate problem"
    except (ValueError, OSError) as e:
        return 0, url, "", "", f"could not be opened ({e})"
    except Exception as e:  # http.client errors and anything else a broken server can cause
        return 0, url, "", "", f"could not be read ({type(e).__name__})"


def page_text(body):
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>", body)
    title = re.sub(r"\s+", " ", html.unescape(title.group(1))).strip() if title else ""
    body = re.sub(r"(?is)<head\b.*?</head\s*>", " ", body)
    text = html_to_text(body, keep_links=False).replace("\x1e", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return title, text


def check_remote(item, timeout):
    url = item["url"].split("#")[0]
    status, final, ctype, body, err = fetch(url, timeout)
    r = dict(item, status=status, final=final, title="", figures=[], page="")
    asked, got = host_of(url), host_of(final)
    if status == 0:
        r.update(result="UNREACHABLE", why=err)
    elif status in (401, 403, 429):
        r.update(result="BLOCKED", why=f"{err}: the site refuses scripts. Open it in a browser and read it there.")
    elif status >= 400:
        r.update(result="DEAD", why=err)
    elif asked and got and asked != got and frozenset((asked, got)) not in SAME_SITE:
        r.update(result="MOVED", why=f"redirects to a different site: {final}")
    elif urllib.parse.urlparse(url).path.strip("/") and not urllib.parse.urlparse(final).path.strip("/"):
        r.update(result="HOME", why=f"redirects to the front page: {final}. The page it pointed to is probably gone.")
    else:
        r.update(result="LIVE", why="")
        if "pdf" in ctype.lower() or body.startswith("%PDF"):
            r["why"] = "a PDF: this script cannot read it. Open it and read it."
        elif body:
            title, text = page_text(body)
            r["title"], r["page"] = title, text
            if re.search(r"(?i)\b(404|not found|page (?:has )?(?:moved|been removed)|no longer available)\b", title):
                r["why"] = "the page title says it was not found. Treat as dead until read."
            flat = text.replace(",", "")
            for fig in item.get("line_figures", []):
                r["figures"].append((fig, fig.replace(",", "") in flat))
            if len(text) < 200:
                r["why"] = (r["why"] + " " if r["why"] else "") + "Very little text came back: the page may build itself in the browser. Open it and read it."
    return r


def check_local(item, base_file):
    raw = item["url"].split("#")[0].split("?")[0]
    if raw.startswith("/"):
        return dict(item, result="SKIPPED", why='a path that starts with "/" needs the site it belongs to; not checked', status=0, final="")
    target = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(base_file)), urllib.parse.unquote(raw)))
    tries = [target, target + ".html", target + ".md", os.path.join(target, "index.html")]
    if any(os.path.isfile(t) for t in tries):
        return None
    return dict(item, result="MISSING FILE", why=f"no file at {target}", status=0, final="")


def slug(n, url):
    name = re.sub(r"[^a-z0-9]+", "-", (host_of(url) + urllib.parse.urlparse(url).path).lower()).strip("-")[:60]
    return f"{n:02d}-{name or 'page'}.txt"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Open every link in a draft and report where each one really leads. Uses the network.")
    ap.add_argument("file", nargs="?", help="the draft (text, Markdown, or HTML)")
    ap.add_argument("--url", action="append", default=[], metavar="ADDRESS", help="one address to check; repeatable")
    ap.add_argument("--save-text", metavar="DIR", help="save each reachable page's text as a .txt file in this folder")
    ap.add_argument("--timeout", type=int, default=15, metavar="N", help="seconds to wait for each page (default 15)")
    ap.add_argument("--workers", type=int, default=6, metavar="N", help="pages to request at once (default 6)")
    ap.add_argument("--json", action="store_true", help="output JSON")
    a = ap.parse_args(argv)

    if not a.file and not a.url:
        fail(ME, "nothing to check. Give a draft file, or --url ADDRESS")
    if a.timeout < 1 or a.workers < 1:
        fail(ME, "--timeout and --workers must be 1 or more")

    items, seen = [], set()
    if a.file:
        text = read_text(ME, a.file, "draft")
        lines = text.split("\n")
        for line, anchor, url in find_links(text):
            key = url.split("#")[0]
            if url.lower().startswith(("mailto:", "tel:", "sms:", "javascript:", "data:", "#")) or key in seen:
                continue
            seen.add(key)
            here = lines[line - 1] if line <= len(lines) else ""
            at = here.find(url)
            if at >= 0:  # keep only the sentence the link sits in
                ends = [m.end() for m in re.finditer(r"[.!?][\"')]*\s+(?=[A-Z\"'(\[])", here)]
                start = max([e for e in ends if e <= at] or [0])
                stop = min([e for e in ends if e > at + len(url)] or [len(here)])
                here = here[start:stop]
            here = re.sub(r"https?://\S+|\]\([^)]*\)", " ", here)
            figs = [f.rstrip(",.") for f in FIGURE.findall(here)]
            figs = [f for f in dict.fromkeys(figs) if not re.fullmatch(r"\d", f)][:6]
            items.append({"where": f"L{line}", "text": anchor, "url": url, "line_figures": figs})
    for u in a.url:
        if u.split("#")[0] not in seen:
            seen.add(u.split("#")[0])
            items.append({"where": "--url", "text": "", "url": u, "line_figures": []})
    if not items:
        print("No links found. Nothing was checked.")
        return EXIT_OK

    for n, i in enumerate(items):
        i["order"] = n
    remote = [i for i in items if re.match(r"(?i)https?://", i["url"])]
    local = [i for i in items if i not in remote]
    results = []
    for i in local:
        if re.match(r"(?i)[a-z][a-z0-9+.-]*:", i["url"]):
            results.append(dict(i, result="SKIPPED", why="not a web address", status=0, final=""))
        elif a.file and a.file != "-":
            r = check_local(i, a.file)
            if r:
                results.append(r)
        else:
            results.append(dict(i, result="SKIPPED", why="a relative address needs the draft file it came from", status=0, final=""))
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        fetched = list(pool.map(lambda i: check_remote(i, a.timeout), remote))
    if remote and all(r["result"] == "UNREACHABLE" for r in fetched):
        fail(ME, f"could not reach any of the {len(remote)} link(s) ({fetched[0]['why']}). If this session has no internet "
                 "access, check the links with web fetch or by hand and say so. If it does, the link(s) may be dead.")
    results += fetched

    saved = []
    if a.save_text:
        try:
            os.makedirs(a.save_text, exist_ok=True)
            n = 0
            for r in fetched:
                if r.get("page"):
                    n += 1
                    p = os.path.join(a.save_text, slug(n, r["final"] or r["url"]))
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(f"Source: {r['final'] or r['url']}\nTitle: {r['title']}\n\n{r['page']}\n")
                    r["saved"] = p
                    saved.append(p)
        except OSError as e:
            fail(ME, f"cannot save page text in {a.save_text}: {e.strerror}")

    bad = [r for r in results if r["result"] in PROBLEMS]
    if a.json:
        slim = [{k: v for k, v in r.items() if k not in ("page", "line_figures", "order")} for r in results]
        print(json.dumps({"checked": len(items), "results": slim}, ensure_ascii=False, indent=1))
        return EXIT_FOUND if bad else EXIT_OK

    live = sum(1 for r in results if r["result"] == "LIVE")
    by_hand = sum(1 for r in results if r["result"] in ("BLOCKED", "SKIPPED"))
    on_disk = len(items) - len(results)
    print(f"{len(items)} link(s) checked: {live} live, {len(bad)} with a problem, {by_hand} to open by hand"
          + (f", {on_disk} file(s) found on disk" if on_disk else "") + ".\n")
    order = {name: n for n, name in enumerate(PROBLEMS + ("BLOCKED", "SKIPPED", "LIVE"))}
    for r in sorted(results, key=lambda r: (order.get(r["result"], 9), r["order"])):
        label = f' "{r["text"]}"' if r["text"] and r["text"] != "(bare address)" else ""
        print(f'{r["result"]:<13}{r["where"]}{label} -> {r["url"]}')
        if r.get("why"):
            print(f"             {r['why']}")
        if r["result"] == "LIVE":
            if r.get("final") and r["final"].split("#")[0].rstrip("/") != r["url"].split("#")[0].rstrip("/"):
                print(f"             lands on: {r['final']}")
            if r.get("title"):
                print(f"             page title: {r['title'][:110]}")
            if r.get("figures"):
                print("             figures in the link's sentence: "
                      + "; ".join(f"{f} {'is on the page' if ok else 'is NOT on the page'}" for f, ok in r["figures"]))
            if r.get("saved"):
                print(f"             text saved: {r['saved']}")
    print("\nLIVE means the page loaded. It is not a pass. Read each live page and confirm it is the page the link text "
          "promises and that it says what the sentence says.")
    return EXIT_FOUND if bad else EXIT_OK


if __name__ == "__main__":
    run(ME, main)
