# Source lanes: OpenCode `--goal` lanes beside deep research

Gemini and NotebookLM read the open web broadly. Source lanes go deep in one source type each, following leads that a single deep research prompt misses. They start at the same time as the two deep research runs, each in its own Herdr tab.

## Pick the lanes

| Lane | Bucket | Run it when | Search with |
|---|---|---|---|
| `rs-ind` | industry (may also write `web` rows) | default; always for `domain` mode | web search: government, national labs, standards bodies, operators, consultancies, trade bodies, vendor docs and filings |
| `rs-gh` | github | default; always when the topic names a repo, package or API | `gh search repos`, `gh search code`, then `gh api` for README, releases, commit recency and issues of the strongest repos |
| `rs-acad` | academia | default; always for `math` or `literature` mode | OpenAlex, arXiv and Semantic Scholar APIs by `curl` (backends in [exhaustive.md](exhaustive.md), Bucket Backends), then forward and backward citations of the strongest papers. Link each paper's arXiv abstract page or open-access copy (OpenAlex `best_oa_location`), not its DOI: DOI pages are often paywalled, so the quote can't be checked |

- Run all three unless the topic clearly has no sources of that type (an internal process has no papers); say in the brief which lane you dropped and why.
- At most 4 Herdr tabs per run: `gemdr` plus up to 3 lanes. With NotebookLM that makes 5 runs at most. `--max-workers` lowers the lane count when given.
- Preconditions are the necro skill's own (`HC_TERMINAL_ID` set, `hc` works). The lanes don't need the browser, so they run even when `gemdr` can't start.

## Launch

1. Run one quick orienting search first, so each brief can name the terms, players and time frame that matter.
2. Write each brief with necro's brief template at `research/sources/<date>_<slug>.<lane>.brief.md`. Each carries:
   - the topic and the research prompt (`research/sources/<date>_<slug>.gemini-dr.prompt.md`);
   - the lane's source type and tools from the table, and "stay inside your source type: `<other lanes>` cover the other types and Gemini and NotebookLM cover the open web";
   - "each `gh`, `curl` or web search call counts as one search" (GitHub and academic lanes search by command, not by a web search tool);
   - Output: the contract printed by `python <skill>/scripts/lane_rows.py --print-contract --max-searches 20 --max-rows 40`, written into `research/sources/<date>_<slug>.<lane>.md`;
   - Done when: the BEGIN_SOURCES block holds 15 or more rows, or the search budget is spent and the block lists its gaps.
3. Launch the lanes as the necro skill describes, with `--goal`, on its default model, named `rs-ind`, `rs-gh`, `rs-acad` (rename on a collision, as necro says). Stall watcher at 30 minutes per lane.

## When a lane reports

1. Validate its block: `python <skill>/scripts/lane_rows.py --parse research/sources/<date>_<slug>.<lane>.md --out research/sources/<date>_<slug>.<lane>.jsonl --id <lane>`. On `status=empty`, send one fix round ("write the BEGIN_SOURCES block the contract describes into your output file") before recording the lane as a gap.
2. End the lane as necro describes.
3. Once every source lane but one has finished, give the last one 10 more minutes, then stop it (`hc kill <lane>; hc rm <lane>`) and record its source type as a coverage gap. This rule never applies to `gemdr`, which has its own 80-minute watcher.

## Merge and write

- Merge the finished lanes into the ledger, with no queries (merge only): `python <skill>/scripts/wide_pass.py --ledger research/sources/<date>_<slug>.sources.jsonl --merge <lane1>.jsonl --merge <lane2>.jsonl`. It dedupes and marks the rows `pass:"agentic"` with provisional tiers.
- Check the quotes: `python -I -X utf8 <skill>/scripts/check_quotes.py --ledger research/sources/<date>_<slug>.sources.jsonl --out research/sources/<date>_<slug>.quotes.json`. It fetches each row's page and marks its quote `found`, `partial`, `missing`, `pdf`, `no-quote` or `not-fetched`.
- Write the brief once every run has ended. Lane rows are leads like the deep research reports: cite a row only when its quote is `found`, or when you opened the page yourself (`partial`, `missing`, `pdf`, `not-fetched`) and saw the quote there. A `hint` is never evidence.
- Header: `**Route:**` names every run that worked; `**Sources (lanes/cited):** <ledger rows>/<cited>`. Add a Source Coverage table with one row per lane that ran (bucket | target 15 | gathered from the ledger | cited), and carry each lane's `.gaps` file into the coverage notes.
- Keep each lane's `.brief.md`, `.md`, `.jsonl` and `.gaps`, and the `.quotes.json`, next to the ledger as the trail.
