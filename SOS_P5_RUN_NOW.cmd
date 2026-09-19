@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title SOS RAMZOR - P5 SAME APK
echo =================================================
echo SOS P5 - SAME CANONICAL APK - NO REBUILD
echo =================================================
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\run_p5_from_p4_windows.ps1"
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
  echo P5 PASS - preparing P6 same-APK handoff automatically...
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\prepare_p6_physical_handoff.ps1"
  set "P6PREP=!ERRORLEVEL!"
  if "!P6PREP!"=="0" (
    echo P6 HANDOFF READY - no P6 PASS claimed until physical SIM/carrier acceptance.
  ) else (
    echo P5 PASS is preserved, but P6 handoff preparation needs review.
  )
) else (
  echo P5 stopped with code %RC%. Evidence remains under %%USERPROFILE%%\LO_MEHAKIM_SOS_OUTPUT.
)
exit /b %RC%
