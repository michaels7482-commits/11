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
echo One click: dual-SoT truth ^> source checkpoint ^> independent verify ^> local P4 ^> private Codespaces failover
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
  echo [0/6] Installing Git for Windows...
  winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
  if errorlevel 1 (
    echo Git installation failed.
    pause
    exit /b 10
  )
  set "PATH=%ProgramFiles%\Git\cmd;%ProgramFiles%\Git\bin;%PATH%"
)

if not exist "%REPO%\.git" (
  echo [1/6] Cloning the private SOS repository...
  if exist "%REPO%" rmdir /s /q "%REPO%"
  git clone --branch "%BRANCH%" --single-branch "%REMOTE%" "%REPO%"
  if errorlevel 1 (
    echo.
    echo Private repository clone failed.
    pause
    exit /b 11
  )
) else (
  echo [1/6] Existing private SOS repository found.
)

echo [2/6] Refreshing canonical candidate and resolving live frozen RC...
git -C "%REPO%" remote set-url origin "%REMOTE%"
git -C "%REPO%" fetch --prune origin "%BRANCH%"
if errorlevel 1 (
  echo Fresh candidate fetch failed. No stale build will be claimed.
  exit /b 12
)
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
  echo Unable to resolve one agreed frozen RC from both canonical truth files.
  exit /b 16
)
if not defined RC_SHA exit /b 16
echo Live RC: !RC_REF!
echo Live SHA: !RC_SHA!
set "CODESPACES_URL=%CODESPACES_BASE%!RC_REF!?quickstart=1"

git -C "%REPO%" fetch --no-tags origin "!RC_REF!"
if errorlevel 1 (
  echo Frozen RC fetch failed. Opening private exact-RC Codespaces failover.
  start "" "!CODESPACES_URL!"
  exit /b 17
)
for /f %%S in ('git -C "%REPO%" rev-parse FETCH_HEAD') do set "FETCHED_RC_SHA=%%S"
if /I not "!FETCHED_RC_SHA!"=="!RC_SHA!" (
  echo Frozen RC SHA mismatch: expected !RC_SHA! got !FETCHED_RC_SHA!.
  exit /b 18
)

echo [3/6] Self-healing local P4 prerequisites...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\ensure_local_p4_prereqs.ps1"
set "PRE_RC=%ERRORLEVEL%"
if not "%PRE_RC%"=="0" (
  echo.
  echo Local prerequisite repair stopped safely. No Android license was accepted automatically.
  echo Opening the private exact-RC Codespaces failover instead of stopping at infrastructure setup.
  start "" "!CODESPACES_URL!"
  exit /b %PRE_RC%
)

set "SNAPSHOT_DIR=%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT\source-!RC_SHA!"
if not exist "!SNAPSHOT_DIR!" mkdir "!SNAPSHOT_DIR!"
set "PY_CMD=python"
python -c "import sys;raise SystemExit(0 if sys.version_info.major==3 else 1)" >nul 2>nul
if errorlevel 1 set "PY_CMD=py -3"

echo [4/6] Creating verified exact-RC source checkpoint...
%PY_CMD% "%REPO%\tools\make_verified_source_zip.py" --source-sha "!RC_SHA!" --output-dir "!SNAPSHOT_DIR!"
set "SNAP_RC=%ERRORLEVEL%"
if not "!SNAP_RC!"=="0" (
  echo Exact-source checkpoint failed. No build will proceed from an unverified source bundle.
  exit /b !SNAP_RC!
)

echo [5/6] Independently validating source checkpoint...
%PY_CMD% "%REPO%\tools\verify_source_snapshot.py" --bundle-dir "!SNAPSHOT_DIR!" --expected-source-sha "!RC_SHA!"
set "VERIFY_RC=%ERRORLEVEL%"
if not "!VERIFY_RC!"=="0" (
  echo Independent source checkpoint verification failed. No build will proceed.
  exit /b !VERIFY_RC!
)

echo [6/6] Running canonical exact-RC finish path...
call "%REPO%\SOS_FINISH_NOW.cmd"
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
  echo.
  echo SOS build executed but did not reach P4 PASS. This may be a real build/evidence failure, so no blind provider retry is started.
  echo Verified source checkpoint remains under:
  echo !SNAPSHOT_DIR!
  echo Build evidence, when produced, is under:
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
