@echo off
setlocal EnableExtensions EnableDelayedExpansion
title SOS RAMZOR - FINISH P5 THEN P6
color 0A

set "EXECROOT=%LOCALAPPDATA%\RamzorSOS"
set "REPO=%EXECROOT%\P5Exec"
set "LOCAL_SEED=%USERPROFILE%\SOS_Ramzor_Build"
set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "BRANCH=candidate/sos-integrated-2026-09-12"
set "OWNED_MARKER=.sos-p5-executor-owned"

if not exist "%EXECROOT%" mkdir "%EXECROOT%"
if exist "%REPO%" if not exist "%REPO%\%OWNED_MARKER%" (
  for /f %%T in ('powershell.exe -NoProfile -Command "Get-Date -Format yyyyMMddHHmmss"') do set "REPO=%EXECROOT%\P5Exec-%%T"
)

echo =================================================
echo SOS RAMZOR - P5 -> P6 ONE CLICK
echo SAME CANONICAL APK - NO REBUILD
echo =================================================
echo.

where git >nul 2>nul
if errorlevel 1 (
  where winget >nul 2>nul
  if errorlevel 1 (
    echo Git is missing and winget is unavailable.
    exit /b 10
  )
  echo Installing Git for Windows...
  winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
  if errorlevel 1 exit /b 11
  set "PATH=%ProgramFiles%\Git\cmd;%ProgramFiles%\Git\bin;%PATH%"
)

git credential-manager configure >nul 2>nul
git config --global credential.gitHubAuthModes browser >nul 2>nul

if not exist "%REPO%\.git" (
  if exist "%LOCAL_SEED%\.git" (
    echo [1/4] Seeding isolated executor from existing local SOS clone...
    git clone --no-hardlinks --branch "%BRANCH%" --single-branch "%LOCAL_SEED%" "%REPO%"
    if errorlevel 1 (
      echo Local seed failed; falling back to private GitHub clone...
      git clone --branch "%BRANCH%" --single-branch "%REMOTE%" "%REPO%"
      if errorlevel 1 exit /b 12
    ) else (
      git -C "%REPO%" remote set-url origin "%REMOTE%"
    )
  ) else (
    echo [1/4] Cloning isolated private SOS executor...
    git clone --branch "%BRANCH%" --single-branch "%REMOTE%" "%REPO%"
    if errorlevel 1 exit /b 12
  )
  >"%REPO%\%OWNED_MARKER%" echo SOS P5 executor-owned directory. Safe for automated controller sync only.
) else (
  if not exist "%REPO%\%OWNED_MARKER%" (
    echo Existing directory is not marked as SOS executor-owned. Refusing destructive sync.
    exit /b 16
  )
  echo [1/4] Existing isolated SOS executor found.
)

echo [2/4] Syncing current controller branch...
git -C "%REPO%" remote set-url origin "%REMOTE%"
git -C "%REPO%" fetch --prune origin "%BRANCH%"
if errorlevel 1 exit /b 13
git -C "%REPO%" checkout -B "%BRANCH%" "origin/%BRANCH%"
if errorlevel 1 exit /b 14
git -C "%REPO%" reset --hard "origin/%BRANCH%"
if errorlevel 1 exit /b 15

echo [2.5/5] Checking for an already-active trusted self-hosted runner...
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$runnerDir=Join-Path $env:USERPROFILE 'sos-ci-runner'; $proc=@(Get-CimInstance Win32_Process -Filter \"Name='Runner.Listener.exe'\" -ErrorAction SilentlyContinue ^| Where-Object { ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($runnerDir,[System.StringComparison]::OrdinalIgnoreCase)) -or ($_.CommandLine -match 'sos-ci') }); $svc=@(Get-Service -ErrorAction SilentlyContinue ^| Where-Object { $_.Name -like 'actions.runner.*sos-ci-*' -and $_.Status -eq 'Running' }); if($proc.Count -gt 0 -or $svc.Count -gt 0){ exit 0 } else { exit 1 }"
if not errorlevel 1 (
  echo Active trusted SOS runner detected.
  echo Canonical GitHub P5 owns the heavy lane; local duplicate forbidden.
  echo No local P5 was started.
  exit /b 41
) else (
  echo No active SOS runner detected. Continuing with direct local P5 only.
)

echo [3/5] Repairing P5-only local prerequisites without rebuilding or accepting Android terms...
set "P5_RUN_STARTED_UTC="
for /f "delims=" %%T in ('powershell.exe -NoProfile -Command "[DateTime]::UtcNow.ToString('o')"') do set "P5_RUN_STARTED_UTC=%%T"
if not defined P5_RUN_STARTED_UTC (
  echo Could not establish the prerequisite evidence window.
  exit /b 31
)
set "P5_PRECHECK_DIR="
for /f "delims=" %%D in ('powershell.exe -NoProfile -Command "$s=Get-Date -Format yyyyMMdd-HHmmss; Join-Path $env:USERPROFILE ('LO_MEHAKIM_SOS_OUTPUT\P5-PRECHECK-' + $s)"') do set "P5_PRECHECK_DIR=%%D"
if not defined P5_PRECHECK_DIR (
  echo Could not establish the prerequisite evidence directory.
  exit /b 31
)
mkdir "%P5_PRECHECK_DIR%\p5" >nul 2>nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\ensure_local_p5_prereqs.ps1" -EvidenceDir "%P5_PRECHECK_DIR%\p5"
if errorlevel 1 (
  echo Local prerequisites are not ready. No P5 PASS was claimed.
  echo Persisting prerequisite diagnostics before exit...
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\persist_p5_runtime_evidence.ps1" -RunStartedUtc "%P5_RUN_STARTED_UTC%" -ExitCode 30
  exit /b 30
)

echo Running the same fail-closed controller preflight used by GitHub P5...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\run_p5_controller_preflight.ps1" -EvidenceDir "%P5_PRECHECK_DIR%\p5"
if errorlevel 1 (
  echo P5 controller preflight failed. No runtime attempt was started.
  echo Persisting preflight diagnostics before exit...
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\persist_p5_runtime_evidence.ps1" -RunStartedUtc "%P5_RUN_STARTED_UTC%" -ExitCode 39
  exit /b 39
)
rmdir /s /q "%P5_PRECHECK_DIR%" >nul 2>nul

echo [4/5] Running P5 on exact promoted APK...
set "P5_RUN_STARTED_UTC="
for /f "delims=" %%T in ('powershell.exe -NoProfile -Command "[DateTime]::UtcNow.ToString('o')"') do set "P5_RUN_STARTED_UTC=%%T"
if not defined P5_RUN_STARTED_UTC (
  echo Could not establish the current-run P5 evidence window.
  exit /b 31
)
call "%REPO%\SOS_P5_RUN_NOW.cmd"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo P5 is not complete. No PASS was claimed.
  echo Persisting current-run diagnostics before exit...
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\persist_p5_runtime_evidence.ps1" -RunStartedUtc "%P5_RUN_STARTED_UTC%" -ExitCode "%RC%"
  echo Evidence remains under:
  echo %USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT
  exit /b %RC%
)

echo [4.5/5] Persisting exact-APK P5 runtime evidence for hash-bound visual review...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\persist_p5_runtime_evidence.ps1" -RunStartedUtc "%P5_RUN_STARTED_UTC%" -ExitCode 0 -RuntimePendingVisual
if errorlevel 1 (
  echo P5 runtime succeeded, but durable runtime-evidence persistence failed.
  echo No final P5 PASS claimed. P6 and API36 remain locked.
  exit /b 42
)
echo.
echo =================================================
echo P5 RUNTIME PASS - VISUAL REVIEW PACKAGE PERSISTED
echo SAME CANONICAL APK - NO REBUILD
echo P6/API36 remain locked until FINAL P5 visual contract PASS.
echo =================================================
exit /b 0

rem Final P6/API36 continuation is intentionally unreachable until a reviewed
rem P5_VISUAL_REVIEW.json is validated against the same runtime evidence.
echo [5/5] FINAL P5 PASS confirmed. Locating P6 handoff...
set "P6CMD="
for /f "delims=" %%F in ('powershell.exe -NoProfile -Command "$s=[DateTime]::Parse($env:P5_RUN_STARTED_UTC).ToUniversalTime(); $r=Get-ChildItem -LiteralPath (Join-Path $env:USERPROFILE 'LO_MEHAKIM_SOS_OUTPUT') -Directory -Filter 'P5-*' -ErrorAction SilentlyContinue ^| Where-Object { $_.LastWriteTimeUtc -ge $s.AddSeconds(-5) } ^| Sort-Object LastWriteTimeUtc -Descending; foreach($d in $r){$p=Join-Path $d.FullName 'P6_HANDOFF\RUN_P6_PHYSICAL.cmd'; if((Test-Path $p) -and ((Get-Item $p).LastWriteTimeUtc -ge $s.AddSeconds(-5))){Write-Output $p; break}}"') do (
  set "P6CMD=%%F"
)

if not defined P6CMD (
  echo P5 PASS exists, but no current-run P6 handoff launcher was found. Stale handoffs are rejected.
  exit /b 20
)

echo.
echo P5 PASS.
echo P6 handoff ready on the SAME APK.
echo !P6CMD!
echo.

for %%D in ("!P6CMD!") do set "P6HANDOFF=%%~dpD"
set "API36_RUNNER=%REPO%\tools\run_api36_same_apk_windows.ps1"
set "API36_APK=!P6HANDOFF!SOS_CURRENT_TEST.apk"

if exist "%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe" set "PATH=%LOCALAPPDATA%\Android\Sdk\platform-tools;%PATH%"
where adb >nul 2>nul
if errorlevel 1 (
  echo No adb-visible physical device is available right now.
  echo P6 handoff is prepared; no P6 PASS claimed.
  echo Continuing immediately with API36 same-APK compatibility instead of stopping...
  call :RUN_API36
  exit /b !ERRORLEVEL!
)

set "PHYS="
for /f "tokens=1,2" %%A in ('adb devices') do (
  if "%%B"=="device" (
    for /f "delims=" %%Q in ('adb -s %%A shell getprop ro.kernel.qemu 2^>nul') do (
      if not "%%Q"=="1" set "PHYS=%%A"
    )
  )
)

if not defined PHYS (
  echo No authorized physical Android device detected.
  echo P6 handoff is prepared; no P6 PASS claimed.
  echo Continuing immediately with API36 same-APK compatibility instead of stopping...
  call :RUN_API36
  exit /b !ERRORLEVEL!
)

echo Physical Android detected: !PHYS!
echo Starting P6 physical preflight on the SAME APK.
call "!P6CMD!"
set "P6RC=!ERRORLEVEL!"
if not "!P6RC!"=="0" exit /b !P6RC!

echo.
echo P6 PASS path completed. Continuing with API36 same-APK compatibility...
call :RUN_API36
exit /b !ERRORLEVEL!

:RUN_API36
if not exist "!API36_RUNNER!" (
  echo API36 runner missing. P5/P6 evidence is preserved; API36 not executed.
  exit /b 60
)
if not exist "!API36_APK!" (
  echo Exact handoff APK missing. API36 cannot run.
  exit /b 61
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "!API36_RUNNER!" -P5Dir "!P6HANDOFF!" -Apk "!API36_APK!"
set "API36RC=!ERRORLEVEL!"
if "!API36RC!"=="0" (
  echo API36 automated runtime evidence completed on the SAME APK.
  echo Visual review/final API36 receipt may still remain before release PASS.
) else (
  echo API36 automated runtime stopped with code !API36RC!. No API36 PASS was claimed.
)
exit /b !API36RC!
