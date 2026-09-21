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
    if(
      $proof -notmatch '(?m)^permission=android\.permission\.SEND_SMS\r?$' -or
      $proof -notmatch '(?m)^state=denied\r?$'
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
if(-not $repoPosix){ Fail 'Could not map repository into Git Bash.' 12 }

$handoffDir=Join-Path $selected.Dir 'P6_HANDOFF'
New-Item -ItemType Directory -Force -Path $handoffDir | Out-Null

$handoffReceipt=Join-Path $handoffDir 'P5_RECEIPT.json'
$handoffApk=Join-Path $handoffDir 'SOS_CURRENT_TEST.apk'
Copy-Item -LiteralPath $selected.Receipt -Destination $handoffReceipt -Force
Copy-Item -LiteralPath $selected.Apk -Destination $handoffApk -Force

foreach($proof in $selected.PermissionEvidence){
  Copy-Item -LiteralPath $proof -Destination (Join-Path $handoffDir (Split-Path $proof -Leaf)) -Force
}

# The canonical P5 validator is bundle-based: its visual review and every
# hash-bound sidecar must travel with the receipt. Validate the copied bundle,
# not the mutable source directory, to close both missing-sidecar and TOCTOU
# false-handoff paths.
$visualEvidenceNames=@(
  'P5_VISUAL_REVIEW.json',
  'p5-final.png',
  'p5-final.xml',
  'p5-fallback.png',
  'p5-fallback.xml',
  'P5_VISUAL_STATE.txt'
)
foreach($name in $visualEvidenceNames){
  $source=Join-Path $receiptDir $name
  if(-not (Test-Path -LiteralPath $source)){ Fail "Canonical P5 visual evidence missing: $name" 9 }
  Copy-Item -LiteralPath $source -Destination (Join-Path $handoffDir $name) -Force
}

# Independent handoff-stage re-hash of the APK bytes that P5 actually pulled
# back from the emulator. This is deliberately outside the P5 harness so a
# self-reported installedApkSha256 cannot be the only trust anchor.
$p5InstalledSource=Join-Path $receiptDir 'installed-base.apk'
if(-not (Test-Path -LiteralPath $p5InstalledSource)){ Fail 'P5 installed-base.apk evidence missing; independent re-hash cannot be performed.' 9 }
$p5InstalledHash=Sha256 $p5InstalledSource
if($p5InstalledHash -ne $CanonicalApkSha){ Fail "P5 installed-base.apk re-hash mismatch: $p5InstalledHash" 10 }
$p5InstalledCopy=Join-Path $handoffDir 'P5_INSTALLED_BASE.apk'
Copy-Item -LiteralPath $p5InstalledSource -Destination $p5InstalledCopy -Force
if((Sha256 $p5InstalledCopy) -ne $CanonicalApkSha){ Fail 'Copied P5 installed-base.apk changed during handoff.' 10 }

$handoffReceiptPosix=(& $cygpath -u $handoffReceipt).Trim()
if(-not $handoffReceiptPosix){ Fail 'Could not map copied P5 receipt into Git Bash.' 12 }
& $bash -lc "cd '$repoPosix' && bash ci/p5_receipt_contract_check.sh '$handoffReceiptPosix'"
if($LASTEXITCODE -ne 0){ Fail 'Copied P5 evidence bundle failed the canonical receipt contract validator.' 9 }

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
  'p5_installed_apk_rehash_verified=1',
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
  p5InstalledApkEvidence=$p5InstalledCopy
  p5InstalledApkRehashVerified=$true
  p5SendSmsDeniedBeforeAnyRed=$true
  p5SendSmsDeniedBeforeRed=$true
  p5SendSmsDeniedBeforeSend=$true
}
$json=$handoffObject | ConvertTo-Json -Depth 4
[IO.File]::WriteAllText($handoffJson,$json,$Utf8NoBom)

$cmd=Join-Path $handoffDir 'RUN_P6_PHYSICAL.cmd'
$wrapper=Join-Path $RepoRoot 'tools\run_p6_from_p5_windows.ps1'
$finalizer=Join-Path $RepoRoot 'tools\finalize_p6_carrier_acceptance.ps1'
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
  ('powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + $wrapper + '" -Handoff "' + $handoffJson + '"'),
  'set "RC=%ERRORLEVEL%"',
  'if not "%RC%"=="0" (',
  '  echo P6 pre-carrier gate stopped. No P6 PASS was claimed.',
  '  exit /b %RC%',
  ')',
  'echo.',
  'echo Pre-carrier evidence passed. Starting the final physical carrier acceptance.',
  'echo This final step does NOT send automatically; it waits for one explicit RED press on the phone.',
  ('powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + $finalizer + '" -Handoff "' + $handoffJson + '"'),
  'set "RC=%ERRORLEVEL%"',
  'if "%RC%"=="0" (',
  '  echo P6 PASS receipt validated.',
  ') else (',
  '  echo P6 is not complete. No PASS was claimed.',
  ')',
  'exit /b %RC%'
)

Write-Host "P6_HANDOFF_READY: $handoffDir" -ForegroundColor Green
Write-Host "P5 receipt + exact APK hash verified. P6 PASS is NOT claimed." -ForegroundColor Yellow
exit 0

