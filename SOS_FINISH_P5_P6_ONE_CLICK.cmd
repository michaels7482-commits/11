@echo off
setlocal EnableExtensions EnableDelayedExpansion
title SOS RAMZOR - FINISH P5 THEN P6
color 0A

set "REPO=%USERPROFILE%\SOS_Ramzor_Build"
set "REMOTE=https://github.com/michaels7482-commits/11.git"
set "BRANCH=candidate/sos-integrated-2026-09-12"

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
  echo [1/4] Cloning private SOS controller...
  if exist "%REPO%" rmdir /s /q "%REPO%"
  git clone --branch "%BRANCH%" --single-branch "%REMOTE%" "%REPO%"
  if errorlevel 1 exit /b 12
) else (
  echo [1/4] Existing SOS controller found.
)

echo [2/4] Syncing current controller branch...
git -C "%REPO%" remote set-url origin "%REMOTE%"
git -C "%REPO%" fetch --prune origin "%BRANCH%"
if errorlevel 1 exit /b 13
git -C "%REPO%" checkout -B "%BRANCH%" "origin/%BRANCH%"
if errorlevel 1 exit /b 14
git -C "%REPO%" reset --hard "origin/%BRANCH%"
if errorlevel 1 exit /b 15

echo [3/4] Running P5 on exact promoted APK...
call "%REPO%\SOS_P5_RUN_NOW.cmd"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo P5 is not complete. No PASS was claimed.
  echo Evidence remains under:
  echo %USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT
  exit /b %RC%
)

echo [4/4] P5 PASS confirmed by local controller. Locating P6 handoff...
set "P6CMD="
for /f "delims=" %%F in ('powershell.exe -NoProfile -Command "$r=Get-ChildItem -LiteralPath (Join-Path $env:USERPROFILE 'LO_MEHAKIM_SOS_OUTPUT') -Directory -Filter 'P5-*' -ErrorAction SilentlyContinue ^| Sort-Object LastWriteTimeUtc -Descending; foreach($d in $r){$p=Join-Path $d.FullName 'P6_HANDOFF\RUN_P6_PHYSICAL.cmd'; if(Test-Path $p){Write-Output $p; break}}"') do (
  set "P6CMD=%%F"
)

if not defined P6CMD (
  echo P5 PASS exists, but P6 handoff launcher was not found.
  exit /b 20
)

echo.
echo P5 PASS.
echo P6 handoff ready on the SAME APK.
echo !P6CMD!
echo.

where adb >nul 2>nul
if errorlevel 1 (
  echo No adb-visible physical device is available right now.
  echo P6 handoff is prepared; no P6 PASS claimed.
  exit /b 0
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
  exit /b 0
)

echo Physical Android detected: !PHYS!
echo Starting P6 physical preflight on the SAME APK.
call "!P6CMD!"
exit /b %ERRORLEVEL%
