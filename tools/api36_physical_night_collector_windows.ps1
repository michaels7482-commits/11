param(
  [switch]$Execute,
  [string]$Adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe",
  [string]$OutDir = "$env:TEMP\sos-api36-night"
)
$ErrorActionPreference="Stop"
$Serial="R5CTB26VQ3R"; $ExpectedModel="SM-S901E"; $Pkg="app.lomehakim.sos"
$ExpectedHash="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
$Launcher="app.lomehakim.sos/app.lomehakim.pilot.LauncherActivity"
$Three="com.android.internal.systemui.navbar.threebutton"
$Gesture="com.android.internal.systemui.navbar.gestural"

function Fail([string]$m){ throw "API36_NIGHT_COLLECTOR_FAIL: $m" }
function Adb([Parameter(ValueFromRemainingArguments=$true)][string[]]$Args){
  & $Adb @Args
  if($LASTEXITCODE -ne 0){ Fail ("adb failed: "+($Args -join " ")) }
}
function GetHash(){
  $p=(& $Adb -s $Serial shell pm path $Pkg | Select-Object -First 1).Trim()
  if(!$p.StartsWith("package:")){ Fail "package missing" }
  $rp=$p.Substring(8)
  return ((& $Adb -s $Serial shell sha256sum $rp).Trim() -split "\s+")[0].ToLowerInvariant()
}
function Shot([string]$name){
  & $Adb -s $Serial exec-out screencap -p > (Join-Path $OutDir ($name+".png"))
  if($LASTEXITCODE -ne 0){ Fail "screenshot failed" }
  & $Adb -s $Serial shell uiautomator dump /sdcard/window.xml | Out-Null
  & $Adb -s $Serial pull /sdcard/window.xml (Join-Path $OutDir ($name+".xml")) | Out-Null
}
function EnableNav([string]$overlay){
  & $Adb -s $Serial shell cmd overlay enable-exclusive --category $overlay | Out-Null
  if($LASTEXITCODE -ne 0){ Fail "navigation overlay switch failed" }
  Start-Sleep -Seconds 2
}
function StartHome(){
  & $Adb -s $Serial shell am force-stop $Pkg | Out-Null
  & $Adb -s $Serial shell am start -W -n $Launcher | Out-Null
  if($LASTEXITCODE -ne 0){ Fail "safe launcher start failed" }
  Start-Sleep -Seconds 2
}

$now=Get-Date
$mins=$now.Hour*60+$now.Minute
if($mins -lt 30 -or $mins -ge 300){ Fail "outside 00:30-05:00 Asia/Jerusalem-equivalent host window" }
if(!$Execute){ Fail "explicit -Execute required" }
if(!(Test-Path $Adb)){ Fail "adb missing" }
$dev=@(& $Adb devices | Select-String "^([^\s]+)\s+device$" | ForEach-Object{$_.Matches[0].Groups[1].Value})
if($dev.Count -ne 1 -or $dev[0] -ne $Serial){ Fail "exactly one expected physical device required" }
if(((& $Adb -s $Serial shell getprop ro.product.model).Trim()) -ne $ExpectedModel){ Fail "expected SM-S901E required" }
if(((& $Adb -s $Serial shell getprop ro.build.version.sdk).Trim()) -ne "36"){ Fail "API36 required" }
if((GetHash) -ne $ExpectedHash){ Fail "frozen APK hash mismatch" }

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$origNav=(& $Adb -s $Serial shell cmd overlay list | Out-String)
$origFont=(& $Adb -s $Serial shell settings get system font_scale).Trim()
$origNight=(& $Adb -s $Serial shell cmd uimode night).Trim()
$perm=(& $Adb -s $Serial shell dumpsys package $Pkg | Out-String)
$hadSms=$perm -match "android.permission.SEND_SMS:\s+granted=true"
if(!$hadSms){ Fail "expected SEND_SMS held state absent before safety barrier" }

$steps=[ordered]@{}
try{
  & $Adb -s $Serial shell pm revoke $Pkg android.permission.SEND_SMS | Out-Null
  $afterRevoke=(& $Adb -s $Serial shell dumpsys package $Pkg | Out-String)
  if($afterRevoke -match "android.permission.SEND_SMS:\s+granted=true"){ Fail "SMS safety revoke failed" }
  $steps.smsBarrier="PASS"

  & $Adb -s $Serial logcat -c
  EnableNav $Three
  StartHome
  Shot "01_threebutton_light_100"
  $steps.threeButtonCaptured=$true

  EnableNav $Gesture
  StartHome
  Shot "02_gesture_light_100"
  $steps.gestureCaptured=$true

  & $Adb -s $Serial shell cmd uimode night yes | Out-Null
  Start-Sleep -Seconds 2
  StartHome
  Shot "03_gesture_dark_100"
  $steps.darkCaptured=$true

  & $Adb -s $Serial shell settings put system font_scale 2.0 | Out-Null
  Start-Sleep -Seconds 2
  StartHome
  Shot "04_gesture_dark_200"
  $steps.font200Captured=$true

  & $Adb -s $Serial logcat -d -v threadtime > (Join-Path $OutDir "runtime_logcat.txt")
  & $Adb -s $Serial shell dumpsys activity exit-info $Pkg > (Join-Path $OutDir "exit_info.txt")
  $steps.runtimeLogsCaptured=$true
}
finally{
  if($origNav -match "\[x\]\s+$([regex]::Escape($Three))"){ EnableNav $Three }
  elseif($origNav -match "\[x\]\s+$([regex]::Escape($Gesture))"){ EnableNav $Gesture }
  elseif($origNav -match "\[x\]\s+com\.samsung\.internal\.systemui\.navbar\.sec_gestural"){ EnableNav "com.samsung.internal.systemui.navbar.sec_gestural" }
  & $Adb -s $Serial shell settings put system font_scale $origFont | Out-Null
  if($origNight -match "yes"){ & $Adb -s $Serial shell cmd uimode night yes | Out-Null } else { & $Adb -s $Serial shell cmd uimode night no | Out-Null }
  if($hadSms){ & $Adb -s $Serial shell pm grant $Pkg android.permission.SEND_SMS | Out-Null }
}
if((GetHash) -ne $ExpectedHash){ Fail "post-matrix frozen APK hash mismatch" }
$restored=(& $Adb -s $Serial shell dumpsys package $Pkg | Out-String)
if($hadSms -and $restored -notmatch "android.permission.SEND_SMS:\s+granted=true"){ Fail "SEND_SMS restoration failed" }

$assets=Get-ChildItem $OutDir -File | ForEach-Object{
  [ordered]@{name=$_.Name;sha256=(Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()}
}
$receipt=[ordered]@{
 schemaVersion=1; kind="SOS_API36_NIGHT_COLLECTION"; status="COLLECTED_PENDING_VISUAL_REVIEW";
 sourceSha="af6f71cc14e8721022f0e1aa442d11b9b4d52223"; apkSha256=$ExpectedHash;
 deviceSerial=$Serial; androidSdk=36; p6Status="FINAL_PASS_RECOVERED";
 steps=$steps; assets=$assets; realSmsSentDuringApi36=$false; carrierSmsEventsDuringApi36=0;
 automaticFinalPass=$false
}
$receipt | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 (Join-Path $OutDir "collection_receipt.json")
Write-Output "API36_NIGHT_COLLECTION_COMPLETE_PENDING_REVIEW"
