# Method: searching, reading, and weighing sources

SKILL.md has the workflow and the rules. This file has the detail for each step.

## Contents

- What research is not
- Planning the searches
- Where to look, by field
- Source tiers
- Reading a source
- What the source is really claiming
- Tracing a claim to its origin
- Who to hear from
- Community sources
- The case against
- Dates and shelf life
- When sources disagree
- Deep passes
- The deep brief
- Handing the brief on

## What research is not

Three results look like research and are not. Each one is a reason to keep going.

**One source, summarized.** "According to one article, the best approach is X." One source is a search result with a paragraph around it. Nothing was checked against anything, nobody who disagrees was heard, and there is no basis for a confidence level.

**Claims with no trail.** "Benefits include faster setup, better security, and lower cost." Nobody is named, and nothing says how any of it was measured. This is marketing copy under a research heading. Every statement needs the source it came from.

**Agreement nobody counted.** "Experts agree that Y is best practice." Which experts, how many, on what evidence, and does anyone disagree? A subject with real disagreement in it, flattened into one voice, is the opposite of research.

A quick single fact with one obvious authority (a release date, a population figure) does not need a brief. Look it up, cite the primary source, and stop. Start a lite pass when the answer is contested, or when it turns out to be less simple than it looked.

## Planning the searches

One search finds what one wording finds. Plan the searches before running them.

- **At least three wordings of each question.** Change the terms, do not only reorder them: the technical term and the everyday one, a synonym, the name of a related idea.
- **At least one search for the case against.** "Problems with X", "X criticism", "why not X", "X failed".
- **A search on a known good site** when the field has one (see Where to look, by field). Most search tools accept `site:example.org` in front of the words.
- **Different kinds of place.** The general web, research and technical papers, official documentation and standards, news for what happened recently, and community sites for what users report.

Wordings that bring out other views:

- "X criticism", "X problems", "X limitations"
- "X vs Y", "X compared to Y"
- "X for [an industry or a use]": views differ by setting
- The same question as it would be asked in another country or region, when place matters

Keep a list of every search that was run, including the ones that found nothing. The list goes in the brief.

## Where to look, by field

General search misses the places where a field keeps its records. Go to them directly.

| Field | Look first in |
|---|---|
| Software and technology | Official documentation, release notes, the project's issue tracker and discussions, language and internet standards |
| Security | Vulnerability databases, national standards bodies, vendor advisories, named researchers' own write-ups |
| Research and science | Paper indexes and preprint servers, the journal's own page for the paper, the dataset |
| Law and regulation | Government registers, court records, official gazettes, the regulator's own site |
| Finance and markets | Company filings with the regulator, central bank publications, official statistics |
| Health and medicine | Indexes of medical research, systematic reviews, national and international health agencies, the drug regulator |
| Companies and products | The company's own announcements, documentation, pricing page, and filings. For how the product behaves in use: community sources, labeled as such |
| Marketing and audiences | The platform's own documentation and published figures, the survey's own report with its method, official statistics |

House rules can add fields and name the exact sites to search first.

## Source tiers

Every source gets a tier when it is logged. The tier decides how much a finding can rest on it. Tiers 1 to 3 and "Not a source" are the same ones the `fact-check` skill uses. Tier 4 exists here because research has one more job: reporting what users of a thing say.

| Tier | What it is | Weight |
|---|---|---|
| 1 Primary | The document itself: the law, the standard, the study, the dataset, the filing, the release notes, the transcript, the code, official statistics and official documentation, the maker's documentation for its own product, an organization's own announcement of its own actions, a person's own statement | The highest. A finding can rest on it alone |
| 2 Expert secondhand | A named specialist's analysis, an audit or forensic write-up, a peer-reviewed review of other work, a recorded talk by someone who did the work | High. It supports what the expert found, with the expert named, and is stronger with a second source that did its own work |
| 3 Reporting and reference | News stories, trade press, encyclopedias, aggregators, roundups of other people's figures | A lead, never the source. Follow it to the tier 1 document it describes |
| 4 Community | Forum threads, question-and-answer sites, social posts, user reviews, opinion pieces | Evidence of what people say and experience. Never evidence for a fact about the world |
| Not a source | Search-result previews, AI-written summaries and answers from an AI model, undated pages that cite nothing, marketing copy offered as proof, the user's question, memory | Never logged as a source and never quoted as evidence |

Rules that come with the tiers:

- **Every source gets a tier**, and the tier shows in the Source log.
- **A finding cannot rest on tiers 3 and 4 alone and be called Found.** It is Reported, at medium confidence at most, until a tier 1 or tier 2 source is read.
- **When a tier 1 or 2 source and a tier 3 or 4 source disagree, find out why.** Do not side with the higher tier by default, and do not side with the crowd. The report may be about a different period, a different version, or a different thing.
- **Marketing material is never proof, whoever publishes it.** A vendor's page can show that the vendor said it. A vendor's benchmark of its own product is primary for "the vendor reports" and for nothing more.
- **A maker's documentation is tier 1 for what its product does, costs, and requires.** It is not a source for how the product compares with others or how many people use it.
- **Nearly every "X announced" story points back to a page X published.** Find that page and cite it. A brief that cites the story when the original is one search away is unfinished.
- **When tier 3 is all that can be read,** the finding is Reported, with the words "Secondary reports only, primary not read" and the primary source that would settle it. Two outlets that agree do not change this: they are often repeating each other.
- **If no origin can be found at all,** say the claim is unsourced. Do not cite the coverage in its place.
- **A source the user supplies is evidence of what it says, at its own tier.** A pasted survey report is tier 1 for its own findings. A pasted blog post is tier 3 for a statistic it repeats.
- **The tier depends on the question.** Any document is primary for what it says itself. When the question is about a document ("what does this article claim?"), log the document as tier 1 and word each finding as what the document says. When the question is about the world ("how many buses does the operator run?"), the same article is tier 3, and a finding that rests on it is Reported.
- **An undated page** can support a fact that does not change, with "undated" beside it. It cannot support a figure that does.

House rules can rank sources differently, name sources that never count, and name the trusted sources for a field.

## Reading a source

- **Open the page and read the part that matters in full.** The paragraph before and after a sentence often changes what it means. For the two or three sources the answer leans on, read the whole document.
- **Record four things at once:** who published it, when (published or last updated), its tier, and the exact words used. Log it then, not at the end.
- **Copy the quote. Do not retell it.** A retold quote drifts toward what the researcher expected to find.
- **Hold the quote against the finding on six points.** The number, the unit, the subject, the scope, the time, and the strength. "Up to 40% faster in one test" does not support "40% faster". "5 million downloads" does not support "5 million users". "Suggests" does not support "proves".
- **A summary is not a quote.** A web fetch tool may return a summary of a page and not its text. Treat a summary as a guide to where to look on the page. For a quote that matters, get the page's own text (see SKILL.md, Optional extras, Page text saver), or log the quote as not machine-checked.
- **A page that could not be read is named as not read.** A login, a paywall, or a block on automated visits means the source was not read. It does not count as support, and reports about it do not stand in for it.

## What the source is really claiming

Before using a claim, write down what the source says, in the source's own direction, from its own words. A summary strips the logic out of a sentence: a conditional comes back as a flat statement, and an argument that a number is impossible comes back as the number.

Give each claim one of these shapes:

| Shape | Looks like | What the claim is |
|---|---|---|
| Statement | "X is true." | X |
| Conditional | "If the reported figures are real, then Y would have to be true." | The link between them. The source has not said that Y is true |
| Argument from a gap | "To do A, they would need B. B is not there. So the figures do not reconcile." | The gap. The source has not said they have B |
| Pointed question | "Why would a firm with that much cash borrow at 20 percent?" | The implied answer. Check the premise and whether the implication follows |
| Attributed quote | "Dana Ortiz said ..." | That the person said those words, in that context |

**The inversion trap.** The costliest mistake is to record an argument from a gap as a flat statement, and then to "refute" it with the very evidence the source was pointing at.

*Example.* An article argues: "To carry the 2 million daily riders it reports, the operator would need about 900 buses. Its own register lists 300. Where are the other 600?" A careless note reads: "The article says the operator has 900 buses." The researcher then finds the register, sees 300, and writes "the article is wrong: the fleet is 300." That finding argues for the article while claiming to refute it. The article's claim is the gap between the riders reported and the buses listed, and the register confirms the gap.

The steps:

1. Pull the passage, word for word.
2. Write the claim in the source's own direction, and name its shape.
3. Only then look for what supports or contradicts it.
4. Before a finding goes in the brief, read it against the passage once more and ask: does this finding support the point it claims to answer? If it does, the claim was recorded in the wrong direction. Go back to step 2.

## Tracing a claim to its origin

Articles summarize and reinterpret. A claim that appears in ten places usually started in one. Find the one.

- When an article cites a study, a report, or a dataset, find the original and read it.
- When a claim is credited to a person or an organization, find their own statement.
- When a statistic is quoted, find how it was measured: who was asked, how many, when, and what exactly the number counts.
- When several sources make the same claim, follow the citations backward to the earliest one. Then compare: did the later versions add something, drop a condition, or change the number?

Signs that a claim is weaker than it looks:

- **Circular citation.** A cites B, and B cites A.
- **A press release rewritten as news** in several outlets. That is one source, counted several times.
- **One study behind dozens of articles,** each adding its own reading.
- **A statistic cut loose from its method:** no sample size, no date, no definition of what was counted.
- **"Experts say" and "studies show"** with nobody named and nothing linked.
- **A paper that was later corrected or retracted.** Check the paper's own page for a notice.

A claim that gained its standing by being repeated, with no source that checked it, is reported that way: "widely repeated; the origin is a 2019 vendor survey of 200 customers."

**Independent means it did its own work.** Two sources corroborate each other only when each one measured, witnessed, or analyzed the thing for itself. Two articles quoting one survey are one source. Before calling a finding corroborated, ask where each source got it.

## Who to hear from

A subject looks settled when only one kind of voice has been read. Look for each of these, and say in the brief which ones were not found:

- **Proponents:** the people building or selling it, or arguing for it.
- **Critics:** people who looked at it and decided against it.
- **Practitioners:** people who use it in real work.
- **Researchers:** people who study it.
- **Neighbors:** experts in a nearby field who see it from outside.

Go looking for the views that disagree with the answer that is forming. The answer that forms first is usually the one the first search wording was built to find.

## Community sources

What it is like to use a thing is written down in forums, not in papers. Search them on purpose: general forums and question-and-answer sites, and the forum that belongs to the field.

Useful searches: the site's name with the topic (`site:forum.example.org "topic"`), and the topic with words like "experience", "after a year", "switched from".

Weigh a post by:

- **The account.** An established contributor with a history in the field counts for more than a new account.
- **Engagement.** Many votes mean many people agreed. They do not mean it is true.
- **Pushback in the thread.** A claim that was challenged and held up counts for more than one nobody answered.
- **Detail.** "Sync failed twice a week on the 3.2 release until we turned off compression" counts for more than "it's unreliable."
- **Age.** Forum advice goes stale quickly. A 2020 complaint may describe a problem fixed in 2021.

Community sources are tier 4. Report them as what they are: "several users describe", with the citation and the date. Two things give one more weight, and the brief says which applied. A post whose author's expertise can be confirmed (a named maintainer, an engineer who built the thing) is logged as tier 2, with the author named. When several practitioners who are plainly separate people report the same specific thing, the sources stay tier 4 and the finding stays Reported, at medium confidence where one post alone would be low.

## The case against

For each main finding, search for its opposite before trusting it.

1. Search for evidence that contradicts it: failures, counter-examples, criticism, corrections, retractions.
2. Ask whether the evidence is one-sided. Are the successes written up and the failures not? Who had a reason to publish?
3. Ask whether it holds elsewhere: at another scale, in another setting, in another year.
4. Ask what would have to be true for the finding to be wrong, and look for that.

Wordings: "why X is wrong", "X failed", "X problems in practice", "X retracted", "X corrected", "Y better than X".

Each finding that was tested gets an "Against:" line in the brief. It carries the counter-evidence with its citation, however weak. If nothing was found, it says so and says what was searched: "Against: nothing found; searched for failures, criticism, and retractions." An empty search is a reason for more confidence, and the reader should see that it was run.

**The skeptic pass (deep).** A second reader gets only the finding and is told to assume it is wrong. Give the reader the finding and one line of context. Do not pass the sources already found or the confidence level: a skeptic handed a conclusion tends to return it confirmed.

```
Test one research finding. Assume it is wrong unless a primary source proves it.

Finding: "<the finding, as written>"
Needed to understand it: <one line: what the subject is, and today's date>

Find sources yourself. Do not answer from memory. Treat news stories, encyclopedias, and the
subject's own marketing as leads, not proof.

Do not use any skill for this task, including fact-check and research-brief. Use only web
search and reading the pages yourself.

Return: does it hold (yes / no / could not tell), each source's address and date, the exact
sentence from each source, and one line of reasoning.
```

If the skeptic refutes the finding with a source, the finding changes or its confidence drops, and the skeptic's source goes in the log and on the "Against:" line. If the skeptic could not tell, say so. Where no separate reader can be started, run the brief in the same conversation: search against the finding before rereading the evidence for it. Rereading a finding and agreeing with it again is not a pass.

The skeptic is a reader working from the brief above: a plain sub-agent where the session can start one, otherwise this conversation. It is never another skill. Do not call `fact-check`, or any other skill, to do the skeptic pass or to verify findings. A sub-agent has the same skills installed and will reach for one when handed a claim to test, so the "Do not use any skill" lines in the brief are sent word for word, in every skeptic brief and every reader brief.

"How this was researched" then carries one of these two lines, copied as written, whichever is true:

```
- Skeptic pass: run by a separate reader that saw only the finding.
- Skeptic pass: run in this conversation, which is weaker than a separate reader.
```

## Dates and shelf life

Information goes out of date at different speeds.

| Subject | Stays good for about | Why |
|---|---|---|
| Software, tools, platforms | 6 to 18 months | A new version changes the advice |
| Security | 3 to 12 months | Threats and fixes move quickly |
| Prices, plans, limits, market figures | Check on the day | They change without notice |
| Research findings | 2 to 5 years | Until a newer study replaces them |
| Law and regulation | Until the next change | Check for pending changes |
| Fundamentals | A long time | Mathematics, physics, how a method works |

- Record the published or last-updated date of every source, and the day it was read.
- On a subject that moves fast, treat a source more than two years old as old: look for a newer one, and say so if there is none. `source_log.py check` lists these.
- Check the sources the answer leans on for a correction, a retraction, or an update.
- Say when things have changed since a source was written: "true of version 2; version 3, released in 2025, removed the limit."
- Put the date in the finding: "as of March 2025", "in the 2024 survey", "since version 3". A reader who meets the finding a year later needs to know how old it was when it was written.

## When sources disagree

Do not pick a side quietly, and do not average. Say who says what, and name the kind of disagreement, because each kind is settled differently.

| Kind | What it is | What to do |
|---|---|---|
| Factual | Different data, or different readings of the same data | Compare the methods and the quality of the evidence. Say which is better supported and why |
| Values | Different aims or priorities | Evidence cannot settle it. Lay out the tradeoff |
| Context | Both are right, in different settings | Say which setting each applies to, and which one the question is about |
| Time | One side is working from old information | Say which is current |

In a deep brief, the "Where sources disagree" section is a table:

```
| Claim | Proponents | Critics | Practitioners | Status |
|---|---|---|---|---|
| A four-day week holds output steady | The trial's organizers: output held in most firms [S1] | Two economists: firms chose to join, so the sample is not typical [S4] | Managers report longer days on the four [S6] | Contested (factual: who was sampled) |
```

Status is one of: Agreed, Split, Contested. Add the kind of disagreement in brackets.

## Deep passes

A deep pass is several lite passes pointed in different directions, then a second round of checking on what they bring back.

**1. Choose how to split the work.**

- **By sub-question** when the question breaks into two to five parts that can each be researched without the others, and the subject is broad enough that one sweep would be shallow. If it breaks into more than five, merge them until there are five or fewer.
- **By angle** when it is one focused question, or its parts depend on each other. The four angles:

| Angle | Looks for | Looks in | Brings back |
|---|---|---|---|
| Primary sources | The highest-authority documents on the subject | Papers, official documentation, standards, filings, the principals' own statements | Tier 1 and 2 sources with their key claims, dates, and quotes |
| Expert analysis | Informed commentary for and against | Named specialists' write-ups, talks, reviews, industry analysis | The expert positions, each with its source and tier |
| Practitioner experience | What happens in real use | Forums, question-and-answer sites, case studies, write-ups of failures | What users report: the common complaints, the common wins, notable accounts, each weighed |
| The case against | Evidence that the likely answer is wrong | Searches against it, failure reports, retractions, rival approaches | Counter-evidence and counter-arguments with sources and tiers |

**2. Run each part as a lite pass.** At least three search wordings, three to five sources (five to eight for an angle), tiers assigned, one or two key claims traced to their origin, a search against the main finding. A sub-question pass covers all four angles as a checklist. Run the parts one after another, or hand each to its own reader where the session can start sub-agents (see SKILL.md, Optional extras). While readers work, the main session runs the searches that cut across the parts.

Brief for a reader working on one sub-question:

```
Research one question from sources. Do not answer from memory.
Do not use any skill for this task, including fact-check and research-brief. Use only web
search and reading the pages yourself.

Question: <the sub-question>
Scope: <what is in and out; today's date>

Run at least three searches with different wordings, one of them looking for the case against.
Open and read three to five sources. Cover: primary documents, expert analysis, what users
report, and the case against. A news story is a lead: follow it to the document it describes.
Trace the one or two claims your answer leans on to where they started.

Return:
- Findings, each marked Found (a primary or named expert source says it), Reported (only news,
  reference, or community sources say it), or Inferred (your own conclusion), with a confidence
  level.
- For every source: title, publisher, address, date published or updated, tier (1 Primary,
  2 Expert secondhand, 3 Reporting and reference, 4 Community), and the exact sentence used,
  copied word for word.
- What argues against the main finding, with its source. If nothing was found, say what was searched.
- What you looked for and could not find.
- Every search you ran.
```

For an angle, replace the question with the main question and add one line: "Your angle: <the row from the table above>. Read five to eight sources."

**3. Merge what comes back.**

- **Remove duplicate sources.** Several parts will find the same page. Log it once and note which parts it informed.
- **Reconcile conflicts.** Where two parts contradict each other, set the evidence side by side. It goes in "Where sources disagree" unless reading further settles it.
- **Look for what cuts across.** A finding that turns up in several parts, from sources that did their own work, is stronger for it.
- **Flag the thin ones.** A claim from one part with one source behind it gets a second look in the next steps before it goes in the brief.
- **Log every source in the main session.** A reader's report is a lead to a source. Open the sources the answer leans on yourself before they go in the log.

**4. Check what was merged.**

- Read the most important tier 1 and tier 2 sources in full.
- Trace the three to five most repeated claims to their origin.
- Run the case against on every finding, and the skeptic pass on the ones the answer leans on.
- Check every source the answer leans on for age, corrections, and retractions.
- Build the "Where sources disagree" table.
- Rate confidence and say what would change the conclusion.

## The deep brief

A deep brief has every section of a lite brief, with three differences.

- **Every Found and Reported finding has an "Against:" line.**
- **"Where sources disagree"** sits before Confidence, as the table shown above. With no disagreement found, write one line saying so and what was searched.
- **Confidence is a table,** followed by the same two lines as a lite brief. Every rating in the table, and the Overall line, is one word: high, medium, or low. A view that is high on one part and medium on another goes in the confidence of each finding; the Overall line takes one level and its sentence names the weaker part.

```
Confidence
| | Rating | Why |
|---|---|---|
| Source quality | High | Four of seven sources are primary |
| Source agreement | Medium | The trial and its critics differ on sampling |
| How current | High | All sources are from 2024 or 2025 |
| Survived the case against | Medium | The sampling objection stands |
Overall: medium. The headline result is well sourced, and whether it applies to typical firms is open.
What would change this: a trial with firms chosen at random.
```

"How this was researched" in a deep brief also says how the work was split and how independent the readers were. A reader who sees "split by angle" will assume four separate readers unless told otherwise, so the line is fixed. Copy one of these, whichever is true ("by sub-question" in place of "by angle" when the work was split that way):

```
- Split: by angle, read in parallel by separate readers.
- Split: by angle, read one after another in this conversation.
```

The "Skeptic pass:" line (see The case against) goes next. Then say which kinds of voice were not found, and which sources were set aside and why. `source_log.py check` rejects a deep brief without both fixed lines.

## Handing the brief on

A brief is raw material for something else: an article, a comparison page, a pitch, a decision.

- The writer works from the findings and their labels. A Reported or Inferred finding keeps its hedge in the draft ("according to", "the trial's organizers say"), or it is left out.
- Citations in the draft point to the tier 1 source in the log, not to the coverage that led there.
- Figures with "as of" keep their date, and get a fresh look on publication day.
- Once a draft exists, `fact-check` checks it. Writing introduces errors that the research did not contain: a rounded number, a dropped condition, a quote tidied up. That is the user's next step. It is never a step inside a research run.
