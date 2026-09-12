@echo off
setlocal
cd /d "%~dp0"

echo SOS - Zero-Cost CI Setup
echo ========================
echo.
echo This prepares real local Build+QA and a private GitHub self-hosted runner.
echo No paid CI provider is used.
echo GitHub-hosted minutes used by the self-hosted path: 0.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\setup-zero-cost-ci.ps1"
set CODE=%ERRORLEVEL%

echo.
if "%CODE%"=="0" (
  echo SOS ZERO-COST SETUP COMPLETED.
) else (
  echo SOS ZERO-COST SETUP STOPPED OR FAILED.
)
exit /b %CODE%
