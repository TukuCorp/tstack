---
name: research
description: Produce a cited pre-planning research brief for a topic, repository, or upcoming project phase and save it to `research/YYYY-MM-DD_slug.md`. For bulk collection over many items or a ranked comparison deliverable, use the necro skill instead. Use only when the user asks for it with `/research`, not during normal implementation, coding or casual discussion.
argument-hint: "[topic or phase] [--mode domain|codebase|math|literature|all] [--depth standard|deep|exhaustive] [--sources N] [--ratio github=..,academia=..,industry=..,web=..] [--strict-ratio] [--max-workers K] [--then ...]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Glob
  - Grep
  - WebFetch
  - Task
  - context7_resolve-library-id
  - context7_query-docs
---

# Research

## Purpose

Produce a compact, source-backed brief before planning or implementation.
Ground the next phase in existing tools, repos, methods, and published work rather than assumptions.

This skill is for research briefs, not paper drafting.
Do not produce APA-style report sections, journal prose, or paper-writing scaffolding.

## Trigger

- Run only on explicit `/research`, or when a necro lane prompt asks for it.
- Treat `$ARGUMENTS` as the research topic plus optional flags.
- Do not auto-trigger during normal implementation, coding, or casual discussion.

## Output Contract

- Save one markdown brief to `research/YYYY-MM-DD_slug.md` in the current workspace.
- Create `research/` if it does not exist.
- Derive a 2-4 word ASCII kebab-case noun-phrase slug from the topic.
- If a same-day filename already exists, append `-2`, `-3`, and so on.
- Print the saved filepath after writing the brief.
- When the exhaustive workflow runs, also save the source ledger to `research/sources/YYYY-MM-DD_slug.sources.jsonl` (create `research/sources/` if needed) and print its path alongside the brief.

## First Route: Parallel Deep Research

Try this before anything below, at every depth, and before asking about `--ratio`. Up to five runs start together, each in its own Herdr tab or background command, and report back to the main session. Steps, briefs and done-checks: [references/gemini-deep-research.md](references/gemini-deep-research.md) for the two deep research runs, [references/source-lanes.md](references/source-lanes.md) for the source lanes.

- **Gemini:** one cheap OpenCode lane runs Gemini Deep Research at Neon High in the user's logged-in browser. Broad and slow (about 40 minutes, about 200 sources).
- **NotebookLM:** `scripts/nlm_report.py` as a background command, with no agent and no browser. Shorter and fast (about 5 minutes, about 50 sources). It has no model or thinking setting.
- **Source lanes:** up to three OpenCode necro lanes in `--goal` mode, one per source type: `rs-ind` (industry), `rs-gh` (GitHub), `rs-acad` (academic). They follow leads inside their source type and return checked source rows for the ledger.
- **Skip all of them** when `codebase` is the only mode. When `codebase` is one of several modes, run that mode locally as usual and use these for the rest.
- **Account:** the work Google account. The personal one is a backup for when the work account has reached its Deep Research limit, and for nothing else.
- **When they work**, they replace the retrieval pass: no `wide_pass.py` queries, web buckets or ratio question. Wait for every run, then write the usual brief, with `**Route:**` and the runs that worked in the header, links to the raw reports (`research/sources/YYYY-MM-DD_slug.gemini-dr.md` and `.nlm-dr.md`), and the lane ledger `.sources.jsonl` with its Source Coverage table as in source-lanes.md.
- **Reports and lane rows are leads, not evidence.** Open the original source of every claim you put in the brief and label it as in Citation Rules. Never cite either report itself. A claim in two runs is not confirmed by that: they often read the same pages. Where they disagree, the source decides.
- **If some runs fail**, write the brief from the rest and say which failed and why. **Fall back** to the methods below, with one line saying why, only when every run fails.

## Mode Selection

Support these modes: `domain`, `codebase`, `math`, `literature`, `all`.

- If `--mode all` is present, run `domain -> codebase -> math -> literature`.
- If one or more `--then` flags are present, preserve the explicit order.
- If no mode is given:
  - Run `domain -> codebase` when the topic names a repo, package, API, or active workspace.
  - Run `domain -> math -> literature` when the topic is algorithmic, optimization-heavy, or formulation-heavy.
  - Run `domain -> codebase -> math -> literature` when the topic is both implementation-centered and formulation-heavy.
  - Run `domain -> literature` otherwise.
- Add `codebase` whenever a specific repository or package is central to the question.
- Run modes sequentially so later modes can build on earlier findings.
- Treat `--then` as an explicit ordered mode list extension; ignore duplicates after their first appearance.

## Depth Selection

Support these depth levels: `standard`, `deep`, `exhaustive`.

- Default to `--depth exhaustive`.
- Use `--depth deep` when the topic is technically dense, evidence quality is central, or the user explicitly asks for extra rigor but wants fewer sources than exhaustive.
- Use `--depth standard` for quick, compact research briefs with 3-8 strong sources. Useful when the user wants a lightweight overview with minimal overhead.
- Guard: `--depth exhaustive` is resource-intensive (runs 250+ source wide-pass with orchestrator fan-out). For simple or quick questions, suggest `--depth standard` or `--depth deep` instead.
- `standard` should stay compact and high-signal.
- `deep` should widen search, compare competing approaches more explicitly, and gather enough evidence to surface contradictions and caveats without turning into a paper.
- `exhaustive` switches on the source-bucket ratio system, optional orchestrator-worker fan-out, two-pass retrieval, and source ledger in [references/exhaustive.md](references/exhaustive.md). The written brief still stays compact; the volume lives in the ledger.

## Exhaustive Depth

`--sources`, `--ratio`, `--strict-ratio`, and `--max-workers` apply only under `--depth exhaustive` (ignore them at other depths, with a one-line notice). If `--ratio` is omitted, ask the user to confirm or adjust the even default ratio before the wide pass. Defaults, flag resolution, backends, the source ledger, and the tier-based quality gate live in [references/exhaustive.md](references/exhaustive.md); follow it. The wide-pass helper covers academia and github, `industry`/`web` use `WebFetch` against topic-derived seed domains, and an optional agentic pass hands single sub-questions to necro lanes in Herdr tabs (Step 3 in [references/exhaustive.md](references/exhaustive.md)).

## Background Execution

The first route always runs from the main session: its lane and its background command report back there. The rest of this section is for the methods below it.

Run the research in the background so the user can keep working while it reads.

- Finish every interactive step first (subject check, the exhaustive ratio confirmation),
  then launch the work in the background and tell the user it is running.
- `standard` / `deep`: launch one background subagent that runs the full workflow
  inline (every selected mode itself, no nested subagents) and writes the brief.
  Give it the topic, flags, modes, output path, and these rules.
- `exhaustive`: the lead stays in the main session and runs the wide-pass helper itself;
  if it fans out, the bucket workers run as background subagents and the lead merges,
  tiers, and writes when they report back.
- Do not predict or summarize findings before the run reports back. When it does,
  print the saved filepath(s).
- If the harness has no background subagents, run in the foreground as before.

## Research Workflow

For each selected mode, run this sequence in order:

1. `Discovery` - identify the most relevant sources, repos, docs, papers, or reports for that mode.
2. `Verification` - confirm the key claims you plan to use, trace each back to the source that owns it, note source quality, and reject or flag unverified material.
3. `Comparison` - compare the strongest approaches, implementations, or findings rather than listing sources independently.
4. `Synthesis` - write the mode section with reusable conclusions, missing pieces, contradictions, and planning implications.

Then write the cross-mode synthesis after all selected modes complete.

## Core Operating Rules

- Inspect local repository context first when the workspace is relevant.
- Rank sources by the Preferred Source Order in [references/source-quality.md](references/source-quality.md); prefer primaries over commentary.
- Follow every material claim back to the source that owns it (the official doc, spec,
  source code, first-party API, or original paper) and cite that; when a secondary
  write-up is all you can find, cite it as secondary and say the primary was not located.
- Every material claim must carry a nearby citation, not only a trailing source list.
- Distinguish observed fact from inference explicitly.
- Surface contradictions, uncertainty, and sparse evidence plainly.
- Reject or flag claims that cannot be verified well enough to rely on.
- Keep the brief compact even in `deep` mode; increase rigor, not verbosity for its own sake.

## Tool and Source Strategy

- Use local repo tools first for codebase context: `Glob`, `Grep`, `Read`, and git metadata when relevant.
- Use `gh` or GitHub API for repository discovery, README retrieval, file trees, maintenance signals, issues, releases, and commit recency.
- Use `WebFetch` for direct URLs, DeepWiki pages, arXiv abstracts, official docs, and publication portals.
- Use Context7 when the topic centers on a known framework or package and up-to-date library docs matter.
- Prefer source-native search pages and direct URLs over generic result-page scraping.
- Under `--depth exhaustive`, `github` and `academia` are filled by the script-driven helper at `scripts/wide_pass.py`; `industry`/`web` use `WebFetch` against topic-derived authoritative domains (no general web search tool in this environment). See [references/exhaustive.md](references/exhaustive.md) for the full backend assignment.

## Subagent Policy

- Beyond the one background subagent that runs `standard` and `deep` (see Background Execution), default to no subagents for single-mode or narrow topics.
- Use one focused subagent when a single selected mode is clearly large enough to benefit from isolated exploration, such as a large codebase survey or literature-heavy scan.
- Use at most two focused subagents unless `--mode all` or equivalent scope makes broader parallelization clearly worthwhile.
- Assign one mode or one tightly scoped evidence-gathering task per subagent, with no overlap: give each a distinct angle, time frame or source scope, and list the others' tasks in its brief.
- Give every worker a budget of 8 to 12 searches or tool steps per task. Tell it to stop at the budget and return its verified findings, the exact quote or raw output behind each number with its URL, and a list of remaining gaps, instead of looping.
- When most workers have reported and one is still running well past them, stop it and record its task as a coverage gap in the brief instead of waiting.
- The main agent must merge, deduplicate, and reconcile all findings before writing the brief.
- Exception: under `--depth exhaustive`, the orchestrator-worker fan-out in [references/exhaustive.md](references/exhaustive.md) is optional: the helper script fills every bucket from the lead, so source volume never depends on spawning workers. If you do fan out, cap it at `--max-workers` (default 5); the lead still merges, dedupes, tiers, and writes the brief.
- If this run is itself a background subagent, run every selected mode inline: no nested subagents.

## Mode Guides

- Per-mode query patterns, evidence standards, and section templates for `domain`, `codebase`, `math`, and `literature`: [references/modes.md](references/modes.md).
- Source tiers, citation discipline, and quality signals: [references/source-quality.md](references/source-quality.md).
- Calibration examples for mode, depth, and subagent choices: [references/examples.md](references/examples.md).

## Brief Structure

Use this exact top-level structure:

```markdown
# Research Brief: <title>

**Date:** YYYY-MM-DD
**Modes run:** <comma-separated modes>
**Depth:** <standard|deep|exhaustive>
**Invocation context:** <original request>
<exhaustive only> **Sources (wide/deep):** <gathered>/<cited> | **Ratio used:** github=..,academia=..,industry=..,web=..

---

## Synthesis
<2-4 short paragraphs>

<exhaustive only: a Source Coverage table here - columns: bucket | target | gathered | qualified | cited | reallocated>

<mode sections in execution order>

## Vocabulary
| Term | Meaning | Say this | Watch out | Source |
|---|---|---|---|---|
<5-8 rows; omit section if codebase-only adds no new term>

## Sources
- [Title](URL) - source type; why it matters
<exhaustive only: end with a pointer to the full ledger at research/sources/YYYY-MM-DD_slug.sources.jsonl>
```

Pick terms of art that steer an agent toward better work, including words for failures and costs.

## Mode Section Contract

Each mode section should use this structure:

```markdown
## <Mode Title>
### Discovery
### Verification
### Comparison
### Synthesis
### Confidence
```

Guidance:

- `Discovery` names the strongest sources or repos you found.
- `Verification` states why the evidence is trustworthy enough to use, and flags weak or missing evidence.
- `Comparison` contrasts the main approaches, implementations, or findings.
- `Synthesis` explains what should be reused, what is missing, and what changes planning.
- `Confidence` ends with `High`, `Medium`, or `Low` and one short reason.

## Citation Rules

- Put citations next to the claim, sentence, or bullet they support.
- Use canonical URLs when possible.
- For disputed or easy-to-distort claims, quote or paraphrase narrowly and cite the source immediately.
- Note paywalled, dead, redirected, ambiguous, or rate-limited sources explicitly.
- Label each material claim VERIFIED (a primary or independent source seen, with URL and date), PARTIAL, CLAIMED (only the subject's own page says so), NOT FOUND or UNVERIFIED. These are the necro skill's labels, so claims move between a brief and a necro deliverable unchanged. Never upgrade a label in synthesis.
- Keep the final `## Sources` section, but do not rely on it as a substitute for claim-level sourcing.

## Synthesis Rules

- Write synthesis last.
- Combine findings across modes instead of repeating section bullets.
- State what already exists, what can be reused, what is missing, and what should shape planning.
- Prefix meaningful assumption changes with `[NOTE]`.
- Distinguish evidence-backed conclusions from informed inference.
- Keep synthesis to 2-4 short paragraphs.

## Quality Bar

- Prefer 3-8 strong sources in `standard` mode and enough strong sources in `deep` mode to support useful comparison.
- State when evidence is sparse, stale, contradictory, or indirect.
- Do not invent citations, metrics, repo activity, or literature consensus.
- Do not pad thin sections.
- Prefer a short honest brief over a long speculative one.

## Completion Checklist

- Ensure the selected modes match the topic or explicit flags.
- Ensure every material claim is sourced near the claim.
- Ensure every mode section includes discovery, verification, comparison, synthesis, and confidence.
- Ensure contradictions or missing evidence are surfaced when present.
- Ensure the brief is saved under `research/` with the required filename format.
- Ensure the synthesis reflects cross-mode findings rather than section repetition.
- Ensure the saved filepath is printed at the end.

## Examples

- `/research battery storage dispatch modeling`
- `/research REopt BESS dispatch --mode codebase --then math --then literature --depth deep`
- `/research build a lightweight PR review assistant --mode all`
- `/research grid-scale battery dispatch optimization --depth exhaustive --sources 250 --ratio github=30,academia=30,industry=20,web=20`
- `/research feature store architectures --mode all --depth exhaustive`
