# Domain packs

A domain pack is a plain file of what a careful expert in one field, or on one product, already knows: the facts that do not change, the sources worth trusting, and the mistakes that keep getting published. The skill works without one. With one, it catches errors that no general check would: the wrong value for a fixed fact, a feature credited to the wrong product, and the simplification everybody repeats that happens to be false.

Write a pack for the subject you publish about most. One page is enough to start. Add a line every time a correction comes back from a reviewer.

## Contents

- Where a pack goes
- What goes in a pack
- How the skill uses each part
- Rules for pack entries
- A small example
- Large packs

## Where a pack goes

A pack is named in the house rules, so it loads whenever the skill runs.

- **One project.** Put the pack next to the project's house rules, for example `.claude/house-rules/fact-check/tally-pack.md`, and name it in `.claude/house-rules/fact-check.md`:

  ```
  Domain packs (paths are relative to this file's folder):
  - fact-check/tally-pack.md: load for anything about Tally or invoicing.
  ```

- **Everything you do.** The same, under `~/.claude/house-rules/`.
- **The Claude apps.** Add the pack to a Project, or attach it to the chat, and say "use this as the domain pack." A short pack can also be pasted into the message.

A pack can also be written straight into the house rules file when it is short.

## What goes in a pack

Seven sections. Use the ones you need and leave out the rest. The headings can be worded your way; the skill reads the content.

| Section | Holds | Each entry needs |
|---|---|---|
| Facts | Values that are fixed or change rarely: limits, prices, dates, specifications, names | The fact, its source, the date it was last confirmed |
| Trusted sources | Where the truth lives for this field, best first | The source, what it is the authority on |
| Not sources | Sites and document types that never count as proof here | The site or type, and what to look for in its place |
| Common mistakes | Wrong or misleading statements that keep appearing | The statement as usually written, how bad it is (Wrong, Misleading, or Incomplete), what is true, the source |
| What a complete explanation includes | For each subject you explain often, the points a reader must be told | The subject, the points, which ones are basic and which are advanced |
| Figures that change | Numbers that need a date and a fresh look before every publication | The figure, who measures it, where to get today's value |
| Names and terms | Current names, retired names, terms that get mixed up | The right term, the wrong one, since when |

## How the skill uses each part

- **Facts** settle fixed-fact and product claims. In a standard check, a matching entry verifies a claim, and the report gives "domain pack" and the entry's own source. In a strict check, the entry's source is fetched and quoted again.
- **Trusted sources** are searched first and ranked above general results. **Not sources** are never quoted as evidence, and a link to one is flagged with what to cite in its place.
- **Common mistakes** drive the first whole-draft pass. The match is on meaning, so write each entry the way the mistake usually appears, and add other common wordings if there are any.
- **What a complete explanation includes** drives the "what was left out" pass. Without it, the skill only flags an omission that makes a stated claim misleading.
- **Figures that change** always go on the "a person should look at" list, with where to get the current value.
- **Names and terms** catch a retired product name, two similar terms swapped, and a feature credited to the wrong plan or product.

Phrases worth catching mechanically can also go in `fact-check.json` beside the house rules, under `watch_phrases`, and the worksheet script will list every sentence that uses one. The same file takes `not_citable_domains`, `own_domains`, `known_acronyms`, and `standard_prefixes` (how the field names its numbered standards, such as "NFPA" for "NFPA 70", so the script lists each reference as a named standard to check).

## Rules for pack entries

- **Every fact carries its source and the date it was confirmed.** An entry with no source is a lead: it can make a claim Plausible, never Verified.
- **A pack never outranks a primary source.** When the two disagree, the primary source wins, and the report says the pack entry is out of date so it can be corrected.
- **Entries age.** A "Facts" entry about a product is checked again after every release. A pack that is never updated becomes a source of confident errors.
- **Write what is true, not only what is false.** "The limit is 500 invoices a month on the Starter plan" is more useful than "do not say unlimited."
- **Keep private facts private.** A pack may hold unpublished details. A fact confirmed only from the pack is verified for the author and still uncited for the reader (see Citing in [method.md](method.md)).
- **No opinions.** "Our product is the best in its class" is not a fact for the pack.

## A small example

A pack for a made-up invoicing product. The addresses are placeholders.

```
# Domain pack: Tally (invoicing app)
Last reviewed: 2025-06-02, after the 3.0 release.

## Facts
- Tally opened to the public on March 9, 2021. Source: company announcement, tally.example.com/blog/launch. Confirmed 2025-06-02.
- Plans: Starter ($12 a month, up to 500 invoices a month), Studio ($29 a month, no invoice limit). Source: tally.example.com/pricing. Confirmed 2025-06-02.
- Recurring invoices shipped in 3.0 (May 2025), on both plans. Source: release notes, tally.example.com/releases/3-0. Confirmed 2025-06-02.
- The 2024 security audit covered the payments module only. Source: auditor's summary letter (private, on file). Confirmed 2025-01-15.
- Bank sync is in closed beta, Studio plan only. Not generally available. Source: product lead, 2025-05-20.

## Trusted sources
1. Release notes (tally.example.com/releases): what shipped, and when.
2. Pricing page: prices and plan limits.
3. Help center: how each feature works.
4. The Freelancers Guild annual survey (the study itself, not coverage of it): payment statistics.

## Not sources
- Review aggregator sites: star ratings change daily and cannot be cited. Cite a dated, named review or nothing.
- Our own landing pages, for any comparison with a competitor.

## Common mistakes
- "Tally is fully audited." Wrong. The audit covered the payments module. Say "Tally's payments module was audited in 2024."
- "Unlimited invoices." Misleading unless the sentence names the Studio plan. Starter stops at 500 a month.
- "Tally syncs with your bank." Wrong in the present tense: bank sync is in closed beta. Say "bank sync is in beta on the Studio plan."
- "Tally sends your invoices for you." Incomplete: only recurring invoices send without a click. One-off invoices are sent by the user.

## What a complete explanation includes
Recurring invoices
- Basic: the schedule is set once per client; each invoice still appears in the list before it sends; a paused client skips a cycle.
- Advanced: tax changes apply from the next cycle, not the current one.

## Figures that change
- Number of active users. Measured by the data team; ask for the figure and its date. Never reuse the number from an older post.

## Names and terms
- "Smart Send" was renamed "Recurring invoices" in 3.0. Use the new name.
- "Plan" is what a customer pays for. "Workspace" is where a team works. A plan can hold several workspaces.
```

With this pack loaded, a draft that says "Tally, fully audited and now syncing with your bank, sends unlimited invoices" comes back with three findings, each with the true statement and its source, with no web search at all.

## Large packs

A pack over a few hundred lines loads slowly and crowds out the draft. Split it by subject, one file each, and say in the house rules when each one is needed:

```
Domain packs (paths are relative to this file's folder):
- fact-check/pricing-and-plans.md: load always.
- fact-check/security.md: load when the draft mentions security, audits, or compliance.
- fact-check/common-mistakes.md: load always.
```

Give each file over 100 lines a contents list at the top, so the right section can be found without reading the whole file.
