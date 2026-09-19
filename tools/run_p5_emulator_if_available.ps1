$ErrorActionPreference='Stop'
$Canonical=Join-Path $PSScriptRoot 'run_p5_from_p4_windows.ps1'

if(-not (Test-Path -LiteralPath $Canonical)){
  Write-Host "P5_CANONICAL_DELEGATE_FAIL: missing $Canonical" -ForegroundColor Red
  exit 2
}

Write-Host 'Legacy P5 automated-core entrypoint retired; delegating to canonical exact-P4 P5 runner.' -ForegroundColor Cyan
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Canonical
exit $LASTEXITCODE
