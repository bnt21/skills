# Skills repo: how a skill is built here

Public skills for writers and marketers. Each one is a general foundation; a user's own rules layer on top through house rules. Everything in this repo is public-facing: no client names, coworker names, unshipped copy, internal paths, or machine details.

## Layout

- `plugins/writing/skills/<skill>/SKILL.md` plus its reference files and `scripts/`.
- `zips/<skill>.zip` is built by `python3 tools/build_zips.py`; rebuild after any change to a skill.
- `.claude-plugin/marketplace.json` and `plugins/writing/.claude-plugin/plugin.json` are the Claude Code install manifests. Check with `claude plugin validate .`.

## Rules for every skill

1. **Works in the Claude apps and in Claude Code.** The core job must finish with only what an uploaded skill has: its own files, Python's standard library, and the conversation. No local server, no API keys, no network calls in the core path. Anything that needs a local machine (writing back to a Google Doc, a local review server) is an optional extra, clearly marked, and the skill says what the fallback is.
2. **Scripts degrade to instructions.** If a script cannot run, SKILL.md says how to do the step by hand and to say so in the result. Scripts print readable errors, never a traceback, and exit 2 on an error so it cannot be mistaken for a result. Temporary files go in the system's temporary folder and are deleted. A script that imports a sibling file sets `sys.dont_write_bytecode = True` first, so nothing is ever written into the skill's own folder.
3. **House rules, same wording in every skill.** Order: the conversation, then `.claude/house-rules/<skill>.md` in the project (or a project file or attachment in the Claude apps), then `~/.claude/house-rules/<skill>.md`. More specific wins. With none, use defaults without comment.
4. **Keep the lessons.** A rule that came from a real mistake stays in, rewritten as a neutral rule with a made-up example. Never ship a rule with a real person, company, or unshipped line in it.
5. **Plain language.** The reader may never have used a terminal. The `description` is 200 characters or fewer (the Claude apps' upload limit) and names the jobs that should trigger the skill. SKILL.md under 500 lines, reference files one level deep, a contents list on any reference over 100 lines.
6. **Each skill has `evals/evals.json`** with a normal case, an edge case, a house-rules case, and a case that should not trigger.

## Before a skill ships

- `claude plugin validate .` passes.
- The ZIP has the skill folder at its top with SKILL.md inside.
- A search of the skill folder for names, brands, and home-folder paths returns nothing.
- It has been tested in a session with no other context.
