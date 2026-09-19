@echo off
setlocal
cd /d "%~dp0"
title SOS RAMZOR - P5 CODESPACES EXACT APK
echo =================================================
echo SOS P5 - CODESPACES - SAME CANONICAL APK
echo ZERO-COST GUARD / NO REBUILD / NO RESIGN
echo =================================================
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\start_p5_codespace.ps1"
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
  echo Codespace created. P5 runs automatically inside the P5 devcontainer.
  echo PASS is valid only after immutable evidence is published.
) else (
  echo Codespaces route stopped safely. No paid fallback was enabled.
)
exit /b %RC%
