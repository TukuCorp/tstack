# Registers Herdr_Check_Watchdog: runs watchdog.ps1 hidden every 10 min and 5 min after logon.
# Idempotent: replaces an existing task of the same name.
$script = Join-Path $PSScriptRoot 'watchdog.ps1'
$a = New-ScheduledTaskAction -Execute 'conhost.exe' -Argument "--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$script`""
$every = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 10)
$logon = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME; $logon.Delay = 'PT5M'
$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
$p = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
$task = Register-ScheduledTask -TaskName Herdr_Check_Watchdog -Action $a -Trigger @($every, $logon) -Settings $s -Principal $p -Force `
    -Description "Kills herdr-app check processes older than 10 min (runaway checks, 2026-11-27). Script: $script"
# -Once triggers can get a finite repetition duration; clear it so the repeat runs forever.
$task.Triggers[0].Repetition.Duration = ''
$task | Set-ScheduledTask | Out-Null
