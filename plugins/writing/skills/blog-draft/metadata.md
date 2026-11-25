# The metadata block

The fields a CMS asks for when a post is published. They are written as the first lines of the draft file and checked by the script.

Every length here is a default the house rules can change. None is a platform limit: Google publishes no character limit for a title or a meta description and cuts both "as needed, typically to fit the device width" (Google Search Central, read November 2026). The defaults are lengths that usually show whole on a phone.

## The six fields

**`title`**: the title as search results and the browser tab show it.

- 60 characters or fewer. Count it.
- A claim, with what makes this different at the front. Never a category label.
- The same as the headline, unless the headline runs long. Then this is the shorter form.
- No self-praise ("leading," "cutting-edge"). A reader cannot check praise.
- If the CMS adds the site name, it goes after the title and is not counted.

**`description`**: the line under the title in search results.

- 110 to 155 characters. Count it.
- One checkable fact and what it means for the reader. "Import now runs overnight. In the March pilot, 212 of 240 accounts needed no manual fixes."
- A fact here is a public claim. It comes from the source material like any other.
- Written for this post only. Never a string of keywords.

**`slug`**: the last part of the post's address.

- Lowercase words joined by hyphens, with no other marks. Google recommends hyphens to separate the words, and readable words over ID numbers (Google Search Central, read November 2026).
- Six words or fewer: the words someone would search for. Drop "a," "the," and the date.
- Never change the slug of a post that is already published.

**`excerpt`**: the line shown on the blog index, in the email, and on social cards.

- 300 characters or fewer. One or two sentences.
- A teaser. It poses the question or states the claim, and the post holds the answer. It is not the description again.

**`tags`**: how the site groups posts.

- One to five.
- When house rules list the site's tags, choose from that list and never coin a new one. With no list, propose plain topic words and say they are proposals.
- No needless qualifiers: on the company's own blog, "Security," not "Northwind Security."

**`image_alt`**: what the cover image shows, for people who cannot see it.

- 150 characters or fewer.
- If the image has words on it, the alt text gives those words first, then describes the picture: "Import runs overnight title with visual of a spreadsheet turning into an invoice." The W3C's guidance for images of text is that the alternative "must contain the same text presented in the image." A description of the picture alone drops the words every sighted reader sees.
- Start with what it shows. Not "Image of."
- If the image does not exist yet, write the alt text for the image the brief asks for, and say so in the report.

## Optional fields

Add any of these when the house rules or the user ask for them. They are kept in the order written and shown in the metadata block.

| Field | What goes in it |
|---|---|
| `author` | The byline, exactly as the material gives it. Never guess one. If none is given, `[AUTHOR NEEDED]`. |
| `image_brief` | One or two sentences telling a designer what the cover image should be (see below). |
| `status` | `draft`. This skill never marks a post as published. |
| `publish_date` | Only when the user gives one. |

A cover image brief starts with the literal subject (the device, the screen, the diagram), names the moment in the post it should capture, and ends with what the image must communicate. It names any reference photos, or says there are none, and gives exact sizes when they are known. It does not open with a metaphor ("Capture the spirit of..."), and it never makes the designer read the whole post to understand it.

## Rules for the whole block

- The block is finished copy, ready to paste into the CMS. It holds no questions and no notes to the user. Those go in the report.
- Every field label is formatted the same way. The script writes the block, so a hand-added field does not end up looking different from the rest.
- A fact, a number, or a name in any field is checked against the source material, the same as the post.
- A placeholder in a field (`[AUTHOR NEEDED]`) is listed under "Needs you," like any other.
