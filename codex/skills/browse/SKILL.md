---
name: browse
description: Drive the user's own logged-in browser (Helium, Chromium-based) with scripted Playwright through the browse extension and local relay (anomalyco/browse). Use for logged-in tabs, localhost pages, scraping, screenshots, downloads, human handoff for login/2FA/CAPTCHA/payment, network capture and recording. Inside Claude Code, prefer Claude in Chrome for interactive work and use browse for scripted or repeatable runs, or when Claude in Chrome fails. This is the only browser tool on this machine (agent-browser was uninstalled 2026-12-04).
---

# browse

The `browse` MCP server (and the `browse` CLI, same tools) runs deterministic
Playwright-style JavaScript in the user's real browser. The developer's skill ships
inside the MCP server since 0.3 (`browse skill` is gone): clients get it as the
server `instructions`, or as `skill://browse/SKILL.md` when they support MCP skills
(source: `rust/crates/browse-relay/src/instructions*.md` in anomalyco/browse). Follow
it; this file adds only what is specific to this machine, so there is nothing to port
after an update. Its core rules, for harnesses or CLI runs that don't show them:

- Loop: inspect (`snapshot()`), act (prefer `ref("e12")`, then role/label locators,
  then CSS), verify with a fresh read. A click that returned is not proof.
- Login, 2FA, passkey, payment: `handoff("what to do")` and wait. Try a captcha
  first, hand it off if it doesn't clear; never retry-loop a blocked site.
- Close the tabs you opened when done. No browser connected: report `status`
  `nextStep` to the user and wait.

## Targeting Helium

- Helium is the daily browser, paired as browser id **`helium`** (its browse
  Options set "Name for agents" = Helium). Chrome is paired too and may be open.
  Without a `browser`, a new tab lands on whichever browser connected first.
- MCP: `tabs { action: "new", browser: "helium", url, id? }` returns a `tab`;
  pass it as `tab` to every `execute`. Close it when done with
  `tabs { action: "close", tab }`, in its own call after `execute` returns: `page.close()`
  inside `execute` errors, leaves the tab open and loses the script's return value.
- CLI: `browse tabs --action new --browser helium --url <url>` prints the tab id;
  then `browse execute --tab <id> --file step.js`. From PowerShell always use
  `--file` (it mangles quotes in native-exe arguments).
- Tabs are the handle, and `state` rides with the tab. There are no session commands
  (`session_new`, `browse session` and `execute --rm` do not exist).
- Work only in tabs you opened or the user lent with the toolbar button.

## Local install

- CLI/relay 0.5.1: native `~/.local/bin/browse.exe` (installed by `browse install`,
  not npm; `autoUpdate=notify`, so run `browse update` only when the user agrees).
  Relay `http://127.0.0.1:19988`; data in `~/.config/browse`, `~/.local/share/browse`,
  logs in `~/.local/state/browse/logs/relay.log`.
- MCP `browse` is wired into Claude Code, Codex, Opencode, agy and Hermes.
  Opencode needs a flat `mcp.browse` entry; fix by hand if a re-install writes `mcp.servers`.
- Extension id `mfnicocicmmlkpjnaffgihfjhdgjkdjg`. Chrome has the Web Store build
  (auto-updates). **Helium runs an unpacked copy in `%LOCALAPPDATA%\imput\browse-ext`
  that never auto-updates.** After any browse CLI update, copy the newest
  `%LOCALAPPDATA%\Google\Chrome\User Data\Default\Extensions\mfnicocicmmlkpjnaffgihfjhdgjkdjg\<ver>`
  over it (skip `_metadata`), have the user reload it on `chrome://extensions` in Helium,
  then pair if needed.
- Pairing: `browse pair` prints a code; the user enters it in Helium's browse
  Options → Pair with a code. `browse pair --list` shows paired browsers. Browser ids
  come from the extension's "Name for agents"; editing `browsers.json` does not stick.
- Execute has no `fs`/`require`: `files.write/read/path` reach only the temp dir and
  `OPENCODE_BROWSER_FILE_ROOTS` (`;`-separated, read when the relay starts).
- Screenshots and layout checks: `skills/verify/scripts/shot.py` and the `/design`
  gates drive browse (`browse.emulate`, one tab per preset, closed after).
- Local files: serve with `lavish-axi <file>` and open the HTTP URL; browse refuses `file://`.

## Troubleshooting

Call `status` (MCP) or `browse status` and follow `nextStep`:

- `unpaired` / "in a browser, but not paired": the extension is stale or lost its
  pairing. Check its version against the CLI (`status` → `extension.version`);
  for Helium, refresh the unpacked copy as above, then `browse pair`.
- `paired-offline`: the paired browser is closed; ask the user to open it.
- "No connected browser is called X": run `status` for the current ids.
- Protocol mismatch: update the older side (CLI with `browse update`, Helium as above).
