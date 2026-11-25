---
name: blog-draft
description: Writes a new blog post from a brief, notes, or an outline, with its metadata. Use to write a blog post about X, draft the announcement, turn an outline into a post, or write release notes.
---

# Blog draft

Turns a brief, a set of notes, or an outline into a near-final blog post: the right shape for its type, a headline and opening that earn the read, every fact traced to the material the user gave, and the publishing metadata beside it. Where the material has a gap, the draft carries a visible placeholder and the gap is listed for the user. It never fills one with a plausible guess.

This skill writes and checks. It never publishes anything.

## What comes in, what goes out

**In.** The brief, notes, outline, transcript, or source documents, as pasted text or attached files. A link or a cloud document works only where the session can open one (see Optional extras). Also useful when the user has them: who the post is for, the publish date, the author, and house rules.

**Out.** The post in the chat, the metadata block, a short report, and two files named after the post's URL slug:

| File | What it is |
|---|---|
| `slug.md` | The post in Markdown, with the metadata at the top. Static-site tools and many editors read it as is. |
| `slug.html` | The post as one clean, self-contained page. Open it, select all, copy, and paste into a document editor or a CMS. It loads nothing from the internet. |

In Claude Code, the files go in the folder the user names. When they name none, the files go in a folder called `blog-drafts` in the project, never loose in the project folder. In the Claude apps, hand them back as files. Working files (the draft being checked, the saved notes) go in the system's temporary folder, never in the user's project, and are deleted by their full paths when the job is done.

## Workflow

- [ ] 1. Load the house rules, if any (see House rules below).
- [ ] 2. Settle the post type, the reader, and the one point, and say all three before writing (see Before writing).
- [ ] 3. Gather the source material and save it as one text file in the temporary folder. If the material does not say what happened, ask for it now, in one message. Otherwise carry on and mark each gap with a placeholder (see Source material).
- [ ] 4. For a roundup of many items, rank the items before drafting ([post-types.md](post-types.md), Periodic update).
- [ ] 5. Take the shape for the type from [post-types.md](post-types.md): tone, title pattern, opening, section order, length, close.
- [ ] 6. Write the title, the opening, and the draft, following [writing-rules.md](writing-rules.md).
- [ ] 7. Write the metadata block ([metadata.md](metadata.md)).
- [ ] 8. Save the draft with its metadata block as a file in the temporary folder and run `scripts/post.py check` (see Running the script). Fix every `problem:` line. Read every `look again:` line and fix it or be ready to say why it stands.
- [ ] 9. Check for AI-sounding prose: run the `copy-slop-purge` skill on the draft when it is installed, and the reread by hand only when it is not (see Closing checks).
- [ ] 10. Check the facts: run the `fact-check` skill on the draft when it is installed, with the saved source as its supplied source, and the comparison by hand only when it is not.
- [ ] 11. Read the headings as a set, then run the weak-section pass.
- [ ] 12. If any check changed the draft, run `post.py check` again. Then run `post.py build`.
- [ ] 13. Deliver the post, the metadata, the files, and the report (see Output). Delete the temporary files by their full paths.

Steps 2 to 13 happen in one turn. Stop to ask only when step 2 or step 3 says to.

## Before writing: type, reader, point

State these three in one or two lines before the draft, so the user can correct a wrong read early.

**The type.** One of the eleven below. Each has its own tone, shape, and length in [post-types.md](post-types.md).

| Type | Use for | Default length |
|---|---|---|
| `explainer` | The standard post: an explainer, a how-to, a technical deep dive | 800 to 2,000 words |
| `product-update` | A new feature or version, for the people who use the product | 800 to 1,500 |
| `announcement` | Company news: a partnership, a hire, funding, an acquisition | 500 to 1,200 |
| `launch` | A launch, relaunch, or redesign being shown off | 250 to 400 |
| `periodic-update` | A monthly, quarterly, or yearly roundup | 1,200 to 4,000 |
| `incident-notice` | A security or incident notice the reader has to act on | 300 to 450 |
| `incident-report` | The full account after an incident | 1,500 to 3,500 |
| `release-notes` | A version release for a technical or community audience | 400 to 2,000 |
| `opinion` | A bylined argument about news or a trend | 700 to 1,500 |
| `recap` | An event, community, or project recap | 500 to 1,200 |
| `transcript` | A talk, an interview, or a speaker's script published in that person's own words | Never longer than the source |

The lengths are working defaults, and house rules or the user can change them. A post that says everything in fewer words is finished. When a draft comes in under its range, deliver it short and say so. Never add a staged example, a paragraph, or a sentence to reach a count.

When the material is a talk, an interview, a speaker's script, or anything else that will be published as one person's own words, the type is `transcript`, whatever the subject. It has its own rules (hard rule 3 below), and the script enforces them.

**The reader.** Who it is for, in a few words, and what they already know. "Finance leads at small firms who have never used the product" writes a different post from "current customers."

**The one point.** One sentence the reader should be able to repeat afterward. If the material makes two points of equal weight, say so and pick the one the brief leads with.

When the request leaves the type or the point open, ask one question and give a recommended answer ("This reads as a product update for current customers. Shall I write it that way?"). When the material makes them clear, state them and carry on. Never ask more than one question before drafting unless facts are missing (next section).

## Source material and what never gets invented

Save everything the user gave (the brief, the notes, pasted documents, and any fact they state in the conversation) into one text file. That file is the source. The script checks the draft against it.

**When there is not enough to write from.** Ask before drafting only when the material does not say what happened. A post about the user's own news (an announcement, a product update, release notes, an incident, a recap, a periodic update) cannot be drafted from a topic alone: "announce our new app" with no detail gets one message asking for what that type needs (what it is, when, who it affects, what the reader should do, any real quote or figures).

When the material does say what happened, draft now, however thin it is. Mark each gap with a placeholder and list the gaps under "Needs you." A draft with five placeholders is more use than five questions, and a doubt about the material (a date that looks past, a term that is not explained) is a "Needs you" line, not a reason to stop. An explainer or an opinion on a general subject can be drafted from a topic: write the argument and the structure, and put a placeholder wherever a specific fact would go.

### Hard rules

1. **Never invent a fact.** Every number, date, price, name, result, capability, and customer in the draft is in the source material, or the user confirmed it in this conversation. Where the post needs a detail the material lacks, write a placeholder in capitals and square brackets and list it under "Needs you":
   - `[SOURCE NEEDED: what is missing]` for a fact or a figure
   - `[QUOTE NEEDED: who, about what]` for a quotation
   - `[LINK NEEDED: what it should lead to]` for a page whose address is not known or not live yet
   - `[IMAGE]` on its own line under the title, for the cover. Further image placeholders go only where the notes name an image (a screenshot of the pricing page, a diagram of the flow), and never more than one in a section. When the notes only say that images will follow, keep the cover placeholder and say in the report where the others would fit.
2. **What the product, the company, or its customers do is a fact too.** A sentence that says what the user's own product does, what happens inside it, or what its users go through comes from the notes, like any figure. General knowledge is worded as general: it is about things of that kind, it says "can" or "often," and it does not speak for this product. Where the post needs the product-specific sentence and the notes do not give it, write `[SOURCE NEEDED: what happens when ...]`.
   - Notes: "The check shows unmatched columns before the import starts."
   - Invented, and it reads as a fact about the product: "Imported as is, a file like that puts your data in the wrong field, and nobody notices until a report looks off."
   - General, and allowed: "A mismatched column can land data in the wrong field."

   Two tests for any sentence the notes did not supply. Could it run unchanged in a post about some other company's product? If it only makes sense about this one ("the import looks like it worked," "the check runs first"), it is a claim about this product. Does it say why the product works the way it does ("That's why the check runs before the import")? The reason is the company's to give, so it is a fact too. The same holds inside a staged example and in a line about how long something takes or how easy it is.
3. **In a person's own voice, the words stay theirs.** A post of type `transcript` keeps the speaker's sentences and the speaker's or the slides' headings. Cut only filler, greetings, and false starts. Add no sentence in the speaker's voice: no new opening, no example, no bold summary line, no call to action. If the post needs a bridge or a closing step, write a `[SOURCE NEEDED: ...]` placeholder or list it under "Needs you." The cleaned post is never longer than the source. The full rules are in [post-types.md](post-types.md), Transcript.
4. **A quotation is copied exactly or not used.** Same words, same speaker, same role. Never write a quote for a real person and place it in the post. If the user asks for a suggested quote to send for approval, put it in the report under "Needs you," marked as a suggestion, and leave the placeholder in the post until they confirm it.
5. **No invented customers, stories, or scenes.** A staged example is allowed once per post and is marked as hypothetical ("Let's say you run a two-person studio"). It never names a real company or cites a result, and inside it the product does only what the notes say it does.
6. **Keep the hedge.** If the source says "one of the first," the draft says "one of the first," never "the first." Add no claim of being first, only, fastest, or rare that the source does not make in those words.
   - Source: "one of the first structured workshops for the new tool."
   - Invented: "the first time outside developers built with the tool."
7. **Drop the modifier nobody can back.** "Audited," "certified," "industry-leading," and "trusted by" are claims. If the source does not support the word, it comes out.
8. **Use the figure that can be checked.** When the notes give a higher number than any public source supports, use the public lower bound ("more than 1,000 teams") and ask whether the larger figure is cleared.
9. **Do no arithmetic on the source's figures.** Do not convert, total, round, or derive a new figure. "14 working hours" does not become "about two working days," "212 of 240" does not become a percentage, and two dates do not become "two weeks later." If a derived figure would help the post, propose it under "Needs you" and leave it out.
10. **Claim only what the design guarantees.** "Cannot happen" is stronger than "is less likely." Match the wording to what the source says the thing does.
11. **Name who said it.** If one party made a claim and others repeated it, write "the vendor said," never "researchers have found."
12. **The brief is direction, and its phrasing is the default.** When the brief says "close with what this shows about the product" or calls something "the most ambitious entry," follow it, wording included. Do not paraphrase the brief's own phrases into different ones.
13. **Private performance data shapes the angle and stays out of the post.** Ad results, open rates, and sales figures the user shares to guide the angle are never quoted in the draft unless the user says they are public.

Explaining in general terms how things of this kind work is writing, as long as it is worded as general. A specific figure, date, name, ranking, or study is a fact, and so is anything said about this product or this company. Each needs the source or a placeholder.

## Writing the post

[writing-rules.md](writing-rules.md) has the full rules with examples. The ones that decide whether a draft is usable:

- **The title is a claim, never a label.** "Invoices now import overnight" tells the reader something. "Product update: import" does not. Lead with what the reader can now do or the question the post answers, not with a version number. The version goes in the body.
- **The opening says what happened or what the reader gets,** in one or two sentences, with no preamble and no link. A link in the opening sends the reader away before the post has started.
- **Benefit before mechanism.** Say what a feature means for the reader, then how it works. Every feature mention closes with its benefit. A walkthrough that arrives before the reader knows why they would want it reads as instructions nobody asked for.
- **Plain language for hard subjects.** Spell out a term before its acronym: "service level agreement (SLA)," then "SLA." Define a piece of jargon in a clause the first time it appears, or cut it.
- **Headings carry the argument.** Read alone, in order, they should tell the story of the post. A heading states what the section concludes, not what it contains.
- **Each page is linked once,** on its first mention after the opening, and a source link goes to the original (the company's own post, the paper, the filing), never to an outlet reporting on it.
- **The close adds something.** It does not summarize the post. It ends with one concrete next step and its link.
- **Contractions, active voice, no hype, no em dashes.** House rules can change any of these.

## The metadata block

Every draft carries these six fields, written as the first lines of the draft file. Details and examples are in [metadata.md](metadata.md).

| Field | What it is | Default length |
|---|---|---|
| `title` | The title as search results show it. Same as the headline unless the headline runs long. | 60 characters or fewer |
| `description` | One checkable fact and what it means for the reader. | 110 to 155 characters |
| `slug` | The last part of the address: lowercase words joined by hyphens. | 6 words or fewer |
| `excerpt` | The line a blog index or an email shows. It makes the reader want the post and does not summarize it. | 300 characters or fewer |
| `tags` | The site's existing tags that fit. | 1 to 5 |
| `image_alt` | What the cover image shows. If the image has words on it, those words come first. | 150 characters or fewer |

These lengths are defaults, not platform rules. Google publishes no character limit for a title or a description and cuts both to fit the screen (Google Search Central, read November 2026). House rules can change every limit, add fields (author, a brief for the cover image, a status), and rename the labels.

The metadata is finished copy. It holds no notes to the user: questions go in the report.

## Closing checks

Run all four, in this order, on every draft of any length. A short post gets no exemption, and the report names the skill that ran each check.

**1. AI-sounding prose.**

- If the `copy-slop-purge` skill from this plugin is installed (it is in the list of available skills), run it in fix mode on the draft, the title, and the metadata. Do not swap it for a reread by hand.
- If it is not installed, reread every line for these and rewrite any that appear: a denial set up to be knocked down ("This isn't a tool. It's a partner."), a short dramatic closing line, a windup such as "It is worth noting that," a sentence whose only job is to announce the next one ("Here's the thing"), a sentence added after the point has landed to say why it matters, three parallel items or sentences in a row, a sentence that ends on a tacked-on "-ing" clause ("...making it easier than ever"), a list where every bullet is a bold label and a sentence, a synonym swapped in to avoid repeating a noun, emphasis words such as "truly" and "fundamentally," and a paragraph that opens with "So," or "Now,".

A flag asks a question. A word that does real work in a named author's voice can stay, with the reason given in the report.

**2. Facts.**

- If the `fact-check` skill from this plugin is installed (it is in the list of available skills), run it in check mode on the draft with the saved source material as its supplied source. Do not swap it for a comparison by hand, however short the post. Fix what it finds from the source. A claim it cannot verify becomes a placeholder or goes under "Needs you." Do not present its result as stronger than it is: without web access, it can only check the draft against the material.
- If it is not installed, compare every claim with the source by hand: each number (the script has already done these), each name and title, each date, and each claim about another company. List what could not be checked.
- Either way, finish with this pass by hand: list every sentence that says what the product does, what happens inside it, or what its users go through, and find each one in the notes. A sentence that is not there is reworded as general, replaced by a placeholder, or cut (hard rule 2).

For a post that recounts something that happened at another organization, every claim about it carries its own link to the best source ([writing-rules.md](writing-rules.md), Claims about other organizations).

**3. The headings as a set.** `post.py check` prints the title and headings by themselves. Read only those lines. They should tell the post's argument in order, each state a conclusion, match in form, and repeat no distinctive word between neighbors. Fix any that read as labels ("Overview," "Features," "Conclusion").

**4. The weak-section pass.** Score the draft from 1 to 5 on five things: it is grounded in what this organization did or knows (a competitor could not publish it with the name swapped); every feature closes with a benefit; the voice holds (no hype, no AI habits); the structure fits the type; every paragraph would be missed if cut. When house rules give a word list, add a sixth: the terms are right. Any 1, or two scores of 2, means rewriting only the weak sections, at most twice. Details are in [writing-rules.md](writing-rules.md), The weak-section pass. The scores go in the report, never in the files.

If a check rewrites a line, the earlier checks run again on that line, and `post.py check` runs again on the draft.

For a `transcript` post, checks 1 and 4 change nothing in the speaker's sentences. Report what they found and leave the words to the speaker.

## Running the script

`scripts/post.py` is in this skill's folder. Run it by its full path, with the user's project as the working folder (or name the project with `--project <folder>`) so project house rules load. The draft format and every setting are listed at the top of the script (the comment block that ends at line 76; there is no need to read further). In short, the draft file is the metadata block between two lines of three dashes, then the post in Markdown:

```
---
type: announcement
title: Northwind imports your invoices overnight
description: Import now runs overnight. In the March pilot, 212 of 240 accounts needed no manual fixes at all.
slug: overnight-invoice-import
excerpt: New customers used to wait two weeks to send a first invoice. Here's what changed.
tags: product, onboarding
image_alt: Import runs overnight title with visual of a spreadsheet turning into an invoice
---

# Northwind imports your invoices overnight

[IMAGE]

The post.
```

```
python3 <skill folder>/scripts/post.py check draft.md --source notes.txt
python3 <skill folder>/scripts/post.py build draft.md --source notes.txt --out <folder for the files>
python3 <skill folder>/scripts/post.py types
```

- Always pass `--source` with the saved material (repeat it for several files). The script then fails the draft on any number or quotation that is not in the material. When the user confirms a figure in the conversation, add it to the source file and run again. Pass `--no-source` only when the user gave a topic and no material: the script then lists every number for the report and refuses any quotation.
- For a post of type `transcript`, the script compares every sentence and every heading with the source. A sentence with no close match, a heading that is not a slide title or the speaker's own phrase, and a post longer than its source are `problem:` lines. A sentence that is partly reworded is a `look again:` line. Add `--transcript` to get the same checks on a post of another type.
- `problem:` lines block the build: more or fewer than one title, a skipped heading level, a page linked twice, a link in the opening paragraph that could sit on a later mention, a metadata field that is missing or too long, an em dash, a number or quotation with no source.
- `look again:` lines do not block. Each names something to reread: a length outside the range, a heading that may not be in the house case, an acronym never spelled out, spelled-out forms where contractions are expected, a vague link text, a last section with no link. The name in square brackets at the end of the line is the check, which house rules can turn off.
- `placeholder:` lines list every placeholder left in the draft. Each one goes under "Needs you."
- `--words 400-600` sets a length the user asked for. `--metadata top` puts the metadata above the post in both files, for a review document. `--fragment` writes only the post's HTML with no page around it, for a CMS box that takes HTML.
- Never edit the built files by hand. Any change, even one word, goes into the draft file, and `build` runs again with `--replace`. A file that was touched after its last build has not been checked.
- `build` runs every check again, refuses to write on any problem, and reads its own HTML back to confirm it shows the same words, headings, and links as the draft. It will not overwrite a file that differs from what it is about to write unless given `--replace`. `check` does everything `build` does except write.
- The script ends every run by saying to paste the next line unchanged, and then prints the summary line, which starts with the words `Draft check:`. Paste that line into the report exactly as printed, from the last run on the final text, as plain text on a line of its own. Do not reword it, relabel it, or fill it in by hand:

  `Draft check: N problems, N to look at, N placeholders left, N words (TYPE: N to N).`

Exit code 0 means the checks passed and `build` wrote the files. 1 means the draft has problems and nothing was written. 2 means the script could not run, with the reason on one line.

Markdown the script converts: headings, paragraphs, bullet and numbered lists, links written inline as `[text](address)`, bold, italic, quotes, code, simple tables, and a rule. Anything else, raw HTML included, is shown as plain text. An image line becomes an `[IMAGE: ...]` placeholder, because the page loads nothing.

## Output

In the chat, in this order:

```
Draft: "Northwind imports your invoices overnight" (announcement)
For: finance leads at small firms. Point: onboarding now takes two days, down from two weeks.

Needs you
- Line 40, [SOURCE NEEDED: price per seat]: the notes give no price.
- The Priya Nair quote is word for word from the notes. Confirm she has approved it for publication.

[the post in full]

Metadata
- Title: Northwind imports your invoices overnight
- Description: ...
- URL slug: overnight-invoice-import
- Excerpt: ...
- Tags: product, onboarding
- Image alt text: ...

Checks
Draft check: 0 problems, 1 to look at, 2 placeholders left, 642 words (announcement: 500 to 1,200).
Looked at and kept: the description is 109 characters, one under the default.
AI-sounding prose: copy-slop-purge, two closing lines rewritten.
Facts: every figure and the quote match the notes. Not checked: whether the trial page is live.
Headings: read as a set, one label rewritten.
Scores: grounding 4, benefits 5, voice 4, structure 5, density 4.
Files: overnight-invoice-import.md, overnight-invoice-import.html
```

- Lead with what the user has to supply, confirm, or decide. Every placeholder is on that list.
- Give the post in full, then the metadata.
- Say which checks ran, what each changed, and what could not be checked.
- **The `Draft check:` line is pasted exactly as the script printed it.** It is plain text, on a line of its own, directly under the word "Checks." It has no bullet, no bold, no code marks, and no label in front of it, and nothing is added after its closing period. Anything to say about it (why the post is short, which item was looked at) goes on the next line.

  Right:

  ```
  Draft check: 0 problems, 1 to look at, 2 placeholders left, 642 words (announcement: 500 to 1,200).
  ```

  Wrong, each of these:

  ```
  - **Draft check:** 0 problems, 1 to look at, 2 placeholders left, 642 words (announcement: 500 to 1,200).
  Draft check: 0 problems, 1 to look at, 2 placeholders left, 642 words (announcement: 500 to 1,200). The length is on purpose.
  Structure check: no problems, 642 words.
  ```
- The files hold only the post and its metadata. Notes, flags, image ideas, and scores go in the chat.
- End with the report. Do not end with an offer to do more.

## After delivery

Once the user has the draft, their copy is the master. They may have edited it.

- For a change after delivery, read the current file or document first and change only the lines the request names. Never regenerate the post and overwrite their copy.
- If a change would touch more than about ten places, say so and ask before going ahead.
- When revising an existing post into a new draft, only the agreed changes go in. House style does not override wording the author or a reviewer already settled, and an image that exists in the original is carried over, never replaced by a placeholder.

To apply reviewer comments to a draft, use the `edit-from-feedback` skill. To turn the finished post into social posts or an email, use `repurpose`.

## If the scripts cannot run

Do the same checks by hand and say so in the report.

1. Count the words and compare with the type's range.
2. List the headings alone: one title, no skipped level, the house case.
3. List every link with its address: no page twice, none in the opening paragraph, no outlet where an original exists.
4. Count the characters in the title, the description, and the excerpt.
5. List every number and quotation and find each one in the source material.
6. List every placeholder.
7. For a transcript post, put each sentence of the draft beside the sentence of the source it came from. Cut any that has none, put back the speaker's headings, and count both: the draft is not longer.
8. Give the post as Markdown in the chat. For the HTML file, say it could not be made here: the Markdown pastes into most editors, and many keep its headings and links.

## Optional extras

These need more than an uploaded skill has. Each has a fallback, and the core workflow never depends on them.

**A link or a cloud document as the source (needs web access or a document connector).** Read it and save its text as the source file. Fallback: ask for the text pasted in or the document exported as a file.

**The last post in a series (needs web access or a paste).** For a recurring post, read the most recent published one and match its structure, date format, and section names. Fallback: ask the user to paste it, or say the draft was written without it.

**What ranks for the search (needs web access).** When the post is meant to be found in search, name the query and its intent, look at the shape the top results take (a definition, a how-to, a comparison, a list), and build the post in that shape from the start. If a brief already gives the query, the intent, and the gaps to beat, use the brief. Skip this for posts with no search goal (an incident notice, internal news) and say it was skipped. Fallback: ask for the target query, or skip and say so.

**Opening every link (needs web access).** Each link is opened and read: the page must exist and must be what the link text promises. A link that cannot be confirmed becomes `[LINK NEEDED: ...]`. Fallback: list the links as not opened.

**The post as a Google Doc or another online document (needs a document connector or a tool that can create documents).** Build the files first, with `--metadata top` so the metadata sits above the post, then create the document from the Markdown or the HTML. This writes to the user's own account through their sign-in. Afterward, read the document back and compare it with the draft: connectors often break numbered lists into separate lists, drop the space between a list and the next paragraph, or add an empty line before a heading. Fix those in place. Put nothing in the document but the metadata and the post. Fallback: open the HTML file, select all, copy, and paste into a new document.

**A draft in the CMS (needs a CMS connector or the user's own publishing tool).** Send the post as a draft, never as published, with the metadata in the CMS's own fields. Keep tables to a few columns so they fit the text column on a phone, and ask the user to check the preview. Fallback: paste the HTML from `--fragment` into the CMS's HTML box, or paste the Markdown, and copy the metadata from the report.

## House rules

A writer, team, or client can layer their own rules over this skill. Look for them in this order, and let the more specific one win on any conflict:

1. What the user says in this conversation.
2. Project rules: `.claude/house-rules/blog-draft.md` in the current project. In the Claude apps, a project file or attachment that gives writing rules or a style guide.
3. Personal rules: `~/.claude/house-rules/blog-draft.md`.

House rules are plain prose. They can give the voice and the word list, name the products and how to write them, replace a post type's shape with the team's own template, add post types, name the authors and the tags, say where sources and product facts live, set the review and approval steps, or say where finished drafts go. For the checks the script runs, turn them into settings:

| House rule | Setting |
|---|---|
| Product updates run 600 to 1,000 words | `"lengths": {"product-update": [600, 1000]}` |
| We also write case studies, 600 to 1,200 words | `"lengths": {"case-study": [600, 1200]}` |
| Headings are in title case | `"heading_case": "title"` |
| "Smart Import" is a product name | `"proper_nouns": ["Smart Import"]` |
| No links anywhere before the first section | `"opening_links": "opening-section"` |
| The closing section may link a page again | `"repeat_links": "closing"` |
| Never link these news sites as a source | `"not_citable_domains": ["example-news.com"]` |
| Outside links carry our tracking tag | `"link_tag": "ref=blog.northwind.example"`, `"own_domains": ["northwind.example"]` |
| Links open in a new tab | `"links_new_tab": true` |
| Our CMS wants bold second-level headings | `"bold_h2": true` |
| Readers know what a CRM is | `"known_acronyms": ["CRM"]` |
| Also flag: synergy, unlock | `"also_flag": ["synergy", "unlock"]` |
| Em dashes are fine | `"em_dash": "allow"` |
| We do not use contractions | `"contractions": "any"` |
| Descriptions run up to 145 characters | `"metadata_limits": {"description": 145}` |
| Every post names an author | `"metadata_required": ["title", "description", "slug", "excerpt", "tags", "image_alt", "author"]` |
| Call the title field "Meta title" | `"metadata_labels": {"title": "Meta title"}` |
| Show the type as "Product news" in the metadata | `"type_names": {"product-update": "Product news"}` |
| Put the metadata above the post in the files | `"metadata_block": "top"` |

The script reads these from `blog-draft.json` in either house-rules folder, so they apply without being restated. A rule given only in the conversation is applied with the matching flag (`--words`, `--type`, `--metadata`) or by writing the settings to a file in the temporary folder and passing `--config <file>`. Every key is listed at the top of `scripts/post.py`.

With no house rules, use the defaults and carry on without comment.
