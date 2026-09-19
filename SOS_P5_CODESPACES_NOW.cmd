@echo off
setlocal
cd /d "%~dp0"
title SOS RAMZOR - CANONICAL FINISH PATH
echo =================================================
echo SOS RAMZOR - CURRENT CANONICAL FINISH PATH
echo CODESPACES IS NOT THE ACTIVE P5 EXECUTOR.
echo P4 IS CLOSED/PASS. CONTINUING WITH LOCAL P5 THEN P6.
echo SAME CANONICAL APK - NO REBUILD
echo =================================================
echo.
call "%~dp0SOS_FINISH_P5_P6_ONE_CLICK.cmd"
exit /b %ERRORLEVEL%
