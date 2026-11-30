# Notes on this setup

## Running `herdr-app check`

Give every `herdr-app check` a time limit (60 seconds is plenty; a healthy check takes about 2 s), and kill it if it overruns. Never leave one running in the background.

On 2026-11-27, two checks started while staging the omarchy layout never exited. They kept a CPU core busy each for 66 hours until 2026-11-30. `Stop-Process` and `taskkill` could not end them; CIM Terminate could:

```powershell
Get-CimInstance Win32_Process -Filter "ProcessId=<pid>" | Invoke-CimMethod -MethodName Terminate
```

The scheduled task `Herdr_Check_Watchdog` (`%LOCALAPPDATA%\herdr-watchdog`) kills checks older than 10 minutes as a backstop.

## Layouts

A layout must only name mods that exist in `mods/`. If you remove a mod set, repoint any layout that used it first; otherwise its blocks render empty.
