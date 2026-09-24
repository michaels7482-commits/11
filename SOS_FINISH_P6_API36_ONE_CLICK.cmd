@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\finish_p6_then_api36_windows.ps1"
set RC=%ERRORLEVEL%
echo.
if "%RC%"=="0" (
  echo SOS continuation completed through API36 runtime.
) else (
  echo SOS continuation stopped safely. No retry or substitute artifact was launched automatically.
)
exit /b %RC%
