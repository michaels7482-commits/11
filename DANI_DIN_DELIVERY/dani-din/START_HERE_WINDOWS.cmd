@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0SETUP_WINDOWS.ps1" %*
set "DANI_RESULT=%ERRORLEVEL%"
if not "%DANI_RESULT%"=="0" pause
exit /b %DANI_RESULT%
