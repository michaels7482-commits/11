param([switch]$NoLaunch, [switch]$Offline)
$ErrorActionPreference='Stop'
$Root=$PSScriptRoot
$Data=Join-Path $env:LOCALAPPDATA 'DaniDinV101\data'
New-Item -ItemType Directory -Force -Path $Data | Out-Null
$Log=Join-Path $Data 'installation.log'
function Find-Python {
  $launcher=Get-Command py.exe -ErrorAction SilentlyContinue
  if ($launcher) {
    $p=& $launcher.Source -3.12 -c 'import sys; print(sys.executable)' 2>$null
    if ($LASTEXITCODE -eq 0 -and $p -and (Test-Path -LiteralPath $p)) { return [string]$p }
  }
  $candidates=@((Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'))
  $pc=Get-Command python.exe -ErrorAction SilentlyContinue
  if ($pc) { $candidates+= $pc.Source }
  foreach ($p in $candidates) {
    if (Test-Path -LiteralPath $p) {
      & $p -c 'import sys; assert sys.version_info >= (3,12)' *> $null
      if ($LASTEXITCODE -eq 0) { return [string]$p }
    }
  }
  return $null
}
$exitCode=1
Start-Transcript -Path $Log -Append | Out-Null
try {
  $Python=Find-Python
  if (-not $Python) {
    if ($Offline) { throw 'Python 3.12+ is absent. Offline mode cannot download Python.' }
    $winget=Get-Command winget.exe -ErrorAction SilentlyContinue
    if (-not $winget) { throw 'Python and winget are absent. Install Python 3.12 from python.org, then run START_HERE_WINDOWS.cmd again.' }
    & $winget.Source install --id Python.Python.3.12 --exact --source winget --scope user --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw ('Python installation failed: '+$LASTEXITCODE) }
    $Python=Find-Python
    if (-not $Python) { throw 'Python installed but not detected. Restart this installer.' }
  }
  # Install to a new persistent version, preserving older versions and databases.
  $InstallRoot=Join-Path $env:LOCALAPPDATA ('DaniDinV101\versions\101.0.7-'+[guid]::NewGuid().ToString('N'))
  New-Item -ItemType Directory -Force -Path $InstallRoot | Out-Null
  Get-ChildItem -LiteralPath $Root -Force | Where-Object { $_.Name -notin @('.venv','data','.git','__pycache__') } | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination $InstallRoot -Recurse
  }
  $Root=$InstallRoot
  Set-Location -LiteralPath $Root
  $env:DANI_DATA_DIR=$Data
  $env:DANI_MODELS=''
  $env:DANI_EMBEDDING_MODEL=''
  $env:PYTHONUTF8='1'
  $arguments=@((Join-Path $Root 'scripts\assistant_setup.py'),'--data-dir',$Data)
  if ($Offline) { $arguments+='--offline' }
  & $Python @arguments
  if ($LASTEXITCODE -ne 0) { throw ('Setup failed: '+$LASTEXITCODE) }
  $receipt=Get-Content -LiteralPath (Join-Path $Data 'SETUP_RECEIPT.json') -Raw | ConvertFrom-Json
  if ($receipt.status -ne 'LOCAL_SETUP_PASS') { throw 'Setup receipt does not confirm success.' }
  # One OS startup task runs the existing five scheduler loops; no duplicate tasks per loop.
  $TaskName='DaniDinV101-'+$env:USERNAME
  $TaskXml=Join-Path $Root 'config\services\startup.xml'
  $TaskStatus='NOT_REGISTERED'
  try {
    & (Join-Path $Root '.venv\Scripts\python.exe') (Join-Path $Root 'scripts\generate_service.py') --format windows-task --output $TaskXml --data-dir $Data
    if ($LASTEXITCODE -ne 0) { throw 'Startup definition generation failed' }
    & schtasks.exe /Query /TN $TaskName *> $null
    if ($LASTEXITCODE -eq 0) { $TaskStatus='EXISTING_NOT_REPLACED' }
    else {
      & schtasks.exe /Create /TN $TaskName /XML $TaskXml
      if ($LASTEXITCODE -ne 0) { throw 'Startup task registration failed' }
      & schtasks.exe /Query /TN $TaskName *> $null
      if ($LASTEXITCODE -ne 0) { throw 'Startup task readback failed' }
      $TaskStatus='REGISTERED_NOT_YET_EXECUTED'
    }
  } catch { Write-Host ('Startup task pending: '+$_.Exception.Message) }
  $receipt | Add-Member -NotePropertyName autostart -NotePropertyValue $TaskStatus -Force
  $receipt | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath (Join-Path $Data 'SETUP_RECEIPT.json') -Encoding UTF8
  Write-Host ('Startup: '+$TaskStatus)
  Write-Host 'Dani-Din is installed locally. Desktop/laptop hardware matching is not required.'
  Write-Host ('Receipt: '+(Join-Path $Data 'SETUP_RECEIPT.json'))
  $exitCode=0
} catch {
  Write-Host ('INSTALL FAILED: '+$_.Exception.Message)
  Write-Host ('Diagnostic log: '+$Log)
} finally { Stop-Transcript | Out-Null }
if ($exitCode -eq 0 -and -not $NoLaunch) {
  & (Join-Path $Root '.venv\Scripts\python.exe') (Join-Path $Root 'scripts\desktop_launcher.py')
  $exitCode=$LASTEXITCODE
}
exit $exitCode
