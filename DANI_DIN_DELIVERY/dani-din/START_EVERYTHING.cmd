@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0connection\INSTALL_AND_CONNECT.ps1"
set "DANI_RESULT=%ERRORLEVEL%"
if not "%DANI_RESULT%"=="0" pause
exit /b %DANI_RESULT%
