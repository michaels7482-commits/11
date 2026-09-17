@echo off
setlocal EnableExtensions EnableDelayedExpansion
title SOS Ramzor - T1 EXACT 0dbe - RUN NOW
color 0A

set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "BRANCH=exec/t1-0dbe76505eec5bce382881d1fabab2060d34262a"
set "SHA=0dbe76505eec5bce382881d1fabab2060d34262a"
set "TREE=604eeab826032e0f3f17f9b73add1d692a1a1084"
set "REPO=%LOCALAPPDATA%\SOS_Ramzor\T1_0dbe"
set "OUT=%USERPROFILE%\SOS_T1_EVIDENCE\%SHA%"
set "LOG=%OUT%\preflight.log"
set "RECEIPT=%OUT%\T1_RECEIPT.txt"

echo ============================================================
echo SOS Ramzor - T1 exact execution
echo Source SHA: %SHA%
echo ============================================================

if not exist "%OUT%" mkdir "%OUT%" >nul 2>nul
if errorlevel 1 goto :fail_setup

where git >nul 2>nul
if errorlevel 1 (
  where winget >nul 2>nul
  if errorlevel 1 goto :fail_git
  echo Installing Git for Windows...
  winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
  if errorlevel 1 goto :fail_git
  set "PATH=%ProgramFiles%\Git\cmd;%ProgramFiles%\Git\bin;%PATH%"
)

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY goto :fail_python

if exist "%REPO%" if not exist "%REPO%\.git" (
  echo Existing non-Git folder found at %REPO%.
  echo Renaming it safely instead of deleting it.
  ren "%REPO%" "T1_0dbe_old_!RANDOM!" >nul 2>nul
)

if not exist "%REPO%\.git" (
  if not exist "%LOCALAPPDATA%\SOS_Ramzor" mkdir "%LOCALAPPDATA%\SOS_Ramzor" >nul 2>nul
  echo Cloning exact execution branch...
  git clone --no-tags --single-branch --branch "%BRANCH%" "%REMOTE%" "%REPO%"
  if errorlevel 1 goto :fail_clone
) else (
  git -C "%REPO%" remote set-url origin "%REMOTE%"
  git -C "%REPO%" fetch --force --prune origin "%BRANCH%"
  if errorlevel 1 goto :fail_fetch
)

git -C "%REPO%" checkout --detach "%SHA%"
if errorlevel 1 goto :fail_checkout

for /f %%H in ('git -C "%REPO%" rev-parse HEAD') do set "ACTUAL_SHA=%%H"
for /f %%T in ('git -C "%REPO%" rev-parse "HEAD^{tree}"') do set "ACTUAL_TREE=%%T"

if /I not "!ACTUAL_SHA!"=="%SHA%" goto :fail_identity
if /I not "!ACTUAL_TREE!"=="%TREE%" goto :fail_identity

echo EXACT_HEAD=!ACTUAL_SHA!
echo EXACT_TREE=!ACTUAL_TREE!

pushd "%REPO%"
echo Running all T1 gates...
call %PY% tools\preflight_all.py > "%LOG%" 2>&1
set "RC=!ERRORLEVEL!"
popd

type "%LOG%"
if not "!RC!"=="0" goto :fail_preflight
findstr /C:"PREFLIGHT PASS: all static product/release gates passed" "%LOG%" >nul
if errorlevel 1 goto :fail_marker

for /f %%H in ('git -C "%REPO%" rev-parse HEAD') do set "POST_SHA=%%H"
for /f %%T in ('git -C "%REPO%" rev-parse "HEAD^{tree}"') do set "POST_TREE=%%T"
if /I not "!POST_SHA!"=="%SHA%" goto :fail_identity
if /I not "!POST_TREE!"=="%TREE%" goto :fail_identity

set "DIRTY="
for /f "delims=" %%S in ('git -C "%REPO%" status --porcelain') do set "DIRTY=1"
if defined DIRTY goto :fail_dirty

set "LOG_SHA="
for /f %%H in ('powershell -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath ''%LOG%'').Hash.ToLower()"') do set "LOG_SHA=%%H"

> "%RECEIPT%" echo result=PASS
>>"%RECEIPT%" echo source_sha=%SHA%
>>"%RECEIPT%" echo source_tree=%TREE%
>>"%RECEIPT%" echo branch=%BRANCH%
>>"%RECEIPT%" echo preflight_marker=PREFLIGHT PASS: all static product/release gates passed
>>"%RECEIPT%" echo preflight_log_sha256=!LOG_SHA!
>>"%RECEIPT%" echo worktree_clean=1
>>"%RECEIPT%" echo host=%COMPUTERNAME%
>>"%RECEIPT%" echo executed_at_local=%DATE% %TIME%

copy /Y "%RECEIPT%" "%OUT%\T1_PASS.txt" >nul

echo.
echo ===================== T1 PASS =====================
echo Evidence folder: %OUT%
echo Receipt: %RECEIPT%
echo Log: %LOG%
echo ===================================================

where gh >nul 2>nul
if not errorlevel 1 (
  gh auth status >nul 2>nul
  if not errorlevel 1 (
    echo Publishing PASS receipt to canonical Issue #11...
    gh issue comment 11 --repo michaels7482-commits/11 --body-file "%RECEIPT%" >nul 2>nul
    if errorlevel 1 echo GitHub receipt publish skipped; local evidence remains valid.
  )
)

exit /b 0

:fail_setup
echo FAIL: cannot create evidence folder.
exit /b 20
:fail_git
echo FAIL: Git is unavailable and could not be installed automatically.
exit /b 21
:fail_python
echo FAIL: Python 3 is not available.
exit /b 22
:fail_clone
echo FAIL: private GitHub clone did not complete. If a GitHub sign-in window appears, complete it once and run this same file again.
exit /b 23
:fail_fetch
echo FAIL: GitHub fetch failed.
exit /b 24
:fail_checkout
echo FAIL: exact source SHA could not be checked out.
exit /b 25
:fail_identity
echo FAIL: exact SHA/tree identity mismatch. Nothing is promoted.
exit /b 26
:fail_preflight
echo FAIL: T1 gate failed. Evidence is preserved at %LOG%.
exit /b !RC!
:fail_marker
echo FAIL: preflight returned zero but canonical PASS marker is missing.
exit /b 28
:fail_dirty
echo FAIL: source tree changed during T1. Nothing is promoted.
exit /b 29
