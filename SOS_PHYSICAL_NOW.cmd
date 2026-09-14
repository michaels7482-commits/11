@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SOS RAMZOR - PHYSICAL PRECHECK
color 0A

echo =================================================
echo SOS RAMZOR - PHYSICAL ANDROID PRECHECK
echo Verified P4 APK ^> authorized ADB device ^> evidence
echo No SMS is sent by this launcher.
echo =================================================
echo.

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\physical_device_preflight.ps1"
set "PHYSICAL_RC=%ERRORLEVEL%"

if "%PHYSICAL_RC%"=="0" (
  echo.
  echo PHYSICAL BASELINE PASS - install/launch/device evidence captured.
  echo SMS/carrier acceptance is still pending and was NOT claimed.
  if exist "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT" start "" explorer.exe "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT"
  exit /b 0
)

if "%PHYSICAL_RC%"=="3" (
  echo.
  echo PHYSICAL DEVICE PENDING - P4 remains valid; no physical PASS was claimed.
  exit /b 3
)

echo.
echo PHYSICAL PRECHECK FAILED CLOSED - see evidence under LO_MEHAKIM_SOS_OUTPUT.
exit /b %PHYSICAL_RC%
