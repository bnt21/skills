---
name: ai-tells
description: Finds and removes the patterns that make writing read as AI-generated, using a scanner script plus a second read for the patterns no word list catches. Use when asked to check a draft for AI tells, make copy sound less like AI, humanize or de-slop text, or before publishing any AI-assisted post, email, article, or page copy.
---

# AI tells

Two passes over a draft. Pass 1 is a script that flags known words and sentence shapes. Pass 2 is a slow reread for the patterns a script cannot see. Each pass misses what the other catches, so both run every time, on any length of text.

## Workflow

- [ ] 1. Load the house rules, if any (see House rules below).
- [ ] 2. Get the draft into a file. Save pasted text to a temporary file first.
- [ ] 3. Pass 1: run `python3 scripts/scan.py <file>` from this skill's folder, adding any flags the house rules call for. If scripts cannot run here, walk [patterns.md](patterns.md) by hand and say that pass 1 was done by hand.
- [ ] 4. For each flag, fix the line or keep it with a specific reason ("landscape" is a literal landscape). A review-word flag asks a question; it is not an order.
- [ ] 5. Rerun the scan on the edited text until it exits clean or only justified flags remain.
- [ ] 6. Pass 2: reread every line against [patterns.md](patterns.md), looking for the patterns the script cannot match: the fake-profound reframe, the importance windup, invented scenes, balanced-benefit headlines, mic-drop endings, swapped synonyms. Read all headings together as a set and reword any two neighbors that repeat a distinctive word.
- [ ] 7. If pass 2 changed anything, run pass 1 again.
- [ ] 8. Deliver the result (see Output).

## Two modes

- **Check** ("check this," "scan this," "does this sound like AI?"): report the flags and a suggested rewrite for each. Do not change the draft.
- **Fix** ("fix this," "make it sound human," "clean this up"): return the revised draft plus the change list.

When the request does not say which, check first and offer the fixes.

## Editing rules

- Change only the lines that carry a pattern. The writer's voice, order, and structure stay.
- Never add a fact, a number, or a claim. Never change a quotation; flag it and leave it.
- Never make a line longer to remove a pattern. The fix is nearly always fewer words.
- Do not over-correct: see the last section of [patterns.md](patterns.md).
- Say "clean" only after the scan has run on the exact text being delivered. Any later edit, however small, needs a new run.

## Output

For a fix:

```
[the revised draft]

Changes
- Line 3, rhetorical flip: "This isn't a tool. It's a movement." -> "The tool changes how the team reviews copy."
- Line 9, review word "robust": -> "tested on 400 pages"
Kept
- Line 12, "landscape": literal (a photo of one)
Scan: clean on the final text.
```

For a check, list each flag with its line, the pattern's name, and a suggested rewrite.

## House rules

A writer, team, or client can layer their own rules over this skill. Look for them in this order, and let the more specific one win on any conflict:

1. What the user says in this conversation.
2. Project rules: `.claude/house-rules/ai-tells.md` in the current project. In the Claude apps, a project file or attachment that gives writing rules or a style guide.
3. Personal rules: `~/.claude/house-rules/ai-tells.md`.

House rules are plain prose. They can name phrases to leave alone (product names, UI labels), add words to flag, set US spelling, allow em dashes, or add whole new patterns. Apply them in both passes. For pass 1, turn them into scanner flags:

| House rule | Flag |
|---|---|
| Leave a phrase alone | `--allow "Enhanced Mode"` (repeatable) |
| Also flag a word | `--review-word synergy` (repeatable) |
| US spelling only | `--us-spelling` |
| Em dashes are fine | `--allow-em-dash` |

The scanner also reads the same settings from `ai-tells.json` in either house-rules folder, for teams that want them applied without being restated; the keys are listed at the top of `scripts/scan.py`.

With no house rules, use the defaults and carry on without comment.
