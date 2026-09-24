param(
  [string]$Handoff = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT\P5-20260923-121931\P6_HANDOFF\P6_HANDOFF_PREPARED.json",
  [int]$CarrierWaitSeconds = 300
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$FinalizeP6=Join-Path $RepoRoot 'tools\finalize_p6_carrier_acceptance.ps1'
$CheckP6=Join-Path $RepoRoot 'tools\check_p6_carrier_receipt.py'
$RunApi36=Join-Path $RepoRoot 'tools\run_api36_same_apk_windows.ps1'

foreach($p in @($FinalizeP6,$CheckP6,$RunApi36)){
  if(-not (Test-Path -LiteralPath $p)){ throw "Missing continuation dependency: $p" }
}
if(-not (Test-Path -LiteralPath $Handoff)){ throw "P6 handoff missing: $Handoff" }

$h=Get-Content -Raw -LiteralPath $Handoff | ConvertFrom-Json
if($h.kind -ne 'SOS_P6_HANDOFF_PREPARED'){ throw 'Unexpected P6 handoff contract.' }
$apk=[string]$h.exactApk
if(-not (Test-Path -LiteralPath $apk)){ throw "Exact frozen APK missing: $apk" }

Write-Host '=== SOS FINAL RELEASE CONTINUATION ===' -ForegroundColor Cyan
Write-Host 'Step 1: one real P6 carrier event + recipient confirmation.' -ForegroundColor Yellow
Write-Host 'Step 2: durable P6 receipt validation.' -ForegroundColor Yellow
Write-Host 'Step 3: API36 same-APK runtime. No rebuild/substitution.' -ForegroundColor Yellow
Write-Host ''

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $FinalizeP6 -Handoff $Handoff -WaitSeconds $CarrierWaitSeconds
if($LASTEXITCODE -ne 0){ throw "P6 carrier finalizer stopped with exit code $LASTEXITCODE. API36 remains locked." }

$p6Dir=Join-Path $RepoRoot 'dist\p6'
$p6Receipt=Join-Path $p6Dir 'P6_RECEIPT.json'
if(-not (Test-Path -LiteralPath $p6Receipt)){ throw 'P6 receipt missing after finalizer. API36 remains locked.' }

$python=Get-Command python -ErrorAction SilentlyContinue
if($python){
  & $python.Source $CheckP6 $p6Receipt $p6Dir
} else {
  $py=Get-Command py -ErrorAction SilentlyContinue
  if(-not $py){ throw 'Python 3 unavailable for P6 receipt validation.' }
  & $py.Source -3 $CheckP6 $p6Receipt $p6Dir
}
if($LASTEXITCODE -ne 0){ throw 'Validated durable P6 PASS was not proven. API36 remains locked.' }

$handoffDir=Split-Path -Parent $Handoff
Write-Host ''
Write-Host 'P6_CARRIER_RECIPIENT_PASS=1 — launching API36 same-APK runtime.' -ForegroundColor Green
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $RunApi36 -P5Dir $handoffDir -Apk $apk
if($LASTEXITCODE -ne 0){ throw "API36 runtime stopped with exit code $LASTEXITCODE. Durable P6 PASS remains preserved." }

Write-Host ''
Write-Host 'SOS_P6_TO_API36_CONTINUATION_COMPLETE=1' -ForegroundColor Green
Write-Host 'API36 runtime evidence is ready for its visual/final gate; no false final PASS is claimed here.' -ForegroundColor Yellow
