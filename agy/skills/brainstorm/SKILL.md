---
name: brainstorm
description: This skill should be used when the user explicitly invokes `/brainstorm` to shape an open idea or feature before any plan exists, through a repo-grounded interview in 1 to 3 focused question batches (by depth) with a recommended answer each, saved as a brainstorm markdown in `research/` that the `/plan` skill ingests automatically. Not for stress-testing a plan or decision already held.
argument-hint: "[idea, problem, or feature] [--depth quick|standard|deep] [--auto]"
disable-model-invocation: true
allowed-tools:
  - Bash
  - Read
  - Write
  - Glob
  - Grep
  - task
  - ask_question
---

# Brainstorm

## Purpose

Reach genuine shared understanding of an idea *before* any plan or code exists.
Run the deep, interactive interrogation that `/plan` deliberately avoids, then
write a single brainstorm markdown file to `research/`.
Do not write implementation code, edit product files, or produce a plan.

This skill is the front half of `/brainstorm` -> `/plan` -> implementation.
It combines two patterns: Socratic *divergence* (understand the real problem and
explore approaches first) and batched *convergence* (walk the design tree in 1 to 3
focused batches depending on depth, attaching a recommended answer to every question).

## Trigger

- Run only on explicit `/brainstorm`.
- Treat `$ARGUMENTS` as the subject, minus any `--depth` or `--auto` flag.
- If `$ARGUMENTS` is empty, infer the subject from the immediately preceding user
  request only when it is obvious; otherwise ask for the subject and stop.

## Depth Tiers

Parse an optional `--depth` flag from `$ARGUMENTS`. Default to `standard`.

- `quick`: **1 batch** (3–5 questions). Combine framing and the highest-leverage
  decisions into one batch, then write the brainstorm file directly (skip Step 5).
- `standard`: **2 batches** (4–6 questions each). Batch 1 covers framing and top-level
  direction; Batch 2 resolves the main design-tree branches steered by Batch 1.
- `deep`: **up to 3 batches** (5–8 questions each). Batch 1 frames problem, success, and
  approaches; Batch 2 resolves core architecture and behavior branches; Batch 3 closes
  edge cases, rollout, and acceptance criteria.

Treat counts as targets, not quotas, and **never exceed 3 batches**. Stop early (after
1 or 2 batches) when the design is genuinely resolved; do not invent questions or extra
batches to hit a number.

## Unattended Mode (`--auto`)

Parse an optional `--auto` flag from `$ARGUMENTS`. When present, the session is
unattended (no human to answer pickers):

- NEVER call the `ask_question` tool — a rendered prompt blocks the session indefinitely.
- Run the same framing and design-tree interrogation internally: formulate each
  question, formulate the option you would have marked "(Recommended)", and adopt it
  as the answer.
- Record every self-answered question as a normal `DEC-xxx` entry with its rationale,
  suffixed `(auto-selected)`, so a reviewer can see which decisions were never
  human-confirmed.
- Anything that genuinely only the user can answer goes to `## Open Questions` with a
  recommended default as usual — do not stop to wait for input under any circumstances.
- If `$ARGUMENTS` has no subject, do not ask for one: abort and say so.
- Everything else (grounding subagent, depth tiers, output contract) is unchanged.

## Output Contract

- Save one markdown file in the active workspace.
- Use `research/` if it already exists; otherwise create `research/`.
- Use filename `YYYY-MM-DD_<slug>-brainstorm.md`.
- Derive `<slug>` as a 2-4 word ASCII kebab-case noun phrase from the subject.
- If the same-day filename already exists, append `-2`, `-3`, and so on.
- After writing, print the saved filepath and the exact next command: `/plan <slug>`.

This location and naming are intentional: `/plan` lists `research/**/*.md`, reads the
best matches, and records them under its `## Research Inputs`. The handoff is the
filesystem; the two skills stay decoupled.

## Procedure

### 1. Parse the request

- Extract the subject, the `--depth` value (default `standard`), and the `--auto` flag.
- Derive the title and ASCII slug.

### 2. Ground the interview in the repo (subagent)

- If the workspace contains a codebase, use ONE read-only exploration subagent if
  available (otherwise explore inline) to map the surfaces relevant to the subject: existing modules, patterns, data shapes,
  routes/jobs, config, and anything the idea would reuse, extend, or collide with.
- Ask the subagent for conclusions only (relevant files + how they relate), not dumps.
- Also check whether `research/**/*.md` already holds a related brief; if so, read the
  1-2 closest matches and fold their findings in.
- If the workspace is greenfield or has no relevant code, skip exploration and say so.
- If the exploration subagent fails or returns nothing, proceed ungrounded and say so
  in the brainstorm's `Current state` line (e.g. `Ungrounded: repo exploration failed`).
- Use the findings to make questions concrete ("you already have `X` — reuse it or
  replace it?") instead of generic.

### 3. Frame — Batch 1 (Socratic divergence)

Before grilling on solutions, establish what the user actually wants, which is often
not what they literally asked for ("a dashboard" may really mean "a list").

- Open with a one-sentence hypothesis of the real intent and an honest confidence
  number, e.g. `HYPOTHESIS: ... CONFIDENCE: ~30% — missing: who it's for, what success is`.
  Below ~70%, always name what is still missing.
- Deliver **Batch 1** in a single turn, through the picker as Step 4 describes (3–5 questions for `quick`, 4–6 for `standard`,
  5–8 for `deep`), covering:
  - The real problem and who has it; why solve it now.
  - What success looks like; how you would know it worked.
  - The candidate approaches worth considering at all.
  - For `quick`, include the highest-leverage design decisions in this same batch.
- After the user answers Batch 1, restate the updated hypothesis and confidence so
  progress is visible, and record each resolved answer as a decision (`DEC-001`, ...).
- For `quick`, skip Steps 4 and 5 and go straight to Step 6 (Synthesize and save) once
  Batch 1 is answered.

Surface root causes here. For bug/diagnosis subjects, Batch 1 often resolves the issue
before any follow-up batch is needed.

### 4. Grill — Batches 2–3 (batched convergence)

Skip this step for `quick`, or if Batch 1 already resolved the design.

Walk the remaining design tree in **1–2 follow-up batches** (Batch 2 for `standard`;
Batch 2 and, if needed, Batch 3 for `deep` — never more than 3 batches total including
Batch 1).

- Let the previous batch's answers steer the next batch — only ask what prior answers
  make relevant.
- Within a batch, group only independent questions that do not depend on each other's
  answers; save dependent follow-ups for the next batch.
- **Presentation (every batch, Batch 1 included):** ask through the `ask_question` tool, the whole batch in one call.
  Never print the questions as a list the user has to type answers to.
  Each question must make sense by itself: the user may see only the picker, often on a
  phone, so put the finding it rests on in the question and the trade-off in each option.
  (In `--auto` mode: answer every question internally per Unattended Mode instead.)
- Make the recommended option the FIRST option on every question and append
  `"(Recommended)"` to its label.
- Record each resolved answer as a decision (`DEC-001`, `DEC-002`, ...), and restate
  the updated hypothesis and confidence after each batch.
- Stop test: stop early (after Batch 1 or Batch 2) when you can predict the user's
  answer to the next three questions you would ask.
- Track any question only the user can answer that stays unresolved; these become the
  brainstorm's `## Open Questions`, which `/plan` converts into binding-default
  assumptions (`ASM-xxx`) so the plan stays executable without the author.

### 5. Restate and confirm intent

Run this step for `standard` and `deep`. Skip it for `quick` (go straight to Step 6
after Batch 1). In `--auto` mode, self-confirm without waiting for a yes.

Before writing anything, restate the intent in the user's own words, one line each:

```
- Outcome:      <what they get>
- User:         <who benefits>
- Why now:      <what changed>
- Success:      <how we know it worked>
- Out of scope: <what we are explicitly not doing>
```

Then ask "Is this right?" through the same picker, with the options "Yes, save it" and
"Refine", and the outcome and out-of-scope lines in the question.

- `Out of scope` is mandatory: silent disagreement about non-goals causes half of
  misalignment.
- Require an explicit yes. Fold corrections in and restate until you get a clear yes.

### 6. Synthesize and save

- Fill the output template below from the framing answers, resolved decisions, and findings.
- Map sections so `/plan` can lift them directly (see comments in the template).
- Save the file per the Output Contract and print the path plus `/plan <slug>`.

## Output Template

```markdown
---
title: "{{TITLE}}"
date: "{{DATE}}"
type: "brainstorm"
depth: "{{quick|standard|deep}}"
source_request: "{{ORIGINAL_SUBJECT}}"
slug: "{{SLUG}}"
---

# Brainstorm: {{TITLE}}

## Problem & Why Now
<!-- seeds /plan ## Objective -->
{{The real problem, who has it, and why it matters now.}}

## Current vs Desired State
<!-- seeds /plan ## Context Snapshot -->
- **Current state:** {{What exists today, grounded in repo findings, or `Ungrounded: <why>` when exploration failed.}}
- **Desired state:** {{What should exist after this work.}}
- **Key repo surfaces:** {{Files/modules/routes/jobs/tables the work touches, or `None (greenfield)`.}}

## Resolved Decisions
<!-- the grilled Q&A; /plan lifts these directly as fixed DEC-xxx entries -->
- **DEC-001:** {{Decision}} — {{one-line rationale}}
- **DEC-002:** {{Decision}} — {{rationale}}

## Assumptions & Constraints
<!-- seeds /plan ## Assumptions and Constraints -->
- **ASM-001:** {{Assumption}}
- **CON-001:** {{Constraint}}

## Approaches Considered
<!-- seeds /plan ## Risks and Alternatives -->
- **Chosen:** {{Approach}} — {{why}}
- **ALT-001:** {{Alternative}} — {{why not}}

## Out of Scope
- {{Explicit exclusion}}

## Open Questions
<!-- the few that survived; /plan converts each into a binding-default assumption (ASM-xxx), using Recommended default as the binding default. Use `None.` when fully resolved. -->
1. **Q-001:** {{Question only the user can answer}}
   - **Recommended default:** {{Reasonable default}}
   - **Why this matters:** {{What it changes}}

## Suggested Next Step
Run `/plan {{SLUG}}` to turn this into a multi-phase implementation plan.
```

## Interview Rules

- Batch questions into 1 to 3 turns max (1 for `quick`, 2 for `standard`, up to 3 for
  `deep`); never drip-feed one question per turn with agent thinking in between, and
  never exceed 3 batches.
- Keep each batch independent: within a batch, ask only questions that do not depend on
  each other's answers; save dependent follow-ups for the next batch.
- Ask through `ask_question` as Step 4 describes, never as a typed list because a batch is large.
- Every question carries a recommended answer, listed first and marked "(Recommended)".
- The user can always pick "Other" — treat that as the real answer and adapt.
- Prefer questions about product behavior, data handling, integrations, rollout, security
  or privacy posture, and acceptance criteria.
- Do not ask trivia, naming preferences, or anything the repo or `research/` already answers
  — answer those yourself from the subagent findings and record them as decisions.

## Quality Bar

Consider the brainstorm complete only when: for `standard`/`deep` the intent restate got
an explicit yes (or is marked auto-confirmed), the problem is framed, the high-leverage
decisions are resolved and recorded as `DEC-*`, repo grounding is reflected (or its
absence stated), `## Open Questions` holds only what truly needs the user, the file exists
under `research/`, and the printed `/plan <slug>` would produce a strong plan with little
further interrogation.

## Examples

- `/brainstorm add multi-tenant SSO onboarding`
- `/brainstorm refactor report generation into phase and final modes --depth deep`
- `/brainstorm why do failed sync jobs retry forever --depth quick`
