---
name: repurpose
description: Turns one article, post, or announcement into a thread, social posts, a LinkedIn post, an email, a video script, slides, or ads, on a calendar. Use to repurpose, amplify, or turn a piece into posts.
---

# Repurpose

One finished piece (a blog post, an article, a case study, a talk transcript, a newsletter issue) becomes a plan of smaller pieces: social posts, a LinkedIn post, an email, a short video script, a slide outline, glossary entries, a help article outline, ad copy, and outreach templates. Each one carries a single idea from the source, is written for its own channel, and makes sense to someone who never saw the original.

This skill plans and drafts. It never posts, schedules, or sends anything.

## What comes in, what goes out

**In.** The source piece as pasted text or an attached file. A link works only where the session can open web pages (see Optional extras). Also useful when the user has them: the publish date, the accounts that will post, a brief or distribution notes, and house rules.

**Out.** A report in the chat and two files, where `name` is the first words of the source's title:

| File | What it is |
|---|---|
| `name-plan.csv` | One row per piece: when, who posts, format, idea, hook, draft, counts, status. Opens in any spreadsheet. |
| `name-plan.md` | The same plan as tables, with every draft in full below them. |

In Claude Code, write the files in the current folder or the one the user names. In the Claude apps, hand them back as files.

## Workflow

- [ ] 1. Load the house rules, if any (see House rules below).
- [ ] 2. Get the source. If none was given, ask for it: pasted text, a file, or a link. Save its text as a file in the system's temporary folder, never in the user's project. Note the title, the author, the publish date, and every link and call to action in it.
- [ ] 3. Look for an earlier plan for this same source: in this conversation, in the folder, or in the tracker the house rules name. If there is one, ask whether to update it. Never make a second plan beside the first.
- [ ] 4. Look for a brief or distribution notes for this piece. If the user supplied one, start from its accounts, angles, and ideas. They are a starting point, not a limit.
- [ ] 5. Read the source for its distinct ideas and show them as a table (see Reading the source).
- [ ] 6. Go through the format checklist in [formats.md](formats.md). Each format gets a row or a skip with its reason.
- [ ] 7. Plan the social series: the anchor first, then one pattern per idea (see The social series and [posts-and-ideas.md](posts-and-ideas.md)).
- [ ] 8. For a full plan, add engagement ideas and bigger ideas, and put every engagement idea through the audience-safety gate ([posts-and-ideas.md](posts-and-ideas.md)).
- [ ] 9. Place the dated rows on the calendar (see The calendar).
- [ ] 10. Write the drafts the request calls for (see Writing rules).
- [ ] 11. Check every draft for AI-sounding prose, and every hook and title too. A plan with no drafts still gets this step, on its hooks and titles (see The check for AI-sounding prose).
- [ ] 12. Write the plan file and run `scripts/plan.py build` (see Running the script). Fix every `problem:` line and read every `look again:` line, then run it again until it passes.
- [ ] 13. Deliver the files and the report (see Output). Delete the temporary files by their full paths.

Steps 5 to 13 happen in one turn. Show the ideas table, then carry on. Stop after step 5 only when the user asked to approve the ideas first, or the house rules say to.

### How much to make

| The request | Make |
|---|---|
| "Repurpose this," "amplify this," "get more out of this post" | The full plan: the whole checklist, 8 to 15 short social posts, 3 to 5 engagement ideas, 4 to 6 bigger ideas, and a draft for every row marked produce now. |
| Names its formats ("turn this into a thread and an email") | Those formats only, drafted. Set the checklist to them (`"settings": {"formats": [...]}` in the plan file) and add nothing else. |
| "What could we make from this?", "give me a plan" | The checklist and the calendar with a hook on every row. No drafts. The hooks and titles still get the check for AI-sounding prose. |

Fewer pieces is right when the source has fewer distinct ideas. Never pad a plan by saying one idea again in new words.

## Hard rules

1. **Never invent a claim.** Every fact, number, name, date, price, and capability in a derivative is in the source, or the user gave it in this conversation. A short format tempts a rounder number or a bigger promise. Do not round, do not upgrade, do not fill a gap. When a piece needs a detail the source lacks, leave it out or write a bracketed placeholder (`[PRICE]`) and list it under what needs the user.
   - Source: "In our March pilot, 212 of 240 accounts imported with no manual fixes."
   - Invented: "Nearly 90% of customers import with zero errors." A different number, a wider group, and a stronger claim.
   - Faithful: "212 of 240 pilot accounts imported with no manual fixes."
2. **A quotation is copied exactly or not used.** Same words, same speaker, same role as the source gives. Never tidy a quote to fit a character limit. Use a shorter part of it, or paraphrase without quotation marks.
3. **Each piece stands alone.** The reader has not seen the source and may never click. No "as we covered in the post," no "the three changes" without saying what changed. A post that says only "new article, link below" has no idea in it. State the idea. The link is an extra.
4. **One idea per piece.** A post that carries three ideas carries none. The ideas table decides what each row is about.
5. **A different angle for each channel, never a reformat.** Two accounts covering one source answer different questions. If one post can be recognized as a variant of another, rewrite it.
6. **Never guess a name.** No handle, hashtag, customer, or partner appears unless the source or the house rules give it. Name no competitor the source does not name. Compare against a category ("spreadsheets," "the manual way"), not a company.
7. **Tone follows the source.** A serious source (an outage, a security notice, a price rise, a correction) gets no jokes, no giveaway, and no engagement ideas.
8. **Every format is judged and every skip has a reason.** "Skipped: glossary. The post introduces no new terms." A format left out without a word looks like one that was forgotten.

## Reading the source

Read the whole piece before planning anything. Pull out the items below and give each an id (A, B, C). Every row in the plan carries exactly one of them.

| What to find | Meaning | Usual count |
|---|---|---|
| The main point | The one thing the source announces or argues | 1 |
| Supporting points | Parts, capabilities, or reasons under the main point | 3 to 8 |
| Audiences | Who it speaks to, as the source or the house rules name them | 1 to 4 |
| Scenarios | Concrete situations or examples it describes | 2 to 5 |
| What makes it different | Stated without naming anyone the source does not name | 1 to 4 |
| Quotable lines | Sentences that hold up alone, with who said them | 2 to 5 |
| Numbers and results | Each with what it measures | as found |
| Calls to action | What the source asks the reader to do, with its link | 1 to 3 |
| Products or services | Named in the source | 1 to 4 |
| New terms | Words a reader may need defined | 0 to 5 |
| Angles for specific audiences | For each audience, the worry or gain the source speaks to, if it does | 0 to 5 |
| A byline | Is this one named person's opinion or analysis? | 0 or 1 |

The counts describe a typical article, and a source with two supporting points has two: never stretch what is there to reach a count.

Then match each idea to the formats that suit it, using the table at the top of [formats.md](formats.md).

## The social series

Full rules, the post patterns, and the angle for each kind of account are in [posts-and-ideas.md](posts-and-ideas.md). The rules that are checked on every plan:

- **The anchor goes first.** One thread on the main account on publish day, carrying the main point. If a second account is posting, its lead post follows the same day or the next.
- **One pattern per idea, each pattern at most twice.** Give each idea the pattern whose "fits when" line it meets.
- **No two posts share a hook.** Not the same opening words, and not the same move (five posts that each open with a question).
- **Media only where it adds something.** Text only is fine and is the usual case. For a video, say what it shows. Never suggest an image to fill a column: write `None`.
- **With two accounts, report the split** and why (see the angle table in [posts-and-ideas.md](posts-and-ideas.md)).

## The calendar

Day 0 is the day the source is published. Give each dated row a `day`: 0 for publish day, 3 for three days later, -7 for a week before. With a publish date, the files show real dates. Without one, they show the windows below.

| Window | What goes here |
|---|---|
| Day 0 | The anchor thread on the main account |
| Day 0 to 1 | The second account's lead post, and one or two supporting posts |
| Week 1 | Explainers, scenarios, the first engagement idea |
| Week 2 | Quotes, partner and community angles |
| Weeks 3 to 4 | Polls and challenges, and a fresh angle on the strongest idea |

Spacing:

- Spread the rows across the window. A plan with everything on day 0 buries its own posts.
- One piece per account per day. Publish day may carry the anchor and one more.
- Do not put the same idea in two slots in a row on one account. Put another idea between them.
- A plan of eight or more posts runs at least two weeks.
- A source about an event is dated from the event: two to three weeks before, one week before, and the day itself.
- Pieces that take time to produce (a video, a slide outline, a help article) get a priority. They get a date only when the user asks for a production schedule.
- **An older source is brought back, not launched.** When the source was published more than about two weeks ago, day 0 is the day the series starts (set `day0` to that date), not the publish date. No draft calls the work new, "just shipped," or "this month." Ask the user to confirm that the facts, names, and links still hold, and list that first under what needs them.

Each row is marked **produce now** (high relevance, low effort, tied directly to the source) or **produce if resourced** (worth it, but needs more work or other people). Lean toward making a piece unless there is a clear reason to skip it.

## Writing rules

- **Follow the house voice and word list** when house rules give them. Read those before drafting, strategy and angle first, mechanics second.
- **The claim goes up top.** In a short post the main post makes the claim, and the proof and the link go in the reply. The default is to keep links out of the main post on X. House rules can change that.
- **Count the way the platform counts.** Limits are in [formats.md](formats.md), and the script recounts every draft.
- **No hype.** Not "revolutionary," not "next-level." Say what the thing does.
- **Say what it does, not what it is not.** "Imports run overnight" is stronger than "no more manual imports, no more waiting, no more errors."
- **No em dashes** (house rules can allow them). Active voice. One call to action per piece.
- **No engagement bait.** Nothing that asks for a like or a repost in exchange for agreement.
- **Emoji and hashtags only with a purpose.** Few or none is the default. Never a generic hashtag, and never one that was not given.
- **Titles and labels in the plan are copy too.** The row title, the hook, and the notes get read by everyone downstream and reused in later documents. They pass the same checks as the drafts.

## The check for AI-sounding prose

Short pieces written fast pick up AI habits, and a one-line post gets no exemption. Every draft is checked before the build. So is every hook and title, because they are copy too. In a plan with no drafts, the hooks and titles are all the copy there is, and they get the same check: save them one per line to a file in the temporary folder and check that file.

- If the `copy-slop-purge` skill from this plugin is installed (it is in the list of available skills), run it in fix mode on the drafts, the hooks, and the titles. Do not swap it for a reread by hand, in a plan with drafts or in one without.
- If it is not installed, reread each draft, hook, and title for these and rewrite any that appear: a denial set up to be knocked down ("This isn't a tool. It's a partner."), a short dramatic closing line, a windup such as "It is worth noting that," three parallel items or sentences in a row, a sentence that ends on a tacked-on "-ing" clause ("...making it easier than ever"), a list where every bullet is a bold label and a sentence, a synonym swapped in to avoid repeating a noun, emphasis words such as "truly" and "fundamentally," em dashes, and a paragraph that opens with "So," or "Now,".

A word scanner passing is not enough: the patterns above get past word lists, so the reread happens every time. If a draft is changed after the check, check that draft again. Say in the report which check ran and what it changed, or that it found nothing.

## Running the script

`scripts/plan.py` is in this skill's folder. Run it by its full path. Write the plan as `plan.json` in the system's temporary folder, next to the source text. Every field is listed at the top of the script (its first 80 lines; there is no need to read further). In short:

```json
{
  "title": "How we cut onboarding from two weeks to two days",
  "day0": "2026-03-02",
  "ideas": [{"id": "A", "kind": "main", "idea": "Onboarding now takes two days, down from two weeks."}],
  "items": [
    {"format": "x-thread", "idea": "A", "account": "@northwind", "pattern": "announcement", "day": 0,
     "priority": "now", "hook": "How long should a first invoice take?",
     "draft": ["First post.", "Second post.", "Third post."],
     "reply": "The full write-up: https://example.com/onboarding", "media": "None"}
  ],
  "skipped": [{"format": "glossary", "reason": "The post introduces no new terms."}]
}
```

The shape of `draft` depends on the format. Leave `draft` out of a row that is planned but not written.

| Format | `draft` is |
|---|---|
| `x-post`, `linkedin-post` | The text |
| `x-thread` | A list of posts |
| `email` | `{"subject", "preview", "body", "from"}` |
| `short-video` | The script, one beat per line, each starting `[VISUAL]`, `[SPOKEN]`, or `[ON-SCREEN TEXT]` |
| `slides` | A list of `{"title", "bullets", "notes"}` |
| `glossary` | `{"term", "definition", "example", "status"}`, where status is `new` or `update` |
| `help-article` | `{"title", "prerequisites", "sections"}` |
| `ad` | `{"headline", "body", "visual"}`, plus `"platform"` when one is named |
| `outreach` | `{"connection": [...], "follow_up": [...], "email"}` |
| `engagement` | No draft. The row has `category`, `description`, and `mechanic` |
| `big-idea` | No draft. The row has `category`, `description`, `connection`, `effort`, `priority` (P1 to P3), and `assets` |

A row with a `pattern` is a social post. A row with a `day` is on the calendar.

```
python3 <skill folder>/scripts/plan.py build plan.json --source source.txt --out <folder for the files>
```

Always pass `--source`. With it, the script checks each draft against the source and fails on a number, a quotation, or a handle that is not there. It also recounts every draft against its limit, and checks hooks, patterns, the checklist, the calendar, and the engagement ideas.

- `problem:` lines block the build. Fix the plan and run it again.
- `look again:` lines do not block. Each names something to reread: a count outside its default, two pieces on one day, an idea nobody used. Fix it or be ready to say why it stands.
- A number the user confirmed in the conversation goes in that row's `"confirmed"` list. Use it only for that.
- `python3 <skill folder>/scripts/plan.py count x-post draft.txt` counts one draft the way the platform does. `plan.py limits` prints every limit in force.

Exit code 0 means the files were written. 1 means the plan has problems and nothing was written. 2 means the script could not run, with the reason on one line.

## Output

Hand back the files. In the chat, give the report:

```
Plan for "How we cut onboarding from two weeks to two days": 9 social posts, 3 engagement ideas, 4 bigger ideas.
Formats made: thread, short posts, LinkedIn post, email, short video script, ad copy.
Skipped: glossary (one new term, not two), slides and outreach (no sales audience), help article (no product steps in the post).

Needs you
- Row 6 quotes Priya Nair. Confirm she is happy to be quoted on social.
- The ad needs a trial length. The post does not give one, so the draft says [TRIAL LENGTH].

Ideas found
| Id | Kind | Idea |
...

Calendar
| # | When | Account | Format | Idea | Hook | Count |
...

Split: 4 posts on the company account, 5 on the product account (a product piece).
Runs: day 0 to day 24.
AI-sounding prose: checked by hand, two closing lines rewritten.
Not checked: whether the glossary already defines "clean-start import." It could not be seen from here.
Files: how-we-cut-onboarding-plan.csv, how-we-cut-onboarding-plan.md
```

- Lead with what the user has to decide, confirm, or supply.
- Include the ideas table. It is how the user checks that the source was read right.
- Name every skipped format with its reason.
- Say what could not be checked.
- When the chat is the only place to deliver, paste the drafts in full after the calendar.
- End with the report. Do not end with an offer to do more.

## If the scripts cannot run

Do the same job in the chat, and say that the checks were done by hand.

1. Write the ideas table, the calendar table, and the skipped formats as Markdown tables, then the drafts in full.
2. Count every draft against its limit yourself. On X, count any link as 23 characters and any emoji as 2.
3. Go through the checks one by one: every number, quotation, and handle is in the source; no two hooks match; no pattern is used more than twice; every format has a row or a reason; the rows are spread over the calendar; every engagement idea passed the safety gate.
4. For a file to keep, give the calendar as comma-separated text the user can save as `.csv`. Say that the counts were made by hand and may be off by a character or two.

## Optional extras

These need more than an uploaded skill has. Each has a fallback, and the core workflow never depends on them.

**A link as the source (needs web access).** When the session can open web pages, read the page and take the article text, title, author, date, and links. If it comes back with very little text, the page builds its text in the browser. Fallback: ask for the text pasted in, or the page saved as a file.

**A Google Doc or other cloud document as the source (needs a document connector).** Read it through the connector. Fallback: ask for the text pasted in or the document exported as a file.

**Writing the plan into a spreadsheet (needs a spreadsheet connector).** Rows can go straight into the user's own sheet or tracker. This reads and writes the user's spreadsheet through their sign-in. See [spreadsheet.md](spreadsheet.md). Fallback: the CSV file, which any spreadsheet can import.

**Checking an existing glossary or help center (needs web access or the user's content list).** Fallback: mark each proposed term or article as unchecked, and say so in the report.

## House rules

A writer, team, or client can layer their own rules over this skill. Look for them in this order, and let the more specific one win on any conflict:

1. What the user says in this conversation.
2. Project rules: `.claude/house-rules/repurpose.md` in the current project. In the Claude apps, a project file or attachment that gives writing rules or a style guide.
3. Personal rules: `~/.claude/house-rules/repurpose.md`.

House rules are plain prose. They can name the accounts and their voices, give the word list, replace the post patterns with the team's own formulas, add or drop formats, name audiences and what each cares about, add to the audience-safety list, say where finished plans are tracked, or ask to approve the ideas table before anything is planned. For the checks the script runs, turn them into settings:

| House rule | Setting |
|---|---|
| We only make threads, LinkedIn posts, and emails | `"formats": ["x-thread", "linkedin-post", "email"]` |
| Our handles are @northwind and @northwindapp | `"handles": ["@northwind", "@northwindapp"]` |
| Keep short posts under 200 characters | `"limits": {"x_post_target": 200}` |
| The product account's posts stay under 200 | `"account_targets": {"@northwindapp": 200}` |
| Our account can post long posts | `"limits": {"x_post": 4000}` |
| Links may go in the main post | `"link_placement": "any"` |
| Em dashes are fine | `"em_dash": "allow"` |
| Also flag: synergy, unlock | `"also_flag": ["synergy", "unlock"]` |
| A pattern may be used three times | `"pattern_max": 3` |
| Two posts a day per account is fine | `"per_account_per_day": 2` |

Rules given in the conversation go in the plan file under `"settings"`. The script also reads the same keys from `repurpose.json` in either house-rules folder, for teams that want them applied without being restated. Every key is listed at the top of `scripts/plan.py`.

With no house rules, use the defaults and carry on without comment.
