param(
  [Parameter(Mandatory=$true)][string]$EvidenceDir,
  [Parameter(Mandatory=$true)][string]$ReviewNotes
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$EvidenceDir=(Resolve-Path -LiteralPath $EvidenceDir).Path
$Complete=Join-Path $RepoRoot 'tools\complete_p5_final.ps1'
$PrepareP6=Join-Path $RepoRoot 'tools\prepare_p6_physical_handoff.ps1'
$RunP6=Join-Path $RepoRoot 'tools\run_p6_from_p5_windows.ps1'
$RunApi36=Join-Path $RepoRoot 'tools\run_api36_same_apk_windows.ps1'

foreach($path in @($Complete,$PrepareP6,$RunP6,$RunApi36)){
  if(-not (Test-Path -LiteralPath $path)){ throw "continuation dependency missing: $path" }
}

# FINAL P5 is allowed only after explicit actual visual inspection.
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Complete -EvidenceDir $EvidenceDir -ReviewNotes $ReviewNotes
if($LASTEXITCODE -ne 0){ throw 'P5 FINAL pipeline failed; P6/API36 remain locked.' }

# Prepare a same-APK P6 handoff only from canonical FINAL P5 evidence.
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $PrepareP6
if($LASTEXITCODE -ne 0){ throw 'P6 handoff preparation failed after P5 FINAL.' }

$runDir=Split-Path $EvidenceDir -Parent
$handoffDir=Join-Path $runDir 'P6_HANDOFF'
$handoff=Join-Path $handoffDir 'P6_HANDOFF_PREPARED.json'
$apk=Join-Path $handoffDir 'SOS_CURRENT_TEST.apk'
if(-not (Test-Path -LiteralPath $handoff)){ throw 'Current-run P6 handoff JSON missing.' }
if(-not (Test-Path -LiteralPath $apk)){ throw 'Current-run exact handoff APK missing.' }

$sdk=Join-Path $env:LOCALAPPDATA 'Android\Sdk'
$adb=Join-Path $sdk 'platform-tools\adb.exe'
$physical=@()
if(Test-Path -LiteralPath $adb){
  & $adb devices | Select-Object -Skip 1 | ForEach-Object {
    if($_ -match '^([^\s]+)\s+device\s*$'){
      $serial=$matches[1]
      $qemu=((& $adb -s $serial shell getprop ro.kernel.qemu 2>$null) | Out-String).Trim()
      if($qemu -ne '1'){ $physical += $serial }
    }
  }
}

if($physical.Count -eq 1){
  Write-Host "P5 FINAL complete. One physical Android is available: $($physical[0])" -ForegroundColor Green
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $RunP6 -Handoff $handoff
  if($LASTEXITCODE -ne 0){ throw 'P6 physical pre-carrier gate failed.' }
  Write-Host 'P6 physical pre-carrier gate complete. Carrier finalizer still requires one explicit RED press + recipient confirmation.' -ForegroundColor Yellow
} elseif($physical.Count -gt 1) {
  Write-Host 'Multiple physical Android devices detected; refusing ambiguous P6 ownership. Continuing API36 only.' -ForegroundColor Yellow
} else {
  Write-Host 'No single physical Android available; P6 handoff remains ready. Continuing API36 same-APK lane.' -ForegroundColor Yellow
}

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $RunApi36 -P5Dir $handoffDir -Apk $apk
if($LASTEXITCODE -ne 0){ throw 'API36 same-APK runtime stopped; P5 FINAL/P6 handoff remain preserved.' }

Write-Host 'SOS_POST_P5_CONTINUATION_READY=1' -ForegroundColor Green
