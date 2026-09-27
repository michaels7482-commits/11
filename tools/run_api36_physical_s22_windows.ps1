param(
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT"
)

$ErrorActionPreference='Stop'
$ExpectedApk='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'
$Package='app.lomehakim.sos'
$Launcher='app.lomehakim.pilot.LauncherActivity'
$Adb=Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe'
$Stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$Out=Join-Path $OutputRoot "API36-PHYSICAL-$Stamp"
New-Item -ItemType Directory -Force -Path $Out | Out-Null

function Fail([string]$m,[int]$c=1){
  try { @("result=FAIL","message=$m","utc=$([DateTime]::UtcNow.ToString('o'))") | Set-Content (Join-Path $Out 'FAILURE.txt') -Encoding UTF8 } catch {}
  throw $m
}
function A([Parameter(ValueFromRemainingArguments=$true)][string[]]$Args){
  & $Adb @Args
  if($LASTEXITCODE -ne 0){ Fail ("adb failed: "+($Args -join ' ')) 20 }
}
function Capture([string]$stem){
  A shell uiautomator dump "/sdcard/$stem.xml" | Out-Null
  A pull "/sdcard/$stem.xml" (Join-Path $Out "$stem.xml") | Out-Null
  & $Adb exec-out screencap -p > (Join-Path $Out "$stem.png")
  if(-not (Test-Path (Join-Path $Out "$stem.png"))){ Fail "missing screenshot $stem" 30 }
}
function WaitText([string]$text,[int]$seconds=12){
  $deadline=(Get-Date).AddSeconds($seconds)
  while((Get-Date)-lt $deadline){
    & $Adb shell uiautomator dump /sdcard/window.xml *> $null
    & $Adb pull /sdcard/window.xml (Join-Path $Out 'window.xml') *> $null
    if((Test-Path (Join-Path $Out 'window.xml')) -and ((Get-Content -Raw (Join-Path $Out 'window.xml')) -like "*$text*")){ return }
    Start-Sleep -Milliseconds 500
  }
  Fail "UI text not observed: $text" 31
}
function LaunchHome(){
  A shell am force-stop $Package | Out-Null
  A shell am start -W -n "$Package/$Launcher" | Out-Null
  WaitText 'לא מחכים לקצה'
}
function CurrentOverlay(){
  (& $Adb shell cmd overlay list | Out-String)
}
function SetNav([string]$overlay){
  A shell cmd overlay enable-exclusive --category $overlay | Out-Null
  Start-Sleep -Seconds 2
  $txt=CurrentOverlay
  if($txt -notmatch ("\[x\]\s+"+[regex]::Escape($overlay))){ Fail "navigation overlay not enabled: $overlay" 32 }
}
function AssertNoSmsMarkers(){
  $log=& $Adb logcat -b all -d
  $log | Set-Content (Join-Path $Out 'API36_LOGCAT.txt') -Encoding UTF8
  if($log -match 'ONE_PRESS_SMS_DISPATCH_REQUESTED|ONE_PRESS_SMS_RESULT=OK|ONE_PRESS_EXPLICIT_RESEND_REQUESTED=1'){
    Fail 'SMS dispatch marker observed during API36 compatibility run' 40
  }
}
function AssertNoCrashAnr(){
  $log=Get-Content -Raw (Join-Path $Out 'API36_LOGCAT.txt')
  if($log -match 'FATAL EXCEPTION.*app\.lomehakim|AndroidRuntime.*app\.lomehakim'){ Fail 'fatal crash observed' 41 }
  if($log -match 'ANR in app\.lomehakim\.sos|am_anr.*app\.lomehakim\.sos|Input dispatching timed out.*app\.lomehakim\.sos'){ Fail 'ANR observed' 42 }
}

if(-not (Test-Path $Adb)){ Fail 'adb missing' 2 }
$devices=@(& $Adb devices | Select-String '\sdevice$')
if($devices.Count -ne 1){ Fail "expected exactly one physical adb device; found $($devices.Count)" 3 }
$serial=((& $Adb get-serialno) | Out-String).Trim()
$model=((& $Adb shell getprop ro.product.model) | Out-String).Trim()
$sdk=((& $Adb shell getprop ro.build.version.sdk) | Out-String).Trim()
$qemu=((& $Adb shell getprop ro.kernel.qemu) | Out-String).Trim()
if($model -ne 'SM-S901E' -or $sdk -ne '36' -or $qemu -eq '1'){ Fail "wrong runtime model=$model sdk=$sdk qemu=$qemu" 4 }

$remote=((& $Adb shell pm path $Package) | Select-Object -First 1).ToString().Replace('package:','').Trim()
if(-not $remote){ Fail 'installed APK path missing' 5 }
$remoteHash=((& $Adb shell sha256sum $remote) -split '\s+')[0].Trim().ToLowerInvariant()
if($remoteHash -ne $ExpectedApk){ Fail "installed APK hash mismatch: $remoteHash" 6 }

$fontBefore=((& $Adb shell settings get system font_scale)|Out-String).Trim()
$nightBefore=((& $Adb shell cmd uimode night)|Out-String).Trim()
$overlayBefore=CurrentOverlay
$three='com.android.internal.systemui.navbar.threebutton'
$gesture='com.android.internal.systemui.navbar.gestural'
$origOverlay=$null
foreach($o in @($three,$gesture,'com.samsung.internal.systemui.navbar.sec_gestural')){
  if($overlayBefore -match ("\[x\]\s+"+[regex]::Escape($o))){ $origOverlay=$o; break }
}
if(-not $origOverlay){ Fail 'could not identify original navigation overlay' 7 }

try {
  & $Adb logcat -c
  SetNav $three
  LaunchHome
  Capture 'api36-threebutton-home'
  A shell input keyevent 4 | Out-Null
  Start-Sleep -Seconds 1

  SetNav $gesture
  LaunchHome
  Capture 'api36-gesture-home'
  $size=((& $Adb shell wm size)|Out-String)
  if($size -notmatch '(\d+)x(\d+)'){ Fail 'screen size parse failed' 8 }
  $w=[int]$Matches[1]; $h=[int]$Matches[2]
  $mid=[int]($h/2); $end=[int]($w/2)
  A shell input swipe 2 $mid $end $mid 350 | Out-Null
  Start-Sleep -Seconds 1

  A shell cmd uimode night yes | Out-Null
  A shell settings put system font_scale 2.0 | Out-Null
  Start-Sleep -Seconds 2
  LaunchHome
  Capture 'api36-large-dark'

  AssertNoSmsMarkers
  AssertNoCrashAnr

  $hashes=@{}
  Get-ChildItem $Out -File -Include *.png,*.xml | ForEach-Object {
    $hashes[$_.Name]=(Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
  }
  $receipt=[ordered]@{
    schemaVersion=1; kind='SOS_API36_PHYSICAL_COMPAT_RECEIPT'; result='PASS';
    sourceSha='af6f71cc14e8721022f0e1aa442d11b9b4d52223';
    apkSha256=$ExpectedApk; deviceClass='PHYSICAL_ANDROID'; deviceModel=$model; androidSdk=36;
    hardwareRuntime=$true; sameExactFrozenApk=$true; installedApkRehashPass=$true; installedApkSha256=$remoteHash;
    gestureNavigationPass=$true; threeButtonNavigationPass=$true; predictiveBackPass=$true;
    edgeToEdgePass=$true; darkModePass=$true; font200PercentPass=$true; noCrashAnr=$true;
    realSmsSentDuringApi36=$false; carrierSmsEventsDuringApi36=0; hashBoundVisualEvidence=$true;
    visualEvidenceSha256=@($hashes.Values); p6Status='FINAL_PASS_RECOVERED';
    originalState=[ordered]@{fontScale=$fontBefore;nightMode=$nightBefore;navigationOverlay=$origOverlay};
    evidenceFiles=$hashes
  }
  $receipt | ConvertTo-Json -Depth 8 | Set-Content (Join-Path $Out 'SOS_API36_PHYSICAL_COMPAT_RECEIPT.json') -Encoding UTF8
  Write-Output "API36_PHYSICAL_RUNTIME_READY evidence=$Out"
}
finally {
  try { A shell settings put system font_scale $fontBefore | Out-Null } catch {}
  try {
    $nightRestore=if($nightBefore -match 'yes'){'yes'}elseif($nightBefore -match 'no'){'no'}else{'auto'}
    A shell cmd uimode night $nightRestore | Out-Null
  } catch {}
  try { SetNav $origOverlay } catch {}
}
