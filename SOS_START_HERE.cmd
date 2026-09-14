@echo off
setlocal EnableExtensions
title SOS RAMZOR - START HERE
color 0A

set "REPO=%USERPROFILE%\SOS_Ramzor_Build"
set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "BRANCH=candidate/sos-integrated-2026-09-12"

echo =================================================
echo SOS RAMZOR - START HERE
echo Private repo ^> fresh candidate ^> exact frozen RC
echo =================================================
echo.

where git >nul 2>nul
if errorlevel 1 (
  echo Git for Windows was not found.
  echo No paid or public fallback was used.
  pause
  exit /b 10
)

if not exist "%REPO%\.git" (
  echo [1/3] Cloning the private SOS repository...
  if exist "%REPO%" rmdir /s /q "%REPO%"
  git clone --branch "%BRANCH%" --single-branch "%REMOTE%" "%REPO%"
  if errorlevel 1 (
    echo.
    echo Private repository clone failed.
    echo If Windows shows a GitHub sign-in window, complete that one-time sign-in and run this file again.
    pause
    exit /b 11
  )
) else (
  echo [1/3] Existing private SOS repository found.
)

echo [2/3] Refreshing canonical candidate...
git -C "%REPO%" remote set-url origin "%REMOTE%"
git -C "%REPO%" fetch --prune origin "%BRANCH%"
if errorlevel 1 (
  echo Fresh candidate fetch failed. No stale build will be claimed.
  pause
  exit /b 12
)
git -C "%REPO%" checkout -B "%BRANCH%" "origin/%BRANCH%"
if errorlevel 1 exit /b 13
git -C "%REPO%" reset --hard "origin/%BRANCH%"
if errorlevel 1 exit /b 14
git -C "%REPO%" clean -ffd
if errorlevel 1 exit /b 15

echo [3/3] Running canonical finish path...
call "%REPO%\SOS_FINISH_NOW.cmd"
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
  echo.
  echo SOS execution stopped without a false PASS.
  echo Evidence, when produced, is under:
  echo %USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT
  pause
  exit /b %RC%
)

echo.
echo =================================================
echo SOS P4 PASS
echo =================================================
if exist "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT" start "" explorer.exe "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT"
exit /b 0
