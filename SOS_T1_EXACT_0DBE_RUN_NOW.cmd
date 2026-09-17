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
set "GATE_RC=!ERRORLEVEL!"
popd

type "%LOG%"
set "FINAL_RC=!GATE_RC!"
set "RESULT=FAIL"
set "MARKER_OK=0"

if "!GATE_RC!"=="0" (
  findstr /C:"PREFLIGHT PASS: all static product/release gates passed" "%LOG%" >nul
  if not errorlevel 1 (
    set "MARKER_OK=1"
  ) else (
    set "FINAL_RC=28"
  )
)

for /f %%H in ('git -C "%REPO%" rev-parse HEAD') do set "POST_SHA=%%H"
for /f %%T in ('git -C "%REPO%" rev-parse "HEAD^{tree}"') do set "POST_TREE=%%T"
if /I not "!POST_SHA!"=="%SHA%" if "!GATE_RC!"=="0" set "FINAL_RC=26"
if /I not "!POST_TREE!"=="%TREE%" if "!GATE_RC!"=="0" set "FINAL_RC=26"

set "DIRTY=0"
for /f "delims=" %%S in ('git -C "%REPO%" status --porcelain') do set "DIRTY=1"
if "!DIRTY!"=="1" if "!GATE_RC!"=="0" set "FINAL_RC=29"

if "!FINAL_RC!"=="0" if "!MARKER_OK!"=="1" if "!DIRTY!"=="0" set "RESULT=PASS"

set "LOG_SHA="
for /f %%H in ('powershell -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath $env:LOG).Hash.ToLowerInvariant()"') do set "LOG_SHA=%%H"

> "%RECEIPT%" echo result=!RESULT!
>>"%RECEIPT%" echo exit_code=!FINAL_RC!
>>"%RECEIPT%" echo source_sha=%SHA%
>>"%RECEIPT%" echo source_tree=%TREE%
>>"%RECEIPT%" echo branch=%BRANCH%
>>"%RECEIPT%" echo preflight_marker_ok=!MARKER_OK!
>>"%RECEIPT%" echo preflight_log_sha256=!LOG_SHA!
>>"%RECEIPT%" echo post_sha=!POST_SHA!
>>"%RECEIPT%" echo post_tree=!POST_TREE!
>>"%RECEIPT%" echo worktree_dirty=!DIRTY!
>>"%RECEIPT%" echo host=%COMPUTERNAME%
>>"%RECEIPT%" echo executed_at_local=%DATE% %TIME%

if "!RESULT!"=="PASS" copy /Y "%RECEIPT%" "%OUT%\T1_PASS.txt" >nul
if "!RESULT!"=="FAIL" copy /Y "%RECEIPT%" "%OUT%\T1_FAIL.txt" >nul

call :publish_evidence

echo.
if "!RESULT!"=="PASS" (
  echo ===================== T1 PASS =====================
) else (
  echo ===================== T1 FAIL =====================
)
echo Evidence folder: %OUT%
echo Receipt: %RECEIPT%
echo Log: %LOG%
echo Result: !RESULT!  Exit: !FINAL_RC!
echo ===================================================

exit /b !FINAL_RC!

:publish_evidence
set "EBRANCH=evidence/t1-0dbe76505eec-!RESULT!-!RANDOM!!RANDOM!"
set "EPATH=%TEMP%\SOS_T1_EVIDENCE_PUSH_!RANDOM!!RANDOM!"

git -C "%REPO%" worktree add -b "!EBRANCH!" "!EPATH!" "%SHA%" >nul 2>nul
if errorlevel 1 (
  echo Evidence publish skipped: could not create isolated evidence worktree. Local evidence remains valid.
  exit /b 0
)

if not exist "!EPATH!\evidence\t1" mkdir "!EPATH!\evidence\t1" >nul 2>nul
copy /Y "%RECEIPT%" "!EPATH!\evidence\t1\T1_RECEIPT.txt" >nul
copy /Y "%LOG%" "!EPATH!\evidence\t1\preflight.log" >nul

> "!EPATH!\evidence\t1\EXECUTION_IDENTITY.txt" echo source_sha=%SHA%
>>"!EPATH!\evidence\t1\EXECUTION_IDENTITY.txt" echo source_tree=%TREE%
>>"!EPATH!\evidence\t1\EXECUTION_IDENTITY.txt" echo result=!RESULT!
>>"!EPATH!\evidence\t1\EXECUTION_IDENTITY.txt" echo exit_code=!FINAL_RC!

git -C "!EPATH!" add -f evidence/t1/T1_RECEIPT.txt evidence/t1/preflight.log evidence/t1/EXECUTION_IDENTITY.txt >nul 2>nul
git -C "!EPATH!" -c user.name="SOS T1 Executor" -c user.email="sos-t1@users.noreply.github.com" commit -m "evidence: T1 !RESULT! for 0dbe76505eec" >nul 2>nul
if errorlevel 1 (
  git -C "%REPO%" worktree remove --force "!EPATH!" >nul 2>nul
  echo Evidence publish skipped: commit failed. Local evidence remains valid.
  exit /b 0
)

git -C "!EPATH!" push origin "HEAD:refs/heads/!EBRANCH!" >nul 2>nul
if errorlevel 1 (
  echo Evidence push skipped: GitHub authorization unavailable. Local evidence remains valid.
) else (
  echo EVIDENCE_BRANCH=!EBRANCH!
)

git -C "%REPO%" worktree remove --force "!EPATH!" >nul 2>nul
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
