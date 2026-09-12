param(
  [string]$RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
)

$ErrorActionPreference = 'Stop'

$scriptRoot = Join-Path $RepositoryRoot 'scripts'
if (-not (Test-Path $scriptRoot)) {
  throw "PowerShell syntax gate cannot find scripts directory: $scriptRoot"
}

$files = @(Get-ChildItem -Path $scriptRoot -Recurse -File -Filter '*.ps1' | Sort-Object FullName)
if ($files.Count -eq 0) {
  throw 'PowerShell syntax gate found no .ps1 files to verify.'
}

$failures = @()
foreach ($file in $files) {
  $tokens = $null
  $parseErrors = $null
  [System.Management.Automation.Language.Parser]::ParseFile(
    $file.FullName,
    [ref]$tokens,
    [ref]$parseErrors
  ) | Out-Null

  foreach ($parseError in @($parseErrors)) {
    $failures += [ordered]@{
      file = $file.FullName.Substring($RepositoryRoot.Length).TrimStart('\\', '/')
      line = $parseError.Extent.StartLineNumber
      column = $parseError.Extent.StartColumnNumber
      message = $parseError.Message
    }
  }
}

if ($failures.Count -gt 0) {
  $detail = $failures | ForEach-Object {
    "$($_.file):$($_.line):$($_.column) $($_.message)"
  }
  throw "PowerShell syntax gate failed:`n$($detail -join "`n")"
}

Write-Host "PowerShell syntax PASS: $($files.Count) script files." -ForegroundColor Green
exit 0
