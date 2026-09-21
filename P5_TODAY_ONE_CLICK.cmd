@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul 2>nul
title RAMZOR SOS - P5 TODAY
color 0A

set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "BRANCH=candidate/sos-integrated-2026-09-12"
set "ROOT=%LOCALAPPDATA%\RamzorSOS"
set "REPO=%ROOT%\P5Exec"

if not exist "%ROOT%" mkdir "%ROOT%" >nul 2>nul

echo ================================================================
echo RAMZOR SOS - P5 TODAY - EXACT CANONICAL APK - NO REBUILD
echo ================================================================
echo.

where git >nul 2>nul
if errorlevel 1 (
  if exist "%ProgramFiles%\Git\cmd\git.exe" set "PATH=%ProgramFiles%\Git\cmd;%PATH%"
)
where git >nul 2>nul
if errorlevel 1 (
  if exist "%LocalAppData%\Programs\Git\cmd\git.exe" set "PATH=%LocalAppData%\Programs\Git\cmd;%PATH%"
)
where git >nul 2>nul
if errorlevel 1 (
  where winget >nul 2>nul
  if errorlevel 1 goto :NO_GIT
  echo Installing Git for Windows...
  winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
  if errorlevel 1 goto :NO_GIT
  set "PATH=%ProgramFiles%\Git\cmd;%LocalAppData%\Programs\Git\cmd;%PATH%"
)

call git credential-manager configure >nul 2>nul
call git config --global credential.gitHubAuthModes browser >nul 2>nul

if exist "%REPO%\.git" goto :SYNC

echo [1/3] Preparing isolated P5 controller...
if exist "%USERPROFILE%\SOS_Ramzor_Build\.git" (
  git clone --no-hardlinks --branch "%BRANCH%" --single-branch "%USERPROFILE%\SOS_Ramzor_Build" "%REPO%"
  if not errorlevel 1 (
    git -C "%REPO%" remote set-url origin "%REMOTE%"
    goto :SYNC
  )
)

git clone --branch "%BRANCH%" --single-branch "%REMOTE%" "%REPO%"
if errorlevel 1 goto :AUTH_FAIL

:SYNC
echo [2/3] Syncing canonical controller...
git -C "%REPO%" remote set-url origin "%REMOTE%"
git -C "%REPO%" fetch --prune origin "%BRANCH%"
if errorlevel 1 goto :AUTH_FAIL
git -C "%REPO%" checkout -B "%BRANCH%" "origin/%BRANCH%"
if errorlevel 1 goto :FAIL
git -C "%REPO%" reset --hard "origin/%BRANCH%"
if errorlevel 1 goto :FAIL

echo [3/3] Running P5 exact-APK acceptance...
call "%REPO%\SOS_FINISH_P5_P6_ONE_CLICK.cmd"
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
  echo ================================================================
  echo P5 RUNTIME PACKAGE FINISHED AND PERSISTED TO GITHUB.
  echo FINAL P5 IS NOT CLAIMED UNTIL HASH-BOUND VISUAL REVIEW PASSES.
  echo ================================================================
  echo You can return to the main ChatGPT SOS control room now.
  pause
  exit /b 0
)

echo ================================================================
echo P5 STOPPED WITH CODE %RC% - NO FALSE PASS WAS CLAIMED.
echo Evidence/diagnostics were preserved automatically where possible.
echo ================================================================
pause
exit /b %RC%

:NO_GIT
echo Git is unavailable and could not be installed automatically.
pause
exit /b 10

:AUTH_FAIL
echo GitHub authentication/sync could not complete.
echo If a browser sign-in opened, finish that one sign-in and run this same file once again.
pause
exit /b 12

:FAIL
echo Controller synchronization failed. No P5 PASS was claimed.
pause
exit /b 15
