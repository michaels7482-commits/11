@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SOS RAMZOR - FULL CHAIN P4 TO P6
color 0A

echo =================================================
echo SOS RAMZOR - FULL CHAIN
echo P4 build/evidence ^> P5 emulator core ^> physical baseline ^> P6 handoff
echo =================================================
echo.

echo [1/4] Exact-RC P4 + safe device baseline...
call "%~dp0SOS_FINISH_NOW.cmd"
set "P4RC=%ERRORLEVEL%"
if not "%P4RC%"=="0" (
  echo FULL_CHAIN_STOP: P4 did not PASS. No later gate is claimed.
  exit /b %P4RC%
)

echo.
echo [2/4] Running provider-neutral P5 automated core when one emulator is available...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\run_p5_emulator_if_available.ps1"
set "P5CORE=%ERRORLEVEL%"
if not "%P5CORE%"=="0" (
  echo P5_AUTOMATED_CORE_FAILED: P4 remains valid; full P5/P6 are not claimed.
  exit /b %P5CORE%
)

echo.
echo [3/4] Preparing fail-closed physical P6 handoff when a verified physical baseline exists...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\prepare_p6_physical_handoff.ps1"
set "P6PREP=%ERRORLEVEL%"
if not "%P6PREP%"=="0" (
  echo P6_HANDOFF_NOT_READY: earlier PASS evidence remains valid; P6 is not claimed.
  echo The chain continues automatically when exact physical baseline evidence exists.
  exit /b 0
)

echo.
echo [4/4] Opening the exact evidence folder...
if exist "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT" start "" explorer.exe "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT"

echo =================================================
echo FULL CHAIN PREPARED THROUGH P6 HANDOFF
echo Full P5 waits only for explicit remaining oracles in its receipt.
echo P6 PASS still requires real Android + SIM/carrier acceptance.
echo =================================================
exit /b 0
