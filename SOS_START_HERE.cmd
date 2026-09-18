@echo off
setlocal EnableExtensions EnableDelayedExpansion
title SOS RAMZOR - START HERE
color 0A

set "REPO=%USERPROFILE%\SOS_Ramzor_Build"
set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "BRANCH=candidate/sos-integrated-2026-09-12"
set "CODESPACES_BASE=https://codespaces.new/michaels7482-commits/11/tree/"

echo =================================================
echo SOS RAMZOR - START HERE
echo One click: dual-SoT ^> durable checkpoints ^> Android setup ^> exact-RC P4 ^> private Codespaces failover
echo =================================================
echo.

where git >nul 2>nul
if errorlevel 1 (
  where winget >nul 2>nul
  if errorlevel 1 (
    echo Git is missing and winget/App Installer is unavailable.
    echo No paid/public fallback is used.
    pause
    exit /b 10
  )
  echo [0/8] Installing Git for Windows...
  winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
  if errorlevel 1 exit /b 10
  set "PATH=%ProgramFiles%\Git\cmd;%ProgramFiles%\Git\bin;%PATH%"
)

rem Prefer normal browser OAuth through Git Credential Manager; no device-code/PAT copy burden.
git credential-manager configure >nul 2>nul
git config --global credential.gitHubAuthModes browser >nul 2>nul

if not exist "%REPO%\.git" (
  echo [1/8] Cloning the private SOS controller...
  if exist "%REPO%" rmdir /s /q "%REPO%"
  git clone --branch "%BRANCH%" --single-branch "%REMOTE%" "%REPO%"
  if errorlevel 1 exit /b 11
) else (
  echo [1/8] Existing private SOS repository found.
)

echo [2/8] Fresh sync and dual-SoT frozen-RC resolution...
git -C "%REPO%" remote set-url origin "%REMOTE%"
git -C "%REPO%" fetch --prune origin "%BRANCH%"
if errorlevel 1 exit /b 12
git -C "%REPO%" checkout -B "%BRANCH%" "origin/%BRANCH%"
if errorlevel 1 exit /b 13
git -C "%REPO%" reset --hard "origin/%BRANCH%"
if errorlevel 1 exit /b 14
git -C "%REPO%" clean -ffd
if errorlevel 1 exit /b 15

set "TRUTH_A=%REPO%\docs\EXECUTION_PRIORITY.md"
set "TRUTH_B=%REPO%\docs\SOS_RELEASE_TRUTH_HE.md"
for /f "usebackq tokens=1,2 delims=|" %%A in (`powershell.exe -NoProfile -Command "$a=Get-Content -Raw -LiteralPath '%TRUTH_A%'; $b=Get-Content -Raw -LiteralPath '%TRUTH_B%'; $ma=[regex]::Match($a,'(build/sos-rc-[0-9-]+-([0-9a-f]{40}))'); $mb=[regex]::Match($b,'(build/sos-rc-[0-9-]+-([0-9a-f]{40}))'); if(-not $ma.Success -or -not $mb.Success){exit 2}; if($ma.Groups[1].Value -ne $mb.Groups[1].Value -or $ma.Groups[2].Value -ne $mb.Groups[2].Value){exit 3}; Write-Output ($ma.Groups[1].Value+'|'+$ma.Groups[2].Value)"`) do (
  set "RC_REF=%%A"
  set "RC_SHA=%%B"
)
if not defined RC_REF (
  echo Dual-SoT FAIL: canonical truth files do not resolve one identical full-SHA RC.
  exit /b 16
)
if not defined RC_SHA exit /b 16
set "CODESPACES_URL=%CODESPACES_BASE%%BRANCH%?quickstart=1"

git -C "%REPO%" fetch --no-tags origin "!RC_REF!"
if errorlevel 1 (
  echo Exact RC fetch failed; opening private controller Codespaces failover which resolves and builds the exact frozen RC.
  start "" "!CODESPACES_URL!"
  exit /b 17
)
for /f %%S in ('git -C "%REPO%" rev-parse FETCH_HEAD') do set "FETCHED_RC_SHA=%%S"
if /I not "!FETCHED_RC_SHA!"=="!RC_SHA!" (
  echo RC SHA mismatch: expected !RC_SHA! got !FETCHED_RC_SHA!.
  exit /b 18
)
for /f %%T in ('git -C "%REPO%" rev-parse "!RC_SHA!^{tree}"') do set "RC_TREE=%%T"
if not defined RC_TREE exit /b 19
echo Live RC: !RC_REF!
echo Live SHA: !RC_SHA!
echo Root tree: !RC_TREE!

echo [3/8] Lightweight checkpoint prerequisites only...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\ensure_checkpoint_prereqs.ps1"
if errorlevel 1 (
  echo Checkpoint prerequisites unavailable; opening private controller Codespaces failover.
  start "" "!CODESPACES_URL!"
  exit /b 20
)
set "PY_CMD=python"
python -c "import sys;raise SystemExit(0 if sys.version_info >= (3,8) else 1)" >nul 2>nul
if errorlevel 1 set "PY_CMD=py -3"

set "SNAPSHOT_DIR=%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT\source-!RC_SHA!"
if not exist "!SNAPSHOT_DIR!" mkdir "!SNAPSHOT_DIR!"

echo [4/8] Verify-first Android source checkpoint...
%PY_CMD% "%REPO%\tools\verify_source_snapshot.py" --bundle-dir "!SNAPSHOT_DIR!" --expected-source-sha "!RC_SHA!" >nul 2>&1
if not errorlevel 1 (
  echo SOURCE_CHECKPOINT_REUSE_PASS=1
) else (
  del /q "!SNAPSHOT_DIR!\SOS_BUILD_SOURCE_*.zip" "!SNAPSHOT_DIR!\SOURCE_SNAPSHOT_MANIFEST_*.json" "!SNAPSHOT_DIR!\SOURCE_SNAPSHOT_RECEIPT_*.json" "!SNAPSHOT_DIR!\SHA256SUMS_SOURCE.txt" >nul 2>nul
  %PY_CMD% "%REPO%\tools\make_verified_source_zip.py" --source-sha "!RC_SHA!" --output-dir "!SNAPSHOT_DIR!"
  if errorlevel 1 exit /b 21
)
%PY_CMD% "%REPO%\tools\verify_source_snapshot.py" --bundle-dir "!SNAPSHOT_DIR!" --expected-source-sha "!RC_SHA!"
if errorlevel 1 exit /b 22

echo [5/8] Verify-first ancestor-free exact Git execution capsule...
set "CAPSULE=!SNAPSHOT_DIR!\SOS_RC_EXACT_GIT_CAPSULE_!RC_SHA:~0,12!.zip"
%PY_CMD% "%REPO%\tools\restore_exact_git_capsule.py" --capsule "!CAPSULE!" --expected-source-sha "!RC_SHA!" --expected-root-tree "!RC_TREE!" >nul 2>&1
if not errorlevel 1 (
  echo EXACT_GIT_CAPSULE_REUSE_PASS=1
) else (
  del /q "!SNAPSHOT_DIR!\SOS_RC_EXACT_GIT_CAPSULE_*.zip" "!SNAPSHOT_DIR!\EXACT_GIT_CAPSULE_RECEIPT_*.json" "!SNAPSHOT_DIR!\SHA256SUMS_EXACT_GIT_CAPSULE.txt" "!SNAPSHOT_DIR!\RESTORE_EXACT_GIT_CAPSULE.py" >nul 2>nul
  %PY_CMD% "%REPO%\tools\make_exact_git_capsule.py" --repo "%REPO%" --source-sha "!RC_SHA!" --output-dir "!SNAPSHOT_DIR!"
  if errorlevel 1 exit /b 23
)
%PY_CMD% "%REPO%\tools\restore_exact_git_capsule.py" --capsule "!CAPSULE!" --expected-source-sha "!RC_SHA!" --expected-root-tree "!RC_TREE!"
if errorlevel 1 exit /b 24
rem Legacy full-history Git bundles are intentionally removed from the active handoff surface.
del /q "!SNAPSHOT_DIR!\SOS_RC_EXECUTION_*.bundle" "!SNAPSHOT_DIR!\GIT_BUNDLE_RECEIPT_*.json" "!SNAPSHOT_DIR!\SHA256SUMS_GIT_BUNDLE.txt" >nul 2>nul

echo [6/8] Full local Android P4 prerequisites...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\ensure_local_p4_prereqs.ps1"
set "PRE_RC=%ERRORLEVEL%"
if not "!PRE_RC!"=="0" (
  echo Local Android prerequisite setup stopped safely. Durable exact-RC checkpoints are preserved at:
  echo !SNAPSHOT_DIR!
  echo Opening private controller Codespaces failover.
  start "" "!CODESPACES_URL!"
  exit /b !PRE_RC!
)

set "SOS_PREFLIGHT_VALIDATED=1"
set "SOS_PREFLIGHT_RC_REF=!RC_REF!"
set "SOS_PREFLIGHT_RC_SHA=!RC_SHA!"
set "SOS_PREFLIGHT_RC_TREE=!RC_TREE!"

echo [7/8] Running canonical exact-RC P4 path with same-run preflight reuse...
call "%REPO%\SOS_FINISH_NOW.cmd"
set "RC=%ERRORLEVEL%"
if not "!RC!"=="0" (
  echo.
  echo SOS build executed but did not reach P4 PASS. No blind provider retry.
  echo Durable source and exact Git snapshot checkpoints remain under:
  echo !SNAPSHOT_DIR!
  echo Build evidence, when produced, is under:
  echo %USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT
  pause
  exit /b !RC!
)

echo [8/8] P4 completed; opening evidence folder...
echo =================================================
echo SOS P4 PASS
echo =================================================
if exist "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT" start "" explorer.exe "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT"
exit /b 0
