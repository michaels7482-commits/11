param(
  [string]$Adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe",
  [string]$OutDir = "$env:TEMP\sos-api36-physical-final"
)

$ErrorActionPreference = "Stop"
$ExpectedSerial = "R5CTB26VQ3R"
$ExpectedModel = "SM-S901E"
$ExpectedSdk = "36"
$ExpectedPackage = "app.lomehakim.sos"
$ExpectedApk = "c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"

function Fail([string]$m) { throw "API36_PHYSICAL_FINAL_FAIL: $m" }
function A([Parameter(ValueFromRemainingArguments=$true)][string[]]$Args) {
  & $Adb @Args
  if ($LASTEXITCODE -ne 0) { Fail ("adb failed: " + ($Args -join " ")) }
}

if (!(Test-Path $Adb)) { Fail "adb missing" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$devices = & $Adb devices
$serials = @($devices | Select-String -Pattern "^([^\s]+)\s+device$" | ForEach-Object { $_.Matches[0].Groups[1].Value })
if ($serials.Count -ne 1) { Fail "require exactly one authorized physical adb device" }
if ($serials[0] -ne $ExpectedSerial) { Fail "unexpected device serial" }

$model = (& $Adb shell getprop ro.product.model).Trim()
$sdk = (& $Adb shell getprop ro.build.version.sdk).Trim()
if ($model -ne $ExpectedModel) { Fail "unexpected model" }
if ($sdk -ne $ExpectedSdk) { Fail "unexpected SDK" }

$pathLine = (& $Adb shell pm path $ExpectedPackage | Select-Object -First 1)
if (!$pathLine -or !$pathLine.StartsWith("package:")) { Fail "package missing" }
$remoteApk = $pathLine.Substring(8)
$hashLine = (& $Adb shell sha256sum $remoteApk).Trim()
$installedHash = ($hashLine -split "\s+")[0].ToLowerInvariant()
if ($installedHash -ne $ExpectedApk) { Fail "installed APK hash mismatch" }

# Read-only precheck only. This script never launches app UI, changes settings, changes permissions, or sends SMS.
# The later controlled runtime executor must install its own independent no-SMS safety barrier before UI testing.
$permDump = (& $Adb shell dumpsys package $ExpectedPackage | Out-String)
$hadSms = $permDump -match "android.permission.SEND_SMS:\s+granted=true"
if (!$hadSms) { Fail "expected pre-matrix SEND_SMS held state is absent" }

$origNav = (& $Adb shell settings get secure navigation_mode).Trim()
$origFont = (& $Adb shell settings get system font_scale).Trim()
$origNight = (& $Adb shell cmd uimode night).Trim()

$receipt = [ordered]@{
  schemaVersion = 1
  kind = "SOS_API36_PHYSICAL_COMPAT_RECEIPT"
  result = "PENDING"
  sourceSha = "af6f71cc14e8721022f0e1aa442d11b9b4d52223"
  apkSha256 = $ExpectedApk
  deviceClass = "PHYSICAL_ANDROID"
  deviceModel = $model
  androidSdk = [int]$sdk
  hardwareRuntime = $true
  sameExactFrozenApk = $true
  installedApkRehashPass = $true
  installedApkSha256 = $installedHash
  gestureNavigationPass = $false
  threeButtonNavigationPass = $false
  predictiveBackPass = $false
  edgeToEdgePass = $false
  darkModePass = $false
  font200PercentPass = $false
  noCrashAnr = $false
  realSmsSentDuringApi36 = $false
  carrierSmsEventsDuringApi36 = 0
  hashBoundVisualEvidence = $false
  visualEvidenceSha256 = @()
  p6Status = "FINAL_PASS_RECOVERED"
  safetyBarrier = "READ_ONLY_PRECHECK_NO_UI_NO_PERMISSION_CHANGE_NO_SMS"
  originalState = [ordered]@{ navigationMode=$origNav; fontScale=$origFont; nightMode=$origNight; sendSmsGranted=$hadSms }
}

$receiptPath = Join-Path $OutDir "SOS_API36_PHYSICAL_FINAL_RECEIPT.json"
$receipt | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 $receiptPath

Write-Output "API36_PHYSICAL_FINAL_PRECHECK_PASS"
Write-Output "RECEIPT=$receiptPath"
Write-Output "NOTE=Runtime UI matrix intentionally not executed by this precheck script."
Write-Output "NOTE=Use the separate controlled night executor; RED/QuickHelpActivity must never be invoked."
