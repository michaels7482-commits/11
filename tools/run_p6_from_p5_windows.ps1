param(
  [Parameter(Mandatory=$true)]
  [string]$Handoff
)

$ErrorActionPreference='Stop'
$RcSha='af6f71cc14e8721022f0e1aa442d11b9b4d52223'
$ApkSha='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path

function Fail([string]$Message,[int]$Code=2){
  Write-Host "P6_WINDOWS_FAIL: $Message" -ForegroundColor Red
  exit $Code
}
function Resolve-AndroidHome {
  foreach($p in @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,(Join-Path $env:LOCALAPPDATA 'Android\Sdk')) | Where-Object { $_ }){
    if(Test-Path $p){ return $p }
  }
  return $null
}

if(-not (Test-Path -LiteralPath $Handoff)){ Fail "handoff missing: $Handoff" 3 }
try { $h=Get-Content -Raw -LiteralPath $Handoff | ConvertFrom-Json } catch { Fail "handoff JSON invalid: $($_.Exception.Message)" 4 }

if($h.schemaVersion -ne 1 -or $h.kind -ne 'SOS_P6_HANDOFF_PREPARED'){ Fail 'unexpected handoff contract' 5 }
if($h.result -ne 'READY_FOR_PHYSICAL_DEVICE' -or $h.p6Pass -ne $false){ Fail 'handoff is not ready/fail-closed' 6 }
if(
  $h.sameApkRequired -ne $true -or
  $h.physicalAndroidRequired -ne $true -or
  $h.simCarrierRequired -ne $true -or
  $h.carrierSmsAcceptanceVerified -ne $false
){
  Fail 'handoff safety requirements are missing or already over-claimed' 6
}
if($h.sourceSha -ne $RcSha -or $h.apkSha256 -ne $ApkSha){ Fail 'handoff identity mismatch' 7 }

$receipt=[string]$h.p5Receipt
$apk=[string]$h.exactApk
if(-not (Test-Path -LiteralPath $receipt)){ Fail "P5 receipt missing: $receipt" 8 }
if(-not (Test-Path -LiteralPath $apk)){ Fail "canonical APK missing: $apk" 9 }
$actual=(Get-FileHash -LiteralPath $apk -Algorithm SHA256).Hash.ToLowerInvariant()
if($actual -ne $ApkSha){ Fail "canonical APK hash mismatch: $actual" 10 }

$bashCandidates=@(
  "$env:ProgramFiles\Git\bin\bash.exe",
  "$env:ProgramFiles\Git\usr\bin\bash.exe"
) | Where-Object { $_ -and (Test-Path $_) }
if($bashCandidates.Count -eq 0){ Fail 'Git Bash is required for canonical P6 gate.' 11 }
$bash=$bashCandidates[0]
$binDir=Split-Path $bash -Parent
$cygpath=Join-Path $binDir 'cygpath.exe'
if(-not (Test-Path $cygpath)){
  $cygpath=Join-Path (Split-Path $binDir -Parent) 'usr\bin\cygpath.exe'
}
if(-not (Test-Path $cygpath)){ Fail 'cygpath.exe not found.' 12 }

$sdk=Resolve-AndroidHome
if(-not $sdk){ Fail 'Android SDK not found; P6 requires adb for the physical device.' 13 }
$adb=Join-Path $sdk 'platform-tools\adb.exe'
if(-not (Test-Path $adb)){ Fail "adb.exe missing: $adb" 14 }
$env:ANDROID_HOME=$sdk
$env:ANDROID_SDK_ROOT=$sdk
$env:Path="$(Join-Path $sdk 'platform-tools');$env:Path"

$repoPosix=(& $cygpath -u $RepoRoot).Trim()
$receiptPosix=(& $cygpath -u (Resolve-Path -LiteralPath $receipt).Path).Trim()
$apkPosix=(& $cygpath -u (Resolve-Path -LiteralPath $apk).Path).Trim()
if(-not $repoPosix -or -not $receiptPosix -or -not $apkPosix){ Fail 'Windows-to-POSIX path conversion failed.' 15 }

Write-Host 'SOS P6 — canonical same-APK physical gate' -ForegroundColor Cyan
Write-Host "source=$RcSha"
Write-Host "apk_sha256=$ApkSha"
Write-Host 'Requirement: exactly one authorized physical Android device with SIM READY.' -ForegroundColor Yellow

& $bash -lc "cd '$repoPosix' && export PATH='$( (& $cygpath -u (Join-Path $sdk 'platform-tools')).Trim() )':\$PATH && bash ci/p5_to_p6_handoff.sh '$receiptPosix' '$apkPosix'"
$code=$LASTEXITCODE
if($code -ne 0){ Fail "canonical P6 gate stopped with exit code $code" $code }

$status=Join-Path $RepoRoot 'dist\p6\P6_STATUS.txt'
if(-not (Test-Path $status)){ Fail 'P6_STATUS.txt missing after gate.' 16 }
$raw=Get-Content -Raw -LiteralPath $status
if($raw -notmatch '(?m)^result=PARTIAL_PASS\\s*$'){ Fail 'physical pre-carrier gate did not reach PARTIAL_PASS.' 17 }
if($raw -notmatch '(?m)^physical_installed_exact_apk_verified=1\\s*$'){ Fail 'physical installed exact-APK proof missing.' 18 }
if($raw -notmatch '(?m)^installer_identity_verified=1\\s*$'){ Fail 'installer identity proof missing.' 19 }
if($raw -notmatch '(?m)^send_sms_grantability_verified=1\\s*$'){ Fail 'SEND_SMS hard-restricted grantability proof missing.' 20 }
if($raw -notmatch '(?m)^send_sms_held_verified=1\\s*$'){ Fail 'SEND_SMS held-state proof missing.' 21 }
if($raw -notmatch '(?m)^carrier_sms_acceptance_verified=0\\s*$'){ Fail 'carrier acceptance truth boundary missing.' 22 }

Write-Host 'P6 PHYSICAL PRE-CARRIER PASS.' -ForegroundColor Green
Write-Host 'Same APK installed/launched on physical Android with SIM READY; installer identity and SEND_SMS grantability/held-state are proven.' -ForegroundColor Green
Write-Host 'P6 is NOT complete yet: real carrier/SMS cases still require evidence.' -ForegroundColor Yellow
exit 0
){ Fail 'physical installed exact-APK proof missing.' 18 }
if($raw -notmatch '(?m)^installer_identity_verified=1\s*
Write-Host 'P6 PHYSICAL PRE-CARRIER PASS.' -ForegroundColor Green
Write-Host 'Same APK installed/launched on physical Android with SIM READY.' -ForegroundColor Green
Write-Host 'P6 is NOT complete yet: real carrier/SMS cases still require evidence.' -ForegroundColor Yellow
exit 0
){ Fail 'installer identity proof missing.' 19 }
if($raw -notmatch '(?m)^send_sms_grantability_verified=1\s*
Write-Host 'P6 PHYSICAL PRE-CARRIER PASS.' -ForegroundColor Green
Write-Host 'Same APK installed/launched on physical Android with SIM READY.' -ForegroundColor Green
Write-Host 'P6 is NOT complete yet: real carrier/SMS cases still require evidence.' -ForegroundColor Yellow
exit 0
){ Fail 'SEND_SMS hard-restricted grantability proof missing.' 20 }
if($raw -notmatch '(?m)^send_sms_held_verified=1\s*
Write-Host 'P6 PHYSICAL PRE-CARRIER PASS.' -ForegroundColor Green
Write-Host 'Same APK installed/launched on physical Android with SIM READY.' -ForegroundColor Green
Write-Host 'P6 is NOT complete yet: real carrier/SMS cases still require evidence.' -ForegroundColor Yellow
exit 0
){ Fail 'SEND_SMS held-state proof missing.' 21 }
if($raw -notmatch '(?m)^carrier_sms_acceptance_verified=0\s*
Write-Host 'P6 PHYSICAL PRE-CARRIER PASS.' -ForegroundColor Green
Write-Host 'Same APK installed/launched on physical Android with SIM READY.' -ForegroundColor Green
Write-Host 'P6 is NOT complete yet: real carrier/SMS cases still require evidence.' -ForegroundColor Yellow
exit 0
){ Fail 'carrier acceptance truth boundary missing.' 22 }

Write-Host 'P6 PHYSICAL PRE-CARRIER PASS.' -ForegroundColor Green
Write-Host 'Same APK installed/launched on physical Android with SIM READY.' -ForegroundColor Green
Write-Host 'P6 is NOT complete yet: real carrier/SMS cases still require evidence.' -ForegroundColor Yellow
exit 0
