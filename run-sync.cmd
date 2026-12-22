@echo off
cd /d "%~dp0"
echo ==== %date% %time% >> .private\sync.log
"C:\Users\tukum\AppData\Local\Programs\Python\Python314\python.exe" sync.py --push >> .private\sync.log 2>&1
if errorlevel 1 (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%USERPROFILE%\wiki\scripts\notify.ps1" "tstack-sync failed: see Downloads\tstack\.private\sync.log"
  exit /b 1
)
