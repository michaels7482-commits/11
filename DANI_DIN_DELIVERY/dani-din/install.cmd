@echo off
setlocal
cd /d "%~dp0"
set "DANI_INSTALL_DEFAULT="
if "%~1"=="" set "DANI_INSTALL_DEFAULT=--allow-network"
if "%~1"=="" echo Installing free Python dependencies from the package index. No model, subscription or payment is installed.
where py >nul 2>nul
if errorlevel 1 goto try_python
py -3 scripts\bootstrap.py %DANI_INSTALL_DEFAULT% %*
exit /b %errorlevel%
:try_python
where python >nul 2>nul
if errorlevel 1 goto missing_python
python scripts\bootstrap.py %DANI_INSTALL_DEFAULT% %*
exit /b %errorlevel%
:missing_python
echo Python 3.12+ is required. Install Python and rerun this command.
exit /b 1
