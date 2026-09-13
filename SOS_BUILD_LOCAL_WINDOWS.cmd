@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\local_p4_windows.ps1"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo SOS LOCAL P4 FAILED. See the error above; no PASS was claimed.
  exit /b %RC%
)
echo.
echo SOS LOCAL P4 PASS. APK/AAB and evidence are under %%USERPROFILE%%\LO_MEHAKIM_SOS_OUTPUT\[exact-sha]
exit /b 0
