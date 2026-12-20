---
name: masterplan
description: Build and update one living HTML overview for a repo showing structure, research, workflow, skills, artifacts, progress, vision, and codebase improvements. Use on /masterplan or when asked for a single living project hub. Do not use for standalone vision stress-testing (use /vision) or an interactive architecture grill (use /codebase).
---

# Masterplan

Build one offline, phone-friendly HTML page (`reports/masterplan.html` by default) with a sibling state file (`reports/masterplan.state.json`). Scripts extract repo facts and render the page; you write frank, technical notes for the owner and coding agents (file paths, weak spots, open tasks).

## First run vs update run

1. Check state:
   `python -X utf8 <skill_dir>/scripts/cli.py status --repo <root> [--out <html_path>]`
   If the state file is corrupt, stop and report the error. Never overwrite it silently.
2. Scan and diff:
   `python -X utf8 <skill_dir>/scripts/cli.py scan --repo <root> [--out <html_path>]`
   - Run 1 writes the initial state JSON and moves tasks already done into the closed drawer.
   - Run 2+ diffs against the prior state, keeps tasks completed since the last run under "Done since last run", collapses tasks done before the previous run, preserves `user_answers`, and archives missing paths, removed lessons, and replaced vision drafts. Returning paths become active again.
3. Ask one short question batch (Run 1, interactive only):
   - After `scan` and before writing `narrative`, ask 3-4 short questions about vision and priorities, each with a recommended answer drawn from the repo. Use the tool's question prompt if available; otherwise ask in chat.
   - Save each answer in `state["user_answers"]` as `{"id", "topic", "question", "answer", "status": "confirmed", "date"}` so later runs do not ask again.
   - On Run 2+, do not ask unless new repo evidence suggests the direction changed.
   - In unattended runs, skip asking and save defaults with `"status": "guess"` (or leave `user_answers` empty) so the page marks them as guesses.
   - Answering questions does not approve a vision; `/vision` owns approval.
4. Fill or update `narrative` in `<stem>.state.json` (rewrite and merge; never append):
   - `project_summary`: 1-2 plain sentences (at most 45 words).
   - `module_summaries`: one short sentence per top module (at most 35 words each). If `floorplan/graph.json` already exists, use it only as a read-only hint and cite source files instead. Never suggest installing Floorplan.
   - `research_notes`: fill from `research/`, `docs/`, and `README.md` links. If the repo has none on Run 1, run a short web search for its domain or main dependencies and cite original URLs.
   - `vision_draft`: if `VISION.md` or an approved `STRATEGY.md` Vision section exists, leave it alone (`render` displays it verbatim). Otherwise write a short draft labelled unapproved with a pointer to `/vision`. Never write `VISION.md` or `STRATEGY.md`.
   - `improvements`: 3-5 deepening candidates using the `codebase-design` vocabulary (`module`, `interface`, `depth`, `seam`, `adapter`, `leverage`, `locality`), with `strength` (`Strong`, `Worth exploring`, `Speculative`), `enforcement` (`architecture`, `types`, `lint`, `test`, `docs`), and optional named `before` (list of real files/callers) and `after` (`{"module": "...", "internals": [...]}`) boxes. Keep each `problem` and `solution` under 35 words. Do not open `/codebase`'s separate report or grilling loop.
   - `agent_archived`: add entries (`kind`, `key`, `label`, `reason`, `date`) only when you explicitly judge a research brief superseded, a lesson resolved, or an improvement resolved/rejected. Never infer these from topic names alone.
5. Render the page:
   `python -X utf8 <skill_dir>/scripts/cli.py render --repo <root> [--out <html_path>]`
   Fix any warnings printed to stderr.
6. Check, open, and publish only on request:
   - Run your `unslop` skill checks on the narrative copy if prose feels heavy.
   - Screenshot phone and desktop with your `verify` skill's `scripts/shot.py --full` and inspect the PNGs for overflow, clipping, or overlapping shapes.
   - Open the HTML page for the user.
   - Publish online only when the user asks: use a private Claude artifact if your tool has one, else `lavish-axi share <file> --private`. Save the link, `site_id`, and `update_key` in `<stem>.share.json` next to the state so updates reuse the same link; never commit `<stem>.share.json`.
   - Reports can hold private notes; check with the user before committing `reports/masterplan.html` or `reports/masterplan.state.json` in a public repo.
