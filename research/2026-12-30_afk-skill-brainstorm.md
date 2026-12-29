---
title: "/afk skill: unattended quota burn across repos"
date: "2026-12-30"
type: "brainstorm"
depth: "standard"
source_request: "creation of a new global \"/afk\" skill for cc and agy that help to select 2-3 heavier coding projects/repos to work on towards push main status given a quota burn budget while im afk with no question"
slug: "afk-skill"
---

# Brainstorm: /afk skill

## Statement of Intent
- **Outcome:** `/afk 40` in Claude Code or agy shows one launch card and starts after 10 minutes if I don't reply. It picks 2-3 non-client repos and gives each its own Herdr space and lane, 2 running at once. Planned work ships to main first, then at most one new feature per repo that fits its written vision.
- **User:** me, while away or asleep.
- **Why now:** I built this by hand twice in one week (25 and 29 December 2026), and unused weekly quota expires.
- **Success:**
  - Reviewed work is on main with checks passing, and nothing is asked after the card.
  - Only the harness I typed it in spends its capped quota.
  - Lanes resume after a five-hour limit. The run ends at the level, after 12 hours, or at the weekly reset, whichever comes first.
  - I come back to one short page and a phone notification. Ideas that were not built are in each repo's masterplan page.
- **Out of scope:** client repos I didn't name; irreversible or outward actions (DEC-010); runs that start without me typing `/afk`; Codex, Opencode and Hermes versions.

Confirmed option by option in chat on 2026-12-30. The repo split was accepted afterwards, for now (Q-001).

## Problem & Why Now
Weekly quota goes unused when I'm away. Turning it into merged work takes a long setup each time: choose repos, write a brief for each, open the lanes, write a watcher that stops them, close out. Without that setup, a session stops at its first question, runs past the cap, or leaves work half-merged.

## Current vs Desired State
- **Current state:** no afk skill exists. The hand-made runs left two working prototypes in `~/Downloads/burn-2026-12-25/` and `~/Downloads/burn-2026-12-29/`: a brief and a report per repo, plus `watch.py`. The later watcher is about 4 KB, uses no model calls, and has a pure `decide()` with a small test. It polls `quota-axi`, messages the lanes through `hc`, sends a wrap-up near the cap, interrupts at it, and resumes lanes after a five-hour reset. Its cap, terminal names and Claude quota windows are hard-coded.
- **Measured burn:** on 29 December, 82% to 9% of a five-hour window cost about 7 weekly points (15% to 22%), so a full window is roughly 10 points. That is one Claude run with one or two lanes; agy has not been measured.
- **Desired state:** the same run from one command in either harness, with the watcher and brief as tested skill files instead of being rewritten each time.
- **Key repo surfaces:**
  - New: `claude/skills/afk/` and `agy/skills/afk/`, with identical text, a watcher script, a repo-scoring script and a brief template.
  - `sync.py` (mirrors the live folders) and `tests/`: a mirror test like `test_merge_mirrors.py`; `test_self_contained.py` and `test_file_length.py` already apply.
  - Reused: `quota-axi`, `hc`/herdr, `masterplan` (`narrative.improvements`, unattended mode), the `merge` rules for repos that only take pull requests.

## Resolved Decisions

### Chosen by me
- **DEC-001:** One launch card with repos, tasks and stop level. It starts by itself if I don't reply; no questions after it.
- **DEC-002:** The number is the weekly level to stop at, not points to spend. `/afk 40` stops when the week reads 40% used.
- **DEC-003:** Client repos are never picked automatically, because they need a human in the loop. They run only when named, as in `/afk 40 <repo>`.
- **DEC-004:** Repos are scored on ready work, working tests, recent activity and a clean tree. Recently burned repos rank lower. I can name or ban repos.
- **DEC-005:** Planned items first (`activeContext.md`, masterplan), then new features.
- **DEC-006:** At most one new feature per repo per run, only after the planned items, and only if it serves an approved vision.
- **DEC-007:** Every other idea goes into that repo's masterplan page, as `narrative.improvements` entries, then the page is rendered again. The final page links to it.
- **DEC-008:** One Herdr space and lane per repo, 2 running at once; the third starts when one finishes.
- **DEC-009:** Work that passes tests and a fresh review is merged and pushed to main, including pushes that trigger a deploy. If a deploy breaks the live page, the lane reverts it.
- **DEC-010:** Still off limits: releases, tags, package publishing, force pushes, deleting data, one-way migrations, messages to people, spending money.
- **DEC-011:** The harness I typed it in runs the lanes, and the cap applies to it. A fresh read-only reviewer from the same harness checks each piece. No coop and no necro.
- **DEC-012:** The watcher resumes lanes after a five-hour reset. The run ends at the level, after 12 hours, or at the weekly reset. Without the last stop the counter returns to 0% and the run could burn a second budget.
- **DEC-013:** Output is one short page across all repos (merged with links, parked and why, not verified, quota used) and a phone notification.

### Defaults shown in chat, no objection
- **DEC-014:** The card waits 10 minutes.
- **DEC-015:** Wrap-up goes out 2 points before the level; lanes are interrupted at it.
- **DEC-016:** Already at or past the level: refuse to start and say so.
- **DEC-017:** No number given: current level plus 10, about one full five-hour window.
- **DEC-018:** A fix that fails twice is parked. This replaces the global "stop and ask" rule for these runs.
- **DEC-019:** Lanes leave uncommitted files alone.
- **DEC-020:** Public repos get a check for private data before every push.

### Settled from the repo
- **DEC-021:** The repo lists live in a private local file, never in the skill. tstack is public and the lists name private and client repos.
- **DEC-022:** The watcher is a plain script. No hooks.
- **DEC-023:** A repo whose folder is off its default branch, or has uncommitted files, is not picked automatically. The card says why it was skipped.
- **DEC-024:** Masterplan pages and state files are not committed in public repos; the masterplan skill already requires asking first.
- **DEC-025:** A repo that takes changes only through pull requests keeps that rule. If its gate needs the other agent, the pull request stays open and is reported.

## Assumptions & Constraints
- **ASM-001:** Lanes use each harness's normal permission mode. A blocked action is noted and skipped, never worked around.
- **ASM-002:** agy can be watched the same way through its `gemini_5h` and `gemini_weekly` readings. Not tested in a full run.
- **ASM-003:** Claude Code can send the phone notification itself. The agy route is unknown and needs a check during planning.
- **CON-001:** The quota reading covers everything on the account, so my own use during a run counts toward the level.
- **CON-002:** The laptop has 16 GB RAM, and free disk fell to about 3 GB in December. Heavy jobs run one at a time across lanes, behind a shared lock.
- **CON-003:** Needs herdr-core (`hc`) and a computer that stays awake.
- **CON-004:** The watcher acts only on a fresh quota reading. If readings keep failing, it must wrap the lanes up rather than let them run on.

## Approaches Considered
- **Chosen:** a thin skill around the December watcher and brief, with one lane per repo. It has already worked twice, and the watcher costs no quota.
- **ALT-001:** One session working through the repos in turn. Lighter on RAM, but slower, and one stuck repo blocks the rest.
- **ALT-002:** Three lanes at once. Fastest burn, but RAM and disk were already tight with fewer.
- **ALT-003:** `/coop` in every lane. Stronger review, but it spends both quotas and needs two caps.
- **ALT-004:** Necro lanes for bulk coding. Stretches the cap, but the aim here is to use this quota.
- **ALT-005:** A scheduled run through `dloop` or cron. I want to start each one myself.

## Out of Scope
- Client repos I didn't name.
- Everything in DEC-010.
- Starting without `/afk`.
- Codex, Opencode and Hermes versions.
- Approving a repo's vision. Only I do that, in a masterplan session.

## Open Questions
None. Answered 2026-12-30:
- **Q-001:** the repo split is accepted for now and must stay easy to change. It lives in `~/.config/afk/repos.json`, outside this repo.
- **Q-002:** `/afk` never runs tstack, even when named.
- **Q-003:** if the vision is missing or out of date, the lane drafts or updates it first and may build its one feature against that draft. The report says it is a draft.

## Suggested Check
- Unit tests for the watcher's `decide()`: wrap-up, interrupt, five-hour resume, weekly reset, 12-hour end, stale reading. `QUOTA_AXI_SNAPSHOT` can feed it recorded readings.
- One supervised pilot: a single small repo, with the level 2-3 points above the current reading, in Claude Code and then agy. Run 2-3 repos only after both pass.
