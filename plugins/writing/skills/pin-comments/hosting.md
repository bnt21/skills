# Hosting a review page (optional extra)

The review page works as a file. Hosting it is a convenience: reviewers open a link instead of an attachment, and, if the host can run a small piece of code, everyone shares one live comment thread instead of exporting files.

This extra needs Claude Code (or any setup that can reach the user's host) and the user's own hosting account. Nothing in this skill deploys anywhere by itself, and no host, domain, or account is built in.

**Fallback, always available:** send the page file. Each reviewer exports their comments, and `comments.py read` merges the files.

## Contents

- Ask first
- Level 1: host the file
- Level 2: one shared thread
- The comments endpoint the page expects
- Rules for the endpoint
- Rules for deploying
- Pages drawn by a web app
- Testing a change to the endpoint

## Ask first

Deploying is never automatic. Before anything is published, tell the user, in plain words:

- the exact address the page will have, and on which site and account;
- who can open it (anyone with the link, unless their host puts a login in front of it);
- that with a shared thread, comment text and reviewer names are stored on their host;
- what else is on that site, and that it will not be touched.

Then wait for a clear yes for that page. A yes for one page is not a yes for the next.

## Level 1: host the file

Upload the page to any static web host the user already has. Nothing changes in how it works: each reviewer's comments stay in their own browser, and they still export and send them.

Build the page as usual. It is one file with nothing beside it, so it works at any address, with or without a trailing slash.

## Level 2: one shared thread

Build with the address of a comments endpoint on the user's host:

```
python3 S/build_page.py --source draft.md --out W/pricing-review.html --shared-api https://reviews.example.com/api/comments
```

or set `"shared_api"` in the house-rules settings. The page then reads and writes comments at that address, and the build prints a note saying it is no longer a no-network file.

What changes for reviewers: a comment shows for everyone within a few seconds, resolving and deleting too. Export and Import still work, which is how a thread is backed up or moved.

Comments given to the build with `--comments` are not used on a shared page, because the server's list is the only source. Open the page once and add them with **More, Import comments**.

## The comments endpoint the page expects

Two requests, both JSON. The user's host implements them in whatever it offers (a serverless function, a small app, a form backend with a database). This skill ships no server code.

**Read the thread**

```
GET <address>?page=<page id>
200  {"comments": [ {comment}, {comment}, ... ]}
```

A bare JSON list is accepted too. Return every stored comment for that page id, unchanged.

**Write one change**

```
POST <address>
Content-Type: application/json

{"page": "<page id>", "op": "put",    "comment": {the whole comment}}
{"page": "<page id>", "op": "patch",  "id": "<comment id>", "fields": {"status": "resolved"}, "updated": 1767225600000}
{"page": "<page id>", "op": "reply",  "id": "<comment id>", "reply": {"id": "r_...", "author": "...", "text": "...", "at": 1767225600000}}
{"page": "<page id>", "op": "delete", "id": "<comment id>", "updated": 1767225600000}
```

Answer any 2xx on success. Answer 404 to a `patch` or `reply` for a comment that no longer exists; the page tells the reviewer their change had nothing to apply to and moves on. Answer 5xx (or do not answer) when the write did not happen; the page keeps the change and sends it again.

A comment is a JSON object with an `id` the browser made up, plus `kind`, `text`, `author`, `created`, `updated`, `status`, `anchor`, `replies`, and sometimes `replace` and `proposal`. Store it whole and give it back whole, including fields the endpoint does not know.

If the page and the endpoint are on different addresses, the endpoint must allow the page's origin (CORS), including the `Content-Type` header on POST.

## Rules for the endpoint

**The server's list is the truth.** The page shows what the server returns, plus its own changes the server has not confirmed yet. It never mixes in an old copy from the browser. Keep it that way on the server side too: a delete removes the comment for everyone, for good.
- A thread that merged each browser's saved copy back in brought deleted comments back to life every time another reviewer opened the page.

**One change is one write.** Each POST must land whole or not at all, and two reviewers writing at the same moment must both succeed. Append a reply to the stored comment in one statement; do not read the comment, add the reply, and write it back.

**`put` twice is the same as `put` once.** Ids come from the browser so that a retry after a dropped connection cannot make a duplicate. Store by id.

**Keep each page's thread separate.** The page id is the namespace. Never return one page's comments for another.

**No secrets in the page.** The page is public HTML. Database passwords and service tokens stay on the host, inside the endpoint. A second site that wants the same thread reaches the same endpoint (a rewrite or proxy rule on that site); it never gets a copy of the credentials.

**Nobody can clear the thread from the page.** The page lets a reviewer delete their own comments in one step, and any single comment after a confirmation. Do not add an endpoint that wipes a page's thread without a login.

**Limit what a stranger can do.** Anyone with the link can post. Cap the size of a request, and consider a login or a secret path if the draft is sensitive.

## Rules for deploying

Each of these cost a live review once.

**Deploy only to the site the user named.** Never create a new site or project, and never change or delete any other one, unless asked in those words.

**On many hosts a deploy replaces the whole site.** Whatever folder is published becomes everything that is live; a review page that is not in that folder disappears, even though nobody deleted it. Before every deploy, list the pages that are live now and confirm each one is in the folder being published. If two folders on the computer publish to the same site, bring them together first.
- A new review was once published from a folder that held only that review. A colleague's page, with their comments on it, went offline until someone noticed.

**One folder per review page, and never write into another page's folder.** Keep a simple index page that lists the live reviews, and rebuild it when a page is added or removed. To retire a review, delete its folder and rebuild the index.

**Every page comes from a build.** Never drop a hand-made page into the published folder. If that folder is wiped and rebuilt on the next deploy, a hand-placed page vanishes with it.

**If a page is missing after a deploy, look before you say it was never built.** Check the folder on disk, other folders that publish to the same site, and the host's previous deployment (most hosts keep serving it at its own address). Put the page back and deploy again. Its comments return with it, because they belong to the page id, not to the deploy.

**Use the same page id for the same page.** A rebuild with a new id shows reviewers an empty thread. Start a new id only for a new round (see Rounds and versions in SKILL.md).

**When a site moves, keep the old address forwarding.** Pages already sent out have the old comments address written into them. Leave a forwarder at the old address, and never replace it with anything else.

**After a deploy, check what is served, not what was uploaded.** Fetch the page's address and look for a sentence that is new in this version. Then say that a reviewer who has the page open may need to reload.

## Pages drawn by a web app

A page saved from a site built with an app framework loads its code from paths on its own site. Hosted somewhere else, it stays blank unless those paths are also served there (a rewrite or proxy rule to the original site). That is host configuration and depends on the user's host. Two rules hold on any host:

- Keep the saved HTML byte for byte. The build already adds its one block at the end and starts the tools only after the app has finished drawing.
- Never strip the app's scripts or force hidden parts visible to get a stable page. If the app cannot be made to run on the review address, review the text instead, and say why.

Parts of such a page that keep changing by themselves (rotating headlines, sections that load on scroll) can drop a comment's words for a moment. The page ties the comment back on when the words return. For those parts, prefer **Suggest** on exact words over a pin on a moving spot.

## Testing a change to the endpoint

Before a changed endpoint goes live, try it with two browsers open on the same page:

1. Post in one; it shows in the other within a few seconds.
2. Reply, resolve, and delete in one; each shows in the other.
3. Post and delete in both at the same moment; reload both; both show the same list, and nothing deleted comes back.
4. Stop the endpoint, post a comment, start it again; the comment arrives without being typed again.
