# Skills for writers and marketers

Skills are small instruction packs that teach Claude how to do one job the same way every time. These are the ones I use for my own writing and client work, cleaned up so anyone can install them.

Each skill works in the Claude apps (web and desktop) and in Claude Code.

## The skills

| Skill | What it does |
|---|---|
| [copy-slop-purge](plugins/writing/skills/copy-slop-purge) | Finds and removes the patterns that make a draft read as AI-written. A script flags known words and sentence shapes, then a second read catches what no word list can. |
| [before-after](plugins/writing/skills/before-after) | Puts proposed copy edits on one review page, each next to the current line with its reason. You approve, reject, or rewrite every line, then the approved ones are applied to a revised copy. |
| [edit-from-feedback](plugins/writing/skills/edit-from-feedback) | Revises a draft from reviewer comments with the smallest edits that answer them. Every change is marked in red, the earlier version is kept, and a table shows what was done about each comment. |
| [fact-check](plugins/writing/skills/fact-check) | Lists every checkable claim in a draft and checks each against primary sources. A claim counts as verified only with a quote from a source that says the same thing, and anything that could not be checked is named as unchecked. |
| [style-audit](plugins/writing/skills/style-audit) | Checks copy against your own style guide: terminology, product names, capitals, retired and banned terms, heading case, page titles and descriptions. A script finds every candidate with its file and line, then each one is judged in context, so a word that is right in one sentence and wrong in the next is never bulk-replaced. |
| [research-brief](plugins/writing/skills/research-brief) | Answers an open question from sources it reads in the session, never from memory. Each finding is marked found, reported, or inferred, with a confidence level, and a source log shows what was read, when, and the exact quote used. |
| [pin-comments](plugins/writing/skills/pin-comments) | Turns a draft or a saved web page into one review file that opens in any browser. Reviewers pin comments to exact words and send them back as a small file, then each comment gets a proposed change you approve before anything is applied. |
| [repurpose](plugins/writing/skills/repurpose) | Turns one finished piece into a plan of smaller ones: social posts, an email, a video script, slides, ad copy, each placed on a calendar. A script checks every draft against the source, so no number, quote, or handle appears that the original does not contain. |
| [blog-draft](plugins/writing/skills/blog-draft) | Writes a new blog post from a brief, notes, or an outline, shaped for its type: explainer, announcement, update, incident notice, release notes. A script checks the structure, the links, and the metadata, and fails any number or quote that is not in your notes. Gaps become visible placeholders, never guesses. |

More are on the way.

## Install in the Claude app (no terminal)

1. Download the skill's ZIP from the [zips](zips) folder. Click the file, then the download button.
2. In Claude, open **Settings > Capabilities** and make sure code execution is on. On a Team or Enterprise plan, an owner switches skills on for the organization first.
3. Open **Customize > Skills**, click **+**, then **Create skill**, then **Upload a skill**.
4. Pick the ZIP and switch the skill on.

Then ask for it in plain words: "Check this draft for AI tells."

## Install in Claude Code

```
/plugin marketplace add bnt21/skills
/plugin install writing@bnt21
```

The skills then run as `/writing:copy-slop-purge`, or whenever a request matches what a skill does.

## House rules

Every skill here is a general foundation. Your own rules sit on top of it: your product names, your banned words, your style guide, a client's voice.

Write them in a plain text file, in your own words, and the skill reads it before it starts.

- **For one project:** `.claude/house-rules/<skill-name>.md` inside the project folder.
- **For everything you do:** `~/.claude/house-rules/<skill-name>.md`.
- **In the Claude app:** add the file to a Project, attach it to the chat, or type the rules in the message.

When rules conflict, the more specific one wins: what you say in the chat, then the project's rules, then your personal rules, then the skill's defaults.

Example, `house-rules/copy-slop-purge.md`:

```
"Enhanced Mode" is a product name. Never flag it.
We write in US English.
Also flag: synergy, leverage, unlock.
```

## What runs where

The skills run inside your own Claude session. The core of every skill uses only Python's standard library and makes no network calls. A few skills have optional extras that do reach out, such as fetching a web page you name or writing approved edits back to your own Google Doc. Each one is marked in the skill and runs only when you ask for it.
