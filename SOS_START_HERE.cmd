@echo off
setlocal EnableExtensions
title SOS RAMZOR - START HERE
color 0A

set "REPO=%USERPROFILE%\SOS_Ramzor_Build"
set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "BRANCH=candidate/sos-integrated-2026-09-12"
set "CODESPACES_URL=https://codespaces.new/michaels7482-commits/11/tree/build/sos-rc-2026-09-13-2f7488a33ceea6a96c7137765b267ee82b5de3b7?quickstart=1"

echo =================================================
echo SOS RAMZOR - START HERE
echo One click: local exact-RC P4 first, private Codespaces only on local infrastructure block
echo =================================================
echo.

where git >nul 2>nul
if errorlevel 1 (
  where winget >nul 2>nul
  if errorlevel 1 (
    echo Git is missing and winget/App Installer is unavailable.
    echo Opening the private exact-RC Codespaces failover. No paid/public fallback is used.
    start "" "%CODESPACES_URL%"
    exit /b 10
  )
  echo [0/4] Installing Git for Windows...
  winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
  if errorlevel 1 (
    echo Git installation failed. Opening the private exact-RC Codespaces failover.
    start "" "%CODESPACES_URL%"
    exit /b 10
  )
  set "PATH=%ProgramFiles%\Git\cmd;%ProgramFiles%\Git\bin;%PATH%"
)

if not exist "%REPO%\.git" (
  echo [1/4] Cloning the private SOS repository...
  if exist "%REPO%" rmdir /s /q "%REPO%"
  git clone --branch "%BRANCH%" --single-branch "%REMOTE%" "%REPO%"
  if errorlevel 1 (
    echo.
    echo Private repository clone failed. Opening the private exact-RC Codespaces failover.
    start "" "%CODESPACES_URL%"
    exit /b 11
  )
) else (
  echo [1/4] Existing private SOS repository found.
)

echo [2/4] Refreshing canonical candidate...
git -C "%REPO%" remote set-url origin "%REMOTE%"
git -C "%REPO%" fetch --prune origin "%BRANCH%"
if errorlevel 1 (
  echo Fresh candidate fetch failed. No stale build will be claimed.
  echo Opening the private exact-RC Codespaces failover.
  start "" "%CODESPACES_URL%"
  exit /b 12
)
git -C "%REPO%" checkout -B "%BRANCH%" "origin/%BRANCH%"
if errorlevel 1 exit /b 13
git -C "%REPO%" reset --hard "origin/%BRANCH%"
if errorlevel 1 exit /b 14
git -C "%REPO%" clean -ffd
if errorlevel 1 exit /b 15

echo [3/4] Self-healing local P4 prerequisites...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\ensure_local_p4_prereqs.ps1"
set "PRE_RC=%ERRORLEVEL%"
if not "%PRE_RC%"=="0" (
  echo.
  echo Local prerequisite repair stopped safely. No Android license was accepted automatically.
  echo Opening the private exact-RC Codespaces failover instead of stopping at infrastructure setup.
  start "" "%CODESPACES_URL%"
  exit /b %PRE_RC%
)

echo [4/4] Running canonical finish path...
call "%REPO%\SOS_FINISH_NOW.cmd"
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
  echo.
  echo SOS build executed but did not reach P4 PASS. This may be a real build/evidence failure, so no blind provider retry is started.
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
