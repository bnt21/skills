---
name: edit-from-feedback
description: Applies reviewer comments to a draft, document, Google Doc, or Word file with the smallest edits, marks every change, and lists what was done per comment. Use to apply comments or feedback.
---

# Edit from feedback

Takes a draft and its reviewers' comments and returns the revised draft with every change marked in red, plus a table that says what was done about each comment. The earlier version is kept beside the revision, the comments themselves are never answered or resolved, and nothing changes that a comment did not ask for.

## What comes in, what goes out

**In.** The draft and the comments, in any form: pasted text, a Word file with comments or tracked changes, a PDF, an exported comment list, comments typed into the chat, or a link to a Google Doc or other online document.

**When the document cannot be opened.** A request such as "apply the comments in this Google Doc" with a link is still this skill's job, even when nothing in the session can read the link. Do not guess at the contents and do not say the task is impossible. Say in one line that the link cannot be opened from here, ask for the document as a Word file or for the draft and the comments pasted in, and say what will come back: the review page, the marked text, and the clean copy described below. Do not promise that an exported file carries every comment. When it arrives, say how many comments were found in it.

**Out.** A short report in the chat and these files, where `name` is the draft's file name or a few words from its title:

| File | What it is |
|---|---|
| Review page (`name-round-1.html`) | One page that opens from disk in any browser. What the author has to decide, the comment table, the revised draft with changes in red, text to check in blue, removed text struck through, and the earlier version at the bottom. The draft is shown as typed, so Markdown marks such as `#` stay visible. |
| Marked text (`name-round-1-marked.txt`) | The same decisions, table, and marked draft as plain text, for chat, email, or anywhere color does not survive. |
| Clean copy (`name-round-1.txt`) | The revised draft with no marks, ready to paste. |
| Earlier version (`name-original.txt`) | The draft exactly as received. Only written when the draft arrived as pasted text; when it arrived as a file, that file is the earlier version and is never modified. |

In Claude Code, write the files beside the draft, or in the current folder when the draft was pasted. In the Claude apps, hand them back as files.

## Workflow

- [ ] 1. Load the house rules, if any (see House rules below).
- [ ] 2. Gather the draft and every comment (see Getting the comments). Keep the draft exactly as received as the earlier version.
- [ ] 3. Read every comment and every reply before changing a word (see Reading comments).
- [ ] 4. **Write the interpretation table into the chat, before any edit.** One row per comment: who said it, what it is attached to, what it asks for, and what you plan to do. Run `redline.py plan` to check it (see Running the scripts). Then write the table itself as message text, every row, under the heading "How each comment was read." The author cannot see what a script prints and cannot see your reasoning, so running the script does not count, and neither does thinking the table through or a one-sentence summary. `plan` also prints a plan code, and `build` will not run without it or with a revised draft older than the plan: do not write the draft, the comment list, and the revised draft in one go.
- [ ] 5. Group the comments by theme and find everywhere each theme touches the draft (see [method.md](method.md)).
- [ ] 6. Check any fact, source, or link a comment calls into question, before writing.
- [ ] 7. Only now write the revised draft, as plain text, with the smallest edits that answer the comments (see Editing rules). Wrap anything suggested or unverified in `{?...?}`.
- [ ] 8. Read the revised draft top to bottom for consistency and fix only what now contradicts a change made for a comment (see [method.md](method.md)).
- [ ] 9. Check the text added this round for AI-sounding prose (see The AI-tells pass).
- [ ] 10. Update each row with what happened, then run `redline.py build` with the plan code. Fix every problem it lists, read every "look again" line, and run it again until it says all checks passed. It writes no files until then.
- [ ] 11. Deliver the files and the report (see Output).

Steps 4 to 11 happen in one turn, with the table posted partway through: send the interpretation table as a message, then carry on with the work without waiting for a reply. Do not stop to ask permission for a comment that is clear. Comments that cannot be acted on without the author (two reviewers who disagree, a missing fact, a comment on a passage the author said to leave alone) become "needs your decision" rows while everything else goes ahead. Wait for approval of the table first only when the author asks to see the plan before any edits.

## Hard rules

1. **Never reply to, resolve, or edit a comment.** Comments are read to learn what must change. Answering reviewers is the author's job. If the author asks for replies to be posted, write the replies in the chat for the author to post.
2. **The earlier version stays untouched.** Every round keeps the version it started from, complete and unmarked, beside the revision.
3. **Every change is marked, and the marks come from a comparison of the two versions.** Never mark by memory, and never mark a whole line because part of it changed. Text carried over word for word stays plain, even when it moved.
4. **Change nothing that does not need changing.** Every edit traces to a comment or to a consequence of one. The build step refuses any change that is not tied to a row.
5. **Never invent a fact, a source, or a quote to satisfy a comment.** When a reviewer asks for a source and none can be confirmed, take whatever other route the comment offers ("cite it or drop it" gets the drop). When the comment offers none, say no source was found and leave the choice to the author.
6. **Do the work, then report.** The marks make every change reviewable, so judgment calls are made, shown, and explained in the table.

## Getting the comments

| The comments arrive as | Do this |
|---|---|
| A Word file (.docx) | Run `docx_comments.py file.docx --draft draft.txt --comments comments.json`. It writes the draft text and a comment list with threads kept together, resolved threads set aside, and each tracked change as a suggestion of its own. Add `--author "Name"` when the draft's author used tracked changes too, so their own edits are kept as part of the draft. Tell the author how many comments it found, so a missing one is noticed. |
| A PDF | Read the comments that are visible in it. Notes hidden inside PDF pop-ups may not be readable: if the comments seem thin, ask the author for them as text. |
| Pasted text, an exported list, or comments typed in the chat | Write them into `comments.json` by hand (see The comment list). |
| A Google Doc | With a Google Docs connector, see [google-docs.md](google-docs.md). Without one, ask for the doc as a Word file or for the draft and comments pasted in. |

Give each comment the reviewer's name, the words it is attached to, and the full thread. When a comment has no attached text ("the intro feels long"), leave the attached text blank and treat it as a comment on the whole draft.

## Running the scripts

Both scripts are in this skill's `scripts` folder. Run them by their full path, from wherever the working files are:

```
python3 <skill folder>/scripts/redline.py plan --comments comments.json --original draft.txt

python3 <skill folder>/scripts/redline.py build --plan CODE --original draft.txt --revised revised.txt \
    --comments comments.json --out name-round-1.html --text name-round-1-marked.txt --clean name-round-1.txt
```

`plan` ends with a plan code and a reminder to write the table in the chat. `build` needs that code (`--plan CODE`) and stops if the revised draft is older than the plan, so the order is always: table checked, table written in the chat, draft revised, build.

The working files (`draft.txt`, `revised.txt`, `comments.json`) go in the system's temporary folder, never in the skill's folder. Keep them until the author has approved the round, because approving changes means running the build again. Then delete them.

`build` lists problems and writes nothing until every check passes, so a failed round never leaves files that look finished. It also prints "look again" lines: these do not block, but each one names something worth a second look, such as text a comment was attached to that is still in the draft.

Both scripts stop with a one-line message when an input is wrong: a file that is empty or not saved as UTF-8, a comment list with a missing field (the message names the comment and the field), or a draft over about four million characters, which has to be split into sections.

## The comment list

`comments.json` holds one entry per comment, in the format written out at the top of `scripts/redline.py`. A typical entry:

```json
{
  "id": "2",
  "reviewer": "Dana (legal)",
  "anchor": "fully audited and bank-approved",
  "comment": "The audit covered the payments module only. Cut bank-approved.",
  "replies": [],
  "theme": "Unsupported claim",
  "reading": "Narrow the audit claim to the payments module and remove bank-approved, everywhere",
  "status": "changed",
  "result": "Audit claim narrowed to the payments module. Bank-approved is cut.",
  "changes": ["Its payments module has been audited"],
  "gone": ["fully audited", "bank-approved"]
}
```

- **For the plan (step 4):** `id`, `reviewer`, `anchor`, `comment`, `replies`, `theme`, `reading`, and `status` set to the outcome you expect. Correct `status` in step 10 if it turned out differently.
- **For the build (step 10):** add `result` to every row, and to changed rows the wording that ties them to the draft.
- `changes` lists new wording, copied from the revised draft. A row is tied to a change when one of its phrases overlaps that change, so copy enough words to point at one place.
- New wording has to sit on, or right beside, the words the comment is attached to. The build fails on a word added anywhere else under a comment's name, even in the same sentence: a comment on "fully audited" does not cover turning "your data" into "your payment data" three words later. If a comment-driven change truly forces an edit elsewhere, list it under `other_changes` with a `because` that says what it would otherwise contradict. If there is no such reason, undo it.
- `removed` lists old wording that was cut, copied from the original. Every cut has to be listed here by the comment that asked for it, or the build fails: a cut does not ride along because it sits next to a change. The same goes for a swap that takes out far more than it puts in. The one exception is a word or two (up to four, with no link and no sentence end) dropped from the middle of wording listed under `changes`.
- A link that is in the original and not in the revision fails the build unless a row lists the cut wording, link included, under `removed`.
- `gone` lists a claim that must not appear anywhere in the revised draft any more. The build fails if it still does. Use it whenever a comment removes a claim.
- `literal` holds replacement text a reviewer quoted. The build fails unless it is in the draft word for word.
- `check` lists text marked `{?...?}` that the row is about.
- `conflicts_with` lists the ids of comments that ask for the opposite. `settled_by` says who or what decided.
- `protect`, at the top of the file, lists passages the author said to leave alone.
- `other_changes`, at the top of the file, lists edits that follow from a comment but sit elsewhere in the draft, each with `because` and the comment ids it follows `from`.

## Reading comments

Read all of them first. A fix made for comment 2 is often undone or made unnecessary by comment 9, and reviewers comment once on the most visible case of a problem and expect the rest to be found.

- **Read the whole thread.** The first comment is often a question or a guess, and the instruction arrives three replies later. *"Can we add a customer quote?" / "No approved quotes yet, skip it." / "Fine."* The thread asks for nothing. Act on where the thread ends, not where it starts.
- **When the author has answered in the thread, the author's last word governs.** A reviewer writes *"Remove this or cite it."* and the author replies *"Agreed, I'll find the benchmark."* The author has chosen to cite, so the claim stays. Do not remove it. Mark it `{?...?}` as waiting for the citation, make the row "needs your decision," and say in the result what is still owed: "You said you would find the benchmark. The claim is kept and marked until the source is in."
- **Say what the comment asks for, in one line, before planning the edit.** Then check the planned edit against that line. A comment attached to a heading that says "focus on what the customer gets" is not answered by swapping the heading for a different heading about the company. Ask: would the reviewer read the new text and see their request met?
- **Quoted replacement text is used word for word.** When a reviewer writes *change to: "Pick a schedule and we send each invoice on time."* that sentence goes in exactly, starting and ending where the quote does. Do not improve it, and do not keep words from the old sentence that the quote left out. If the result reads cut off, apply it anyway and say so in the table.
- **A question gets an answer for the author, not an edit.** *"Does this work on mobile too?"* is not a request to add "on mobile." Answer it in the table from what the draft and the supplied material say, or say that nothing confirms it. Suggest wording there if useful. The draft does not change.
- **Reviewers who disagree are shown to the author, never quietly chosen between.** If one reviewer wants the annual plan mentioned first and another wants it cut, both rows become "needs your decision" and the passage stays as the author wrote it. Write the choice once, on the first row, with both positions and a recommendation; the other row points to it. Three things can settle a conflict without the author, and the row must name which: the author already said whose call it is, a house rule ranks the reviewers, or one of the two is a legal or compliance comment about a claim.
- **Weigh reviewers by what they are responsible for.** A comment from legal or compliance about a claim is binding unless the author says otherwise. Beyond that, a reviewer's role shapes the recommendation, not the outcome: a subject expert's correction of a fact is the stronger side against a style preference, and the row says so, but the author still chooses. House rules can set a firmer order.
- **Protect the author's own edits.** Work from the draft as it stands now. If the words a comment is attached to are no longer in the draft, the author has probably rewritten that passage since the comment was made: read the new passage, apply the comment only if it still applies, and never restore the old wording to make the comment fit. Passages the author says to leave alone go in the `protect` list, and the build step fails if one is touched.
- **A comment on a protected passage goes to the author.** The author's "leave it alone" outranks every reviewer, legal included, until the author says otherwise. Make the row "needs your decision," put the suggested wording in the result, and leave the passage as it is. If the comment doubts a claim in that passage, mark the claim `{?...?}`: a blue mark changes no wording, so it is allowed there, and it keeps the problem in front of the author.
- **Skip what is already resolved.** Resolved threads are listed for the record and not acted on. At the start of every round, read the comments fresh from the latest file. Never work from the comments as remembered from earlier in the conversation.
- **Praise and remarks need no edit.** *"Love this line."* gets the status "nothing to change."

Each comment ends with one of five outcomes:

| `status` | Meaning | The row must say |
|---|---|---|
| `changed` | The draft was edited | What changed, with the new wording listed so it can be checked |
| `declined` | No edit | The reason |
| `decision` | Waiting on the author | The choice to make, the options, and a recommendation |
| `question` | The reviewer asked something | The answer, or that nothing confirms it |
| `noted` | Praise or a remark | Why nothing is asked for |

A comment that could only be applied in part (the claim is gone from the opening but stays in a protected closing) is `changed`, and the result says exactly what remains and why.

## Editing rules

- **Smallest edit that fully answers the comment.** Change the phrase, not the sentence; the sentence, not the paragraph. Leave the author's word choices, order, and rhythm alone everywhere else. Do not fix things nobody raised: note them in the report if they matter.
- **Follow a comment everywhere it applies.** A reviewer who writes "we cannot say fully audited" on the first paragraph expects the same claim gone from the headline, the summary, the closing line, and the call to action. Search the whole draft for the claim and its near synonyms, list the claim under `gone`, and list each extra fix under `other_changes` with the comment it follows from. The same goes for a correction to how two things are grouped or compared. See [method.md](method.md) for the kinds of theme and where they hide.
- **A comment that challenges the main argument gets an honest reframe, not a patch.** If a reviewer shows that the comparison at the center of the piece is unfair, rewording one sentence leaves the problem in every other section. Rework each place the argument appears, keep it as small as honesty allows, and call out the reframe in the report so the author can reject it.
- **Check before you write.** For any fact, number, source, or link a comment questions, confirm it with what is available (the supplied material, or the web when the session has it) before editing. Open every link that is added or kept in a changed sentence and confirm it leads where the text says. What cannot be confirmed goes in blue and in the table. When searching the web, look up the fact or the source itself. Never paste sentences from an unpublished draft into a search.
- **Links survive.** Every link in the earlier version is still in the revision unless a comment asked for it to go. The build step fails on any link that disappeared without a comment behind it.
- **A consistency fix removes a contradiction and nothing more.** It may take out or reword a line that now disagrees with a change a comment asked for. It never adds a detail, narrows or widens a claim, or swaps a word for a "better" one. If a closing line repeats a claim legal removed, drop the claim there; do not turn "your data" into "your payment data" on the way.
- **Formatting is not redone.** This skill returns text. If the draft is a formatted file, say that the author applies the clean copy to it, or uses the review page beside it. When asked to produce a revised copy of a formatted file, copy the file and edit inside the copy. Never retype a formatted document into a blank one: styles, spacing, tables, and images are lost that way and the author is left to rebuild them.

## The marks

| On the review page | In plain text | Means |
|---|---|---|
| Red | `{+text+}` | Added or reworded this round |
| Struck through | `{-text-}` | Removed |
| Blue | `{?text?}` | Suggested or not yet verified. The author needs to check it |
| Plain | no mark | Unchanged, or already approved |

- Red and struck-through marks are made by the build step from the comparison. Do not type `{+...+}` or `{-...-}` into the revised draft.
- A draft that has `{+`, `{-`, or `{?` in its own text (a page about editing marks, a code sample) works as it is. Anything in curly braces that is in the original word for word is treated as part of the draft, never as a mark, and comes through unchanged.
- Blue is the one mark written by hand, and each blue passage is one unbroken mark: wrap the whole passage once, even when only part of it is new. Use it for a date, number, name, or link nobody could confirm, for wording offered while a decision is pending, and for an existing claim a reviewer doubted that could not be checked or could not be changed. Every blue passage is listed under `check` or `changes` on the comment it belongs to; the build fails on a blue passage with no comment behind it.
- **Back to plain when approved.** When the author approves changes, run the build again with `--accept 2,5` (the change numbers it printed) or `--accept all`, and those changes lose their marks. When the author confirms a blue passage, remove its `{?` and `?}`.
- **Marks are per round.** A new round starts from the last round's clean copy, so only the new round's changes are red. Blue marks the author has not yet confirmed are put back, by hand, in the new round's revised draft.

## The AI-tells pass

Edits written by an AI pick up AI habits even when the rest of the draft is clean, so the text added this round gets its own check before the build.

- If the `copy-slop-purge` skill from this plugin is installed, run it in fix mode on the new text only.
- If it is not, reread each new sentence for these and rewrite any that appear: a denial set up to be knocked down ("This isn't a tool. It's a partner."), a short dramatic closing line, a windup such as "It is worth noting that," three parallel items or sentences in a row, emphasis words such as "truly" and "fundamentally," em dashes, and a paragraph that opens with "So," or "Now,".

Check only what this round added. Text the reviewers did not ask about keeps the author's wording, even where a checker would flag it. Say in the report which check ran and what it changed, or that it found nothing.

## Rounds

Each round of review is its own set of files: `name-round-1`, `name-round-2`, and so on. Round 2 starts from round 1's clean copy and the new comments, and marks only what round 2 changed. Never overwrite an earlier round's files. If there are no new comments since the last round, say so and stop.

## Output

Hand back the files. In the chat, the final reply has two parts, in this order:

1. **The interpretation table**, under the heading "How each comment was read," as it stood before the edits. The table is the first thing in the reply, before any summary sentence, greeting, or status line. The heading is the reply's first line, every time, including when the whole job ran in one turn. Repeat it here even though it was written out at step 4: in some places only the last message is seen, and the author reads how the comments were understood before reading what was done about them.
2. **The report**, with the outcome table (number, reviewer, comment, outcome, what was done).

When `build` passes it prints a block headed "FOR THE REPLY": the count line and the "Needs you" list, both made from the rows. Copy those lines into the reply as they are. Do not write a count of your own, and do not write a sentence such as "nothing needs your decision": if the list is empty the block says "Needs you: nothing." and that line is what goes in. This keeps the count, the list, and the table from disagreeing.

Copy this shape. Nothing goes above its first line.

```
How each comment was read
| # | Reviewer | About | Comment | Read as | Plan |
...

Round 1: 8 comments: 3 changed, 1 declined, 3 need your decision, 1 answered as a question. 10 changes marked.

Needs you (3)
- Decide, comments 4 and 5: sales wants the annual plan first, product wants it cut. The pricing section is unchanged. Suggested: cut it, since the plan is not confirmed.
- Decide, comment 8: "Released March 3." is in blue until you confirm the date.
- Question answered, comment 6: nothing here confirms that export works on mobile.

Changes by comment
| # | Reviewer | Comment | Outcome | What was done |
...

Also changed: the closing line repeated the two claims legal removed, so it now matches the opening (follows comments 1 and 2).
Consistency pass: read top to bottom, one fix (the closing line).
AI-tells pass: new text only, nothing found.
Not checked: no web access, so the release date is unconfirmed.
Files: launch-post-round-1.html, launch-post-round-1-marked.txt, launch-post-round-1.txt
```

- The interpretation table comes first, before any summary sentence. Then the count line and the "Needs you" list from `build`, so the report leads with what the author has to decide or check.
- Name any reframe of the main argument and why it was needed.
- State the result of the consistency pass and the AI-tells pass even when they found nothing.
- Say what could not be checked.
- When the chat is the only place to deliver, paste the marked text and the table in full.
- End with the report. Do not end with an offer to do more.

## If the scripts cannot run

Do the same steps by hand and say so in the report.

1. Write the interpretation table as a Markdown table (number, reviewer, attached text, comment, what it asks for, theme, plan) and post it in the chat before editing.
2. Make the edits. In the revised draft, wrap new wording in `{+...+}`, removed wording in `{-...-}`, and text to check in `{?...?}`, by comparing each changed sentence with its original.
3. Go through the checks one by one: every change traces to a row, new wording sits on the words its comment is attached to, quoted replacement text is exact, removed claims are gone everywhere, protected passages are untouched, no link was lost, disagreeing reviewers were put to the author, every blue passage has a row.
4. Deliver the marked text, the table, and a clean copy. Count the "needs your decision" rows from the table for the count line, and list exactly those rows under "Needs you." Say that the marks were placed by hand and may miss a small change.

## Optional: write the revision into a Google Doc

In Claude Code, or anywhere Claude has a Google Docs connector that can read comments and write colored text, the revision can go straight into the document: the reviewed text stays in an ARCHIVE tab and the revision goes into a FINAL tab with changes in red. This needs access to the author's Google account through that connector. See [google-docs.md](google-docs.md). Without a connector, or if any step there fails, the files above are the result.

## House rules

A writer, team, or client can layer their own rules over this skill. Look for them in this order, and let the more specific one win on any conflict:

1. What the user says in this conversation.
2. Project rules: `.claude/house-rules/edit-from-feedback.md` in the current project. In the Claude apps, a project file or attachment that gives writing rules or a style guide.
3. Personal rules: `~/.claude/house-rules/edit-from-feedback.md`.

House rules are plain prose. They can rank the reviewers (whose comments are binding), name passages or terms that never change, add checks to run on new text, set where the revision is written, or ask to see the table before any edits. For the build step, turn them into settings:

| House rule | Setting |
|---|---|
| Leave a passage alone | add it to `protect` in `comments.json` |
| A reviewer's word is final | record it as `settled_by` on the conflicting rows |
| Other colors for the marks | `--changed-color "#CC0000"` and `--unverified-color "#0B57D0"` |

With no house rules, use the defaults and carry on without comment.
