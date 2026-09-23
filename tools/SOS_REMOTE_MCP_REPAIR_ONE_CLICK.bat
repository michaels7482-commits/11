@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title SOS Remote MCP Repair - One Click

set "PKG=@wonderwhy-er/desktop-commander@0.2.51"
set "BASE=%LOCALAPPDATA%\ChatGPTRemoteAlwaysOnline"
set "WATCH=%BASE%\remote_mcp_single_agent.ps1"
set "LAUNCH=%BASE%\launch_remote_mcp_single.cmd"
set "LOG=%BASE%\remote_mcp_repair.log"
set "TASK=ChatGPT Remote Canonical"
set "RUNKEY=HKCU\Software\Microsoft\Windows\CurrentVersion\Run"
set "RUNNAME=ChatGPTRemoteCanonical"
set "BACKUP_DIR=D:\SHMIDT_BACKUP_LATEST_FROM_CHAT"
set "BACKUP_FILE=%BACKUP_DIR%\SOS_REMOTE_MCP_REPAIR_ONE_CLICK.bat"

net session >nul 2>&1
if not "%errorlevel%"=="0" (
  powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

if not exist "%BASE%" mkdir "%BASE%" >nul 2>&1
if not exist "%BACKUP_DIR%" mkdir "%BACKUP_DIR%" >nul 2>&1
copy /Y "%~f0" "%BACKUP_FILE%" >nul 2>&1
echo [%date% %time%] START > "%LOG%"

set "NPM="
set "NPX="
for %%P in ("%ProgramFiles%\nodejs\npm.cmd" "%APPDATA%\npm\npm.cmd" "%LOCALAPPDATA%\Programs\nodejs\npm.cmd") do (
  if not defined NPM if exist "%%~P" set "NPM=%%~P"
)
for %%P in ("%ProgramFiles%\nodejs\npx.cmd" "%APPDATA%\npm\npx.cmd" "%LOCALAPPDATA%\Programs\nodejs\npx.cmd") do (
  if not defined NPX if exist "%%~P" set "NPX=%%~P"
)
if not defined NPM for /f "delims=" %%P in ('where npm.cmd 2^>nul') do if not defined NPM set "NPM=%%P"
if not defined NPX for /f "delims=" %%P in ('where npx.cmd 2^>nul') do if not defined NPX set "NPX=%%P"
if not defined NPM goto :NODE_MISSING
if not defined NPX goto :NODE_MISSING

call "%NPM%" install -g %PKG% >> "%LOG%" 2>&1
if errorlevel 1 goto :INSTALL_FAIL
call "%NPM%" list -g @wonderwhy-er/desktop-commander --depth=0 >> "%LOG%" 2>&1
if errorlevel 1 goto :VERIFY_FAIL

schtasks /Delete /TN "ChatGPT Remote Always Online - Startup" /F >nul 2>&1
schtasks /Delete /TN "ChatGPT Remote Always Online - Logon" /F >nul 2>&1
schtasks /Delete /TN "ChatGPT Remote SelfHeal - Logon" /F >nul 2>&1
schtasks /Delete /TN "ChatGPT Remote SelfHeal - Rescue" /F >nul 2>&1
schtasks /Delete /TN "%TASK%" /F >nul 2>&1
reg delete "%RUNKEY%" /v ChatGPTRemoteSelfHeal /f >nul 2>&1
reg delete "%RUNKEY%" /v ChatGPTRemoteCanonical /f >nul 2>&1

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
"$ErrorActionPreference='SilentlyContinue';" ^
"$ps=Get-CimInstance Win32_Process | Where-Object {($_.CommandLine -match 'remote_(self_heal|watchdog|single_agent|mcp_single_agent)\.ps1') -or (($_.CommandLine -match 'desktop-commander') -and ($_.CommandLine -match '(^|\s)remote(\s|$)'))};" ^
"foreach($x in $ps){ try { & taskkill.exe /PID $x.ProcessId /T /F | Out-Null } catch {} }"
timeout /t 3 /nobreak >nul

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
"$code=@'
$ErrorActionPreference='SilentlyContinue'
$ProgressPreference='SilentlyContinue'
$Base=Join-Path $env:LOCALAPPDATA 'ChatGPTRemoteAlwaysOnline'
$Log=Join-Path $Base 'remote_mcp_agent.log'
$Package='@wonderwhy-er/desktop-commander@0.2.51'
New-Item -ItemType Directory -Force -Path $Base | Out-Null
function Log([string]$m){ try { Add-Content -LiteralPath $Log -Value ('{0:o} {1}' -f [DateTime]::Now,$m) } catch {} }
$created=$false
$mutex=New-Object System.Threading.Mutex($true,'Global\ChatGPTRemoteCanonicalSingleAgent',[ref]$created)
if(-not $created){ Log 'duplicate-watchdog-exit'; exit 0 }
function Resolve-Npx {
  foreach($p in @((Join-Path $env:ProgramFiles 'nodejs\npx.cmd'),(Join-Path $env:APPDATA 'npm\npx.cmd'),(Join-Path $env:LOCALAPPDATA 'Programs\nodejs\npx.cmd'))){ if($p -and (Test-Path $p)){ return $p } }
  $g=Get-Command npx.cmd -ErrorAction SilentlyContinue
  if($g){ return $g.Source }
  return $null
}
function Stop-RemoteAgents {
  $ps=Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {($_.CommandLine -match 'desktop-commander') -and ($_.CommandLine -match '(^|\s)remote(\s|$)')}
  foreach($x in $ps){ try { & taskkill.exe /PID $x.ProcessId /T /F | Out-Null } catch {} }
}
Log 'remote-mcp-watchdog-start'
Stop-RemoteAgents
Start-Sleep -Seconds 2
while($true){
  $npx=Resolve-Npx
  if(-not $npx){ Log 'npx-not-found'; Start-Sleep -Seconds 20; continue }
  try {
    $cmd='""{0}" -y {1} remote >> "{2}" 2>&1"' -f $npx,$Package,$Log
    $p=Start-Process -FilePath 'cmd.exe' -ArgumentList @('/d','/s','/c',$cmd) -WindowStyle Hidden -PassThru
    Log ('remote-agent-start wrapper-pid=' + $p.Id)
    try { $p.WaitForExit() } catch {}
    Log ('remote-agent-exit=' + $p.ExitCode)
  } catch { Log ('remote-agent-error=' + $_.Exception.Message) }
  Start-Sleep -Seconds 8
}
'@; Set-Content -LiteralPath '%WATCH%' -Value $code -Encoding UTF8"
if not exist "%WATCH%" goto :WATCH_FAIL

(
  echo @echo off
  echo start "" /min powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "%WATCH%"
  echo exit /b 0
) > "%LAUNCH%"

schtasks /Create /TN "%TASK%" /SC ONLOGON /DELAY 0000:08 /TR "\"%LAUNCH%\"" /RL HIGHEST /F >> "%LOG%" 2>&1
reg add "%RUNKEY%" /v "%RUNNAME%" /t REG_SZ /d "\"%LAUNCH%\"" /f >> "%LOG%" 2>&1
call "%LAUNCH%"
timeout /t 12 /nobreak >nul

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
"$w=@(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {$_.CommandLine -match 'remote_mcp_single_agent\.ps1'});" ^
"$r=@(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {($_.CommandLine -match 'desktop-commander') -and ($_.CommandLine -match '(^|\s)remote(\s|$)')});" ^
"Add-Content -LiteralPath '%LOG%' -Value ('QC watchdog=' + $w.Count + ' remoteProcesses=' + $r.Count);" ^
"if($w.Count -lt 1){exit 31}"
if errorlevel 1 goto :QC_FAIL

echo [%date% %time%] PASS>> "%LOG%"
echo SOS REMOTE MCP REPAIR PASS
timeout /t 5 /nobreak >nul
exit /b 0

:NODE_MISSING
echo [%date% %time%] FAIL node/npm/npx missing>> "%LOG%"
pause
exit /b 10
:INSTALL_FAIL
echo [%date% %time%] FAIL npm global install>> "%LOG%"
pause
exit /b 20
:VERIFY_FAIL
echo [%date% %time%] FAIL npm global verification>> "%LOG%"
pause
exit /b 21
:WATCH_FAIL
echo [%date% %time%] FAIL watchdog creation>> "%LOG%"
pause
exit /b 22
:QC_FAIL
echo [%date% %time%] FAIL watchdog QC>> "%LOG%"
pause
exit /b 31
