param()
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$Source=Split-Path -Parent $PSScriptRoot
$Data=Join-Path $env:LOCALAPPDATA 'DaniDinV101\data'
try {
  & powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Source 'SETUP_WINDOWS.ps1') -NoLaunch
  if ($LASTEXITCODE -ne 0) { throw 'Engine installation failed; see installation.log in the data directory.' }
  # Never select a random newest GUID folder; use the exact receipt from THIS successful setup.
  $StageFile=Join-Path $Data 'WINDOWS_STAGED_INSTALL.json'
  if (-not (Test-Path -LiteralPath $StageFile -PathType Leaf)) { throw 'SETUP_STAGE_RECEIPT_MISSING' }
  $Stage=Get-Content -LiteralPath $StageFile -Raw | ConvertFrom-Json
  if ($Stage.status -cne 'LOCAL_SETUP_PASS' -or $Stage.version -cne '101.0.7') { throw 'SETUP_STAGE_RECEIPT_INVALID' }
  if ($Stage.device_sid -cne [Security.Principal.WindowsIdentity]::GetCurrent().User.Value) { throw 'SETUP_STAGE_WRONG_USER' }
  $Versions=Join-Path $env:LOCALAPPDATA 'DaniDinV101\versions'
  $VersionsCanonical=[IO.Path]::GetFullPath($Versions)
  $App=[IO.Path]::GetFullPath([string]$Stage.app_dir)
  if (-not $App.StartsWith($VersionsCanonical+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {
    throw 'SETUP_STAGE_APP_OUTSIDE_ALLOWED_VERSIONS'
  }
  if (-not (Test-Path -LiteralPath $App -PathType Container)) { throw 'SETUP_STAGE_APP_MISSING' }
  $Python=Join-Path $App '.venv\Scripts\python.exe'
  if ([string]$Stage.runtime_python -ine $Python) { throw 'STAGED_PYTHON_IDENTITY_MISMATCH' }
  if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STAGED_PYTHON_MISSING' }
  $Connect=Join-Path $App 'connection\connect.py'
  $Gateway=Join-Path $App 'connection\gateway.py'
  & $Python $Connect --app-dir $App --data-dir $Data
  if ($LASTEXITCODE -ne 0) { throw 'Local MCP connection test failed' }
  & $Python $Connect --app-dir $App --data-dir $Data --http-check *> $null
  if ($LASTEXITCODE -ne 0) {
    $out=Join-Path $Data 'gateway.stdout.log';$err=Join-Path $Data 'gateway.stderr.log'
    $GatewayProcess=Start-Process -FilePath $Python -ArgumentList @(('"'+$Gateway+'"'),'--app-dir',('"'+$App+'"'),'--data-dir',('"'+$Data+'"')) -RedirectStandardOutput $out -RedirectStandardError $err -WindowStyle Hidden -PassThru
    $Ready=$false
    for ($i=0;$i -lt 15;$i++) {
      Start-Sleep -Milliseconds 500
      & $Python $Connect --app-dir $App --data-dir $Data --http-check *> $null
      if ($LASTEXITCODE -eq 0) { $Ready=$true; break }
      if ($GatewayProcess.HasExited) { break }
    }
    if (-not $Ready) {
      if (-not $GatewayProcess.HasExited) { Stop-Process -Id $GatewayProcess.Id }
      throw ('HTTP connection failed. See '+$err)
    }
  }
  $TaskName='DaniDinV101-Gateway-'+$env:USERNAME
  $Identity=[Security.Principal.WindowsIdentity]::GetCurrent().Name
  $GatewayArguments='"'+$Gateway+'" --app-dir "'+$App+'" --data-dir "'+$Data+'"'
  $Action=New-ScheduledTaskAction -Execute $Python -Argument $GatewayArguments -WorkingDirectory $App
  $Trigger=New-ScheduledTaskTrigger -AtLogOn -User $Identity
  $Principal=New-ScheduledTaskPrincipal -UserId $Identity -LogonType Interactive -RunLevel Limited
  $Settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit (New-TimeSpan -Days 0)
  . (Join-Path $App 'scripts\WindowsTaskCutover.ps1')
  $CreateGatewayTask={
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Principal $Principal -Settings $Settings -Force -ErrorAction Stop | Out-Null
  }.GetNewClosure()
  $GatewayTask=Install-VerifiedDaniTask -TaskName $TaskName -BackupDirectory (Join-Path $Data 'task-backups') -ExpectedExecutable $Python -ExpectedArguments $GatewayArguments -ExpectedWorkingDirectory $App -RegisterCandidate $CreateGatewayTask
  $Autostart=$GatewayTask.status
  [ordered]@{status=$Autostart;task_backup=$GatewayTask.backup;windows_execution='OBSERVED_DURING_THIS_LOCAL_INSTALL_ONLY';autostart_started_verified=$false} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Data 'GATEWAY_STARTUP_RECEIPT.json') -Encoding UTF8
  # Reject a stale gateway listening on 7476: a successful HTTP response alone can be from an old version.
  $PortOwner=Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort 7476 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $PortOwner) { throw 'GATEWAY_PORT_NOT_LISTENING' }
  $GatewayOwner=Get-CimInstance Win32_Process -Filter ('ProcessId='+$PortOwner.OwningProcess) -ErrorAction Stop
  if (-not $GatewayOwner -or -not $GatewayOwner.CommandLine -or
      $GatewayOwner.CommandLine.IndexOf($Gateway,[StringComparison]::OrdinalIgnoreCase) -lt 0) {
    throw 'GATEWAY_PORT_OWNED_BY_UNKNOWN_OR_OLD_PROCESS'
  }
  Write-Host 'LOCAL MCP checks and gateway process identity verified. Cloud ChatGPT is NOT connected.'
  Write-Host ('MCP client configuration: '+(Join-Path $Data 'mcp-client.json'))
  Write-Host ('Connection receipt: '+(Join-Path $Data 'HTTP_CONNECTION_RECEIPT.json'))
  # Owner's personal Chrome must never be invoked by the installer.
  $ExistingEnginePort=Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort 7475 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($ExistingEnginePort) {
    $EngineOwner=Get-CimInstance Win32_Process -Filter ('ProcessId='+$ExistingEnginePort.OwningProcess) -ErrorAction Stop
    if (-not $EngineOwner -or -not $EngineOwner.CommandLine -or
        $EngineOwner.CommandLine.IndexOf($App,[StringComparison]::OrdinalIgnoreCase) -lt 0) {
      throw 'ENGINE_PORT_7475_OLD_OR_UNKNOWN_PROCESS: no blind process termination.'
    }
  }
  & $Python (Join-Path $App 'scripts\desktop_launcher.py') --no-browser
  exit $LASTEXITCODE
} catch {
  Write-Host ('INSTALL/CONNECTION FAILED: '+$_.Exception.Message)
  exit 1
}
