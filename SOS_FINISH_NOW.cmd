@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SOS RAMZOR - FINISH NOW
color 0A

echo =================================================
echo SOS RAMZOR - FINISH NOW
echo Exact frozen RC ^> local P4 ^> APK + AAB + evidence
echo =================================================
echo.

echo [1/2] Starting trusted Windows runner when available...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\start_sos_ci.ps1"
set "RUNNER_RC=%ERRORLEVEL%"
if not "%RUNNER_RC%"=="0" (
  echo Runner path is unavailable. Continuing directly with local P4 build.
) else (
  echo Runner is online or starting. Direct local build will run as well.
)

echo.
echo [2/2] Running canonical exact-RC local P4 build...
call "%~dp0SOS_BUILD_LOCAL_WINDOWS.cmd"
set "BUILD_RC=%ERRORLEVEL%"

if not "%BUILD_RC%"=="0" (
  echo.
  echo SOS FINISH NOW STOPPED - NO PASS WAS CLAIMED.
  echo Failure evidence, when produced, is under:
  echo %%USERPROFILE%%\LO_MEHAKIM_SOS_OUTPUT\[exact-sha]
  exit /b %BUILD_RC%
)

echo.
echo =================================================
echo SOS P4 PASS - APK + AAB + evidence are ready
echo =================================================
if exist "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT" start "" explorer.exe "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT"
exit /b 0
