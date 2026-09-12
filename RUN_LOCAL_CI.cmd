@echo off
setlocal
cd /d "%~dp0"

echo SOS - Local Zero-Cost CI
echo =========================
echo.
echo 1. Build APK only
echo 2. Product QA + lint
echo 3. Android emulator smoke
echo 4. Full local verification
echo.
set /p choice=Choose 1-4: 

if "%choice%"=="1" set MODE=build
if "%choice%"=="2" set MODE=qa
if "%choice%"=="3" set MODE=emulator
if "%choice%"=="4" set MODE=all

if not defined MODE (
  echo Invalid choice.
  exit /b 2
)

powershell -NoProfile -ExecutionPolicy Bypass -File "tools\local_ci.ps1" -Mode %MODE%
set CODE=%ERRORLEVEL%

echo.
if "%CODE%"=="0" (
  echo PASS - SOS local CI completed without GitHub-hosted minutes.
) else (
  echo FAIL - See the error above and artifacts\local-ci for evidence.
)
exit /b %CODE%
