@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SOS RAMZOR - CURRENT CANONICAL RELEASE PATH
echo =================================================
echo SOS RAMZOR - P4 IS CLOSED/PASS
echo CURRENT RELEASE PATH: P5 SAME APK -^> P6 PHYSICAL SAME APK
echo NO P4 REBUILD / NO CODESPACES FAILOVER / NO LEGACY CHAIN
echo =================================================
echo.
call "%~dp0SOS_FINISH_P5_P6_ONE_CLICK.cmd"
exit /b %ERRORLEVEL%
