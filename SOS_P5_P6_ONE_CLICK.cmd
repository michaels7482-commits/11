@echo off
setlocal
cd /d "%~dp0"
title SOS RAMZOR - P5 TO P6 ONE CLICK
echo =================================================
echo SOS RAMZOR - P5 SAME APK ^> P6 SAME APK
echo =================================================
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\run_p5_p6_one_click.ps1"
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
  echo SOS chain completed as far as the currently connected hardware allows.
) else (
  echo SOS chain stopped fail-closed with code %RC%.
)
exit /b %RC%
