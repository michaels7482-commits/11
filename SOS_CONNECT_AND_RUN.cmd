@echo off
setlocal EnableExtensions
title SOS CONNECT + RUNNER

net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

set "RUNNERDIR=%USERPROFILE%\sos-ci-runner"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$dir=[IO.Path]::GetFullPath('%RUNNERDIR%');" ^
  "$svcs=Get-CimInstance Win32_Service -ErrorAction SilentlyContinue ^| ? { $_.Name -like 'actions.runner.*' -and $_.PathName -and $_.PathName.IndexOf($dir,[StringComparison]::OrdinalIgnoreCase) -ge 0 };" ^
  "if($svcs){ foreach($s in $svcs){ try{Set-Service -Name $s.Name -StartupType Automatic -ErrorAction Stop}catch{}; try{Start-Service -Name $s.Name -ErrorAction SilentlyContinue}catch{} } }" ^
  "elseif(Test-Path (Join-Path $dir 'run.cmd')){ Start-Process -FilePath (Join-Path $dir 'run.cmd') -WorkingDirectory $dir -WindowStyle Minimized }"

where npx >nul 2>&1
if %errorlevel% neq 0 goto :STATUS

start "REMOTE DESKTOP COMMANDER - KEEP OPEN" powershell -NoExit -NoProfile -ExecutionPolicy Bypass -Command "npx @wonderwhy-er/desktop-commander@latest remote"

:STATUS
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-Service -Name 'actions.runner.*' -ErrorAction SilentlyContinue ^| Select-Object Name,Status,StartType ^| Format-Table -AutoSize"
echo.
echo SOS connection bootstrap launched.
echo Keep the Remote Desktop Commander window open and approve pairing once if prompted.
pause
