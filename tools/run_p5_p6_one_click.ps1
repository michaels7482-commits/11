$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

function Fail([string]$Message,[int]$Code=2){
  Write-Host "SOS_CHAIN_BLOCKED: $Message" -ForegroundColor Red
  exit $Code
}
function Resolve-AndroidHome {
  foreach($p in @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,(Join-Path $env:LOCALAPPDATA 'Android\Sdk')) | Where-Object { $_ }){
    if(Test-Path $p){ return $p }
  }
  return $null
}

Write-Host 'SOS P5 -> P6 one-click chain' -ForegroundColor Cyan
Write-Host '============================'

foreach($cmd in @('git','python')){
  if(-not (Get-Command $cmd -ErrorAction SilentlyContinue)){ Fail "$cmd is missing on this Windows machine." 10 }
}

$sdk=Resolve-AndroidHome
if(-not $sdk){
  Fail 'Android SDK is not installed. Automatic setup is intentionally not allowed to accept the Android SDK license on your behalf.' 20
}
$adb=Join-Path $sdk 'platform-tools\adb.exe'
$emu=Join-Path $sdk 'emulator\emulator.exe'
if(-not (Test-Path $adb) -or -not (Test-Path $emu)){
  Fail 'Android SDK exists but platform-tools/emulator are missing.' 21
}
$env:ANDROID_HOME=$sdk
$env:ANDROID_SDK_ROOT=$sdk
$env:Path="$(Join-Path $sdk 'platform-tools');$(Join-Path $sdk 'emulator');$env:Path"

# If the trusted runner was configured previously, bring it online too.
$runnerDir=Join-Path $env:USERPROFILE 'sos-ci-runner'
if(Test-Path (Join-Path $runnerDir '.runner')){
  try {
    & (Join-Path $PSScriptRoot 'setup_self_hosted_runner.ps1')
    Write-Host 'Trusted GitHub runner online/start requested.' -ForegroundColor Green
  } catch {
    Write-Host "Runner wake-up warning: $($_.Exception.Message)" -ForegroundColor Yellow
    Write-Host 'Continuing direct local P5; GitHub runner is not required for this path.' -ForegroundColor Yellow
  }
}

Write-Host ''
Write-Host '[P5] Running exact canonical APK acceptance locally...' -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'run_p5_from_p4_windows.ps1')
if($LASTEXITCODE -ne 0){ Fail "P5 local acceptance stopped with code $LASTEXITCODE." $LASTEXITCODE }

Write-Host ''
Write-Host '[P6] Preparing canonical physical-device handoff...' -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'prepare_p6_physical_handoff.ps1')
if($LASTEXITCODE -ne 0){ Fail "P6 handoff preparation stopped with code $LASTEXITCODE." $LASTEXITCODE }

# Find newest prepared handoff.
$handoff=Get-ChildItem "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT" -Recurse -Filter 'P6_HANDOFF_PREPARED.json' -File -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTimeUtc -Descending |
  Select-Object -First 1
if(-not $handoff){ Fail 'P6 handoff metadata was not found after preparation.' 40 }

# If one real physical device is already attached, run the physical pre-carrier gate automatically.
$physical=@()
foreach($line in (& $adb devices)){
  if($line -match '^([^\s]+)\s+device(?:\s|$)'){
    $serial=$Matches[1]
    $qemu=((& $adb -s $serial shell getprop ro.kernel.qemu 2>$null) | Out-String).Trim()
    if($qemu -ne '1'){ $physical += $serial }
  }
}
if($physical.Count -eq 1){
  Write-Host ''
  Write-Host "[P6] Physical device detected: $($physical[0]). Running pre-carrier same-APK gate..." -ForegroundColor Cyan
  & (Join-Path $PSScriptRoot 'run_p6_from_p5_windows.ps1') -Handoff $handoff.FullName
  if($LASTEXITCODE -ne 0){ Fail "P6 physical pre-carrier gate stopped with code $LASTEXITCODE." $LASTEXITCODE }
} elseif($physical.Count -gt 1){
  Write-Host 'P5 PASS. P6 prepared, but multiple physical devices are attached; fail-closed until exactly one target is selected.' -ForegroundColor Yellow
} else {
  Write-Host 'P5 PASS. P6 handoff prepared. No physical Android device is attached yet.' -ForegroundColor Yellow
}

Write-Host ''
Write-Host 'CHAIN_STATUS: P5_PASS / P6_PREPARED' -ForegroundColor Green
Write-Host "P6_HANDOFF=$($handoff.FullName)" -ForegroundColor Green
Write-Host 'No full P6 PASS is claimed until real carrier/SMS acceptance evidence exists.' -ForegroundColor Yellow
exit 0
