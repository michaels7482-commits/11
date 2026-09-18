@echo off
setlocal EnableExtensions EnableDelayedExpansion
title SOS RAMZOR - T1 EXACT E553
color 0A

set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "FREEZE_REF=freeze-candidate/sos-2026-09-16-e5535c8fed8984402e19840c96571495946f0332"
set "EXPECTED_SHA=e5535c8fed8984402e19840c96571495946f0332"
set "EXPECTED_TREE=0403490192c27a1f6b2a5edd6d0573180b13cdc4"
set "REPO=%USERPROFILE%\SOS_Ramzor_T1_E553"
set "LOCAL_SOURCE=%USERPROFILE%\SOS_Ramzor_Build"
set "OUT=%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT\T1_%EXPECTED_SHA%"
set "LOG=%OUT%\T1_PREFLIGHT.log"
set "RECEIPT=%OUT%\T1_RECEIPT.txt"

echo ==========================================================
echo SOS RAMZOR - EXACT T1 STATIC PREFLIGHT ONLY
echo SHA  : %EXPECTED_SHA%
echo TREE : %EXPECTED_TREE%
echo No APK build. No RC creation. No promotion.
echo ==========================================================
echo.

where git >nul 2>nul
if errorlevel 1 (
  where winget >nul 2>nul
  if errorlevel 1 (
    echo T1_SETUP_FAIL: Git is missing and winget is unavailable.
    exit /b 10
  )
  echo Installing Git for Windows...
  winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
  if errorlevel 1 exit /b 10
  set "PATH=%ProgramFiles%\Git\cmd;%ProgramFiles%\Git\bin;%PATH%"
)

set "PY=python"
python --version >nul 2>nul
if errorlevel 1 (
  set "PY=py -3"
  py -3 --version >nul 2>nul
  if errorlevel 1 (
    where winget >nul 2>nul
    if errorlevel 1 (
      echo T1_SETUP_FAIL: Python 3 is missing and winget is unavailable.
      exit /b 11
    )
    echo Installing Python 3...
    winget install --id Python.Python.3.13 --exact --accept-source-agreements --accept-package-agreements --silent
    if errorlevel 1 exit /b 11
    set "PY=py -3"
    py -3 --version >nul 2>nul
    if errorlevel 1 (
      echo T1_SETUP_FAIL: Python installation completed but launcher is not available in this shell.
      echo Close this window and double-click SOS_T1_NOW.cmd once more.
      exit /b 12
    )
  )
)

if not exist "%OUT%" mkdir "%OUT%"
if exist "%REPO%" rmdir /s /q "%REPO%"

echo [1/7] Preparing isolated private checkout...
if exist "%LOCAL_SOURCE%\.git" (
  git clone --no-checkout "%LOCAL_SOURCE%" "%REPO%"
  if errorlevel 1 exit /b 20
  git -C "%REPO%" remote set-url origin "%REMOTE%"
) else (
  git clone --no-checkout "%REMOTE%" "%REPO%"
  if errorlevel 1 (
    echo T1_AUTH_REQUIRED: private GitHub clone could not be completed.
    echo Sign in to GitHub when Git Credential Manager opens, then run this file again.
    exit /b 21
  )
)

echo [2/7] Fetching immutable freeze candidate...
git -C "%REPO%" fetch --no-tags origin "%FREEZE_REF%"
if errorlevel 1 exit /b 22
git -C "%REPO%" checkout --detach "%EXPECTED_SHA%"
if errorlevel 1 exit /b 23
git -C "%REPO%" reset --hard "%EXPECTED_SHA%" >nul
git -C "%REPO%" clean -ffd >nul

echo [3/7] Verifying exact SHA, tree and clean checkout...
for /f %%S in ('git -C "%REPO%" rev-parse HEAD') do set "ACTUAL_SHA=%%S"
for /f %%T in ('git -C "%REPO%" rev-parse "HEAD^{tree}"') do set "ACTUAL_TREE=%%T"
if /I not "!ACTUAL_SHA!"=="%EXPECTED_SHA%" (
  echo T1_IDENTITY_FAIL: HEAD !ACTUAL_SHA! != %EXPECTED_SHA%
  exit /b 24
)
if /I not "!ACTUAL_TREE!"=="%EXPECTED_TREE%" (
  echo T1_IDENTITY_FAIL: TREE !ACTUAL_TREE! != %EXPECTED_TREE%
  exit /b 25
)
for /f "delims=" %%D in ('git -C "%REPO%" status --porcelain=v1 --untracked-files=all') do (
  echo T1_CLEAN_FAIL: checkout is dirty before preflight: %%D
  exit /b 26
)

echo [4/7] Running canonical static preflight...
pushd "%REPO%"
%PY% tools\preflight_all.py > "%LOG%" 2>&1
set "PREFLIGHT_RC=!ERRORLEVEL!"
popd
type "%LOG%"
if not "!PREFLIGHT_RC!"=="0" (
  > "%RECEIPT%" echo T1_STATIC_PREFLIGHT_PASS=0
  >>"%RECEIPT%" echo source_sha=%EXPECTED_SHA%
  >>"%RECEIPT%" echo source_tree=%EXPECTED_TREE%
  >>"%RECEIPT%" echo exit_code=!PREFLIGHT_RC!
  echo T1_STATIC_PREFLIGHT_FAIL exit=!PREFLIGHT_RC!
  exit /b !PREFLIGHT_RC!
)

echo [5/7] Re-verifying exact identity and clean tree after preflight...
for /f %%S in ('git -C "%REPO%" rev-parse HEAD') do set "POST_SHA=%%S"
for /f %%T in ('git -C "%REPO%" rev-parse "HEAD^{tree}"') do set "POST_TREE=%%T"
if /I not "!POST_SHA!"=="%EXPECTED_SHA%" exit /b 27
if /I not "!POST_TREE!"=="%EXPECTED_TREE%" exit /b 28
for /f "delims=" %%D in ('git -C "%REPO%" status --porcelain=v1 --untracked-files=all') do (
  echo T1_POST_CLEAN_FAIL: preflight changed tracked/untracked source state: %%D
  exit /b 29
)

echo [6/7] Writing durable receipt...
for /f %%H in ('powershell.exe -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath '%LOG%').Hash.ToLowerInvariant()"') do set "LOG_SHA256=%%H"
> "%RECEIPT%" echo T1_STATIC_PREFLIGHT_PASS=1
>>"%RECEIPT%" echo source_ref=%FREEZE_REF%
>>"%RECEIPT%" echo source_sha=%EXPECTED_SHA%
>>"%RECEIPT%" echo source_tree=%EXPECTED_TREE%
>>"%RECEIPT%" echo clean_before=PASS
>>"%RECEIPT%" echo clean_after=PASS
>>"%RECEIPT%" echo canonical_command=python3 tools/preflight_all.py
>>"%RECEIPT%" echo log_sha256=!LOG_SHA256!
>>"%RECEIPT%" echo host=%COMPUTERNAME%
>>"%RECEIPT%" echo timestamp_local=%DATE% %TIME%

echo [7/7] PASS
echo ==========================================================
echo T1_STATIC_PREFLIGHT_PASS=1
echo SHA=%EXPECTED_SHA%
echo TREE=%EXPECTED_TREE%
echo RECEIPT=%RECEIPT%
echo LOG=%LOG%
echo ==========================================================
start "" explorer.exe "%OUT%"
exit /b 0
