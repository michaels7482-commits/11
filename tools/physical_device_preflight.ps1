param(
  [string]$P4OutputRoot
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$PackageName = 'app.lomehakim.sos'

function Write-Utf8([string]$Path,[string]$Text) {
  [IO.File]::WriteAllText($Path,($Text -replace "`r`n","`n"),$Utf8NoBom)
}

function Fail([string]$Message,[int]$Code = 1) {
  Write-Error "SOS_PHYSICAL_PRECHECK_FAIL: $Message"
  exit $Code
}

function Find-LatestVerifiedP4([string]$Base) {
  if (-not $Base) { $Base = Join-Path $env:USERPROFILE 'LO_MEHAKIM_SOS_OUTPUT' }
  if (-not (Test-Path $Base)) { Fail "P4 output root not found: $Base" 2 }
  $dirs = Get-ChildItem -Path $Base -Directory -ErrorAction SilentlyContinue | Sort-Object LastWriteTimeUtc -Descending
  foreach ($dir in $dirs) {
    $status = Join-Path $dir.FullName 'status.txt'
    $source = Join-Path $dir.FullName 'SOURCE_COMMIT.txt'
    $repro = Join-Path $dir.FullName 'REPRODUCIBILITY.txt'
    $verify = Join-Path $dir.FullName 'ARTIFACT_VERIFICATION.json'
    $log = Join-Path $dir.FullName 'build.log'
    if ((Test-Path $status) -and (Test-Path $source) -and (Test-Path $repro) -and (Test-Path $verify) -and (Test-Path $log)) {
      $statusText = Get-Content $status -Raw
      $reproText = Get-Content $repro -Raw
      if ($statusText -match '(?m)^result=PASS\s*$' -and $reproText -match '(?m)^REPRODUCIBILITY_PASS=1\s*$' -and (Get-Item $log).Length -gt 0) {
        return $dir.FullName
      }
    }
  }
  Fail 'No verified P4 PASS output with reproducibility evidence was found.' 2
}

function Resolve-Adb {
  $candidates = New-Object System.Collections.Generic.List[string]
  foreach ($sdk in @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,(Join-Path $env:LOCALAPPDATA 'Android\Sdk'))) {
    if ($sdk) { $candidates.Add((Join-Path $sdk 'platform-tools\adb.exe')) }
  }
  $cmd = Get-Command adb -ErrorAction SilentlyContinue
  if ($cmd -and $cmd.Source) { $candidates.Add($cmd.Source) }
  foreach ($adb in ($candidates | Select-Object -Unique)) {
    if ($adb -and (Test-Path $adb)) { return $adb }
  }
  return $null
}

function Invoke-AdbText([string]$Adb,[string]$Serial,[string[]]$Args,[string]$EvidencePath,[switch]$AllowFailure) {
  $out = & $Adb -s $Serial @Args 2>&1 | Out-String
  $code = $LASTEXITCODE
  if ($EvidencePath) { Write-Utf8 $EvidencePath $out }
  if (-not $AllowFailure -and $code -ne 0) {
    Fail "adb $($Args -join ' ') exited $code. See $EvidencePath" 5
  }
  return [pscustomobject]@{ Text=$out.Trim(); ExitCode=$code }
}

$p4 = Find-LatestVerifiedP4 $P4OutputRoot
$sourceSha = (Get-Content (Join-Path $p4 'SOURCE_COMMIT.txt') -Raw).Trim().ToLowerInvariant()
if ($sourceSha -notmatch '^[0-9a-f]{40}$') { Fail 'SOURCE_COMMIT.txt is not a full SHA.' 2 }

$metaPath = Join-Path $p4 'ARTIFACT_VERIFICATION.json'
$meta = Get-Content $metaPath -Raw | ConvertFrom-Json
if ($meta.schemaVersion -ne 3 -or $meta.result -ne 'PASS' -or $meta.buildToolsVersion -ne '36.0.0' -or $meta.zipalign16k -ne 'PASS' -or $meta.aabSignatureState -ne 'UNSIGNED_VERIFIED' -or $meta.playUploadReady -ne $false) {
  Fail 'P4 artifact verification schema/contract is not acceptable for physical testing.' 2
}

$apks = @(Get-ChildItem -Path $p4 -File -Filter 'LO_MEHAKIM_SOS_TEST_*.apk')
if ($apks.Count -ne 1 -or $apks[0].Length -le 0) { Fail 'Expected exactly one non-empty verified SOS test APK in P4 output.' 2 }
$apk = $apks[0]
$actualHash = (Get-FileHash -Algorithm SHA256 $apk.FullName).Hash.ToLowerInvariant()
$expectedHash = ([string]$meta.apk.sha256).ToLowerInvariant()
if ($actualHash -ne $expectedHash) { Fail 'APK SHA-256 does not match ARTIFACT_VERIFICATION.json.' 2 }

$adb = Resolve-Adb
if (-not $adb) {
  Write-Utf8 (Join-Path $p4 'PHYSICAL_PENDING.txt') "state=ADB_NOT_AVAILABLE`nsource_sha=$sourceSha`nrelease_gate=PENDING`n"
  Write-Host 'PHYSICAL_PENDING: Android platform-tools/adb not available. P4 remains valid; no physical PASS claimed.' -ForegroundColor Yellow
  exit 3
}

& $adb start-server | Out-Null
$deviceLines = @(& $adb devices -l 2>&1)
$ready = @($deviceLines | Where-Object { $_ -match '^\S+\s+device(?:\s|$)' })
$unauthorized = @($deviceLines | Where-Object { $_ -match '^\S+\s+unauthorized(?:\s|$)' })
$offline = @($deviceLines | Where-Object { $_ -match '^\S+\s+offline(?:\s|$)' })
if ($ready.Count -eq 0) {
  $state = if ($unauthorized.Count -gt 0) { 'ADB_UNAUTHORIZED' } elseif ($offline.Count -gt 0) { 'ADB_OFFLINE' } else { 'NO_DEVICE' }
  Write-Utf8 (Join-Path $p4 'PHYSICAL_PENDING.txt') "state=$state`nsource_sha=$sourceSha`nrelease_gate=PENDING`n"
  Write-Host "PHYSICAL_PENDING: $state. P4 remains valid; no physical PASS claimed." -ForegroundColor Yellow
  exit 3
}
if ($ready.Count -ne 1) {
  Write-Utf8 (Join-Path $p4 'PHYSICAL_PENDING.txt') "state=AMBIGUOUS_MULTIPLE_DEVICES`ncount=$($ready.Count)`nsource_sha=$sourceSha`nrelease_gate=PENDING`n"
  Fail 'More than one authorized Android device is connected; refusing to guess a target.' 4
}

$serial = ($ready[0] -split '\s+')[0]
$safeSerial = ($serial -replace '[^A-Za-z0-9._-]','_')
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$evidence = Join-Path $p4 ("PHYSICAL_EVIDENCE\${stamp}_${safeSerial}")
New-Item -ItemType Directory -Force -Path $evidence | Out-Null
Write-Utf8 (Join-Path $evidence 'ADB_DEVICES.txt') (($deviceLines -join "`n") + "`n")

$manufacturer = (Invoke-AdbText $adb $serial @('shell','getprop','ro.product.manufacturer') (Join-Path $evidence 'MANUFACTURER.txt')).Text
$model = (Invoke-AdbText $adb $serial @('shell','getprop','ro.product.model') (Join-Path $evidence 'MODEL.txt')).Text
$androidRelease = (Invoke-AdbText $adb $serial @('shell','getprop','ro.build.version.release') (Join-Path $evidence 'ANDROID_RELEASE.txt')).Text
$apiLevel = (Invoke-AdbText $adb $serial @('shell','getprop','ro.build.version.sdk') (Join-Path $evidence 'API_LEVEL.txt')).Text
$securityPatch = (Invoke-AdbText $adb $serial @('shell','getprop','ro.build.version.security_patch') (Join-Path $evidence 'SECURITY_PATCH.txt')).Text
$abi = (Invoke-AdbText $adb $serial @('shell','getprop','ro.product.cpu.abilist') (Join-Path $evidence 'ABI_LIST.txt')).Text
$simState = (Invoke-AdbText $adb $serial @('shell','getprop','gsm.sim.state') (Join-Path $evidence 'SIM_STATE.txt') -AllowFailure).Text
$multiSim = (Invoke-AdbText $adb $serial @('shell','getprop','persist.radio.multisim.config') (Join-Path $evidence 'MULTISIM_CONFIG.txt') -AllowFailure).Text
Invoke-AdbText $adb $serial @('shell','wm','size') (Join-Path $evidence 'DISPLAY_SIZE.txt') | Out-Null
Invoke-AdbText $adb $serial @('shell','wm','density') (Join-Path $evidence 'DISPLAY_DENSITY.txt') | Out-Null
Invoke-AdbText $adb $serial @('shell','pm','list','features') (Join-Path $evidence 'DEVICE_FEATURES.txt') | Out-Null

$install = Invoke-AdbText $adb $serial @('install','-r','-t',$apk.FullName) (Join-Path $evidence 'INSTALL.txt') -AllowFailure
if ($install.ExitCode -ne 0 -or $install.Text -notmatch '(?m)Success') {
  Write-Utf8 (Join-Path $evidence 'RESULT.txt') "result=FAIL`nstage=INSTALL`nsource_sha=$sourceSha`napk_sha256=$actualHash`nrelease_gate=NOT_SATISFIED`n"
  Fail 'Verified APK could not be installed on the selected physical device. Existing app/signature or device policy may be the cause; no uninstall was performed automatically.' 5
}

$launch = Invoke-AdbText $adb $serial @('shell','monkey','-p',$PackageName,'-c','android.intent.category.LAUNCHER','1') (Join-Path $evidence 'LAUNCH.txt') -AllowFailure
if ($launch.ExitCode -ne 0) {
  Write-Utf8 (Join-Path $evidence 'RESULT.txt') "result=FAIL`nstage=LAUNCH`nsource_sha=$sourceSha`napk_sha256=$actualHash`nrelease_gate=NOT_SATISFIED`n"
  Fail 'Installed APK did not launch through the package launcher.' 5
}
Start-Sleep -Seconds 3

Invoke-AdbText $adb $serial @('shell','dumpsys','package',$PackageName) (Join-Path $evidence 'PACKAGE_DUMPSYS.txt') | Out-Null
Invoke-AdbText $adb $serial @('shell','dumpsys','meminfo',$PackageName) (Join-Path $evidence 'MEMINFO.txt') -AllowFailure | Out-Null
Invoke-AdbText $adb $serial @('shell','cmd','appops','get',$PackageName) (Join-Path $evidence 'APPOPS.txt') -AllowFailure | Out-Null

$pidResult = Invoke-AdbText $adb $serial @('shell','pidof',$PackageName) $null -AllowFailure
if ($pidResult.ExitCode -eq 0 -and $pidResult.Text -match '^\d+$') {
  Invoke-AdbText $adb $serial @('logcat',"--pid=$($pidResult.Text)",'-d','-v','threadtime') (Join-Path $evidence 'APP_LOGCAT.txt') -AllowFailure | Out-Null
} else {
  Write-Utf8 (Join-Path $evidence 'APP_LOGCAT.txt') "APP_PROCESS_LOG_NOT_AVAILABLE`n"
}

$remotePng = '/sdcard/sos_physical_precheck.png'
$shot = Invoke-AdbText $adb $serial @('shell','screencap','-p',$remotePng) (Join-Path $evidence 'SCREENSHOT_CAPTURE.txt') -AllowFailure
if ($shot.ExitCode -eq 0) {
  & $adb -s $serial pull $remotePng (Join-Path $evidence 'LAUNCH_SCREEN.png') 2>&1 | Out-File -FilePath (Join-Path $evidence 'SCREENSHOT_PULL.txt') -Encoding utf8
  & $adb -s $serial shell rm -f $remotePng | Out-Null
}

$result = [ordered]@{
  schemaVersion = 1
  result = 'PHYSICAL_BASELINE_PASS'
  authority = 'P5_PHYSICAL_BASELINE_ONLY'
  sourceCommit = $sourceSha
  apkSha256 = $actualHash
  packageName = $PackageName
  deviceSerialHash = ([BitConverter]::ToString(([Security.Cryptography.SHA256]::Create()).ComputeHash([Text.Encoding]::UTF8.GetBytes($serial))).Replace('-','').ToLowerInvariant())
  manufacturer = $manufacturer
  model = $model
  androidRelease = $androidRelease
  apiLevel = $apiLevel
  securityPatch = $securityPatch
  abiList = $abi
  simStateObserved = $simState
  multiSimConfigObserved = $multiSim
  install = 'PASS'
  launch = 'PASS'
  appScopedLogCollected = $true
  screenshotAttempted = $true
  smsDispatchEvidence = 'NOT_EXECUTED'
  carrierAcceptance = 'NOT_SATISFIED'
  dualSimDispatchAcceptance = 'NOT_SATISFIED'
  playReleaseReady = $false
}
Write-Utf8 (Join-Path $evidence 'PHYSICAL_PRECHECK.json') (($result | ConvertTo-Json -Depth 5) + "`n")
Write-Utf8 (Join-Path $evidence 'RESULT.txt') "result=PHYSICAL_BASELINE_PASS`nsource_sha=$sourceSha`napk_sha256=$actualHash`nsms_dispatch=NOT_EXECUTED`ncarrier_acceptance=NOT_SATISFIED`nrelease_gate=NOT_SATISFIED`n"
Remove-Item (Join-Path $p4 'PHYSICAL_PENDING.txt') -ErrorAction SilentlyContinue
Write-Host "SOS PHYSICAL BASELINE PASS — real-device install/launch evidence captured at $evidence" -ForegroundColor Green
Write-Host 'SMS/carrier/dual-SIM acceptance remains intentionally NOT SATISFIED until a consented live-SIM test is executed.' -ForegroundColor Yellow
exit 0
