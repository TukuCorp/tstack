# Social mode

Turn the user's saved posts (X bookmarks) and starred GitHub repos into ranked proposals for their skills, rule files and checks. Other people's tips are leads. Evidence from the user's own sessions decides what gets proposed as an edit.

Let `SKILL_ROOT` be the directory containing `SKILL.md`, and `WORK` a fresh folder in the scratchpad or system temp dir. Run every Python script with `python -I`. Run this mode by hand only, never on a schedule: it drives the user's logged-in X account.

## 1. Collect what is new

The collector skips items recorded in `~/.reflect-social/seen.json` and adds the new ones. Pass `--all` to look at everything again, or `--no-save` for a trial run.

**X bookmarks.** Use a browser tool that runs JavaScript in the user's logged-in browser. `scripts/x_bookmarks.js` reads the bookmarks from X's own web API, one page of 100 per evaluation, and on the last one downloads `x-bookmarks-<date>.json`, normally into `~/Downloads`. Never open X's app pages (`x.com/i/history`, which replaced `/i/bookmarks`): they freeze once browse attaches, and a frozen x.com tab blocks every other x.com tab until the extension is reloaded. With browse, open the tab on `https://example.com/` (opening an x.com address directly can hang on attach), `page.goto('https://x.com/robots.txt')`, then repeat `await page.evaluate(src)` with the file's text until it returns `done: true` (an `error` means X changed its API: report it). Save the file through the page's own download: the browser tool's privacy filter can block returning the data directly, and you must not work around that filter. Close the tab when done. If this harness has no such browser tool, ask the user to paste the script into the devtools console on `x.com/robots.txt` and rerun it until it reports `done`, or for a bookmark export they already have.

**GitHub stars.** Ask which login and lists if the user did not say. Reading public lists needs no login to that account.

```bash
python -I "$SKILL_ROOT/scripts/social_collect.py" --out "$WORK" \
  [--x-json ~/Downloads/x-bookmarks-<date>.json ...] \
  [--gh-user LOGIN [--gh-list SLUG ...] [--gh-stars 50]]
```

If it prints `new=0`, say there is nothing new since the last run and stop.

## 2. Triage

Read `$WORK/social-digest.txt` (one line per item). Mark each item `relevant` or `skip` and give it a theme, such as hooks, evals, supply chain, rule files, browser automation, or a skill to borrow. Keep only tips about the user's agent setup: harnesses, skills, hooks, rule files, tools, workflows. For a batch over about 100 items, give each chunk to a cheaper subagent and spot-check its verdicts against the digest. Open linked posts, repos or READMEs only for relevant items whose line is too thin to judge. Always open items marked `X-ARTICLE`: the bookmark list shows only an Article's teaser (often "Must read." or nothing), so the line says nothing about its body.

## 3. Status against the live setup

For each relevant tip, check the user's real files and installed tools: `have`, `partial` or `missing`, each with a file:line or a command and its output. For a starred repo, compare it with the user's own skill or tool that does the same job before you call it missing. A tip the setup already follows is dropped, with one line saying where.

## 4. Join with the user's own evidence

A tip is **backed** when the user's own work shows the problem it fixes. Evidence counts only from these sources:

- the latest audit report (`reports/reflect-*/report.json`, findings and low scores)
- `lessons.md` entries in the projects you looked at
- a hit in recent session transcripts: collect them as in `references/audit-mode.md` step 1, then grep `$WORK/transcripts/` for the tip's terms. Cite the session id and quote the line.

A tip without such evidence is an **idea**. Ideas never become edits in this run. They go to the Backlog unless the user picks one directly.

## 5. Report and approval

Write `$WORK/social-report.md`: the counts (collected, new, relevant, backed, ideas), then one ranked table.

| # | Adopt | Source | Status + evidence | Backed by | Lands in | Effort |
|---|---|---|---|---|---|---|

Rank backed items first, then by how often the problem appears and how cheap the fix is. "Source" is the post or repo URL. "Lands in" is a routing from "Applying approved edits" in `SKILL.md` (`check:`, `steering:`, `new skill:`, an edit to a skill path). Prefer a check over prose, as in session mode step 4.

Show the table and wait for the user to pick rows. Then continue at "Applying approved edits". Record unpicked ideas in the Backlog under "Backlog (from reflect)", and put the source URL on each.
