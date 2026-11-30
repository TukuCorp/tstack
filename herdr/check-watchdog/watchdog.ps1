# Kills `herdr-app check` processes that have run longer than -MaxAgeMinutes.
# A healthy check finishes in ~2 s; on 2026-11-27 two orphaned checks spun one core each for 66 hours
# (see README.md). Stop-Process/taskkill could not end them, so this uses CIM Terminate.
param(
  [int]$MaxAgeMinutes = 10,
  [string]$ProcessName = 'herdr-app.exe',
  [int]$OnlyPid = 0,           # tests: act on this PID only
  [string]$LogFile = "$PSScriptRoot\logs\watchdog.log",  # logs/ is skipped by tstack sync.py
  [switch]$DryRun
)
$now = Get-Date
$procs = Get-CimInstance Win32_Process -Filter "Name='$ProcessName'" |
  Where-Object { ($_.CommandLine + ' ') -match '\scheck\s' -and ($OnlyPid -eq 0 -or $_.ProcessId -eq $OnlyPid) }
foreach ($p in $procs) {
  $age = ($now - $p.CreationDate).TotalMinutes
  if ($age -lt $MaxAgeMinutes) { continue }
  $cpu = (Get-Process -Id $p.ProcessId -ErrorAction SilentlyContinue).CPU
  $what = "pid=$($p.ProcessId) age={0:N0}m cpu={1:N0}s cmd=$($p.CommandLine)" -f $age, $cpu
  if ($DryRun) { $line = "DRYRUN would kill $what" }
  else {
    $rc = (Invoke-CimMethod -InputObject $p -MethodName Terminate).ReturnValue
    $line = "killed rc=$rc $what"
  }
  New-Item -ItemType Directory -Force (Split-Path $LogFile) | Out-Null
  Add-Content -Path $LogFile -Value ("{0:s} {1}" -f $now, $line)
}
