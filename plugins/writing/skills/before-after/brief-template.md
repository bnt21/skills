# Brief: propose before/after edits for one page

This file was copied into the workspace by `new_workspace.py`, which filled in the guideline files below. It is the checklist for whoever writes the edits, whether that is the main session or a helper working on one page.

Task: read ONE page's current copy and propose the edits that bring it in line with the guidelines. The output is an edit spec that `make_items.py` turns into review items. Nothing is changed in the original; a person approves or rejects each item on the review page.

## Read first, in this order

1. Every guideline file below, in the order listed. Read each in full, unless an earlier file gives a reading order (sections or line ranges) for a later one. Each reason you write names a rule from one of them.
{{GUIDELINES_LIST}}
2. `items/CALIBRATION.md` in this folder, when it exists: what the reviewer approved, rejected, and rewrote in earlier rounds. Match the approved register. Do not repeat a rejected pattern.
3. The current copy: `dumps/<tab>.txt` (the exact text, one paragraph per line) and `dumps/<tab>.json` (the same paragraphs with their style: heading level, bullet, table cell). For a file, web page, or pasted text the tab is `page`. For a Google Doc, `dumps/index.json` lists the tab ids, and a paragraph with `red` above 0 is already a proposed edit sitting in the doc: treat it as current copy like any other.

Fewer, surer items beat many: 4 to 10 per page unless the page is very long.

## Rules for every edit

- The anchor is the start of a line copied from `dumps/<tab>.txt`, character for character (curly quotes, double spaces, final periods). It must match exactly one line. Never retype it from memory.
- One paragraph per edit. A change that cannot be shown as one paragraph goes in the page's `notes`. A new or moved section is one `insert` or `move` per line, in reading order.
- The new line is the full replacement, plain text, no markup. `make_items.py` marks the changed words.
- A proposed line is never longer than the line it replaces. A new line matches the length of the lines around it.
- A proposed line never adds a fact, a number, a credential, or a claim the source does not make. "Experienced professionals" cannot become "experienced accountants" unless the copy or the guidelines say they are accountants. When a line needs a fact you do not have, put the question in the page's `notes`.
- Every `why` is one sentence that names the rule or the data point behind the edit ("Word list: sign up, not signup"). If the edit answers a reviewer's comment, say which one, and check that the new line does what the comment asked.
- Keep the label where the copy uses one: the replacement for "H2: Old heading" is "H2: New heading".
- Leave these alone: labels ("H1:", "Sub:", "CTA (primary):"), bracketed editor notes ("[image here]"), links, and the page's first title line. Change a section heading only as part of a structural proposal (a renamed, moved, or new section), and draft it as real copy.
- Never propose a rewording whose only reason is variety.

## Output

Write the spec as `{{WORKSPACE}}/spec.json` (the full format is at the top of `{{SCRIPTS}}/make_items.py`). Keep every working file inside this folder; write nothing else into the user's project.

```json
{"pages": [{"slug": "pricing", "tab": "page", "title": "Pricing page",
  "edits": [
    {"kind": "replace", "anchor": "H2: Pick the plan that is right for you", "new": "H2: Pick a plan", "why": "Headline rule: 10 words or fewer, lead with the action."},
    {"kind": "swap", "anchor": "Body: Our platform", "old": "utilize", "new": "use", "why": "Word list: use, not utilize."},
    {"kind": "remove", "anchor": "Card 4:", "why": "Repeats card 2 word for word."},
    {"kind": "insert", "anchor": "CTA (primary): Start free", "new": "Body: No card needed.", "why": "Reviewer comment: say the trial needs no card."},
    {"kind": "move", "anchor": "Card 3:", "above": "Card 1:", "why": "Reviewer comment: lead with the free plan."}
  ]}]}
```

`insert` adds a new line above the anchor line. `move` takes the anchor line out and puts it above the line that starts with `above`; it is one item, so the reviewer approves the whole move. To put a line after the last line of the page, use `"after_last": true` in place of `anchor` (insert) or `above` (move). A line takes one change: never a move and a remove, or two swaps, on the same line.

Then run `python3 {{SCRIPTS}}/make_items.py {{WORKSPACE}}` and fix every error until each file prints OK. Nothing is written while any item fails. Read each `review:` line and either fix the edit or keep it with a reason. Report the item count and any copy problem you saw but could not express as a one-paragraph edit (put those in the page's `notes`).
