@echo off
setlocal
set "TOOL=%~dp0tools\finish_p6_then_api36_windows.ps1"
if not exist "%TOOL%" set "TOOL=%LOCALAPPDATA%\RamzorSOS\ControlCurrent\tools\finish_p6_then_api36_windows.ps1"
if not exist "%TOOL%" (
  echo SOS continuation tool is missing.
  exit /b 90
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%TOOL%"
set RC=%ERRORLEVEL%
echo.
if "%RC%"=="0" (
  echo SOS continuation completed through API36 runtime.
) else (
  echo SOS continuation stopped safely. No retry or substitute artifact was launched automatically.
)
exit /b %RC%
