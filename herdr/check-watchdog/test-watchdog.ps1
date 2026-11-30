# Tests watchdog.ps1 against a real dummy process whose command line contains " check ".
# Uses -ProcessName cmd.exe and -OnlyPid so no other process can be touched.
$wd = Join-Path $PSScriptRoot 'watchdog.ps1'
$fail = 0
function New-Dummy { Start-Process cmd.exe -ArgumentList '/c', 'ping -n 120 127.0.0.1 >nul & rem check dummy-mod' -WindowStyle Hidden -PassThru }
function Test-Case($name, $dummy, $wdArgs, $expectLog, $expectAlive) {
  $log = Join-Path $env:TEMP ("herdr-wd-" + [guid]::NewGuid() + ".log")
  & powershell -NoProfile -ExecutionPolicy Bypass -File $wd -ProcessName cmd.exe -OnlyPid $dummy.Id -LogFile $log @wdArgs
  Start-Sleep -Milliseconds 500
  $text = if (Test-Path $log) { Get-Content $log -Raw } else { '' }
  $alive = [bool](Get-Process -Id $dummy.Id -ErrorAction SilentlyContinue)
  $ok = ($(if ($expectLog) { $text -match $expectLog } else { -not $text })) -and ($alive -eq $expectAlive)
  if (-not $ok) { $script:fail++ }
  "{0}  {1}  | alive={2} log: {3}" -f ($(if ($ok) {'PASS'} else {'FAIL'})), $name, $alive, $text.Trim()
  Remove-Item $log -ErrorAction SilentlyContinue
}
$d = New-Dummy; Start-Sleep 1
Test-Case 'young check -> leave'        $d @('-MaxAgeMinutes', '60')           $null                         $true
Test-Case 'old check, dry run -> log'   $d @('-MaxAgeMinutes', '0', '-DryRun') "DRYRUN would kill pid=$($d.Id)" $true
Test-Case 'old check -> killed'         $d @('-MaxAgeMinutes', '0')            "killed rc=0 pid=$($d.Id)"   $false
Stop-Process -Id $d.Id -Force -ErrorAction SilentlyContinue
$n = Start-Process cmd.exe -ArgumentList '/c', 'ping -n 120 127.0.0.1 >nul' -WindowStyle Hidden -PassThru; Start-Sleep 1
Test-Case 'not a check -> leave'        $n @('-MaxAgeMinutes', '0')            $null                         $true
Stop-Process -Id $n.Id -Force -ErrorAction SilentlyContinue
"failures: $fail"
exit $fail
