# Brief template for one /necro lane

Copy this to `<prefix>-brief-<lane>.md` in the project folder and fill the angle brackets. Write it in UTF-8. Keep the agent's prompt short ("read this brief and execute it"); the work lives in the file because long prompts get mangled by terminals and a file does not.

```markdown
# Brief <lane>: <one-line scope>

Folder: this folder. Output file: `<prefix>-<lane>.md`. Throwaway files go in `_<prefix>/`. Today is <date> (<timezone>).
Context: <who the work is for, in two or three sentences>. Another agent (`<other-lane>`) covers <its slice>; stay on <this slice>.
Out of scope: <what this lane must not research, edit or write, including the other lanes' output files>.
Decided (do not re-open): <methods, choices and constraints the user or the project already settled, and the options already rejected; "none" if none>. If the evidence argues against one, report it under "Where sources conflict or are thin"; never recommend a rejected option.

## Task
1. <Build the candidate list: what to include, target count, how many to keep after ranking.>
2. <For each item, the exact fields to collect.>
3. <Scoring rubric: criteria, scale, maximum, tie-break, caps (for example "no independent evidence caps that criterion at 1").>
4. <Any extra table the reader needs.>

## Evidence rules
- Allowed, by weight: <official documents, primary sources, dated news from named outlets, ...>.
- Excluded as evidence: <forums, social media, anonymous testimonials, SEO list sites that copy each other, ...>.
- If the output carries verbatim quotes, check each one appears on the fetched page by script (normalise whitespace and diacritics) before writing it; a quote not found on the page is dropped and the claim's label lowered. Fetch with Scrapling (`from scrapling.fetchers import Fetcher; Fetcher.get(url, stealthy_headers=True).html_content`), not urllib: some sites (suckhoedoisong.vn) serve urllib a stub page with no article text. A page that still has no article text is NOT FETCHED, not a failed quote. (2026-11-17 PDP8 run: a verifier found invented quotes behind two VERIFIED rows.)
- Behind every number and key claim, keep the exact sentence from the page and its URL next to the row, so the caller can check it in seconds.
- Label every claim: VERIFIED (independent or primary source seen; URL and date), PARTIAL, CLAIMED (the subject's own page only), NOT FOUND, UNVERIFIED. Never invent figures, names, licence numbers or contact details. NOT FOUND is an acceptable answer.

## Hard rules
1. Do not print or paste raw page dumps, raw HTML or raw JSON into the terminal or any file. Extract fields with a script and write short rows.
2. No personal contact details of private individuals. A business hotline or domain is allowed as an identifier.
3. Search and read sources in <language> first. Write findings in <language> (headers may be English).
4. UTF-8 for all files; in Python pass encoding="utf-8" and reconfigure stdout. Avoid the dollar sign in shell text.
5. No dozens of browser tabs; fetch with scripts and keep only the fields you need.
6. Search budget: about <12> searches per item group or sub-question. At the budget, stop and write what you have, with the missing parts labelled NOT FOUND and listed under "Where sources conflict or are thin", instead of looping. On OpenCode (default), use web search and `fetch()` inside `execute`; `fetch()` returns raw HTML, so strip it to text in the script before returning it (or a Python fetch of DuckDuckGo HTML/Bing if blocked). On `--codex` lanes only, search from inside an exec script (`await tools.mcp__codex_apps__search_service_web_run({system2_search_query: [{q: "..."}]})`) — never emit `tools.web_search` or any `default.*` name as a direct tool call on routed Codex models.
7. Write files cleanly in UTF-8 using your native write/edit tool or a Python script (`open(path, "w", encoding="utf-8")`). On `--codex` lanes using `apply_patch`, start with `*** Begin Patch`, then `*** Add File: <path>` or `*** Update File: <path>`, and end with `*** End Patch` (one file per call; no `@@ -0,0 +1 @@` unified-diff headers).

## Output
`<prefix>-<lane>.md`: Method and evidence limits; Candidate table (fields, labels, URL, date); Scores and ranking; <extra sections>; What the sources agree on (5 bullets); Where sources conflict or are thin; Sources (numbered).

## Done when
<Checks the agent can run on its own output, e.g. "every candidate row has all fields filled or labelled NOT FOUND; every VERIFIED claim has a URL and a date; the ranking uses only the rubric above".> Re-read the file against these checks before the last action.

## Last action (mandatory)
When the file is finished, as your very last action run:
hc send <caller address> "<lane> finished: N rows, file <prefix>-<lane>.md"
(replace N with the real row count; <caller address> is the literal address the caller gave you, such as t5, not a variable). If you could not finish, still send it with the true state, for example "<lane> finished: partial, file <prefix>-<lane>.md". If you receive a fix request later, send it again when the fixes are done.
```

## Horde variant (`--horde`)

One template for every shard lane; `scripts/shard.py` fills the `{{...}}` placeholders and writes `<prefix>-brief-sNN.md`. Same sections as above, with these differences:

```markdown
# Brief {{LANE}}: <the one job> on one shard

Folder: this folder. Input: `{{SHARD_FILE}}` ({{N_ITEMS}} items, tab-separated, header row, first column `id`). Output: `{{OUT_FILE}}`. Throwaway files go in `_<prefix>/`. Today is <date> (<timezone>).
Context: <who the work is for>. Other agents run the same job on the other shards; stay on your shard.
Out of scope: every other shard, every other `<prefix>-sNN.tsv`, and anything not in your input file.

## Task
For each row of the input, <the job, with the exact fields to collect>.

## Output format
`{{OUT_FILE}}` is a UTF-8 TSV: header row, then one row per item, tab-separated, no tabs or newlines inside a field. Required columns, in this order: `id`, `label`, `url`, `date`, then the task's own fields. `label` is one of VERIFIED, PARTIAL, CLAIMED, NOT FOUND, UNVERIFIED (rules above). `url` and `date` are filled for every VERIFIED row. Never invent a value: NOT FOUND is a valid row.

## Resume rule
Append one row per item as soon as it is done. If `{{OUT_FILE}}` already exists, read its ids first and skip them; never rewrite or reorder finished rows. A relaunched lane picks up where the last one stopped.

## Done when
Every id in the input has exactly one row in the output, every label is valid, every VERIFIED row has a url and a date, and the file has no duplicate ids. Check it with a script before the last action.

## Last action (mandatory)
{{REPORT_BACK}}
```

The evidence rules and hard rules sections of the main template apply unchanged. In the caller's report-back, `N` is the real row count. `{{REPORT_BACK}}` is the `hc send` line, or in a chat-gateway run (`--no-report`) a sentence saying to finish the file and stop.

## Code-lane variant (`--code`)

For a lane that edits code in its own worktree (SKILL.md §3b). Same sections as the main template, with these changes:

- **Header:** `Worktree: <path> (branch necro/<prefix>-<lane>, cut from <your branch>). Work, edit and run every command there. Notes file: <abs path in your checkout>/<prefix>-<lane>.md.` Use absolute paths: the worktree does not contain the brief.
- **Task:** the slice, the exact files or modules the lane may change, and the files it must not touch (other lanes' slices, lockfiles, manifests, shared config: ask for changes to those in the notes file instead). Add the setup command if the checks need dependencies (`uv sync`, `npm ci`).
- **Hard rules, added:** commit on the lane branch only, staging files by name (never `git add -A`); never push, merge, rebase or switch branches; write tests before the fix where the repo has tests; leave nothing uncommitted except throwaway files.
- **Done when:** the repo's checks (name the commands) pass in the worktree, and `git status --porcelain` is empty.
- **Notes file:** files changed, commits (`git log --oneline <your branch>..`), check commands with their output, requested shared-file changes, anything unfinished.
- **Last action:** `hc send <caller address> "<lane> finished: <N> commits on necro/<prefix>-<lane>, checks <PASS|FAIL>, notes <prefix>-<lane>.md"`.

Why each part exists:

- **Context and the other lane's slice** keep lanes from overlapping and let the agent see the purpose behind the task.
- **Labels and "NOT FOUND is acceptable"** stop agents filling gaps with plausible inventions; a table full of honest NOT FOUND rows is more useful than a complete-looking one that is wrong.
- **Hard rules 1-2** exist because earlier agents were stopped by content filters and by runaway output when briefs left them out.
- **Out of scope and Done when** give the agent a boundary and a stopping test. Without them, open-ended briefs drift or stop early.
- **The last action** is how the caller learns the lane is done without polling.
