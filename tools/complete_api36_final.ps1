param(
  [Parameter(Mandatory=$true)][string]$EvidenceDir,
  [Parameter(Mandatory=$true)][string]$ReviewNotes
)
$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$EvidenceDir=(Resolve-Path -LiteralPath $EvidenceDir).Path
$Visual=Join-Path $RepoRoot 'tools\finalize_api36_visual_review.py'
$Receipt=Join-Path $RepoRoot 'tools\finalize_api36_same_apk_receipt.py'

$python=Get-Command python -ErrorAction SilentlyContinue
$py=Get-Command py -ErrorAction SilentlyContinue
if($python){
  & $python.Source $Visual $EvidenceDir --approve-after-visual-inspection --review-notes $ReviewNotes
  if($LASTEXITCODE -ne 0){ throw 'API36 visual finalizer rejected evidence.' }
  & $python.Source $Receipt $EvidenceDir
} elseif($py) {
  & $py.Source -3 $Visual $EvidenceDir --approve-after-visual-inspection --review-notes $ReviewNotes
  if($LASTEXITCODE -ne 0){ throw 'API36 visual finalizer rejected evidence.' }
  & $py.Source -3 $Receipt $EvidenceDir
} else {
  throw 'Python 3 unavailable for API36 FINAL.'
}
if($LASTEXITCODE -ne 0){ throw 'API36 receipt finalization/persistence failed.' }
Write-Host 'API36_FINAL_PIPELINE_PASS=1' -ForegroundColor Green
