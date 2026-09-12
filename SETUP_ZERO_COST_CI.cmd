@echo off
setlocal
cd /d "%~dp0"

echo SOS - Zero-Cost CI Setup
echo =========================
echo.
echo This prepares Git, Node, Python, Java 17, Gradle 8.13,
echo Android SDK/API 35 emulator, local QA, and a private self-hosted runner.
echo No paid CI service is used.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "tools\setup_zero_cost_ci.ps1"
set CODE=%ERRORLEVEL%

echo.
if "%CODE%"=="0" (
  echo SETUP COMPLETED.
) else (
  echo SETUP STOPPED OR FAILED. No paid fallback was used.
)
exit /b %CODE%
