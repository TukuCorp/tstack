---
name: masterplan
description: Build and update one living HTML overview for a repo showing structure, research, workflow, skills, vocabulary, artifacts, progress, vision, and codebase improvements. Use on /masterplan or when asked for a single living project hub. Also use to create, stress-test or revise the project vision, including an optional VISION.md or STRATEGY.md Vision section. Also use for an architecture review, finding refactors, designing or improving a module's interface, a health check, or questions about how the code fits together, what uses a file and what a change could break.
---

# Masterplan

Build one offline, phone-friendly HTML page (`reports/masterplan.html` by default) with a sibling state file (`reports/masterplan.state.json`). Scripts extract repo facts and render the page; you write frank, technical notes for the owner and coding agents (file paths, weak spots, open tasks).

For a single question about the code, an architecture review, one module's interface or a vision session alone, go straight to the matching file in `references/`; a full run is not needed.

## First run vs update run

1. Check state:
   `python -X utf8 <skill_dir>/scripts/cli.py status --repo <root> [--out <html_path>]`
   If the state file is corrupt, stop and report the error. Never overwrite it silently.
2. Scan and diff:
   `python -X utf8 <skill_dir>/scripts/cli.py scan --repo <root> [--out <html_path>]`
   - Run 1 writes the initial state JSON and moves tasks already done into the closed drawer.
   - Run 2+ diffs against the prior state, keeps tasks completed since the last run under "Done since last run", collapses tasks done before the previous run, preserves `user_answers`, and archives missing paths, removed lessons, and replaced vision drafts. Returning paths become active again.
3. Hold the vision session when `scan` prints `vision_session=needed`. It is part of the normal run, not a separate command:
   - Follow `references/vision-session.md`: gather evidence from the history, ask up to 3 direction questions, draft, then test the draft with 4-5 hard change proposals. Batch the questions in your harness's question tool (up to 4 per call, recommended option first); ask in chat only without one. Never one question per turn.
   - Save each answer in `state["user_answers"]` as `{"id", "topic", "question", "answer", "status": "confirmed", "date"}`.
   - Set `vision_draft.approved_date` (YYYY-MM-DD) only after the user says yes. The page then shows "Approved by you".
   - When `vision_session=done`, do not repeat it. If new evidence contradicts the approved vision, ask about that point only; after a yes, move the old text to `agent_archived` (kind `vision`) and update the date. If the user asks to redo the vision, run the session again.
   - Unattended: do not ask. Save answers with `"status": "guess"`, leave `approved_date` out, and the next interactive run holds the session.
4. Fill or update `narrative` in `<stem>.state.json` (rewrite and merge; never append):
   - `project_summary`: 1-2 plain sentences (at most 45 words).
   - `module_summaries`: one short sentence per top module (at most 35 words each). If `floorplan/graph.json` already exists, use it only as a read-only hint and cite source files instead. Never suggest installing Floorplan.
   - `research_notes`: fill from `research/`, `docs/`, and `README.md` links. If the repo has none on Run 1, run a short web search for its domain or main dependencies and cite original URLs.
   - `vision_draft`: `identity`, `principles`, `non_goals`, `accept_when`, `resist_when`, and `approved_date` from step 3. An approved `VISION.md` or `STRATEGY.md` Vision section wins and is shown instead. No vision file is needed; write one only when the user agrees to it.
   - `flows`, `recent_work`, `health` and `health_checked`: follow `references/understanding.md`.
   - `improvements`: 3-5 candidates found with `references/improvements.md`, with `title`, `files`, `problem`, `solution`, `strength` (`Strong`, `Worth exploring`, `Speculative`), `enforcement` (`architecture`, `types`, `lint`, `test`, `docs`), `enforcement_detail`, optional `before` (list of real files or callers) and `after` (`{"module": "...", "internals": [...]}`), and `first: true` on one. Keep `problem` and `solution` under 35 words each.
   - `vocabulary` and `skill_matches`: fill or refresh when `scan` prints `words=needed`.
     - For `vocabulary` (12-16 items max): read `## Vocabulary` blocks in `research/*.md` first, then older briefs. Prefer field terms the owner probably does not know (including failure and cost words); never repeat `CONTEXT.md` terms (those render in the closed "Project words" drawer). Write `meaning` in plain words a non-specialist understands (never jargon explaining jargon), and leave out—or mark "unverified"—any claim a brief marks `[unverified]`. Each item has `term`, `group`, `meaning` (<=20 words), `say` (<=20 words, a plain line to paste to an agent), `where` (real file, module or task in this repo), `source` (path or URL), and optional `watch`. If the repo has no brief yet, run a short web search citing original URLs and offer `/research` at the end.
     - For `skill_matches` (up to 8): pick from your own available skill list only skills with a concrete job in this repo (`name`, `kind`: `repo` | `global` | `gap`, `use_when` <=20 words; names only, never home-folder paths). Skip generic process skills; note real gaps, never install anything.
     - Do not copy these words into `CLAUDE.md`, `AGENTS.md`, or `CONTEXT.md`.
   - `agent_archived`: add entries (`kind`, `key`, `label`, `reason`, `date`) only when you explicitly judge a research brief superseded, a lesson resolved, a word stale (`kind: "word"`), or an improvement resolved/rejected. Never infer these from topic names alone.
5. Render the page:
   `python -X utf8 <skill_dir>/scripts/cli.py render --repo <root> [--out <html_path>]`
   Fix any warnings printed to stderr.
6. Check, open, and publish only on request:
   - Run your `unslop` skill checks on the narrative copy if prose feels heavy.
   - Screenshot phone and desktop with your `verify` skill's `scripts/shot.py --full` and inspect the PNGs for overflow, clipping, or overlapping shapes.
   - Open the HTML page for the user. In an interactive run, end by asking which improvement to explore; if they pick one, continue with the last part of `references/improvements.md`.
   - Publish online only when the user asks: use a private Claude artifact if your tool has one, else `lavish-axi share <file> --private`. Save the link, `site_id`, and `update_key` in `<stem>.share.json` next to the state so updates reuse the same link; never commit `<stem>.share.json`.
   - Reports can hold private notes and open health problems; check with the user before committing `reports/masterplan.html` or `reports/masterplan.state.json` in a public repo.
