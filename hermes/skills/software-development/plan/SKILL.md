---
name: plan
description: "Turn a feature, refactor, bug fix, migration, or project idea into a detailed multi-phase plan, saved as a lean standalone HTML page under .hermes/plans/ — self-contained and executable by any coding agent or engineer with zero shared context. Planning only, no execution."
version: 4.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [planning, plan-mode, implementation, workflow, design, documentation, handoff]
    related_skills: [plan-audit, test-driven-development, agent-plans-execution]
---

# Plan

## Purpose

Write one concrete, multi-phase implementation plan as a lean standalone HTML file.
Do not implement code, edit project files except the plan file, or run mutating terminal commands, commit, or push. Read-only inspection is allowed.

The saved plan is a portable hand-off artifact: executable by any coding agent or engineer with zero shared context (no conversation history, no `AGENTS.md` / `.hermes.md`, no tool-specific features — only the repo and the plan file).

## Trigger & Output Contract

- Use when the user wants a plan instead of execution, or invokes `/plan`. Treat the request as the brief (if empty, infer only when obvious; if genuinely underspecified, ask one brief clarifying question).
- Save with `write_file` under `.hermes/plans/` in the active workspace (creating the directory if needed), or the runtime's target path if provided.
- Filename: `YYYY-MM-DD-<slug>-plan.html` (`<slug>` = 2–6 word ASCII kebab-case; append `-2`, `-3` on collision). HTML only — never write a `.md` plan.
- Print the saved filepath after writing.

## Context Gathering

1. **Minimal repo context:** Read only the docs, config, and source files directly relevant to the brief.
2. **Environment & Conventions:** Extract exact install, build, and test commands (full suite + single test), stack/versions, lint/format, and unit/timezone/currency rules from `AGENTS.md`, `.hermes.md`, `README*`, manifests, and CI config. Cheaply verify the test command via dry-run/collect-only (`pytest --collect-only -q`, `cargo test --no-run`, `go test -run '^$' ./...`, `npx jest --listTests`); if unverifiable, record as `ASM-xxx`.
3. **`research/` briefs:** If `research/**/*.md` exists, read the 1–3 closest matches and **inline** 2–6 key bullets into the plan (the executor may not have `research/`). Lift brainstorm resolved decisions as `DEC-xxx`; convert open questions to binding-default `ASM-xxx`.
4. **Zero open questions:** Resolve unknowns from the repo and `research/` first. Any surviving unknown becomes `ASM-xxx` with an explicit **BINDING DEFAULT** (most conventional, lowest-risk choice).

## HTML Authoring & Token Efficiency

- Read `templates/plan-template.html` (relative to this skill's directory) as the skeleton. If missing, stop and report the path — do not invent a layout from memory.
- Write the finished HTML directly to the target `.html` path in one `write_file` call (no temp file, no renderer script, no embedded Markdown copy).
- Keep the CSS and checkbox `<script>` from the template untouched; do not add extra libraries, inline SVGs, or decorative wrappers.
- Replace every `{{placeholder}}` and remove unused comments.
- **Omit optional blocks unless they add real value:**
  - Add a **System Sketch** or per-phase **Diagram** (`<pre class="mermaid">`, `<=12` nodes) only when structure/flow reads faster as a picture; uncomment the 1-line Mermaid CDN `<script>` at the bottom **only** when `<pre class="mermaid">` is present (delete the comment otherwise).
  - Add a **Specification** section only when real formulas or cross-phase decision logic exist.
  - Omit `Gotcha` / `Phase Risks` / `Alternatives` items when none materially affect execution.
- Keep prose tight and specific: exact file paths, literal test inputs/outputs, copy-paste shell commands — no fluff or filler paragraphs.

## Phase Rules

- Prefer 2–6 phases (fewer only when genuinely small) with explicit dependencies.
- For each phase, provide:
  - **Goal** (1 sentence).
  - **Tasks** (`TASK-XX-YY`): atomic, zero-context executable. **Red/green order:** failing-test task comes before implementation task.
  - **File Changes:** exact path, `(create|modify)`, what to change and what to leave alone.
  - **Function Signatures:** parameter names, types, return types, one-line description (or `None — no code interfaces change.`).
  - **Test Specs:** start with `Level:` — highest feasible of `E2E` (no mocks) → `integration` (real DB/API/schema) → `golden` (real inputs, checked-in outputs) → `unit` (pure logic/math only) — followed by literal inputs → expected outputs and edge cases (or `None — no testable behavior changes.`).
  - **Exit Criteria:** verifiable outcomes (`EXIT-XX-YY`).

## Portability Audit (Hard Gate)

Verify before writing the file; fix any violation first:
1. No references to this conversation or decisions-by-allusion.
2. No harness-specific tool instructions (subagents, skills, MCP) in the plan body.
3. Every command is copy-paste runnable in a shell with an exact expected result.
4. Every file path in File Changes exists in the repo or is marked `create`.
5. Zero open questions — every unknown has a binding-default `ASM-xxx`.
6. Zero unfilled `{{placeholders}}`; Mermaid script included if and only if `<pre class="mermaid">` is used.

## Examples

- `/plan add multi-tenant SSO onboarding`
- `/plan refactor report generation into phase and final modes`
- `/plan fix retry behavior for failed sync jobs`
