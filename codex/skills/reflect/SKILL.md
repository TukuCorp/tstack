---
name: reflect
description: Audit how well your installed skills perform by scoring recent local agent conversations (Claude Code, Codex, Hermes, agy) for efficiency, code quality, procedure compliance and verbosity, then draft skill edits and an HTML report. With `--session`, review only the current session with three parallel reviewer subagents and route its learnings into skill edits. With `--social`, ranks setup tips from new X bookmarks and GitHub stars by evidence in your own sessions. Use when the user explicitly says "reflect" or "/reflect", or "/reflect --session" to learn from this session.
---

# Reflect

Three modes. All end in proposed edits (skills, rule files, checks) that the user approves before anything changes.

| Mode | Trigger | Looks at | Output |
|---|---|---|---|
| Audit (default) | `/reflect` | Recent conversations across the chosen repos and harnesses | Letter-graded HTML report, drafted skill diffs |
| Session | `/reflect --session` | The current session only | Accepted / Rejected / Backlog table, skill edits |
| Social | `/reflect --social` | New X bookmarks and GitHub stars since the last run | Ranked adopt table, edits for tips your sessions back |

Invoke only when the user says "reflect" or "/reflect". Without `--session` or `--social`, run audit mode. Flags for audit mode: `--all`, `--repo PATH` (repeatable), `--days N`, `--project-skills-only`. Skip any mode when the work is trivial or already covered by an existing skill that was followed correctly. One-offs are not learnings.

## Doctor checks (every mode)

The user wants Claude Code's `/doctor` (setup health) and `/doctor prompt-audit` (dated or conflicting instructions) alongside every reflect. They exist only in Claude Code, so before the mode's first step show the user these lines once, then carry on with the mode without waiting. Type them in Claude Code; a message sent while reflect is working runs as soon as it can:

```
/doctor
/doctor prompt-audit
```

Claude Code reserves `/doctor` for the user, so don't reach it another way: no subagent, no `claude -p`, no copy of its checks. Both commands ask before they change anything; leave their confirmations to the user. In the final summary, remind the user if they have not said both were run.

## Audit mode

Read `references/audit-mode.md` and follow it. It collects sessions with `scripts/collect_sessions.py`, runs Tier-1 structural and Tier-2 description-collision checks with `scripts/check_catalog.py`, scores transcripts against `scorers/*.md`, drafts diffs under the edit gate in `references/audit-edit-gate.md`, and renders `reports/reflect-<date>/report.html` with `scripts/render_report.py`. Then continue at "Applying approved edits" below.

## Session mode

Mine the current session for durable learnings, then route them into skill edits. If the user gave a focus, pass it to every reviewer.

### 1. Build a session digest

Raw rollouts can be large, so reviewers read a compact digest, never the raw file.

Session rollouts live in `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl`. The first line (`type: session_meta`) records the session's `cwd`. Consider only rollouts whose `cwd` matches the current workspace; other rollouts hold private sessions from unrelated projects. The active session is normally the most recently modified matching rollout. Confirm by searching it for a distinctive phrase from this session's opening request, then extract the digest to a temp file:

```bash
jq -r 'select(.type=="response_item") | .payload as $p
  | if $p.type=="message" then ($p.content // [])[] | select(.text) | "\($p.role): \(.text[0:2000])"
    elif ($p.type=="custom_tool_call" or $p.type=="function_call") then "assistant TOOL \($p.name): \(($p.input // $p.arguments // "")|tostring|.[0:300])"
    elif ($p.type|test("_output$")) then "  RESULT: \(($p.output // "")|tostring|.[0:300])"
    else empty end' <rollout>.jsonl > <tmp>/reflect-digest.txt
```

If no rollout matches, write a tight digest of the session yourself (requests, corrections, decisions, tool failures, skills used) and pass that instead. Also read the project's `lessons.md` if one exists, so reviewers don't resurface lessons already recorded.

### 2. Spawn three reviewers in parallel

Start three read-only subagents at once, one per lens. Prefer a different model family for the tooling lens (for example the `ocx-gpt-6-sol` agent if it is defined in `~/.codex/agents/`); the other two use the default agent. Reviewers must not edit anything. They return findings in their final message.

| Lens | Prompt template |
|---|---|
| Judgment | `references/judgment-reviewer.md` |
| Tooling | `references/tooling-reviewer.md` |
| Divergent | `references/divergent-reviewer.md` |

The templates sit next to this skill in `~/.codex/skills/reflect/references/`. Pass each verbatim, substituting the digest path for `<ABSOLUTE_PATH>` (or the inline digest where marked). If subagents are unavailable, run the three lenses yourself in sequence, keeping each lens's output separate.

### 3. Synthesize

One more subagent (or yourself, if subagents are unavailable) runs `references/synthesizer.md` verbatim with each reviewer's full output inlined where marked. It returns an Accepted / Rejected / Backlog list.

### 4. Structural enforcement check

Sanity-check the Accepted list. Any item that a lint rule, script, hook, test or CI job would enforce more reliably than prose becomes a `check:` row; it moves to Backlog only when the check can't be built cheaply now. Prose is for judgment calls that mechanisms can't enforce. Check the reverse too: a hook, rule or rule-file line that only states a preference, or one written for older models (ALL CAPS, "think harder", "don't be lazy"), is a removal candidate. Newer models need fewer instructions, so prune and add back only what the model then misses.

### 5. Approval

Show the synthesizer's full Accepted / Rejected / Backlog output and wait for explicit approval. The user picks which rows to apply and may redirect routings. Then continue at "Applying approved edits".

## Social mode

Read `references/social-mode.md` and follow it. It collects new X bookmarks and GitHub stars with `scripts/social_collect.py`, checks each relevant tip against the live setup, and proposes edits only for tips the user's own sessions back. Then continue at "Applying approved edits" below.

## Applying approved edits

Used by every mode. Skill edits change every future session, so never auto-apply: show the proposals and wait for the user to pick which to apply.

Append Backlog items to the project's `lessons.md` under `## Backlog (from reflect)`, creating the file if needed. Each item names the pattern, what was hit, and the suggested mechanism.

For each approved Accepted row, follow its Routing exactly:

- Trivial edit to an existing skill (a bullet, a tightened sentence, a stale fact): edit it directly.
- Substantive edit (a new section, a pattern table, more than ~10 lines): use the `skill-creator` skill if available, otherwise draft the change, show the diff, then apply. In audit mode the drafted file is already in `reports/reflect-<date>/proposed/`.
- `tune description: <skill path>`: rewrite the description to front-load the trigger phrases the user actually used. If the model bypassed the skill on inline-pasted code, diffs, or text, state explicitly that the skill applies even when input is pasted inline. Re-run `scripts/check_catalog.py` to confirm no description collision with adjacent skills.
- `new skill: <kebab-name>`: create it with `skill-creator`, matching the frontmatter conventions of the user's existing skills. Don't invent a shape ad hoc.
- `check: <mechanism>`: add it to the repo's existing linter, pre-commit hook or CI job before creating a new one. Prove it red then green: run it against the session's mistake (reintroduce the mistake in a scratch copy if it is already fixed) and show it fail, then pass on the fixed code.
- `steering: <rule file path>`: make the edit, keeping the file to navigation pointers and rules every session needs. If the user mirrors that rule file in other harnesses, list the matching edit for each copy, as for skill mirrors below.
- `review: <path>`: add the standard to the repo's `REVIEW.md`, creating it if needed, so the review step enforces it.

If the edited skill is one the user mirrors across tools (the same skill under other agent tools' skill folders), list the matching edit for each mirror copy next to the row, adapted to that copy's frontmatter, paths, and tool names, so the user approves them together. Apply them all, or none.

After editing, parse-check the YAML frontmatter of every touched `SKILL.md`.

Then replay (Tier 3): for each edit made to fix a scored failure, give a fresh subagent (no access to this conversation) the original user prompt from the failed session and the edited skill, and check that it now takes the corrected step. For `tune description` edits, also run a negative precision check with an adjacent prompt that must not trigger the skill; for discipline skills, include a pressure prompt (time pressure or "just do it quickly") to verify the rule holds under pushback. The thread that wrote the fix knows too much to test it. If an edit fails replay, log one row (`date | skill | attempted change | outcome`) in `lessons.md` under `## Rejected skill edits` and report it as failed instead of done.

Finish with a short list, no preamble:

- Edits applied: `<skill path>`, what changed, one line each.
- New skills created: `<skill path>`, one line each (rare).
- Checks added: the mechanism plus its red and green commands, one line each.
- Rule-file edits: `<path>`, what changed, one line each.
- Backlog added to `lessons.md`: one line each.
- Dropped: one line per rejected finding, with the reason.

<!-- Session mode adapted from pstack `reflect` by Lauren Tan (MIT), github.com/cursor/plugins @ 12d587d. Audit mode adapted from skill-doctor in github.com/warpdotdev/common-skills (MIT, Copyright (c) 2026 Denver Technologies, Inc.), see NOTICE-warp-skill-doctor.txt. -->
