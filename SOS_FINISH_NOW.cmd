@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SOS RAMZOR - FINISH NOW
color 0A

echo =================================================
echo SOS RAMZOR - FINISH NOW
echo Frozen RC ^> local P4 ^> remote no-rebuild verification
echo =================================================
echo.

powershell.exe -NoProfile -Command "$p=Join-Path (Get-Location) 'docs\SOS_RC_STATE.json'; if(-not (Test-Path $p)){exit 60}; try{$s=Get-Content $p -Raw | ConvertFrom-Json}catch{exit 61}; if($s.status -ne 'FROZEN_ACCEPTED_P4_OPEN' -or $s.promotionAllowed -ne $false -or -not $s.currentRc -or $s.nextGate -ne 'P4_CANONICAL_BUILD_AND_INDEPENDENT_ARTIFACT_VERIFICATION'){Write-Host ('SOS FINISH NOW BLOCKED BY RC GATE: ' + $s.status); exit 62}"
if errorlevel 1 (
  echo.
  echo SOS FINISH NOW STOPPED - no frozen accepted P4-open RC is authorized for build.
  exit /b 62
)

echo [1/5] Running canonical exact-RC local P4 build...
call "%~dp0SOS_BUILD_LOCAL_WINDOWS.cmd"
set "BUILD_RC=%ERRORLEVEL%"
if not "%BUILD_RC%"=="0" (
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\publish_local_p4_failure.ps1" -OriginalExitCode %BUILD_RC%
  echo.
  echo SOS FINISH NOW STOPPED - BUILD DID NOT PASS. NO P4 PASS WAS CLAIMED.
  echo Failure evidence was preserved locally and publication was attempted without binaries.
  exit /b %BUILD_RC%
)

echo.
echo [2/5] Publishing immutable APK/AAB evidence and verifying it by fresh remote retrieval...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\publish_verify_local_p4.ps1"
set "VERIFY_RC=%ERRORLEVEL%"
if not "%VERIFY_RC%"=="0" (
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\publish_local_p4_failure.ps1" -OriginalExitCode %VERIFY_RC%
  echo.
  echo SOS FINISH NOW STOPPED - INDEPENDENT ARTIFACT VERIFICATION DID NOT PASS.
  echo The local build is preserved, but P4 PASS is NOT claimed.
  exit /b %VERIFY_RC%
)

echo.
echo [3/5] Publishing compact immutable local P4 receipt...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\publish_local_p4_receipt.ps1"
set "RECEIPT_RC=%ERRORLEVEL%"
if not "%RECEIPT_RC%"=="0" echo Receipt mirror did not complete; independently verified artifact evidence remains authoritative.

echo.
echo [4/5] Running safe post-P4 device smoke when Android is connected...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\post_p4_device_smoke.ps1"
set "DEVICE_RC=%ERRORLEVEL%"
if not "%DEVICE_RC%"=="0" echo Device smoke did not PASS. No SMS was sent and P4 PASS remains valid.

echo.
echo [5/5] Starting trusted Windows runner in background for future evidence...
start "SOS runner bootstrap" /min powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\start_sos_ci.ps1"

echo.
echo =================================================
echo SOS P4 PASS - APK + AAB + independent evidence verified
echo Same frozen source SHA. No rebuild substitution.
echo =================================================
if exist "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT" start "" explorer.exe "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT"
exit /b 0
