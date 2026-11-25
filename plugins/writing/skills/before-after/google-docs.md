# Google Docs (optional extra)

With this extra, the skill reads a Google Doc tab by tab and writes the approved lines back into the doc in red. It runs in Claude Code on your own computer. It does not run in the Claude apps, because it needs Node.js, your Google sign-in, and network access.

Without it, nothing is lost: paste the doc's text or export the doc as .docx, review it the usual way, and carry the approved changes over by hand from `revised/changes.md`.

## Contents

1. What you need
2. Set up, once
3. Use it
4. Rules for writing into a doc
5. What goes where
6. If something fails

## 1. What you need

- Python 3 and Node.js 18 or newer. Check with `python3 --version` and `node --version`.
- A Google account that can edit the docs you want reviewed.
- About fifteen minutes, once.

## 2. Set up, once

**Step 1. Install the Google library.** In a terminal, from this skill's folder (the one that holds SKILL.md):

```
cd gdocs && npm install
```

**Step 2. Get a sign-in client.** The skill reads and writes docs as you, so Google needs to know which app is asking. That is a small file called an OAuth client.

If your team already has one for this skill, ask for its `credentials.json` through a private channel, never in a chat or an email thread. Otherwise make your own in the Google Cloud console:

1. Turn on the Google Docs API: https://console.cloud.google.com/flows/enableapi?apiid=docs.googleapis.com
2. Open **Google Auth platform > Branding**: https://console.developers.google.com/auth/branding. Click **Get Started**, enter an app name and your email, and choose the audience:
   - **Internal** if your Google account belongs to an organization (Google Workspace). Only people in the organization can sign in. This is the better choice when you have it.
   - **External** with a personal Google account. The app starts in Testing status: add your own address as a test user under **Google Auth platform > Audience**. Google ends a Testing sign-in seven days after you grant it, so expect to repeat step 4 each week you use this.
3. Open **Google Auth platform > Clients**: https://console.developers.google.com/auth/clients. Click **Create Client**, set Application type to **Desktop app**, name it "before-after", and click **Create**.
4. Download the client's JSON file.

Save the file as `~/.config/before-after/credentials.json`. Create the folder if it does not exist.

**Step 3. Choose where sign-in files live (optional).** The default folder is `~/.config/before-after/`. To use another, put its path in `~/.config/before-after/config.json`:

```
{
  "google_auth_dir": "~/.config/before-after",
  "guidelines_files": ["~/Documents/style/docs-style-guide.md"]
}
```

`guidelines_files` is optional too: style guides listed here are read before every review, the same as house rules.

**Step 4. Sign in to Google.** Run this yourself in a terminal, from the skill's folder. Do not ask Claude to run it, and never paste a password, code, or token into a chat:

```
node gdocs/login.mjs
```

A browser tab opens. Sign in and allow access. The skill asks for Google Docs only, not Drive, Gmail, or anything else. Your sign-in is saved to `token.json` in the sign-in folder, readable only by you.

## 3. Use it

Give the doc's link as the source. As in SKILL.md, `S` is the full path of the skill's `scripts/` folder and `W` is the workspace folder:

```
python3 S/new_workspace.py W --source "https://docs.google.com/document/d/<id>/edit" --title "<page title>"
```

- The doc's tabs are listed in `W/dumps/index.json`. Each tab's text is in `dumps/<tab id>.txt`. In the edit spec, `tab` is that tab id.
- A paragraph with `red` above 0 in `dumps/<tab id>.json` is already a proposed edit sitting in the doc. Treat it as current copy.
- `"after_last": true` is not available for a Google Doc. Place a new line above an existing line, or put it in the page's `notes`.
- Build, review, and collect decisions exactly as in SKILL.md. The local server is the easy way here: every click is saved to disk and there is nothing to export.
- Preview with `python3 S/apply_decisions.py W`. The preview rehearses the whole write against the last read of the doc and prints `CANNOT APPLY` if any edit would not find its line exactly once. Show the list. On the reviewer's go-ahead, add `--go`.
- After writing, read the doc again (rerun the same `new_workspace.py` command on the same folder) so the next round anchors on the doc as it now stands.

Options for `apply_decisions.py`: `--trim` narrows each edit to the words that changed and writes them in regular weight, leaving the rest of the line untouched. `--no-boldfix` skips the bold-label pass described below.

## 4. Rules for writing into a doc

**Red means proposed.** Every approved change is written in red:

- a replacement, in place of the old words;
- a new line, as a normal paragraph above its anchor line;
- a removal, as the marker "[Proposed: remove this line]" where the line was, so the doc's owner makes the final cut;
- a move, as that marker where the line was plus the line itself at its new place.

**Nothing is written before the go-ahead.** The review page is where edits live until the reviewer has decided. Do not also edit the doc while the review is open.

**In a fresh copy of a tab, red marks only this round's changes.** When approved decisions are written into a new tab (a "v2" copy of an older one), every line carried over unchanged is black, even where the older tab had it in red. Afterwards, check both directions: each red paragraph maps to an approved or "your version" item, and no carried-over line has red text. A doc where old red and new red mix cannot be reviewed, because nobody can tell what changed this round.

**Bold labels (house rule).** Some copy docs open each bullet with a bold label sentence ("Fast setup. Connect in five minutes."). With `"gdoc_bold_first_sentence": true` in the house-rules settings, the write step re-bolds the first sentence of each changed line and leaves the rest regular. It is off by default, because most docs have no such convention.

## 5. What goes where

- The doc's text is copied to your computer and passes through Claude while it writes proposals.
- Your decisions stay on your computer.
- Only the lines you approve are written back to Google, and only to the doc you named.
- `token.json` lets anyone who holds it edit your Google Docs. Never share it, commit it to a repository, or paste it anywhere. If it leaks, remove the app at https://myaccount.google.com/permissions and run step 4 again.
- Plan files for a write are created in the system's temporary folder and deleted as soon as the write finishes.

## 6. If something fails

| Message | What to do |
|---|---|
| "Google Docs is an optional extra that is not set up here" | Run step 1. |
| "No OAuth client at ..." | Step 2: the `credentials.json` file is missing from the sign-in folder. |
| "Not signed in to Google yet" | Run step 4. |
| A sign-in that worked last week now fails | External apps in Testing status expire after seven days. Run step 4 again. |
| "CANNOT APPLY" in the preview | An edit's line is missing from, or repeated in, the last read of the doc. Read the doc again, fix the spec, and rebuild. Nothing was written. |
| "NOT FOUND" or "AMBIGUOUS" during a write | The doc changed after it was read. That tab's replacements were not written; new lines and earlier tabs may already be in. Read the doc again and rebuild. An edit that already landed no longer finds its line, so take it out of the spec. |
| "tab not found" | The tab was deleted or the doc id changed. Read the doc again. |
