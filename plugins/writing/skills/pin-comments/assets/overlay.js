/* pin-comments: the comment layer. One script, no dependencies, no network use unless the page
   was built with a shared comments address. It never edits the page under review: everything it
   draws lives in a shadow root on one element appended to <body> after the page has loaded. */
(function () {
  "use strict";
  if (window.__pinComments) return;
  var cfgEl = document.getElementById("pin-comments-config");
  if (!cfgEl) return;
  var CFG;
  try { CFG = JSON.parse(cfgEl.textContent); } catch (err) { return; }
  window.__pinComments = { version: 1 };

  var PAGE_ID = CFG.id;
  var KEY = "pin-comments:" + PAGE_ID;
  var NAME_KEY = "pin-comments:name";
  var UI_KEY = "pin-comments:ui";
  var HELP_KEY = "pin-comments:help-seen";
  var API = CFG.api || "";
  var PENDING = "__pending";
  var docEl = document.documentElement;

  var items = {};        // id -> comment record (deleted ones stay as tombstones in file mode)
  var outbox = [];       // shared mode: writes the server has not confirmed yet
  var mode = null;       // null | "comment" | "suggest"
  var openId = null;     // comment whose card is open
  var draft = null;      // comment being written or edited
  var confirmDeleteId = null;
  var resolved = {};     // id -> where the comment sits on the page right now
  var index = null;      // text of the page with a map back to its text nodes
  var storageOk = true;
  var ui = { corner: "br", hidden: false, filter: "all" };
  var kbBlocks = [], kbAt = -1;
  var pointerDown = false;
  var host, root, hlLayer, pinLayer, kbBox, tailEl, cardEl, barEl, hintEl, menuEl, panelEl, scrimEl, toastEl, liveEl;
  var pinEls = {};
  var layoutQueued = false, reindexTimer = 0, toastTimer = 0, selTimer = 0;
  var lastFocus = null;

  // ------------------------------------------------------------------ helpers

  function now() { return Date.now(); }
  function norm(s) { return String(s == null ? "" : s).replace(/[\s ]+/g, " ").trim(); }
  function clip(s, n) { s = norm(s); return s.length > n ? s.slice(0, n - 1) + "…" : s; }
  function uid() {
    var a = new Uint8Array(6), s = "", i;
    window.crypto.getRandomValues(a);
    for (i = 0; i < a.length; i++) s += ("0" + a[i].toString(16)).slice(-2);
    return "c_" + s;
  }
  function slug(s) { return String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, ""); }
  function el(tag, attrs, kids) {
    var n = document.createElement(tag), k;
    attrs = attrs || {};
    for (k in attrs) {
      if (!Object.prototype.hasOwnProperty.call(attrs, k) || attrs[k] == null || attrs[k] === false) continue;
      if (k === "class") n.className = attrs[k];
      else if (k === "text") n.textContent = attrs[k];
      else if (k.slice(0, 2) === "on") n.addEventListener(k.slice(2), attrs[k]);
      else n.setAttribute(k, attrs[k] === true ? "" : attrs[k]);
    }
    (kids || []).forEach(function (c) { if (c != null && c !== false) n.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return n;
  }
  function btn(label, cls, fn, attrs) {
    attrs = attrs || {};
    attrs.type = "button";
    attrs["class"] = "btn" + (cls ? " " + cls : "");
    attrs.text = label;
    attrs.onclick = fn;
    return el("button", attrs);
  }
  // Rebuilding a piece of the tools must not drop the keyboard focus that was inside it.
  function keepFocus(getBox, rebuild) {
    var box = getBox(), act = root.activeElement, i = -1, sel = "button,input,textarea", list;
    if (box && act && box.contains(act)) i = Array.prototype.indexOf.call(box.querySelectorAll(sel), act);
    rebuild();
    box = getBox();
    if (i >= 0 && box) { list = box.querySelectorAll(sel); if (list[i]) list[i].focus({ preventScroll: true }); }
  }
  // Whether an event started inside the tools. Read from the event's path while it is being
  // delivered, never by walking up from e.target afterwards: a button that redraws its own card
  // is gone from the page by then, and would be mistaken for a click on the page.
  function fromHost(e) { var p = e.composedPath ? e.composedPath() : []; return p.indexOf(host) >= 0; }
  function deepActive() { return root.activeElement || document.activeElement; }
  function isField(n) { return !!n && (n.tagName === "TEXTAREA" || n.tagName === "INPUT"); }
  function narrow() { return window.innerWidth <= 600; }
  function media(q) { return !!(window.matchMedia && window.matchMedia(q).matches); }
  // The one movement in the tools is the scroll to a comment chosen from the list. People who
  // ask their system for less motion get a jump instead of a glide.
  function calm() { return media("(prefers-reduced-motion: reduce)"); }
  // A finger tap fires mouseenter and never leaves, so hover previews are for real pointers only.
  function canHover() { return media("(hover: hover) and (pointer: fine)"); }
  function when(ts) {
    if (!ts || ts < 1e11) return "";
    var d = new Date(ts);
    return d.toLocaleDateString(undefined, { day: "numeric", month: "short" }) + ", " + d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  }
  function myName() { try { return localStorage.getItem(NAME_KEY) || ""; } catch (e) { return ui.name || ""; } }
  function setName(v) { ui.name = v; try { localStorage.setItem(NAME_KEY, v); } catch (e) { /* kept in memory */ } }
  function toast(msg) {
    toastEl.textContent = msg;
    toastEl.hidden = false;
    liveEl.textContent = msg;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.hidden = true; }, 5000);
  }

  // ------------------------------------------------------------------ storage

  function load() {
    try {
      var raw = localStorage.getItem(KEY);
      if (raw) { var d = JSON.parse(raw); items = d.items || {}; outbox = d.outbox || []; }
      var u = localStorage.getItem(UI_KEY);
      if (u) { u = JSON.parse(u); if (u.corner) ui.corner = u.corner; }
    } catch (e) { storageOk = false; }
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify({ items: items, outbox: outbox })); storageOk = true; }
    catch (e) {
      // Nothing fails silently: a browser that will not store comments says so.
      if (storageOk) toast("This browser is not saving comments. Export them before you close the page.");
      storageOk = false;
    }
  }
  function saveUi() { try { localStorage.setItem(UI_KEY, JSON.stringify({ corner: ui.corner })); } catch (e) { /* not essential */ } }

  // Two copies of one comment: the newer one wins, replies are joined, and a delete that is newer
  // than the other copy stays a delete. Ids are made in the browser, so importing the same file
  // twice changes nothing.
  function mergeRecord(rec) {
    var cur = items[rec.id];
    if (!cur) { items[rec.id] = rec; return "added"; }
    var before = JSON.stringify(cur);
    var base = (rec.updated || 0) > (cur.updated || 0) ? rec : cur;
    var other = base === rec ? cur : rec;
    var out = JSON.parse(JSON.stringify(base));
    if (!out.deleted) {
      var seen = {}, replies = [];
      (base.replies || []).concat(other.replies || []).forEach(function (r) { if (r && r.id && !seen[r.id]) { seen[r.id] = 1; replies.push(r); } });
      replies.sort(function (a, b) { return (a.at || 0) - (b.at || 0); });
      out.replies = replies;
      var pa = base.proposal, pb = other.proposal;
      if (pb && (!pa || (pb.updated || 0) > (pa.updated || 0))) out.proposal = pb;
    }
    items[rec.id] = out;
    return JSON.stringify(out) === before ? "same" : "updated";
  }
  function applyOp(op) {
    var c;
    if (op.op === "put") { mergeRecord(op.comment); }
    else if (op.op === "patch") { c = items[op.id]; if (c && !c.deleted) { for (var k in op.fields) c[k] = op.fields[k]; c.updated = op.updated; } }
    else if (op.op === "reply") { c = items[op.id]; if (c && !c.deleted) { c.replies = c.replies || []; if (!c.replies.some(function (r) { return r.id === op.reply.id; })) c.replies.push(op.reply); c.updated = op.reply.at; } }
    else if (op.op === "delete") {
      if (API) delete items[op.id];
      else if (items[op.id]) items[op.id] = { id: op.id, deleted: true, updated: op.updated, author: items[op.id].author };
    }
  }
  function commit(op) {
    applyOp(op);
    if (API) { outbox.push(op); }
    save();
    if (API) flush();
    refresh();
  }
  function live() {
    var list = [];
    for (var id in items) if (items[id] && !items[id].deleted) list.push(items[id]);
    // Numbered oldest first, so every reviewer sees the same numbers.
    list.sort(function (a, b) { return (a.created || 0) - (b.created || 0) || (a.id < b.id ? -1 : 1); });
    return list;
  }
  function numberOf(id) { var l = live(); for (var i = 0; i < l.length; i++) if (l[i].id === id) return i + 1; return 0; }

  // ------------------------------------------------------------------ shared thread (optional)
  // Only runs when the page was built with a comments address. The server's list is the truth:
  // the page shows that list plus its own unconfirmed writes, never a union with an old local
  // copy, so a comment deleted by one reviewer cannot come back from another reviewer's cache.
  // Writes go one at a time, in order, and are kept until the server confirms them.

  var flushing = false, backoff = 2000, pullTimer = 0, dirtyWhileBusy = false;
  function busy() { return !!draft || !!confirmDeleteId || pointerDown || isField(deepActive()); }
  function flush() {
    if (!API || flushing || !outbox.length) return;
    flushing = true;
    var op = outbox[0];
    var body = JSON.stringify(Object.assign({ page: PAGE_ID }, op));
    fetch(API, { method: "POST", headers: { "Content-Type": "application/json" }, body: body, cache: "no-store" }).then(function (res) {
      flushing = false;
      if (res.ok || (res.status >= 400 && res.status < 500 && res.status !== 408 && res.status !== 429)) {
        if (!res.ok) toast("One change could not be saved (the comment may have been deleted).");
        outbox.shift(); save(); backoff = 2000;
        if (outbox.length) flush(); else pull();
      } else { retryLater(); }
    }).catch(function () { flushing = false; retryLater(); });
  }
  function retryLater() {
    toast("Not saved yet. Trying again.");
    setTimeout(flush, backoff);
    backoff = Math.min(backoff * 2, 30000);
  }
  function pull() {
    if (!API || document.hidden) return;
    fetch(API + (API.indexOf("?") >= 0 ? "&" : "?") + "page=" + encodeURIComponent(PAGE_ID), { cache: "no-store" }).then(function (res) {
      if (!res.ok) throw new Error("status " + res.status);
      return res.json();
    }).then(function (data) {
      var list = Array.isArray(data) ? data : (data && data.comments) || [];
      // Never redraw under someone who is typing, dragging, or confirming. The next pull does it.
      if (busy()) { dirtyWhileBusy = true; return; }
      var next = {};
      list.forEach(function (c) { if (c && c.id && !c.deleted) next[c.id] = c; });
      items = next;
      outbox.forEach(applyOp);
      save();
      if (openId && !items[openId]) openId = null;
      refresh();
    }).catch(function () { /* offline or server error: keep showing the last known state */ });
  }
  function startSharing() {
    if (!API) return;
    pull(); flush();
    pullTimer = setInterval(function () { if (dirtyWhileBusy && !busy()) dirtyWhileBusy = false; pull(); flush(); }, 8000);
    window.addEventListener("focus", function () { pull(); flush(); });
    window.addEventListener("online", function () { pull(); flush(); });
  }

  // ------------------------------------------------------------------ text index
  // The page's text as one string with single spaces, plus a map from each character back to its
  // text node. Comments are tied to words through this index, so they follow the words when the
  // window changes size, and can be found again after the page is rebuilt.

  var BLOCK = /^(P|DIV|LI|UL|OL|H[1-6]|TD|TH|TR|TABLE|SECTION|ARTICLE|MAIN|ASIDE|HEADER|FOOTER|NAV|BLOCKQUOTE|PRE|FIGURE|FIGCAPTION|DT|DD|DL|FORM|BODY|DETAILS|SUMMARY|BUTTON|LABEL)$/;
  var SKIP = "script,style,noscript,template,textarea,select,option,[data-pin-comments-skip]";
  function blockOf(n) { while (n && n !== document.body && !BLOCK.test(n.tagName)) n = n.parentElement; return n || document.body; }
  function buildIndex() {
    var chars = [], mapNode = [], mapOff = [], nodes = [], starts = [];
    var tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, { acceptNode: function (n) {
      return n.nodeType === 1 && n.matches(SKIP) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
    } });
    var n, lastBlock = null, lastSpace = true, brk = false, i, v, code, ni, blk;
    while ((n = tw.nextNode())) {
      if (n.nodeType === 1) { if (n.tagName === "BR") brk = true; continue; }
      if (!n.parentElement || !n.nodeValue) continue;
      blk = blockOf(n.parentElement);
      // A new block or a line break separates words even when the markup has no space there.
      if ((blk !== lastBlock || brk) && !lastSpace) { chars.push(" "); mapNode.push(-1); mapOff.push(0); lastSpace = true; }
      lastBlock = blk; brk = false;
      ni = nodes.push(n) - 1;
      starts.push(chars.length);
      v = n.nodeValue;
      for (i = 0; i < v.length; i++) {
        code = v.charCodeAt(i);
        if (code <= 32 || code === 160) {
          if (!lastSpace) { chars.push(" "); mapNode.push(ni); mapOff.push(i); lastSpace = true; }
        } else { chars.push(v.charAt(i)); mapNode.push(ni); mapOff.push(i); lastSpace = false; }
      }
    }
    index = { text: chars.join(""), mapNode: mapNode, mapOff: mapOff, nodes: nodes, starts: starts };
  }
  function nodeIndex(node) { return index.nodes.indexOf(node); }
  // Position in the index of (text node, offset): the first kept character at or after the offset.
  function posOf(ni, off) {
    var k = index.starts[ni];
    while (k < index.mapNode.length && (index.mapNode[k] === ni) && index.mapOff[k] < off) k++;
    while (k < index.mapNode.length && index.mapNode[k] === -1) k++;
    return k;
  }
  // One Range per text node for [s, e), so highlight boxes never double up on nested elements.
  function partsFor(s, e) {
    var parts = [], k = s, ni, a, b, r;
    while (k < e) {
      ni = index.mapNode[k];
      if (ni < 0) { k++; continue; }
      a = index.mapOff[k]; b = a;
      while (k < e && index.mapNode[k] === ni) { b = index.mapOff[k]; k++; }
      r = document.createRange();
      try { r.setStart(index.nodes[ni], a); r.setEnd(index.nodes[ni], Math.min(b + 1, index.nodes[ni].nodeValue.length)); parts.push(r); } catch (err) { /* node changed under us; the next index fixes it */ }
    }
    return parts;
  }
  function rectsOf(parts) {
    var out = [];
    parts.forEach(function (r) {
      var list = r.getClientRects(), i, q, last;
      for (i = 0; i < list.length; i++) {
        q = list[i];
        if (q.width < 0.5 || q.height < 0.5) continue;
        last = out[out.length - 1];
        if (last && Math.abs(last.top - q.top) < 2 && Math.abs(last.height - q.height) < 2 && q.left <= last.right + 2) { last.right = Math.max(last.right, q.right); }
        else out.push({ left: q.left, top: q.top, right: q.right, bottom: q.bottom, height: q.height });
      }
    });
    return out;
  }
  function sideAt(pos) {
    var ni = index.mapNode[pos];
    if (ni == null || ni < 0) return "";
    var p = index.nodes[ni].parentElement, s = p && p.closest("[data-side]");
    return s ? s.getAttribute("data-side") : "";
  }
  function common(a, b, fromEnd) {
    var n = 0, la = a.length, lb = b.length;
    while (n < la && n < lb && (fromEnd ? a.charAt(la - 1 - n) === b.charAt(lb - 1 - n) : a.charAt(n) === b.charAt(n))) n++;
    return n;
  }
  // Find the words a comment is tied to. Several matches: the one whose surrounding text agrees
  // best wins, then one that is on screen (hidden copies such as carousel clones come last).
  function findQuote(a) {
    var q = norm(a.quote);
    if (!q) return null;
    var hay = index.text, occ = [], at = -1, best = null, bestScore = -1;
    while ((at = hay.indexOf(q, at + 1)) >= 0 && occ.length < 200) occ.push(at);
    if (!occ.length) return null;
    var pre = norm(a.prefix), suf = norm(a.suffix);
    occ.forEach(function (o) {
      var score = common(hay.slice(Math.max(0, o - 60), o).replace(/ $/, ""), pre, true) + common(hay.slice(o + q.length, o + q.length + 60).replace(/^ /, ""), suf, false);
      if (a.side && sideAt(o) === a.side) score += 1000;
      if (score > bestScore || (score === bestScore && best && !rectsOf(partsFor(best.s, best.e)).length && rectsOf(partsFor(o, o + q.length)).length)) {
        bestScore = score; best = { s: o, e: o + q.length };
      }
    });
    return best;
  }
  function cssPath(node) {
    var parts = [], n = node, i, sib, tag;
    while (n && n.nodeType === 1 && n !== document.body) {
      if (n.id && /^[A-Za-z][\w-]*$/.test(n.id) && document.querySelectorAll("#" + n.id).length === 1) { parts.unshift("#" + n.id); return parts.join(" > "); }
      tag = n.tagName.toLowerCase(); i = 1; sib = n;
      while ((sib = sib.previousElementSibling)) if (sib.tagName === n.tagName) i++;
      parts.unshift(tag + ":nth-of-type(" + i + ")");
      n = n.parentElement;
    }
    return parts.length ? "body > " + parts.join(" > ") : "body";
  }
  function headingBefore(node) {
    var hs = document.body.querySelectorAll("h1,h2,h3,h4,h5,h6"), found = "", i;
    for (i = 0; i < hs.length; i++) {
      if (hs[i].closest(SKIP)) continue;
      if (hs[i] === node || hs[i].contains(node) || (hs[i].compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING)) found = hs[i].textContent; else break;
    }
    return clip(found, 120);
  }
  // Everything a reader of the exported file needs to know what the comment points at.
  function anchorFromSpan(s, e, x, y) {
    var t = index.text, ni = index.mapNode[s], node = ni >= 0 ? index.nodes[ni] : null;
    var block = node ? blockOf(node.parentElement) : document.body;
    var a = { quote: t.slice(s, e), prefix: t.slice(Math.max(0, s - 40), s), suffix: t.slice(e, e + 40), pos: s };
    a.block = clip(block.textContent, 300);
    a.heading = headingBefore(block);
    var side = sideAt(s);
    if (side) a.side = side;
    return a;
  }
  function anchorFromElement(target, x, y) {
    var r = target.getBoundingClientRect();
    var a = { quote: "", selector: cssPath(target), tag: target.tagName.toLowerCase() };
    a.fx = r.width ? Math.min(1, Math.max(0, (x - r.left) / r.width)) : 0.5;
    a.fy = r.height ? Math.min(1, Math.max(0, (y - r.top) / r.height)) : 0.5;
    a.label = clip(target.getAttribute("alt") || target.getAttribute("aria-label") || target.getAttribute("title") || (target.getAttribute("src") || "").split("/").pop().split("?")[0] || "", 120);
    a.block = clip(target.textContent, 300);
    a.heading = headingBefore(target);
    var s = target.closest("[data-side]");
    if (s) a.side = s.getAttribute("data-side");
    return a;
  }
  function caretAt(x, y) {
    var p, r;
    if (document.caretPositionFromPoint) { p = document.caretPositionFromPoint(x, y); if (p && p.offsetNode) return { node: p.offsetNode, offset: p.offset }; }
    if (document.caretRangeFromPoint) { r = document.caretRangeFromPoint(x, y); if (r) return { node: r.startContainer, offset: r.startOffset }; }
    return null;
  }
  // A span of a few words starting at the word under (or nearest to) an index position.
  function wordsAt(pos) {
    var t = index.text, mn = index.mapNode, s = Math.min(pos, t.length - 1), e, words = 0;
    if (s < 0) return null;
    if (t.charAt(s) === " " || mn[s] < 0) { if (s > 0 && t.charAt(s - 1) !== " ") s--; else s++; }
    if (s >= t.length) return null;
    while (s > 0 && t.charAt(s - 1) !== " ") s--;
    e = s;
    while (e < t.length) {
      while (e < t.length && t.charAt(e) !== " ") e++;
      words++;
      if (words >= 4 || e - s >= 24 || e + 1 >= t.length || mn[e] < 0 || mn[e + 1] < 0) break;
      if (blockOf(index.nodes[mn[e + 1]].parentElement) !== blockOf(index.nodes[mn[s]].parentElement)) break;
      e++;
    }
    return e > s ? { s: s, e: e } : null;
  }
  // A click becomes an anchor on the nearest words; on a picture or an empty area, on that element.
  function anchorFromPoint(target, x, y) {
    var media = /^(IMG|PICTURE|VIDEO|CANVAS|SVG|IFRAME|INPUT|HR|OBJECT|EMBED)$/i;
    var svg = target.closest && target.closest("svg");
    if (svg) target = svg;
    if (!media.test(target.tagName)) {
      var c = caretAt(x, y), ni, span, rects, near = false;
      if (c && c.node && c.node.nodeType === 3 && (ni = nodeIndex(c.node)) >= 0) {
        span = wordsAt(posOf(ni, c.offset));
        if (span) {
          rects = rectsOf(partsFor(span.s, span.e));
          rects.forEach(function (r) { if (x >= r.left - 120 && x <= r.right + 120 && y >= r.top - 80 && y <= r.bottom + 80) near = true; });
          if (near || target.contains(c.node)) return anchorFromSpan(span.s, span.e, x, y);
        }
      }
    }
    // A page with no text near the click: tie the comment to the element itself, never to a
    // share of the page's width and height, which lands on other content once the layout changes.
    return anchorFromElement(target === docEl ? document.body : target, x, y);
  }
  function anchorFromRange(range) {
    var s = -1, e = -1, i, node, a, b, ps, pe;
    for (i = 0; i < index.nodes.length; i++) {
      node = index.nodes[i];
      if (!range.intersectsNode(node)) continue;
      a = node === range.startContainer ? range.startOffset : 0;
      b = node === range.endContainer ? range.endOffset : node.nodeValue.length;
      if (b <= a) continue;
      ps = posOf(i, a);
      pe = posOf(i, b);
      if (pe <= ps) continue;
      if (s < 0) s = ps;
      e = pe;
    }
    if (s < 0) return null;
    while (s < e && (index.text.charAt(s) === " ")) s++;
    while (e > s && (index.text.charAt(e - 1) === " " || index.mapNode[e - 1] < 0)) e--;
    if (e - s < 1) return null;
    if (e - s > 1500) e = s + 1500;
    var r = rectsOf(partsFor(s, e))[0] || { left: 0, top: 0 };
    return anchorFromSpan(s, e, r.left, r.top);
  }
  // The ancestors that can cut an element off from view: anything that scrolls or clips its
  // content. Words that have scrolled out of such a box are not on screen, so neither is their pin.
  function scrollersOf(n) {
    var out = [], cs;
    while (n && n !== document.body && n !== docEl) {
      cs = getComputedStyle(n);
      if (cs.display !== "inline" && /(auto|scroll|hidden|clip|overlay)/.test(cs.overflowX + " " + cs.overflowY)) out.push(n);
      if (cs.position === "fixed") break;
      n = n.parentElement;
    }
    return out;
  }
  function visibleBox(clips) {
    var box = null, i, r, l, t;
    for (i = 0; i < clips.length; i++) {
      r = clips[i].getBoundingClientRect(); l = r.left + clips[i].clientLeft; t = r.top + clips[i].clientTop;
      r = { left: l, top: t, right: l + clips[i].clientWidth, bottom: t + clips[i].clientHeight };
      box = box ? { left: Math.max(box.left, r.left), top: Math.max(box.top, r.top), right: Math.min(box.right, r.right), bottom: Math.min(box.bottom, r.bottom) } : r;
    }
    return box;
  }
  function clipRects(rects, box) {
    var out = [];
    rects.forEach(function (r) {
      var q = { left: Math.max(r.left, box.left), top: Math.max(r.top, box.top), right: Math.min(r.right, box.right), bottom: Math.min(r.bottom, box.bottom) };
      q.height = q.bottom - q.top;
      if (q.right - q.left > 0.5 && q.height > 0.5) out.push(q);
    });
    return out;
  }
  // True when a sticky or fixed part of the page (a header that stays put) sits on top of the point.
  function covered(x, y, anchorEl) {
    if (!document.elementsFromPoint || x < 0 || y < 0 || x >= window.innerWidth || y >= window.innerHeight) return false;
    var list = document.elementsFromPoint(x, y), i, top = null, n, pos;
    // Skip the tools themselves. Some browsers report the element holding them, others the pin inside.
    for (i = 0; i < list.length; i++) if (list[i] !== host && !(list[i].getRootNode && list[i].getRootNode() === root)) { top = list[i]; break; }
    if (!top || top === anchorEl || anchorEl.contains(top) || top.contains(anchorEl)) return false;
    for (n = top; n && n !== document.body && n !== docEl; n = n.parentElement) {
      pos = getComputedStyle(n).position;
      if (pos === "fixed" || pos === "sticky") return !n.contains(anchorEl);
    }
    return false;
  }
  // The pin is drawn above and to the right of its point, so it can reach a header or footer that
  // stays put while the words themselves are still clear of it. Test the pin's own body too.
  function pinCovered(x, y, anchorEl, o) {
    // Test the pin where it is drawn: setPin rounds its position to whole pixels. Each edge is
    // sampled a quarter pixel inside, because browsers round a fractional point differently
    // (one takes 799.6 as 800, off a window 800 high), and a point on the edge can miss the pin.
    x = o.left + Math.round(x - o.left); y = o.top + Math.round(y - o.top);
    // The round pin touches its 28px box at the middle of each side; its point is the lower left corner.
    return covered(x + 14, y - 27.75, anchorEl) || covered(x + 27.75, y - 14, anchorEl) || covered(x + 0.25, y - 14, anchorEl) ||
      covered(x + 14, y - 1.25, anchorEl) || covered(x + 1, y - 1.25, anchorEl) || covered(x + 14, y - 14, anchorEl);
  }
  function resolveOne(c) {
    var a = c.anchor || {}, span, node, parts, at;
    if (a.quote) {
      span = findQuote(a);
      if (span) {
        parts = partsFor(span.s, span.e);
        at = parts.length ? parts[0].startContainer.parentElement : null;
        if (at) return { parts: parts, at: at, clips: scrollersOf(at) };
      }
    }
    if (a.selector) {
      try { node = document.querySelector(a.selector); } catch (err) { node = null; }
      if (node && !host.contains(node)) return { el: node, at: node, clips: scrollersOf(node.parentElement) };
    }
    return {};
  }
  function resolveAll() {
    resolved = {};
    live().forEach(function (c) { resolved[c.id] = resolveOne(c); });
    if (draft && draft.anchor) resolved[PENDING] = resolveOne({ anchor: draft.anchor });
  }

  // ------------------------------------------------------------------ layout
  // Pins and highlights are positioned from the live position of their words every time the
  // layout can have changed: window resize, images and fonts arriving, content changing.

  // Where a comment is right now. "text" and "element" get a pin. "scrolled" means its words are
  // on the page but out of sight inside a scrolling area or under a sticky header: no pin until
  // they come back. "hidden" means they are not displayed at this size. "lost" means they are not
  // on the page at all: such a comment is listed, and is never drawn on top of other content.
  function place(id, anchor, o) {
    var res = resolved[id] || {}, rects, r, a = anchor || {}, box, x, y;
    if (res.parts) {
      rects = rectsOf(res.parts);
      if (!rects.length) return { state: "hidden" };
      box = visibleBox(res.clips || []);
      x = rects[0].left; y = rects[0].top + rects[0].height / 2;
      if (box && (x < box.left - 1 || x > box.right || y < box.top || y > box.bottom)) return { state: "scrolled", rects: clipRects(rects, box) };
      if (covered(x + 2, y, res.at)) return { state: "scrolled", rects: [] };
      if (pinCovered(rects[0].left, rects[0].top + 2, res.at, o)) return { state: "scrolled", rects: box ? clipRects(rects, box) : rects };
      return { state: "text", x: rects[0].left - o.left, y: rects[0].top - o.top + 2, rects: box ? clipRects(rects, box) : rects, bottom: rects[0].bottom - o.top };
    }
    if (res.el) {
      r = res.el.getBoundingClientRect();
      if (!r.width && !r.height) return { state: "hidden" };
      x = r.left + (a.fx == null ? 0.5 : a.fx) * r.width; y = r.top + (a.fy == null ? 0.5 : a.fy) * r.height;
      box = visibleBox(res.clips || []);
      if (box && (x < box.left || x > box.right || y < box.top || y > box.bottom)) return { state: "scrolled", rects: [] };
      if (covered(x, y, res.el) || pinCovered(x, y, res.el, o)) return { state: "scrolled", rects: [] };
      return { state: "element", x: x - o.left, y: y - o.top, rects: [], bottom: y - o.top };
    }
    return { state: "lost" };
  }
  function isLost(id) { var res = resolved[id] || {}; return !res.parts && !res.el; }
  var placed = {};
  function layout(scrollOnly) {
    layoutQueued = false;
    if (!host.isConnected) document.body.appendChild(host);
    var o = host.getBoundingClientRect(), list = live(), seen = {}, spots = [];
    placed = {};
    hlLayer.textContent = "";
    function drawRects(rects, cls) {
      rects.forEach(function (r) {
        var b = document.createElement("i");
        b.className = cls;
        b.style.left = (r.left - o.left) + "px"; b.style.top = (r.top - o.top) + "px";
        b.style.width = (r.right - r.left) + "px"; b.style.height = r.height + "px";
        hlLayer.appendChild(b);
      });
    }
    function setPin(id, pos, label, cls, aria) {
      var b = pinEls[id], shift = 0;
      seen[id] = 1;
      if (pos.x == null) { if (b) { b.remove(); delete pinEls[id]; } return; }
      if (!b) {
        b = pinEls[id] = el("button", { type: "button", "data-id": id });
        b.addEventListener("click", function () { if (id !== PENDING) openCard(id, b); });
        if (canHover()) {
          b.addEventListener("mouseenter", function () { hoverId = id; schedule(); });
          b.addEventListener("mouseleave", function () { if (hoverId === id) { hoverId = null; schedule(); } });
        }
        pinLayer.appendChild(b);
      }
      // Two comments on the same words sit side by side, so each pin can be clicked.
      spots.forEach(function (s) { if (Math.abs(s.x - (pos.x + shift)) < 28 && Math.abs(s.y - pos.y) < 20) shift += 30; });
      spots.push({ x: pos.x + shift, y: pos.y });
      b.className = "pin " + cls;
      b.textContent = label;
      b.setAttribute("aria-label", aria);
      b.style.transform = "translate(" + Math.round(pos.x + shift) + "px," + Math.round(pos.y) + "px)";
      pos.shift = shift;
    }
    list.forEach(function (c, i) {
      var pos = place(c.id, c.anchor, o), done = c.status === "resolved";
      placed[c.id] = pos;
      if (pos.rects && pos.rects.length) {
        if (c.id === openId || c.id === hoverId) drawRects(pos.rects, "focus");
        else if (c.kind === "suggest") drawRects(pos.rects, done ? "done" : "suggest");
      }
      setPin(c.id, pos, String(i + 1), (done ? "resolved " : "") + (c.id === openId ? "open" : ""),
        "Comment " + (i + 1) + " by " + (c.author || "someone") + (done ? ", resolved" : "") + ": " + clip(c.text, 80));
    });
    if (draft && !draft.editId) {
      var pp = place(PENDING, draft.anchor, o);
      placed[PENDING] = pp;
      if (pp.rects && pp.rects.length) drawRects(pp.rects, "pending");
      setPin(PENDING, pp, "+", "pending", "New comment");
    }
    Object.keys(pinEls).forEach(function (id) { if (!seen[id]) { pinEls[id].remove(); delete pinEls[id]; } });
    drawKb(o);
    // A scroll moves pins in and out of view but leaves the open card and the page's length alone.
    if (scrollOnly !== true) { placeTail(o); positionCard(o); }
    cardWanted = false;
  }
  var hoverId = null, cardWanted = false;
  function schedule(scrollOnly) {
    if (scrollOnly !== true) cardWanted = true;
    if (!layoutQueued) { layoutQueued = true; requestAnimationFrame(function () { layout(!cardWanted); }); }
  }
  // On someone's own page nothing may be added to the layout, yet the last lines must be able to
  // scroll clear of the toolbar. One invisible marker below the end of the content gives the page
  // that much more to scroll, without touching any of the page's own boxes.
  function placeTail(o) {
    if (!tailEl) return;
    var x = window.scrollX, y = window.scrollY, h;
    tailEl.style.top = "0px";
    h = docEl.scrollHeight;
    if (h <= docEl.clientHeight) h = Math.max(0, document.body.getBoundingClientRect().bottom + y);
    tailEl.style.top = Math.round(h + 111 - (o.top + y)) + "px";
    if (window.scrollX !== x || window.scrollY !== y) window.scrollTo(x, y);
  }
  function reindexSoon() {
    clearTimeout(reindexTimer);
    reindexTimer = setTimeout(function () { buildIndex(); resolveAll(); schedule(); }, 200);
  }
  // The card opens beside the words it belongs to, then is nudged back inside the window: a card
  // tied to words at the screen edge would otherwise open half off screen.
  function positionCard(o) {
    if (!cardEl || cardEl.hidden) return;
    if (narrow()) { cardEl.style.transform = ""; return; }
    var id = draft && !draft.editId ? PENDING : (draft ? draft.editId : openId), pos = placed[id];
    if (!pos || pos.x == null) pos = { x: window.innerWidth / 2 - 160 - o.left, y: window.scrollY + 120, bottom: 120 - o.top };
    var w = cardEl.offsetWidth, h = cardEl.offsetHeight;
    var left = Math.min(Math.max(pos.x + o.left, 8), window.innerWidth - w - 8);
    var top = pos.bottom + o.top + 10;
    if (top + h > window.innerHeight - 8 && pos.y + o.top - 38 - h > 8) top = pos.y + o.top - 38 - h;
    cardEl.style.transform = "translate(" + Math.round(left - o.left) + "px," + Math.round(top - o.top) + "px)";
  }

  // ------------------------------------------------------------------ card

  function closeCard(keepFocus) {
    var back = draft && draft.editId ? pinEls[draft.editId] : (openId ? pinEls[openId] : null);
    openId = null; draft = null; confirmDeleteId = null;
    delete resolved[PENDING];
    renderCard();
    schedule();
    if (!keepFocus && back && back.isConnected) back.focus({ preventScroll: true });
    else if (!keepFocus && lastFocus && lastFocus.isConnected) lastFocus.focus({ preventScroll: true });
    if (dirtyWhileBusy) { dirtyWhileBusy = false; pull(); }
  }
  function openCard(id, from) {
    if (!items[id] || items[id].deleted) return;
    draft = null; confirmDeleteId = null; delete resolved[PENDING];
    openId = id;
    lastFocus = from || null;
    renderCard();
    layout();
    var pos = placed[id];
    if (pos && pos.state === "scrolled" && resolved[id] && resolved[id].at) {
      resolved[id].at.scrollIntoView({ block: "center", inline: "center" });
      layout();
      pos = placed[id];
    }
    if (pos && pos.x != null) {
      var o = host.getBoundingClientRect(), vy = pos.y + o.top;
      if (vy < 60 || vy > window.innerHeight * (narrow() ? 0.3 : 0.8)) window.scrollBy({ top: vy - window.innerHeight * (narrow() ? 0.2 : 0.35), behavior: calm() ? "auto" : "smooth" });
    }
    var x = cardEl.querySelector(".x");
    if (x) x.focus({ preventScroll: true });
  }
  function startDraft(kind, anchor, keepText) {
    var old = draft;
    draft = { kind: kind, anchor: anchor, text: keepText && old ? old.text : "", replace: keepText && old ? old.replace : "" };
    openId = null; confirmDeleteId = null;
    resolved[PENDING] = resolveOne({ anchor: anchor });
    renderCard();
    layout();
    var f = cardEl.querySelector(myName() ? "textarea" : "input");
    if (f) f.focus({ preventScroll: !narrow() });
  }
  function saveDraft() {
    var name = myName(), nameField = cardEl.querySelector("input[data-f=name]");
    if (nameField) { name = norm(nameField.value); if (name) setName(name); }
    var text = cardEl.querySelector("textarea[data-f=text]").value.trim();
    var repField = cardEl.querySelector("textarea[data-f=replace]"), rep = repField ? repField.value.trim() : "";
    var err = cardEl.querySelector(".note.warn");
    if (!name) { err.textContent = "Add your name so the author knows who said this."; nameField.focus(); return; }
    if (!text && !rep) { err.textContent = "Write the comment first."; cardEl.querySelector("textarea[data-f=text]").focus(); return; }
    var t = now(), id;
    if (draft.editId) {
      id = draft.editId;
      commit({ op: "patch", id: id, fields: { text: text, replace: rep }, updated: t });
    } else {
      id = uid();
      commit({ op: "put", comment: { id: id, kind: draft.kind, text: text, replace: rep, author: name, created: t, updated: t, status: "open", anchor: draft.anchor, replies: [] } });
    }
    draft = null; delete resolved[PENDING];
    resolved[id] = resolveOne(items[id]);
    renderCard();
    layout();
    toast("Comment " + numberOf(id) + " saved.");
    if (pinEls[id]) pinEls[id].focus({ preventScroll: true });
  }
  function quoteOf(c) {
    var a = c.anchor || {};
    if (a.quote) return "“" + clip(a.quote, 180) + "”";
    if (a.selector) return (a.tag === "img" ? "Picture" : "Part of the page") + (a.label ? ": " + a.label : "");
    return "A spot on the page";
  }
  function stateNote(id, c) {
    var res = resolved[id] || {}, a = c.anchor || {};
    if (!res.parts && !res.el) return "Not on this page: the words this was pinned to are no longer in the text, so it has no pin.";
    var pos = placed[id];
    if (pos && pos.state === "hidden") return "The words this is pinned to are hidden at this window size.";
    return "";
  }
  function renderCard() {
    if (cardEl) cardEl.remove();
    cardEl = el("div", { "class": "card ui", hidden: true });
    root.appendChild(cardEl);
    if (draft) { cardEl.hidden = false; renderDraft(); return; }
    var c = openId && items[openId];
    if (!c || c.deleted) { openId = null; return; }
    cardEl.hidden = false;
    var n = numberOf(c.id), done = c.status === "resolved", mine = c.author === myName(), note = stateNote(c.id, c);
    cardEl.setAttribute("role", "dialog");
    cardEl.setAttribute("aria-label", "Comment " + n);
    cardEl.appendChild(el("div", { "class": "row head" }, [
      el("div", { "class": "row" }, [
        el("span", { "class": "num" + (done ? " resolved" : ""), text: String(n) }),
        el("span", { "class": "who", text: c.author || "Someone" }),
        el("span", { "class": "meta", text: when(c.created) })
      ]),
      el("div", { "class": "row" }, [
        el("span", { "class": "chip" + (done ? " ok" : ""), text: done ? "Resolved" : (c.kind === "suggest" ? "Suggestion" : "Open") }),
        btn("Close", "plain x", function () { closeCard(); }, { "aria-label": "Close comment " + n })
      ])
    ]));
    cardEl.appendChild(el("p", { "class": "quote", text: quoteOf(c) }));
    if (note) cardEl.appendChild(el("p", { "class": "note warn", text: note }));
    if (c.text) cardEl.appendChild(el("p", { "class": "text", text: c.text }));
    if (c.replace) { cardEl.appendChild(el("span", { "class": "label", text: "Replace with" })); cardEl.appendChild(el("p", { "class": "text", text: c.replace })); }
    if (c.proposal) cardEl.appendChild(renderProposal(c));
    if (c.replies && c.replies.length) {
      cardEl.appendChild(el("ul", { "class": "replies" }, c.replies.map(function (r) {
        return el("li", {}, [el("span", { "class": "who", text: (r.author || "Someone") + " " }), el("span", { "class": "meta", text: when(r.at) }), el("div", { text: r.text })]);
      })));
    }
    if (confirmDeleteId === c.id) {
      cardEl.appendChild(el("p", { "class": "note warn", text: "Delete comment " + n + "? This cannot be undone." }));
      cardEl.appendChild(el("div", { "class": "row" }, [
        btn("Delete", "primary", function () { var id = c.id; confirmDeleteId = null; openId = null; commit({ op: "delete", id: id, updated: now() }); renderCard(); toast("Comment deleted."); barEl.querySelector("button").focus({ preventScroll: true }); }),
        btn("Keep", "", function () { confirmDeleteId = null; renderCard(); schedule(); })
      ]));
      return;
    }
    var reply = el("textarea", { "class": "one", "data-f": "reply", rows: "1", "aria-label": "Reply to comment " + n, placeholder: "Reply" });
    cardEl.appendChild(reply);
    cardEl.appendChild(el("div", { "class": "row" }, [
      btn("Reply", "", function () {
        var v = reply.value.trim(), name = myName();
        if (!v) { reply.focus(); return; }
        if (!name) { name = "Reviewer"; }
        commit({ op: "reply", id: c.id, reply: { id: uid().replace("c_", "r_"), author: name, text: v, at: now() } });
        renderCard(); schedule();
      }),
      mine ? btn("Edit", "", function () {
        draft = { kind: c.kind, anchor: c.anchor, text: c.text || "", replace: c.replace || "", editId: c.id };
        renderCard(); schedule();
        var f = cardEl.querySelector("textarea"); if (f) f.focus({ preventScroll: true });
      }) : null,
      btn(done ? "Reopen" : "Resolve", "", function () {
        commit({ op: "patch", id: c.id, fields: { status: done ? "open" : "resolved" }, updated: now() });
        renderCard(); schedule();
        var x = cardEl.querySelector(".x"); if (x) x.focus({ preventScroll: true });
      }),
      btn("Delete", "danger", function () { confirmDeleteId = c.id; renderCard(); schedule(); var b = cardEl.querySelector(".btn.primary"); if (b) b.focus({ preventScroll: true }); })
    ]));
  }
  // A proposed change shows the exact words before and after. Nothing is applied to the source
  // until someone approves it here (or says so to the author).
  function renderProposal(c) {
    var p = c.proposal, box = el("div", { "class": "proposal" });
    var st = p.status || "proposed";
    box.appendChild(el("div", { "class": "row head" }, [
      el("span", { "class": "label", text: "Proposed change" + (p.by ? " from " + p.by : "") }),
      el("span", { "class": "chip" + (st === "approved" || st === "applied" ? " ok" : st === "rejected" ? " warn" : ""), text: st.charAt(0).toUpperCase() + st.slice(1) })
    ]));
    if (p.before) box.appendChild(el("p", { "class": "before", text: p.before, "aria-label": "Before: " + p.before }));
    box.appendChild(el("p", { "class": "after", text: p.after || "(remove these words)", "aria-label": "After: " + (p.after || "remove these words") }));
    if (p.why) box.appendChild(el("p", { "class": "note", text: p.why }));
    if (st !== "applied") {
      var set = function (v) { var np = JSON.parse(JSON.stringify(p)); np.status = v; np.updated = now(); np.decided_by = myName() || "Reviewer"; commit({ op: "patch", id: c.id, fields: { proposal: np }, updated: now() }); renderCard(); schedule(); };
      box.appendChild(el("div", { "class": "row" }, [
        btn("Approve", st === "approved" ? "" : "primary", function () { set("approved"); }, { "aria-pressed": st === "approved" ? "true" : "false" }),
        btn("Reject", "", function () { set("rejected"); }, { "aria-pressed": st === "rejected" ? "true" : "false" })
      ]));
    }
    return box;
  }
  function renderDraft() {
    var suggest = draft.kind === "suggest", editing = !!draft.editId;
    cardEl.setAttribute("role", "dialog");
    cardEl.setAttribute("aria-label", editing ? "Edit comment" : (suggest ? "New suggestion" : "New comment"));
    cardEl.appendChild(el("div", { "class": "row head" }, [
      el("span", { "class": "who", text: editing ? "Edit comment " + numberOf(draft.editId) : (suggest ? "Suggest a change" : "New comment") }),
      btn("Cancel", "plain x", function () { closeCard(); })
    ]));
    cardEl.appendChild(el("p", { "class": "quote", text: quoteOf({ anchor: draft.anchor }) }));
    if (!myName()) {
      cardEl.appendChild(el("label", { "class": "label", "for": "pc-name", text: "Your name" }));
      cardEl.appendChild(el("input", { type: "text", id: "pc-name", "data-f": "name", autocomplete: "name", maxlength: "60" }));
    }
    cardEl.appendChild(el("label", { "class": "label", "for": "pc-text", text: suggest ? "What should change, and why" : "Comment" }));
    var ta = el("textarea", { id: "pc-text", "data-f": "text", rows: "3", maxlength: "4000" });
    ta.value = draft.text || "";
    ta.addEventListener("input", function () { draft.text = ta.value; });
    cardEl.appendChild(ta);
    if (suggest) {
      cardEl.appendChild(el("label", { "class": "label", "for": "pc-rep", text: "Replace with (optional)" }));
      var rp = el("textarea", { id: "pc-rep", "class": "one", "data-f": "replace", rows: "1", maxlength: "4000" });
      rp.value = draft.replace || "";
      rp.addEventListener("input", function () { draft.replace = rp.value; });
      cardEl.appendChild(rp);
    }
    cardEl.appendChild(el("p", { "class": "note warn", role: "alert" }));
    cardEl.appendChild(el("div", { "class": "row" }, [btn("Save", "primary", saveDraft), btn("Cancel", "", function () { closeCard(); })]));
    cardEl.addEventListener("keydown", function (e) { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); saveDraft(); } });
  }

  // ------------------------------------------------------------------ toolbar, menu, list

  function setMode(m) {
    mode = mode === m ? null : m;
    if (draft && !draft.editId && !draft.text && !draft.replace) closeCard(true);
    kbAt = -1;
    docEl.classList.toggle("pin-comments-comment", mode === "comment");
    docEl.classList.toggle("pin-comments-suggest", mode === "suggest");
    if (mode === "comment") collectBlocks();
    renderBar();
    schedule();
  }
  function renderBar() {
    var n = live().length, open = live().filter(function (c) { return c.status !== "resolved"; }).length;
    var gone = live().filter(function (c) { return isLost(c.id); }).length;
    if (barEl) barEl.remove();
    barEl = el("div", { "class": "bar ui " + ui.corner, role: "toolbar", "aria-label": "Review tools" }, [
      btn("Comment", "", function () { closeMenu(); setMode("comment"); focusBar(0); }, { "aria-pressed": mode === "comment" ? "true" : "false", title: "Pin a comment to a spot" }),
      btn("Suggest", "", function () { closeMenu(); setMode("suggest"); focusBar(1); }, { "aria-pressed": mode === "suggest" ? "true" : "false", title: "Select words and suggest a change" }),
      el("button", { type: "button", "class": "btn", "aria-expanded": panelEl ? "true" : "false", "aria-label": "All comments, " + n + " in total, " + open + " open" + (gone ? ", " + gone + " not on this page" : ""), onclick: function () { closeMenu(); togglePanel(); } }, ["All ", el("span", { "class": "count", text: String(n) })]),
      btn("More", "", function () { toggleMenu(); }, { "aria-haspopup": "menu", "aria-expanded": menuEl ? "true" : "false" })
    ]);
    root.appendChild(barEl);
    fitPanel();
    if (hintEl) hintEl.remove();
    hintEl = null;
    if (mode) {
      hintEl = el("div", { "class": "hint ui " + ui.corner, text: mode === "comment" ? "Click or tap a spot to comment. Keyboard: up and down arrows, then Enter." : "Select the words you want changed. A click on a button or link takes its whole label." });
      root.appendChild(hintEl);
      liveEl.textContent = hintEl.textContent;
    }
  }
  function focusBar(i) { var b = barEl.querySelectorAll("button")[i]; if (b) b.focus({ preventScroll: true }); }
  function closeMenu() { if (menuEl) { menuEl.remove(); menuEl = null; } }
  function toggleMenu() {
    if (menuEl) { closeMenu(); renderBar(); focusBar(3); return; }
    var entries = [
      ["Export comments", exportDialog],
      ["Import comments", importDialog],
      CFG.versions && CFG.versions.length ? ["Earlier versions (" + CFG.versions.length + ")", versionsDialog] : null,
      [ui.hidden ? "Show pins" : "Hide pins", function () { ui.hidden = !ui.hidden; pinLayer.classList.toggle("hidden", ui.hidden); hlLayer.classList.toggle("hidden", ui.hidden); }],
      ["Move this toolbar", function () { var order = ["br", "bl", "tl", "tr"]; ui.corner = order[(order.indexOf(ui.corner) + 1) % 4]; saveUi(); }],
      ["Change my name", nameDialog],
      ["Delete my comments", deleteMineDialog],
      ["How this works", helpDialog]
    ];
    menuEl = el("div", { "class": "menu ui " + ui.corner, role: "menu" }, entries.filter(Boolean).map(function (it) {
      return btn(it[0], "", function () { closeMenu(); it[1](); renderBar(); if (!scrimEl) focusBar(3); }, { role: "menuitem" });
    }));
    root.appendChild(menuEl);
    renderBar();
    menuEl.querySelector("button").focus({ preventScroll: true });
  }
  function togglePanel() {
    if (panelEl) { panelEl.remove(); panelEl = null; renderBar(); focusBar(2); return; }
    renderPanel();
    renderBar();
    var b = panelEl.querySelector("button"); if (b) b.focus({ preventScroll: true });
  }
  function renderPanel() {
    var list = live(), shown, here, lost;
    if (panelEl) panelEl.remove();
    shown = list.filter(function (c) { return ui.filter === "all" || (ui.filter === "open") === (c.status !== "resolved"); });
    here = shown.filter(function (c) { return !isLost(c.id); });
    lost = shown.filter(function (c) { return isLost(c.id); });
    function tab(key, label) { return btn(label, "", function () { ui.filter = key; keepFocus(function () { return panelEl; }, renderPanel); }, { "aria-pressed": ui.filter === key ? "true" : "false" }); }
    function row(c) {
      var n = list.indexOf(c) + 1, gone = isLost(c.id), note = gone ? "" : stateNote(c.id, c), p = c.proposal;
      return el("li", {}, [el("button", { type: "button", "class": "item", "data-id": c.id,
        "aria-label": "Comment " + n + " by " + (c.author || "someone") + (c.status === "resolved" ? ", resolved" : "") + (gone ? ", could not be placed on this page" : "") + ": " + clip(c.text || c.replace, 140),
        onclick: function () { if (narrow()) togglePanel(); openCard(c.id); } }, [
        el("span", { "class": "num" + (c.status === "resolved" ? " resolved" : ""), text: String(n) }),
        el("span", { "class": "body" }, [
          el("span", { "class": "t", text: clip(c.text || c.replace, 140) }),
          el("span", { "class": "q", text: (c.author || "Someone") + (gone ? " wrote this about " : " on ") + quoteOf(c) }),
          p ? el("span", { "class": "q", text: "Proposed change: " + (p.status || "proposed") }) : null,
          note ? el("span", { "class": "q", text: note }) : null
        ])
      ])]);
    }
    panelEl = el("div", { "class": "panel ui", role: "dialog", "aria-label": "All comments" }, [
      el("div", { "class": "top" }, [
        el("div", { "class": "row head" }, [el("h2", { text: "Comments (" + list.length + ")" }), btn("Close", "plain x", function () { togglePanel(); })]),
        el("div", { "class": "row" }, [tab("all", "All"), tab("open", "Open"), tab("resolved", "Resolved")])
      ]),
      shown.length ? el("div", { "class": "items" }, [
        here.length ? el("ul", { "class": "group", "aria-label": "On this page" }, here.map(row)) : null,
        lost.length ? el("h3", { "class": "grouphead", id: "pc-lost", text: "Not on this page (" + lost.length + ")" }) : null,
        lost.length ? el("p", { "class": "note", text: "The words these were pinned to are no longer in the text, so they have no pin." }) : null,
        lost.length ? el("ul", { "class": "group lost", "aria-labelledby": "pc-lost" }, lost.map(row)) : null
      ]) : el("p", { "class": "empty", text: list.length ? "Nothing in this view." : "No comments yet. Choose Comment, then click a spot on the page." }),
      el("div", { "class": "foot row" }, [btn("Export comments", "primary", exportDialog), btn("Import", "", importDialog)])
    ]);
    root.appendChild(panelEl);
    fitPanel();
  }
  // The toolbar stays where the reviewer put it, so the open list makes room for it instead: the
  // band at the end nearest the toolbar (the footer below, the heading above) grows until every
  // button in the list sits clear of the toolbar. Measured, so it holds at every width and corner.
  function fitPanel() {
    if (!panelEl || !barEl) return;
    var top = panelEl.querySelector(".top"), foot = panelEl.querySelector(".foot");
    top.style.paddingTop = ""; foot.style.paddingBottom = "";
    var b = barEl.getBoundingClientRect(), p = panelEl.getBoundingClientRect();
    if (b.left >= p.right || b.right <= p.left || b.top >= p.bottom || b.bottom <= p.top) return;
    if (b.top + b.height / 2 < p.top + p.height / 2) top.style.paddingTop = Math.ceil(b.bottom - p.top + 8) + "px";
    else foot.style.paddingBottom = Math.ceil(p.bottom - b.top + 8) + "px";
  }
  function refresh() {
    resolveAll();
    keepFocus(function () { return barEl; }, renderBar);
    if (panelEl) keepFocus(function () { return panelEl; }, renderPanel);
    if (!draft && openId) keepFocus(function () { return cardEl; }, renderCard);
    schedule();
  }

  // ------------------------------------------------------------------ dialogs

  function closeDialog() { if (scrimEl) { scrimEl.remove(); scrimEl = null; focusBar(3); } }
  function dialog(title, kids, wide, soft) {
    if (scrimEl) scrimEl.remove();
    var d = el("div", { "class": "dialog ui" + (wide ? " wide" : ""), role: "dialog", "aria-modal": "true", "aria-label": title }, [
      el("div", { "class": "row head" }, [el("h2", { text: title }), btn("Close", "plain x", closeDialog)])
    ].concat(kids));
    scrimEl = el("div", { "class": "scrim" + (soft ? " soft " + ui.corner : ""), onclick: function (e) { if (e.target === scrimEl) closeDialog(); } }, [d]);
    root.appendChild(scrimEl);
    var f = d.querySelector("textarea, input, .btn.primary") || d.querySelector("button");
    if (f) f.focus({ preventScroll: true });
    return d;
  }
  function exportData() {
    var all = [], id, list = live(), c, pos;
    for (id in items) {
      c = JSON.parse(JSON.stringify(items[id]));
      if (!c.deleted) {
        c.n = list.map(function (x) { return x.id; }).indexOf(id) + 1;
        pos = resolved[id] || {};
        c.found = !!(pos.parts || pos.el);
      }
      all.push(c);
    }
    all.sort(function (a, b) { return (a.n || 1e9) - (b.n || 1e9); });
    return { format: "pin-comments", version: 1, page: { id: PAGE_ID, title: CFG.title || "", hash: CFG.hash || "", built: CFG.built || "" }, exported: new Date().toISOString(), exported_by: myName(), comments: all };
  }
  function exportDialog() {
    var text = JSON.stringify(exportData(), null, 1), name = PAGE_ID + "-comments" + (myName() ? "-" + slug(myName()) : "") + ".json";
    var status = el("p", { "class": "note", role: "status" });
    var box = el("textarea", { "class": "export", readonly: true, "aria-label": "Comments as text" });
    box.value = text;
    box.addEventListener("focus", function () { box.select(); });
    var n = live().length;
    dialog("Export comments", [
      el("p", { text: n + (n === 1 ? " comment" : " comments") + " in " + name + ". " + (CFG.returnNote || "Send the file, or paste the text below, to the person who gave you this page.") }),
      el("div", { "class": "row" }, [
        btn("Download the file", "primary", function () { download(name, text); status.textContent = "Downloaded " + name + "."; }),
        btn("Copy the text", "", function () { copy(text, box, status); })
      ]),
      status, box
    ]);
    download(name, text);
    copy(text, box, status, "Downloaded " + name + " and copied the same text.");
  }
  function download(name, text) {
    try {
      var a = el("a", { href: URL.createObjectURL(new Blob([text], { type: "application/json" })), download: name });
      root.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    } catch (e) { /* the text box in the dialog is the fallback */ }
  }
  function copy(text, box, status, okMsg) {
    var fail = function () {
      var ok = false;
      try { box.focus(); box.select(); ok = document.execCommand("copy"); } catch (e) { ok = false; }
      status.textContent = ok ? (okMsg || "Copied.") : "Copying is blocked here. Select the text below and copy it yourself.";
    };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(function () { status.textContent = okMsg || "Copied."; }, fail);
    else fail();
  }
  function importDialog() {
    var status = el("p", { "class": "note", role: "status" });
    var file = el("input", { type: "file", accept: ".json,application/json", multiple: true, "aria-label": "Comment files" });
    var box = el("textarea", { "class": "export", "aria-label": "Or paste exported comments here", placeholder: "Or paste exported comments here" });
    var force = false;
    var maxCount = CFG.maxComments || 500, maxBytes = (CFG.maxFileMb || 5) * 1048576;
    function refuse(msg) { status.className = "note warn"; status.textContent = msg + " Nothing was added."; liveEl.textContent = status.textContent; }
    function take(texts) {
      var added = 0, updated = 0, same = 0, other = "", bad = 0, incoming = 0, fresh = 0;
      var sets = [];
      texts.forEach(function (t) {
        var d;
        try { d = JSON.parse(t); } catch (e) { bad++; return; }
        if (!d || d.format !== "pin-comments" || !Array.isArray(d.comments)) { bad++; return; }
        if (d.page && d.page.id !== PAGE_ID && !force) { other = d.page.id; return; }
        sets.push(d);
      });
      if (other) { force = true; status.className = "note warn"; status.textContent = "These comments were written on another page (" + other + "). Press Import again to add them anyway."; return; }
      // A page is for a review round, not an archive: refuse a load it cannot show usefully.
      sets.forEach(function (d) { d.comments.forEach(function (c) { incoming++; if (c && typeof c.id === "string" && !c.deleted && !items[c.id]) fresh++; }); });
      if (incoming > maxCount) { refuse("That is " + incoming + " comments. The limit for one import is " + maxCount + "."); return; }
      if (live().length + fresh > maxCount) { refuse("That would put " + (live().length + fresh) + " comments on this page. The limit is " + maxCount + "."); return; }
      sets.forEach(function (d) {
        d.comments.forEach(function (c) {
          if (!c || typeof c.id !== "string") { bad++; return; }
          var before = JSON.stringify(items[c.id] || null), rec = JSON.parse(JSON.stringify(c)), r;
          delete rec.n; delete rec.found;
          if (API && rec.deleted) return;
          r = mergeRecord(rec);
          if (r === "added") added++; else if (r === "updated") updated++; else same++;
          if (API && r !== "same" && JSON.stringify(items[c.id]) !== before) outbox.push({ op: "put", comment: items[c.id] });
        });
      });
      save(); if (API) flush();
      refresh();
      status.className = "note" + (bad && !added && !updated && !same ? " warn" : "");
      status.textContent = (bad && !sets.length) ? "That is not a comments file from this kind of page." : "Added " + added + ", updated " + updated + ", already here " + same + (bad ? ", skipped " + bad + " unreadable" : "") + ".";
      liveEl.textContent = status.textContent;
    }
    dialog("Import comments", [
      el("p", { text: "Add comments exported from another copy of this page. Comments already here are kept; the newer version of each one wins." }),
      file, box,
      el("div", { "class": "row" }, [btn("Import", "primary", function () {
        var files = Array.prototype.slice.call(file.files || []);
        if (!files.length && !box.value.trim()) { status.textContent = "Choose a file or paste the text first."; return; }
        var big = files.filter(function (f) { return f.size > maxBytes; })[0];
        if (big) { refuse(big.name + " is " + (big.size / 1048576).toFixed(1) + " MB. The limit for a comments file is " + (maxBytes / 1048576) + " MB."); return; }
        if (box.value.length > maxBytes) { refuse("The pasted text is " + (box.value.length / 1048576).toFixed(1) + " MB. The limit is " + (maxBytes / 1048576) + " MB."); return; }
        var texts = box.value.trim() ? [box.value] : [], left = files.length;
        if (!left) { take(texts); return; }
        files.forEach(function (f) { var r = new FileReader(); r.onload = function () { texts.push(String(r.result)); if (--left === 0) take(texts); }; r.onerror = function () { if (--left === 0) take(texts); }; r.readAsText(f); });
      })]),
      status
    ]);
  }
  function versionsDialog() {
    var view = el("div", { "class": "diff" });
    var d = dialog("Earlier versions", [
      el("p", { text: "What changed between an earlier version and the page you are reading. Added words are underlined, removed words are struck through." }),
      el("div", { "class": "row" }, CFG.versions.map(function (v, i) {
        return btn("Version " + v.n + (v.label ? ": " + v.label : ""), "", function (e) {
          view.innerHTML = v.diff; // built and escaped by the build script, never reviewer text
          Array.prototype.forEach.call(d.querySelectorAll("[data-v]"), function (b) { b.setAttribute("aria-pressed", b === e.currentTarget ? "true" : "false"); });
        }, { "data-v": String(i), "aria-pressed": "false", title: v.built || "" });
      })),
      view
    ], true);
    var first = d.querySelector("[data-v]"); if (first) first.click();
  }
  function nameDialog() {
    var input = el("input", { type: "text", "aria-label": "Your name", maxlength: "60", autocomplete: "name" });
    input.value = myName();
    dialog("Your name", [
      el("p", { text: "Shown on the comments you write from now on." }), input,
      el("div", { "class": "row" }, [btn("Save", "primary", function () { var v = norm(input.value); if (v) { setName(v); closeDialog(); refresh(); } else input.focus(); })])
    ]);
  }
  // One reviewer can clear their own comments in one go, never anyone else's.
  function deleteMineDialog() {
    var me = myName(), mine = live().filter(function (c) { return me && c.author === me; });
    dialog("Delete my comments", [
      el("p", { text: mine.length ? "Delete the " + mine.length + (mine.length === 1 ? " comment" : " comments") + " written as " + me + "? Comments from other people stay. This cannot be undone." : "There are no comments written under your name on this page." }),
      el("div", { "class": "row" }, mine.length ? [
        btn("Delete mine", "primary", function () { var t = now(); mine.forEach(function (c) { commit({ op: "delete", id: c.id, updated: t }); }); closeDialog(); toast("Deleted " + mine.length + "."); }),
        btn("Keep them", "", closeDialog)
      ] : [btn("Close", "primary", closeDialog)])
    ]);
  }
  function helpDialog() {
    try { localStorage.setItem(HELP_KEY, "1"); } catch (e) { /* shown again next time */ }
    dialog("How to comment on this page", [
      el("ol", {}, [
        el("li", { text: "Comment: choose Comment, then click or tap the spot. The pin attaches to the nearest words." }),
        el("li", { text: "Suggest: choose Suggest, then select the exact words you want changed." }),
        el("li", { text: "Send them back: open More, choose Export comments, and send the file." })
      ]),
      el("p", { "class": "note", text: API ? "Comments on this page are shared with the other reviewers." : "Comments stay in this browser until you export them. Nothing is sent anywhere." }),
      el("p", { "class": "note", text: "Keyboard: the tools are the last stop in the tab order. In Comment mode, the up and down arrows move through the page and Enter comments there. Escape closes the open box." }),
      el("div", { "class": "row" }, [btn("Got it", "primary", closeDialog)])
    ], false, true); // a card in the corner, never a sheet over the page
  }

  // ------------------------------------------------------------------ keyboard target (comment mode)

  function collectBlocks() {
    kbBlocks = [];
    var all = document.body.querySelectorAll("*"), i, n, j, has, r;
    for (i = 0; i < all.length && kbBlocks.length < 4000; i++) {
      n = all[i];
      if (n === host || n.closest(SKIP)) continue;
      has = /^(IMG|VIDEO|CANVAS|SVG)$/i.test(n.tagName);
      for (j = 0; !has && j < n.childNodes.length; j++) if (n.childNodes[j].nodeType === 3 && norm(n.childNodes[j].nodeValue)) has = true;
      if (!has) continue;
      r = n.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) kbBlocks.push(n);
    }
  }
  function drawKb(o) {
    var n = kbBlocks[kbAt];
    if (mode !== "comment" || kbAt < 0 || !n || !n.isConnected) { kbBox.hidden = true; return; }
    var r = n.getBoundingClientRect();
    kbBox.hidden = false;
    kbBox.style.transform = "translate(" + Math.round(r.left - o.left - 4) + "px," + Math.round(r.top - o.top - 4) + "px)";
    kbBox.style.width = Math.round(r.width + 8) + "px";
    kbBox.style.height = Math.round(r.height + 8) + "px";
    kbBox.setAttribute("aria-label", "Comment on: " + (clip(n.textContent, 80) || n.getAttribute("alt") || n.tagName.toLowerCase()));
  }
  function walk(step) {
    if (!kbBlocks.length) collectBlocks();
    if (!kbBlocks.length) return;
    if (kbAt < 0) {
      kbAt = 0;
      for (var i = 0; i < kbBlocks.length; i++) { if (kbBlocks[i].getBoundingClientRect().top >= 0) { kbAt = i; break; } }
    } else kbAt = Math.min(kbBlocks.length - 1, Math.max(0, kbAt + step));
    kbBlocks[kbAt].scrollIntoView({ block: "center" });
    layout();
    kbBox.focus({ preventScroll: true });
  }
  function commentOnKb() {
    var n = kbBlocks[kbAt];
    if (!n) return;
    var r = n.getBoundingClientRect(), anchor = null, i, span;
    if (!/^(IMG|VIDEO|CANVAS|SVG)$/i.test(n.tagName)) {
      for (i = 0; i < index.nodes.length; i++) {
        if (n.contains(index.nodes[i]) && norm(index.nodes[i].nodeValue)) { span = wordsAt(posOf(i, 0)); if (span) anchor = anchorFromSpan(span.s, span.e, r.left, r.top); break; }
      }
    }
    if (!anchor) anchor = anchorFromElement(n, r.left + r.width / 2, r.top + r.height / 2);
    lastFocus = kbBox;
    startDraft("comment", anchor, true);
  }

  // ------------------------------------------------------------------ events
  // While a tool is on, the page under review does nothing: no link opens, no menu drops, no form
  // takes typing. This is done by listening first (window, capture phase), never by laying a
  // sheet over the page, so with the tools off the page works exactly as it does without them.

  var SHIELD = ["click", "dblclick", "auxclick", "mousedown", "mouseup", "pointerdown", "pointerup", "submit", "keydown", "keyup", "keypress", "beforeinput", "dragstart",
    "mouseover", "mouseout", "mouseenter", "mouseleave", "mousemove", "pointerover", "pointerout", "pointerenter", "pointerleave", "pointermove"];
  function shield(e) {
    if (e.type === "mousedown" || e.type === "pointerdown") pointerDown = true;
    if (e.type === "mouseup" || e.type === "pointerup") pointerDown = false;
    if (e.type === "keydown") { if (onKey(e)) return; }
    if (fromHost(e)) return;
    if (!mode) {
      // Tools off: the page gets its click. An open comment closes, an unsaved draft stays.
      if (e.type === "click" && openId && !draft) closeCard(true);
      if (e.type === "click" && menuEl) { closeMenu(); renderBar(); }
      return;
    }
    e.stopImmediatePropagation();
    var t = e.type;
    if (t === "click" || t === "dblclick" || t === "auxclick" || t === "submit" || t === "dragstart" || t === "beforeinput") e.preventDefault();
    if (t === "mousedown" && mode === "comment") e.preventDefault();
    if (t === "keydown" || t === "keypress") {
      var k = e.key;
      if (k === "Enter" || k === " " || (k && k.length === 1 && !e.metaKey && !e.ctrlKey && !e.altKey && e.target && e.target.closest && e.target.closest("input,textarea,select,[contenteditable]"))) e.preventDefault();
    }
    if (t === "click") {
      if (menuEl) { closeMenu(); renderBar(); }
      if (mode === "comment") {
        kbAt = -1;
        startDraft("comment", anchorFromPoint(e.target, e.clientX, e.clientY), true);
      } else if (mode === "suggest") {
        var sel = window.getSelection();
        // Browsers will not let you drag-select inside a link or a button, so a plain click on
        // one takes its whole label. Nothing navigates or submits.
        var ctl = e.target.closest && e.target.closest("a,button,[role=button],summary,label");
        if ((!sel || sel.isCollapsed) && ctl && norm(ctl.textContent)) {
          var r = document.createRange(); r.selectNodeContents(ctl);
          var a = anchorFromRange(r);
          if (a) startDraft("suggest", a, true);
        }
      }
    }
    if (t === "mouseup" || t === "pointerup" || t === "keyup") setTimeout(takeSelection, 0);
  }
  function takeSelection() {
    if (mode !== "suggest" || pointerDown) return;
    var sel = window.getSelection();
    if (!sel || sel.isCollapsed || !sel.rangeCount) return;
    var range = sel.getRangeAt(0);
    if (host.contains(range.commonAncestorContainer) || !norm(String(sel))) return;
    var a = anchorFromRange(range);
    if (!a) return;
    if (draft && !draft.editId && draft.anchor && draft.anchor.quote === a.quote && draft.anchor.pos === a.pos) return;
    // The page's own selection disappears when the note box takes focus, so the chosen words are
    // drawn as a highlight of ours for as long as the box is open.
    startDraft("suggest", a, true);
  }
  // Returns true when the key was fully handled here.
  function onKey(e) {
    var inHost = fromHost(e), typing = inHost && isField(deepActive());
    if (e.key === "Escape") {
      // Escape closes one thing at a time. With a box open it closes only the box and leaves the
      // tool on; leaving the tool too would let the next click follow a link.
      var did = true;
      if (scrimEl) closeDialog();
      else if (menuEl) { closeMenu(); renderBar(); focusBar(3); }
      else if (confirmDeleteId) { confirmDeleteId = null; renderCard(); schedule(); }
      else if (draft || openId) closeCard();
      else if (panelEl) togglePanel();
      else if (kbAt >= 0) { kbAt = -1; schedule(); focusBar(0); }
      else if (mode) { var was = mode; setMode(mode); focusBar(was === "comment" ? 0 : 1); }
      else did = false;
      if (did) { e.preventDefault(); e.stopImmediatePropagation(); }
      return did;
    }
    if (mode === "comment" && !typing && !draft && !openId && !scrimEl && !menuEl && !panelEl) {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); e.stopImmediatePropagation(); walk(e.key === "ArrowDown" ? 1 : -1); return true; }
      if ((e.key === "Enter" || e.key === " ") && kbAt >= 0 && deepActive() === kbBox) { e.preventDefault(); e.stopImmediatePropagation(); commentOnKb(); return true; }
    }
    return false;
  }

  // ------------------------------------------------------------------ start

  function boot() {
    host = document.createElement("pin-comments-layer");
    host.setAttribute("data-pin-comments-skip", "");
    root = host.attachShadow({ mode: "open" });
    root.appendChild(el("style", { text: CFG.css || "" }));
    hlLayer = el("div", { "class": "hl", "aria-hidden": "true" });
    pinLayer = el("div", { "class": "pins ui" });
    kbBox = el("div", { "class": "kb", tabindex: "-1", role: "button", hidden: true });
    toastEl = el("div", { "class": "toast ui", hidden: true, "aria-hidden": "true" });
    liveEl = el("div", { "class": "sr", role: "status", "aria-live": "polite" });
    [hlLayer, kbBox, pinLayer, toastEl, liveEl].forEach(function (n) { root.appendChild(n); });
    if (CFG.mode === "page") { tailEl = el("div", { "class": "tail", "aria-hidden": "true" }); root.appendChild(tailEl); }
    // The only style added to the page itself: the pointer shape while a tool is on.
    var st = el("style", { "data-pin-comments": "", text: "html.pin-comments-comment, html.pin-comments-comment * { cursor: crosshair !important; } html.pin-comments-suggest, html.pin-comments-suggest * { cursor: text !important; }" });
    document.head.appendChild(st);
    document.body.appendChild(host);

    load();
    // With a shared thread the server's list is the only source, so embedded comments are not used.
    if (!API) (CFG.seed || []).forEach(function (c) { if (c && c.id) mergeRecord(JSON.parse(JSON.stringify(c))); });
    buildIndex();
    resolveAll();
    renderCard();
    renderBar();
    layout();

    SHIELD.forEach(function (t) { window.addEventListener(t, shield, true); });
    window.addEventListener("touchstart", function (e) { if (!fromHost(e)) pointerDown = true; }, { capture: true, passive: true });
    window.addEventListener("touchend", function (e) { pointerDown = false; if (mode === "suggest" && !fromHost(e)) setTimeout(takeSelection, 350); }, { capture: true, passive: true });
    document.addEventListener("selectionchange", function () { if (mode !== "suggest") return; clearTimeout(selTimer); selTimer = setTimeout(takeSelection, 700); });
    window.addEventListener("resize", function () { fitPanel(); schedule(); });
    window.addEventListener("scroll", function () { schedule(true); }, { capture: true, passive: true });
    document.addEventListener("load", schedule, true);
    document.addEventListener("transitionend", schedule, true);
    document.addEventListener("animationend", schedule, true);
    if (window.ResizeObserver) { var ro = new ResizeObserver(schedule); ro.observe(docEl); ro.observe(document.body); }
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(schedule);
    // Pages that rewrite their own text (rotating headlines, app re-renders) drop what a comment
    // was tied to. Watch for changes and tie each comment back on as soon as its words return.
    new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) { if (list[i].target !== host && !host.contains(list[i].target)) { reindexSoon(); return; } }
    }).observe(document.body, { childList: true, subtree: true, characterData: true });

    var seen = false;
    try { seen = !!localStorage.getItem(HELP_KEY); } catch (e) { seen = false; }
    if (!seen && !CFG.quiet) helpDialog();
    startSharing();
    window.__pinComments.ready = true;
  }
  // Start after the page has finished loading (images decoded, fonts in), and a moment later on a
  // page built by a web app, so the app has finished drawing before anything is added to it.
  function start() { setTimeout(boot, CFG.settle || 0); }
  if (document.readyState === "complete") start(); else window.addEventListener("load", start);
})();
