param(
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT"
)

$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$PackageName='app.lomehakim.sos'
$Utf8NoBom=[Text.UTF8Encoding]::new($false)

function Write-Utf8NoBom([string]$Path,[string[]]$Lines) {
  [IO.File]::WriteAllLines($Path,$Lines,$Utf8NoBom)
}
function Write-Utf8Text([string]$Path,[string]$Text) {
  [IO.File]::WriteAllText($Path,($Text -replace "`r`n","`n"),$Utf8NoBom)
}
function Sha256([string]$Path) {
  return (Get-FileHash -Algorithm SHA256 $Path).Hash.ToLowerInvariant()
}
function Find-PassEvidenceDir {
  if (-not (Test-Path $OutputRoot)) { return $null }
  $dirs = Get-ChildItem $OutputRoot -Directory -ErrorAction SilentlyContinue | Sort-Object LastWriteTimeUtc -Descending
  foreach ($dir in $dirs) {
    $status = Join-Path $dir.FullName 'status.txt'
    $source = Join-Path $dir.FullName 'SOURCE_COMMIT.txt'
    $repro = Join-Path $dir.FullName 'REPRODUCIBILITY.txt'
    $verify = Join-Path $dir.FullName 'ARTIFACT_VERIFICATION.json'
    $log = Join-Path $dir.FullName 'build.log'
    if (-not (Test-Path $status) -or -not (Test-Path $source) -or -not (Test-Path $repro) -or -not (Test-Path $verify) -or -not (Test-Path $log)) { continue }
    if (-not (Select-String -Path $status -Pattern '^result=PASS\s*$' -Quiet)) { continue }
    if (-not (Select-String -Path $repro -Pattern '^REPRODUCIBILITY_PASS=1\s*$' -Quiet)) { continue }
    if ((Get-Item $log).Length -le 0) { continue }
    $sha=(Get-Content $source -Raw).Trim().ToLowerInvariant()
    if ($sha -notmatch '^[0-9a-f]{40}$') { continue }
    try { $meta=Get-Content $verify -Raw | ConvertFrom-Json } catch { continue }
    if ($meta.schemaVersion -ne 3 -or $meta.result -ne 'PASS' -or $meta.buildToolsVersion -ne '36.0.0' -or $meta.zipalign16k -ne 'PASS' -or $meta.aabSignatureState -ne 'UNSIGNED_VERIFIED' -or $meta.playUploadReady -ne $false) { continue }
    $apks=@(Get-ChildItem $dir.FullName -Filter 'LO_MEHAKIM_SOS_TEST_*.apk' -File -ErrorAction SilentlyContinue)
    if ($apks.Count -ne 1 -or $apks[0].Length -le 0) { continue }
    $apkSha=Sha256 $apks[0].FullName
    if ($apkSha -ne ([string]$meta.apk.sha256).ToLowerInvariant()) { continue }
    return [pscustomobject]@{ Dir=$dir.FullName; Sha=$sha; Apk=$apks[0].FullName; ApkSha=$apkSha }
  }
  return $null
}
function Resolve-Adb {
  $cmd=Get-Command adb -ErrorAction SilentlyContinue
  if ($cmd) { return $cmd.Source }
  $candidates=@()
  if ($env:ANDROID_HOME) { $candidates += (Join-Path $env:ANDROID_HOME 'platform-tools\adb.exe') }
  if ($env:ANDROID_SDK_ROOT) { $candidates += (Join-Path $env:ANDROID_SDK_ROOT 'platform-tools\adb.exe') }
  if ($env:LOCALAPPDATA) { $candidates += (Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe') }
  return ($candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1)
}
function AdbText([string]$Adb,[string]$Serial,[string[]]$Args) {
  $text=(& $Adb -s $Serial @Args 2>&1 | Out-String).Trim()
  return [pscustomobject]@{ Text=$text; Code=$LASTEXITCODE }
}

$evidence=Find-PassEvidenceDir
if (-not $evidence) { Write-Host 'DEVICE_SMOKE_SKIP: no exact verified/reproducible local P4 PASS evidence found.' -ForegroundColor Yellow; exit 0 }
$receipt=Join-Path $evidence.Dir 'DEVICE_SMOKE.txt'
$adb=Resolve-Adb
if (-not $adb) {
  Write-Utf8NoBom $receipt @('result=SKIP','reason=ADB_UNAVAILABLE',"source_sha=$($evidence.Sha)",'sms_sent=0','permissions_modified=0','physical_baseline_authority=0','p6_send_path_tested=0','carrier_acceptance=0')
  Write-Host 'DEVICE_SMOKE_SKIP: adb unavailable.' -ForegroundColor Yellow
  exit 0
}

& $adb start-server | Out-Null
$lines=& $adb devices -l 2>&1
if ($LASTEXITCODE -ne 0) {
  Write-Utf8NoBom $receipt @('result=SKIP','reason=ADB_DEVICES_FAILED',"source_sha=$($evidence.Sha)",'sms_sent=0','permissions_modified=0','physical_baseline_authority=0','p6_send_path_tested=0','carrier_acceptance=0')
  exit 0
}
$targets=@()
foreach ($line in $lines) {
  if ($line -match '^([^\s]+)\s+device(?:\s|$)') {
    $serial=$Matches[1]
    $qemu=((AdbText $adb $serial @('shell','getprop','ro.kernel.qemu')).Text)
    $type=if ($qemu -eq '1' -or $serial -like 'emulator-*') { 'emulator' } else { 'physical' }
    $targets += [pscustomobject]@{ Serial=$serial; Type=$type }
  }
}
$physical=@($targets | Where-Object Type -eq 'physical')
$emulators=@($targets | Where-Object Type -eq 'emulator')
if ($physical.Count -eq 1) { $target=$physical[0] }
elseif ($physical.Count -eq 0 -and $emulators.Count -eq 1) { $target=$emulators[0] }
else {
  $reason=if ($targets.Count -eq 0) { 'NO_AUTHORIZED_DEVICE' } else { 'AMBIGUOUS_DEVICE_TARGET' }
  Write-Utf8NoBom $receipt @('result=SKIP',"reason=$reason",'sms_sent=0','permissions_modified=0','physical_baseline_authority=0','p6_send_path_tested=0','carrier_acceptance=0')
  Write-Host "DEVICE_SMOKE_SKIP: $reason; no device was modified." -ForegroundColor Yellow
  exit 0
}

$manufacturer=(AdbText $adb $target.Serial @('shell','getprop','ro.product.manufacturer')).Text
$model=(AdbText $adb $target.Serial @('shell','getprop','ro.product.model')).Text
$sdk=(AdbText $adb $target.Serial @('shell','getprop','ro.build.version.sdk')).Text
$androidRelease=(AdbText $adb $target.Serial @('shell','getprop','ro.build.version.release')).Text
$securityPatch=(AdbText $adb $target.Serial @('shell','getprop','ro.build.version.security_patch')).Text
$simState=(AdbText $adb $target.Serial @('shell','getprop','gsm.sim.state')).Text
$multiSim=(AdbText $adb $target.Serial @('shell','getprop','persist.radio.multisim.config')).Text

Write-Host "Installing exact verified P4 APK on $($target.Type) device..." -ForegroundColor Cyan
$install=AdbText $adb $target.Serial @('install','-r','-t',$evidence.Apk)
Write-Utf8Text (Join-Path $evidence.Dir 'DEVICE_INSTALL.txt') ($install.Text + "`n")
if ($install.Code -ne 0 -or $install.Text -notmatch '(?m)Success') {
  Write-Utf8NoBom $receipt @('result=FAIL','reason=APK_INSTALL_FAILED',"source_sha=$($evidence.Sha)","apk_sha256=$($evidence.ApkSha)","device_type=$($target.Type)",'sms_sent=0','permissions_modified=0','physical_baseline_authority=0','p6_send_path_tested=0','carrier_acceptance=0')
  Write-Host 'DEVICE_SMOKE_FAIL: install failed. Existing app data/signature was NOT removed automatically.' -ForegroundColor Red
  exit 3
}

$pm=(AdbText $adb $target.Serial @('shell','pm','path',$PackageName)).Text
if ($pm -notmatch '^package:') {
  Write-Utf8NoBom $receipt @('result=FAIL','reason=PACKAGE_NOT_INSTALLED',"source_sha=$($evidence.Sha)","device_type=$($target.Type)",'sms_sent=0','permissions_modified=0','physical_baseline_authority=0','p6_send_path_tested=0','carrier_acceptance=0')
  exit 4
}

$dump=(AdbText $adb $target.Serial @('shell','dumpsys','package',$PackageName)).Text
Write-Utf8Text (Join-Path $evidence.Dir 'DEVICE_PACKAGE_DUMPSYS.txt') ($dump + "`n")
$versionName='UNKNOWN'; $versionCode='UNKNOWN'; $targetSdk='UNKNOWN'
if ($dump -match 'versionName=([^\r\n\s]+)') { $versionName=$Matches[1] }
if ($dump -match 'versionCode=(\d+)') { $versionCode=$Matches[1] }
if ($dump -match 'targetSdk=(\d+)') { $targetSdk=$Matches[1] }
$sendSmsDeclared=if ($dump -match 'android\.permission\.SEND_SMS') { '1' } else { '0' }

$launch=AdbText $adb $target.Serial @('shell','monkey','-p',$PackageName,'-c','android.intent.category.LAUNCHER','1')
Write-Utf8Text (Join-Path $evidence.Dir 'DEVICE_LAUNCH.txt') ($launch.Text + "`n")
Start-Sleep -Seconds 3

$physicalAuthority=if ($target.Type -eq 'physical') { '1' } else { '0' }
$extraDir=Join-Path $evidence.Dir 'PHYSICAL_EVIDENCE'
if ($target.Type -eq 'physical') {
  New-Item -ItemType Directory -Force -Path $extraDir | Out-Null
  Write-Utf8NoBom (Join-Path $extraDir 'DEVICE_IDENTITY.txt') @("manufacturer=$manufacturer","model=$model","android_release=$androidRelease","api_level=$sdk","security_patch=$securityPatch","sim_state_observed=$simState","multisim_config_observed=$multiSim")
  Write-Utf8Text (Join-Path $extraDir 'DEVICE_FEATURES.txt') ((AdbText $adb $target.Serial @('shell','pm','list','features')).Text + "`n")
  Write-Utf8Text (Join-Path $extraDir 'MEMINFO.txt') ((AdbText $adb $target.Serial @('shell','dumpsys','meminfo',$PackageName)).Text + "`n")
  $pid=(AdbText $adb $target.Serial @('shell','pidof',$PackageName)).Text
  if ($pid -match '^\d+$') {
    Write-Utf8Text (Join-Path $extraDir 'APP_LOGCAT.txt') ((AdbText $adb $target.Serial @('logcat',"--pid=$pid",'-d','-v','threadtime')).Text + "`n")
  } else {
    Write-Utf8NoBom (Join-Path $extraDir 'APP_LOGCAT.txt') @('APP_PROCESS_LOG_NOT_AVAILABLE')
  }
  $remotePng='/sdcard/sos_physical_precheck.png'
  $shot=AdbText $adb $target.Serial @('shell','screencap','-p',$remotePng)
  if ($shot.Code -eq 0) {
    & $adb -s $target.Serial pull $remotePng (Join-Path $extraDir 'LAUNCH_SCREEN.png') 2>&1 | Out-File -FilePath (Join-Path $extraDir 'SCREENSHOT_PULL.txt') -Encoding utf8
    & $adb -s $target.Serial shell rm -f $remotePng | Out-Null
  }
  $serialHash=[BitConverter]::ToString(([Security.Cryptography.SHA256]::Create()).ComputeHash([Text.Encoding]::UTF8.GetBytes($target.Serial))).Replace('-','').ToLowerInvariant()
  $json=[ordered]@{
    schemaVersion=1; result='PHYSICAL_BASELINE_PASS'; authority='P5_PHYSICAL_BASELINE_ONLY'; sourceCommit=$evidence.Sha; apkSha256=$evidence.ApkSha; packageName=$PackageName;
    deviceSerialHash=$serialHash; manufacturer=$manufacturer; model=$model; androidRelease=$androidRelease; apiLevel=$sdk; securityPatch=$securityPatch;
    simStateObserved=$simState; multiSimConfigObserved=$multiSim; install='PASS'; launch=if($launch.Code -eq 0){'PASS'}else{'FAIL'};
    smsDispatchEvidence='NOT_EXECUTED'; carrierAcceptance='NOT_SATISFIED'; dualSimDispatchAcceptance='NOT_SATISFIED'; playReleaseReady=$false
  }
  Write-Utf8Text (Join-Path $extraDir 'PHYSICAL_PRECHECK.json') (($json | ConvertTo-Json -Depth 5) + "`n")
}

Write-Utf8NoBom $receipt @(
  'result=PASS',
  "source_sha=$($evidence.Sha)",
  "apk_sha256=$($evidence.ApkSha)",
  "device_type=$($target.Type)",
  "manufacturer=$manufacturer",
  "model=$model",
  "device_sdk=$sdk",
  "package_name=$PackageName",
  'package_path_verified=1',
  "version_code=$versionCode",
  "version_name=$versionName",
  "target_sdk=$targetSdk",
  "send_sms_declared=$sendSmsDeclared",
  "launcher_attempt_exit_code=$($launch.Code)",
  "physical_baseline_authority=$physicalAuthority",
  "sim_state_observed=$simState",
  "multisim_config_observed=$multiSim",
  'sms_sent=0',
  'permissions_modified=0',
  'p6_send_path_tested=0',
  'carrier_acceptance=0',
  'dual_sim_dispatch_acceptance=0'
)
Write-Host "DEVICE_SMOKE_PASS: $($target.Type) device installed and exact package verified. No SMS was sent and no permission was changed." -ForegroundColor Green
if ($target.Type -eq 'physical') {
  Write-Host 'PHYSICAL_BASELINE_PASS: real-device evidence captured; live-SIM/carrier/dual-SIM dispatch remains a separate mandatory gate.' -ForegroundColor Green
}
exit 0
