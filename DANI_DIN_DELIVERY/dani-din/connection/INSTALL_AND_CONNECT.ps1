param()
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$Source=Split-Path -Parent $PSScriptRoot
$Data=Join-Path $env:LOCALAPPDATA 'DaniDinV101\data'
try {
  & powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Source 'SETUP_WINDOWS.ps1') -NoLaunch
  if ($LASTEXITCODE -ne 0) { throw 'Engine installation failed; see installation.log in the data directory.' }
  $Versions=Join-Path $env:LOCALAPPDATA 'DaniDinV101\versions'
  $Installed=Get-ChildItem -LiteralPath $Versions -Directory | Sort-Object CreationTimeUtc -Descending | Select-Object -First 1
  if (-not $Installed) { throw 'Installed version is missing' }
  $App=$Installed.FullName
  $Python=Join-Path $App '.venv\Scripts\python.exe'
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
  $Autostart='NOT_REGISTERED'
  try {
    $TaskName='DaniDinV101-Gateway-'+$env:USERNAME
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) { $Autostart='EXISTING_NOT_REPLACED' }
    else {
      $Identity=[Security.Principal.WindowsIdentity]::GetCurrent().Name
      $Action=New-ScheduledTaskAction -Execute $Python -Argument ('"'+$Gateway+'" --app-dir "'+$App+'" --data-dir "'+$Data+'"') -WorkingDirectory $App
      $Trigger=New-ScheduledTaskTrigger -AtLogOn -User $Identity
      $Principal=New-ScheduledTaskPrincipal -UserId $Identity -LogonType Interactive -RunLevel Limited
      $Settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit (New-TimeSpan -Days 0)
      Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Principal $Principal -Settings $Settings | Out-Null
      if (-not (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue)) { throw 'Task readback failed' }
      $Autostart='REGISTERED_NOT_YET_EXECUTED'
    }
  } catch { Write-Host ('Gateway autostart pending: '+$_.Exception.Message) }
  [ordered]@{status=$Autostart;windows_execution='OBSERVED_DURING_THIS_LOCAL_INSTALL_ONLY'} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Data 'GATEWAY_STARTUP_RECEIPT.json') -Encoding UTF8
  Write-Host 'LOCAL CONNECTION VERIFIED. Cloud ChatGPT is not connected until its HTTPS connector is configured.'
  Write-Host ('MCP client configuration: '+(Join-Path $Data 'mcp-client.json'))
  Write-Host ('Connection receipt: '+(Join-Path $Data 'HTTP_CONNECTION_RECEIPT.json'))
  & $Python (Join-Path $App 'scripts\desktop_launcher.py')
  exit $LASTEXITCODE
} catch {
  Write-Host ('INSTALL/CONNECTION FAILED: '+$_.Exception.Message)
  exit 1
}
