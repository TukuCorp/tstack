# Herdr check watchdog

Scheduled task `Herdr_Check_Watchdog` runs `watchdog.ps1` every 10 minutes, and again 5 minutes after logon. It kills any `herdr-app.exe check …` process older than 10 minutes and logs each kill to `logs/watchdog.log` in this folder.

## Incident, 2026-11-27 to 2026-11-30

- **Symptom:** the laptop felt slow. CPU sat at 100%, and on battery the processor was throttled to 69% of its base clock.
- **Cause:** two `herdr-app check <mods/omarchy-…>` processes. Herdr's built-in agent started them on 2026-11-27 at 13:41 while it staged the omarchy layout. It then deleted the staged files and moved on. Neither check ever exited. Each kept one thread busy and used about 237,000 CPU-seconds (66 hours).
- **Killing them:** `Stop-Process` returned no error but did nothing. `taskkill /F` said "no running instance" even though the CPU counters were still rising. Only `Invoke-CimMethod … Terminate` worked.
- **Reproduction:** none. Checks on the reinstalled mods, on a missing folder, on a folder deleted mid-check, and with the parent shell killed all exit in about 2 s. The trigger was transient, so a time limit is the guard rather than a code fix.
- **Cleanup:** omarchy was removed (layout, 22 mods, wallpapers). The `tui` layout now uses the stock `changes` and `files` mods instead of the omarchy versions. tstack's `tests/test_herdr_layouts.py` fails if a mirrored layout uses a mod that tstack doesn't carry and herdr doesn't ship.

## Rules that came out of it

- Run `herdr-app check` with a time limit, and kill it if it overruns. A healthy check takes seconds. The agent note in `~/.config/herdr-app/AGENTS.local.md` says this too.
- When the machine is slow, first look for processes whose command line contains `herdr-app.exe check`.
- To end a stuck process, use CIM Terminate: `Get-CimInstance Win32_Process -Filter "ProcessId=<pid>" | Invoke-CimMethod -MethodName Terminate`.

## Files

| File | Purpose |
|---|---|
| `watchdog.ps1` | The sweep. Parameters: `-MaxAgeMinutes` (default 10), `-DryRun`, plus `-ProcessName`, `-OnlyPid` and `-LogFile` for tests |
| `register-task.ps1` | Registers the scheduled task; safe to run again (`bootstrap.ps1` runs it when the task is missing) |
| `test-watchdog.ps1` | Runs the sweep against a dummy `cmd.exe … check` process in 4 cases; exits with the number of failures |
