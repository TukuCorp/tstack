# Horde search: item lists, coverage files, and findings

Use when a horde repeats a search or harvest across many sources (job boards, employer pages, registries, directories) rather than enriching entities whose ids are already known.

## Manifest
- One row per search source, not per finding: columns `id`, `kind` (query type such as `li`, `web`, `portal`), `query`, `location`, `url`, `note`. Build it with a script. Prefix ids by kind (`emp-001`, `don-086`) so gaps and coverage read at a glance.
- Put the do-not-repeat list in its own TSV (`<work>/past_<things>.tsv`) with the identifiers a lane can match on (posting id, url, company + title), and name it in the brief under "Decided (do not re-open)". Also list excluded entities explicitly there; do not make lanes re-derive them from a config file.
- State in the brief that the other shards' output files are out of scope, so lanes neither read nor write them.
- Mix kinds across shards (item order, contiguous chunks) so each lane exercises query, page-fetch and portal branches.

## Lane outputs: coverage TSV + findings JSONL
- Per-item coverage goes to `<prefix>-<lane>.tsv`: required columns `id`, `label`, `url`, `date` (the merge script checks these four), then the task's own columns such as `kind`, `hits`, `screened`, `kept`, `note`. One row per input id.
- Label meaning for a search item: VERIFIED = source searched and at least one new posting screened; PARTIAL = searched but blocked or thin; NOT FOUND = searched, zero relevant new results (acceptable). Fill `url` and `date` for every VERIFIED/PARTIAL row.
- Findings go to a second append-only file `<prefix>-<lane>-jobs.jsonl` (or `-leads.jsonl`): one JSON object per kept item with every field the downstream board needs, the fetched-evidence path (e.g. `jd_file` under a shared evidence folder), scoring fields, and `source_item` linking back to the manifest id.
- The brief must require a self-check before report-back: every manifest id has exactly one row, labels are valid, no duplicate ids, every JSONL line parses and its evidence file exists and is long enough, and no kept item matches the do-not-repeat list or an excluded entity.

## Why split the two files
`merge_shards.py` keeps one row per manifest id, flags duplicates and unknowns, and checks label/url/date consistency; it cannot hold several findings per source. The TSV proves coverage; the JSONL carries the findings with room for arbitrary fields. Verify the TSV by script and read only flagged rows, then dedupe, rank and publish from the JSONL yourself.

## Pilot
Pilot 3 items mixing kinds (one query item, one page/employer item, one portal item). If the lane skips the fetch-the-real-page requirement or invents fields, tighten the "keep only if" block before launching the full shards.
