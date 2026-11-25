# Optional extra: write the revision into a Google Doc

This is an add-on to the core skill, not a requirement. Use it only when Claude has a Google Docs connector or tool in this session that can do all four of these on the author's document: read the text of one tab, read comments with their replies, write text into one tab, and set text color. Claude Code users who have connected Google Docs usually have this. The Claude apps may or may not, depending on the connectors turned on.

**What the connector touches.** It reads the document and its comments and writes to one tab, using the author's own Google sign-in. Nothing is sent anywhere else. Say this once if the author has not used the connector for editing before.

**Fallback.** If there is no such connector, or any step below fails and cannot be confirmed, stop writing to the document and deliver the files from the core skill (review page, marked text, clean copy). Say which step failed. Never leave a half-written tab without saying so.

## Contents

- The two-tab layout
- Which tab to read and which to write
- When the tabs are not set up
- Reading the comments
- Writing the revision
- Marking the changes
- After writing: four checks
- When the author wants a new document
- What the report adds

## The two-tab layout

This layout is this skill's own convention, offered as an option. It is not something Google Docs or the author's team requires, and it changes how the document's tabs are named. Describe it and get the author's go-ahead before creating or renaming any tab. If the author would rather keep their document as it is, use the fallback: the revision comes back as files and the document is not touched.

With the go-ahead, the document keeps every round side by side:

| Tab | Holds |
|---|---|
| `ARCHIVE 1` | The original text and the comments made on it |
| `ARCHIVE 2` | The result of round 1, with its red marks, and the comments made on that |
| `FINAL` | The current revision. Always the newest round |

A tab named plain `ARCHIVE` counts as `ARCHIVE 1`. Other tabs (notes, a brief, an empty "Tab 2") are ignored and do not block the work.

Between rounds, the tabs rotate: `FINAL` is renamed to the next `ARCHIVE` number and a new empty `FINAL` is created.

## Which tab to read and which to write

List the tabs, then:

| What the document has | What to do | Read from |
|---|---|---|
| A numbered `ARCHIVE` and `FINAL`, with open comments on the highest archive | Run the next round. Write into `FINAL`. | The highest-numbered `ARCHIVE` |
| Plain `ARCHIVE` and `FINAL`, comments attached to `ARCHIVE` | Round 1. Do not stop to ask for a rename. | `ARCHIVE` |
| `ARCHIVE` and `FINAL`, no open comments | Nothing to do. Say "No new comments since round N" and stop. | |
| `FINAL` but no `ARCHIVE` | Stop and ask for the tabs to be set up (see below). | |
| `ARCHIVE` but no `FINAL` | Stop and ask for a `FINAL` tab. | |
| One content tab, neither name | Stop and ask for the tabs to be set up. | |
| Several content tabs, neither name | Stop and ask which tab is the source. | |

Rules that hold in every case:

- **Never write to an ARCHIVE tab.** It is the record of what was reviewed.
- **Read the source as plain text.** Red in an archive marks that earlier round's changes. It is history and is not carried into the new round.
- **If `FINAL` already holds text that differs from the source archive, the author may have been editing there.** Ask which text to revise before replacing anything. Replacing a tab's contents cannot be undone from Claude's side, and the author's edits in progress would go with it.

## When the tabs are not set up

Tabs in the author's document are renamed or created only after the author has said yes to this layout. Once they have: if the connector can create and rename tabs, rename the content tab to `ARCHIVE 1` and create `FINAL`. If it cannot, the author does it by hand, and the request must be one specific instruction with the document link, not "the tabs aren't set up":

> Open [link]. Rename "Tab 1" to "ARCHIVE 1", add a tab named "FINAL", and tell me when it's done.

## Reading the comments

- **Fetch the comments fresh at the start of every run.** Reviewers add, reply, and resolve between messages. A list remembered from earlier in the conversation is out of date by definition.
- **Fetch every thread in full.** Some tools list only the first comment of each thread. The decision usually sits in the replies, so open each thread before planning.
- **Keep only open comments attached to the source tab.** Resolved comments were handled already. Comments attached to older archives belong to earlier rounds. Match each comment's attached text to the source tab to tell them apart.
- **Never reply to or resolve a comment through the connector**, even when the tool offers it and even when it would be convenient to mark progress.

From here, follow the core workflow: interpretation table, themes, edits, consistency pass, AI-tells pass, build. Run the build step with `--json changes.json` as well. That file lists every change with its exact new wording, which is what gets colored.

## Writing the revision

Before writing, list every link in the source tab: citations, product links, glossary links, links in the call to action. Many ways of writing text into a document keep only the links that are spelled out in what is written. A revision that silently drops its citations is worse than no revision.

Write the clean revised text into `FINAL` only, scoped to that tab.

Tables need care. Some write methods turn a table into loose lines of text. If the source has a table, check it after writing, and if it did not survive, insert a real table and fill its cells.

## Marking the changes

- Color exactly the changed wording from `changes.json`, down to the phrase. A sentence with two new words has two red words. Text that was carried over or only moved stays black, even if it was red in the archive.
- Red is RGB 204, 0, 0 (`#CC0000`). Blue for the passages under `to_check` is RGB 11, 87, 208 (`#0B57D0`).
- **Match the document's quote marks when searching.** Documents often turn straight apostrophes and quotes into curly ones. A search for `don't` with a straight apostrophe will not find the curly one, and the change stays unmarked. Check which the document uses and search with that.
- When a phrase appears more than once, use the position from `changes.json` or enough surrounding words to hit the right one.
- Fixes made after coloring (from the AI-tells pass, for example) must keep their color. Check after replacing text, because a replacement can take the style of whatever sat at the start of the replaced range.

## After writing: four checks

1. **Read `FINAL` back.** A write can report an error and still have gone through, or report success and have written nothing. The tab's contents are the only proof. If the write truly failed, try another write method that is scoped to the `FINAL` tab. If none works, fall back to the files.
2. **Links.** Every link from the list is present in `FINAL` and points to the same place. Re-apply any that are missing.
3. **Formatting.** Replaced text takes the formatting of the spot it lands in, so a sentence inserted beside a bold label can come out bold. Scan headings, bold labels, and lists near each change and put right what shifted.
4. **Color.** Every change in `changes.json` is red in the tab, every `to_check` passage is blue, and nothing else is colored.

## When the author wants a new document

"Put the revision in a new doc," "a copy," "a separate version": make the new document by copying the original file, then make the edits inside the copy. Never build it by writing text into a blank document. A blank rebuild loses the styles, fonts, spacing, indents, list formats, table styling, page setup, headers and footers, and every image, and the author then has to redo all of it. Edit inside existing text so the new words take on the surrounding style.

## What the report adds

On top of the core report: the round number, the link to the `FINAL` tab, and one line confirming the four checks ("FINAL read back, 12 links present, formatting checked, 9 changes red and 1 blue"). The review page and the marked text are still worth handing over, since the comment table lives there.
