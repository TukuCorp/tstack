---
name: plan
description: This skill should be used when the user explicitly invokes `/plan` to turn a feature, refactor, bug fix, migration, or project idea into a detailed multi-phase plan, saved as a visual HTML page (Markdown with `--md`) under `plans/` — self-contained and executable by any coding agent or engineer with zero shared context, using relevant repo context and `research/` briefs when available.
argument-hint: "[feature, refactor, bug, or project goal]"
disable-model-invocation: true
allowed-tools:
  - Bash
  - Read
  - Write
  - Glob
  - Grep
  - Task
---

# Plan

## Purpose

Create a concrete, multi-phase implementation plan for the active workspace.
Write the plan file only.
Do not write implementation code, edit product files, or start execution.

The saved plan is a portable hand-off artifact. It must be executable by any coding
agent or engineer with zero shared context: no access to this conversation, no agent
instruction files (`AGENTS.md` and similar), no tool-specific features — only a
checkout of the repo and the plan file itself. Everything the executor needs lives
in the plan.

## Trigger

- Run only on explicit `/plan`.
- Treat `$ARGUMENTS` as the planning brief.
- If `$ARGUMENTS` is empty, infer the subject from the immediately preceding user request only when it is obvious.
- Otherwise, ask for the missing planning subject and stop.
- `--md` in the request: save Markdown only and skip the HTML render; drop the flag from the brief.
- Never leave open questions in the plan. Resolve unknowns from the repo and `research/` first; anything genuinely unresolvable becomes a binding-default assumption (`ASM-xxx`) the executor applies (see `## Binding Defaults`).

## Output Contract

- Save one plan file in the active workspace.
- Use `plans/` if it already exists.
- Otherwise use `docs/plans/` if that directory already exists.
- Otherwise create `plans/`.
- Use filename `YYYY-MM-DD-<slug>-plan.html` (`-plan.md` with `--md`). Save one or the other, never both.
- Derive `<slug>` as a 2-6 word ASCII kebab-case noun phrase from the request.
- If the same-day filename already exists, append `-2`, `-3`, and so on.
- Print the saved filepath after writing the plan.

## Planning Principles

- Write for another agent or engineer with zero shared context.
- Prefer deterministic, specific language over abstract advice.
- Prefer 2-6 phases; use fewer only when the work is genuinely small.
- Use exact file paths, modules, routes, jobs, tables, interfaces, commands, or operational surfaces when the repo makes them knowable.
- Be extremely explicit: specify units, currencies, time intervals, and naming conventions by name. When in doubt, over-explain rather than under-explain.
- Tool-agnostic language: never reference this conversation or decisions made in it — restate everything the executor needs inside the plan; never include tool-specific instructions (subagents, skills, interactive question prompts, MCP tools) in the plan body; every command in the plan must be copy-paste runnable in a shell.
- If a detail cannot be derived reliably, record it as a binding-default assumption instead of guessing silently.

## Context Gathering

### 1. Read the minimum relevant repo context

- Inspect the smallest set of docs, config, and source files needed to understand the request.
- Prefer `README*`, product docs, routing/config files, and the implementation area directly related to the request.
- For large or unfamiliar repos, run one focused exploration pass (a read-only exploration subagent if available; otherwise inline) to find likely files, then read only the strongest matches.

### 2. Derive Environment & Conventions

- Read `AGENTS.md`, `README*`, package manifests (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `Gemfile`, and similar), lockfiles, and CI config to extract: exact install, build, and test commands (full suite AND single test), stack and versions, lint/format expectations, naming conventions, and units/timezone/currency rules.
- Verify commands against the repo (scripts blocks, CI steps, Makefiles) rather than guessing.
- Cheaply prove the test command is real: run it in collect-only or dry-run form when the runner has one (e.g. `pytest --collect-only -q`, `cargo test --no-run`, `go test -run '^$' ./...`, `npx jest --listTests`) and note the result. If no such form exists or it cannot run here, record the command as an `ASM-xxx` assumption.
- This section exists because the executor does NOT get agent instruction files or session context — the plan replaces them.
- Anything unverifiable becomes a binding-default assumption.

### 3. Use `research/` when available

- Check whether `research/` exists in the current workspace.
- If it exists, list `research/**/*.md`.
- Use request keywords to identify likely relevant briefs.
- Read the 1-3 best matches.
- If the request is broad, also read the most recent brief when it is topically close.
- INLINE the findings that shape the plan into `## Research Inputs`: 2-6 bullets per brief, copied into the plan body. Keep the brief's path as provenance only — the executor may not have `research/`.
- If a brainstorm brief lists resolved decisions, lift them into the plan as `DEC-xxx` entries; convert its open questions into binding-default assumptions.
- If no relevant brief exists, say so plainly.
- Do not pad the section.

### 4. Resolve uncertainty

- Search the codebase and research notes first.
- A genuine unknown that survives both becomes an `ASM-xxx` with a binding default — never an open question.

## Binding Defaults

- The plan ships with zero open questions; a foreign executor has no way to ask the author anything.
- Every unresolved, project-specific unknown becomes an assumption with an explicit default the executor applies: `**ASM-00N:** {{unknown}} — **BINDING DEFAULT:** {{what the executor applies}}`.
- Choose the most conventional, lowest-risk default; the author can edit the ASM line before handing the plan off.

## Build Procedure

1. Parse `$ARGUMENTS` into a concrete planning subject.
2. Derive a concise plan title and ASCII slug.
3. Select the output directory using the priority order in `## Output Contract`.
4. Gather the minimum repo context needed to avoid vague planning.
5. Derive Environment & Conventions from the repo.
6. Inspect `research/` and inline the most relevant findings.
7. Decide the phase layout, usually 2-6 phases with explicit dependencies.
8. Read `assets/plan-template.md` and use it as the exact output skeleton. If the template file is missing, stop and report the missing path — do not reconstruct it from memory.
9. Fill every section with request-specific and repo-specific detail at hand-off precision (see `## Phase Rules`).
10. Run the `## Portability Audit`; fix violations and re-check until clean.
11. Save the plan as described in `## HTML Page` (Markdown only with `--md`) and print its path.

## Required Plan Structure

- The skeleton is `assets/plan-template.md` — the single authoritative template. Do not duplicate it here or elsewhere.
- Keep the top-level sections and subsection names exactly.
- Fill every placeholder; remove instructional placeholder comments from the final output.
- `## Specification` is conditional: include it only when real formulas or cross-phase decision logic exist; delete it otherwise.
- `## System Sketch` and the per-phase **Diagram** are conditional: include them when a picture explains structure or flow better than prose (see `## HTML Page`); delete them otherwise.
- Per-phase **Function Signatures** and **Test Specs** may state `None — no code interfaces change in this phase.` / `None — no testable behavior changes in this phase.` only when genuinely inapplicable.

## Phase Rules

- Give each phase a clear goal.
- Break each phase into atomic tasks that another agent could execute without this conversation.
- **File Changes:** for each file, the exact path, whether to `create` or `modify`, what specifically to add or change, and what to leave alone.
- **Function Signatures:** complete interfaces — parameter names, types, return types, and a one-line description of what each returns.
- **Test Specs:** concrete scenarios with literal inputs and expected outputs, edge cases spelled out — not "write tests for X".
- **Test level:** every Test Specs block starts with `Level:` — the highest feasible of E2E (nothing mocked) → integration (real DB/API/schema boundaries) → golden (real inputs, checked-in outputs) → unit (only for pure logic or math).
- **Red/green order:** in each phase, the task that writes the failing tests and confirms they fail comes before the task that implements the change.
- Record dependencies explicitly.
- Add exit criteria that can be verified.
- Add phase-specific risks when they materially change execution.
- Collect cross-cutting implementation traps (off-by-one risks, unit/currency/timezone confusions, naming traps, non-obvious project decisions) in the global `## Gotchas` section.

## HTML Page

The default output is one self-contained HTML page. The Markdown plan stays the source of truth: the page embeds it verbatim in `<script type="text/markdown" id="plan-source">` (the only escapes are `<\/script` and `<\!--`), so an executor reading the raw file still gets the whole plan, while people get a visual view of it: stat tiles, a phase dependency graph, a files-by-phase grid, test-level badges, collapsible phase cards with tickable tasks, and Mermaid diagrams.

1. Write the finished Markdown plan (after the Portability Audit) to a draft file in the system temp directory, not in the plan folder.
2. Render it with this skill's own script: `python -X utf8 ~/.gemini/config/skills/plan/scripts/render_plan.py <draft.md> -o <plan-folder>/YYYY-MM-DD-<slug>-plan.html`
3. Exit 1 means unfilled `{{placeholders}}` remain (stderr lists them): fix the draft and render again. Never hand-edit the HTML; change the Markdown and re-render.
4. Delete the draft, so the plan folder holds only the `.html`.

Diagrams and generated visuals:
- Add `## System Sketch` when the work changes how parts connect, and a per-phase **Diagram** when a call flow or data path reads faster as a picture. Use Mermaid `flowchart` or `sequenceDiagram` with at most about 12 nodes. If a diagram needs a paragraph to be understood, redraw it.
- The phase graph, files grid, badges and stat tiles are generated from the Phase Summary table, File Changes bullets (`` `path` (create|modify) ``), the Test Specs `**Level:**` line, `TASK-` ids and the `ASM-`/`RISK-`/`TEST-` prefixes. Keep those formats exact or the visuals come out empty.
- Mermaid loads from a CDN when the page opens; offline, the diagram source shows as text. Everything else works offline.

To get Markdown back from a page, use its "Download .md" button or copy the `plan-source` block.

## Portability Audit

Hard gate: run this checklist on the drafted plan BEFORE writing the file. Fix every violation and re-check until all six pass.

1. No references to the authoring conversation, session, or decisions-by-allusion — everything the executor needs is restated in the plan.
2. No tool-specific instructions anywhere in the plan body.
3. Every command is copy-paste runnable in a shell.
4. Every file path named in File Changes exists in the repo, or is explicitly marked `create`.
5. Every unknown is backed by a binding-default `ASM-xxx`.
6. Every template section is present and filled, or carries its documented empty state (`## Specification`, `## System Sketch` and **Diagram** deleted when not applicable).

## Verification Rules

- Include automated tests, manual checks, data checks, rollout checks, or observability checks as appropriate.
- Express every verification item as a copy-paste runnable shell command with its exact expected result wherever possible; never as a tool-specific instruction.
- Tie verification items to specific parts of the plan.

## Quality Bar

- Consider the plan complete only when: the saved file exists (an `.html` page the renderer accepted with exit 0, or `.md` with `--md`); the phases are concrete, sequenced, and at hand-off precision (File Changes, Function Signatures, Test Specs); research findings are inlined or explicitly absent; Environment & Conventions is verified against the repo; the Portability Audit passed; and a foreign agent with only the repo and the plan could execute the work without any extra conversation.

## Examples

- `/plan add multi-tenant SSO onboarding`
- `/plan refactor report generation into phase and final modes`
- `/plan fix retry behavior for failed sync jobs`
