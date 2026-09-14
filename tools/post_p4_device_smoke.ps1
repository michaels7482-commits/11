param(
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT"
)

$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$PackageName='app.lomehakim.sos'

function Write-Utf8NoBom([string]$Path,[string[]]$Lines) {
  [IO.File]::WriteAllLines($Path,$Lines,[Text.UTF8Encoding]::new($false))
}

function Find-PassEvidenceDir {
  if (-not (Test-Path $OutputRoot)) { return $null }
  $dirs = Get-ChildItem $OutputRoot -Directory -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending
  foreach ($dir in $dirs) {
    $status = Join-Path $dir.FullName 'status.txt'
    $source = Join-Path $dir.FullName 'SOURCE_COMMIT.txt'
    if (-not (Test-Path $status) -or -not (Test-Path $source)) { continue }
    if (-not (Select-String -Path $status -SimpleMatch 'result=PASS' -Quiet)) { continue }
    $sha=(Get-Content $source -Raw).Trim()
    if ($sha -notmatch '^[0-9a-f]{40}$') { continue }
    $apk=Get-ChildItem $dir.FullName -Filter '*.apk' -File -ErrorAction SilentlyContinue | Sort-Object Length -Descending | Select-Object -First 1
    if ($apk -and $apk.Length -gt 0) { return [pscustomobject]@{ Dir=$dir.FullName; Sha=$sha; Apk=$apk.FullName } }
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

$evidence=Find-PassEvidenceDir
if (-not $evidence) { Write-Host 'DEVICE_SMOKE_SKIP: no local P4 PASS evidence found.' -ForegroundColor Yellow; exit 0 }
$receipt=Join-Path $evidence.Dir 'DEVICE_SMOKE.txt'
$adb=Resolve-Adb
if (-not $adb) {
  Write-Utf8NoBom $receipt @('result=SKIP','reason=ADB_UNAVAILABLE','sms_sent=0','permissions_modified=0','p6_send_path_tested=0')
  Write-Host 'DEVICE_SMOKE_SKIP: adb unavailable.' -ForegroundColor Yellow
  exit 0
}

$lines=& $adb devices 2>&1
if ($LASTEXITCODE -ne 0) {
  Write-Utf8NoBom $receipt @('result=SKIP','reason=ADB_DEVICES_FAILED','sms_sent=0','permissions_modified=0','p6_send_path_tested=0')
  exit 0
}
$serials=@()
foreach ($line in $lines) {
  if ($line -match '^([^\s]+)\s+device$') { $serials += $Matches[1] }
}
if ($serials.Count -eq 0) {
  Write-Utf8NoBom $receipt @('result=SKIP','reason=NO_AUTHORIZED_DEVICE','sms_sent=0','permissions_modified=0','p6_send_path_tested=0')
  Write-Host 'DEVICE_SMOKE_SKIP: no authorized Android device.' -ForegroundColor Yellow
  exit 0
}

$targets=@()
foreach ($serial in $serials) {
  $qemu=((& $adb -s $serial shell getprop ro.kernel.qemu 2>$null) | Out-String).Trim()
  $type=if ($qemu -eq '1' -or $serial -like 'emulator-*') { 'emulator' } else { 'physical' }
  $targets += [pscustomobject]@{ Serial=$serial; Type=$type }
}
$physical=@($targets | Where-Object Type -eq 'physical')
$emulators=@($targets | Where-Object Type -eq 'emulator')
if ($physical.Count -eq 1) { $target=$physical[0] }
elseif ($physical.Count -eq 0 -and $emulators.Count -eq 1) { $target=$emulators[0] }
else {
  Write-Utf8NoBom $receipt @('result=SKIP','reason=AMBIGUOUS_DEVICE_TARGET','sms_sent=0','permissions_modified=0','p6_send_path_tested=0')
  Write-Host 'DEVICE_SMOKE_SKIP: target is ambiguous; no device was modified.' -ForegroundColor Yellow
  exit 0
}

$manufacturer=((& $adb -s $target.Serial shell getprop ro.product.manufacturer 2>$null) | Out-String).Trim()
$model=((& $adb -s $target.Serial shell getprop ro.product.model 2>$null) | Out-String).Trim()
$sdk=((& $adb -s $target.Serial shell getprop ro.build.version.sdk 2>$null) | Out-String).Trim()

Write-Host "Installing verified P4 APK on $($target.Type) device..." -ForegroundColor Cyan
& $adb -s $target.Serial install -r -t $evidence.Apk | Out-Host
if ($LASTEXITCODE -ne 0) {
  Write-Utf8NoBom $receipt @('result=FAIL','reason=APK_INSTALL_FAILED',"device_type=$($target.Type)",'sms_sent=0','permissions_modified=0','p6_send_path_tested=0')
  exit 3
}

$pm=((& $adb -s $target.Serial shell pm path $PackageName 2>$null) | Out-String).Trim()
if ($pm -notmatch '^package:') {
  Write-Utf8NoBom $receipt @('result=FAIL','reason=PACKAGE_NOT_INSTALLED',"device_type=$($target.Type)",'sms_sent=0','permissions_modified=0','p6_send_path_tested=0')
  exit 4
}

$dump=((& $adb -s $target.Serial shell dumpsys package $PackageName 2>$null) | Out-String)
$versionName='UNKNOWN'; $versionCode='UNKNOWN'; $targetSdk='UNKNOWN'
if ($dump -match 'versionName=([^\r\n\s]+)') { $versionName=$Matches[1] }
if ($dump -match 'versionCode=(\d+)') { $versionCode=$Matches[1] }
if ($dump -match 'targetSdk=(\d+)') { $targetSdk=$Matches[1] }
$sendSmsDeclared=if ($dump -match 'android\.permission\.SEND_SMS') { '1' } else { '0' }

& $adb -s $target.Serial shell monkey -p $PackageName -c android.intent.category.LAUNCHER 1 | Out-Null
$launchRc=$LASTEXITCODE

Write-Utf8NoBom $receipt @(
  'result=PASS',
  "source_sha=$($evidence.Sha)",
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
  "launcher_attempt_exit_code=$launchRc",
  'sms_sent=0',
  'permissions_modified=0',
  'p6_send_path_tested=0'
)
Write-Host "DEVICE_SMOKE_PASS: $($target.Type) device installed and package verified. No SMS was sent and no permission was changed." -ForegroundColor Green
exit 0
