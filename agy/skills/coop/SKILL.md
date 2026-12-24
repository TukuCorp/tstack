---
name: coop
description: "Run one task end to end as a pair of agents, Claude Code and agy (Antigravity CLI), on matched effort tiers, side by side in two panes of the same Herdr tab. The harness you invoke drives and does the editing (or splits disjoint files with the peer when the plan says so); the other is the peer that brainstorms in parallel, critiques the plan, reviews, and verifies. They hand off through files in `.coop/<slug>/` and report back by `hc send`, without polling. Full send by default, for code and non-code tasks. Three switches fit it to the quota left: depth (`--full|--review|--verify`), who builds (`--build claude|agy|split`), and whether bulk slices go to necro lanes (`--labor necro`). Use for `/coop`, \"coop this\", \"pair with agy/claude on this\", or a request to have Claude and agy work a task together. Needs herdr-core (`hc`, HC_TERMINAL_ID set). Not for fanning out to many agents (use necro) or a single cross-model review of an existing diff."
argument-hint: "[--full|--review|--verify] [--build claude|agy|split] [--labor necro [--horde[=N]] [--goal]] <task>"
---

# Coop

Two agents finish one task together. You (the harness the user invoked) are the **driver**: you frame, plan, edit, fix, and report. The other harness is the **peer**: it works from files you name, writes inside the run folder (plus its own assigned files when the plan splits execution), and challenges your work. The peer runs at the tier that matches yours ("Strengths and tiers"); each side also takes the work it is stronger at.

| You are | Peer kind | Peer name | Your name in the ledger |
|---|---|---|---|
| Claude Code | `agy` | `coop-agy` | `claude` |
| agy | `claude` | `coop-claude` | `agy` |

The run is **full send**: no approval stops. You own it from the request to a verified result and a final report. The only reasons to stop early and ask the user are in "Stop and ask".

hc commands and gotchas: `references/hc.md` (next to this file). Brief, prompts, and report formats: `references/templates.md`. Read both before step 1.

## Modes

Three independent switches fit a run to the quota left on each side. Read them from the request; with none given the run is `--full`, built by the driver, with no labor lanes. Two roles: the **builder** is the side that edits during Execute and Fix (the driver unless `--build` says otherwise); the **checker** is the other side, which reviews and verifies. Nobody checks their own work.

**Depth** (what the checker does):

| Mode | Runs | Round caps |
|---|---|---|
| `--full` (default) | 1-8: brainstorm, plan, critique, execute, review, fix, verify, sign-off | critique 2, review 3, verify 2 |
| `--review` | 2-8: no brainstorm, the driver plans alone | critique 1, review 2, verify 2 |
| `--verify` | 2, 4, 7, 8: no brainstorm, critique or review round | verify 2 |

In `--verify` the peer still writes `04-checks.md` at the start of Execute, and its Verify prompt adds one read of the diff (blockers only, as `R1 [blocker]` lines in the verify file). Security, auth, permissions, data loss, concurrency and deletion tasks never run `--verify`: use at least `--review` and say so. Verify runs in every mode.

**Build** (`--build claude|agy|split`; default = the harness you are):
- The side named does all the editing in Execute and Fix. `split` is the existing split Execute (disjoint files per owner). Naming the driver's own harness is the default.
- When the builder is the peer: the driver still frames and plans, and `02-plan.md` assigns every repo file to the peer (`Execution: peer`). The peer is the only writer outside `.coop/<slug>/`; it gets the Build prompt for all slices. The driver writes `04-checks.md` from the plan alone, reviews read-only (Review), sends each accepted finding to the peer in the Fix prompt, and runs Verify. Brainstorm and Critique stay with the peer either way.
- A peer builder never commits or stages (a driver that builds commits its own slices, see Execute). The checker reviews `git diff -- <builder files>`, runs the checks, and commits once (by file name, never `git add -A`). The one exception is a split peer in its own worktree, which commits only on its worktree branch (split Execute).
- If the builder will not start or goes down, stop and report. No substitution.

**Labor** (`--labor necro`): the plan may mark slices `owner: necro`: bulk, repeatable work such as collecting data over many items, auditing many files, or extracting from many sources. Not code edits or judgment calls. Necro lanes run on OpenCode Go, so they spend neither side's quota. Details in Execute.

Record the choice as `Mode: <depth>; Build: <side>; Labor: necro|none` in `00-brief.md` and as one ledger row. Quota suggestions are in §0.3.

## 0. Preconditions

1. `HC_TERMINAL_ID` must be set (for example `t5`). If not, say you are not in an hc terminal and stop. This address is where the peer reports back. Call it `DRIVER`.
2. Read your space and tab ids from your own labels (`references/hc.md`, "Who and where you are"); the peer's pane goes beside you in that tab.
3. Check quota for both sides: `quota-axi` (Claude) and `quota-axi --provider agy`. A quota the user caps ("keep Claude under 30%") counts as the remaining quota. Flags the user gave win. Without them, run `--full` and print one line with a suggestion: a side projected to run out before its reset suggests `--review`; a side under 15% with a reset after the run would end uses `--verify` (and says so); one side with 25 or more points more left than the other suggests `--build` that side; bulk slices in the plan suggest `--labor necro`. Before launching labor lanes, also check `quota-axi --provider opencode-go`.
4. Work root: the git top level if the cwd is in a repo, else the cwd.
5. **Branch only when the user asks.** Stay on the branch the user is on, whatever the repo or the size of the task. Create `coop/<slug>` only when the user's own request uses git workflow words about this work: "branch", "PR", "pull request", "merge", `/merge`. The same words about something else ("merge these two sheets", "branch offices") don't count. In a repo, record the start branch and start commit (`git rev-parse HEAD`) in `00-brief.md`; that commit is the base for Checks, Review and Verify. Below, the **run branch** is `coop/<slug>` if you made one, else the start branch.

## 1. Frame (driver)

Pick a short kebab-case `<slug>`. Create `<root>/.coop/<slug>/`, add `.coop/` to `.git/info/exclude` in a repo (do not edit `.gitignore`), and write:

- `00-brief.md` from the template: Goal, Why, Constraints, Out of scope, Check (the done predicate and how it is proven), Task type (`code` or `non-code`), and the Peer rules block copied verbatim.
- `ledger.tsv` with the header row from the template. Log one row per decision, round, fix, or dispute from here on.

## 2. Start the peer

Reuse a live agent named after the peer (`hc get coop-agy` or `coop-claude`) if it sits in your tab. If it does, send it the **kickoff** prompt (templates). Otherwise start the peer as your child in a split beside you, with `--cwd <root>` and the kickoff prompt in the launch command (exact commands in `references/hc.md`). The kickoff says who it is, the run folder, the Peer rules, and the report-back command. Confirm the model and tier in its header line with `hc read <peer> --lines 0`: they must match the Tier match table. If the peer will not start after the fixes listed in `references/hc.md`, stop and report; never substitute a different agent or model.

Every prompt you send ends with the report-back line, so the peer sends to `DRIVER` when it finishes, even when it fails.

## 3. Phases

Each phase names its owner and its output file. The owners shown are for the default (the driver builds); `--build` moves Execute and Fix to the builder and Review and Verify to the checker (Modes), and the depth mode says which phases run. "Hand off" means: send the phase prompt, then keep working on your own share or end your turn; the report-back arrives as a new message from `coop-<peer> done: ...`. On every report-back, read the named file before you act on it. A report-back with no file, or a file without the required header, counts as a failure: re-prompt once, then log a gap.

| # | Phase | Owner | Output |
|---|---|---|---|
| 1 | Brainstorm | both, in parallel | `01-ideas-<peer>.md`, `01-ideas-<you>.md` |
| 2 | Plan | driver | `02-plan.md` |
| 3 | Critique | peer | `03-critique-r<N>.md` |
| 4 | Execute | driver edits, peer writes acceptance checks (split: both build disjoint files) | changes; `04-checks.md` (split: `04-build-<peer>.md`) |
| 5 | Review | peer, read-only | `05-review-r<N>.md` |
| 6 | Fix | driver | ledger rows |
| 7 | Verify | peer runs checks | `07-verify-r<N>.md` |
| 8 | Sign-off | both | `08-summary.md` |

**1. Brainstorm.** Skipped in `--review` and `--verify`. Hand off the brainstorm prompt, then write your own `01-ideas-<you>.md` **before** you open the peer's file, so the two stay independent. Then read both, note where they agree (a strong signal) and where they differ, and pick an approach. If they diverge wildly, the brief is under-specified: sharpen `00-brief.md` and rerun once.

**2. Plan.** Write `02-plan.md`: the chosen approach and the rejected ones in one line each, thin vertical slices (each with files or sections touched and its own check), the risks, and an `Execution: single | split` line (see Execute; split also names each slice's owner and file list). Keep it to the smallest change that meets the Goal. The critique checks the split too: overlapping files or a hidden dependency between halves is a blocker.

**3. Critique.** Skipped in `--verify`. Hand off the critique prompt. The peer tries to disprove the plan and returns `VERDICT: APPROVE|CHANGES` with findings `C1 [blocker|should|nit] ...`. Answer each finding in the ledger (`fixed`, `disagree` with evidence, or `declined` for nits and out-of-scope), update the plan, and rerun critique only while a blocker or should stays open. Limit: 2 rounds (1 in `--review`).

**4. Execute.** The plan's `Execution` line picks the mode; `single` is the default, and `--build <peer>` sets `peer`.

- **single** (default): hand off the checks prompt first: the peer reads the brief and plan and writes `04-checks.md`, the commands or source checks that would prove the Goal, without seeing your code. Meanwhile, build the plan slice by slice. After each slice, run its check; in a repo, commit each slice.
- **split**: choose it only when the slices fall into groups with **disjoint files** that can be built and checked on their own, and the work is big enough that doing them in parallel saves real time (roughly 3+ slices). Docs plus code, frontend plus backend, separate modules, or sections of a document are typical. In `02-plan.md`, give every slice an owner (`claude` or `agy`) and list the exact files each owner may touch; files neither owner lists are yours. Shared files (lockfiles, package manifests, a shared index or config) stay yours: the peer asks for a change to them in its report instead of editing. In a git repo the peer builds in its own treehouse worktree, so each side's checks see only its own half: commit this run's work so far on the run branch (if the tree holds changes that are not from this run, use `single` instead), run `python -X utf8 "<skill dir>/scripts/worktree_lane.py" acquire coop/<slug>-<peer> --holder coop-<peer>`, and put the returned `path` in the build prompt's worktree variant (templates). Then build your own slices in your checkout. When the peer reports, review `git diff <run branch>...coop/<slug>-<peer>`; if it touched a file outside its list, drop that hunk and log it. Commit your half, `git merge --no-ff coop/<slug>-<peer>`, run the full checks, then `worktree_lane.py release <path>` and `git branch -d coop/<slug>-<peer>`. Outside a repo both sides build in the same tree: hand off the plain build prompt, nobody commits, and you review `git diff -- <its files>` before the full checks. Then write `04-checks.md` yourself, or hand the checks prompt to the peer before review.

- **peer** (`--build <peer>`): hand off the Build prompt for every slice, and write `04-checks.md` yourself from the brief and plan. Do not edit repo files while the peer builds; stay available for questions it raises in its report. When it reports, review its diff, run the checks, and commit once.
- **labor** (`--labor necro`): slices marked `owner: necro` run as necro lanes, launched at the start of Execute so they work while the builder builds. Load the necro skill and follow it: one brief per lane (a bulk slice over about 40 items may use `--horde`, passing `--goal` or `--plain` through; a numberless `--horde` needs the user's N or a yes first, since a launch spends their machine). The driver launches the lanes, because its `HC_TERMINAL_ID` is where the reports arrive; add one ledger row per lane. Lane output is a lead, not a finding: keep every evidence label, never upgrade CLAIMED to VERIFIED, and send one fix round before filling gaps by hand. Merge the files into the deliverable only after necro's own checks; the checker then opens a sample of the rows in Review or Verify (source and quote), and `08-summary.md` says which parts the lanes produced and which were filled in by hand.

Outside split mode and peer-build, and outside its own listed files during split, the peer never edits outside `.coop/<slug>/`.

**5. Review.** Skipped in `--verify`. The checker reviews, read-only (the peer by default, the driver under `--build <peer>`). When every slice is in, run the repo's checks, then hand off the review prompt with the base (the start commit from `00-brief.md` or, outside git, the file list). Stage files by name, never `git add -A`: generated files (bytecode, build output) slip in otherwise. Do not edit while the peer reviews. Findings use `R1 [blocker|should|nit] <file>:<line> <claim>. Fix: ...`.

**6. Fix.** The builder fixes. Under `--build <peer>` the driver judges each finding as below, then hands the accepted ones to the peer in the Fix prompt and checks the result itself. For each finding, check it yourself: agree, make the smallest fix and log `fixed`; disagree, log `disagree` with file:line or command output; nit or out of scope, log `declined` in one line. Do not agree just to end the loop. If the fixes grew the diff, cut before the next round. Rerun review only while a blocker or should is open or behavior changed. Limit: 3 rounds (5 for security, auth, permissions, data loss, or concurrency); 2 in `--review`.

**7. Verify.** Runs in every mode, on the checker's side. By default hand off the verify prompt: the peer runs `04-checks.md` plus the repo's checks against the current tree and returns `PASS | ISSUES | BLOCKED` (in `--verify`, the prompt also asks for one blockers-only read of the diff). Under `--build <peer>` the driver is the checker: run the same checks yourself and write `07-verify-r<N>.md` in the same format. A finding counts only with the exact command and its output (code) or the source and quote (non-code). On `ISSUES`, rerun each failing command yourself and send the real ones to the builder to fix (you, by default), then verify again. Limit: 2 rounds; a check still failing after that goes in the report as open.

**8. Sign-off.** The checker's sign-off is the `SCORE` and `CONCERNS` lines of its last passing verify file; no extra round. Publish, push, share or send the deliverable only now, after a passing Verify; never during Execute. Any edit after that pass, even a fix you are sure of and even after the peer is gone, reopens Verify: send the checker one more verify round on the changed files, or list each such edit under Unverified in `08-summary.md` and the final report. Rerun the main check yourself and give your own score. Write `08-summary.md`: what was done, proof (commands and outputs), per-round scores table, disputes, declined items as follow-ups, and anything unverified. If a PR exists, put the scores table in its description. If you made `coop/<slug>`, finish it without asking again: when the user said "branch", "PR" or `/merge`, continue with the `merge` skill through the squash merge (the checker posts its last review there, so the diff is not reviewed twice); when they said only "merge", merge it into the start branch locally and push. Stop earlier only if the user said so ("just open the PR", "don't merge") or the merge skill says to ask. End every run on the start branch. If the work could not be merged, switch back anyway once everything is committed, and say which branch holds it. Then, if you started the peer in this run, end it (`references/hc.md`, Clean up); leave a reused peer running. Give the user the final report.

## Strengths and tiers

### Tier match

The peer runs at the tier that matches the driver, so neither side out-thinks or out-spends the other. Read your own tier first: Claude from its model id and session effort (`/effort`, else `modelSettings.<model>.effortLevel`, else `effortLevel` in `~/.claude/settings.json`); agy from its header line or `model` in `~/.gemini/antigravity-cli/settings.json`. A model or tier the user names wins.

| Claude side | agy side |
|---|---|
| Sonnet high | Helium High (`gemini-helium-high`) |
| Opus low | Neon Low (`gemini-4-neon-low`) |
| Opus medium | Neon Medium (`gemini-4-neon-medium`) |
| Opus high | Neon High (`gemini-4-neon-high`) |
| Opus xhigh or max | Neon XHigh (`gemini-4-neon-xhigh`) |

Rule of thumb: the latest Opus at the thinking level in use pairs with the latest Neon at the same thinking level (max pairs with XHigh, Neon's top level). The rows name model families, not versions; if `agy models` lists a newer Neon than the ids shown, use the newer one at the same level. Read the table from your side to the peer's. Sonnet at any other effort and Helium at any other tier use the Sonnet row too: the peer still starts at high. Launch flags are in `references/hc.md`.

### Who does what

| | Claude (Opus/Sonnet) | agy (Neon/Helium) |
|---|---|---|
| Stronger at | design and frontend (UI, layout, visual polish), facts, structure, code | prose, and ambitious, inventive problem solving |
| Watch for | over-caution: rules, guards, caveats, fallbacks and limits nobody asked for | ambition that outgrows the Goal |

- **Design and frontend go to Claude.** Pages, components, styling, charts, slide and artifact layout: Claude builds them. When agy drives, mark those slices `owner: claude` in `02-plan.md` (files listed, as in split mode).
- **Ideas lean on agy.** In Brainstorm, when agy's approach is bolder than Claude's, Claude must name the concrete risk before choosing the safer one. "More conservative" is not a reason. Scope still stays inside the Goal.
- **agy checks Claude for over-caution.** In Critique and Review of Claude's work, agy flags any rule, guard, caveat, fallback, config option or limit the brief never asked for, as `should`. Claude removes it or cites the line of the brief, a constraint, or a real failure that needs it. Claude checks agy's work the other way: anything past the Goal is scope creep.

### Writing goes to agy

agy is the better writer, so agy writes the words of every prose deliverable: emails and comms, docs and READMEs, reports and memos, artifact and slide copy, PR descriptions. Claude owns facts, structure, design and code.

- **agy drives:** it writes the prose itself; Claude reviews it for facts and gaps.
- **Claude drives:** mark each prose slice `owner: agy` in `02-plan.md` (files listed, as in split mode; this is allowed even with `Execution: single`). Send the build prompt for those slices. Before that, you may write a fact-first draft: an outline with every number, source, and decision. If you do, agy rewrites it with its unslop skill instead of starting from nothing. Either way, run `fact_guard.py` from your unslop skill (`scripts/fact_guard.py <draft> <final>`) on the result, and fix any dropped or added facts yourself.
- Review and verify stay as above. The peer that wrote the prose does not verify its own facts: when agy wrote it, Claude checks every claim against the sources in Verify.

## Non-code tasks

Research, docs, decks, memos: the same phases, with these swaps. The "slices" are sections. The Check is the reader's question answered with every factual claim cited to an original source. Review looks for unsupported claims, wrong numbers, missing counterpoints, and AI-sounding prose. `04-checks.md` lists claims to trace and numbers to recompute; Verify opens each source and quotes the line that supports or contradicts the claim. The prose itself is agy's, per "Writing goes to agy" in "Strengths and tiers"; the final text still gets the mechanical check from the unslop skill.

## Rules

- **One writer per file.** By default only you edit files outside `.coop/<slug>/`; in split mode, and for prose slices owned by agy, the peer also edits exactly the files the plan assigns it, during Execute only. Under `--build <peer>` the peer is the only writer, in Execute and Fix, and you edit nothing outside `.coop/<slug>/`. In a repo, the split peer's edits happen in its own worktree. Necro lanes write only their own output files. Never both on one file. The peer may keep repro scripts in `.coop/<slug>/scratch/`. Review, fix, and verify always run with you as the only writer.
- **Files carry content, prompts carry pointers.** Keep each prompt to a few lines naming the files to read and the file to write.
- **No polling loops.** Hand off, then do your own share or end your turn. The report-back wakes you. If you need to check on the peer, one `hc get <peer>` plus `hc read <peer> --lines 0` is enough.
- **Fight scope creep.** Hold every round to the Goal. A finding about a different path, a rare case, or a small cost is a nit.
- **No substitution.** If the peer is down, stop and report; do not continue alone and call it a coop.
- **Ledger, not memory.** Every round, verdict, score, and dispute goes in `ledger.tsv`. Never invent a score; write `no score`.
- **Disputes.** You decide, with evidence. A blocker the peer raises twice that you still reject goes into the final report as an open dispute.

## Stop and ask

Full send covers the task's own edits and checks. Stop and ask the user only for: production or shared-resource changes, data deletion, pushes to a default branch (unless the user's request asked for the merge or push), spending money, launching a numberless `--horde`, sending messages to people, a peer or builder that will not start, or a Goal that turns out to be contradictory.

## Final report

Lead with the outcome, then: the branch line (`Branch: <start> -> <now>`, plus any branch still holding unmerged work), the mode line (`Mode: …; Build: …; Labor: …`) and why, the run folder path, proof (command and output), the scores table, open disputes and follow-ups, and what stayed unverified. Keep it short.

While the peer works, update the user in one line: who is doing what, and what comes next. Don't preview the deliverable. Describe its contents once, here; on a later round, report only what changed.
