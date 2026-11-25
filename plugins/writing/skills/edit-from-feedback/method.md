# Method: themes, footprints, and the consistency pass

How to turn a pile of comments into one coherent revision. SKILL.md has the workflow; this file has the detail for steps 5, 6, and 8.

## Contents

- Why comments are never handled one at a time
- Kinds of reviewer
- Kinds of theme
- Mapping a theme's footprint
- Surface fix or reframe
- Checks for comparisons and technical claims
- Checking facts, sources, and links
- The consistency pass
- Hard cases

## Why comments are never handled one at a time

Working down the list, one anchor at a time, produces a draft where the bold opening line promises one thing and the paragraph under it delivers another, where the summary still describes last week's argument, and where the closing line repeats a claim that was removed from the body. Reviewers comment on the most visible case and trust the writer to find the rest.

So before planning any single edit:

1. Read every open comment.
2. Group them by the problem underneath, not by reviewer and not by position in the draft.
3. For each group, list every place in the draft the problem appears.
4. Decide what the finished draft says from top to bottom.
5. Only then write the edit for each comment, noting which group it belongs to.

## Kinds of reviewer

| Reviewer | Usually right about | Default weight |
|---|---|---|
| Legal or compliance | Claims with no source, wording that can be read two ways, certainty about the future, tense that implies a product exists when it does not, statements about other companies | Binding unless the author overrules it |
| Subject expert or engineer | Facts, how the thing works, terms used loosely, unfair comparisons, a missing counter-example | Apply corrections of fact. Advisory on wording |
| Sales, marketing, or strategy | Audience, positioning, what to lead with, examples to add | Apply when specific. Put to the author when it changes the argument |
| Editor or the author | Structure, links, length, style | Apply directly |

When the role is not stated, infer it from what the comment is about, and say in the table how the comment was read.

These weights decide what happens to a comment that nobody disputes. When two reviewers want opposite things, only a legal or compliance comment about a claim wins on its own. In every other conflict the weights shape the recommendation and the author chooses. House rules can replace this order.

## Kinds of theme

| Theme | What it looks like | Made-up example |
|---|---|---|
| Authority claim | The draft claims a status: audited, certified, verified, approved, award-winning, the first, the fastest | "Fully audited" when only one module was |
| Wrong grouping | Two things are tied together that belong in different categories | A security bug in one product listed beside outages in another as if they were the same kind of failure |
| Scope mismatch | A claim is wider or narrower than the case the piece is built on | The piece is about one refund policy change but concludes about "online retail" |
| Wrong mechanism | The draft names the wrong reason something is better or different | Says the app is faster because of a new database when the change was caching |
| Source problem | A source is missing, wrong, broken, or secondhand when the original exists | A statistic credited to a news story that was quoting a report |
| Term used loosely | A technical or legal word is used in its everyday sense | "Encrypted" where the data is only password-protected |
| Cause and effect | An outcome is credited to the wrong cause | "Sales rose because of the redesign" when a price cut landed the same week |
| Wording or style | A preference about phrasing, with no claim at stake | "Tighten this sentence" |
| Structure | Move, cut, split, or join | "Put pricing before the feature list" |
| Missing information | Something the reader needs is not there | "Add the 48-hour cancellation rule" |
| Question | The reviewer wants to know something | "Does this work on mobile too?" |
| Praise or remark | Nothing is asked for | "Love this line" |

A comment can sit in more than one group. The first seven change what the draft claims, so each one has a footprint beyond its anchor. The rest usually do not.

## Mapping a theme's footprint

For each of the first seven themes, search the whole draft before editing. Look for the exact phrase, then for the idea in other words (for "audited": verified, certified, checked, proven, approved, tested).

Places a claim repeats, most often missed first:

1. The title and any subtitle
2. The summary or description written for search and sharing
3. Section headings
4. Bold opening lines of sections and list items
5. Body paragraphs
6. Captions, pull quotes, and table cells
7. The closing recap
8. The call to action and its link text

A correction that lands in the body and survives in the summary undoes itself, because the summary is what most readers see.

Each extra fix is recorded under `other_changes` with the comment it follows from, so the author can see that the comment on paragraph 2 also changed the headline.

## Surface fix or reframe

Ask of each comment: if this reviewer is right, is one sentence wrong, or is the argument wrong?

- **One sentence wrong:** fix the sentence and its footprint.
- **The argument wrong:** a reviewer who says "you are comparing a product with a whole category" has not asked for a new sentence. Every section built on the comparison needs to change. Plan the reframe across the whole draft, keep each edit as small as it can honestly be, and name the reframe in the report with the reason. Do not ask permission first: the marks show every change and the author can reject it.

List the passages that stay exactly as they are. Leaving good text alone is part of the plan.

## Checks for comparisons and technical claims

Run these on any passage that compares the subject with something else or explains how it works, when a comment has touched it.

- Is the comparison like for like? A product against a product, a method against a method. Not a product against a category.
- Does the passage admit the strongest example against its own case? One missing counter-example invites the comment that sinks the piece.
- Is each term at the right level? "The app," "the server," "the provider," and "the customer's own setup" are different places for something to go wrong.
- Would a hostile expert accept the sentence as written?

## Checking facts, sources, and links

- When a comment questions a fact, check the fact before rewording it. Rewording an unverified claim keeps it unverified.
- When a reviewer asks for a source, find the original (the report, the announcement, the paper), not an article about it. If none can be found or opened, do not cite one. Put the claim in blue, or remove it if the reviewer asked for that, and say which in the table.
- Open every link that is added, and every link inside a sentence that changed. A link that loads the wrong page is worse than no link.
- Without web access, nothing outside the supplied material can be confirmed. Say so once in the report and mark each such item blue.
- Several things to check can be checked at the same time when the tools allow it. Finish checking before writing.

## The consistency pass

After the edits are in, read the whole revised draft in one sitting, in this order, and compare each pair:

1. Summary or description against the opening. Does the summary describe what the piece now opens with?
2. Each heading against its section. A heading that has gone vague is often a section that was reframed while its heading stayed behind.
3. Each bold opening line against the paragraph under it. Does it promise exactly what the paragraph delivers? This is the most common miss.
4. A lead-in that counts ("three ways this helps") against the items that follow. If one item no longer fits, the count or the framing changes.
5. Every authority claim in the draft. Search again for the words from the footprint step.
6. The closing recap against the body. Closings inherit phrasing from earlier versions.
7. The call to action against the body. Does it describe and link to what the body discussed?

Three questions at every step: does this still match what came before, does it still match what comes after, and does the draft tell one story from top to bottom?

Anything that now contradicts a change made for a comment is fixed in the same round, tied to that comment, and marked like every other change. Do not hand the author a list of contradictions to sort out.

The pass has a narrow license. It removes contradictions the round created; it does not improve the draft.

- Allowed: taking a removed claim out of the closing line, changing a count in a lead-in after an item was cut, renaming a heading whose section was reframed.
- Not allowed: adding a detail ("your data" to "your payment data"), sharpening or softening a claim no comment touched, swapping a word for one that reads better ("see why" to "see how"), fixing an old inconsistency that was there before this round.
- Test for each fix: name the comment-driven change it contradicts. If there is none, leave the line alone and mention it in the report.
- Record each fix under `other_changes` with that contradiction as its `because`. The build does not let new wording ride on a comment that is attached to other words, so a fix with no stated reason fails.
- Reuse words already in the draft or in the change that caused the fix. New wording means new claims.

When the pass finds nothing, say so in plain words: "Consistency pass: read top to bottom, nothing out of step." That is a claim the author can check, which is the point of stating it.

## Hard cases

| Situation | What to do |
|---|---|
| A comment is vague ("this feels off") | Read the passage for the most likely problem. If one reading is clearly best, make the smallest edit for it and say how the comment was read. If not, make it a decision row with two readings. |
| A comment asks for something the material does not contain (a quote, a number) | Do not write one. Decision row: say what is needed and where it would go. A placeholder in blue is fine if it is obviously a placeholder to confirm, such as a date the reviewer guessed. |
| A comment is attached to text the author has since rewritten | Apply it to the new text only if it still applies. Otherwise decline with that reason. |
| A comment lands on a passage the author said to leave alone | Decision row, whoever the reviewer is. Put the suggested wording in the result and leave the passage as it is. If the comment doubts a claim there, mark the claim `{?...?}` so it stays in front of the author. |
| A claim is removed in one place but has to stay in another (a protected passage) | The row is `changed`, and its result says where the claim remains and why. Mark the remaining one `{?...?}` and list it under `check`. |
| Two comments from the same reviewer disagree | The later one wins. Say so in the row. |
| A tracked change conflicts with a comment | Treat the tracked change as that reviewer's suggestion and handle it like any other conflict. |
| A comment asks for a section to move | Move it without rewording. Moved text is not marked as changed, and the row says what moved where. |
| A comment asks for a new paragraph break or to join two paragraphs | Make the break. The mark `{+¶+}` shows where. |
| A reviewer asks for a large cut | Cut what was asked and list it under `removed`. If the cut strands a later reference ("as noted above"), fix that reference and record it under `other_changes`. |
| The author replied in the thread ("Agreed, I'll find the source") | The author's reply is the decision. Keep the text, mark it `{?...?}` as waiting on what the author promised, and make it a decision row that says what is still owed. |
| A sentence next to an edit would read better gone | Leave it. A cut needs a comment that asked for it, and the build fails on one that has none. |
| The author gives a final wording in the chat | That wording is used exactly, like quoted replacement text from a reviewer, and it settles any comment on that passage. |
