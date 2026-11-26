# Method: the half a script cannot do

The script finds every place a rule might be broken. This file is about the rest: turning a style guide into a checklist, deciding which hits are real, reading for what no search can find, fixing without breaking, and saying honestly what was and was not checked.

## Contents

- Read the guide first
- Every surface
- Judging a hit
- Reading by hand
- Rules by content type
- Headings
- Titles and descriptions
- A whole project
- Fixing
- After any bulk change
- Saying "none remain"
- Severity

## Read the guide first

Read the whole style guide before auditing a word. Then sort every rule in it into one of two lists.

**Rules a script can check** go into a rules file ([rules-format.md](rules-format.md)): a word that is never used, an old name and its replacement, a term with one exact form, a heading style, a length limit.

**Rules that need judgment** stay as a written checklist to read against: tone, what the copy may claim, when a word is right and when it is wrong, how a piece is structured.

Rules for building the checklist:

- **Take every rule, not the ones that come to mind.** Walk the guide section by section. A rule left off the checklist is a rule that will not be checked.
- **The guide is the authority and the rules file is a copy.** When they disagree, the guide wins and the rules file is corrected in the same job. A rules file that drifted from its guide produces confident wrong findings.
- **The more specific part of the guide wins.** A page of rules for the help center overrides the general rule for headings. A product's own naming page overrides the general word list.
- **Check the date of the text, not only the rule.** A guide often applies a new standard only to new and rewritten copy. An old article that nobody is rewriting keeps the form it was published in. Give that kind of text its own surface and skip the newer rules on it.
- **Put conditions in the right column.** "free, when it means the Starter plan" is a flag with a question, never a banned term. A rule that depends on meaning cannot be an error a script raises.
- **When a rule is unclear, ask.** Do not guess which reading the guide meant and then report findings against the guess.

A rule the guide does not state is not a rule. Do not import preferences from other style guides, and do not report a "violation" of a convention the user never set.

## Every surface

Copy lives in more places than the paragraphs. A term fixed in the body and left in the button is not fixed. Audit all of these:

| Surface | Read by the script |
|---|---|
| Body text, lists, tables, quotes | Yes |
| Headings | Yes |
| Buttons and form labels | Yes, in HTML |
| Alt text, tooltips, placeholder text, screen-reader labels | Yes, in HTML; alt text in Markdown too |
| Link text | Yes, reported as its own surface |
| Page title and description, social preview title and description | Yes, in HTML and in Markdown front matter |
| File names and link addresses | Yes, for retired terms |
| Code samples and commands | Yes, for retired terms only |
| Text inside images, charts, and screenshots | No |
| PDFs, slides, Word files | No, unless saved as text |
| Video captions and transcripts | Only as a text file |
| Text that a program puts on the page (in source code or a data file) | Only when the file is included as plain text. The words inside `aria-label`, `alt`, `title`, and `placeholder` are then read as copy |
| Email templates, app store listings, social profiles | Only when given as files or pasted |

List the surfaces that apply to this job before starting. In the report, name every surface that was not read. Each finding carries its surface ("button", "alt text", "page title") because the same words can be right in one and wrong in another: a guide may allow a price in a buy button and forbid it in a paragraph.

## Judging a hit

A term rule depends on context. The script reports every candidate; each one is then judged where it stands. Never apply a replacement to every hit in one pass.

For each hit, ask in this order:

1. **Is this the thing the rule is about?** "Relay" the product takes a capital. "We relay your message" is a verb and stays lowercase. "Premium" the plan is capitalized; "premium support" is an adjective. A "shared inbox" in general is not the feature called Shared Inbox.
2. **Is it someone else's words?** A direct quotation, a customer review, the title of an article, a legal name. These are never changed. Report the hit and leave the text.
3. **Is it quoting the product?** Copy that names a button or a menu item keeps that label's own capitals and wording ("select **Team Inbox** in the old menu"). If the label itself is wrong, the fix belongs in the product, and the report says so.
4. **Is it history?** A changelog, a dated announcement, "formerly Relay Lite", a redirect note. The old name is correct there. A retired name is wrong only where it is presented as current.
5. **Is it code?** A command, a setting name, an address. Changing it breaks something unless the thing it names is renamed too. Report it for a decision.
6. **Is it part of a longer name or word that is fine?** "Team Inbox Classic" may be a different product. Add it to Leave alone or to the rule's exceptions so it stops coming up. A retired "Pro" inside "pro-rated" is a different word: the script lists it as a note, and it is left alone.
7. **Does the rule's own condition hold?** A flag such as "free: only the Starter plan is free" is a question to answer from the sentence, not an error.

Then decide: **fix**, **keep with a reason**, or **ask the author**. A kept hit is listed in the report with its reason ("line 12, 'relay': the verb"). A hit that cannot be settled from the text goes to the author with the question.

Watch for the reverse mistake too. When the rule says a word is lowercase "except as a name", the capitalized form can be the error: "our Premium support team" when no such team exists.

## Reading by hand

After the hits are judged, read the copy once against the judgment checklist. The script cannot see any of the following.

- **Tone and register.** Does the piece sound like the guide says this surface should? A guide usually sets a different register for support copy, marketing pages, documentation, and press. Read the surface's own section before judging.
- **Claims the guide forbids.** Superlatives with no proof beside them, a price where the guide allows none, a feature described as live before it ships, a comparison that names a competitor.
- **Claims that will go stale.** "9 years of experience" is wrong next January. A guide that asks for a fixed anchor wants "since 2016".
- **A term used in the wrong sense.** The right word for the wrong thing: "wallet" where the guide says enterprise copy says "account", "users" for people the guide calls "customers".
- **A retired thing described as current.** A discontinued product or a sold business line listed among today's offerings is an error even when its name is spelled correctly. It belongs in the past tense, with what happened to it.
- **First mentions.** A guide may want a term spelled out the first time it appears in the body, with the short form after: "multi-factor authentication (MFA)", then "MFA". Find the first body mention of each such term, not the first in a heading.
- **Person and voice.** "You" where the guide says to address the reader, "we" where it says the brand never speaks as "we", passive sentences where it asks for active ones.
- **One name per thing.** The same feature called three things on three pages. The script reports spellings that differ by a hyphen or a capital; it cannot see "workspace", "team space", and "org" used for the same thing.
- **Formatting rules.** Bold for interface labels, how numbers and dates are written, serial commas, how a keyboard shortcut is shown.

Report each finding from this pass the same way as a script finding: location, the exact text, the rule, the fix, the severity.

## Rules by content type

Many guides set structure rules for each kind of piece. Look for them in the guide and check only the ones it sets. The examples show the kind of rule to look for; none of them applies unless the guide says so.

**Help article**
- Numbered steps restart at 1 under each section.
- A screenshot sits directly after the step it shows, never before it and never gathered at the end.
- Every button, tab, and menu item named in a step is bold.
- The reader is "you". "The user" is rewritten.
- The article ends with a short, factual line saying the task is done, with no celebration.
- Note, tip, and warning boxes use the markup the guide gives.
- Links open the way the guide says and use descriptive text.

**Blog post**
- Calls to action sit where the guide puts them, often only in the last section.
- Outbound links carry the tracking tag or attributes the guide requires.
- Headings follow the blog's own case and punctuation rule, which may differ from the website's.
- The lead image has the required size and type.

**Press release**
- A dateline in the house format.
- The company description paragraph at the end, in its current wording.
- A media contact.
- At least one quotation, with the speaker's name and title in the approved form.
- The formal register: no jokes, no first person outside quotations.

**Landing page**
- Each section opens the way the guide says, for example on what the reader gets, never on the company's history.
- One clear main call to action, of the type the guide gives for this audience.
- Paragraphs within the length the guide sets.
- Bullets and labels punctuated and cased the same way throughout.

**Documentation**
- Code samples marked with their language.
- Version notes in the one format the guide uses.
- Links between pages in the syntax the documentation tool needs.
- Reference pages keep their fixed section names even when other headings are sentence case.

## Headings

- **Sentence case** capitalizes the first word and names. Names include products, features the guide treats as named, people, places, and abbreviations. Everything else is lowercase. After a colon, follow the guide; many capitalize the next word.
- **Title Case** capitalizes each main word. Guides differ on short words, so judge the script's findings against the guide's own list.
- **By surface.** One guide can ask for sentence case on the website and Title Case on printed material, a closing period on web headlines and none in the help center. Check which surface a file belongs to before judging its headings.
- A lone capitalized word in a sentence-case heading is reported for review. Decide whether it is a name. If it is, add it to the rules file so it stops coming up.
- The script's suggested rewrite of a Title Case heading lowercases words it does not know as names. Check each one before using it.
- Link text that is a full sentence or question follows sentence case even inside Title Case surroundings.
- Labels typed in all capitals are not checked for casing. Read them for wording.

## Titles and descriptions

- Count characters. Never judge a length by eye. The script counts after turning codes such as `&amp;` into the characters they stand for.
- The limits are the style guide's. When it gives none, the defaults (60 and 160 characters) are common working numbers that the user can change, not a rule from a search engine.
- When the site adds its name after a separator, measure the part before it, and say so.
- Beyond length, check what the guide asks of these two fields by hand: the key phrase near the front, the brand in its set position, a description that says what the reader gets.
- The same checks apply wherever the two fields exist: pages, posts, help articles, glossary entries.

## A whole project

- Audit a few files first when the project is large, so the rules file can be corrected before it produces hundreds of findings from one wrong row.
- The script reads text, Markdown, and HTML files. It lists how many files of other types it did not read. For a site that is built from source code, audit the built pages, or include the source files as plain text and expect more hits to judge.
- **Consistency across files** is a finding in its own right: one page says "sign-in", another "signin"; one price on the pricing page and another in the FAQ. Search for each figure and name that appears in more than one place and compare them.
- **Structure.** One top heading per page, alt text on images, and links that lead somewhere are checked by the script for local files. A page that nothing links to has to be found by hand.
- Whether a figure is true or current is a fact check, not a style audit. Note it and pass it on.

## Fixing

- **Smallest change that satisfies the rule.** Replace the term, fix the capital, cut the banned word. Do not rewrite the sentence around it unless the replacement does not fit.
- **Make the replacement fit.** A new term can need a different article ("a user guide" to "an owner manual"), a plural, or a capital at the start of a sentence. Read the whole sentence after each fix.
- **When the replacement cannot fit,** rewrite as little as possible and show the before and after.
- **Never change a quotation, a title of someone else's work, or a legal name.** Report it.
- **File names and link addresses are a decision, not an edit.** Renaming one breaks every link to it unless a redirect is added or every pointer is updated. List them for the author with what each rename would touch.
- **Add nothing.** A fix never introduces a fact, a number, a date, or a claim the copy did not make. When the right fix needs information the copy does not have, ask.
- **Touch nothing else.** Every line without a finding stays exactly as it was, down to the spacing. Do not tidy, reflow, or "improve" on the way through. `changes.py` checks this one line at a time: a changed line with no finding of its own is marked, even when its neighbor was flagged.
- **One rule can have many victims.** When a fix changes how a thing is named, read every other mention of it in the same piece so the piece agrees with itself.

## After any bulk change

Replacing a term in many places leaves damage that a term search will not find. After any round of fixes, run the script again on the result. It looks for:

- **Doubled words.** "the the Shared Inbox", from a replacement that brought its own article.
- **Two articles in a row**, and "a" or "an" before the wrong sound.
- **A sentence that now starts lowercase**, from a lowercase replacement at the start of a sentence, and a capital in mid-sentence from the reverse.
- **Links to files that are no longer there**, after a rename.
- **The old term in a new place**, when the fix was typed with the old habit.

Then read each changed sentence once. A replacement can be correct word for word and leave a sentence that no longer makes sense.

## Saying "none remain"

"There are no more mentions of X" is a claim about the whole body of copy, and a search can only prove what it searched for.

- **Search the idea from at least two independent angles.** The name is one. A second is how people describe the thing without naming it ("the group inbox"), a number tied to it, or the noun of the claim. A search that started from the one example in hand misses every other wording: looking for "five plans" will not find "five main plans".
- **Count occurrences, not lines.** A page saved as one long line can hold five mentions and count as one line.
- **Check names and addresses too.** File names, link addresses, image names, settings in code.
- **State the limit in the same sentence as the claim.** Use this form: "Searches for [the terms and phrases] return zero in [N files of these types]. A rewording outside those terms, text inside images, and [what was not read] would not be caught."
- When only one angle was searched, do not say none remain. Say "no mentions by name" and what a second search would need.

The script prints a "Retired terms sweep" with the count for each angle and a "Limit" line. Build the claim from those lines.

## Severity

The script assigns a first level. Set the final level when judging, using the guide's own priorities where it has them.

| Level | Use for |
|---|---|
| High | A rule the guide states outright is broken where readers will see it: a banned word, a retired name presented as current, a wrong product name, a claim the guide forbids. Fix before publishing. |
| Medium | A rule is broken with less at stake: heading case, a term in the wrong form, a title over length, a doubled word. |
| Low | Polish: closing punctuation on a heading, a missing social preview tag. |

"To review" is not a level for the final report. Every hit the script marked for review ends as high, medium, low, or "kept, with the reason".
