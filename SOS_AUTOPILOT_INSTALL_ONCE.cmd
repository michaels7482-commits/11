@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem ============================================================
rem SOS RAMZOR AUTOPILOT
rem Install once. Then runs under the current Windows user.
rem Controller-only: never rewrites immutable product RC bytes.
rem ============================================================

set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "CTRL_BRANCH=candidate/sos-integrated-2026-09-12"
set "BASE=%LOCALAPPDATA%\SOS_Ramzor\Autopilot"
set "SELF=%BASE%\SOS_AUTOPILOT.cmd"
set "REPO=%BASE%\repo"
set "LOGDIR=%BASE%\logs"
set "LOCKDIR=%BASE%\worker.lock"
set "TASK=SOS Ramzor Autopilot"

if /I "%~1"=="--worker" goto :worker
if /I "%~1"=="--uninstall" goto :uninstall

:install
if not exist "%BASE%" mkdir "%BASE%" >nul 2>nul
if not exist "%LOGDIR%" mkdir "%LOGDIR%" >nul 2>nul
copy /Y "%~f0" "%SELF%" >nul
if errorlevel 1 goto :install_fail

rem Current-user task: recurring every 15 minutes. If the environment rejects
rem minute scheduling, fall back to logon. The worker also runs immediately now.
schtasks /Create /F /SC MINUTE /MO 15 /TN "%TASK%" /TR "\"%SELF%\" --worker" >nul 2>nul
if errorlevel 1 (
  schtasks /Create /F /SC ONLOGON /TN "%TASK%" /TR "\"%SELF%\" --worker" >nul 2>nul
  if errorlevel 1 goto :task_fail
)
call "%SELF%" --worker
exit /b %ERRORLEVEL%

:worker
if not exist "%BASE%" mkdir "%BASE%" >nul 2>nul
if not exist "%LOGDIR%" mkdir "%LOGDIR%" >nul 2>nul

rem Single-instance lock.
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

rem Fresh control-plane sync every cycle.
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

rem Read current RC dynamically from canonical state.
rem This makes the same installed file survive future approved RCs.
set "RC_REF="
set "RC_SHA="
set "RC_TREE="
set "RC_STATUS="
set "RC_NEXT="
set "RC_PROMO="

for /f "tokens=1-6 delims=|" %%A in ('powershell.exe -NoProfile -Command ^
  "$p=Join-Path $env:REPO 'docs\SOS_RC_STATE.json';" ^
  "try{$s=Get-Content $p -Raw|ConvertFrom-Json}catch{exit 31};" ^
  "if($s.schemaVersion -ne 3){exit 32};" ^
  "$r=$s.currentRc;if(-not $r){exit 33};" ^
  "$ref=[string]$r.ref;$sha=[string]$r.sha;$tree=[string]$r.tree;" ^
  "if($ref -notmatch '^build/sos-rc-[0-9-]+-[0-9a-f]{40}$'){exit 34};" ^
  "if($sha -notmatch '^[0-9a-f]{40}$' -or -not $ref.EndsWith($sha)){exit 35};" ^
  "if($tree -notmatch '^[0-9a-f]{40}$'){exit 36};" ^
  "if($r.t1Result -ne 'PASS' -or $r.independentSafetyRedTeam -ne 'PASS'){exit 37};" ^
  "Write-Output ($ref+'|'+$sha+'|'+$tree+'|'+[string]$s.status+'|'+[string]$s.nextGate+'|'+[string]$s.promotionAllowed)"') do (
  set "RC_REF=%%A"
  set "RC_SHA=%%B"
  set "RC_TREE=%%C"
  set "RC_STATUS=%%D"
  set "RC_NEXT=%%E"
  set "RC_PROMO=%%F"
)

if not defined RC_SHA (
  echo AUTOPILOT_STOP: canonical RC state is invalid or not T1+Red-Team approved.
  exit /b 31
)

echo AUTOPILOT_RC_REF=!RC_REF!
echo AUTOPILOT_RC_SHA=!RC_SHA!
echo AUTOPILOT_RC_TREE=!RC_TREE!

rem Remote immutable RC identity must match state on every cycle.
set "REMOTE_RC="
for /f %%H in ('git -C "%REPO%" ls-remote --heads origin "refs/heads/!RC_REF!"') do set "REMOTE_RC=%%H"
if /I not "!REMOTE_RC!"=="!RC_SHA!" (
  echo AUTOPILOT_STOP: immutable RC remote SHA mismatch.
  exit /b 36
)
git -C "%REPO%" fetch --no-tags origin "!RC_REF!" >nul 2>nul
if errorlevel 1 (
  echo AUTOPILOT_STOP: immutable RC fetch failed.
  exit /b 37
)
set "REMOTE_TREE="
for /f %%T in ('git -C "%REPO%" rev-parse "!RC_SHA!^{tree}"') do set "REMOTE_TREE=%%T"
if /I not "!REMOTE_TREE!"=="!RC_TREE!" (
  echo AUTOPILOT_STOP: immutable RC tree mismatch.
  exit /b 38
)

set "ART_BRANCH=artifacts/sos-local-p4-!RC_SHA!"
set "P4_EVI_BRANCH=evidence/sos-p4-independent-!RC_SHA!"

rem ------------------------------------------------------------
rem P4 FIRST.
rem If P4 evidence does not exist, only the explicit P4-open state is allowed.
rem ------------------------------------------------------------
git -C "%REPO%" ls-remote --exit-code --heads origin "refs/heads/!P4_EVI_BRANCH!" >nul 2>nul
if errorlevel 1 (
  if /I not "!RC_STATUS!"=="FROZEN_ACCEPTED_P4_OPEN" (
    echo AUTOPILOT_STOP: no P4 evidence and state is not FROZEN_ACCEPTED_P4_OPEN.
    exit /b 39
  )
  if /I not "!RC_NEXT!"=="P4_CANONICAL_BUILD_AND_INDEPENDENT_ARTIFACT_VERIFICATION" (
    echo AUTOPILOT_STOP: no P4 evidence and nextGate does not authorize canonical P4.
    exit /b 40
  )
  if /I not "!RC_PROMO!"=="False" if /I not "!RC_PROMO!"=="false" (
    echo AUTOPILOT_STOP: P4-open RC unexpectedly claims promotionAllowed.
    exit /b 41
  )

  echo AUTOPILOT: P4 independent evidence absent. Running exact local P4.
  pushd "%REPO%"
  call SOS_FINISH_NOW.cmd
  set "P4_RC=!ERRORLEVEL!"
  popd

  if not "!P4_RC!"=="0" (
    echo AUTOPILOT: P4 did not PASS in this run. Canonical failure publication was attempted.
    exit /b !P4_RC!
  )

  git -C "%REPO%" ls-remote --exit-code --heads origin "refs/heads/!P4_EVI_BRANCH!" >nul 2>nul
  if errorlevel 1 (
    echo AUTOPILOT_STOP: P4 returned success but durable independent evidence is absent.
    exit /b 42
  )
)

echo AUTOPILOT: P4 independent PASS evidence exists for !RC_SHA!.

rem ------------------------------------------------------------
rem P5: same P4 APK only; no rebuild.
rem Best-effort when adb + Git Bash + suitable emulator/device are present.
rem ------------------------------------------------------------
where adb >nul 2>nul
if errorlevel 1 (
  echo AUTOPILOT_NEXT: P4 PASS durable. adb unavailable; P5 deferred without affecting P4.
  exit /b 0
)

set "BASH="
if exist "%ProgramFiles%\Git\bin\bash.exe" set "BASH=%ProgramFiles%\Git\bin\bash.exe"
if not defined BASH if exist "%ProgramFiles%\Git\usr\bin\bash.exe" set "BASH=%ProgramFiles%\Git\usr\bin\bash.exe"
if not defined BASH (
  echo AUTOPILOT_NEXT: P4 PASS durable. Git Bash unavailable; P5 deferred.
  exit /b 0
)

pushd "%REPO%"
"%BASH%" -lc "bash ci/p5_materialize_remote_p4.sh"
set "P5_RC=!ERRORLEVEL!"
popd
if not "!P5_RC!"=="0" (
  echo AUTOPILOT_NEXT: P4 remains PASS. P5 is not yet PASS on this host; no rebuild performed.
  exit /b 0
)

echo AUTOPILOT: P5 PASS on the same P4 APK hash.

rem ------------------------------------------------------------
rem P6: safe automation only. The canonical P6 script may prove physical
rem device/SIM/install/launch but intentionally cannot auto-claim real carrier
rem SMS acceptance. It will stop at PARTIAL_PASS until that physical gate exists.
rem ------------------------------------------------------------
set "P5_RECEIPT=%REPO%\dist\p5-emulator\P5_RECEIPT.json"
set "P4_APK=%REPO%\dist\p5-p4-input\SOS_CURRENT_TEST.apk"
if not exist "%P5_RECEIPT%" (
  echo AUTOPILOT_NEXT: P5 reported PASS but receipt is missing; P6 not attempted.
  exit /b 0
)
if not exist "%P4_APK%" (
  echo AUTOPILOT_NEXT: P5 reported PASS but exact P4 APK materialization is missing; P6 not attempted.
  exit /b 0
)

pushd "%REPO%"
"%BASH%" -lc "bash ci/p5_to_p6_handoff.sh 'dist/p5-emulator/P5_RECEIPT.json' 'dist/p5-p4-input/SOS_CURRENT_TEST.apk'"
set "P6_RC=!ERRORLEVEL!"
popd

if not "!P6_RC!"=="0" (
  echo AUTOPILOT_NEXT: P6 physical/SIM gate is not complete on this host. No full P6 PASS claimed.
  exit /b 0
)

echo AUTOPILOT_NEXT: P6 script completed its safe automated portion. Carrier/SMS observation remains human-physical by design.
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
