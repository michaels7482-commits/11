$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Canonical=Join-Path $RepoRoot 'SOS_FINISH_P5_P6_ONE_CLICK.cmd'

if(-not (Test-Path -LiteralPath $Canonical)){
  Write-Host "SOS_CHAIN_BLOCKED: canonical entrypoint missing: $Canonical" -ForegroundColor Red
  exit 2
}

Write-Host 'Delegating to canonical SOS P5->P6 one-click entrypoint.' -ForegroundColor Cyan
& cmd.exe /d /c ('"' + $Canonical + '"')
$code=$LASTEXITCODE
exit $code
