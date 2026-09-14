@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SOS RAMZOR - FULL CHAIN P4 TO P6
color 0A

echo =================================================
echo SOS RAMZOR - FULL CHAIN
echo P4 build/evidence ^> device baseline ^> P6 handoff
echo =================================================
echo.

echo [1/3] Exact-RC P4 + safe device baseline...
call "%~dp0SOS_FINISH_NOW.cmd"
set "P4RC=%ERRORLEVEL%"
if not "%P4RC%"=="0" (
  echo FULL_CHAIN_STOP: P4 did not PASS. No later gate is claimed.
  exit /b %P4RC%
)

echo.
echo [2/3] Preparing fail-closed physical P6 handoff when a verified physical baseline exists...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\prepare_p6_physical_handoff.ps1"
set "P6PREP=%ERRORLEVEL%"
if not "%P6PREP%"=="0" (
  echo P6_HANDOFF_NOT_READY: P4 remains valid; P6 is not claimed.
  echo The chain will continue automatically once exact physical baseline evidence exists.
  exit /b 0
)

echo.
echo [3/3] Opening the exact evidence folder...
if exist "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT" start "" explorer.exe "%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT"

echo =================================================
echo FULL CHAIN PREPARED THROUGH P6 HANDOFF
echo P6 PASS still requires real Android + SIM/carrier acceptance.
echo =================================================
exit /b 0
