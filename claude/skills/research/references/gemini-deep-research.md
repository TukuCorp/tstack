# Deep research route: Gemini and NotebookLM

1. Write the research prompt to `research/sources/<date>_<slug>.gemini-dr.prompt.md`: the question, what to cover for each option or finding, the date, "prefer primary sources, cite every claim, say not found where evidence is missing", and the output wanted (for example a comparison table). Leave out client names and confidential details unless the user put them in the topic.
2. Start every run on that file: launch the Gemini lane and the source lanes ([source-lanes.md](source-lanes.md)), then start the NotebookLM command in the background. If one can't start (no Herdr terminal, browser not connected, signed out), start the others anyway.
3. Tell the user what is running and stop; don't poll. Write the brief when every run has ended. The source lanes' 10-minute stop rule never applies to the Gemini lane.

# Run 1: Gemini Deep Research

One necro lane (OpenCode on `opencode-go/deepseek-v4.1-flash`) drives gemini.google.com with browse. Tested 2026-12-15: about 40 minutes from launch to saved report, 196 sources used, almost no lead quota.

## Preconditions

- `HC_TERMINAL_ID` is set and the necro skill's preconditions pass.
- `browse status` shows the user's daily browser connected.
- The user's global rules name the work Google account; `~/wiki` names the personal one. Write them into the run's brief only, never into a skill file.

## Run it

1. Write the brief below to `research/sources/<date>_<slug>.gemini-dr.brief.md` with every `<...>` filled in and absolute paths.
2. Launch one lane named `gemdr` as the necro skill describes: `launch_opencode.py`, `--goal` prompt, stall watcher at 80 minutes.
3. When the report-back arrives, run the done-check, then end the lane as necro describes. Judge by the files, not the sender: if OpenCode's shared service restarts, it can adopt the lane, and the message then comes from another terminal.

## Done-check

- The saved file is the finished report, not the research plan or a chat reply, and answers the prompt.
- It ends with a numbered source list, and the highest `[N]` in the text is not above the last source number.
- The run log quotes the account label, the Neon High picker label and the Deep research chip. A personal account label passes only if the log also quotes the work account's limit message.

If the report came from the personal account, say so to the user. If the done-check fails, send the lane one fix round. The finished chat stays at its URL, so extraction can be repeated without a new run.

## Lane brief

```markdown
# Lane gemdr: one Gemini Deep Research run
Caller: <lead's hc address>

Goal: run ONE Deep Research report on gemini.google.com and save the finished report with its sources.

Rules
- Write only <report path>, <run log path> and scratch files in <scratch folder>.
- Work only in the tab you open. Don't open or read other chats.
- Submit the prompt once. Runs are limited: recover in the same chat, never start a second run. The only exception is the backup account below.
- Backup account: <personal account>. Use it only when Gemini says the work account has reached its Deep research limit. Quote that message in the run log, then do steps 1-5 once more in the same tab with `page.goto("https://gemini.google.com/app?authuser=<personal account>")`; step 1 must then show the personal account.
- If the handoff is cancelled or times out, Deep research is missing, or both accounts are out of quota, close the tab and report BLOCKED. Don't retry.
- Never retype or summarize the report. It leaves the page by script.
- Never kill processes: the browse relay and OpenCode service are shared with the user's other agents. Keep each shell call under 2 minutes, with no polling loops inside one call.

Steps
1. `browse tabs --action new --browser <browser id> --keepOpen --keepVisible --url "https://gemini.google.com/app?authuser=<work account>"`. It prints the new tab's number: note it in the run log and use it as <tab> below, with `browse execute --tab <tab> --file <step.js>` for each step. Read `a[aria-label^="Google Account"]`: it must show the work account. If it shows another account, is signed out or asks for 2FA, call handoff() and wait for the user.
2. Click `button[aria-label^="Open mode picker"]` (if `click()` leaves it closed, use `page.mouse.click` at its centre; the same goes for the other menus), then the menuitemradio with "Neon" in its name ("Deeper analysis — Neon" on 2027-01-02, "4 Neon" before). Open the picker again, click "Thinking level", then "High". The picker label must read "Neon High".
3. Click `button[aria-label="Upload & tools"]` ("Upload and tools" on the personal account). Focus the menuitem "More tools" and press ArrowRight (click and hover don't open it). Press ArrowDown until the item with `.cdk-focused` is "Deep research" (either capitalization), then Enter (a mouse click doesn't switch it on). `button[aria-label="Deselect Deep research" i]` must now exist and the picker must still read "Neon High".
4. Fill `[aria-label="Enter a prompt for Gemini"]` with the whole text of <prompt path> using locator.fill() (typing cuts it off). Check the box holds the full text, then click `button[aria-label="Send message"]`. Note the chat URL once it changes to /app/<id>.
5. If Gemini answers that it is at full capacity, press "Redo" on that answer, about 30 seconds apart and at most 5 times; this is the same run, not a second one. Wait for the plan card and click "Start research" once. If the button is already disabled, the research has started. The plan is not the report.
6. Wait: one execute call per check, starting with `await page.waitForTimeout(45000)`, with `--timeoutMs 90000`. It is finished when `button[aria-label="Stop response"]` is gone and `deep-research-immersive-panel #extended-response-markdown-content` has text. If the progress text is the same for 5 checks, reload the chat URL once. Stop after 70 minutes.
7. `browse execute --tab <tab> --file <skill folder>/scripts/gemini_report.js`, then copy the file at the returned path to <report path>. If the page has changed and the script fails, fix a copy in <scratch folder> and say so in the log.
8. Check the part of the file above "## Sources used in the report" against the page: same headings, same last paragraph. The sources below it must be numbered.
9. Write <run log path>: PASS, ISSUES or BLOCKED; chat URL; the account, picker and Deep research labels as read; any limit message, word for word; word and source counts; anything that differed from these steps. Close the tab.

Last action, even on failure: hc send <lead's hc address> 'gemdr finished: <PASS|ISSUES|BLOCKED> <run log path>'
```

If the lane reports that a control changed, update the steps above after the run.

# Run 2: NotebookLM deep research

`scripts/nlm_report.py` starts one deep run in a new notebook, waits, and saves the report with its `[cite: N]` markers and numbered source list. Don't use `nlm research status` for the report: it prints the text without the markers. Tested 2026-12-15: about 5 minutes, 48 sources found, 29 cited.

It needs no Herdr terminal and no browser. Run it as a background command:

```bash
python -X utf8 <skill folder>/scripts/nlm_report.py --profile work2 --title "<topic>" --prompt <prompt path> --out research/sources/<date>_<slug>.nlm-dr.md
```

- `work2` is the `nlm` profile for the work account. This run doesn't use the personal account.
- `SAVED` (exit 0) means the report is complete and every citation has a numbered source with a URL. Still check that it answers the prompt.
- `FAILED signed out` (exit 2): ask the user to run `nlm login --profile work2`, and carry on with Gemini meanwhile.
- Any other failure after it printed `notebook=<id>`: fetch that run again with `--notebook <id>` instead of `--prompt`; it waits if the run is still going. Never start a second run for the same prompt.
- It can credit one project's facts to another. On 2026-12-15 it gave an NVIDIA project's API endpoints as Google's. Check names, endpoints, commands and prices first.
- `nlm` uses undocumented Google APIs, so an update can break it. The notebook stays in the user's account; don't delete it.
