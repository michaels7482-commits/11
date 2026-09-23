param(
  [Parameter(Mandatory=$true)]
  [string]$Handoff,
  [int]$WaitSeconds = 300
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$RcSha='af6f71cc14e8721022f0e1aa442d11b9b4d52223'
$ApkSha='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'
$Package='app.lomehakim.sos'
$Dist=Join-Path $RepoRoot 'dist\p6'
$Utf8NoBom=[Text.UTF8Encoding]::new($false)

function Fail([string]$Message,[int]$Code=2){
  Write-Host "P6_CARRIER_FAIL: $Message" -ForegroundColor Red
  exit $Code
}
function Resolve-AndroidHome {
  foreach($p in @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,(Join-Path $env:LOCALAPPDATA 'Android\Sdk')) | Where-Object { $_ }){
    if(Test-Path $p){ return $p }
  }
  return $null
}
function Sha256([string]$Path){
  (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Get-MinimalCarrierLog([string]$Adb,[string]$Serial){
  # Privacy boundary: collect only the app's dedicated tag, then retain only
  # canonical ONE_PRESS_* evidence markers. Never persist broad device logcat.
  $raw=(& $Adb -s $Serial logcat -d -t 1200 'LoMehakimSOS:I' '*:S' 2>$null | Out-String)
  $lines=@(
    $raw -split "\r?\n" |
      Where-Object { $_ -match 'ONE_PRESS_[A-Z0-9_]+(?:=|;)' }
  )
  return ($lines -join [Environment]::NewLine)
}

function Resolve-Python3 {
  $python=Get-Command python -ErrorAction SilentlyContinue
  if($python){
    & $python.Source -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'
    if($LASTEXITCODE -eq 0){ return [pscustomobject]@{Exe=$python.Source;Args=@()} }
  }
  $py=Get-Command py -ErrorAction SilentlyContinue
  if($py){
    & $py.Source -3 -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'
    if($LASTEXITCODE -eq 0){ return [pscustomobject]@{Exe=$py.Source;Args=@('-3')} }
  }
  return $null
}

if(-not (Test-Path -LiteralPath $Handoff)){ Fail "handoff missing: $Handoff" 3 }
try { $h=Get-Content -Raw -LiteralPath $Handoff | ConvertFrom-Json }
catch { Fail "handoff JSON invalid: $($_.Exception.Message)" 4 }

if($h.schemaVersion -ne 1 -or $h.kind -ne 'SOS_P6_HANDOFF_PREPARED'){ Fail 'unexpected handoff contract' 5 }
if($h.result -ne 'READY_FOR_PHYSICAL_DEVICE' -or $h.p6Pass -ne $false){ Fail 'handoff is not fail-closed ready state' 6 }
if($h.sourceSha -ne $RcSha -or $h.apkSha256 -ne $ApkSha){ Fail 'handoff identity mismatch' 7 }

$status=Join-Path $Dist 'P6_STATUS.txt'
$facts=Join-Path $Dist 'P6_DEVICE_FACTS.txt'
$installer=Join-Path $Dist 'P6_INSTALLER_IDENTITY.txt'
$grantability=Join-Path $Dist 'P6_SEND_SMS_GRANTABILITY.txt'
foreach($path in @($status,$facts,$installer,$grantability)){
  if(-not (Test-Path -LiteralPath $path)){ Fail "pre-carrier evidence missing: $path" 8 }
}

$raw=Get-Content -Raw -LiteralPath $status
$requiredStatus=@(
  '^result=PARTIAL_PASS\s*$',
  '^p6_pass=0\s*$',
  '^physical_device_verified=1\s*$',
  '^sim_ready_verified=1\s*$',
  '^physical_installed_exact_apk_verified=1\s*$',
  '^installer_identity_verified=1\s*$',
  '^send_sms_grantability_verified=1\s*$',
  '^send_sms_held_verified=1\s*$',
  '^carrier_sms_acceptance_verified=0\s*$'
)
foreach($pattern in $requiredStatus){
  if($raw -notmatch "(?m)$pattern"){ Fail "pre-carrier status missing: $pattern" 9 }
}

$sdk=Resolve-AndroidHome
if(-not $sdk){ Fail 'Android SDK not found for final physical evidence.' 10 }
$adb=Join-Path $sdk 'platform-tools\adb.exe'
if(-not (Test-Path $adb)){ Fail "adb missing: $adb" 11 }

$devices=@()
& $adb devices | Select-Object -Skip 1 | ForEach-Object {
  if($_ -match '^([^\s]+)\s+device\s*$'){ $devices += $matches[1] }
}
if($devices.Count -ne 1){ Fail "exactly one authorized physical Android device is required; found $($devices.Count)" 12 }
$serial=$devices[0]

$qemu=((& $adb -s $serial shell getprop ro.kernel.qemu 2>$null) | Out-String).Trim()
if($qemu -eq '1'){ Fail 'emulator detected; final P6 carrier gate requires physical Android' 13 }

$currentUser=((& $adb -s $serial shell am get-current-user 2>$null) | Out-String).Trim()
if($currentUser -notmatch '^\d+$'){ Fail 'could not resolve current Android user' 14 }
$packageState=((& $adb -s $serial shell dumpsys package $Package 2>$null) | Out-String)
$sendSmsLine=($packageState -split "\r?\n" | Where-Object { $_ -match 'android\.permission\.SEND_SMS:' } | Select-Object -Last 1)
$perm=if($sendSmsLine -match 'granted=true'){ 'granted' } elseif($sendSmsLine -match 'granted=false'){ 'denied' } else { 'unknown' }
if($perm -ne 'granted'){ Fail "SEND_SMS is not held before carrier acceptance: $perm" 15 }

$remote=((& $adb -s $serial shell pm path $Package 2>$null) | Out-String)
$remotePath=($remote -split "\r?\n" | Where-Object { $_ -like 'package:*' } | Select-Object -First 1)
if(-not $remotePath){ Fail 'installed package path unavailable before carrier acceptance' 16 }
$remotePath=$remotePath.Substring('package:'.Length).Trim()
$pulled=Join-Path $Dist 'P6_FINAL_INSTALLED_BASE.apk'
& $adb -s $serial pull $remotePath $pulled | Out-Null
if($LASTEXITCODE -ne 0 -or -not (Test-Path $pulled)){ Fail 'could not pull final installed APK' 17 }
if((Sha256 $pulled) -ne $ApkSha){ Fail 'final physical installed APK hash differs from canonical APK' 18 }

$logPath=Join-Path $Dist 'P6_CARRIER_LOGCAT.txt'
$instructions=Join-Path $Dist 'P6_CARRIER_OPERATOR_STEP.txt'
[IO.File]::WriteAllLines($instructions,@(
  'ONE HUMAN ACTION REQUIRED',
  '1. On the physical phone, confirm the one-tap RED target is a consenting test recipient.',
  '2. Press RED exactly once.',
  '3. Do not press RED again even if the result is delayed.',
  'The finalizer is watching the app logs and will fail closed on failure/uncertain/duplicate dispatch.'
),$Utf8NoBom)

& $adb -s $serial logcat -c | Out-Null
& $adb -s $serial shell monkey -p $Package -c android.intent.category.LAUNCHER 1 | Out-Null

Write-Host ''
Write-Host 'P6 CARRIER ACCEPTANCE READY.' -ForegroundColor Cyan
Write-Host 'On the physical phone: confirm the RED one-tap target is a consenting test recipient, then press RED exactly ONCE.' -ForegroundColor Yellow
Write-Host 'Do not retry automatically. This finalizer is watching the real carrier result.' -ForegroundColor Yellow

$deadline=(Get-Date).AddSeconds($WaitSeconds)
$final=$null
$lastLog=''
while((Get-Date) -lt $deadline){
  Start-Sleep -Seconds 1
  $log=Get-MinimalCarrierLog -Adb $adb -Serial $serial
  $lastLog=$log
  if($log -match 'ONE_PRESS_SMS_RESULT=FAILED_CODE_' -or $log -match 'ONE_PRESS_SMS_DISPATCH_ERROR='){
    [IO.File]::WriteAllText($logPath,$log,$Utf8NoBom)
    Fail 'physical carrier SMS reported explicit failure; no retry is automatic' 20
  }
  if($log -match 'ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT'){
    [IO.File]::WriteAllText($logPath,$log,$Utf8NoBom)
    Fail 'physical carrier SMS result is uncertain; duplicate resend is forbidden' 21
  }
  if($log -match 'ONE_PRESS_SMS_RESULT=OK'){
    $final='OK'
    break
  }
}
[IO.File]::WriteAllText($logPath,$lastLog,$Utf8NoBom)
if($final -ne 'OK'){ Fail "no successful SMS sent callback observed within $WaitSeconds seconds" 22 }

$dispatchCount=([regex]::Matches($lastLog,'ONE_PRESS_SMS_DISPATCH_REQUESTED')).Count
$resultOkCount=([regex]::Matches($lastLog,'ONE_PRESS_SMS_RESULT=OK')).Count
$targetCount=([regex]::Matches($lastLog,'ONE_PRESS_TARGET_CANONICALIZED=1')).Count
if($dispatchCount -ne 1){ Fail "expected exactly one SMS dispatch request; observed $dispatchCount" 23 }
if($resultOkCount -ne 1){ Fail "expected exactly one successful sent callback; observed $resultOkCount" 24 }
if($targetCount -lt 1){ Fail 'canonical target marker missing from physical carrier event' 25 }
if($lastLog -match 'ONE_PRESS_EXPLICIT_RESEND_REQUESTED=1'){ Fail 'explicit resend occurred during carrier acceptance' 26 }

Write-Host ''
Write-Host 'Android reported that the SMS was sent from the device. This is not a delivery receipt.' -ForegroundColor Cyan
Write-Host 'Ask the consenting test recipient to confirm that the message actually arrived.' -ForegroundColor Yellow

$recipientConfirmed=$false
try {
  Add-Type -AssemblyName PresentationFramework -ErrorAction Stop
  $choice=[System.Windows.MessageBox]::Show(
    'Click Yes ONLY after the consenting test recipient confirms the SOS message actually arrived. Click No if not confirmed.',
    'SOS P6 — recipient confirmation',
    [System.Windows.MessageBoxButton]::YesNo,
    [System.Windows.MessageBoxImage]::Question,
    [System.Windows.MessageBoxResult]::No
  )
  $recipientConfirmed=($choice -eq [System.Windows.MessageBoxResult]::Yes)
} catch {
  $confirmation=(Read-Host "Type RECEIVED only after the recipient confirms receipt").Trim()
  $recipientConfirmed=($confirmation -ceq 'RECEIVED')
}
if(-not $recipientConfirmed){ Fail 'recipient receipt was not explicitly confirmed; P6 PASS not claimed' 27 }

$evidenceNames=@(
  'P6_STATUS.txt',
  'P6_DEVICE_FACTS.txt',
  'P6_INSTALLER_IDENTITY.txt',
  'P6_SEND_SMS_GRANTABILITY.txt',
  'P6_CARRIER_LOGCAT.txt',
  'P6_CARRIER_OPERATOR_STEP.txt',
  'P6_FINAL_INSTALLED_BASE.apk'
)
$evidence=[ordered]@{}
foreach($name in $evidenceNames){
  $path=Join-Path $Dist $name
  if(-not (Test-Path -LiteralPath $path)){ Fail "final evidence missing: $name" 28 }
  $evidence[$name]=Sha256 $path
}

$factsRaw=Get-Content -Raw -LiteralPath $facts
function Fact([string]$Key){
  $m=[regex]::Match($factsRaw,"(?m)^"+[regex]::Escape($Key)+"=(.*)$")
  if($m.Success){ return $m.Groups[1].Value.Trim() }
  return ''
}

$receipt=[ordered]@{
  schemaVersion=1
  kind='SOS_P6_PHYSICAL_CARRIER_ACCEPTANCE_RECEIPT'
  result='PASS'
  p6Pass=$true
  sourceSha=$RcSha
  apkSha256=$ApkSha
  deviceClass='PHYSICAL_ANDROID'
  androidSdk=Fact 'sdk'
  model=Fact 'model'
  simState=Fact 'sim_state'
  installerIdentityVerified=$true
  sendSmsGrantabilityVerified=$true
  sendSmsHeldVerified=$true
  targetCanonicalized=$true
  smsDispatchRequested=$true
  smsSentCallback='OK'
  smsDeliveryReceiptAvailable=$false
  recipientReceiptOperatorConfirmed=$true
  duplicateDispatchCount=$dispatchCount
  realSmsSent=$true
  evidenceSha256=$evidence
  generatedUtc=[DateTime]::UtcNow.ToString('o')
}
$receiptPath=Join-Path $Dist 'P6_RECEIPT.json'
$json=$receipt | ConvertTo-Json -Depth 8
[IO.File]::WriteAllText($receiptPath,$json,$Utf8NoBom)

$python=Resolve-Python3
if(-not $python){ Fail 'Python 3 unavailable for final P6 receipt validation.' 29 }
& $python.Exe @($python.Args) (Join-Path $RepoRoot 'tools\check_p6_carrier_receipt.py') $receiptPath $Dist
if($LASTEXITCODE -ne 0){ Fail 'final P6 receipt contract rejected the evidence bundle' 30 }

Write-Host ''
Write-Host 'Persisting validated P6 carrier evidence to a dedicated GitHub evidence branch...' -ForegroundColor Cyan
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $RepoRoot 'tools\persist_p6_carrier_evidence.ps1') -EvidenceDir $Dist
if($LASTEXITCODE -ne 0){
  Fail 'P6 carrier acceptance validated locally, but durable evidence persistence failed; no P6 PASS may be claimed.' 31
}

Write-Host ''
Write-Host 'P6 PASS — physical device + SIM/carrier + exact APK + real SMS + recipient confirmation verified and persisted.' -ForegroundColor Green
Write-Host "Receipt: $receiptPath" -ForegroundColor Green
exit 0
