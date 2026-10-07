@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto launch
call install.cmd --allow-network
if errorlevel 1 goto not_installed
:launch
".venv\Scripts\python.exe" scripts\desktop_launcher.py %*
exit /b %errorlevel%
:not_installed
echo Run: install.cmd --allow-network
echo Or: install.cmd --wheelhouse C:\path\to\wheels
exit /b 1
