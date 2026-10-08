param([switch]$NoLaunch, [switch]$Offline, [switch]$AuditOnly)
$ErrorActionPreference='Stop'
$Root=$PSScriptRoot
# SAFE MODE: report only. No data directory creation, installations or startup changes.
if ($AuditOnly) {
  & powershell.exe -NoLogo -NoProfile -File (Join-Path $Root 'scripts\WindowsReadOnlyAudit.ps1')
  exit $LASTEXITCODE
}
$Data=Join-Path $env:LOCALAPPDATA 'DaniDinV101\data'
New-Item -ItemType Directory -Force -Path $Data | Out-Null
$Log=Join-Path $Data 'installation.log'
# Only one installer may modify this user's shared database/receipts at a time.
$MutexName='Local\DaniDinV101-Setup-'+[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$SetupMutex=[Threading.Mutex]::new($false,$MutexName)
if (-not $SetupMutex.WaitOne(0)) { $SetupMutex.Dispose(); throw 'SETUP_ALREADY_RUNNING: wait for the existing setup to finish.' }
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
$TranscriptStarted=$false
try {
  Start-Transcript -Path $Log -Append | Out-Null
  $TranscriptStarted=$true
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
  $RuntimePython=Join-Path $Root '.venv\Scripts\python.exe'
  & $RuntimePython (Join-Path $Root 'scripts\generate_service.py') --format windows-task --output $TaskXml --data-dir $Data
  if ($LASTEXITCODE -ne 0) { throw 'Startup definition generation failed' }
  [xml]$Definition=Get-Content -LiteralPath $TaskXml -Raw
  $NS=[Xml.XmlNamespaceManager]::new($Definition.NameTable)
  $NS.AddNamespace('t','http://schemas.microsoft.com/windows/2004/02/mit/task')
  $CommandNode=$Definition.SelectSingleNode('//t:Actions/t:Exec/t:Command',$NS)
  $ArgumentsNode=$Definition.SelectSingleNode('//t:Actions/t:Exec/t:Arguments',$NS)
  $WorkdirNode=$Definition.SelectSingleNode('//t:Actions/t:Exec/t:WorkingDirectory',$NS)
  if (-not $CommandNode -or -not $ArgumentsNode -or -not $WorkdirNode) { throw 'INVALID_GENERATED_STARTUP_XML' }
  if ($CommandNode.InnerText -ine $RuntimePython -or $WorkdirNode.InnerText -ine $Root) { throw 'STARTUP_XML_TARGET_MISMATCH' }
  . (Join-Path $Root 'scripts\WindowsTaskCutover.ps1')
  $CreateRuntimeTask = {
    & schtasks.exe /Create /F /TN $TaskName /XML $TaskXml | Out-Null
    if ($LASTEXITCODE -ne 0) { throw ('TASK_CREATE_FAILED: '+$LASTEXITCODE) }
  }.GetNewClosure()
  $TaskParams=@{
    TaskName=$TaskName; BackupDirectory=(Join-Path $Data 'task-backups');
    ExpectedExecutable=$RuntimePython; ExpectedArguments=$ArgumentsNode.InnerText;
    ExpectedWorkingDirectory=$Root; RegisterCandidate=$CreateRuntimeTask
  }
  $RuntimeTask=Install-VerifiedDaniTask @TaskParams
  $TaskStatus=$RuntimeTask.status
  # A registered task is NOT a live runtime or a post-login VERIFIED_PASS.
  $receipt | Add-Member -NotePropertyName autostart -NotePropertyValue $TaskStatus -Force
  $receipt | Add-Member -NotePropertyName task_backup -NotePropertyValue $RuntimeTask.backup -Force
  $receipt | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath (Join-Path $Data 'SETUP_RECEIPT.json') -Encoding UTF8
  $Staged=[ordered]@{
    status='LOCAL_SETUP_PASS'; version='101.0.7'; app_dir=$Root; runtime_python=$RuntimePython;
    task_name=$TaskName; task_status=$TaskStatus; task_backup=$RuntimeTask.backup;
    device_sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;
    generated_utc=[DateTime]::UtcNow.ToString('o')
  }
  $Staged | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $Data 'WINDOWS_STAGED_INSTALL.json') -Encoding UTF8
  Write-Host ('Startup: '+$TaskStatus)
  Write-Host 'Local setup and scheduled-task action readback completed; runtime and device deployment still require verification.'
  Write-Host ('Receipt: '+(Join-Path $Data 'SETUP_RECEIPT.json'))
  $exitCode=0
} catch {
  Write-Host ('INSTALL FAILED: '+$_.Exception.Message)
  Write-Host ('Diagnostic log: '+$Log)
} finally {
  if ($TranscriptStarted) { Stop-Transcript | Out-Null }
  $SetupMutex.ReleaseMutex()
  $SetupMutex.Dispose()
}
if ($exitCode -eq 0 -and -not $NoLaunch) {
  & (Join-Path $Root '.venv\Scripts\python.exe') (Join-Path $Root 'scripts\desktop_launcher.py') --no-browser
  $exitCode=$LASTEXITCODE
}
exit $exitCode
