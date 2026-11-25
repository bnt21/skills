// apply-red-edits.mjs — surgical find/replace scoped to one tab, with every inserted
// replacement styled RED (proposed-copy convention: changed copy red, untouched black).
// Usage: node apply-red-edits.mjs <plan.json>   plan: {docId, tabId, replace:[{find, replace}], unbold?, clearLink?, color?}
// Every find must occur exactly once in the tab; any miss aborts before a single write.
// plan.clearLink: true strips inherited links from inserted text.
import { docsClient } from './_auth.mjs';
import fs from 'fs';
import path from 'path';
import os from 'os';

const docs = docsClient();

const plan = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const { docId, tabId } = plan;
const RED = { color: { rgbColor: plan.color || { red: 1, green: 0, blue: 0 } } };   // plan.color overrides red (e.g. blue for a second review pass)

async function getTab() {
  const { data } = await docs.documents.get({ documentId: docId, includeTabsContent: true });
  const flat = []; const walk = (t) => { flat.push(t); (t.childTabs || []).forEach(walk); };
  (data.tabs || []).forEach(walk);
  const tab = flat.find((t) => t.tabProperties.tabId === tabId);
  if (!tab) throw new Error('tab not found');
  return tab;
}
function flatten(tab) {
  let text = ''; const idx = [];
  const walkEls = (elements) => {
    for (const el of elements || []) {
      if (el.paragraph) {
        for (const pe of el.paragraph.elements || []) {
          const run = pe.textRun;
          if (!run || typeof run.content !== 'string') continue;
          for (let i = 0; i < run.content.length; i++) { text += run.content[i]; idx.push(pe.startIndex + i); }
        }
      } else if (el.table) {
        for (const row of el.table.tableRows || []) for (const cell of row.tableCells || []) walkEls(cell.content);
      }
    }
  };
  walkEls(tab.documentTab.body.content);
  return { text, idx };
}

let tab = await getTab();
const { text, idx } = flatten(tab);
const edits = [];
for (const e of plan.replace || []) {
  const hits = [];
  let p = text.indexOf(e.find);
  while (p >= 0) { hits.push(p); p = text.indexOf(e.find, p + 1); }
  if (hits.length === 0) throw new Error(`NOT FOUND: "${e.find.slice(0, 80)}"`);
  let chosen;
  if (e.all) chosen = hits;
  else if (e.occurrence) {
    if (hits.length < e.occurrence) throw new Error(`occurrence ${e.occurrence} of ${hits.length}: "${e.find.slice(0, 60)}"`);
    chosen = [hits[e.occurrence - 1]];
  } else {
    if (hits.length > 1) throw new Error(`AMBIGUOUS (${hits.length}x): "${e.find.slice(0, 80)}"`);
    chosen = hits;
  }
  for (const h of chosen) edits.push({ start: idx[h], end: idx[h + e.find.length - 1] + 1, text: e.replace });
}
console.log(`validated ${edits.length} edit(s) against tab ${tabId}`);

// apply descending; after each insert, style the inserted range red in the same batch
const requests = [];
for (const e of edits.sort((a, b) => b.start - a.start)) {
  if (e.end > e.start) requests.push({ deleteContentRange: { range: { tabId, startIndex: e.start, endIndex: e.end } } });
  if (e.text) {
    requests.push({ insertText: { location: { tabId, index: e.start }, text: e.text } });
    const style = plan.unbold ? { foregroundColor: RED, bold: false } : { foregroundColor: RED };
    // plan.clearLink: strip any link the inserted text inherited from the preceding run
    const fields = ['foregroundColor', plan.unbold && 'bold', plan.clearLink && 'link'].filter(Boolean).join(',');
    requests.push({ updateTextStyle: { range: { tabId, startIndex: e.start, endIndex: e.start + e.text.length }, textStyle: style, fields } });
  }
}
await docs.documents.batchUpdate({ documentId: docId, requestBody: { requests } });
console.log(`applied ${requests.length} request(s)`);

// verify: every replacement present
tab = await getTab();
const after = flatten(tab).text;
let ok = 0;
for (const e of plan.replace || []) if (!e.replace || after.includes(e.replace)) ok++;
console.log(ok === (plan.replace || []).length ? 'verified: every change present' : 'WARNING: some replacements missing');
