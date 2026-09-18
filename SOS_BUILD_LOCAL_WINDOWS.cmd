@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

set "SOS_GRADLE_USER_HOME=%LOCALAPPDATA%\RamzorSOS\gradle-user-home"
if not exist "%SOS_GRADLE_USER_HOME%" mkdir "%SOS_GRADLE_USER_HOME%" >nul 2>nul
> "%SOS_GRADLE_USER_HOME%\gradle.properties" echo org.gradle.caching=false
>>"%SOS_GRADLE_USER_HOME%\gradle.properties" echo org.gradle.daemon=false
set "GRADLE_USER_HOME=%SOS_GRADLE_USER_HOME%"

powershell.exe -NoProfile -Command "$p=Join-Path (Get-Location) 'docs\SOS_RC_STATE.json'; if(-not (Test-Path $p)){exit 60}; try{$s=Get-Content $p -Raw | ConvertFrom-Json}catch{exit 61}; if($s.status -ne 'FROZEN_ACCEPTED_P4_OPEN' -or $s.promotionAllowed -ne $false -or -not $s.currentRc -or $s.nextGate -ne 'P4_CANONICAL_BUILD_AND_INDEPENDENT_ARTIFACT_VERIFICATION'){Write-Host ('SOS LOCAL P4 BLOCKED BY RC GATE: ' + $s.status); exit 62}"
if errorlevel 1 (
  echo SOS LOCAL P4 STOPPED - no frozen accepted P4-open RC is authorized for build.
  exit /b 62
)

if /I not "%SOS_PREFLIGHT_VALIDATED%"=="1" goto :standalone

set "PREF_REF=%SOS_PREFLIGHT_RC_REF%"
set "PREF_SHA=%SOS_PREFLIGHT_RC_SHA%"
set "PREF_TREE=%SOS_PREFLIGHT_RC_TREE%"
if not defined PREF_REF goto :standalone
if not defined PREF_SHA goto :standalone
if not defined PREF_TREE goto :standalone

powershell.exe -NoProfile -Command "$r='%PREF_REF%';$s='%PREF_SHA%';$t='%PREF_TREE%'; if($r -notmatch '^build/sos-rc-[0-9-]+-[0-9a-f]{40}$' -or $s -notmatch '^[0-9a-f]{40}$' -or $t -notmatch '^[0-9a-f]{40}$' -or -not $r.EndsWith($s)){exit 2}"
if errorlevel 1 (
  echo SOS PREVALIDATED P4 FAIL: invalid same-run ref/SHA/tree contract.
  exit /b 31
)

git cat-file -e "%PREF_SHA%^{commit}" 2>nul
if errorlevel 1 (
  echo SOS PREVALIDATED P4 FAIL: exact RC commit object is not present locally.
  exit /b 32
)
for /f %%T in ('git rev-parse "%PREF_SHA%^{tree}"') do set "LOCAL_TREE=%%T"
if /I not "!LOCAL_TREE!"=="%PREF_TREE%" (
  echo SOS PREVALIDATED P4 FAIL: root tree mismatch.
  exit /b 33
)

set "WT=%TEMP%\sos-p4-%PREF_SHA:~0,12%"
set "OUT=%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT\%PREF_SHA%"
if exist "%WT%" (
  git worktree remove --force "%WT%" >nul 2>nul
  if exist "%WT%" rmdir /s /q "%WT%"
)
git worktree add --detach "%WT%" "%PREF_SHA%"
if errorlevel 1 (
  echo SOS PREVALIDATED P4 FAIL: unable to create detached exact-RC worktree.
  exit /b 34
)

echo Reusing same-run validated RC preflight. No duplicate remote fetch.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%WT%\tools\local_p4_windows.ps1" -Worker -ExpectedRef "%PREF_REF%" -ExpectedSha "%PREF_SHA%" -OutputRoot "%OUT%"
set "RC=%ERRORLEVEL%"
git worktree remove --force "%WT%" >nul 2>nul
if exist "%WT%" rmdir /s /q "%WT%"
if not "%RC%"=="0" (
  echo.
  echo SOS LOCAL P4 FAILED. Same-run preflight was reused; no PASS was claimed.
  exit /b %RC%
)
echo.
echo SOS LOCAL P4 PASS. APK/AAB and evidence are under %OUT%
exit /b 0

:standalone
echo No same-run preflight token found; using standalone fresh-sync safety path.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\local_p4_windows.ps1"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo SOS LOCAL P4 FAILED. See the error above; no PASS was claimed.
  exit /b %RC%
)
echo.
echo SOS LOCAL P4 PASS. APK/AAB and evidence are under %%USERPROFILE%%\LO_MEHAKIM_SOS_OUTPUT\[exact-sha]
exit /b 0
