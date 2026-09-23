param(
  [switch]$InstallTask,
  [int]$WatchSeconds = 0
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$LogRoot=Join-Path $env:USERPROFILE 'LO_MEHAKIM_SOS_OUTPUT\control-plane'
New-Item -ItemType Directory -Force -Path $LogRoot | Out-Null
$Log=Join-Path $LogRoot 'SOS_WINDOWS_CONTROL_PLANE.log'
$RunnerBootstrap=Join-Path $RepoRoot 'tools\setup_self_hosted_runner.ps1'
$VirtualizationRepair=Join-Path $RepoRoot 'tools\diagnose_and_repair_windows_virtualization.ps1'

$MutexName='Local\SOSWindowsControlPlane'
$CreatedNew=$false
$Mutex=New-Object System.Threading.Mutex($false,$MutexName,[ref]$CreatedNew)
if(-not $Mutex.WaitOne(0)){
  Write-Host 'SOS_WINDOWS_CONTROL_PLANE_ALREADY_RUNNING'
  exit 0
}
$DeviceState=Join-Path $env:USERPROFILE '.desktop-commander-device\device.json'
$DcConfig=Join-Path $env:USERPROFILE '.claude-server-commander\config.json'
$FixedRemoteRoot=Join-Path $env:LOCALAPPDATA 'RamzorSOS\DesktopCommanderFixed'
$FixedRemoteEntry=Join-Path $FixedRemoteRoot 'node_modules\@wonderwhy-er\desktop-commander\dist\index.js'

function Log([string]$Message){
  $line="{0} {1}" -f ([DateTime]::UtcNow.ToString('o')),$Message
  Add-Content -LiteralPath $Log -Value $line -Encoding UTF8
  Write-Host $line
}

function Test-JsonFile([string]$Path){
  if(-not (Test-Path -LiteralPath $Path)){ return $true }
  try { Get-Content -Raw -LiteralPath $Path | ConvertFrom-Json | Out-Null; return $true }
  catch { return $false }
}

function Ensure-RemoteAgent {
  $owned=@(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    $_.CommandLine -and
    $_.CommandLine -match '@wonderwhy-er[\\/]desktop-commander' -and
    $_.CommandLine -match '\\bremote\\b'
  })

  # v0.2.51 can report a false-green remote presence when the local executor
  # is not actually reachable. Multiple remote agents also race the shared
  # config.json. Recover fail-closed to exactly one owned remote process.
  $configValid=Test-JsonFile $DcConfig
  if((-not $configValid) -or $owned.Count -gt 1){
    Log "REMOTE_AGENT_RECOVERY configValid=$([int]$configValid) count=$($owned.Count)"
    foreach($p in $owned){
      try { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue } catch {}
    }
    Start-Sleep -Seconds 2
    if(-not $configValid){
      $backup="$DcConfig.bad.$([DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss'))"
      Move-Item -LiteralPath $DcConfig -Destination $backup -Force
      Log "REMOTE_CONFIG_RECOVERED invalid config moved to $backup"
    }
    $owned=@()
  }

  if($owned.Count -eq 1){
    Log "REMOTE_AGENT_READY pid=$($owned[0].ProcessId)"
    return $true
  }

  if(-not (Test-Path -LiteralPath $DeviceState)){
    Log 'REMOTE_AGENT_NOT_PAIRED device.json missing; refusing unattended browser pairing.'
    return $false
  }

  $stdout=Join-Path $LogRoot 'desktop-commander.stdout.log'
  $stderr=Join-Path $LogRoot 'desktop-commander.stderr.log'
  if(Test-Path -LiteralPath $FixedRemoteEntry){
    $node=Get-Command node.exe -ErrorAction SilentlyContinue
    if(-not $node){ $node=Get-Command node -ErrorAction SilentlyContinue }
    if(-not $node){
      Log 'REMOTE_AGENT_BLOCKED node not found for fixed build'
      return $false
    }
    Start-Process -FilePath $node.Source -ArgumentList @($FixedRemoteEntry,'remote') -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    Log 'REMOTE_AGENT_LAUNCH fixed-upstream-readiness-build'
  } else {
    $npx=(Get-Command npx.cmd -ErrorAction SilentlyContinue)
    if(-not $npx){ $npx=(Get-Command npx -ErrorAction SilentlyContinue) }
    if(-not $npx){
      Log 'REMOTE_AGENT_BLOCKED npx not found'
      return $false
    }
    Start-Process -FilePath $npx.Source -ArgumentList @('@wonderwhy-er/desktop-commander@0.2.51','remote') -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    Log 'REMOTE_AGENT_LAUNCH npm-0.2.51-fallback'
  }
  Start-Sleep -Seconds 8

  $owned=@(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    $_.CommandLine -and
    $_.CommandLine -match '@wonderwhy-er[\\/]desktop-commander' -and
    $_.CommandLine -match '\\bremote\\b'
  })
  if($owned.Count -eq 1 -and (Test-JsonFile $DcConfig)){
    Log "REMOTE_AGENT_STARTED pid=$($owned[0].ProcessId)"
    return $true
  }

  Log "REMOTE_AGENT_START_FAILED count=$($owned.Count) configValid=$([int](Test-JsonFile $DcConfig))"
  return $false
}

function Ensure-AndroidAcceleration {
  if(-not (Test-Path -LiteralPath $VirtualizationRepair)){
    Log "ACCEL_DIAGNOSTIC_MISSING $VirtualizationRepair"
    return $false
  }

  $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
  $principal=New-Object Security.Principal.WindowsPrincipal($identity)
  $isAdmin=$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

  if($isAdmin){
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $VirtualizationRepair -ApplyWindowsFixes
  } else {
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $VirtualizationRepair
  }
  $code=$LASTEXITCODE

  if($code -eq 0){
    Log 'ANDROID_ACCEL_READY verified emulator -accel-check'
    return $true
  }
  if($code -eq 73){
    Log 'ANDROID_ACCEL_REBOOT_REQUIRED WHPX repair applied; runner remains intentionally offline until reboot+recheck.'
    return $false
  }
  if($code -eq 72){
    Log 'ANDROID_ACCEL_FIRMWARE_BLOCKED unexpected regression; do not start runner.'
    return $false
  }
  if($code -eq 74){
    Log 'ANDROID_ACCEL_EMULATOR_MISSING; do not start runner.'
    return $false
  }
  if($code -eq 75){
    Log "ANDROID_ACCEL_WINDOWS_REPAIR_NEEDED admin=$([int]$isAdmin); do not start runner."
    return $false
  }

  Log "ANDROID_ACCEL_INCONCLUSIVE exit=$code; do not start runner."
  return $false
}

function Ensure-SosRunner {
  if(-not (Test-Path -LiteralPath $RunnerBootstrap)){
    Log "RUNNER_BOOTSTRAP_MISSING $RunnerBootstrap"
    return $false
  }

  $resolvedRunner=Join-Path $env:USERPROFILE 'sos-ci-runner'
  $services=@(Get-CimInstance Win32_Service -ErrorAction SilentlyContinue | Where-Object {
    $_.Name -like 'actions.runner.*' -and $_.PathName -and
    $_.PathName.IndexOf($resolvedRunner,[System.StringComparison]::OrdinalIgnoreCase) -ge 0
  })

  if($services.Count -gt 0){
    $name=[string]$services[0].Name
    try { Set-Service -Name $name -StartupType Automatic -ErrorAction Stop } catch {}
    try { Start-Service -Name $name -ErrorAction SilentlyContinue } catch {}
    $svc=Get-Service -Name $name -ErrorAction SilentlyContinue
    if($svc -and $svc.Status -eq 'Running'){
      Log "SOS_RUNNER_READY service=$name"
      return $true
    }
  }

  $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
  $principal=New-Object Security.Principal.WindowsPrincipal($identity)
  if($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $RunnerBootstrap -InstallAsService
    if($LASTEXITCODE -eq 0){
      Log 'SOS_RUNNER_BOOTSTRAP_PASS'
      return $true
    }
    Log "SOS_RUNNER_BOOTSTRAP_FAIL exit=$LASTEXITCODE"
    return $false
  }

  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $RunnerBootstrap
  if($LASTEXITCODE -eq 0){
    Log 'SOS_RUNNER_INTERACTIVE_PASS'
    return $true
  }
  Log "SOS_RUNNER_INTERACTIVE_FAIL exit=$LASTEXITCODE"
  return $false
}

function Ensure-UserControlAutostart {
  $runKey='HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
  $command='powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -WatchSeconds -1'
  New-Item -Path $runKey -Force | Out-Null
  New-ItemProperty -Path $runKey -Name 'SOSWindowsControlPlane' -PropertyType String -Value $command -Force | Out-Null
  Log 'CONTROL_USER_AUTOSTART_READY HKCU Run'
}

function Install-ControlTask {
  Ensure-UserControlAutostart
  $taskName='SOS Windows Control Plane'
  $cmd="powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$PSCommandPath`" -WatchSeconds -1"
  try {
    # When this installer is elevated, persist the control plane with highest
    # privileges so future logons can repair WHPX/runner state without another
    # manual elevation. HKCU remains the non-admin fallback.
    schtasks.exe /Create /TN $taskName /SC ONLOGON /TR $cmd /RL HIGHEST /F | Out-Null
    if($LASTEXITCODE -eq 0){
      Log "CONTROL_TASK_INSTALLED name=$taskName runlevel=HIGHEST"
    } else {
      Log "CONTROL_TASK_INSTALL_WARN exit=$LASTEXITCODE; HKCU fallback remains active."
    }
  } catch {
    Log "CONTROL_TASK_INSTALL_WARN $($_.Exception.Message); HKCU fallback remains active."
  }
}

if($InstallTask){ Install-ControlTask }

$forever=($WatchSeconds -lt 0)
$deadline=if($forever){ [DateTime]::MaxValue }elseif($WatchSeconds -gt 0){ [DateTime]::UtcNow.AddSeconds($WatchSeconds) }else{ [DateTime]::UtcNow }
do {
  $remote=Ensure-RemoteAgent
  $accel=Ensure-AndroidAcceleration
  $runner=$false
  if($accel){
    $runner=Ensure-SosRunner
  } else {
    Log 'SOS_RUNNER_HELD acceleration not yet proven usable; preserving queued P5 from avoidable failure.'
  }

  if($remote -and $accel -and $runner){ Log 'CONTROL_PLANE_READY remote=1 accel=1 runner=1' }
  else { Log "CONTROL_PLANE_DEGRADED remote=$([int]$remote) accel=$([int]$accel) runner=$([int]$runner)" }

  if($WatchSeconds -eq 0){ break }
  Start-Sleep -Seconds 30
} while($forever -or [DateTime]::UtcNow -lt $deadline)
