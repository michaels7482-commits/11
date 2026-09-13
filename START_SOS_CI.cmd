@echo off
setlocal
cd /d "%~dp0"
title SOS CI - START RUNNER
color 0A
powershell -NoProfile -ExecutionPolicy Bypass -File "tools\start_sos_ci.ps1"
set CODE=%ERRORLEVEL%
echo.
if "%CODE%"=="0" (
  echo SOS CI STARTED SUCCESSFULLY.
  echo The queued exact-RC build can proceed automatically.
  timeout /t 5 >nul
) else (
  echo SOS CI START FAILED. Exit code: %CODE%
  echo No SOS runtime files were changed.
  pause
)
exit /b %CODE%
