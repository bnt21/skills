// insert-red-paras.mjs <plan.json> — insert new NORMAL_TEXT paragraphs, styled RED, immediately before an anchor
// paragraph in one tab. Plan: {docId, tabId, inserts:[{anchor:"<paragraph prefix>", text:"<one paragraph>"}]}.
// Every anchor must match exactly one paragraph (by prefix) or the run aborts before writing. Inserts are applied
// bottom-up so earlier indices stay valid. Used by scripts/apply_decisions.py for kind=insert_before items.
import { docsClient } from './_auth.mjs';
import fs from 'fs'; import path from 'path'; import os from 'os';
const docs = docsClient();
const plan = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const { docId, tabId, inserts } = plan;
const RED = { color: { rgbColor: plan.color || { red: 1, green: 0, blue: 0 } } };   // plan.color overrides red (e.g. blue for a second review pass)

const { data } = await docs.documents.get({ documentId: docId, includeTabsContent: true });
const flat = []; const walk = (t) => { flat.push(t); (t.childTabs || []).forEach(walk); };
(data.tabs || []).forEach(walk);
const tab = flat.find((t) => t.tabProperties.tabId === tabId);
if (!tab) throw new Error('tab not found: ' + tabId);
const paras = tab.documentTab.body.content.filter((el) => el.paragraph).map((el) => ({
  start: el.startIndex, text: (el.paragraph.elements || []).map((e) => e.textRun?.content || '').join('').replace(/\n$/, ''),
}));
const targets = inserts.map((ins) => {
  const hits = paras.filter((p) => p.text.startsWith(ins.anchor));
  if (hits.length !== 1) throw new Error(`anchor matched ${hits.length} paragraphs: ${ins.anchor.slice(0, 60)}`);
  return { start: hits[0].start, text: ins.text.replace(/\n+$/, '') + '\n' };
});
// group by anchor so several inserts before the same line keep their given order; apply bottom-up
const byStart = new Map();
for (const t of targets) { if (!byStart.has(t.start)) byStart.set(t.start, []); byStart.get(t.start).push(t.text); }
const reqs = [];
for (const start of [...byStart.keys()].sort((a, b) => b - a)) {
  const text = byStart.get(start).join('');
  reqs.push({ insertText: { location: { tabId, index: start }, text } });
  const range = { tabId, startIndex: start, endIndex: start + text.length };
  reqs.push({ updateParagraphStyle: { range, paragraphStyle: { namedStyleType: 'NORMAL_TEXT' }, fields: 'namedStyleType' } });
  reqs.push({ deleteParagraphBullets: { range } });
  reqs.push({ updateTextStyle: { range: { tabId, startIndex: start, endIndex: start + text.length - 1 }, textStyle: { foregroundColor: RED, bold: false }, fields: 'foregroundColor,bold' } });
}
await docs.documents.batchUpdate({ documentId: docId, requestBody: { requests: reqs } });
console.log(`inserted ${targets.length} paragraph(s) before ${byStart.size} anchor(s) in ${tabId}`);
