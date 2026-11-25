---
name: pin-comments
description: Builds a review page to send to reviewers, who pin comments to exact words, and reads the comments they send back. Use to collect feedback, or to host a page with a shared comment thread.
---

# Pin comments

Turns a draft, a web page, or a before/after pair into a review page. A reviewer clicks a spot to pin a numbered comment, or selects words to suggest a change. When they are done they export their comments as a small file and send it back. This skill then reads the file (or several, from several reviewers), proposes an exact change for each comment, and applies the ones that get approved to a revised copy.

The page is a single HTML file that opens straight from disk. It needs no server, no account, and no internet connection, and it sends nothing anywhere.

## Where things go

- **Run the scripts by their full path, with the user's project as the working folder.** The scripts live in this skill's `scripts/` folder; do not change into it. Project house rules are found from the working folder. If the working folder cannot be the project, add `--project <folder>` to each command.
- **One workspace folder per review, and everything goes inside it.** Name it for the job (`pricing-review/`). In Claude Code it sits in the user's project unless they name another place. The pasted text, the page, the comment files that come back, the proposals, and the revised copy all live there. Write nothing else into the user's project.
- **Pasted text is saved inside the workspace** as `<workspace>/source.md` (or `source.txt` when it has no Markdown). It is the review's source of record, and the revised copy is built from it.
- In the Claude apps, build in the working area and hand back the page as a file. The user sends it to reviewers, and attaches the comment files they get back.

## Workflow

`S` stands for the full path of this skill's `scripts/` folder, and `W` for the workspace folder.

- [ ] 1. Load the house rules, if any (see House rules below).
- [ ] 2. Put the content in the workspace. Pasted text becomes `W/source.md`. An attached file is used where it is. For a Word or PDF file, read its text and save that as `W/source.md`, and say that the page shows the text only.
- [ ] 3. Build the page: `python3 S/build_page.py --source <file> --out W/<name>-review.html`. For a before/after pair, add `--before <the earlier version>`. The last line must start with `check: ok`. Read every `note:` line and deal with it or pass it on (see Rules for the page).
- [ ] 4. Hand over the page file with these instructions for reviewers: open it in a browser. Choose **Comment** and click a spot, or choose **Suggest** and select the words to change. When done, open **More**, choose **Export comments**, and send back the file it downloads (or paste the text it copies).
- [ ] 5. When comments come back, save each file in `W/comments/` (pasted text too, as a `.json` file) and read them all at once: `python3 S/comments.py read W/comments/*.json --source <file> --out W/merged.json`. The first line of the output is the count of what was read. Start the reply with that line, exactly as printed (see The reply after reading comments).
- [ ] 6. Answer every open comment in `W/proposals.json` (see Answering comments), then attach the answers: `python3 S/comments.py propose W/merged.json W/proposals.json --source <file> --out W/answered.json`. If it prints any `error:` line, nothing was written: fix the proposals and run it again. Deal with each `review:` line.
- [ ] 7. Show the proposed changes and get a decision on each. Either list them in the chat, numbered, with the exact words before and after; or rebuild the page with them on it (`--comments W/answered.json --replace`), so each card shows the change with **Approve** and **Reject**, and the reviewer exports again.
- [ ] 8. Preview what will change: `python3 S/comments.py apply <the decided file> --source <file> --out W/revised.<ext>`. For decisions given in the chat, add `--approve <id>` or `--reject <id>` for each. Show the preview. On the go-ahead, run it again with `--go --comments-out W/round-2.json`.
- [ ] 9. Hand back the revised copy and the list of changes. Say plainly that the original was not edited, and name any comment that is still open.
- [ ] 10. For another round, build a new page from the revised copy (see Rounds and versions).

Exit codes: 0 is success. 1 means the script ran and found problems, and wrote nothing. 2 means it could not run as asked; the reason is one plain line.

## The three kinds of page

| Source | What the page shows | Build |
|---|---|---|
| Text or Markdown (`.md`, `.txt`) | The text as a clean document | `--source draft.md` |
| Two versions of a text | Before and After side by side, changed words marked, stacked on a phone | `--source new.md --before old.md` |
| A web page saved as `.html` | The page exactly as it is, with its own styles | `--source page.html` |

Every page has the same tools in one corner:

| Button | What it does |
|---|---|
| Comment | Click or tap a spot. The pin attaches to the nearest words, or to the picture that was clicked. |
| Suggest | Select words. The note is tied to exactly those words, and the reviewer can type their own replacement. |
| All | The list of every comment, with Open and Resolved views. Choosing one scrolls to it. |
| More | Export comments, Import comments, Earlier versions, Hide pins, Move this toolbar, and a how-to. |

Each comment's card has Reply, Edit, Resolve or Reopen, and Delete.

Comments are saved by the reviewer's own browser, on their own computer. Another browser, a private window, or cleared site data starts empty. Exporting is how comments are kept and sent, so tell reviewers to export before they close the page for good.

Keyboard: the tools are the last stop in the tab order. In Comment mode the up and down arrow keys move a marker through the page and Enter comments there. Escape closes the open box.

## Rules for the page

Each rule here exists because skipping it once broke a review.

**The page is the content plus the comment tools, and nothing else.** For an HTML source the build adds one block at the end of the page and changes nothing above it. Never restyle the page, rewrite its markup, or strip its scripts to make it behave. The reviewer must see what readers will see.
- A dark landing page once went out with a review theme laid over it. The theme recolored the body, and every heading turned invisible against the dark background.

**One file, no internet.** The build folds the page's own local pictures, styles, and scripts into the file. Files that load from the internet are left as they are and counted in a `note:` line. Pass that note on: "this page needs a connection to look right." Never fetch them yourself to embed.

**The tools never get in the way of the page.** The page gets a little extra room to scroll below its last line, so the toolbar never sits on the ending. With no tool chosen, the page works exactly as it does without them: links open, menus drop, forms take typing. With a tool chosen, nothing on the page reacts: a click only places a comment. The toolbar sits in a corner, and a reviewer can move it to another corner if it covers something. Do not add a banner, a sidebar, or a full-page layer of your own.

**Comments belong to words, not to positions.** A pin stays on its words when the window changes size, on a phone, and after a rebuild. A pin shows only while its words are in view: words scrolled out of a panel or a wide table, or under a header that stays put, take their pin with them until they come back. If the words are gone (the text was edited), the comment has no pin at all. It moves to a "Not on this page" group in the list, and the build says so in a `note:`. Never drop a comment because its words moved, and never place one by guesswork; report it.
- A comment whose sentence had been cut was once drawn at its old spot on the page. It landed on the page title, and the reviewer answered a comment about the wrong thing.

**Never edit a built page by hand.** Change the source and build again. A hand edit vanishes on the next build, and the next person will not know it was ever there.

**A page drawn by a web app may not run from disk.** When the build says the page comes from an app (React, Next.js, and the like), open it once before sending. If it shows up blank, ask for the page's text or a plain saved copy instead. Do not strip the app's scripts to force it: that gives the reviewer a dead page with no menus and no motion, which is not the page they were asked to review.

**Read the build's last line.** `comments=` must match the number of comments you meant to put on the page, and `not_found=` must be 0 for comments you wrote yourself. A build that printed `check: ok` wrote the page; anything else wrote nothing.

## Answering comments

`proposals.json` holds one answer per comment, by the id shown in the `read` output:

```json
{"proposals": [
  {"id": "c_1a2b3c4d5e6f", "before": "Every plan includes boards, docs, and unlimited guests.",
   "after": "Starter, Team, and Company all include boards, docs, and unlimited guests.",
   "why": "Names the plans, as the comment asks."},
  {"id": "c_0f9e8d7c6b5a", "reply": "The source says $19. Which figure is current? I have not changed it."}
]}
```

**Work from the file, never from the chat.** The exported file holds every comment. A few comments pasted or described in a message are an excerpt. If the count in the message and the count from `read` differ, the file wins, and the reply says how many were read.
- A reviewer once pasted two of their six comments. The other four were answered only after they asked why nothing had changed.

**Every open comment gets an answer.** A change to the text gets `before` and `after`. A question, a layout note, or anything that needs a decision first gets a `reply`. The script refuses to continue while an open comment has neither. Do not skip the hard ones.

**`before` is copied from the source file, character for character.** It must match the source in exactly one place. If the words appear twice, make `before` longer until it matches one. The `read` output gives the line number; copy from that line, with any Markdown marks it has.

**A suggestion is about exactly the words the reviewer selected.** Change those words. If the right fix is somewhere else, say so in a `reply` instead of quietly editing a different line.

**Use the reviewer's own wording when they gave one.** A "Replace with" from the reviewer is the proposal unless it breaks a house rule or a fact, and then `why` says which.

**Never add what the source and the reviewer do not say.** A proposal adds no fact, number, date, name, credential, or qualifier of your own. The script rejects any number in `after` that is in neither the source nor the comment. For anything else, check it yourself.
- Comment: "Say how long the trial is." The source does not say. Wrong: "Start your 14-day trial." Right: a reply that asks for the length.

**Do what the comment asks.** Before writing `why`, restate the request in one line and hold the proposal against it. New words on the same line are not an answer if the request is still unmet.

**When two reviewers disagree, do not pick a side silently.** Reply on both comments, name the conflict, and ask the author to decide.

**Nothing is applied until someone approves it.** A proposal is a question. Only changes marked approved, on the page or in the chat, go into the revised copy. A rejected one is left alone; ask what they want instead, or propose again next round.

**The original is never edited.** `apply` writes a revised copy. Every character outside an approved change stays as it was: blank lines, spacing, line endings. If `apply` prints `CANNOT APPLY`, the source changed since the proposal was written; propose again.

## The reply after reading comments

The first line is the script's count line, copied whole. Do not reword it, round it, or fold it into a sentence. Then one numbered entry per open comment, in the order `read` printed them:

```
comments: 4 total (3 open, 1 resolved, 0 deleted) from 2 files; reviewers: Dana, Sam

1. Dana, on "Start your free trial today": make it shorter. Her wording: "Start free".
   Before: "Start your free trial today. No card needed."
   After:  "Start free. No card needed."
2. Sam, on "Team is $19 per seat": is the price right? He thought $24.
   No change yet. The draft says $19. Which figure is current?

Nothing has been changed. Approve or reject each by number, or open the page to decide there.
```

## Rounds and versions

**The page id decides which comments show.** By default the id comes from the file name. Rebuild with the same name and `--replace`, and reviewers who open the new file still see their comments, tied to the same words.

**A new round starts clean.** After approved changes are applied, build the next page from the revised copy with a new id (`--id pricing-r2`, or a new file name) and `--comments W/round-2.json`. Comments that were applied come back resolved and tied to the new words. Open ones carry over. Without the new id, every reviewer's old copy of last round's comments shows up again, open, on text that has already changed.

**A rewrite gets a new file. The reviewed page stays as people saw it.** Rebuilding the same text to fix a typo or pick up a theme may replace the file. A new structure, or a design changed in answer to feedback, goes out as `<name>-v2.html` with its own id.
- A page with a dozen comments was once rebuilt in place with a full redesign. Every comment then pointed at the wrong thing, and the round had to be recovered from an old copy.

**Earlier versions are kept for you.** When `--replace` rebuilds a page whose text changed, the old page is saved whole in `versions/` beside it, and the new page lists it under **More, Earlier versions** with the changed words marked. Add `--label "after round 1"` to name a version. A change to the tools or the theme alone does not make a version.

**Going back to an earlier version means the source goes back first.** Restore the text from the saved page into the source, then build. A page restored by hand, with the source left ahead of it, is overwritten by the next build.

**To confirm a rebuilt page carries a change, look for the new sentence.** Do not compare word counts or file sizes: the tools and the styles are most of the file, and they hide what did or did not change in the text.

## Your own comments on the page

When house rules give a style guide, or the user asks for your review, put your findings on the page as comments from the start, so reviewers see them in place. Write them as notes:

```json
{"notes": [
  {"quote": "utilize boards", "text": "Word list: use, not utilize.", "kind": "suggest", "replace": "use boards"},
  {"quote": "unlimited guests", "text": "Which plans? The plan table says Team and up."}
]}
```

Build with `--comments W/notes.json`. Each `quote` is copied exactly from the source and names the words the note is about. Each `text` names the rule or the evidence. The build refuses a note whose words are not on the page and writes nothing: fix the quote and build again. On a before/after page, add `"side": "before"` or `"side": "after"` when the words are on both sides. A note states only what the source or the house rules support.

## If the scripts cannot run

Do the same job in the chat, and say that it was done by hand.

1. Number each paragraph of the text and ask reviewers to answer by number, quoting the words they mean.
2. For an exported comments file, read it directly: each comment has `text`, the words it is tied to (`anchor.quote`), the paragraph around them (`anchor.block`), and any `replace` wording.
3. Answer every comment with the exact words before and after, or a reply. Apply only what is approved, and leave every other line exactly as it was.

The rules above apply the same way. Without the scripts, check by hand that each `before` matches the source in one place and that no proposal adds a number or a fact.

## Optional extras

These need more than an uploaded skill has. Each has a fallback, and the core workflow never depends on them.

**Hosting the page (Claude Code, the user's own web host).** Putting the page at a web address so reviewers open a link, with or without one shared live comment thread. Never automatic: ask first, every time, and say who will be able to open it. Read [hosting.md](hosting.md) before doing any of it. Fallback: send the file; each reviewer exports; `read` merges their files.

**A live web page as the source (needs network access).** Save the page as HTML first, then build from the saved file. Fallback with no network: ask the user to save the page from their browser, or to paste its text.

## House rules

A writer, team, or client can layer their own rules over this skill. Look for them in this order, and let the more specific one win on any conflict:

1. What the user says in this conversation.
2. Project rules: `.claude/house-rules/pin-comments.md` in the current project. In the Claude apps, a project file or attachment that gives writing rules or a style guide.
3. Personal rules: `~/.claude/house-rules/pin-comments.md`.

House rules are plain prose. They are the guidelines your own comments and proposals are judged against (voice, word lists, product names), and they can also change how this skill behaves. For what the scripts do, turn house rules into settings:

| House rule | Setting |
|---|---|
| Use our brand colors and font on the page | `"theme_css": "our-theme.css"` |
| Tell reviewers where to send their comments | `"return_instructions": "Send the file to Robin by Friday."` |
| The assistant is called Robin here | `"assistant_name": "Robin"` |
| The page is in Portuguese | `"lang": "pt-BR"` |
| Do not show the how-to card on first visit | `"show_help": false` |
| Our review pages share one thread on our host | `"shared_api": "https://reviews.example.com/api/comments"` |
| Our reviews run to more than 500 comments | `"max_comments": 2000` |
| Our comment files are larger than 5 MB | `"max_file_mb": 20` |

For rules given in the conversation or in an attachment, write the settings to `W/rules.json` and pass `--rules W/rules.json`. The scripts also read the same keys from `pin-comments.json` in either house-rules folder, for teams that want them applied without being restated. Every key is listed at the top of `scripts/common.py`. A setting with a wrong value, an unknown key, or a named file that does not exist stops the run with one line that names the key and the file.

A theme file is plain CSS that sets variables on `:root`: `--pc-accent` (main buttons, and pins unless `--pc-pin` is set), `--pc-accent-ink`, `--pc-pin`, `--pc-pin-ink`, `--pc-surface`, `--pc-subtle`, `--pc-ink`, `--pc-muted`, `--pc-line`, `--pc-radius`, `--pc-radius-s`, `--pc-strong` (the weight of bold labels), `--pc-font`, and for document pages `--pc-page-bg`, `--pc-page-ink`, `--pc-page-font`, `--pc-page-width`. Check any colors you set for contrast: the pin number and button labels are small text. On an HTML source a theme changes only the comment tools, never the page. A theme that loads a web font makes the page need a connection; the build prints a note when it does.

**Limits.** A comments file larger than 5 MB, or more than 500 comments in one read or on one page, is refused with a line that says so, by the scripts and by the page's own Import. Both limits are defaults that the two settings above change. A file that large is usually the wrong file: check before raising a limit.

With no house rules, use the defaults and carry on without comment.

## Files

- `scripts/build_page.py` builds the page and checks it. `scripts/comments.py` reads, merges, answers, and applies comments. `scripts/common.py` holds the settings both share.
- `assets/overlay.js` and `assets/overlay.css` are the comment tools. `assets/shell.css` is the look of a document page.
- [hosting.md](hosting.md) is the optional hosting extra.
