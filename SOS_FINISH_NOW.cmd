@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SOS RAMZOR - FINISH NOW
color 0A

echo =================================================
echo SOS RAMZOR - FINISH NOW
echo Safe frozen RC ^> local P4 ^> same-artifact acceptance
echo =================================================
echo.

powershell.exe -NoProfile -Command "$p=Join-Path (Get-Location) 'docs\SOS_RC_STATE.json'; if(-not (Test-Path $p)){exit 60}; try{$s=Get-Content $p -Raw | ConvertFrom-Json}catch{exit 61}; if($s.status -ne 'FROZEN_ACCEPTED' -or $s.promotionAllowed -ne $true){Write-Host ('SOS FINISH NOW BLOCKED BY RC GATE: ' + $s.status); exit 62}"
if errorlevel 1 (
  echo.
  echo SOS FINISH NOW STOPPED - no FROZEN_ACCEPTED RC is authorized for build.
  echo The management loop must complete candidate eligibility and refreeze first.
  exit /b 62
)

echo [1/4] Running canonical exact-RC local P4 build FIRST...
call "%~dp0SOS_BUILD_LOCAL_WINDOWS.cmd"
set "BUILD_RC=%ERRORLEVEL%"

if not "%BUILD_RC%"=="0" (
  echo.
  echo SOS FINISH NOW STOPPED - NO PASS WAS CLAIMED.
  echo Failure evidence, when produced, is under:
  echo %%USERPROFILE%%\LO_MEHAKIM_SOS_OUTPUT\[exact-sha]
  exit /b %BUILD_RC%
)

echo.
echo [2/4] Running safe post-P4 device bridge when Android is connected...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\post_p4_device_smoke.ps1"
set "DEVICE_RC=%ERRORLEVEL%"
if not "%DEVICE_RC%"=="0" echo Device smoke did not PASS. No SMS was sent and P4 PASS remains valid.

echo.
echo [3/4] Publishing immutable local P4 receipt when Git push is available...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\publish_local_p4_receipt.ps1"
set "RECEIPT_RC=%ERRORLEVEL%"
if not "%RECEIPT_RC%"=="0" echo Receipt publish did not complete. Local P4 PASS remains valid.

echo.
echo [4/4] Starting trusted Windows runner in background for future automatic evidence...
start "SOS runner bootstrap" /min powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\start_sos_ci.ps1"

echo.
echo =================================================
echo SOS P4 PASS - APK + AAB + evidence are ready
echo Device/receipt checks were attempted without blocking P4.
echo =================================================
if exist "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT" start "" explorer.exe "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT"
exit /b 0
