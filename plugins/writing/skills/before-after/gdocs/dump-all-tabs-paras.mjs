// dump-all-tabs-paras.mjs <docId> <outdir> — one fetch; per tab writes <outdir>/<tabId>.json (paragraph list with style, bullet, red/bold flags) and <tabId>.txt (flat text).
import { docsClient } from './_auth.mjs';
import fs from 'fs'; import path from 'path'; import os from 'os';
const docs = docsClient();
const [docId, outdir] = process.argv.slice(2);
const { data } = await docs.documents.get({ documentId: docId, includeTabsContent: true });
const flat = []; const walk = (t, depth) => { flat.push([t, depth]); (t.childTabs || []).forEach(c => walk(c, depth + 1)); };
(data.tabs || []).forEach(t => walk(t, 0));
const isRed = (ts) => { const c = ts?.foregroundColor?.color?.rgbColor; return !!c && (c.red || 0) > 0.6 && (c.green || 0) < 0.4 && (c.blue || 0) < 0.4; };
const index = [];
for (const [tab, depth] of flat) {
  const id = tab.tabProperties.tabId, title = tab.tabProperties.title;
  const paras = []; let text = '';
  const walkEls = (elements, inTable) => {
    for (const el of elements || []) {
      if (el.paragraph) {
        const p = el.paragraph; let t = '', red = 0, tot = 0, boldPrefix = '';
        for (const pe of p.elements || []) { const c = pe.textRun?.content || ''; if (pe.textRun?.textStyle?.bold && boldPrefix.length === t.length) boldPrefix += c; t += c; tot += c.length; if (isRed(pe.textRun?.textStyle)) red += c.length; }
        text += t; const s = t.replace(/\n$/, '');
        if (s.trim()) paras.push({ text: s, style: p.paragraphStyle?.namedStyleType || 'NORMAL_TEXT', bullet: !!p.bullet, table: !!inTable, red: tot ? +(red / tot).toFixed(2) : 0, boldPrefix: boldPrefix.replace(/\n$/, '') });
      } else if (el.table) for (const row of el.table.tableRows || []) for (const cell of row.tableCells || []) walkEls(cell.content, true);
    }
  };
  walkEls(tab.documentTab?.body?.content, false);
  fs.writeFileSync(path.join(outdir, id + '.json'), JSON.stringify({ id, title, depth, paras }, null, 1));
  fs.writeFileSync(path.join(outdir, id + '.txt'), text);
  index.push({ id, title, depth, paras: paras.length, chars: text.length, redShare: +(paras.reduce((a, p) => a + p.red * p.text.length, 0) / Math.max(1, text.length)).toFixed(2) });
}
fs.writeFileSync(path.join(outdir, 'index.json'), JSON.stringify(index, null, 1));
for (const i of index) console.log('  '.repeat(i.depth) + `${i.title} [${i.id}] paras=${i.paras} chars=${i.chars} red=${i.redShare}`);
