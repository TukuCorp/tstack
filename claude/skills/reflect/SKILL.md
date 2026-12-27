---
name: reflect
description: Audit how well your installed skills perform by scoring recent local agent conversations (Claude Code, Codex, Hermes, agy) for efficiency, code quality, procedure compliance and verbosity, then draft skill edits and an HTML report. With `--session`, review only the current session with three parallel reviewers and route its learnings into skill edits. With `--social`, ranks setup tips from new X bookmarks and GitHub stars by evidence in your own sessions. Use when the user says "reflect" or "/reflect", asks which skills are working, or wants to learn from this session ("/reflect --session").
argument-hint: "[--session | --social] [--all | --repo PATH] [--days N] [focus]"
---

# Reflect

Three modes. All end in proposed edits (skills, rule files, checks) that the user approves before anything changes.

| Mode | Trigger | Looks at | Output |
|---|---|---|---|
| Audit (default) | `/reflect`, "how are my skills doing" | Recent conversations across the chosen repos and harnesses | Letter-graded HTML report, drafted skill diffs |
| Session | `/reflect --session`, "reflect on this session" | The current session only | Accepted / Rejected / Backlog table, skill edits |
| Social | `/reflect --social` | New X bookmarks and GitHub stars since the last run | Ranked adopt table, edits for tips your sessions back |

Without `--session` or `--social`, run audit mode. Skip any mode when the work is trivial or already covered by an existing skill the agent followed correctly. One-offs are not learnings. Never propose a hook, new or changed, as a fix: the user ruled hooks out on 2026-12-28. Use a script, lint rule, test, CI job or skill text instead.

## Doctor checks (every mode)

The user wants `/doctor` (setup health) and `/doctor prompt-audit` (dated or conflicting instructions) alongside every reflect. Claude Code refuses these through the Skill tool unless the user's own message names `/doctor`. If it does, call the Skill tool for both in one message before the mode's first step: `doctor` with no args, and `doctor` with args `prompt-audit`. If it doesn't, skip the calls and treat them as refused.

- Loaded: run their read-only checks in parallel with the mode's own collection, and hold their questions and edits until the mode's report is ready.
- Refused: show the user these lines once, then carry on with the mode without waiting. Type them in Claude Code; a message sent while reflect is working runs as soon as it can:

```
/doctor
/doctor prompt-audit
```

Claude Code reserves `/doctor` for the user, so don't reach it another way: no subagent, no `claude -p`, no copy of its checks. Both commands ask before they change anything; leave their confirmations to the user. In the final summary, give each one a line: its main findings if it ran in this session, or "not run". Where a finding and a reflect proposal touch the same file, show them as one edit.

## Audit mode

Read `references/audit-mode.md` and follow it. It collects sessions with `scripts/collect_sessions.py`, runs Tier-1 structural and Tier-2 description-collision checks with `scripts/check_catalog.py`, scores transcripts against `scorers/*.md`, drafts diffs under the edit gate in `references/audit-edit-gate.md`, and renders `reports/reflect-<date>/report.html` with `scripts/render_report.py`. Then continue at "Applying approved edits" below.

## Session mode

Mine the current session for durable learnings, then route them into skill edits. If the user gave a focus, pass it to every reviewer.

### 1. Build a session digest

Raw transcripts can run to tens of MB, so reviewers read a compact digest, never the raw file.

Session transcripts live in `~/.claude/projects/<project-slug>/<session-id>.jsonl`, where the slug is the working directory with every non-alphanumeric character replaced by `-` (`C:\Users\me\repo` → `C--Users-me-repo`). Subagent transcripts sit in `<session-id>/subagents/`. Stay inside the current project's folder. Other folders hold private sessions from unrelated projects.

The active session is normally the most recently modified `.jsonl` there. Confirm by grepping it for a distinctive phrase from this session's opening request. Then extract the digest into the scratchpad directory (or a temp dir):

```bash
jq -r 'select(.type=="user" or .type=="assistant") | .type as $t
  | (.message.content | if type=="string" then [{type:"text",text:.}] else (. // []) end)[]
  | if .type=="text" then "\($t): \(.text[0:2000])"
    elif .type=="tool_use" then "\($t) TOOL \(.name): \(.input|tostring|.[0:300])"
    elif .type=="tool_result" then "  RESULT: \((.content|tostring)[0:300])"
    else empty end' <session>.jsonl > <scratch>/reflect-digest.txt
```

If no file matches, write a tight digest of the session yourself (requests, corrections, decisions, tool failures, skills used) and pass that instead. Also read the project's `lessons.md` if one exists, so reviewers don't resurface lessons already recorded.

### 2. Spawn three reviewers in parallel

One message, three Agent tool calls. Reviewers must not edit anything. They return findings in their response.

| Lens | `subagent_type` | Prompt template |
|---|---|---|
| Judgment | `general-purpose` | `references/judgment-reviewer.md` |
| Tooling | `ocx-gpt-6-sol` in a session started with `ocx claude` (a different model family helps; elsewhere it fails with a 404), else `general-purpose` | `references/tooling-reviewer.md` |
| Divergent | `general-purpose` | `references/divergent-reviewer.md` |

Pass each template verbatim, substituting the digest path for `<ABSOLUTE_PATH>` (or the inline digest where marked). If an agent type is unavailable, fall back to `general-purpose` and say so.

### 3. Synthesize

One `general-purpose` Agent call with `references/synthesizer.md` verbatim and each reviewer's full output inlined where marked. It returns an Accepted / Rejected / Backlog list.

### 4. Structural enforcement check

Sanity-check the Accepted list. Any item that a lint rule, script, test or CI job would enforce more reliably than prose becomes a `check:` row; it moves to Backlog only when the check can't be built cheaply now. Prose is for judgment calls that mechanisms can't enforce. Check the reverse too: a hook, rule or rule-file line that only states a preference, or one written for older models (ALL CAPS, "think harder", "don't be lazy"), is a removal candidate. Newer models need fewer instructions, so prune and add back only what the model then misses.

### 5. Approval

Show the synthesizer's full Accepted / Rejected / Backlog output and wait for explicit approval. The user picks which rows to apply and may redirect routings. Then continue at "Applying approved edits".

## Social mode

Read `references/social-mode.md` and follow it. It collects new X bookmarks and GitHub stars with `scripts/social_collect.py`, checks each relevant tip against the live setup, and proposes edits only for tips the user's own sessions back. Then continue at "Applying approved edits" below.

## Applying approved edits

Used by every mode. Skill edits change every future session, so never auto-apply: show the proposals and wait for the user to pick which to apply.

Append Backlog items to the project's `lessons.md` under `## Backlog (from reflect)`, creating the file if needed. Each item names the pattern, what was hit, and the suggested mechanism.

For each approved Accepted row, follow its Routing exactly:

- Trivial edit to an existing skill (a bullet, a tightened sentence, a stale fact): edit it directly.
- Substantive edit (a new section, a pattern table, more than ~10 lines): use the `anthropic-skills:skill-creator` skill if available, otherwise draft the change, show the diff, then apply. In audit mode the drafted file is already in `reports/reflect-<date>/proposed/`.
- `tune description: <skill path>`: rewrite the description to front-load the trigger phrases the user actually used. If the model bypassed the skill on inline-pasted code, diffs, or text, state explicitly that the skill applies even when input is pasted inline. Re-run `scripts/check_catalog.py` to confirm no description collision with adjacent skills.
- `new skill: <kebab-name>`: create it with `anthropic-skills:skill-creator`, matching the frontmatter conventions of the user's existing skills. Don't invent a shape ad hoc.
- `check: <mechanism>`: add it to the repo's existing linter, tests or CI job before creating a new one. Prove it red then green: run it against the session's mistake (reintroduce the mistake in a scratch copy if it is already fixed) and show it fail, then pass on the fixed code.
- `steering: <rule file path>`: make the edit, keeping the file to navigation pointers and rules every session needs. If the user mirrors that rule file in other harnesses, list the matching edit for each copy, as for skill mirrors below.
- `review: <path>`: add the standard to the repo's `REVIEW.md`, creating it if needed, so the review step enforces it.

If the edited skill is one the user mirrors across tools (the same skill under other agent tools' skill folders), list the matching edit for each mirror copy next to the row, adapted to that copy's frontmatter, paths, and tool names, so the user approves them together. Apply them all, or none.

After editing, parse-check the frontmatter of every touched `SKILL.md` (`claude plugin validate <skills-dir>` works for a whole folder).

Then replay (Tier 3): for each edit made to fix a scored failure, give a fresh subagent (no access to this conversation) the original user prompt from the failed session and the edited skill, and check that it now takes the corrected step. For `tune description` edits, also run a negative precision check with an adjacent prompt that must not trigger the skill; for discipline skills, include a pressure prompt (time pressure or "just do it quickly") to verify the rule holds under pushback. The thread that wrote the fix knows too much to test it. If an edit fails replay, log one row (`date | skill | attempted change | outcome`) in `lessons.md` under `## Rejected skill edits` and report it as failed instead of done.

Finish with a short list, no preamble:

- Edits applied: `<skill path>`, what changed, one line each.
- New skills created: `<skill path>`, one line each (rare).
- Checks added: the mechanism plus its red and green commands, one line each.
- Rule-file edits: `<path>`, what changed, one line each.
- Backlog added to `lessons.md`: one line each.
- Dropped: one line per rejected finding, with the reason.

<!-- Session mode adapted from pstack `reflect` by Lauren Tan (MIT), github.com/cursor/plugins @ 12d587d. Audit mode adapted from skill-doctor in github.com/warpdotdev/common-skills (MIT, Copyright (c) 2026 Denver Technologies, Inc.), see NOTICE-warp-skill-doctor.txt. -->
