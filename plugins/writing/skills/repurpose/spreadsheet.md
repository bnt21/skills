# Optional extra: write the plan into a spreadsheet

This is an add-on to the core skill, not a requirement. Use it only when the user asks for the plan in a specific spreadsheet and Claude has a spreadsheet connector or tool in this session (Google Sheets, Excel online, Airtable, Notion, or similar) that can read a sheet's header row and add rows to it.

**What the connector touches.** It reads the sheet and adds rows to it, using the user's own sign-in. The plan and drafts are written into that sheet, where everyone the sheet is shared with can see them. Say this once before the first write, and name the sheet.

**Fallback.** With no connector, or if any step below fails, stop writing and hand over the CSV file from the core skill. Any spreadsheet app can open or import a CSV file. In Google Sheets: open the spreadsheet, click File, then Import, pick the CSV, and choose "Insert new sheets" so nothing already there is replaced. Say which step failed and what, if anything, was already written. Never leave a half-written sheet without saying so.

## Before writing

1. **Build the plan first.** Run the core workflow to the end, including `scripts/plan.py build`. Only a plan that passed its checks goes into a sheet. The CSV is the record of what will be written.
2. **Read the sheet's header row and a few existing rows.** The sheet's own columns decide where things go. Never assume the columns from memory or from an earlier session.
3. **Look for this source in the sheet.** Search for the source's title and its link. If rows for it already exist, stop and ask whether to update them. Do not add a second set beside them.
4. **Map the columns and show the mapping** before the first write: which plan field goes into which column, and which of the sheet's columns will be left blank. A column the plan has no value for stays blank. Never fill a column with a guess to make the row look complete.
5. **Use the sheet's own values.** Where a column takes a fixed set of values (a status, a type, an owner), read the allowed values from the sheet and pick from them. If none fits, leave the cell blank and say so.

## Writing

- **Add rows. Never overwrite, sort, or delete what is there.** New rows go at the end of the table, or where the sheet's sort order puts them if it is kept sorted.
- **A plan with many rows goes in its own sheet or tab.** Then the team's main tracker gets one summary row that links to it. Twenty rows for one source bury everything else in a shared tracker. The summary row carries the source's title, its link, the link to the plan, today's date, and a count ("9 social posts, 3 engagement ideas, 4 bigger ideas, 6 other formats").
- **One row per piece, and one row per variant.** Three ad variants are three rows.
- **Titles and labels are copy.** They are read by everyone downstream and reused in later documents, so they pass the same checks as the drafts: house terms, no em dashes, no hype.
- A new row's status is the sheet's word for "not started" or "draft." Never mark anything as approved, scheduled, or published.

## After writing

1. Read the sheet back and count the rows added. The count must match the plan.
2. Check one long draft cell for cut-off text. Some tools shorten long cells.
3. Report: the sheet's link, how many rows were added and where, the summary row if one was made, the columns left blank, and anything that did not go in.

## Cells that look like formulas

A cell that starts with `=`, `+`, `-`, `@`, a tab, or a line break can be read by a spreadsheet as a formula. So can the full-width forms of the first four. In the CSV file, `scripts/plan.py` puts a single quote in front of any such cell and wraps every cell in double quotes. That follows OWASP's guidance on CSV injection. It has not been tried in every spreadsheet app, and OWASP itself says no one method is safe in all of them, so read a cell that starts with one of those characters before trusting it. In some apps the single quote shows as part of the text: a post that starts with a handle appears as `'@northwind`. The Markdown file has the text with nothing added. When writing rows through a connector, write them as plain text values, never as formulas.

## Three tabs

When the user wants the plan split up, `scripts/plan.py build --split` writes three CSV files: the calendar (every dated row), the formats (the checklist, with skipped ones and their reasons), and the bigger ideas. Each becomes one tab.
