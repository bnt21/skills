# Method: claims, sources, and the checks

SKILL.md has the workflow and the rules. This file has the detail for each step.

## Contents

- Pulling out the claims
- Claim types
- Source tiers
- When the quote says what the sentence says
- Verdict edge cases
- Numbers and multiples
- Quotations
- Links
- Citing
- Whole-draft passes
- Strict passes
- Claims about code
- Many files

## Pulling out the claims

"Review this article" misses the quiet wrong sentence in paragraph nine. "Check claim 37 of 41" does not. The numbered claim list is the unit of work for every later step, so build it before checking anything.

1. Read the whole draft once for its subject, its audience, and its main argument.
2. Run `scripts/claims.py` for the worksheet.
3. Go sentence by sentence, including the sentences the worksheet did not list. For each one, ask what a skeptical reader could look up.
4. Write each claim on its own numbered line, quoted exactly, with its line number.
5. Split compound sentences. One sentence often holds three claims.
6. Leave out what is not a claim (see below).

For a web page, check the article itself. Leave out the menus, the footer, cookie notices, and boxes of related links.

**Signals that a sentence holds a claim**

| Signal | Examples |
|---|---|
| A number or amount | "12,000 users", "40%", "$12 a month", "doubled", "two-thirds" |
| A date or time | "since 2021", "last quarter", "March 9", "currently", "the latest" |
| An absolute | always, never, every, only, guaranteed, impossible, exactly, the first |
| A comparison or superlative | fastest, leading, "more secure than", "unlike", "3x faster" |
| A named or implied source | "according to", "a study found", "experts say", "Dana said" |
| A named standard, law, or spec | "SOC 2", "Section 230", "RFC 2616", "ISO 27001" (house rules can add a field's own prefixes) |
| A product or status claim | "now supports", "certified", "integrates with", "trusted by", "launched" |
| Cause or order | "led to", "because", "as a result", "which is why", "followed by" |
| How something works | "stores files on the phone", "encrypts every message", "syncs through the cloud" |

The script sees every row but the last. Claims about how something works carry no signal word, and they are where the most damaging errors hide. That is why step 3 reads every sentence.

**Not a claim: leave these out**

- Opinion and taste: "the most elegant way to send an invoice".
- Vague praise with nothing to look up: "a modern, flexible platform".
- Metaphor and analogy: "like a filing cabinet that sorts itself". Check an analogy only for whether it teaches something false (see Whole-draft passes).
- Prediction: "invoicing will be fully automatic within five years". Check instead whether it is presented as a forecast and whose forecast it is.
- Intent nobody recorded: "the founders wanted to end paperwork". It is a claim only if a direct quote or document can show it.
- A definition by convention: "a freelancer is a self-employed worker". An exact definition with a number in it is a claim ("a small business has fewer than 500 employees").

**Compound sentences.** Take the checkable part and leave the opinion: in "Tally's 12,000 users make it the most loved invoicing app", check "12,000 users" and skip "most loved".

*Example.* "Tally 3.0, released in March 2024, cut invoice time by 40% and is now the only SOC 2 certified invoicing app for freelancers."

1. "Tally 3.0, released in March 2024" (date, product status)
2. "cut invoice time by 40%" (number; compared with what, measured by whom?)
3. "the only ... invoicing app for freelancers" with SOC 2 (absolute, comparison)
4. "SOC 2 certified" (named standard, status)

**Check these first** when time is short, because most errors live here: every specific number, every reference to a named standard or law, every date, every claim about a product that has been renamed or updated, every description of how something works, and every phrase on the domain pack's list of common mistakes.

## Claim types

Give each claim one type. The type decides where to look and which mistake to expect.

| Type | Example | Best source | The usual mistake |
|---|---|---|---|
| Fixed fact of the field | "A standard deck has 52 cards" | The governing document or the domain pack | An old value, a wrong unit, two similar terms mixed up |
| Named standard, law, or spec | "RFC 2616 defines HTTP/1.1" | The document itself | Wrong number, a feature credited to the wrong document, draft status reported as final, a superseded version |
| Date or event | "launched March 9, 2021" | A dated record made at the time | Off by one, the announcement date given as the date it took effect |
| Figure that changes | "15,000 active users", "$2 billion market" | The party that measures it, with its date | No date, a peak quoted as the norm, two measures mixed up |
| Statistic from research | "36% of freelancers are paid late" | The study, not a story about it | The wrong base, a sample presented as everyone, a relative figure read as absolute |
| Product or feature | "Tally supports recurring invoices" | The maker's documentation, release notes, or the product itself | Planned work described as shipped, a retired name, one plan's feature credited to all |
| Comparison | "3x faster than Ledgerly" | A source for each side, measured the same way | One side checked, different conditions, an out-of-date rival |
| Attribution or quotation | "Dana Ortiz said ..." | The recording, transcript, or original publication | Altered words, wrong speaker, missing context |
| How something works | "Reminders go out when an invoice is 3 days late" | Documentation, the spec, the code, a subject expert's write-up | A simplification that teaches something false |
| Cause or order | "the redesign led to a 20% rise in signups" | Evidence for both events and for the link between them | Two things that happened together presented as cause and effect |
| Code or repository | "the parser lives in `src/parse.py`" | The code and its history | See Claims about code |

How each type is checked:

- **Fixed fact.** Look it up in the domain pack if there is one, then in the governing document. An exact match is Verified. A mismatch is Wrong, with the right value. If a fact changed over time and the draft names a period ("before the 2019 rule change"), check against the value for that period. With no period named, check against today's value.
- **Named standard, law, or spec.** Confirm three things: the number or name exists, its title and content match what the draft says it covers, and its status. Draft, proposed, final, withdrawn, and superseded are different facts.
- **Date or event.** Check the exact date. Check whether the draft means the day something was announced, the day it shipped, or the day it took effect.
- **Figure that changes.** Look for a date in the sentence or on the piece. With a date and a source for that date, it can be Verified. With no date, the fix is to add one. Mark it Wrong only when the number is impossible for the period. Either way it goes on the "a person should look at" list for a fresh check on publication day.
- **Statistic from research.** Find the study itself. Check who was asked, how many, when, and what exactly the number counts. "36% of respondents" is not "36% of freelancers."
- **Product or feature.** If the maker's documentation confirms it, Verified. If the documentation contradicts it, Wrong. If the documentation is silent, Plausible: documentation is often incomplete, and silence is not a contradiction.
- **Comparison.** A comparison is a claim about both sides. Check the home side against primary sources. Check the other side against that party's own documentation where it can be reached. If only one side could be checked, the comparison is Plausible at best, and the report says which side is unchecked.
- **Attribution or quotation.** See Quotations.
- **How something works.** Check the mechanism against the documentation or the domain pack, then ask the simplification question under Whole-draft passes.
- **Cause or order.** "X before Y" and "X led to Y" are checkable. Confirm the dates of both, and look for evidence of the link. With the dates right and no evidence of cause, the fix is wording that claims only the order ("after the redesign, signups rose 20%").

## Source tiers

| Tier | What it is | Use |
|---|---|---|
| 1. Primary | The document itself: the law, the standard, the study, the dataset, the filing, the release notes, the transcript, the code, the maker's documentation for its own product, an organization's own announcement of its own actions | Quote it. Link it. |
| 2. Expert secondhand | A named specialist's analysis, a forensic or audit write-up, a recorded talk by someone who did the work | Quote it, with its author named, when no primary source exists. It verifies what the expert found ("the audit firm reported ..."), not the bare fact |
| 3. Reporting and reference | News stories, trade press, encyclopedias, aggregators, data roundups | A lead, never the source. Follow it to the tier 1 document it describes |
| Not a source | Anonymous forum posts, undated pages, pages that cite nothing, AI-written summaries, search-result snippets, the draft's own earlier paragraphs, memory | Never quote as evidence |

**Verified takes tier 1.** The verdict Verified needs the primary source's own text, read in this session. When the primary source could not be read and only tier 3 reports could, the verdict is Plausible, with the note "secondary reports only, primary not read" and the primary source that would settle it. It does not matter how many reports agree.

*Example.* The draft says a bridge is 1,280 meters long and links the operator's own page, which refuses automated visits, while two news stories give 1,280 meters. The verdict is Plausible, with the note "secondary reports only, primary not read": the operator's page, opened in a browser, would settle it. The link is reported as blocked and not read, and nothing here is Verified.

Rules that come with the tiers:

- **Nearly every "X announced" or "X disclosed" story points back to a page X published.** Find that page and quote it. "Verified by a news story" is unfinished work when the original is one search away.
- **Expert support only: attribute it.** A claim whose only support is a tier 2 write-up sits at Plausible as a bare fact. The natural fix is to say whose finding it is. The attributed sentence is a claim about what the expert reported, the write-up is the primary source for that, and so it can be Verified. *Example.* The draft says "The outage exposed 4,000 customer records." The only source is an audit firm's incident report, and the company has published nothing. As written: Plausible. Fix: "The outage exposed 4,000 customer records, according to the audit firm's incident report." With the report's sentence quoted, the fixed line is Verified as attributed.
- **Who is speaking matters as much as the tier.** A vendor's benchmark of its own product is primary for "the vendor reports" and proof of nothing more. Say whose figure it is. Do not write it up as if several parties confirmed it.
- **A site's own copy is a claim.** Marketing pages, press releases, and "about us" text assert things. They can verify that the organization said it. They cannot verify that it is true.
- **A domain pack is a supplied source.** A pack entry with its source and date can verify a claim in a standard check, and the report says "domain pack" as the source. A strict check re-fetches the primary source the entry names. If a primary source contradicts the pack, the primary source wins and the report says the pack is out of date.
- **A source the user supplies is evidence of what it says, at its own tier.** A pasted transcript is primary for the quotation. A pasted blog post is not primary for a statistic it repeats.
- **Two reports are not two sources.** Outlets copy each other and share one wire story or one press release. Agreement between them shows the claim is widespread, not that it is right.
- **When tier 3 is all that exists**, the verdict is Plausible and there are three honest options: drop the exact figure and state the direction, keep the attribution in the sentence ("according to Trade Weekly's count"), or keep looking for the original. Never present the tier 3 figure as established fact.
- **Date every source.** Record when the source was published or last updated. A 2019 page does not verify a "current" figure.

House rules can rank sources differently, name sources that never count, or name the trusted sources for a field.

## When the quote says what the sentence says

Hold the source's sentence next to the draft's sentence and check six things. A miss on any one means the claim is not Verified.

| Check | Draft says | Source says | Result |
|---|---|---|---|
| Number | "40% faster" | "up to 40% faster in one test" | Not the same claim |
| Unit | "5 million users" | "5 million downloads" | Wrong |
| Subject | "freelancers lose a month of income" | "designers in one survey reported" | Narrower than the draft |
| Scope | "all plans include support" | "paid plans include support" | Wrong |
| Time | "has 12,000 customers" | "had 12,000 customers in 2022" | Out of date |
| Strength | "proves", "eliminates" | "suggests", "reduces" | Overstated |

A quote that supports half the sentence verifies half the sentence. Split the claim and give each part its own verdict.

In Claude Code, a web fetch tool may return a summary of a page and not its text. A summary is not a quote. When a supporting quote matters (strict checks, legal or financial claims), get the page's own text: save it with `scripts/links.py --url <address> --save-text <folder>`, then confirm the quote with `scripts/quotes.py --quote "..." <page file>`.

## Verdict edge cases

- **Approximations.** "About 10 minutes" for a measured 9.6 is fine. Give the verdict on the figure the words claim. An approximation is Wrong only when it misleads ("about 100" for 61).
- **Rounding.** Standard rounding is Verified: "12,000 customers" for 11,987. A changed unit is Wrong: "12,000 teams" when the source counts 12,000 users.
- **Out of date.** A figure that was right and has since changed is Wrong, with a note that it was correct until the date it changed. The author needs to know it is an update and not a mistake in reasoning.
- **Simplification.** "The app saves files to the cloud" is an acceptable short version of a longer truth. "The app never stores anything on the phone" is Wrong if it caches files. The test: does the short version keep the truth that matters, or does it assert something false?
- **Hedged absolutes.** "Nearly always" still needs support. A hedge lowers the bar. It does not remove it.
- **Documentation is silent.** Plausible, not Wrong.
- **Only an expert write-up supports it.** Plausible as a bare fact. Verified once the sentence attributes it to that write-up (see Source tiers).
- **The primary source is blocked and reports agree.** Plausible, with the note "secondary reports only, primary not read" (see Source tiers).
- **Sources disagree.** Report both with their quotes, say which is closer to the event and more recent, and put the claim on the "a person should look at" list.
- **A fact inside an opinion.** Check the fact, skip the opinion.
- **The claim is true and nobody could know it from the draft.** A verified fact about a third party with no citation is Verified, with a Citing note.

## Numbers and multiples

Most factual errors in copy are numeric. Recompute every figure the draft derives from other figures. `scripts/claims.py` does the first three of these when the sentence gives both ends, and prints OK, MISMATCH, or CHECK.

- **Percent change.** From 40 to 60 is +50%. (60 - 40) / 40.
- **"Times" against "percent more."** Three times as many is a 200% increase, not 300%. "300% of" and "300% more than" differ by the whole starting amount.
- **Percentage points against percent.** From 8% to 6% is a fall of 2 points and a fall of 25%. "A 2% drop" is wrong on both readings.
- **Part of a whole.** 312 of 1,200 is 26%. Check that the parts add up to the whole and that percentages of one whole add up to 100, allowing for rounding.
- **Scale words.** Million and billion are swapped more often than any other pair. Check thousand against "k" and the currency.
- **Units.** Per month against per year, per user against per account, bytes against bits, miles against kilometers.
- **Averages.** "Average" may be a mean or a median. Check which the source gives and whether one extreme value drives it.
- **The base.** "Doubles your risk" from 1 in a million to 2 in a million is true and alarming for no reason. Give the absolute figures when the base is small.
- **Date math.** "Ten years ago" and "since 2015" age with the page. Check them against today's date and the publication date.
- **The same figure everywhere.** The headline, the summary, the body, the table, and the caption must agree. The worksheet's "Same thing, different numbers" section lists candidates.
- **Counts in words.** "Five reasons" followed by four. "Three steps" with a fourth below.

## Quotations

A quotation is a claim that a named person said these exact words.

1. **Word for word.** With the source in a file, run `scripts/quotes.py --draft <draft> <source files>`. Any result other than EXACT needs a look.
2. **Altered words.** A swapped, added, or dropped word inside quote marks is Wrong, even when the meaning holds. Restore the source's words or paraphrase without quote marks.
3. **Cuts.** Words removed at "..." are allowed when the cut does not change the meaning. Read the full passage. A cut that removes "not" or a condition is Wrong.
4. **Bracketed words.** "[The app] changed how I bill" is allowed when the bracket only names what "it" referred to.
5. **Speaker.** Confirm who said it, their name as they spell it, and the role and employer given for them at the time.
6. **Context.** Read the paragraph before and after. A sentence quoted from a list of things the speaker disagrees with is Misleading.
7. **Secondhand quotations.** A quotation found in a news story is the outlet's version. Look for the original speech, post, or interview. If only the outlet has it, attribute it that way ("told Trade Weekly").
8. **Translated or cleaned-up speech.** Say so in the attribution when it matters.

With no source in hand, a quotation is Cannot be checked here, and the report asks for the recording, transcript, or original.

## Links

A link makes two promises: the link text says what the reader will find, and the sentence says what that page supports. Check both by reading the page.

1. **Does it load?** Dead links (404, 410, server errors), sites that no longer exist, and certificate failures are Wrong. Fix by finding where the page moved or by linking the live primary source.
2. **Does it go where it used to?** A redirect to a different site, or from a deep page to the front page, usually means the original is gone. Treat it as dead until the landing page is read.
3. **Is it the right page?** Link text "the 2024 survey" must open the 2024 survey. The 2023 edition, the survey's landing page, or a neighboring document is the wrong page, even though it loads.
4. **Does the page say it?** Find the sentence on the page that supports the claim and record it. A correct, live link to a page that does not contain the fact fails.
5. **Is it the right tier?** A link to a story about a study gets replaced with a link to the study (see Source tiers).
6. **Could not be read.** A page behind a login, a paywall, or a block on automated visits is named in the report as not read. It does not pass by default, and the claim that rests on it is not Verified by reports found elsewhere: it is Plausible, "secondary reports only, primary not read."

`scripts/links.py` covers steps 1 and 2 and gives hints for 3 and 4. Steps 3 to 5 are always a read.

## Citing

Finding a source during the check is not the same as citing it. The report tells the author what was confirmed. A citation in the draft gives the reader the source.

- In formats that carry citations (articles, reports, documentation, white papers), every verified fact about a third party gets its primary source linked on the words that state the fact. In check mode, propose the link and the words to put it on. In fix mode, add it.
- "According to a 2024 report" with no link and no name fails in a format that carries citations. Name the source so a reader could find it.
- A fact confirmed only from a private or internal file is verified for the author and uncited for the reader. Look for a public source that says the same. If none exists, say so, and let the author decide whether the claim can stand.
- Formats that carry no citations (ads, social posts, most landing pages) skip this step. The claims still need sources in the report.
- One link per fact, on the most specific words. Do not link the same destination twice in a paragraph.

House rules can make citations mandatory, name sites that are never linked, or set a citation style.

## Whole-draft passes

Claim-by-claim checking misses errors that live between the claims. After the claims have verdicts, read the draft from top to bottom five times, once for each question.

**1. Known mistakes.** Every field has errors that get repeated until they sound true. With a domain pack, match the whole text against its list of common mistakes. Match on meaning, not on wording: "does hard math to confirm payments" matches an entry about "solves complex math problems". With no pack, use well-known misconceptions as leads only, and confirm each against a source before calling anything Wrong. How hard to flag depends on the format:

| The pack marks it | Reference, documentation, help pages | Articles and explainers | Beginner or social content |
|---|---|---|---|
| Wrong | Flag | Flag | Flag |
| Misleading | Flag | Flag | Note it |
| Incomplete | Flag | Flag if it leaves a false picture | Skip unless it leaves a false picture |

**2. Misleading simplification.** For each explanation, ask whether a reader would end up believing something false. Wrong and Misleading are different findings and get different fixes. Wrong contradicts a source: correct the fact. Misleading survives a word-by-word check and still leaves a false impression: change the framing. "Our servers have never been breached" is Misleading from a company founded last month.

**3. What was left out.** For each subject the draft explains, ask what a reader must know for the explanation to be safe to act on. With a domain pack, use its list of what a complete explanation includes. With no pack, flag only an omission that makes a stated claim misleading, and say that completeness was checked no further. Scale it to the format:

- Reference and documentation: flag any missing basic.
- Articles and explainers: flag what a reader needs to understand the point.
- Beginner content: flag only what would leave a wrong picture.
- Social posts and ads: do not assess completeness.

Omissions go in their own section of the report, with why each one matters to the reader. They are not errors in a sentence.

**4. Tense and status.** Present tense says it exists today. "Tally syncs with your bank" means shipped and available. A feature that is planned, in testing, or limited to some customers needs "will", "in beta", or the limit stated. Check every product verb against the product's real status. This is the most common way honest copy becomes false.

**5. Order, cause, and dates.** Check every implied sequence ("after", "then", "which led to") against the dates. Check that claims about what someone else can or cannot do carry a date ("as of June 2025, Ledgerly has no mobile app"): the other party can change that tomorrow, and an undated claim about a third party ages into a false one.

## Strict passes

**Skeptic brief.** One per claim, three per high-stakes claim, each started fresh so none sees the others' work. Give only the claim and the minimum needed to understand it. Do not pass the draft, the verdict so far, or the source already found: a skeptic handed a conclusion tends to return it confirmed.

```
Check one factual claim. Assume it is wrong unless a primary source proves it.

Claim: "<the claim, quoted exactly>"
Needed to understand it: <one line: what the product or subject is, and the date of the draft>

Find a primary source yourself. Do not answer from memory. Treat reporting, encyclopedias, and the
subject's own marketing as leads, not proof.

Return: refuted (yes / no / could not tell), the source address, the exact sentence from the source,
and one line of reasoning.
```

Count the answers. If most refute, the claim is Wrong or Unsupported and gets the conservative fix. If the skeptics split, or their sources disagree, the claim goes on the "a person should look at" list with both quotes. Record the count in the report ("3 of 3 skeptics could not refute it").

**Cold reader brief.** One reader, started fresh, given only the draft.

```
You know nothing about this subject. Read the text below once, as <the intended reader>.

List:
1. Every term, acronym, or name you could not follow from the text alone.
2. Every sentence that could be read two ways, with both readings.
3. Every "it", "this", or "they" where you were not sure what it referred to.
4. In three to six plain statements, what you now believe is true about <the subject>.
```

Use the answers this way. An acronym or term the reader could not follow gets spelled out or explained at first use. A sentence with two readings gets rewritten so it has one: a sentence that can be read two ways will be read the wrong way by someone. A belief in list 4 that is false, while every sentence passed its own check, is a Misleading finding, and the fix is in the framing.

**Seeded errors, to measure the check.** To turn "this was checked carefully" into a number, make a copy of the draft, plant a few known errors in it (a wrong figure, a swapped date, a feature credited to the wrong product), run the check on the copy, and report how many it caught ("caught 5 of 5 planted errors"). Never plant errors in the real draft, and delete the copy afterward. Worth doing before a large run.

**A different model.** In Claude Code, skeptics can be started on a different model from the one that did the first check, so that an error one model tends to make is less likely to survive the vote. Use it when the user asks for the strongest check.

**Where no separate reader can be started.** Run each brief in the same conversation: search for evidence against the claim before looking at the earlier evidence for it, and answer the cold-reader questions from the draft's text alone. Say in the report that the passes shared a conversation with the first check and are weaker for it.

## Claims about code

A plan, a review, a changelog, or a README makes claims about a codebase. They are checked against the code, which needs the files (Claude Code, or the files attached).

| Claim | Example | Check |
|---|---|---|
| Counts | "42 tests", "three modules" | Count them |
| Names | function, type, file, and path names | Open the file and find the name |
| Behavior | "retries three times, then fails" | Read the code that does it |
| Structure | "the parser depends on the lexer" | Follow the imports |
| History | "added in the March release", "this change removes two files" | Read the history: run the comparison again and compare |

A document can hold both kinds of claim: an article about a product that also cites its source code. Check the subject claims first, then the code claims.

Verdicts are Verified, Wrong (with the correction), and Cannot be checked here. Leave judgments alone: whether the design is good or the code is readable is the author's opinion. In fix mode, correct only the fact (the number, the name, the path, a before and after that were swapped) and leave the document's layout and formatting as they are.

## Many files

- The method per file is the same. A few files run one after another.
- For a large set, check about five first. Report what was found, how long it took, and the catch rate if seeded errors were used. Then ask before running the rest: a large run uses many agents and costs real money.
- Work in batches of about five and save each file's results as it finishes, so an interrupted run loses nothing.
- The combined report lists only problems, omissions, and claims that could not be checked, grouped by file, with a count per file. Listing every verified claim across 60 files buries the errors.
- Finish with one "a person should look at" list for the whole set.
