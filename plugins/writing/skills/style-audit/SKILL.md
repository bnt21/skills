---
name: style-audit
description: Audits copy against a style guide. Always use to check or fix terminology to match rules, rename a term everywhere, find old names left, ask if it is on brand, or pre-publish. Not for voice rewrites.
---

# Style audit

Checks copy against a style guide, in two halves. A script does the mechanical half: it finds every place a term, a heading, or a page title might break a rule, with the file and the line. Claude does the judgment half: each hit is read in context, because the same word can be right in one sentence and wrong in the next, and the copy is then read for what no search can find. Neither half is skipped.

The skill checks house style: the user's own terminology, names, capitals, headings, and formatting rules. It does not judge whether the copy is true (that is `fact-check`) or whether it sounds machine-written (that is `copy-slop-purge`). It does not rewrite copy into a voice or tone either: "make this match our brand voice" is a writing job, and so is an opinion on whether a headline is good.

## What comes in, what goes out

**In.** The copy: pasted text, one file, several files, or a folder of text, Markdown, and HTML files. And the style guide: a document, a word list, brand rules in any form, or a rules file already in this skill's format.

**Out.** A findings table in the chat (see Output). In fix mode, the corrected copy and a list of every change as well. For a job with more than about 40 findings, the full table goes in one file named after the copy (`launch-page-style-audit.md`), saved beside the copy in Claude Code or handed back in the Claude apps, and the chat carries the counts and everything rated high.

## Workflow

- [ ] 1. Find the style guide (see House rules below). If there is none, see With no style guide.
- [ ] 2. Read the whole guide before reading the copy. Sort every rule into one of two lists: rules a script can check, and rules that need judgment (see [method.md](method.md), Read the guide first).
- [ ] 3. Put the checkable rules in a rules file (see The rules file). If the user already has one, use it and check it against the guide. Run the script with `--show-rules` to confirm it loads.
- [ ] 4. List the surfaces this job covers: body, headings, buttons, labels, alt text, link text, page titles and descriptions, file names, link addresses. Note which ones the script cannot read here (see [method.md](method.md), Every surface).
- [ ] 5. Run this skill's `scripts/audit.py` on the copy, by the script's full path, with the user's project as the working folder (or name it with `--project <folder>`) so project house rules load (see Running the scripts).
- [ ] 6. Judge every hit in context: fix, keep with a reason, or ask the author (see Judging a hit). Never replace a term everywhere in one pass.
- [ ] 7. Read the copy by hand against the judgment list from step 2: tone, claims the guide forbids, a term used in the wrong sense, first mentions, structure (see [method.md](method.md), Reading by hand).
- [ ] 8. In fix mode only: apply the fixes, then run the script again on the result and run `scripts/changes.py` to list what changed (see Fixing). In check mode the copy is not touched.
- [ ] 9. Before saying that none of a term remain, meet the rule in Saying "none remain".
- [ ] 10. Print the report's first two lines with `scripts/audit.py --report-head` (see Running the scripts) and paste them, unchanged, at the very top of the reply. Do this for every job, a one-line check, a fix, and a rename included.
- [ ] 11. Deliver the rest of the report under those two lines (see Output): the findings table, what was kept and why, what needs the author, what was not checked, and nothing after it.

## The rules file

The rules file is the checkable part of the style guide, as Markdown tables. Anyone who can fill in a table can write one. A short example:

```
## Banned terms

| Term | Use instead | Note |
|---|---|---|
| synergy | | Say what the two things do together. |
| best-in-class, world-class | the fact behind the claim | No self-praise. |

## Retired terms

| Old term | Use instead | Also look for | Note |
|---|---|---|---|
| Relay Lite | Relay Starter | lite plan, free tier | Renamed in March. |
| Team Inbox | Shared Inbox | group inbox | |

## Casing

| Write it as | Except | Note |
|---|---|---|
| Relay | | The product. The verb "relay" stays lowercase: judge each hit. |
| PayLink | | One word, capital L. |
| internet | start of sentence | |

## Flag for judgment

| Phrase | Question |
|---|---|
| free | Only Relay Starter is free. Is this sentence about Starter? |

## Surfaces

| Surface | Files | Heading case | Headings end with |
|---|---|---|---|
| default | | sentence | any |
| help | help/* | sentence | no period |

## Metadata

| Field | Shortest | Longest |
|---|---|---|
| title | 30 | 60 |
| description | 70 | 160 |
```

What each table is for:

| Table | Holds | A hit means |
|---|---|---|
| Banned terms | Words that are wrong everywhere | A rule is broken |
| Retired terms | Old names with their replacements. "Also look for" holds phrases that describe the old thing in other words ("group inbox"); other capitals, plurals, and hyphens of the name itself are found already | A rule is broken, unless the text is history or a quotation |
| Casing | Terms with one exact form: capitals, hyphens, spacing, with exceptions | Probably broken; a name that is also an ordinary word needs a decision |
| Flag for judgment | Words that are right in one sense and wrong in another | Nothing yet: a person decides |
| Surfaces | Heading case and closing punctuation for each place the copy appears | |
| Metadata | Length limits for page titles and descriptions, and required tags | |

Sentences and lists anywhere else in the file are ignored by the script and read by Claude, so the judgment rules live in the same file in plain words. The full format (every column, exceptions, rules that apply on one surface only, switching checks off) is in [rules-format.md](rules-format.md). A complete example to copy is [starter-rules.md](starter-rules.md).

When the guide is a document and no rules file exists, write one from it. Put it in the system's temporary folder for a one-time audit, and delete it by its full path when the job is done. When the user wants to keep it, save it as their house rules (see House rules) and tell them where it is. Show the user the rules file, or its row counts and any rule that was unclear, before relying on it: a wrong row produces confident wrong findings.

The style guide is the authority and the rules file is a copy. When they disagree, the guide wins and the rules file is corrected.

## Running the scripts

The scripts are in this skill's `scripts` folder. Run them by their full path.

```
python3 <skill folder>/scripts/audit.py draft.md --rules rules.md
python3 <skill folder>/scripts/audit.py site/ docs/ --rules rules.md --json
python3 <skill folder>/scripts/audit.py --rules rules.md --show-rules
python3 <skill folder>/scripts/changes.py --before original.md --after revised.md --findings findings.json
python3 <skill folder>/scripts/audit.py --report-head --copy "pasted text" --guide "the rename in the message" --mode fix --high 2 --medium 0 --low 0 --kept 1
```

For pasted text, leave the file name off and pass the text on standard input:

```
python3 <skill folder>/scripts/audit.py --rules rules.md <<'END_OF_DRAFT'
(the pasted copy)
END_OF_DRAFT
```

- `audit.py` prints each finding with its file, line, surface, the text, the rule, a suggested fix, and a first severity. `--json` prints the same as data.
- `--surface <name>` treats every file in the run as one surface from the rules file (for example `--surface help`).
- `--allow "<phrase>"` leaves a phrase alone for this run. `--include-ext tsx` also reads files of that type in a folder, as plain text. In such a file, and in one named directly, the words inside `aria-label`, `alt`, `title`, and `placeholder` are read as copy and reported under their own surface names.
- A retired or banned single word found inside a hyphenated word ("pro-rated" for a retired "Pro") is listed as a note to review. It is nearly always a different word: leave it.
- `--show-rules` checks the rules files and lists every rule as the script understood it.
- `--report-head` prints the two lines that open the report, word for word: the "Style audit:" line and the count line. Run it last, after judging, with what was audited (`--copy`), which rules (`--guide`), the mode (`--mode check` or `--mode fix`), and the final numbers (`--high`, `--medium`, `--low`, `--kept`). Paste its two lines unchanged as the first two lines of the reply. Both scripts end their text output with a reminder of this command; `--json` output carries no reminder, and `--report-head --json` gives the two lines as `first_line` and `count_line`.
- Exit code 0 means the script ran and found nothing. 1 means it ran and listed findings. 2 means it failed and there is no result: read the one-line message, fix that first, or do the step by hand. A broken rules file always stops the run, so it cannot pass for a clean result.
- The script finds candidates. It does not decide, and it changes nothing.
- The scripts write no files. When a file has to be made (a rules file for one audit, the JSON findings, a copy of the original before a fix), put it in the system's temporary folder, never in the user's project. Write down its full path when it is made and delete it by that full path when the job is done.

## Two modes

- **Check** ("audit this", "check the terminology", "is this on brand?", "pre-publish check", "are there any mentions left?"): the copy is not changed. Every finding comes with its exact fix.
- **Fix** ("audit and fix", "fix the terminology to match the rules", "rename X to Y everywhere", "make it match the style guide"): apply the fixes and return the corrected copy with the change list.

A request to rename a term everywhere is a fix job for this skill, however small the text. Write the rename as a Retired terms row, run the script, judge each hit (a quotation or a changelog entry keeps the old name), apply, run `changes.py`, and run `--report-head`. Editing by hand with no audit and no change list is not this skill.

A rename or a fix gets the same report as any audit, in the same order: the "Style audit:" line, the count line, the findings table, the corrected copy and change list, then what was kept and why, then Needs you. "Tell me what you changed" is answered by that report, never by a chat reply such as "I renamed it in 2 of the 3 places". Output has a worked example.

When the request does not ask for changes, check. Never edit a file in place unless asked to fix it.

House rules can make fix mode the default. A plain request to audit or check is then a fix job, and only words such as "check only", "report only", or "do not change anything" make it a check.

## Judging a hit

A term rule depends on context. For each hit the script lists, read the sentence and ask:

1. **Is this the thing the rule is about?** "Relay" the product takes a capital; "we relay your message" is a verb and does not. "Premium" the plan, "premium support" the adjective.
2. **Is it someone else's words?** A quotation, a review, the title of an article, a legal name. Never changed. Report it and leave it.
3. **Is it quoting the product?** Copy that names a button keeps the button's own wording and capitals.
4. **Is it history?** In a changelog or "formerly Relay Lite", the old name is correct.
5. **Is it code, a file name, or a link address?** Changing it breaks something unless the thing itself is renamed. Report it for a decision.
6. **Does the rule's own condition hold?** A flag is a question to answer from the sentence.

Each hit ends one of three ways: fixed, kept with a specific reason, or put to the author as a question. A finding marked "review" by the script is never passed along as it is: close it. The full list of cases is in [method.md](method.md), Judging a hit.

## What the script cannot see

Read for these by hand, against the guide, after the hits are judged:

- Tone and register for this surface.
- A claim the guide forbids: a superlative with no proof, a price where none is allowed, an unshipped feature in the present tense.
- A term used in the wrong sense, and a retired thing described as current.
- First-mention rules, person and voice, and one name per thing.
- The structure rules the guide sets for this kind of piece ([method.md](method.md), Rules by content type).
- Text inside images, PDFs, and anything else the script did not read.

A rule the guide does not state is not a rule. Do not report a preference from some other style guide as a finding.

## Fixing

1. Before the first edit, keep a copy of each original in the system's temporary folder, and save the audit's JSON output there (`--json`).
2. Apply only the fixes that came out of judging. Use the smallest change that satisfies the rule, and make the replacement fit the sentence: the article, the plural, the capital at the start of a sentence.
3. Never change a quotation or a legal name. Never rename a file or change a link address without the author's word: list those for a decision.
4. Add nothing. A fix never introduces a fact, a number, a date, or a claim that the copy did not make. When a banned word has no replacement in the copy, the fix is to cut it or to ask which fact it stood for, never to supply an example fact.
5. Leave every line that had no finding exactly as it was, down to the spacing.
6. Run `audit.py` again on the result. A bulk change leaves damage that a term search does not show, and the script looks for it: doubled words, two articles in a row, "a" or "an" before the wrong sound, a sentence that now starts lowercase, links to files that were renamed.
7. Run `changes.py --before <original> --after <revised> --findings <the JSON>`. It lists every changed line, so the change list in the report is the real one. It judges each line alone: a changed or deleted line with no finding of its own, and any added line, is marked "no finding", even when the line beside it was flagged, and the script exits with code 1. Undo each marked change, or explain it in the report (a second line of a sentence that had to be rewritten, for example). A sentence reworded beyond its flagged term is not a terminology fix.
8. Read each changed sentence once more as a whole.

For pasted text, the revised copy is returned in the chat or as a file, and the original is never altered.

## Saying "none remain"

"There are no more mentions of the old name" is a claim about everything, and a search proves only what it searched for.

- Search the idea from at least two independent angles: the name, and how people describe the thing without naming it (the "Also look for" column). The script's "Retired terms sweep" shows the count for each angle and says when only one was searched.
- Count occurrences, not lines. The script does.
- State the limit in the same breath, in this form:

  `Searches for [terms and phrases] return zero in [N] files ([types]). A rewording outside those terms, text inside images, and [what was not read] would not be caught.`

With one angle only, say "no mentions by name" and what a second search would need. Never say "none remain".

## Output

A check report:

```
Style audit: launch-page.md against the Relay style guide (check mode)
7 findings: 3 high, 3 medium, 1 low. 2 hits kept as written.

| # | Where | Text | Rule | Fix | Severity |
|---|---|---|---|---|---|
| 1 | line 4, heading | "Meet The New Team Inbox" | Retired term: Team Inbox is now Shared Inbox | "Meet the new Shared Inbox" | High |
| 2 | line 4, heading | "Meet The New Team Inbox" | Headings are sentence case | (fixed with 1) | Medium |
| 3 | line 9, body | "a best-in-class inbox" | Banned: self-praise | Cut "best-in-class", or name the fact behind it (see Needs you) | High |
| 4 | line 12, button | "Try relay free" | Product name: Relay | "Try Relay free" | High |
| 5 | line 2, page title | 71 characters | Titles: 60 at most | Cut 11 characters | Medium |
| 6 | line 15, body | "the the" | Doubled word | "the" | Medium |
| 7 | line 18, heading | "Plans and pricing." | Help headings take no closing period | "Plans and pricing" | Low |

Kept as written
- line 10, "we relay each message": the verb, not the product.
- line 14, "Team Inbox" in a customer quotation: quotations are not changed. The author may want to ask the customer.

Needs you
- Finding 3: the guide bans the phrase and the copy gives no fact to put in its place. Cut it, or tell me which fact it stood for.

Clean: metadata description, alt text, links.
Not checked: the two screenshots (text inside images), and tone on the pricing table, which the guide does not cover.
```

- Nothing comes before the first line. The reply opens with "Style audit:", with no greeting, no verdict, and no summary sentence ahead of it. A direct answer to the question asked ("No, the old name is still there", "I renamed 2 of the 3 mentions") goes right after the count line.
- The first line and the count line come from `audit.py --report-head`, pasted unchanged. Do not type them from memory.
- A rename or a fix request gets this same report, whatever its wording and however short the text. A worked example, for "rename Team Inbox to Shared Inbox everywhere in this text and tell me what you changed":

  ```
  Style audit: pasted text against the rename in the message (fix mode)
  2 findings: 2 high, 0 medium, 0 low. 1 hit kept as written.

  I renamed 2 of the 3 mentions. The third is inside a customer quotation and was left.

  | # | Where | Text | Rule | Fix | Severity |
  |---|---|---|---|---|---|
  | 1 | line 1, body | "The Team Inbox collects mail" | Retired term: Team Inbox is now Shared Inbox | "The Shared Inbox collects mail" (applied) | High |
  | 2 | line 3, body | "Open the team inbox" | Retired term: Team Inbox is now Shared Inbox | "Open the Shared Inbox" (applied) | High |

  Corrected copy
  (the full text, with every line that had no finding exactly as it was)

  What changed
  - Line 1: "Team Inbox" to "Shared Inbox"
  - Line 3: "team inbox" to "Shared Inbox"

  Kept as written
  - line 2, "Team Inbox" in a customer quotation: quotations are not changed.

  Needs you
  - Line 2: keep the quotation as it is, or ask the customer to approve the new name?

  Not checked: other ways of describing the old feature ("group inbox"). The search was by name only.
  ```
- Reports are written in US English ("capitalized", "color") unless the user's style guide says otherwise.
- Every report has this shape, however short the copy and whichever mode: the first line, the count line, the table. A one-sentence check gets the same count line and the same six columns as a long one. An answer in plain conversation, with no count line and no table, is not a valid report. The shortest valid report:

  ```
  Style audit: pasted sentence against the rules in the message (check mode)
  1 finding: 1 high, 0 medium, 0 low. 0 hits kept as written.

  | # | Where | Text | Rule | Fix | Severity |
  |---|---|---|---|---|---|
  | 1 | line 1, body | "Sign in to relay" | Product name: Relay | "Sign in to Relay" | High |

  Not checked: tone, and anything the two rules do not cover.
  ```
- The count line is copied from this template, with only the numbers filled in:

  `N findings: N high, N medium, N low. N hits kept as written.`

  The three levels add up to the first number (write "1 finding" for one). A hit kept as written is not a finding: it is counted only in the last number and listed under "Kept as written", never as a table row. Every finding in the table has one of the three levels; "review" is the script's word for "not judged yet" and never appears in a report.
- The table has these six columns, with these names: #, Where, Text, Rule, Fix, Severity. Every finding is a row with all of them filled: where (file, line, and surface), the exact text, the rule as the guide states it, the fix, the severity. Never summarize findings as "several terminology issues".
- The section names are used as written: Kept as written, Needs you, Clean, Not checked.
- Quote the copy exactly, so the author can find it.
- "Kept as written" lists each hit that was judged and left, with its reason. Leave the section out when there are none.
- "Clean" names the groups of rules that were checked and had no findings, so the author can see what passed. Name only what was actually checked.
- "Not checked" names the surfaces and files that were not read, and the rules that could not be applied. It is never left out.
- With several files, add the file to the Where column and group the rows by file.
- When nothing is found, say so in one line, with the count line at zero and the "Not checked" line.
- In fix mode, the report keeps the first line and the count line (the findings as they were before the fixes), then gives the corrected copy and the change list from `changes.py`: the line, the old words, the new words, the rule. The findings table may be merged with the change list when every finding was fixed.
- State the mode and which guide was used in the first line, which always starts with "Style audit:".
- A check report may close with one line saying that fix mode is available. Nothing else follows the report.

Severity for the final report is in [method.md](method.md), Severity.

## With no style guide

House rules are the style guide here, so this skill has no defaults of its own for terms or names. When no guide, word list, or rules file can be found:

1. Run the script with no rules file. It runs the general checks only: doubled words, two articles in a row, "a" or "an" before the wrong sound, sentences that start lowercase, one word spelled two ways, headings that mix sentence case and Title Case, "click here" link text, images with no alt text, more than one top heading, page titles over 60 characters or missing, descriptions over 160 characters or missing, and links to local files that are not there.
2. Open the report by saying that no style guide was supplied, so terminology, names, and brand rules were not checked, and name the general checks that did run.
3. Ask for the guide, or for the handful of rules that matter most (product names, words never used, heading style), in the same reply. Do not stop and wait before running the general checks.

Never invent house rules, and never present the general checks as a style audit. An "is this on brand?" question with no brand rules to check against gets that answer.

The two length limits are common working numbers, not a rule from a search engine: Google's own documentation says it sets no character limit for a page title or a description and shortens both to fit the screen. Say so when reporting them, and use the user's numbers when they give any.

## If the scripts cannot run

Do the same steps by hand and say so in the report.

1. Go through the rules one at a time and search the copy for each term, in every form: other capitals, a hyphen for a space, the plural.
2. Look at every surface in the list from step 4 of the workflow, not only the paragraphs.
3. Count the characters of each title and description.
4. Read every heading against the rule for its surface.
5. After fixes, reread each changed sentence for doubled words, a wrong article, and a lost capital.

6. Type the report's first two lines from the templates in Output, since `--report-head` cannot print them.

Say in the report that the search was done by hand, which is weaker than the script for "none remain" claims.

## Optional extras

These need more than an uploaded skill has. Each has a fallback, and the core workflow never depends on them.

**A whole project folder (Claude Code).** Point the script at the folders. It reads text, Markdown, and HTML files and lists how many files of other types it skipped. For a site built from source code, audit the built pages, or add `--include-ext` for the source files. Audit a few files first so a wrong row in the rules file is caught early. Fallback in the Claude apps: attach the files, or paste the copy.

**A style guide on the web.** When the guide is a web page and the session can open it, read it there. Fallback: paste the guide, or attach it.

**Word, PDF, and slide files.** The scripts read text. Save the copy as text or Markdown first, or paste it. Text inside images is never read: list it as not checked.

## Related skills

Three checks often run before publishing, and each has its own job. This skill covers house style and terminology. `copy-slop-purge`, from this plugin, covers prose that reads as machine-written. `fact-check`, from this plugin, covers whether the claims are true. When the user asks for all three, run them one after another, and audit again here any sentence the other two rewrite.

## House rules

A writer, team, or client can layer their own rules over this skill. Look for them in this order, and let the more specific one win on any conflict:

1. What the user says in this conversation.
2. Project rules: `.claude/house-rules/style-audit.md` in the current project. In the Claude apps, a project file or attachment that gives a style guide, a word list, or brand rules.
3. Personal rules: `~/.claude/house-rules/style-audit.md`.

House rules are plain prose, and for this skill they are the style guide itself. The same file can hold the rule tables the script reads (see The rules file): the script loads `style-audit.md` from both house-rules folders on every run, and a project's row replaces a personal row for the same term. House rules can also name the full guide to read first, set fix mode as the default, name the surface each folder belongs to, and list the checks to run for each kind of piece.

| House rule | Flag |
|---|---|
| Leave a phrase alone in this run | `--allow "Team Inbox Classic"` (repeatable) |
| These files are help center copy | `--surface help` |
| Use this rules file as well | `--rules client-rules.md` (repeatable) |
| Use only this rules file | `--rules client-rules.md --no-house-rules` |

With no house rules and no style guide in the conversation, follow With no style guide: run the general checks, say that is all that ran, and ask for the guide.
