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
  echo P5 RUNTIME PASS - exact APK verified.
  echo HASH-BOUND VISUAL REVIEW PACKAGE READY.
  echo P6/API36 stay locked until FINAL P5 visual contract PASS.
) else (
  echo P5 stopped with code %RC%. Evidence remains under %%USERPROFILE%%\LO_MEHAKIM_SOS_OUTPUT.
)
exit /b %RC%
