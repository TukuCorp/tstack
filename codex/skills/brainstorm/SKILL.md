---
name: brainstorm
description: Shape an open idea or feature before any plan exists through a repo-grounded interview in 1 to 3 focused question batches (by depth) with a recommended answer each. Use when the user explicitly asks to brainstorm, explore an idea before building, resolve design decisions interactively, or invokes `/brainstorm`. Not for stress-testing a plan or decision the user already holds. Supports `--auto` for unattended runs (self-answers every question with its recommended option). Save the result under `research/`.
---

# Brainstorm

## Purpose

Reach genuine shared understanding of an idea *before* any code exists.
Run the deep, interactive interrogation, then write a single brainstorm markdown
file to `research/`.
Do not write implementation code or edit product files.

This skill combines two patterns: Socratic *divergence* (understand the real problem and
explore approaches first) and batched *convergence* (walk the design tree in 1 to 3
focused batches depending on depth, attaching a recommended answer to every question).

## Trigger

- Use this skill when the user explicitly asks to brainstorm or invokes `/brainstorm`.
- Treat the user's request as the subject, minus any `--depth` or `--auto` flag.
- If the request is empty, infer the subject from the immediately preceding user
  request only when it is obvious; otherwise ask for the subject and stop.

## Depth Tiers

Parse an optional `--depth` flag from the user's request. Default to `standard`.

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

Parse an optional `--auto` flag from the user's request. When present, the session is
unattended (no human to answer questions):

- Don't ask the user anything: no structured input tool, no direct question. A pending
  question blocks the session indefinitely.
- Run the same framing and design-tree interrogation internally: formulate each
  question, formulate the option you would have marked "(Recommended)", and adopt it
  as the answer.
- Record every self-answered question as a normal `DEC-xxx` entry with its rationale,
  suffixed `(auto-selected)`, so a reviewer can see which decisions were never
  human-confirmed.
- Anything that genuinely only the user can answer goes to `## Open Questions` with a
  recommended default as usual. Do not stop to wait for input under any circumstances.
- If the request has no subject, do not ask for one: abort and say so.
- The intent restate (step 5) is self-confirmed: write it from the adopted answers and
  mark it `(auto-confirmed)` instead of waiting for a yes.
- Everything else (grounding exploration, depth tiers, output contract) is unchanged.

## Output Contract

- Save one markdown file in the active workspace.
- Use `research/` if it already exists; otherwise create `research/`.
- Use filename `YYYY-MM-DD_<slug>-brainstorm.md`.
- Derive `<slug>` as a 2-4 word ASCII kebab-case noun phrase from the subject.
- If the same-day filename already exists, append `-2`, `-3`, and so on.
- After writing, print the saved filepath.

## Procedure

### 1. Parse the request

- Extract the subject, the `--depth` value (default `standard`), and the `--auto` flag.
- Derive the title and ASCII slug.

### 2. Ground the interview in the repository

- If the workspace contains a codebase and subagents are available, use ONE read-only
  exploration subagent on a lighter, cheaper model than the main session (when the model
  can be chosen) to map the surfaces relevant to the subject: existing modules, patterns,
  data shapes, routes/jobs, config, and anything the idea would reuse, extend, or collide
  with. Mapping is token-heavy, so keep it off the main model.
- Ask the subagent for conclusions only (relevant files + how they relate), not dumps.
- If subagents are unavailable, perform the same focused repository inspection directly.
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
- Listen for "should want" answers: best-practice talk without specifics ("scalable",
  "clean", "modern"), deference to convention ("the standard way"), or "I should
  probably...". When you hear one, challenge it in the next batch (or note the risk if
  already on the final batch): "If you didn't have to justify this to anyone, what would
  you actually want?"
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
- **Presentation (every batch, Batch 1 included):** ask through the `request_user_input` tool, at most 3 questions per call, each with options.
  A batch with more questions than that takes several calls: wait for the answers to one before
  you make the next. Only when the current mode does not offer that tool, print a numbered list with lettered
  options and say that a mode with the tool (Plan mode) would make the answers tappable.
  Each question must make sense by itself: the user may see only the picker, often on a
  phone, so put the finding it rests on in the question and the trade-off in each option.
  (In `--auto` mode: answer every question internally per Unattended Mode instead.)
- Make the recommended option the FIRST option on every question and append
  `"(Recommended)"` to its label.
- Record each resolved answer as a decision (`DEC-001`, `DEC-002`, ...), and restate
  the updated hypothesis and confidence after each batch.
- Stop test: stop early (after Batch 1 or Batch 2) when you can predict the user's
  answer to the next three questions you would ask. If confidence is not rising after a
  batch, say something foundational is missing and use the next batch to reframe rather
  than grinding on.
- Track any question only the user can answer that stays unresolved; these become the
  brainstorm's `## Open Questions`, each with a recommended default so the work stays
  executable without the author.

### 5. Restate and confirm intent

Run this step for `standard` and `deep`. Skip it for `quick` (go straight to Step 6
after Batch 1 and fill `## Statement of Intent` from Batch 1's answers).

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
- Require an explicit yes. "Whatever you think", "sounds good", or "sure, let's go" are
  not a yes: re-ask as a choice between two concrete options, or ask "anything you'd
  refine?". Fold corrections in and restate until you get a clear yes.

### 6. Synthesize and save

- Fill the output template below from the framing answers, resolved decisions, and findings.
- Save the file per the Output Contract and print the path.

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

## Statement of Intent
<!-- the confirmed restate from step 5; mark (auto-confirmed) in --auto mode -->
- **Outcome:** {{...}}
- **User:** {{...}}
- **Why now:** {{...}}
- **Success:** {{...}}
- **Out of scope:** {{...}}

## Problem & Why Now
{{The real problem, who has it, and why it matters now.}}

## Current vs Desired State
- **Current state:** {{What exists today, grounded in repo findings, or `Ungrounded: <why>` when exploration failed.}}
- **Desired state:** {{What should exist after this work.}}
- **Key repo surfaces:** {{Files/modules/routes/jobs/tables the work touches, or `None (greenfield)`.}}

## Resolved Decisions
<!-- the grilled Q&A -->
- **DEC-001:** {{Decision}} — {{one-line rationale}}
- **DEC-002:** {{Decision}} — {{rationale}}

## Assumptions & Constraints
- **ASM-001:** {{Assumption}}
- **CON-001:** {{Constraint}}

## Approaches Considered
- **Chosen:** {{Approach}} — {{why}}
- **ALT-001:** {{Alternative}} — {{why not}}

## Out of Scope
- {{Explicit exclusion}}

## Open Questions
<!-- the few that survived. Use `None.` when fully resolved. -->
1. **Q-001:** {{Question only the user can answer}}
   - **Recommended default:** {{Reasonable default}}
   - **Why this matters:** {{What it changes}}
```

## Interview Rules

- Batch questions into 1 to 3 turns max (1 for `quick`, 2 for `standard`, up to 3 for
  `deep`); never drip-feed one question per turn with agent thinking in between, and
  never exceed 3 batches.
- Keep each batch independent: within a batch, ask only questions that do not depend on
  each other's answers; save dependent follow-ups for the next batch.
- Ask through `request_user_input` as Step 4 describes, never as a typed list because a batch is large.
- Every question carries a recommended answer, listed first and marked "(Recommended)".
- The user can always pick "Other" — treat that as the real answer and adapt.
- Guard against polite agreement: now and then recommend something you expect the user
  to push back on, and never treat "whatever you think" as a decision.
- Prefer questions about product behavior, data handling, integrations, rollout, security
  or privacy posture, and acceptance criteria.
- Do not ask trivia, naming preferences, or anything the repository or `research/` already answers; resolve those from the available evidence and record them as decisions.

## Quality Bar

Consider the brainstorm complete only when: for `standard`/`deep` the intent restate got
an explicit yes (or is marked auto-confirmed), the problem is framed, the high-leverage
decisions are resolved and recorded as `DEC-*`, repo grounding is reflected (or its
absence stated), `## Open Questions` holds only what truly needs the user, and the file
exists under `research/`.

## Examples

- `/brainstorm add multi-tenant SSO onboarding`
- `/brainstorm refactor report generation into phase and final modes --depth deep`
- `/brainstorm why do failed sync jobs retry forever --depth quick`
