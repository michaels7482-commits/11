@echo off
setlocal
cd /d "%~dp0"

net session >nul 2>&1
if not "%ERRORLEVEL%"=="0" (
  powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b 0
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\ensure_sos_windows_control_plane.ps1" -InstallTask
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" exit /b %RC%

start "" powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "%~dp0tools\ensure_sos_windows_control_plane.ps1" -WatchSeconds -1
exit /b 0
