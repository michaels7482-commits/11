param(
  [Parameter(Mandatory=$true)][string]$EvidenceDir,
  [Parameter(Mandatory=$true)][string]$ReviewNotes
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$EvidenceDir=(Resolve-Path -LiteralPath $EvidenceDir).Path
$Receipt=Join-Path $EvidenceDir 'P5_RECEIPT.json'
$Finalizer=Join-Path $RepoRoot 'tools\finalize_p5_visual_review.py'
$Persist=Join-Path $RepoRoot 'tools\persist_p5_runtime_evidence.ps1'

if(-not (Test-Path -LiteralPath $Receipt)){ throw 'P5 receipt missing from evidence directory.' }
if(-not (Test-Path -LiteralPath $Finalizer)){ throw 'P5 visual finalizer missing.' }
if(-not (Test-Path -LiteralPath $Persist)){ throw 'P5 durable persistence tool missing.' }

try { $r=Get-Content -Raw -LiteralPath $Receipt | ConvertFrom-Json }
catch { throw "Invalid P5 receipt JSON: $($_.Exception.Message)" }

$StartedUtc=[string]$r.startedUtc
if([string]::IsNullOrWhiteSpace($StartedUtc)){ throw 'P5 receipt startedUtc missing.' }

# Before visual approval, validate the runtime receipt only. The final contract
# intentionally requires a completed hash-bound visual sidecar and therefore
# cannot pass until after the explicit visual inspection below.
$bashCandidates=@(
  "$env:ProgramFiles\Git\bin\bash.exe",
  "$env:ProgramFiles\Git\usr\bin\bash.exe"
) | Where-Object { $_ -and (Test-Path $_) }
if($bashCandidates.Count -eq 0){ throw 'Git Bash missing for FINAL P5 contract.' }
$bash=$bashCandidates[0]
$cygpath=Join-Path (Split-Path $bash -Parent) 'cygpath.exe'
if(-not (Test-Path $cygpath)){
  $cygpath=Join-Path (Split-Path (Split-Path $bash -Parent) -Parent) 'usr\bin\cygpath.exe'
}
if(-not (Test-Path $cygpath)){ throw 'cygpath missing for FINAL P5 contract.' }

$repoPosix=(& $cygpath -u $RepoRoot).Trim()
$receiptPosix=(& $cygpath -u $Receipt).Trim()
& $bash -lc "cd '$repoPosix' && bash ci/p5_receipt_contract_check.sh '$receiptPosix' --runtime-only"
if($LASTEXITCODE -ne 0){ throw 'PRE-FINAL P5 runtime receipt contract rejected evidence; visual PASS was not written.' }

$python=Get-Command python -ErrorAction SilentlyContinue
if($python){
  & $python.Source $Finalizer $EvidenceDir --approve-after-visual-inspection --review-notes $ReviewNotes
} else {
  $py=Get-Command py -ErrorAction SilentlyContinue
  if(-not $py){ throw 'Python 3 unavailable for visual finalization.' }
  & $py.Source -3 $Finalizer $EvidenceDir --approve-after-visual-inspection --review-notes $ReviewNotes
}
if($LASTEXITCODE -ne 0){ throw 'P5 visual review finalizer rejected evidence.' }

# Re-validate after visual finalization so the receipt + newly finalized
# hash-bound visual sidecar must still satisfy the canonical contract.
& $bash -lc "cd '$repoPosix' && bash ci/p5_receipt_contract_check.sh '$receiptPosix'"
if($LASTEXITCODE -ne 0){ throw 'POST-FINAL P5 receipt contract rejected evidence after visual review.' }

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Persist -RunStartedUtc $StartedUtc -ExitCode 0
if($LASTEXITCODE -ne 0){ throw 'FINAL P5 durable evidence persistence failed.' }

Write-Host 'P5_FINAL_PIPELINE_PASS=1' -ForegroundColor Green
