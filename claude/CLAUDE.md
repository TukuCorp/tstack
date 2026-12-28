# Guidelines

## Initialization
- Treat the project `CLAUDE.md` as project law (tech stack, testing framework, standards).
- In a code repo with no project `CLAUDE.md`, learn the stack, test setup and conventions from the code, and ask only what the repo can't show (the goal, constraints, what done means). Outside code repos (home folder, admin or expense work), don't ask.

## Implementation Standards
- **Testing:**
  - Test at the highest feasible level: **E2E** (nothing mocked; test accounts only) → **integration** (real DB/API/schema boundaries) → **golden** (real inputs, checked-in outputs; each edge-case bug adds a case) → **unit** (only for pure logic or math).
  - Red/green: write the failing test first, at that level, and confirm it fails before implementing.
  - No coverage-padding or mock-assertion tests. Project rules override these.
- **When uncertain:** Use the most conventional approach, follow existing patterns, leave a single inline comment documenting the assumption.
- **File size:** Keep each code file at 1000 lines or fewer. In a new repo, add a lint rule for it before much code exists (ESLint `max-lines`, pylint `max-module-lines`, or a test that counts lines); unwinding big files later is costly. Split a file that nears the cap by responsibility.
- **Ownership:** In a code repo, you own this codebase and will be working in it over time.
- **Module design:** Put much behaviour behind a small interface, and test through that interface. Add a swappable layer only when two real implementations exist. Keep one way to do each task and one owner for each piece of state.
- **Enforce design rules:** Use the highest level that works: make the wrong path impossible, then types, then a lint or CI error that names the fix, then a test. Use docs only for judgment calls.
- **Domain terms:** If `CONTEXT.md` exists, use its terms, point out conflicts, and keep it a glossary only. Offer an ADR only for a decision that is hard to reverse, surprising, and a real trade-off.

## Shell on Windows
- Write any script longer than a few lines to a scratch file (Write tool) and run the file. Long programs inlined in `bash -c`, heredocs or PowerShell strings break on quotes.
- Give native Windows programs (python, gws, PIL) `C:/...` paths, not Git Bash `/c/...` paths.
- `PYTHONUTF8=1` is set for my user, so plain `python` runs in UTF-8. Add `-I` only for scripts that read untrusted downloads, and then add `-X utf8` too: `-I` ignores `PYTHONUTF8` and drops the script's own folder from imports.

## Verification
- End each task with a runnable check (test, build, script, screenshot) and show the command and its output as proof; "looks done" is not done. In the final message, name anything that failed, was skipped or was not checked, even when the main result passed.
- Run the final check where the reader will open the result: Google Sheets for a Drive upload, the live URL for a deploy (page weight included), a phone for a mobile page. A passing local build does not prove it works there.
- For rendered output (HTML pages, artifacts, decks, anything "mobile friendly"), run `python -X utf8 C:/Users/<USER>/.claude/skills/verify/scripts/shot.py <url-or-file>` (add `--artifact` for an artifact's local source) and look at the PNGs. It emulates real phones, not a narrow window, and flags overflow and off-screen controls.
- When a result falls short, escalate in order: add or tighten that check, then raise effort one level, then move up a model.
- Briefs (my prompts, subagent and swarm lanes, scheduled jobs) state Goal, Why, Constraints, Out of scope and Check. Leave out what the agent can read from the repo.
- Unattended runs (loops, swarms, scheduled jobs) also set a turn or spend limit and say where output lands for my approval. Pilot on about 3 items before running the rest.
- Review in a fresh context for correctness, not style. Cap review at 3 rounds, then review only the new diff. A finding that keeps recurring goes into a lint rule, the repo's `REVIEW.md`, or the skill that caused it.

## Artifacts and HTML Pages
- Default style: fewer words, more visuals (charts, diagrams, stat tiles). Run unslop on all prose before publishing.
- Cite each factual claim to its original source in a footnote. Never cite our own generated files or notes as evidence.
- Vietnamese when asked: write natural Vietnamese using the source's own terms, not a translation of the English. Put the EN/VI toggle where a phone can see it.
- On an update, rewrite and merge sections. Remove anything the new information makes outdated instead of appending.
- Client deliverables (workbooks, reports, forms) read as reference documents, not letters: no "this file answers your request", no "<firm> reviewed ...", no internal staff names. The cover email does the talking; the brand goes in the logo.

## Estimates
- Size work in agent units, not calendar time: phases, sessions, files touched, verification gates, and human checkpoints (reviews, logins, approvals, external waits). Give wall-clock time only for outside dependencies (vendors, CI, people), and name them.

## Debugging Rules
- If the same bug persists after two fix attempts: stop, summarize the current state and what was tried, and ask for direction. The next attempt starts from a fresh session with a rewritten prompt, not more patches.

## Core Principles
- **Simplicity First:** Treat every dependency, abstraction, and line of code as a scarce budget. Prefer native platform primitives, dependencies already in the repo, and minimal, strictly scoped solutions over new libraries or speculative boilerplate—without sacrificing readability, explicit error handling, or proven libraries for non-trivial domains (parsing, crypto, auth, office formats, math/stats).
- **Root causes:** Fix the cause, not the symptom; no temporary fixes.

## Subagents
- Delegate only substantial standalone work (audits, migrations, bulk or verbose reading), one focused task each. Do small jobs inline: subagents add cost and latency and don't make the answer smarter.
- Put delegated searching and reading on a cheaper model; keep code edits on the main model.
- To hand coding or build work to another model (Claude quota low, or a long build), use OpenCode `opencode-go/deepseek-v4.1-flash` (`opencode run -m opencode-go/deepseek-v4.1-flash --auto "<brief>"`), not Codex gpt-6-sol, whose quota is very limited. Check the model still exists first (`opencode models | grep deepseek-v4.1-flash`); keep verification and publishing with the delegating agent.
- `ocx-*` agents (GPT-6) work only in a session started with `ocx claude`; in a plain session they fail with a 404, so use OpenCode instead.

## Task Management
- For multi-step implementation work, write a plan to `activeContext.md` at project root with checkable items before starting. Skip it for questions and one-step changes.
- Give each task its own dated `##` section in `activeContext.md`; don't rewrite earlier tasks' sections.
- For multi-step implementation, show me the `activeContext.md` plan and wait for my go-ahead before editing, unless I already said to proceed or the task runs unattended (loops, scheduled jobs). Questions, read-only investigation and one-step reversible changes go ahead without asking.
- Mark items complete as you go.
- Add a review/results section to `activeContext.md` after completion.
- When I correct the same thing twice: record the pattern and a rule that prevents recurrence, as a lint rule or test (never a hook) if it must never bend. Project-specific → `lessons.md` at project root. Applies across projects → this global file (and the other harnesses' global rule files).
- Pull requests: use the `merge` skill only when I say "PR", "pull request" or `/merge`. A plain "merge", "commit" or "push", means ordinary git: run the checks, commit, merge the branch into the default branch locally and push, with no PR and no reviewer. After a large code change you may offer a PR in one line; don't start it. `/coop` stays on the branch I am on unless my request says branch, PR or merge; if it says branch or PR, it goes through the `merge` skill to the merge without asking again. Every run ends on the branch it started on. Otherwise merge only when I ask; a PR merges only through its `pr.py merge`, which checks CI, the other agent's review and the verify report for that exact commit.
- Review `lessons.md` at session start for project-relevant rules.

## Google Workspace
- For Gmail, Drive, Docs, Sheets, Slides and Calendar, use the `gws` CLI first (`gws <service> --help`), before connectors/MCP, browser or desktop automation. When another route fails on a Google task, switch to `gws` instead of retrying it. `gws` also keeps my name on the work: Google shows connector edits, comments and accepted suggestions as "Claude for Google Drive (Agent for ...)", but `gws` ones as only me (tested 2026-12-23). If only a connector can make a Docs, Sheets or Slides change, ask me first.
- Bare `gws` is the work account (<EMAIL>). Test access with a real API call before any login flow: `gws auth login` replaces the whole scope grant, so a narrower re-login breaks other jobs.
- In scripts, call the native `C:/Users/<USER>/AppData/Roaming/npm/node_modules/@googleworkspace/cli/bin/gws.exe` with an argument list, never `gws`/`gws.cmd` (`shutil.which` finds the shim, which breaks quoted queries and `--json`). Other syntax, accounts and Windows quirks: `~/wiki/wiki/gws-cli.md`.

## Browser Use
- My daily browser is Helium (Chromium-based; Chrome stays installed but may be closed). Use Claude in Chrome (`mcp__claude-in-chrome__*`) first for interactive tasks in my logged-in Helium; if Chrome is also connected, `select_browser` Helium's deviceId `7fca79aa-4f01-4e87-9ff2-6ecca6621b95`. It works in its own tab group. Use browse for scripted or repeatable Playwright work, and when Claude in Chrome fails after 2-3 attempts, say why.
- Everything browser-side that Claude in Chrome does not cover goes through `browse` (anomalyco), the only other browser tool here: scripted logged-in tabs, localhost, scraping, screenshots and downloads. Load the browse skill first. Helium is my real profile and I use it at the same time: it is paired as browser id `helium`, so open your tab there with MCP `tabs { action: "new", browser: "helium", url }` (CLI: `browse tabs --action new --browser helium --url <url>`) and pass the returned `tab` to `execute` (a bare `page.goto` lands on whichever browser connected first), work only in tabs you opened or I lent you with the toolbar button, and close yours when done (`tabs { action: "close", tab }`, not `page.close()`, which fails).
- Local pages and artifacts: serve with `lavish-axi <file>` and open that URL through browse. browse refuses `file://`, and `Start-Process` or `explorer.exe` often miss Helium.
- Downloads: prefer routes that need no browser (`gws` for Google files, `curl -L -o <path> <url>` for direct links); when a page must be clicked, drive it with browse and save the bytes through the page (`files.write`), because Playwright downloads do not work through extension-backed tabs.
- For Google files, add `authuser=<EMAIL>` (the work account is not the default).

## Desktop Apps
- Use `agent-desktop` to see and operate native desktop apps through the OS accessibility tree. Before the first use in a session, run `agent-desktop skills get desktop` and `agent-desktop skills get platform`, and follow them.
- Stay headless (the default): never pass `--headed` unless I allow physical input for that task, because it moves my cursor and takes focus while I am using the machine.
- Headless still is not focus-safe on Windows: UI Automation focus calls can raise the target window and take keyboard focus. While I am using the machine, prefer an API route (xlwings, officecli, gws) and tell me before driving another app.
- For live Excel, prefer xlwings. For PowerPoint, prefer officecli on the closed file, then the PowerPoint MCP for an open deck (see MCP Servers). Use agent-desktop for apps without an API.
- UWP apps hosted by ApplicationFrameHost (Calculator) expose only their title bar; report that instead of retrying.
- In PowerShell, quote every ref (`'@s8f3k2p9:e1'`).

## MCP Servers
- officecli and powerpoint are off by default (per project, via `/mcp`). Use the CLI first; fall back to the MCP only when the CLI can't do the task, and then ask me to enable it with `/mcp` rather than editing config. NotebookLM is CLI only.
- officecli: `officecli` (load the officecli skill). NotebookLM: `nlm` (`nlm --ai` prints agent docs). Live PowerPoint has no CLI: use officecli on the closed file, else the PowerPoint MCP.

## Personal Wiki
- `~/wiki` (private) holds durable context about me, my projects and past decisions, gathered from every agent. When a task needs that background, read `~/wiki/index.md`, then the pages it points to.
- Save durable facts to your own memory store if you have one (a daily sync folds it into the wiki); otherwise write them into the wiki following `~/wiki/AGENTS.md` (Ingest).
- Log what happened (a finished task worth real effort, a decision, something learned about me) as one line: `python -X utf8 ~/wiki/scripts/note.py --tool <name> "..."`; it is the live timeline every harness shares. Search everything word for word with `~/wiki/scripts/recall.py <regex>`. Subagents and swarm lanes don't log.

## Allotrope Decks
- Only for Allotrope work outputs; personal, game and other non-work decks never use this template or branding. "Allotrope format" means the real house template, not the apdeck navy/Calibri spec: copy `~/Downloads/<HOUSE_DECK_TEMPLATE>` (Cabin, teal banner, solar/wind cover), keep its cover, clone its banner, draw native shapes. Pattern: `<HOUSE_DECK_EXAMPLE>`.
