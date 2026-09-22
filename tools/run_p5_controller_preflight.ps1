param(
  [string]$EvidenceDir = ''
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

function Write-PreflightEvidence([string]$Result,[string]$Message) {
  if([string]::IsNullOrWhiteSpace($EvidenceDir)){ return }
  try {
    New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null
    @(
      "result=$Result",
      "message=$Message",
      "utc=$([DateTime]::UtcNow.ToString('o'))",
      "controller=$((& git rev-parse HEAD 2>$null) | Out-String).Trim()"
    ) | Set-Content -LiteralPath (Join-Path $EvidenceDir 'P5_CONTROLLER_PREFLIGHT.txt') -Encoding UTF8
  } catch {
    Write-Host "P5_CONTROLLER_PREFLIGHT_EVIDENCE_WARN: $($_.Exception.Message)" -ForegroundColor Yellow
  }
}

function Resolve-Python3 {
  $python=Get-Command python -ErrorAction SilentlyContinue
  if($python){
    try {
      & $python.Source -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'
      if($LASTEXITCODE -eq 0){ return [pscustomobject]@{Exe=$python.Source;Args=@()} }
    } catch {}
  }
  $py=Get-Command py -ErrorAction SilentlyContinue
  if($py){
    try {
      & $py.Source -3 -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'
      if($LASTEXITCODE -eq 0){ return [pscustomobject]@{Exe=$py.Source;Args=@('-3')} }
    } catch {}
  }
  return $null
}

try {
  $tokens=$null
  $errors=$null
  [void][System.Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $RepoRoot 'tools\run_p5_from_p4_windows.ps1'),
    [ref]$tokens,
    [ref]$errors
  )
  if($errors -and $errors.Count -gt 0){
    $errors | ForEach-Object { Write-Host ("P5_PS_PARSE_ERROR: " + $_.Message) -ForegroundColor Red }
    throw 'PowerShell controller syntax validation failed.'
  }

  $python=Resolve-Python3
  if(-not $python){ throw 'Python 3 is required for P5 controller preflight.' }

  & $python.Exe @($python.Args) (Join-Path $RepoRoot 'tools\check_p5_harness_structure.py')
  if($LASTEXITCODE -ne 0){ throw 'P5 harness structure oracle failed.' }

  & $python.Exe @($python.Args) (Join-Path $RepoRoot 'tools\check_p5_execution_lane_policy.py')
  if($LASTEXITCODE -ne 0){ throw 'P5 execution-lane policy failed.' }

  & $python.Exe @($python.Args) (Join-Path $RepoRoot 'tools\check_p5_frozen_ui_contract.py')
  if($LASTEXITCODE -ne 0){ throw 'P5 frozen UI/runtime contract drifted from the exact promoted APK source.' }

  & $python.Exe @($python.Args) (Join-Path $RepoRoot 'tools\test_windows_accel_gate.py')
  if($LASTEXITCODE -ne 0){ throw 'Windows acceleration fail-closed regression failed.' }

  $virtScript=Join-Path $RepoRoot 'tools\diagnose_and_repair_windows_virtualization.ps1'
  if(-not (Test-Path -LiteralPath $virtScript)){ throw 'Windows virtualization diagnostic/repair tool missing.' }

  & $python.Exe @($python.Args) (Join-Path $RepoRoot 'tools\test_p5_visual_finalizer.py')
  if($LASTEXITCODE -ne 0){ throw 'P5 visual finalizer regression test failed.' }

  $bashCandidates=@(
    "$env:ProgramFiles\Git\bin\bash.exe",
    "$env:ProgramFiles\Git\usr\bin\bash.exe"
  ) | Where-Object { $_ -and (Test-Path $_) }
  if($bashCandidates.Count -eq 0){ throw 'Git Bash missing for P5 controller preflight.' }

  & $bashCandidates[0] -n (Join-Path $RepoRoot 'ci\p5_emulator_from_p4.sh')
  if($LASTEXITCODE -ne 0){ throw 'bash -n rejected current P5 harness.' }

  Write-PreflightEvidence 'PASS' 'PowerShell AST + structure oracle + execution-lane policy + bash -n passed.'
  Write-Host 'P5_CONTROLLER_PREFLIGHT_PASS=1' -ForegroundColor Green
  exit 0
}
catch {
  $message=$_.Exception.Message
  Write-PreflightEvidence 'FAIL' $message
  Write-Host "P5_CONTROLLER_PREFLIGHT_FAIL: $message" -ForegroundColor Red
  exit 1
}
