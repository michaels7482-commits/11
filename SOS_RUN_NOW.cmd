@echo off
setlocal EnableExtensions
title SOS RAMZOR - RUN NOW
color 0A

set "REPO=%USERPROFILE%\SOS_Ramzor_Build"
set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "BRANCH=candidate/sos-integrated-2026-09-12"

echo =================================================
echo SOS RAMZOR - RUN NOW
echo Stable bootstrap: always refreshes the canonical controller first
echo =================================================
echo.

where git >nul 2>nul
if errorlevel 1 (
  where winget >nul 2>nul
  if errorlevel 1 (
    echo Git is missing and winget/App Installer is unavailable.
    pause
    exit /b 10
  )
  echo Installing Git for Windows...
  winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
  if errorlevel 1 exit /b 10
  set "PATH=%ProgramFiles%\Git\cmd;%ProgramFiles%\Git\bin;%PATH%"
)

if not exist "%REPO%\.git" (
  if exist "%REPO%" rmdir /s /q "%REPO%"
  git clone --branch "%BRANCH%" --single-branch "%REMOTE%" "%REPO%"
  if errorlevel 1 (
    echo Private repository clone failed. Complete any GitHub sign-in window if shown, then run this same file again.
    pause
    exit /b 11
  )
) else (
  git -C "%REPO%" remote set-url origin "%REMOTE%"
  git -C "%REPO%" fetch --prune origin "%BRANCH%"
  if errorlevel 1 exit /b 12
  git -C "%REPO%" checkout -B "%BRANCH%" "origin/%BRANCH%"
  if errorlevel 1 exit /b 13
  git -C "%REPO%" reset --hard "origin/%BRANCH%"
  if errorlevel 1 exit /b 14
  git -C "%REPO%" clean -ffd
  if errorlevel 1 exit /b 15
)

if not exist "%REPO%\SOS_START_HERE.cmd" (
  echo Canonical SOS_START_HERE.cmd is missing after fresh sync.
  exit /b 16
)

call "%REPO%\SOS_START_HERE.cmd"
exit /b %ERRORLEVEL%
