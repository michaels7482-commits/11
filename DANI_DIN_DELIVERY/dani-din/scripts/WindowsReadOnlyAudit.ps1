# V101 Windows preflight inventory — intentionally READ-ONLY.
# Run in Windows PowerShell 5.1. Does not install, stop, alter, download,
# register tasks, modify Defender, write files, open browsers or use network.
# A source inspection aid, NOT an install/anti-malware certification.
[CmdletBinding()]
param(
  [string]$DataDir = (Join-Path $env:LOCALAPPDATA 'DaniDinV101\data')
)
$ErrorActionPreference = 'Stop'
$warnings = New-Object 'System.Collections.Generic.List[string]'
$tasks = New-Object 'System.Collections.Generic.List[object]'
$ports = New-Object 'System.Collections.Generic.List[object]'
$reparse = New-Object 'System.Collections.Generic.List[object]'

function Get-AttrSafe([string]$Value) {
  try {
    if (-not [IO.File]::Exists($Value) -and -not [IO.Directory]::Exists($Value)) {
      return 'NOT_FOUND'
    }
    return ([IO.File]::GetAttributes($Value)).ToString()
  } catch { return ('UNKNOWN: ' + $_.Exception.GetType().Name) }
}
function Inspect-PathChain([string]$Value) {
  $full = [IO.Path]::GetFullPath($Value)
  $root = [IO.Path]::GetPathRoot($full)
  $cursor = $root
  foreach ($part in $full.Substring($root.Length).Split([IO.Path]::DirectorySeparatorChar)) {
    if (-not $part) { continue }
    $cursor = Join-Path $cursor $part
    $attr = Get-AttrSafe $cursor
    if ($attr -match 'ReparsePoint|UNKNOWN') {
      $script:reparse.Add([pscustomobject]@{ path=$cursor; attributes=$attr })
    }
  }
}
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$versions = Join-Path $env:LOCALAPPDATA 'DaniDinV101\versions'
Inspect-PathChain $DataDir
Inspect-PathChain $versions
$receiptFiles = @('SETUP_RECEIPT.json','WINDOWS_STAGED_INSTALL.json',
                  'GATEWAY_STARTUP_RECEIPT.json','HTTP_CONNECTION_RECEIPT.json')
$receipts = foreach ($name in $receiptFiles) {
  $file = Join-Path $DataDir $name
  if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
    [pscustomobject]@{name=$name; state='MISSING'; sha256=$null; valid_json=$false}
    continue
  }
  $digest = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
  $valid = $false
  try {
    $null = [IO.File]::ReadAllText($file,[Text.Encoding]::UTF8) | ConvertFrom-Json
    $valid = $true
  } catch { $warnings.Add('INVALID_RECEIPT_JSON: ' + $name) }
  [pscustomobject]@{name=$name; state='PRESENT'; sha256=$digest; valid_json=$valid}
}
$taskNames = @('DaniDinV101-' + $env:USERNAME,
               'DaniDinV101-Gateway-' + $env:USERNAME)
foreach ($taskName in $taskNames) {
  try {
    $found = @(Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue)
    if ($found.Count -eq 0) {
      $tasks.Add([pscustomobject]@{name=$taskName; state='NOT_REGISTERED'})
      continue
    }
    foreach ($task in $found) {
      $actions = @($task.Actions)
      $taskInfo = $null
      try { $taskInfo = Get-ScheduledTaskInfo -InputObject $task -ErrorAction Stop } catch {
        $warnings.Add('TASK_INFO_UNAVAILABLE: ' + $taskName)
      }
      $scope = if ($task.TaskPath -eq '\' -and $actions.Count -eq 1) {'EXPECTED_SCOPE'} else {'UNEXPECTED_SCOPE'}
      $principal = [string]$task.Principal.UserId
      if (-not $principal) { $warnings.Add('TASK_PRINCIPAL_EMPTY: ' + $taskName) }
      $tasks.Add([pscustomobject]@{
        name=$taskName; task_path=$task.TaskPath; scope=$scope;
        principal=$principal; state=[string]$task.State;
        action_count=$actions.Count;
        actions=@($actions | ForEach-Object {
          [pscustomobject]@{ executable=[string]$_.Execute;
            arguments=[string]$_.Arguments; working_dir=[string]$_.WorkingDirectory }
        }); last_run=$taskInfo.LastRunTime;
        last_result=$taskInfo.LastTaskResult
      })
      if ($scope -ne 'EXPECTED_SCOPE') { $warnings.Add('TASK_SCOPE_MISMATCH: ' + $taskName) }
    }
  } catch {
    $warnings.Add('TASK_INVENTORY_UNAVAILABLE: ' + $taskName)
  }
}
foreach ($port in @(7475,7476)) {
  try {
    $listeners = @(Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
    if ($listeners.Count -eq 0) {
      $ports.Add([pscustomobject]@{port=$port; state='NOT_LISTENING'})
      continue
    }
    foreach ($listener in $listeners) {
      $process = $null
      try { $process = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $listener.OwningProcess) -ErrorAction Stop } catch {
        $warnings.Add('PORT_PROCESS_IDENTITY_NOT_AVAILABLE: ' + $port)
      }
      # Do not emit full CommandLine: it can contain passwords/tokens.
      $lineHash = $null
      if ($process -and $process.CommandLine) {
        $bytes = [Text.Encoding]::UTF8.GetBytes([string]$process.CommandLine)
        $hash = [Security.Cryptography.SHA256]::Create()
        try { $lineHash = [BitConverter]::ToString($hash.ComputeHash($bytes)).Replace('-','') }
        finally { $hash.Dispose() }
      }
      $ports.Add([pscustomobject]@{
        port=$port; state='LISTENING'; pid=$listener.OwningProcess;
        executable_path=$process.ExecutablePath; commandline_sha256=$lineHash;
        creation_date=$process.CreationDate
      })
    }
  } catch { $warnings.Add('PORT_INVENTORY_UNAVAILABLE: ' + $port) }
}
$backupBase = Join-Path $DataDir 'snapshots'
$db = Join-Path $DataDir 'dani.db'
$state = [ordered]@{
  report='DANI_DIN_WINDOWS_READONLY_AUDIT'
  scope='LOCAL_READ_ONLY_NO_INSTALL_NO_DEFENDER_CHANGE'
  observed_utc=[DateTime]::UtcNow.ToString('o')
  hostname=$env:COMPUTERNAME
  user_sid=$identity.User.Value
  operating_system=[Environment]::OSVersion.VersionString
  data_directory=$DataDir
  data_attributes=(Get-AttrSafe $DataDir)
  database_present=(Test-Path -LiteralPath $db -PathType Leaf)
  wal_present=(Test-Path -LiteralPath ($db+'-wal') -PathType Leaf)
  shm_present=(Test-Path -LiteralPath ($db+'-shm') -PathType Leaf)
  snapshot_dir_present=(Test-Path -LiteralPath $backupBase -PathType Container)
  backup_validity='NOT_ASSESSED'
  receipts=@($receipts)
  scheduled_tasks=@($tasks.ToArray())
  listening_ports=@($ports.ToArray())
  reparse_points=@($reparse.ToArray())
  warnings=@($warnings.ToArray())
  install_gate='NOT_AUTHORIZED_BY_THIS_AUDIT'
  endpoint_malware_status='NOT_ASSESSED'
}
$state | ConvertTo-Json -Depth 10
