# Safe, reversible scheduled-task cutover for the owned Dani-Din user tasks.
# Imported by Windows installers; never operate on arbitrary Windows tasks.
Set-StrictMode -Version Latest

function Install-VerifiedDaniTask {
  [CmdletBinding()]
  param(
    [Parameter(Mandatory)][string]$TaskName,
    [Parameter(Mandatory)][string]$BackupDirectory,
    [Parameter(Mandatory)][string]$ExpectedExecutable,
    [Parameter(Mandatory)][string]$ExpectedArguments,
    [Parameter(Mandatory)][string]$ExpectedWorkingDirectory,
    [Parameter(Mandatory)][scriptblock]$RegisterCandidate
  )
  $ErrorActionPreference = 'Stop'
  $allowedName = ('DaniDinV101-' + $env:USERNAME)
  $allowedGateway = ('DaniDinV101-Gateway-' + $env:USERNAME)
  if ($TaskName -cne $allowedName -and $TaskName -cne $allowedGateway) {
    throw 'TASK_SCOPE_REJECTED: this helper only manages the current user Dani-Din tasks.'
  }
  if (-not (Test-Path -LiteralPath $ExpectedExecutable -PathType Leaf)) { throw 'TASK_PYTHON_MISSING' }
  if (-not (Test-Path -LiteralPath $ExpectedWorkingDirectory -PathType Container)) { throw 'TASK_WORKDIR_MISSING' }
  $canonicalExe = [IO.Path]::GetFullPath($ExpectedExecutable)
  $canonicalDir = [IO.Path]::GetFullPath($ExpectedWorkingDirectory)
  $versionsRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'DaniDinV101\versions'))
  if (-not $canonicalExe.StartsWith($versionsRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase) -or
      -not $canonicalDir.StartsWith($versionsRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'TASK_TARGET_OUTSIDE_OWNED_VERSION_ROOT'
  }
  function Get-DaniTaskSnapshot([string]$Name) {
    $matches = @(Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue)
    if (-not $matches.Count) { return $null }
    if ($matches.Count -ne 1 -or $matches[0].TaskPath -cne '\') {
      throw 'TASK_PATH_OR_DUPLICATE_SCOPE_REJECTED'
    }
    $task = $matches[0]
    $owner = [Security.Principal.WindowsIdentity]::GetCurrent()
    $allowedOwners = @($owner.Name, $owner.User.Value, $env:USERNAME, ('.\' + $env:USERNAME))
    if ($task.Principal.UserId -and $task.Principal.UserId -notin $allowedOwners) {
      throw 'TASK_PRINCIPAL_OWNER_MISMATCH'
    }
    $action = @($task.Actions)
    if ($action.Count -ne 1) { throw 'TASK_ACTION_COUNT_NOT_ONE' }
    return [pscustomobject]@{
      Execute = [string]$action[0].Execute
      Arguments = [string]$action[0].Arguments
      WorkingDirectory = [string]$action[0].WorkingDirectory
    }
  }
  function Same-DaniAction($Snapshot) {
    return ($null -ne $Snapshot -and
      $Snapshot.Execute -ieq $canonicalExe -and
      $Snapshot.Arguments -ceq $ExpectedArguments -and
      $Snapshot.WorkingDirectory -ieq $canonicalDir)
  }
  $before = Get-DaniTaskSnapshot $TaskName
  if (Same-DaniAction $before) {
    return [pscustomobject]@{status='EXISTING_ACTION_VERIFIED_NOT_STARTED'; backup='NOT_NEEDED'}
  }
  $oldXml = $null
  $backupFile = $null
  if ($null -ne $before) {
    New-Item -ItemType Directory -Force -Path $BackupDirectory | Out-Null
    $oldXml = Export-ScheduledTask -TaskName $TaskName -ErrorAction Stop
    if ([string]::IsNullOrWhiteSpace($oldXml)) { throw 'TASK_BACKUP_EXPORT_EMPTY' }
    $backupFile = Join-Path $BackupDirectory ('task-' + [guid]::NewGuid().ToString('N') + '.xml')
    [IO.File]::WriteAllText($backupFile, $oldXml, [Text.UTF8Encoding]::new($false))
    $readback = [IO.File]::ReadAllText($backupFile, [Text.Encoding]::UTF8)
    if ($readback -cne $oldXml) { throw 'TASK_BACKUP_READBACK_MISMATCH' }
    $sha = (Get-FileHash -Algorithm SHA256 -LiteralPath $backupFile).Hash
    $manifest = [ordered]@{
      task_name=$TaskName; exported_xml=$backupFile; sha256=$sha;
      prior_action=$before; created_utc=[DateTime]::UtcNow.ToString('o')
    }
    $manifestPath = $backupFile + '.json'
    $manifest | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $manifestPath -Encoding UTF8
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $backupFile).Hash -cne $sha) { throw 'TASK_BACKUP_HASH_MISMATCH' }
  }
  try {
    & $RegisterCandidate
    $after = Get-DaniTaskSnapshot $TaskName
    if (-not (Same-DaniAction $after)) { throw 'TASK_REGISTER_READBACK_MISMATCH' }
    return [pscustomobject]@{
      status= $(if ($null -ne $before) {'REPLACED_ACTION_VERIFIED_NOT_STARTED'} else {'REGISTERED_ACTION_VERIFIED_NOT_STARTED'});
      backup=$backupFile
    }
  } catch {
    $originalError = $_.Exception.Message
    try {
      if ($null -ne $oldXml) {
        Register-ScheduledTask -TaskName $TaskName -Xml $oldXml -Force -ErrorAction Stop | Out-Null
        $restored = Get-DaniTaskSnapshot $TaskName
        if ($null -eq $restored -or $restored.Execute -ine $before.Execute -or
            $restored.Arguments -cne $before.Arguments -or
            $restored.WorkingDirectory -ine $before.WorkingDirectory) {
          throw 'TASK_ROLLBACK_READBACK_MISMATCH'
        }
      } else {
        $candidate = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        if ($candidate) { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction Stop }
        if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) { throw 'TASK_NEW_REGISTRATION_ROLLBACK_FAILED' }
      }
    } catch {
      throw ('TASK_CUTOVER_FAILED_AND_ROLLBACK_UNVERIFIED: ' + $originalError + ' / ' + $_.Exception.Message)
    }
    throw ('TASK_CUTOVER_FAILED_ROLLED_BACK: ' + $originalError)
  }
}
