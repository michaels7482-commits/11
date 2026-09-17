@echo off
setlocal EnableExtensions EnableDelayedExpansion
title SOS Ramzor - Recover existing T1 log
color 0A

set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "SHA=0dbe76505eec5bce382881d1fabab2060d34262a"
set "TREE=604eeab826032e0f3f17f9b73add1d692a1a1084"
set "REPO=%LOCALAPPDATA%\SOS_Ramzor\T1_0dbe"
set "OUT=%USERPROFILE%\SOS_T1_EVIDENCE\%SHA%"
set "LOG=%OUT%\preflight.log"
set "RECEIPT=%OUT%\T1_RECEIPT.txt"

echo ============================================================
echo SOS Ramzor - recover existing T1 evidence only
echo No gates will be rerun.
echo ============================================================

if not exist "%LOG%" goto :fail_log
if not exist "%RECEIPT%" goto :fail_receipt
if not exist "%REPO%\.git" goto :fail_repo

findstr /X /C:"source_sha=%SHA%" "%RECEIPT%" >nul || goto :fail_identity
findstr /X /C:"source_tree=%TREE%" "%RECEIPT%" >nul || goto :fail_identity
findstr /X /C:"post_sha=%SHA%" "%RECEIPT%" >nul || goto :fail_identity
findstr /X /C:"post_tree=%TREE%" "%RECEIPT%" >nul || goto :fail_identity
findstr /X /C:"worktree_dirty=0" "%RECEIPT%" >nul || goto :fail_identity

set "LOG_SHA="
for /f %%H in ('powershell -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath $env:LOG).Hash.ToLowerInvariant()"') do set "LOG_SHA=%%H"
if not defined LOG_SHA goto :fail_hash

set "RECEIPT_SHA="
for /f %%H in ('powershell -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath $env:RECEIPT).Hash.ToLowerInvariant()"') do set "RECEIPT_SHA=%%H"
if not defined RECEIPT_SHA goto :fail_hash

git -C "%REPO%" fetch --force --prune origin >nul 2>nul
if errorlevel 1 goto :fail_fetch

set "EBRANCH=evidence/t1-0dbe76505eec-RECOVERED-!RANDOM!!RANDOM!"
set "EPATH=%TEMP%\SOS_T1_RECOVER_!RANDOM!!RANDOM!"
git -C "%REPO%" worktree add -b "!EBRANCH!" "!EPATH!" "%SHA%" >nul 2>nul
if errorlevel 1 goto :fail_worktree

if not exist "!EPATH!\evidence\t1" mkdir "!EPATH!\evidence\t1" >nul 2>nul
copy /Y "%RECEIPT%" "!EPATH!\evidence\t1\T1_RECEIPT_ORIGINAL.txt" >nul
copy /Y "%LOG%" "!EPATH!\evidence\t1\preflight.log" >nul

> "!EPATH!\evidence\t1\RECOVERED_LOG_METADATA.txt" echo source_sha=%SHA%
>>"!EPATH!\evidence\t1\RECOVERED_LOG_METADATA.txt" echo source_tree=%TREE%
>>"!EPATH!\evidence\t1\RECOVERED_LOG_METADATA.txt" echo preflight_log_sha256=!LOG_SHA!
>>"!EPATH!\evidence\t1\RECOVERED_LOG_METADATA.txt" echo original_receipt_sha256=!RECEIPT_SHA!
>>"!EPATH!\evidence\t1\RECOVERED_LOG_METADATA.txt" echo recovered_at_local=%DATE% %TIME%
>>"!EPATH!\evidence\t1\RECOVERED_LOG_METADATA.txt" echo recovery_mode=existing_files_no_rerun

git -C "!EPATH!" add -f evidence/t1/T1_RECEIPT_ORIGINAL.txt evidence/t1/preflight.log evidence/t1/RECOVERED_LOG_METADATA.txt >nul 2>nul
git -C "!EPATH!" -c user.name="SOS T1 Evidence Recovery" -c user.email="sos-t1@users.noreply.github.com" commit -m "evidence: recover existing T1 log for 0dbe76505eec" >nul 2>nul
if errorlevel 1 goto :fail_commit

git -C "!EPATH!" push origin "HEAD:refs/heads/!EBRANCH!"
if errorlevel 1 goto :fail_push

echo.
echo ================= RECOVERY PUBLISHED =================
echo EVIDENCE_BRANCH=!EBRANCH!
echo LOG_SHA256=!LOG_SHA!
echo No gates were rerun.
echo ======================================================
git -C "%REPO%" worktree remove --force "!EPATH!" >nul 2>nul
exit /b 0

:fail_log
echo FAIL: existing preflight.log was not found. Nothing was changed.
exit /b 31
:fail_receipt
echo FAIL: existing T1 receipt was not found. Nothing was changed.
exit /b 32
:fail_repo
echo FAIL: existing exact T1 checkout was not found. Nothing was changed.
exit /b 33
:fail_identity
echo FAIL: existing receipt does not match the exact SHA/tree/clean-worktree evidence. Nothing was published.
exit /b 34
:fail_hash
echo FAIL: evidence hash could not be calculated. Nothing was published.
exit /b 35
:fail_fetch
echo FAIL: GitHub fetch failed. Existing local evidence is untouched.
exit /b 36
:fail_worktree
echo FAIL: isolated evidence worktree could not be created.
exit /b 37
:fail_commit
git -C "%REPO%" worktree remove --force "!EPATH!" >nul 2>nul
echo FAIL: recovered evidence commit could not be created.
exit /b 38
:fail_push
git -C "%REPO%" worktree remove --force "!EPATH!" >nul 2>nul
echo FAIL: recovered evidence could not be pushed. Local evidence is untouched.
exit /b 39
