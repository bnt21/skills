---
name: before-after
description: Proposes copy edits line by line on a page where one reviewer approves, rejects, or rewrites each, then applies them. Use for a before/after or to approve each change. Not for shared comment threads.
---

# Before/after copy review

Proposed copy edits go on one review page instead of straight into the text. Each edit is anchored to the exact current line, shown next to it with the reason, and the reviewer approves it, rejects it, or types their own version. Only then are the approved lines applied. The source can be pasted text, an attached or local file (.txt, .md, .docx, .html, .pdf), or, where the setup allows, a web page or a Google Doc.

The page is a single HTML file that opens straight from disk. It needs no server and no internet connection.

## Where things go

- **Run the scripts by their full path, with the user's project as the working folder.** The scripts live in this skill's `scripts/` folder; do not change into it. Project house rules are found from the working folder. If the working folder cannot be the project, add `--project <folder>` to the first command; the workspace remembers it for the later steps.
- **One workspace folder per review, and everything goes inside it.** Name it for the job (`pricing-review/`). In Claude Code it sits in the user's project unless they name another place. The pasted text, the edit spec, any rules file, the decisions, the page, and the revised copy all live in that folder. Write nothing else into the user's project: no loose `spec.json`, no `source.txt`, no scratch folder.
- **Pasted text is saved inside the workspace** as `<workspace>/source.md` (or `source.txt` when it has no Markdown). It is the review's source of record, and the revised copy is built from it.

## Workflow

`S` below stands for the full path of this skill's `scripts/` folder, and `W` for the workspace folder.

- [ ] 1. Load the house rules, if any (see House rules below).
- [ ] 2. Make the workspace: `python3 S/new_workspace.py W --source <file> --title "<page title>"`. For pasted text, save it as `W/source.md` first and pass that path. The script reads the source and checks every setting before it creates anything, then copies the exact current text into `W/dumps/` and writes `W/BRIEF.md`. If this source already has a workspace, reuse it: the same command re-reads the source and keeps everything else.
- [ ] 3. Read `W/dumps/page.txt` (the current copy, one paragraph per line) and `W/BRIEF.md` (the guideline files to read first, and the rules for an edit).
- [ ] 4. Write the edit spec as `W/spec.json` (see The edit spec). Follow every rule under Rules for a proposed edit.
- [ ] 5. Turn it into review items: `python3 S/make_items.py W`. If any item fails, nothing is written: fix the spec and run it again. For each `review:` line, fix the edit or keep it with a reason written into its `why`.
- [ ] 6. Build the page: `python3 S/build_site.py W`. It validates the items again and refuses to build on any error. The last line must start with `check: ok`, the item count must match the spec, and any `note:` about pages not shown must be dealt with.
- [ ] 7. Hand the reviewer the page file (`W/review-review.html`) with these instructions: open it in a browser, hover a marked passage, choose Approve or Reject, and after a Reject either type your own version or type feedback for another try. When done, click **Export decisions**, then attach the downloaded file or paste the copied text into the chat.
- [ ] 8. When the decisions come back, save them as `W/decisions-review.json` and preview: `python3 S/apply_decisions.py W`. The preview runs every check the real run does. Show the reviewer the list of changes. On their go-ahead, run it again with `--go`.
- [ ] 9. Hand back the revised copy and the change list from `W/revised/`: `page.md` for a Markdown source or `page.txt` for anything else, plus `changes.md` (each change, to carry over by hand). Say plainly that the original was not edited.
- [ ] 10. If any rejected item carries feedback, run a second round (see Feedback and second tries).

`review` is the default name of a set of pages. A second, separate pass over the same source gets its own set: `--set <name>` on `new_workspace.py`, then the set name after `W` in step 6 and `--set <name>` in step 8.

## If the scripts cannot run

Do the same job in the chat, and say that it was done by hand.

1. Number each proposed edit. For each one show the current line quoted exactly, the proposed line, and the reason. Show the unchanged lines around it when the edit sits inside a section.
2. Ask the reviewer to answer by number: approve, reject, their own version, or feedback.
3. Return the full revised copy and a list of the changes made. Apply nothing that was not approved, and leave every other line exactly as it was.

The rules below apply the same way. Without the validator, count words and characters yourself.

## The edit spec

One JSON file, `W/spec.json`, with one or more pages. The full format is at the top of `scripts/make_items.py`.

```json
{"pages": [{"slug": "pricing", "tab": "page", "title": "Pricing page",
  "edits": [
    {"kind": "replace", "anchor": "H2: Pick the plan that is right for you",
     "new": "H2: Pick a plan", "why": "Headline rule: 10 words or fewer, lead with the action."},
    {"kind": "swap", "anchor": "Body: Our platform", "old": "utilize", "new": "use",
     "why": "Word list: use, not utilize."},
    {"kind": "remove", "anchor": "Card 4:", "why": "Repeats card 2 word for word."},
    {"kind": "insert", "anchor": "CTA (primary): Start free", "new": "Body: No card needed.",
     "why": "Reviewer comment: say the trial needs no card."},
    {"kind": "move", "anchor": "## FAQ", "above": "## Plans",
     "why": "Page-level comment: \"Answer the common questions before the plan table.\""},
    {"kind": "meta", "anchor": "H1: Simple pricing", "title": "Pricing for Teams of Any Size",
     "desc": "Three plans, one price per seat, no setup fee. Compare what each plan includes."}
  ]}]}
```

- `anchor` is the start of a line copied from `dumps/page.txt`. It must match exactly one line.
- `replace` gives the whole new line. `swap` changes one fragment inside the line. `remove` strikes the line.
- `insert` adds the new line above the anchor line.
- `move` takes the anchor line out and puts it above the line that starts with `above`. It is one item, so the reviewer approves or rejects the whole move. Add `new` to reword the line as it moves.
- `meta` adds a search title and description above the anchor line.
- `tab` is `page` for a file, a web page, or pasted text. A Google Doc has one id per tab, listed in `dumps/index.json`.
- Optional per page: `notes` (problems that do not fit a one-line edit), `kws` with `kws_headers` and `kws_source` (an evidence table, see Evidence tables), and `plan` (to-dos with no copy, such as a fact someone must confirm).

A section is moved or added one line at a time, in reading order: one `move` (or `insert`) for the heading and one for each line under it, all above the same line.

To put a line after the last line of the page (a closing call to action, a section moved to the end), use `"after_last": true` in place of `anchor` on an `insert`, or in place of `above` on a `move`:

```json
{"kind": "insert", "after_last": true, "new": "CTA (secondary): Compare all plans", "why": "Reviewer comment: close with a next step."}
```

A line takes one change. Two edits that change the same line (a `move` and a `remove`, two `swap`s) are refused: to reword a line as it moves, give the `move` a `new`; fold two swaps into one `replace`.

## Rules for a proposed edit

The validator checks what it can count. The rest is judgment, and each rule here exists because skipping it once cost a review round.

**Anchor on the exact current line.** Copy the line from `dumps/page.txt`, character for character. Never retype it from memory: a curly quote or a double space is enough to miss. The line must be unique on the page and never spans a line break.

**One paragraph per edit.** A change that cannot be shown as one paragraph goes in the page's `notes`.

**Never add what the source does not say.** A proposed line adds no fact, number, credential, or claim that is not in the copy or the guidelines. Tightening words is the job; inventing specifics is a different one.
- Current line: "Our team of experienced professionals handles your books."
- Wrong: "Our experienced accountants handle your books." Nothing in the source says they are accountants.
- Right: "Experienced professionals handle your books." If the page needs the credential, ask for it in `notes`.

**Keep the label.** Where the copy labels its lines ("H2:", "Sub:", "CTA (primary):"), the label stays on both sides. The replacement for "H2: Old heading" is "H2: New heading".

**The reviewer sees the whole section, so write edits that read in place.** The page shows every line of a section on both sides, unchanged lines included, with only the changed words marked. A bullet that opens with a bold label sentence keeps one in its replacement. Dropping the label is a structural change and must be proposed as one.
- Current line: "Fast setup. Connect your store in five minutes."
- Weak proposal: "Connect in five minutes." The reviewer cannot tell whether "Fast setup." is being cut on purpose.
- Clear proposal: "Fast setup. Connect in five minutes."

**Proposed copy is never longer than the line it replaces.** A proposal may run up to 10% longer only when it adds a fact a reviewer asked for. A new line matches the length of the lines beside it. Default ceilings: a page's main headline (H1) 6 words, an H2 about 10, a card or bullet about 25, a body paragraph about 30, a What/How/When line about 20. A comment that asks for more meaning is answered with sharper nouns, not more clauses.
- A 48-word paragraph that comes back as 151 words will be rejected however good the sentences are.
- A main headline states the outcome the reader gets. It never restates the service: "H1: Bookkeeping services for small businesses and freelancers" becomes "H1: Books closed by the fifth", when the fifth is a promise the copy already makes.

**Every reason names its rule or its evidence.** The `why` is one sentence: the guideline ("Word list: sign up, not signup") or the data point ("Keyword table: 1,300 searches a month, no home on the page"). A reason like "reads better" gives the reviewer nothing to check.

**Say which comment an edit answers, and where that comment sits.** A comment on the whole page ("focus on outcomes, not features") can fairly cover lines nobody marked, the headline included. Open that `why` with "Page-level comment:" and quote it, so the reviewer can tell a page-wide ask from a note on that one line. Without it, the first question back is "why did you touch the headline at all?"

**An edit that answers a comment must do what the comment asks.** Before writing the `why`, restate the request in one line and hold the proposal against it: would the person who wrote the comment see their request met? Replacing the words the comment was attached to is a different thing.
- Comment on "H2: Our onboarding process": "Focus on what the customer has when it is done."
- Misses: "H2: How does onboarding work?" New words, same subject.
- Answers it: "H2: Live in a week, with your data moved for you", when the copy already states both.

**Fewer, surer edits.** Aim for 4 to 10 per page unless the page is very long. A heading that repeats across pages is not a defect, and no line is reworded for variety alone. Propose a page-specific line only when it adds a term, a name, or an action that page needs.

**Structural changes are drafted as real copy.** New sections, moved lines, renamed or deleted sections all go on the page as edits to approve or reject, never as a to-do list of moves. Use `insert` for each new line, `move` for each line that changes place, and `replace` to rename a heading, each with its own `why`. Keep `plan` for to-dos that have no copy.
- Wrong: a checklist item "Move the FAQ above the plans."
- Right: a `move` for the FAQ heading and for each question, so the reviewer reads the section where it would sit and sees it struck where it sits now.

**Search title and description.** A title is 60 characters or fewer and carries no site-name suffix ("| Acme"). A description is 155 or fewer; aim near 145. The validator recounts both.

**Leave these alone:** labels, bracketed editor notes ("[image here]"), links, and the page's first title line. Section headings change only as part of a structural proposal.

**Evidence is never invented.** When edits rest on numbers (search data, analytics, survey results), the numbers go in the page's evidence table and the `why` cites them. A number that was not supplied or looked up is left blank.

## The review page

- Tabs along the top, one per page of the review, each with a count of decided and total items.
- Per section: Before and After columns, the reasons under them, and controls that appear when the pointer is over a marked passage. After a Reject, a box takes the reviewer's own version, or feedback asking for another try.
- A moved line shows marked at its new place, where its controls are, and struck at its old place.
- Decisions are kept in that browser. **Export decisions** downloads `decisions-review.json` and copies the same text to the clipboard. If the clipboard is blocked, the page shows the text to copy.
- The page is a private working file. Hand it to the reviewer; never publish or deploy it.
- Until decisions are applied, the page is the only place edits live. Do not also change the original.

The file `review.json` in the workspace holds the page's options for each set: `title`, `intro` (a line under the title), and `order` (which pages show and their tab labels, `[["slug", "Tab label"], ...]`). `make_items.py` adds each new page to `order`. An items file that is not in `order` is not shown, and the build prints a `note:` naming it: add it, or delete it if it is left over from an earlier spec. A page with nothing to decide drops off the tabs unless the set has `"keep_empty_pages": true`.

When the analysis behind the edits needs explaining (method, sources, a map of which term goes on which page), add a free-form tab: a JSON file in the items folder with `slug`, `title`, and an `html` field, listed in `order`. It shows as written and has nothing to decide.

### Evidence tables

A page's `kws` rows render as a table above its edits. `kws_headers` names the columns and `kws_source` is the caption that says where the numbers came from and when. The default columns suit search data (term, searches per month, difficulty, traffic potential, role on this page); set your own for other evidence. Blank cells are fine.

## Applying decisions

- Approved items use the proposed line. "Your version" items use the reviewer's text; a label or Markdown marker the reviewer left off ("H2:", "- ") is put back. Rejected and undecided items are left as they are.
- When the reviewer answers in the chat instead of on the page, write `W/decisions-review.json` yourself, one entry per item id: `{"decisions": {"pricing-1": {"status": "approved"}, "pricing-2": {"status": "modified", "text": "their version"}, "pricing-3": {"status": "rejected", "feedback": "their note"}}}`.
- Always run the preview first and show its list. It runs the same checks as the real run; if it prints `CANNOT APPLY`, nothing can be written until the named edits are fixed. Write only after the reviewer says go.
- When lines were proposed to move together and only some of the moves are approved, the preview prints a `note:` naming the lines left in place. A heading may arrive without its lines. Show the reviewer that note and ask before writing.
- For a Markdown or text source, the revised copy is the source itself with only the approved lines changed. Every other character stays as it was: blank lines, list spacing, wrapped lines, line endings. For a .docx, .pdf, or .html source, the revised copy is the page's text, one paragraph per block.
- The original file, page, or message is never edited. The reviewer carries the changes over using `revised/changes.md`, or replaces their text with the revised copy.
- If the workspace is gone when the decisions arrive (a new session), rebuild it from the same source and spec, then apply. The exported file also lists every item's current and proposed line, so the changes can be applied by hand from it.

## Feedback and second tries

When decisions come back, run `python3 S/feedback.py W/decisions-review.json` before anything else. It lists every rejected item whose reviewer typed feedback, and skips items a later try has already replaced.

- Write a new proposal that answers the feedback. Its `why` quotes the feedback.
- Give it a new id by adding `"id": "<old id>-v2"` to that edit in the spec (`-v3` on a third try). A reused id would inherit the old Reject stored in the reviewer's browser.
- Keep every other edit in its place in the spec so its id, and the decision attached to it, stays the same. Add new edits at the end of a page's list.
- Rebuild, hand over the new page, and say which items were retried.
- Before a later round on the same source, write what the reviewer approved, rejected, and rewrote into `W/items/CALIBRATION.md`. The brief sends the next round's author there first, so a rejected pattern is not proposed twice.

## Optional extras

These need more than an uploaded skill has. Each has a fallback, and the core workflow never depends on them.

**Local server (Claude Code, or any computer with Python).** `python3 S/serve_review.py W 8199` serves the page at `http://127.0.0.1:8199/review-review.html` and saves every click to `W/decisions-review.json`, so step 8 needs no export. The page detects the server by itself. The server answers on this computer only, serves only the review pages and their decisions (never the copy or the spec), and refuses requests that come from other websites. Check that the port is free first, and stop the server when the review is done. Fallback: open the file and export.

**Web page as the source (needs network access).** `--source https://...` reads the page's text. If it reports very little text, the page builds its text in the browser: ask for the page saved as HTML, or its text pasted. Fallback with no network: the same.

**PDF as the source** needs the `pdftotext` program. Fallback: paste the PDF's text.

**Google Docs (Claude Code, with a one-time setup).** Reads a doc tab by tab and writes approved lines back into the doc in red. Setup, use, and its rules are in [google-docs.md](google-docs.md). Fallback: paste the doc's text or export it as .docx, and carry the approved changes over by hand.

## House rules

A writer, team, or client can layer their own rules over this skill. Look for them in this order, and let the more specific one win on any conflict:

1. What the user says in this conversation.
2. Project rules: `.claude/house-rules/before-after.md` in the current project. In the Claude apps, a project file or attachment that gives writing rules or a style guide.
3. Personal rules: `~/.claude/house-rules/before-after.md`.

House rules are plain prose. They are the guidelines the edits are judged against (voice, word lists, length limits), and they can also change how this skill behaves. Every proposed edit names the rule it follows, so a rule that is not written down will not be applied. For the checks the scripts run, turn house rules into settings:

| House rule | Setting |
|---|---|
| Our style guide lives in these files | `"guidelines_files": ["style-guide.md"]` |
| Never end a title with our site name | `"site_names": ["Acme"]` |
| Our docs also label lines "Tagline:" | `"label_prefixes": ["Tagline"]` |
| Main headlines can run to 8 words | `"word_ceilings": {"H1": 8}` |
| A longer proposal should fail, not warn | `"length_check": "error"` (or `"off"`) |
| Proposals may run 20% longer | `"length_allowance": 0.2` |
| Search titles up to 70 characters | `"meta_title_max": 70` |
| Use our brand colors and font on the page | `"theme_css": "our-theme.css"` |
| The assistant is called Robin here | `"assistant_name": "Robin"` |

For rules given in the conversation or in an attachment, write the settings to `W/rules.json` and pass it once with `--rules W/rules.json` on `new_workspace.py`; they are stored with that review. The scripts also read the same keys from `before-after.json` in either house-rules folder, for teams that want them applied without being restated. Every key is listed at the top of `scripts/settings.py`. A setting with a wrong value, an unknown key, or a named file that does not exist stops the run with one line that names the key and the file.

A theme file is plain CSS added after the page's own styles. Redefine the variables on `:root` (colors, `--font`, `--radius`) to restyle the page. A theme that loads a web font makes the page need a connection; the build prints a note when it does.

With no house rules, use the defaults and carry on without comment.

## Files

- `scripts/new_workspace.py` makes the workspace and reads the source. `scripts/ingest.py` does the reading.
- `scripts/make_items.py` turns the spec into items and validates them with `scripts/validate_items.py`.
- `scripts/build_site.py` validates again, builds the page, and checks it.
- `scripts/apply_decisions.py` applies decisions. `scripts/feedback.py` lists feedback to retry.
- `scripts/serve_review.py` is the optional local server. `scripts/settings.py` holds the defaults house rules can change.
- [brief-template.md](brief-template.md) is copied into each workspace as `BRIEF.md`.
- [google-docs.md](google-docs.md) and `gdocs/` are the optional Google Docs extra.

Exit codes: 0 is success. 1 means a check failed and nothing was written (an item did not validate, the page was not built, the decisions cannot be applied). 2 means the script could not run as asked, with the reason in one plain line.
