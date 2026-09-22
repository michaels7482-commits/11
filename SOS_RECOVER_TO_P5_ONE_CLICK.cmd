@echo off
setlocal EnableExtensions
title SOS - Recover Windows to P5

net session >nul 2>&1
if not "%ERRORLEVEL%"=="0" (
  powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b 0
)

set "SOSROOT=%LOCALAPPDATA%\RamzorSOSControl"
set "LOGROOT=%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT\control-plane"
if not exist "%SOSROOT%" mkdir "%SOSROOT%"
if not exist "%LOGROOT%" mkdir "%LOGROOT%"

copy /Y "%~f0" "%SOSROOT%\SOS_RECOVER_TO_P5_ONE_CLICK.cmd" >nul 2>&1

echo [%date% %time%] START >> "%LOGROOT%\SOS_RECOVER_TO_P5.log"

reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v SOSRemoteDesktopCommander /t REG_SZ /d "powershell.exe -NoProfile -WindowStyle Hidden -Command \"npx @wonderwhy-er/desktop-commander@latest remote\"" /f >nul
start "" /min powershell.exe -NoExit -NoProfile -ExecutionPolicy Bypass -Command "npx @wonderwhy-er/desktop-commander@latest remote"

schtasks.exe /Create /TN "SOS Recovery Control" /SC ONLOGON /TR "\"%SOSROOT%\SOS_RECOVER_TO_P5_ONE_CLICK.cmd\" --resume" /RL HIGHEST /F >nul 2>&1

powershell.exe -NoProfile -Command "$c=Get-CimInstance Win32_Processor|Select-Object -First 1; if($c.VirtualizationFirmwareEnabled){exit 0}else{exit 72}"
if "%ERRORLEVEL%"=="72" (
  echo [%date% %time%] FIRMWARE_NOT_ENABLED >> "%LOGROOT%\SOS_RECOVER_TO_P5.log"
  exit /b 72
)

bcdedit /set hypervisorlaunchtype auto >nul 2>&1
dism.exe /Online /Enable-Feature /FeatureName:HypervisorPlatform /All /NoRestart >nul 2>&1

set "EMU=%LOCALAPPDATA%\Android\Sdk\emulator\emulator.exe"
if not exist "%EMU%" (
  echo [%date% %time%] ANDROID_EMULATOR_MISSING "%EMU%" >> "%LOGROOT%\SOS_RECOVER_TO_P5.log"
  exit /b 74
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
  "$e='%EMU%'; $o=(& $e -accel-check 2^>^&1|Out-String).Trim(); $c=$LASTEXITCODE; Add-Content -LiteralPath '%LOGROOT%\SOS_RECOVER_TO_P5.log' -Value ('ACCEL_CHECK exit='+$c+' '+$o); $neg=$o -match '(?i)(not\s+installed|not\s+usable|not\s+available|not\s+supported|failed|failure|error|disabled|requires|missing)'; $pos=($c -eq 0) -and (-not $neg) -and ($o -match '(?i)((WHPX|AEHD|GVM).*installed\s+and\s+usable|accel(eration)?.*(OK|usable|ready)|hypervisor.*usable)'); if($pos){exit 0}else{exit 75}"

if "%ERRORLEVEL%"=="0" goto ACCEL_READY

reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\RunOnce" /v SOSRecoveryResume /t REG_SZ /d "\"%SOSROOT%\SOS_RECOVER_TO_P5_ONE_CLICK.cmd\" --resume" /f >nul
echo [%date% %time%] WHPX_REBOOT_REQUIRED >> "%LOGROOT%\SOS_RECOVER_TO_P5.log"
shutdown.exe /r /t 90 /c "SOS: enabling Android hardware acceleration. Recovery resumes automatically."
exit /b 73

:ACCEL_READY
echo [%date% %time%] ACCELERATION_READY >> "%LOGROOT%\SOS_RECOVER_TO_P5.log"

set "RUNNER=%USERPROFILE%\sos-ci-runner"
if exist "%RUNNER%\.runner" (
  powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
    "$r=[IO.Path]::GetFullPath('%RUNNER%'); $s=Get-CimInstance Win32_Service -ErrorAction SilentlyContinue|?{$_.Name -like 'actions.runner.*' -and $_.PathName -and $_.PathName.IndexOf($r,[StringComparison]::OrdinalIgnoreCase)-ge 0}|Select-Object -First 1; if($s){try{Set-Service $s.Name -StartupType Automatic}catch{}; try{Start-Service $s.Name}catch{}; exit 0}; $p=@(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue|?{$_.Name -like 'Runner.Listener*' -and $_.ExecutablePath -and $_.ExecutablePath.StartsWith($r,[StringComparison]::OrdinalIgnoreCase)}); if($p.Count -eq 0 -and (Test-Path '%RUNNER%\run.cmd')){Start-Process '%RUNNER%\run.cmd' -WorkingDirectory '%RUNNER%' -WindowStyle Minimized}; exit 0"
) else (
  echo [%date% %time%] SOS_RUNNER_REGISTRATION_MISSING >> "%LOGROOT%\SOS_RECOVER_TO_P5.log"
)

echo [%date% %time%] RECOVERY_READY_REMOTE_RUNNER >> "%LOGROOT%\SOS_RECOVER_TO_P5.log"
exit /b 0
