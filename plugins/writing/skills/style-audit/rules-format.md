# The rules file

A rules file is the part of a style guide that a script can check. It is a plain Markdown file: headings, tables, and ordinary sentences. Anyone who can fill in a table can write one. [starter-rules.md](starter-rules.md) is a filled example to copy.

## Contents

- How the file is read
- Banned terms
- Retired terms
- Casing
- Flag for judgment
- Columns every term table can have
- How a term is matched
- Leave alone
- Names that keep capitals
- Surfaces
- Metadata
- General checks
- Patterns (advanced)
- Several rules files
- Checking a rules file
- Mistakes the script stops on

## How the file is read

- The script reads tables that sit under these headings: **Banned terms**, **Retired terms**, **Casing**, **Flag for judgment**, **Leave alone**, **Names that keep capitals**, **Surfaces**, **Metadata**, **General checks**. The heading can be any level (`#`, `##`, `###`). Capital letters in the heading do not matter.
- A smaller heading under one of those headings stays part of it, so one section can hold several tables: `## Retired terms`, then `### Product names` with one table and `### Spellings` with another.
- Everything else in the file is ignored by the script and read by Claude: sentences, lists, and tables that are plainly not rule tables. Put the rules that need judgment there, in plain words.
- A table that has the columns of a rule table ("Word" and "Instead", say) but sits under some other heading, or under none, stops the run with a message. Its rows would otherwise be skipped without a word. Move it under the right heading. To keep a table like that in the file as an example, put it under a heading that starts with "Notes".
- Every table needs a header row and a row of dashes under it.
- Columns can be in any order. Leave a cell empty when it does not apply. Leave out a column that no row uses.
- Text inside a code fence (three backticks) is skipped, so an example table inside a fence is never read as a rule.

## Banned terms

Words and phrases that are wrong wherever they appear.

```
## Banned terms

| Term | Use instead | Note |
|---|---|---|
| synergy | | Say what the two things do together. |
| best-in-class, world-class | the fact behind the claim | No self-praise. |
```

- **Term** (required): one term, or several separated by commas.
- **Use instead.** What to write. Leave it empty when the fix is to cut the word.
- **Note.** The reason. It is shown with every finding.

## Retired terms

Old names and old spellings, each with its replacement.

```
## Retired terms

| Old term | Use instead | Also look for | Note |
|---|---|---|---|
| Relay Lite | Relay Starter | lite plan, free tier | Renamed in March. |
| Team Inbox | Shared Inbox | group inbox, inbox for the whole team | |
```

- **Old term** (required) and **Use instead** (required).
- **Also look for.** Phrases that describe the old thing without naming it. A feature renamed from "Team Inbox" lives on in copy as "the group inbox". Each of these phrases is listed for a person to judge, never as an error. Fill this in for any term where the audit has to end with "none remain": a search by name alone cannot support that claim.
- The script also looks for each old name in file names, link addresses, and code (`team-inbox.md`, `/help/team_inbox`, `teamInbox`). Those hits are listed for a decision, because renaming a file or a link needs a redirect or every pointer to it updated.
- A retired row works for any fixed string, not only words: an old phone number, an old address, an old price, an old color code.

## Casing

Terms that have exactly one right form. The script finds the term written any other way: different capitals, a hyphen where there is a space, split in two, or closed up.

```
## Casing

| Write it as | Except | Note |
|---|---|---|
| Relay | | The product. The verb stays lowercase: judge each hit. |
| PayLink | | One word, capital L. |
| internet | start of sentence | |
| sign-in | start of sentence | The noun. The verb is "sign in". |
```

- **Write it as** (required): the term in its one right form. `PayLink` flags "Paylink", "paylink", "Pay Link", and "pay-link". `sign-in` flags "signin" and "Sign-In".
- **Except.** Where another form is right.
  - `start of sentence` allows a capital first letter when the term opens a sentence, a heading, a bullet, a button, a label, or a table cell. Use it for ordinary lowercase words (`internet`). Leave it off for names that stay lowercase everywhere (`iPhone`, `macOS`).
  - An exact phrase allows that phrase as typed: for `internet`, the exception `Internet Safety Week` keeps the name of the event. Separate several with commas.
- A line typed entirely in capitals (a small label over a heading, for example) is not checked for casing.
- When the term stands alone in bold or in quotation marks, the finding is marked "to review": the copy may be quoting a button or menu label, which keeps the label's own capitals.
- A word that is a name in one sense and an ordinary word in another (the product "Relay", the verb "relay") belongs here. The script lists every hit that is not in the exact form. A person decides which ones are the name.

## Flag for judgment

Words that are right in one sense and wrong in another. Nothing here is an error until a person says so.

```
## Flag for judgment

| Phrase | Question |
|---|---|
| free | Only Relay Starter is free. Is this sentence about Starter? |
| users | "People" in product copy. "Users" only in developer docs. |
```

- **Phrase** (required) and **Question**: what the person judging the hit should ask.

## Columns every term table can have

| Column | What it does |
|---|---|
| Except | Phrases in which the term is fine, typed exactly as they appear. A banned "seamless" with the exception `Seamless Pay` leaves the product name alone. |
| Severity | `high`, `medium`, `low`, or `review`. Without it: banned and retired terms are high, casing is medium, flags are review. |
| Skip on | Surfaces where the rule does not apply (see Surfaces). A retired name is correct in a changelog; text published under an older standard and not being rewritten keeps its form. |
| Only on | Surfaces where the rule applies, and nowhere else. Use `Skip on` or `Only on`, never both in one row. |
| Note | The reason, shown with each finding. |

## How a term is matched

- Capitals are ignored for banned, retired, and flagged terms: `synergy` finds "Synergy" and "SYNERGY".
- A space or a hyphen in a term matches either: `best-in-class` finds "best in class".
- Plain plurals are found: `reply template` finds "reply templates", and `synergy` finds "synergies".
- Whole words only: `port` does not find "portal". A single word inside a hyphenated word is treated the same way: a retired `Pro` does not flag "pro-rated", and the script lists it only as a note to review. A term that has its own hyphen is still found: `e-mail` finds "e-mail".
- A term split across a line break, or across bold and plain text, is still found.
- Curly and straight quotation marks are treated as the same.
- A hit that is already the replacement is not flagged: with `Explorer` retired in favor of `Relay Explorer`, the phrase "Relay Explorer" is left alone.
- Code, web addresses, and email addresses are not read as prose.
- When two rules match the same words, the longer match is reported.
- Do not put a note in the term cell. `free (when it means the Starter plan)` is not a term, and the script stops with a message. The note goes in the Note or Question column.
- When only capitals differ ("Shared inbox" against "Shared Inbox"), use a Casing row. It is shorter and it catches every wrong form.

## Leave alone

Phrases that are never flagged, whatever the other rules say: legal names, the titles of other people's work, a product that keeps an old word.

```
## Leave alone

- Team Inbox Classic
- World-Class Support Award
```

A bulleted list, one phrase per line. For a single run, the same thing can be passed to the script as `--allow "Team Inbox Classic"`.

## Names that keep capitals

Names that stay capitalized inside a sentence-case heading, so "Set up Relay Starter" is not reported as Title Case.

```
## Names that keep capitals

- Relay Starter
- Saved Replies
```

Terms in the Casing table, old names in the Retired table, abbreviations in capitals, and words with a capital inside them (PayLink) are already treated as names. So is a word that is capitalized mid-sentence, and never lowercase, in the body of the files being audited.

## Surfaces

A surface is a place the copy appears: the website, the help center, print. Each can have its own heading rules, and any term rule can be skipped on a surface.

```
## Surfaces

| Surface | Files | Heading case | Headings end with |
|---|---|---|---|
| default | | sentence | any |
| help | help/* | sentence | no period |
| web | site/* | sentence | period |
| print | print/* | title | any |
| changelog | CHANGELOG.md | any | any |
```

- **Surface** (required): a name of your choosing. `default` covers every file that no other row claims.
- **Files.** File patterns, separated by commas (`help/*`, `*.help.md`). The first row that matches a file wins. To treat every file in a run as one surface, pass `--surface help` to the script.
- **Heading case.** `sentence` (only the first word and names are capitalized), `title` (each main word is capitalized), or `any`.
- **Headings end with.** `period` (a question mark or exclamation mark also counts), `no period`, or `any`.

With no Surfaces table, heading case is not checked against a rule. The script then reports only headings that mix the two styles in one set of files.

## Metadata

Length limits for the page title and description, in characters, and tags a page must have.

```
## Metadata

| Field | Shortest | Longest | Required | Ignore suffix after |
|---|---|---|---|---|
| title | 30 | 60 | yes | pipe |
| description | 70 | 160 | yes | |
| og:title | | | yes | |
```

- **Field.** `title`, `description`, `og:title`, `og:description`, `twitter:title`, `twitter:description` (these have a length), and `canonical`, `og:type`, `og:image`, `twitter:card` (these are only present or missing).
- **Shortest**, **Longest**: whole numbers. Leave empty for no limit.
- **Required.** `yes` or `no`. On a Markdown file, only `title` and `description` can be required, and only when the file has front matter.
- **Ignore suffix after.** `pipe`, `dash`, or `colon`. With `pipe`, the title "Set up your inbox | Relay Help" is measured as "Set up your inbox", and the finding shows both counts.

Without this table the defaults are: title at most 60 characters, description at most 160, and both expected on a full HTML page. Those two numbers are common working limits, not a rule from any search engine: Google states that it sets no length limit for either and shortens them to fit the screen. Change them to whatever the style guide says.

In HTML, the title is the `<title>` tag and the description is the `description` meta tag. In Markdown, they are the `title` and `description` lines of the front matter (`seo_title`, `meta_title`, `meta_description`, and `seo_description` are read first when present).

## General checks

These run on every audit, with or without a rules file. Switch one off like this:

```
## General checks

| Check | Setting |
|---|---|
| alt text | off |
```

| Check | What it reports |
|---|---|
| doubled words | "the the". "had had" and "that that" are listed for review, since they can be right. |
| articles | Two articles in a row ("a the"), and "a" or "an" before the wrong sound ("a apple"). |
| sentence starts | A sentence that begins with a lowercase letter. |
| inconsistent spelling | One word written two ways in the same set of files: "e-mail" and "email", "GitHub" and "Github". |
| link text | Link text such as "click here" or "here", and links with no text. |
| alt text | Images with no alt text, or an empty one. |
| one h1 | More than one top heading in a file, or an HTML page with none. |
| local links | A link to a file that is not there, or to a place on the page that does not exist. Web links are not opened. |
| mixed heading case | With no Surfaces table: headings in two styles, sentence case and Title Case, in one set of files. |

## Patterns (advanced)

A term written between slashes is a pattern (a regular expression), for rules a plain term cannot express. It must be alone in its cell.

```
| Phrase | Question |
|---|---|
| /\$\s?\d/ | No prices outside the pricing page. |
| /\b\d+ years of\b/i | Counts of years go out of date. Use "since 2016". |
```

A pattern matches capitals exactly unless it ends in `/i`. Write a `|` inside a pattern as `\|`, so the table does not read it as a column break. Most rules files need no patterns.

## Several rules files

Rules load in this order:

1. `~/.claude/house-rules/style-audit.md`: personal rules, for everything.
2. `.claude/house-rules/style-audit.md` in the project: that project's rules.
3. Any file named with `--rules`.

When two files name the same term, the later file's row replaces the earlier one, whichever table each row is in. That is how a client's rule overrides a personal one: a personal file can ban "leverage" while one client's file lists it under Leave alone. Surfaces and metadata fields are replaced by name in the same way. Leave-alone phrases and names add up.

`--no-house-rules` uses only the files named with `--rules`.

## Checking a rules file

```
python3 <skill folder>/scripts/audit.py --rules my-rules.md --no-house-rules --show-rules
```

This reads the file, stops on any mistake, and lists every rule as the script understood it. Run it after every change to a rules file. It also lists any other table in the file that was left unread.

## Mistakes the script stops on

Each one stops the run with a single line that names the file and the line. Nothing is audited until it is fixed, so a broken rule can never pass for a clean result.

- A column the table does not have ("column not recognized"), or a required column missing.
- A rule table under a heading that is not a rules section, or under no heading.
- A row with no term, or a retired term with nothing to use instead.
- The same term listed twice in one file.
- A heading that is nearly a section name ("Baned terms").
- A severity, heading case, or setting that is not one of the allowed words.
- A length that is not a whole number, or a shortest length above the longest.
- A surface named in "Skip on" or "Only on" that is not in the Surfaces table.
- A note in brackets inside a term cell.
- A pattern that is not valid.
- A file named with `--rules` that holds no rules at all.
