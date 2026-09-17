@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem ============================================================
rem SOS RAMZOR AUTOPILOT
rem One-time install + recurring worker. Controller-only.
rem Does NOT change the immutable product RC.
rem ============================================================

set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "CTRL_BRANCH=candidate/sos-integrated-2026-09-12"
set "BASE=%LOCALAPPDATA%\SOS_Ramzor\Autopilot"
set "SELF=%BASE%\SOS_AUTOPILOT.cmd"
set "REPO=%BASE%\repo"
set "LOGDIR=%BASE%\logs"
set "LOCKDIR=%BASE%\worker.lock"
set "TASK=SOS Ramzor Autopilot"
set "EXPECTED_RC=82e39d0bb7e064186e1a7609c0374f0527f2305b"
set "EXPECTED_TREE=ab58b089efcca6460391070150795a833f19c793"
set "EXPECTED_REF=build/sos-rc-2026-09-17-82e39d0bb7e064186e1a7609c0374f0527f2305b"

if /I "%~1"=="--worker" goto :worker
if /I "%~1"=="--uninstall" goto :uninstall

:install
if not exist "%BASE%" mkdir "%BASE%" >nul 2>nul
if not exist "%LOGDIR%" mkdir "%LOGDIR%" >nul 2>nul

copy /Y "%~f0" "%SELF%" >nul
if errorlevel 1 goto :install_fail

rem Create recurring task. No admin privilege is required for a task under the current user.
schtasks /Create /F /SC MINUTE /MO 15 /TN "%TASK%" /TR "\"%SELF%\" --worker" >nul 2>nul
if errorlevel 1 (
  rem Fallback: on-logon task plus best-effort minute schedule.
  schtasks /Create /F /SC ONLOGON /TN "%TASK%" /TR "\"%SELF%\" --worker" >nul 2>nul
  if errorlevel 1 goto :task_fail
)

rem Run immediately once after installation.
call "%SELF%" --worker
exit /b %ERRORLEVEL%

:worker
if not exist "%BASE%" mkdir "%BASE%" >nul 2>nul
if not exist "%LOGDIR%" mkdir "%LOGDIR%" >nul 2>nul

rem Single-instance lock. mkdir is atomic enough for this local worker.
mkdir "%LOCKDIR%" >nul 2>nul
if errorlevel 1 exit /b 0

set "STAMP=%DATE:/=-%_%TIME::=-%"
set "STAMP=%STAMP: =0%"
set "RUNLOG=%LOGDIR%\run_%STAMP:.=-%.log"
call :worker_main > "%RUNLOG%" 2>&1
set "RC=%ERRORLEVEL%"

rmdir "%LOCKDIR%" >nul 2>nul
exit /b %RC%

:worker_main
echo ============================================================
echo SOS AUTOPILOT RUN
echo started=%DATE% %TIME%
echo ============================================================

where git >nul 2>nul
if errorlevel 1 (
  where winget >nul 2>nul || (
    echo AUTOPILOT_BLOCKED: Git unavailable and winget unavailable.
    exit /b 21
  )
  winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
  if errorlevel 1 (
    echo AUTOPILOT_BLOCKED: Git install failed.
    exit /b 22
  )
  set "PATH=%ProgramFiles%\Git\cmd;%ProgramFiles%\Git\bin;%PATH%"
)

where powershell.exe >nul 2>nul || (
  echo AUTOPILOT_BLOCKED: PowerShell unavailable.
  exit /b 23
)

if not exist "%REPO%\.git" (
  git clone --no-tags --single-branch --branch "%CTRL_BRANCH%" "%REMOTE%" "%REPO%"
  if errorlevel 1 (
    echo AUTOPILOT_BLOCKED: private repo clone failed. Existing Git credentials may need approval once.
    exit /b 24
  )
) else (
  git -C "%REPO%" remote set-url origin "%REMOTE%"
  git -C "%REPO%" fetch --force --prune origin "%CTRL_BRANCH%"
  if errorlevel 1 (
    echo AUTOPILOT_BLOCKED: controller fetch failed.
    exit /b 25
  )
  git -C "%REPO%" checkout -B "%CTRL_BRANCH%" "origin/%CTRL_BRANCH%"
  if errorlevel 1 (
    echo AUTOPILOT_BLOCKED: controller checkout failed.
    exit /b 26
  )
)

rem Verify current truth before any execution.
powershell.exe -NoProfile -Command ^
  "$p=Join-Path $env:REPO 'docs\SOS_RC_STATE.json';" ^
  "try{$s=Get-Content $p -Raw|ConvertFrom-Json}catch{exit 31};" ^
  "if($s.schemaVersion -ne 3){exit 32};" ^
  "$r=$s.currentRc;" ^
  "if(-not $r){exit 33};" ^
  "if($r.ref -ne $env:EXPECTED_REF -or $r.sha -ne $env:EXPECTED_RC -or $r.tree -ne $env:EXPECTED_TREE){exit 34};" ^
  "if($r.t1Result -ne 'PASS' -or $r.independentSafetyRedTeam -ne 'PASS'){exit 35};"
if errorlevel 1 (
  echo AUTOPILOT_STOP: RC truth changed or safety gates no longer authorize this exact RC.
  exit /b 31
)

rem Confirm immutable RC still points to exact SHA/tree.
for /f %%H in ('git -C "%REPO%" ls-remote --heads origin "refs/heads/%EXPECTED_REF%"') do set "REMOTE_RC=%%H"
if /I not "!REMOTE_RC!"=="%EXPECTED_RC%" (
  echo AUTOPILOT_STOP: immutable RC remote SHA mismatch.
  exit /b 36
)
git -C "%REPO%" fetch --no-tags origin "%EXPECTED_REF%" >nul 2>nul
if errorlevel 1 (
  echo AUTOPILOT_STOP: immutable RC fetch failed.
  exit /b 37
)
for /f %%T in ('git -C "%REPO%" rev-parse "%EXPECTED_RC%^{tree}"') do set "REMOTE_TREE=%%T"
if /I not "!REMOTE_TREE!"=="%EXPECTED_TREE%" (
  echo AUTOPILOT_STOP: immutable RC tree mismatch.
  exit /b 38
)

rem ------------------------------------------------------------
rem P4 FIRST. Do not touch P5/P6 until independent P4 PASS exists.
rem ------------------------------------------------------------
set "ART_BRANCH=artifacts/sos-local-p4-%EXPECTED_RC%"
set "P4_EVI_BRANCH=evidence/sos-p4-independent-%EXPECTED_RC%"

git -C "%REPO%" ls-remote --exit-code --heads origin "refs/heads/%P4_EVI_BRANCH%" >nul 2>nul
if errorlevel 1 (
  echo AUTOPILOT: P4 independent evidence not present. Running exact local P4 now.
  pushd "%REPO%"
  call SOS_FINISH_NOW.cmd
  set "P4_RC=!ERRORLEVEL!"
  popd

  if not "!P4_RC!"=="0" (
    echo AUTOPILOT: P4 did not PASS in this run. Failure publisher was invoked by SOS_FINISH_NOW.
    exit /b !P4_RC!
  )

  git -C "%REPO%" ls-remote --exit-code --heads origin "refs/heads/%P4_EVI_BRANCH%" >nul 2>nul
  if errorlevel 1 (
    echo AUTOPILOT_STOP: local P4 returned success but durable independent evidence branch is absent.
    exit /b 41
  )
)

echo AUTOPILOT: P4 independent evidence exists for exact RC.

rem ------------------------------------------------------------
rem P5 only after P4 PASS. No rebuild; same APK from P4 branch.
rem This stage is best-effort only when adb/emulator environment is available.
rem ------------------------------------------------------------
where adb >nul 2>nul
if errorlevel 1 (
  echo AUTOPILOT_NEXT: P4 PASS is durable. adb unavailable, so P5 is deferred without affecting P4.
  exit /b 0
)

rem We need Git-for-Windows bash for the canonical P5 shell scripts.
set "BASH="
if exist "%ProgramFiles%\Git\bin\bash.exe" set "BASH=%ProgramFiles%\Git\bin\bash.exe"
if not defined BASH if exist "%ProgramFiles%\Git\usr\bin\bash.exe" set "BASH=%ProgramFiles%\Git\usr\bin\bash.exe"
if not defined BASH (
  echo AUTOPILOT_NEXT: P4 PASS is durable. Git Bash unavailable, P5 deferred.
  exit /b 0
)

rem Materialize P4 evidence and run canonical P5. This fails closed if emulator/device setup is not suitable.
pushd "%REPO%"
"%BASH%" -lc "cd \"$(cygpath -u \"$PWD\")\" 2>/dev/null || true; bash ci/p5_materialize_remote_p4.sh" 
set "P5_RC=!ERRORLEVEL!"
popd

if not "!P5_RC!"=="0" (
  echo AUTOPILOT_NEXT: P4 remains PASS. P5 is not yet PASS on this host; no rebuild performed.
  exit /b 0
)

echo AUTOPILOT: P5 PASS completed on the same P4 APK hash.

rem ------------------------------------------------------------
rem P6 physical-device path is intentionally not auto-claimed.
rem It can verify device/SIM/install/launch but carrier SMS acceptance needs
rem a real physical observation. Never fabricate full P6 PASS.
rem ------------------------------------------------------------
echo AUTOPILOT_NEXT: P5 PASS. P6 physical/SIM/carrier remains the next gated stage.
exit /b 0

:task_fail
echo SOS AUTOPILOT install failed: Windows Task Scheduler task could not be created.
exit /b 51

:install_fail
echo SOS AUTOPILOT install failed: could not copy itself to LocalAppData.
exit /b 52

:uninstall
schtasks /Delete /F /TN "%TASK%" >nul 2>nul
if exist "%BASE%" rmdir /S /Q "%BASE%"
echo SOS AUTOPILOT removed.
exit /b 0
