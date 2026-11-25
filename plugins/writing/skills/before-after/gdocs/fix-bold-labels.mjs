// fix-bold-labels.mjs <spec.json> — for each {text,label} in items: find text once in the tab, unbold the whole
// range, then (if label) bold only the first sentence (through the first ". "). Convention: full sentences never bold.
import { docsClient } from './_auth.mjs';
import fs from 'fs'; import path from 'path'; import os from 'os';
const docs = docsClient();
const spec = JSON.parse(fs.readFileSync(process.argv[2]));
const { docId, tabId } = spec;
const { data } = await docs.documents.get({ documentId: docId, includeTabsContent: true });
const flat = []; const walk = (t) => { flat.push(t); (t.childTabs || []).forEach(walk); }; (data.tabs || []).forEach(walk);
const tab = flat.find((t) => t.tabProperties.tabId === tabId); if (!tab) throw new Error('tab not found');
let text = ''; const idx = [];
const walkEls = (els) => { for (const el of els || []) { if (el.paragraph) { for (const pe of el.paragraph.elements || []) { const r = pe.textRun; if (!r || typeof r.content !== 'string') continue; for (let i = 0; i < r.content.length; i++) { text += r.content[i]; idx.push(pe.startIndex + i); } } } else if (el.table) for (const row of el.table.tableRows || []) for (const c of row.tableCells || []) walkEls(c.content); } };
walkEls(tab.documentTab.body.content);
const reqs = []; let n = 0;
for (const it of spec.items) {
  const p = text.indexOf(it.text); if (p < 0) { console.log('bold-fix: not found:', it.text.slice(0, 60)); continue; }
  if (text.indexOf(it.text, p + 1) >= 0) { console.log('bold-fix: ambiguous, skipped:', it.text.slice(0, 60)); continue; }
  const s = idx[p], e = idx[p + it.text.length - 1] + 1;
  reqs.push({ updateTextStyle: { range: { tabId, startIndex: s, endIndex: e }, textStyle: { bold: false }, fields: 'bold' } });
  if (it.label) { const dot = it.text.indexOf('. '); const L = dot > 0 ? dot + 1 : it.text.length;
    reqs.push({ updateTextStyle: { range: { tabId, startIndex: s, endIndex: s + L }, textStyle: { bold: true }, fields: 'bold' } }); }
  n++;
}
if (reqs.length) await docs.documents.batchUpdate({ documentId: docId, requestBody: { requests: reqs } });
console.log(`bold-fix: ${n} item(s) normalized`);
