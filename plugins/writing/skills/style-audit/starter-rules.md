# Style rules: Relay (a made-up example)

A starter rules file for the `style-audit` skill. Every name in it is invented. Copy it, replace the rows with your own, and delete the sections you do not need. The format is explained in [rules-format.md](rules-format.md).

Anything outside the tables is for people. Write the rules a script cannot check here in plain sentences (tone, claims, when a word is right and when it is wrong), and they will be read before every audit.

Our voice: plain, direct, second person. No price appears outside the pricing page. A feature that has not shipped is never described in the present tense.

## Banned terms

Words that never appear, whatever the context.

| Term | Use instead | Note |
|---|---|---|
| synergy | | Say what the two things do together |
| best-in-class, world-class | the fact behind the claim | No self-praise |
| leverage | use | |

## Retired terms

Old names, each with its replacement. "Also look for" holds the words people use to describe the old thing without naming it.

| Old term | Use instead | Also look for | Skip on | Note |
|---|---|---|---|---|
| Relay Lite | Relay Starter | lite plan, free tier | changelog | The plan was renamed. The old name is correct in the changelog. |
| Team Inbox | Shared Inbox | group inbox, inbox for the whole team | changelog | |
| Quick Reply | Saved Replies | canned response, reply template | changelog | |
| e-mail | email | | | |

## Casing

Terms with one exact form. Any other capital, hyphen, or spacing is flagged.

| Write it as | Except | Note |
|---|---|---|
| Relay | | The product. The verb stays lowercase ("we relay your message"), so every lowercase hit is judged. |
| Shared Inbox | | The feature name. "A shared inbox" as a general idea is lowercase: judge each hit. |
| Premium | | The plan. The adjective ("premium support") is lowercase: judge each hit. |
| PayLink | | One word, capital L. |
| internet | start of sentence | |
| sign-in | start of sentence | The noun. The verb is "sign in". |

## Flag for judgment

Words that are right in one sense and wrong in another. The script lists each one; a person decides.

| Phrase | Question |
|---|---|
| free | Is this sentence about Relay Starter, the only free plan? |
| users | Product copy says "people" or "teammates", and only developer docs say "users": which is this? |
| soon, coming soon | Has it shipped, and if not, is there a date to give in its place? |

## Leave alone

Phrases that are never flagged, even when a rule above would match them.

- Team Inbox Classic
- World-Class Support Award

## Names that keep capitals

Names that stay capitalized inside a sentence-case heading. Terms in the Casing table are already known.

- Relay Starter
- Relay Premium
- Saved Replies

## Surfaces

Heading rules for each place the copy appears. The first row whose file pattern matches a file is used; `default` covers the rest.

| Surface | Files | Heading case | Headings end with |
|---|---|---|---|
| default | | sentence | any |
| help | help/* | sentence | no period |
| web | site/* | sentence | period |
| print | print/* | title | any |
| changelog | CHANGELOG.md | any | any |

## Metadata

Lengths in characters, for page titles and descriptions.

| Field | Shortest | Longest | Required |
|---|---|---|---|
| title | 30 | 60 | yes |
| description | 70 | 160 | yes |
