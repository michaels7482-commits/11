param(
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT"
)

$ErrorActionPreference='Stop'
$Utf8NoBom=[Text.UTF8Encoding]::new($false)
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$StatePath=Join-Path $RepoRoot 'docs\SOS_RC_STATE.json'

function Fail([string]$Message,[int]$Code=2) {
  Write-Host "P6_HANDOFF_BLOCKED: $Message" -ForegroundColor Red
  exit $Code
}
function Sha256([string]$Path) {
  (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}
function Write-Utf8NoBom([string]$Path,[string[]]$Lines) {
  [IO.File]::WriteAllLines($Path,$Lines,$Utf8NoBom)
}
function Resolve-GitBash {
  $candidates=@(
    "$env:ProgramFiles\Git\bin\bash.exe",
    "$env:ProgramFiles\Git\usr\bin\bash.exe"
  ) | Where-Object { $_ -and (Test-Path $_) }
  if($candidates.Count -eq 0){ return $null }
  return $candidates[0]
}
function Resolve-Cygpath([string]$Bash) {
  $p=Join-Path (Split-Path $Bash -Parent) 'cygpath.exe'
  if(Test-Path $p){ return $p }
  $p=Join-Path (Split-Path (Split-Path $Bash -Parent) -Parent) 'usr\bin\cygpath.exe'
  if(Test-Path $p){ return $p }
  return $null
}

if(-not (Test-Path $StatePath)){ Fail "RC state missing: $StatePath" 3 }
try { $state=Get-Content -Raw -LiteralPath $StatePath | ConvertFrom-Json }
catch { Fail "RC state invalid JSON: $($_.Exception.Message)" 4 }

$current=$state.currentRc
if(-not $current){ Fail 'currentRc missing from SOS_RC_STATE.json' 5 }
$RcSha=[string]$current.sha
$CanonicalApkSha=[string]$current.apkSha256
if($RcSha -notmatch '^[0-9a-f]{40}$'){ Fail 'current RC SHA invalid' 6 }
if($CanonicalApkSha -notmatch '^[0-9a-f]{64}$'){ Fail 'current canonical APK SHA256 invalid' 7 }

if(-not (Test-Path $OutputRoot)){ Fail "P5 output root not found: $OutputRoot" 8 }

$candidates=Get-ChildItem -LiteralPath $OutputRoot -Directory -Filter 'P5-*' -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTimeUtc -Descending

$selected=$null
foreach($dir in $candidates){
  $receipt=Join-Path $dir.FullName 'p5\P5_RECEIPT.json'
  $apk=Join-Path $dir.FullName 'p4\SOS_CURRENT_TEST.apk'
  if(-not (Test-Path $receipt) -or -not (Test-Path $apk)){ continue }

  try { $r=Get-Content -Raw -LiteralPath $receipt | ConvertFrom-Json }
  catch { continue }

  if($r.schemaVersion -ne 1){ continue }
  if($r.kind -ne 'SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT'){ continue }
  if($r.result -ne 'PASS' -or $r.p5Pass -ne $true -or $r.p6Eligible -ne $true){ continue }
  if($r.deviceClass -ne 'EMULATOR'){ continue }
  if([string]$r.sourceSha -ne $RcSha){ continue }
  if([string]$r.apkSha256 -ne $CanonicalApkSha){ continue }
  if([string]$r.p4ApkSha256 -ne $CanonicalApkSha){ continue }
  if([string]$r.installedApkSha256 -ne $CanonicalApkSha){ continue }
  if($r.checks.installLaunch -ne 'PASS'){ continue }
  if($r.checks.installedExactApk -ne 'PASS'){ continue }
  if($r.checks.privateTargetPersistence -ne 'PASS'){ continue }
  if($r.checks.redInAppTarget -ne 'PASS'){ continue }
  if($r.checks.permissionDeniedSafeFallback -ne 'PASS'){ continue }
  if($r.checks.permissionDeniedFallbackActivity -ne 'PASS'){ continue }
  if($r.checks.permissionDeniedFallbackExactTargetMessage -ne 'PASS'){ continue }
  if($r.checks.accessibilityLargeDark -ne 'PASS'){ continue }
  if($r.checks.unexpectedSensitivePermissions -ne 'ABSENT'){ continue }
  if($r.checks.fatalCrash -ne 'ABSENT'){ continue }
  if($r.checks.realSmsSent -ne $false){ continue }

  # A schema-valid receipt alone is insufficient: P6 unlock also requires the
  # current harness checkpoints proving SEND_SMS was denied before any RED
  # interaction, immediately before RED, and immediately before the send action.
  $permissionEvidenceNames=@(
    'P5_SEND_SMS_PRECONDITION.txt',
    'P5_SEND_SMS_PRE_RED.txt',
    'P5_SEND_SMS_PRE_SEND.txt'
  )
  $permissionEvidence=@()
  $permissionEvidenceValid=$true
  $receiptDir=Split-Path $receipt -Parent
  foreach($name in $permissionEvidenceNames){
    $path=Join-Path $receiptDir $name
    if(-not (Test-Path -LiteralPath $path)){
      $permissionEvidenceValid=$false
      break
    }
    $proof=Get-Content -Raw -LiteralPath $path
    if($proof -notmatch '(?m)^permission=android\.permission\.SEND_SMS\r?
  if($actual -ne $CanonicalApkSha){ continue }

  $selected=[pscustomobject]@{
    Dir=$dir.FullName
    Receipt=$receipt
    Apk=$apk
    ReceiptObject=$r
    ApkSha=$actual
    PermissionEvidence=$permissionEvidence
  }
  break
}

if(-not $selected){
  Fail 'No current-contract P5 PASS bound to the exact canonical APK was found. P6 handoff cannot be prepared.' 9
}

$bash=Resolve-GitBash
if(-not $bash){ Fail 'Git Bash is required to validate the canonical P5 receipt before P6 handoff.' 11 }
$cygpath=Resolve-Cygpath $bash
if(-not $cygpath){ Fail 'cygpath.exe is required to validate the canonical P5 receipt.' 12 }
$repoPosix=(& $cygpath -u $RepoRoot).Trim()
$selectedReceiptPosix=(& $cygpath -u $selected.Receipt).Trim()
if(-not $repoPosix -or -not $selectedReceiptPosix){ Fail 'Could not map selected P5 receipt into Git Bash.' 12 }
& $bash -lc "cd '$repoPosix' && bash ci/p5_receipt_contract_check.sh '$selectedReceiptPosix'"
if($LASTEXITCODE -ne 0){ Fail 'Selected P5 receipt failed the canonical receipt contract validator.' 9 }

$handoffDir=Join-Path $selected.Dir 'P6_HANDOFF'
New-Item -ItemType Directory -Force -Path $handoffDir | Out-Null

$handoffReceipt=Join-Path $handoffDir 'P5_RECEIPT.json'
$handoffApk=Join-Path $handoffDir 'SOS_CURRENT_TEST.apk'
Copy-Item -LiteralPath $selected.Receipt -Destination $handoffReceipt -Force
Copy-Item -LiteralPath $selected.Apk -Destination $handoffApk -Force
foreach($proof in $selected.PermissionEvidence){
  Copy-Item -LiteralPath $proof -Destination (Join-Path $handoffDir (Split-Path $proof -Leaf)) -Force
}

if((Sha256 $handoffApk) -ne $CanonicalApkSha){ Fail 'Copied P6 handoff APK hash mismatch.' 10 }

$status=Join-Path $handoffDir 'P6_HANDOFF_PREPARED.txt'
Write-Utf8NoBom $status @(
  'result=READY_FOR_P6_PHYSICAL_EXECUTION',
  'p6_pass_claimed=0',
  'p5_prerequisite=PASS',
  "source_sha=$RcSha",
  "apk_sha256=$CanonicalApkSha",
  'same_apk_required=1',
  'physical_android_required=1',
  'sim_carrier_required=1',
  'real_sms_acceptance_required=1',
  'send_sms_denied_before_any_red=PASS',
  'send_sms_denied_before_red=PASS',
  'send_sms_denied_before_send=PASS',
  'next=RUN_P6_PHYSICAL.cmd'
)

$handoffJson=Join-Path $handoffDir 'P6_HANDOFF_PREPARED.json'
$handoffObject=[ordered]@{
  schemaVersion=1
  kind='SOS_P6_HANDOFF_PREPARED'
  result='READY_FOR_PHYSICAL_DEVICE'
  p6Pass=$false
  p5Prerequisite='PASS'
  sourceSha=$RcSha
  apkSha256=$CanonicalApkSha
  p5Receipt=$handoffReceipt
  exactApk=$handoffApk
  sameApkRequired=$true
  physicalAndroidRequired=$true
  simCarrierRequired=$true
  carrierSmsAcceptanceVerified=$false
  p5SendSmsDeniedBeforeAnyRed=$true
  p5SendSmsDeniedBeforeRed=$true
  p5SendSmsDeniedBeforeSend=$true
}
$json=$handoffObject | ConvertTo-Json -Depth 4
[IO.File]::WriteAllText($handoffJson,$json,$Utf8NoBom)

$repoPosix=(& $cygpath -u $RepoRoot).Trim()
$receiptPosix=(& $cygpath -u $handoffReceipt).Trim()
$apkPosix=(& $cygpath -u $handoffApk).Trim()
$bashEsc=$bash.Replace('%','%%')

$cmd=Join-Path $handoffDir 'RUN_P6_PHYSICAL.cmd'
Write-Utf8NoBom $cmd @(
  '@echo off',
  'setlocal',
  'title SOS RAMZOR - P6 PHYSICAL SAME APK',
  'echo =================================================',
  'echo SOS P6 - PHYSICAL ANDROID + SIM/CARRIER',
  "echo Source SHA : $RcSha",
  "echo APK SHA256 : $CanonicalApkSha",
  'echo Same exact APK from P5. No rebuild.',
  'echo =================================================',
  'echo.',
  ('"' + $bashEsc + '" -lc "cd ''' + $repoPosix + ''' && bash ci/p5_to_p6_handoff.sh ''' + $receiptPosix + ''' ''' + $apkPosix + '''"'),
  'set "RC=%ERRORLEVEL%"',
  'echo.',
  'if "%RC%"=="0" (',
  '  echo P6 execution script completed. Review generated dist\p6 evidence before any PASS claim.',
  ') else (',
  '  echo P6 is not complete. No PASS was claimed.',
  ')',
  'exit /b %RC%'
)

Write-Host "P6_HANDOFF_READY: $handoffDir" -ForegroundColor Green
Write-Host "P5 receipt + exact APK hash verified. P6 PASS is NOT claimed." -ForegroundColor Yellow
exit 0
 -or
       $proof -notmatch '(?m)^state=denied\r?
  if($actual -ne $CanonicalApkSha){ continue }

  $selected=[pscustomobject]@{
    Dir=$dir.FullName
    Receipt=$receipt
    Apk=$apk
    ReceiptObject=$r
    ApkSha=$actual
  }
  break
}

if(-not $selected){
  Fail 'No current-contract P5 PASS bound to the exact canonical APK was found. P6 handoff cannot be prepared.' 9
}

$bash=Resolve-GitBash
if(-not $bash){ Fail 'Git Bash is required to validate the canonical P5 receipt before P6 handoff.' 11 }
$cygpath=Resolve-Cygpath $bash
if(-not $cygpath){ Fail 'cygpath.exe is required to validate the canonical P5 receipt.' 12 }
$repoPosix=(& $cygpath -u $RepoRoot).Trim()
$selectedReceiptPosix=(& $cygpath -u $selected.Receipt).Trim()
if(-not $repoPosix -or -not $selectedReceiptPosix){ Fail 'Could not map selected P5 receipt into Git Bash.' 12 }
& $bash -lc "cd '$repoPosix' && bash ci/p5_receipt_contract_check.sh '$selectedReceiptPosix'"
if($LASTEXITCODE -ne 0){ Fail 'Selected P5 receipt failed the canonical receipt contract validator.' 9 }

$handoffDir=Join-Path $selected.Dir 'P6_HANDOFF'
New-Item -ItemType Directory -Force -Path $handoffDir | Out-Null

$handoffReceipt=Join-Path $handoffDir 'P5_RECEIPT.json'
$handoffApk=Join-Path $handoffDir 'SOS_CURRENT_TEST.apk'
Copy-Item -LiteralPath $selected.Receipt -Destination $handoffReceipt -Force
Copy-Item -LiteralPath $selected.Apk -Destination $handoffApk -Force

if((Sha256 $handoffApk) -ne $CanonicalApkSha){ Fail 'Copied P6 handoff APK hash mismatch.' 10 }

$status=Join-Path $handoffDir 'P6_HANDOFF_PREPARED.txt'
Write-Utf8NoBom $status @(
  'result=READY_FOR_P6_PHYSICAL_EXECUTION',
  'p6_pass_claimed=0',
  'p5_prerequisite=PASS',
  "source_sha=$RcSha",
  "apk_sha256=$CanonicalApkSha",
  'same_apk_required=1',
  'physical_android_required=1',
  'sim_carrier_required=1',
  'real_sms_acceptance_required=1',
  'next=RUN_P6_PHYSICAL.cmd'
)

$handoffJson=Join-Path $handoffDir 'P6_HANDOFF_PREPARED.json'
$handoffObject=[ordered]@{
  schemaVersion=1
  kind='SOS_P6_HANDOFF_PREPARED'
  result='READY_FOR_PHYSICAL_DEVICE'
  p6Pass=$false
  p5Prerequisite='PASS'
  sourceSha=$RcSha
  apkSha256=$CanonicalApkSha
  p5Receipt=$handoffReceipt
  exactApk=$handoffApk
  sameApkRequired=$true
  physicalAndroidRequired=$true
  simCarrierRequired=$true
  carrierSmsAcceptanceVerified=$false
}
$json=$handoffObject | ConvertTo-Json -Depth 4
[IO.File]::WriteAllText($handoffJson,$json,$Utf8NoBom)

$repoPosix=(& $cygpath -u $RepoRoot).Trim()
$receiptPosix=(& $cygpath -u $handoffReceipt).Trim()
$apkPosix=(& $cygpath -u $handoffApk).Trim()
$bashEsc=$bash.Replace('%','%%')

$cmd=Join-Path $handoffDir 'RUN_P6_PHYSICAL.cmd'
Write-Utf8NoBom $cmd @(
  '@echo off',
  'setlocal',
  'title SOS RAMZOR - P6 PHYSICAL SAME APK',
  'echo =================================================',
  'echo SOS P6 - PHYSICAL ANDROID + SIM/CARRIER',
  "echo Source SHA : $RcSha",
  "echo APK SHA256 : $CanonicalApkSha",
  'echo Same exact APK from P5. No rebuild.',
  'echo =================================================',
  'echo.',
  ('"' + $bashEsc + '" -lc "cd ''' + $repoPosix + ''' && bash ci/p5_to_p6_handoff.sh ''' + $receiptPosix + ''' ''' + $apkPosix + '''"'),
  'set "RC=%ERRORLEVEL%"',
  'echo.',
  'if "%RC%"=="0" (',
  '  echo P6 execution script completed. Review generated dist\p6 evidence before any PASS claim.',
  ') else (',
  '  echo P6 is not complete. No PASS was claimed.',
  ')',
  'exit /b %RC%'
)

Write-Host "P6_HANDOFF_READY: $handoffDir" -ForegroundColor Green
Write-Host "P5 receipt + exact APK hash verified. P6 PASS is NOT claimed." -ForegroundColor Yellow
exit 0
){
      $permissionEvidenceValid=$false
      break
    }
    $permissionEvidence += $path
  }
  if(-not $permissionEvidenceValid){ continue }

  $actual=Sha256 $apk
  if($actual -ne $CanonicalApkSha){ continue }

  $selected=[pscustomobject]@{
    Dir=$dir.FullName
    Receipt=$receipt
    Apk=$apk
    ReceiptObject=$r
    ApkSha=$actual
  }
  break
}

if(-not $selected){
  Fail 'No current-contract P5 PASS bound to the exact canonical APK was found. P6 handoff cannot be prepared.' 9
}

$bash=Resolve-GitBash
if(-not $bash){ Fail 'Git Bash is required to validate the canonical P5 receipt before P6 handoff.' 11 }
$cygpath=Resolve-Cygpath $bash
if(-not $cygpath){ Fail 'cygpath.exe is required to validate the canonical P5 receipt.' 12 }
$repoPosix=(& $cygpath -u $RepoRoot).Trim()
$selectedReceiptPosix=(& $cygpath -u $selected.Receipt).Trim()
if(-not $repoPosix -or -not $selectedReceiptPosix){ Fail 'Could not map selected P5 receipt into Git Bash.' 12 }
& $bash -lc "cd '$repoPosix' && bash ci/p5_receipt_contract_check.sh '$selectedReceiptPosix'"
if($LASTEXITCODE -ne 0){ Fail 'Selected P5 receipt failed the canonical receipt contract validator.' 9 }

$handoffDir=Join-Path $selected.Dir 'P6_HANDOFF'
New-Item -ItemType Directory -Force -Path $handoffDir | Out-Null

$handoffReceipt=Join-Path $handoffDir 'P5_RECEIPT.json'
$handoffApk=Join-Path $handoffDir 'SOS_CURRENT_TEST.apk'
Copy-Item -LiteralPath $selected.Receipt -Destination $handoffReceipt -Force
Copy-Item -LiteralPath $selected.Apk -Destination $handoffApk -Force

if((Sha256 $handoffApk) -ne $CanonicalApkSha){ Fail 'Copied P6 handoff APK hash mismatch.' 10 }

$status=Join-Path $handoffDir 'P6_HANDOFF_PREPARED.txt'
Write-Utf8NoBom $status @(
  'result=READY_FOR_P6_PHYSICAL_EXECUTION',
  'p6_pass_claimed=0',
  'p5_prerequisite=PASS',
  "source_sha=$RcSha",
  "apk_sha256=$CanonicalApkSha",
  'same_apk_required=1',
  'physical_android_required=1',
  'sim_carrier_required=1',
  'real_sms_acceptance_required=1',
  'next=RUN_P6_PHYSICAL.cmd'
)

$handoffJson=Join-Path $handoffDir 'P6_HANDOFF_PREPARED.json'
$handoffObject=[ordered]@{
  schemaVersion=1
  kind='SOS_P6_HANDOFF_PREPARED'
  result='READY_FOR_PHYSICAL_DEVICE'
  p6Pass=$false
  p5Prerequisite='PASS'
  sourceSha=$RcSha
  apkSha256=$CanonicalApkSha
  p5Receipt=$handoffReceipt
  exactApk=$handoffApk
  sameApkRequired=$true
  physicalAndroidRequired=$true
  simCarrierRequired=$true
  carrierSmsAcceptanceVerified=$false
}
$json=$handoffObject | ConvertTo-Json -Depth 4
[IO.File]::WriteAllText($handoffJson,$json,$Utf8NoBom)

$repoPosix=(& $cygpath -u $RepoRoot).Trim()
$receiptPosix=(& $cygpath -u $handoffReceipt).Trim()
$apkPosix=(& $cygpath -u $handoffApk).Trim()
$bashEsc=$bash.Replace('%','%%')

$cmd=Join-Path $handoffDir 'RUN_P6_PHYSICAL.cmd'
Write-Utf8NoBom $cmd @(
  '@echo off',
  'setlocal',
  'title SOS RAMZOR - P6 PHYSICAL SAME APK',
  'echo =================================================',
  'echo SOS P6 - PHYSICAL ANDROID + SIM/CARRIER',
  "echo Source SHA : $RcSha",
  "echo APK SHA256 : $CanonicalApkSha",
  'echo Same exact APK from P5. No rebuild.',
  'echo =================================================',
  'echo.',
  ('"' + $bashEsc + '" -lc "cd ''' + $repoPosix + ''' && bash ci/p5_to_p6_handoff.sh ''' + $receiptPosix + ''' ''' + $apkPosix + '''"'),
  'set "RC=%ERRORLEVEL%"',
  'echo.',
  'if "%RC%"=="0" (',
  '  echo P6 execution script completed. Review generated dist\p6 evidence before any PASS claim.',
  ') else (',
  '  echo P6 is not complete. No PASS was claimed.',
  ')',
  'exit /b %RC%'
)

Write-Host "P6_HANDOFF_READY: $handoffDir" -ForegroundColor Green
Write-Host "P5 receipt + exact APK hash verified. P6 PASS is NOT claimed." -ForegroundColor Yellow
exit 0
