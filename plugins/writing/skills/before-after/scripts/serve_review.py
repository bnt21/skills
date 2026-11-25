#!/usr/bin/env python3
"""serve_review.py <workspace> [port] : optional local server for the review page (Claude Code, or any computer with Python).

The review page works without this: opened from disk it keeps decisions in the browser and exports them.
Opened through this server it also saves every click to <workspace>/decisions-<set>.json, so the apply step
needs no export. Stop it with Ctrl+C.

It serves this computer only, and only what the review needs:
  GET  /                       links to the review pages
  GET  /<set's page>.html      a review page named in review.json (the server adds a header the page detects)
  GET  /decisions?f=<set>      the saved decisions, or an empty set when there are none yet
  POST /decisions?f=<set>      merge decisions by item id into decisions-<set>.json
Everything else in the workspace (review.json, the copy in dumps/, the spec) is never served. A request is
refused unless it is addressed to 127.0.0.1 or localhost on this port, comes from this server's own pages,
and, for a save, carries JSON. That keeps other web pages open in the same browser from reading or
writing the review.
"""
import html
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True   # leave no cache files in the skill folder
import settings

pos, opt = settings.args(__doc__)
if not 1 <= len(pos) <= 2: settings.die(__doc__.strip())
HERE = os.path.abspath(os.path.expanduser(pos[0])); CFG = settings.read_review(HERE); os.chdir(HERE)
try: PORT = int(pos[1]) if len(pos) > 1 else int(CFG.get("port") or 8199)
except (ValueError, TypeError): settings.die(f"the port must be a number, not {pos[1] if len(pos) > 1 else CFG.get('port')!r}")
if not 1024 <= PORT <= 65535: settings.die(f"pick a port from 1024 to 65535, not {PORT}")
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
ORIGINS = {"http://" + h for h in HOSTS}
ROUTE = re.compile(r"^/decisions\?f=([A-Za-z0-9_-]+)$")
OLD = re.compile(r"^/decisions-([A-Za-z0-9_-]+)\.json$")   # pages built before the header check read the file directly

def sets():
    """Set name -> page file, read fresh so a set added while the server runs is served."""
    try: cfg = json.load(open(os.path.join(HERE, "review.json"), encoding="utf-8"))
    except (OSError, ValueError): return {}
    out = {}
    for name, c in (cfg.get("sets") or {}).items():
        if isinstance(c, dict) and re.fullmatch(r"[A-Za-z0-9_-]+", name): out[name] = os.path.basename(str(c.get("out") or f"{name}-review.html"))
    return out

class H(BaseHTTPRequestHandler):
    server_version = "before-after"; sys_version = ""
    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.send_header("X-Before-After-Server", "1"); self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)
    def _json(self, obj):
        self._send(200, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json")
    def _allowed(self, data=False):
        """Only this server's own address, and only requests that start from its own pages. Opening a page from a
        link elsewhere is fine; reading or saving decisions (data) must come from the page itself."""
        if self.headers.get("Host", "") not in HOSTS: self._send(403, b"refused: this server answers only on its own local address\n"); return False
        origin = self.headers.get("Origin")
        if origin is not None and origin not in ORIGINS: self._send(403, b"refused: the request came from another site\n"); return False
        if data and self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"): self._send(403, b"refused: the request came from another site\n"); return False
        return True
    def _read(self, path):
        try: return json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError): return {}
    def do_GET(self):
        path = self.path.split("#")[0]; m = ROUTE.match(path) or OLD.match(path)
        if not self._allowed(data=bool(m)): return
        known = sets()
        if m:
            if m.group(1) not in known: return self._send(404, b"no such set\n")
            return self._json({"decisions": (self._read(os.path.join(HERE, f"decisions-{m.group(1)}.json")).get("decisions") or {})})
        page = path.split("?")[0].lstrip("/")
        if page == "":
            links = "".join(f'<p><a href="/{html.escape(f)}">{html.escape(f)}</a></p>' for f in sorted(set(known.values())) if os.path.isfile(os.path.join(HERE, f)))
            return self._send(200, ("<!doctype html><meta charset=utf-8><title>Review pages</title>" + (links or "<p>No review page has been built yet.</p>")).encode("utf-8"), "text/html; charset=utf-8")
        if page == "favicon.ico": return self._send(204)
        if page in known.values() and os.path.isfile(os.path.join(HERE, page)):
            with open(os.path.join(HERE, page), "rb") as f: return self._send(200, f.read(), "text/html; charset=utf-8")
        self._send(404, b"not served: only the review pages and their decisions are\n")
    do_HEAD = do_GET
    def do_POST(self):
        if not self._allowed(data=True): return
        m = ROUTE.match(self.path)
        if not m or m.group(1) not in sets(): return self._send(404, b"no such set\n")
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json": return self._send(415, b"refused: decisions are saved as application/json only\n")
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 5_000_000: raise ValueError
            body = json.loads(self.rfile.read(n))
            if not isinstance(body, dict) or not isinstance(body.get("decisions", {}), dict) or not isinstance(body.get("cleared", []), list): raise ValueError
        except ValueError: return self._send(400, b"refused: not a decisions message\n")
        dec = os.path.join(HERE, f"decisions-{m.group(1)}.json")
        merged = dict(self._read(dec).get("decisions") or {}); merged.update(body.get("decisions", {}))
        for k in body.get("cleared", []): merged.pop(k, None)
        tmp = dec + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump({"updated": body.get("updated"), "decisions": merged}, f, indent=1, ensure_ascii=False)
        os.replace(tmp, dec)
        self._json({"ok": True})
    def log_message(self, *a): pass

class Server(ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, request, client_address):   # one line, never a traceback
        kind, err = sys.exc_info()[:2]
        if not isinstance(err, (BrokenPipeError, ConnectionResetError)): print(f"serve_review.py: a request failed ({kind.__name__}: {err})", file=sys.stderr)

try: server = Server(("127.0.0.1", PORT), H)
except OSError as e: settings.die(f"could not start on port {PORT} ({e.strerror or e}). Pick another port, or skip the server and open the page file directly")
print(f"serving the review pages in {HERE} at " + ", ".join(f"http://127.0.0.1:{PORT}/{f}" for f in sorted(set(sets().values()))) + "  (Ctrl+C to stop)", flush=True)
try: server.serve_forever()
except KeyboardInterrupt: print("stopped")
