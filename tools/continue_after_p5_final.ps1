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
$CheckP6=Join-Path $RepoRoot 'tools\check_p6_carrier_receipt.py'
$RunApi36=Join-Path $RepoRoot 'tools\run_api36_same_apk_windows.ps1'

foreach($path in @($Complete,$PrepareP6,$RunP6,$CheckP6,$RunApi36)){
  if(-not (Test-Path -LiteralPath $path)){ throw "continuation dependency missing: $path" }
}

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Complete -EvidenceDir $EvidenceDir -ReviewNotes $ReviewNotes
if($LASTEXITCODE -ne 0){ throw 'P5 FINAL pipeline failed; P6/API36 remain locked.' }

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

if($physical.Count -ne 1){
  throw 'P6 BLOCKED: exactly one physical Android device is required; API36 remains locked.'
}

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $RunP6 -Handoff $handoff
if($LASTEXITCODE -ne 0){ throw 'P6 physical pre-carrier gate failed; API36 remains locked.' }

# Strict order: API36 is forbidden until the durable P6 carrier receipt already
# proves physical carrier acceptance and recipient confirmation.
$p6Dir=Join-Path $RepoRoot 'dist\p6'
$p6Receipt=Join-Path $p6Dir 'P6_RECEIPT.json'
if(-not (Test-Path -LiteralPath $p6Receipt)){
  throw 'P6 carrier receipt not present yet; complete the P6 carrier/recipient gate first. API36 remains locked.'
}

$python=Get-Command python -ErrorAction SilentlyContinue
if($python){
  & $python.Source $CheckP6 $p6Receipt $p6Dir
} else {
  $py=Get-Command py -ErrorAction SilentlyContinue
  if(-not $py){ throw 'Python 3 unavailable for P6 receipt validation; API36 remains locked.' }
  & $py.Source -3 $CheckP6 $p6Receipt $p6Dir
}
if($LASTEXITCODE -ne 0){ throw 'P6 carrier receipt validation failed; API36 remains locked.' }

Write-Host 'P6_CARRIER_RECIPIENT_PASS=1 — unlocking API36 same-APK lane.' -ForegroundColor Green
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $RunApi36 -P5Dir $handoffDir -Apk $apk
if($LASTEXITCODE -ne 0){ throw 'API36 same-APK runtime stopped; P5 FINAL and durable P6 PASS remain preserved.' }

Write-Host 'SOS_POST_P5_CONTINUATION_READY=1' -ForegroundColor Green
