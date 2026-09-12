param(
  [string]$AvdName = 'sos_api35_zero_cost'
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot
$EvidenceDir = Join-Path $RepoRoot 'artifacts\emulator-smoke'
New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null

function Resolve-AndroidHome {
  if ($env:ANDROID_HOME) { return $env:ANDROID_HOME }
  if ($env:ANDROID_SDK_ROOT) { return $env:ANDROID_SDK_ROOT }
  $p = Join-Path $env:LOCALAPPDATA 'Android\Sdk'
  if (Test-Path $p) { return $p }
  throw 'Android SDK not found.'
}
function Run-Native {
  param([string]$Exe,[string[]]$Args,[switch]$AllowFail)
  $global:LASTEXITCODE = 0
  & $Exe @Args
  $code = $LASTEXITCODE
  if (-not $AllowFail -and $code -ne 0) { throw "$Exe failed with exit code $code: $($Args -join ' ')" }
  return $code
}
function ADB { param([string[]]$Args,[switch]$AllowFail) Run-Native $script:Adb $Args -AllowFail:$AllowFail | Out-Null }
function UI {
  param([string]$Command,[string]$Value,[switch]$AllowFail)
  $global:LASTEXITCODE = 0
  & python tools/ui_smoke.py $Command $Value
  $code = $LASTEXITCODE
  if (-not $AllowFail -and $code -ne 0) { throw "ui_smoke failed: $Command / $Value" }
}
function Save-AdbText { param([string[]]$Args,[string]$File) (& $script:Adb @Args 2>&1 | Out-String) | Set-Content -Encoding utf8 (Join-Path $EvidenceDir $File) }
function Capture-Screen {
  param([string]$Name)
  $remote = "/sdcard/$Name"
  ADB @('shell','screencap','-p',$remote) -AllowFail
  ADB @('pull',$remote,(Join-Path $EvidenceDir $Name)) -AllowFail
}
function Pull-UiDump {
  param([string]$Name)
  $remote = "/sdcard/$Name"
  ADB @('shell','uiautomator','dump',$remote) -AllowFail
  ADB @('pull',$remote,(Join-Path $EvidenceDir $Name)) -AllowFail
}
function Require-FilePattern {
  param([string]$File,[string]$Pattern)
  $path = Join-Path $EvidenceDir $File
  if (-not (Test-Path $path)) { throw "Evidence file missing: $File" }
  if (-not (Select-String -Path $path -Pattern $Pattern -Quiet)) { throw "Expected pattern not found in $File: $Pattern" }
}
function Require-NoFilePattern {
  param([string]$File,[string]$Pattern)
  $path = Join-Path $EvidenceDir $File
  if (Test-Path $path -and (Select-String -Path $path -Pattern $Pattern -Quiet)) { throw "Forbidden pattern found in $File: $Pattern" }
}

if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Python 3 is required.' }
$Sdk = Resolve-AndroidHome
$script:Adb = Join-Path $Sdk 'platform-tools\adb.exe'
$Emulator = Join-Path $Sdk 'emulator\emulator.exe'
$AvdManager = Join-Path $Sdk 'cmdline-tools\latest\bin\avdmanager.bat'
$SdkManager = Join-Path $Sdk 'cmdline-tools\latest\bin\sdkmanager.bat'
foreach ($p in @($script:Adb,$Emulator,$AvdManager,$SdkManager)) { if (-not (Test-Path $p)) { throw "Required Android tool missing: $p" } }

Write-Host 'Ensuring emulator system image...' -ForegroundColor Cyan
Run-Native $SdkManager @('platform-tools','emulator','system-images;android-35;google_apis;x86_64') | Out-Null

$avdPath = Join-Path $env:USERPROFILE ".android\avd\$AvdName.avd"
if (-not (Test-Path $avdPath)) {
  Write-Host "Creating AVD $AvdName..." -ForegroundColor Cyan
  'no' | & $AvdManager create avd --force --name $AvdName --package 'system-images;android-35;google_apis;x86_64' --device 'pixel_6'
  if ($LASTEXITCODE -ne 0) { throw 'AVD creation failed.' }
}

if (-not (Test-Path 'app/build/outputs/apk/debug/app-debug.apk')) {
  Write-Host 'Debug APK missing; running zero-cost local build first.' -ForegroundColor Cyan
  & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'local-ci.ps1') -Mode build
  if ($LASTEXITCODE -ne 0) { throw 'Local debug build failed before emulator smoke.' }
}

ADB @('kill-server') -AllowFail
$emu = Start-Process -FilePath $Emulator -ArgumentList @('-avd',$AvdName,'-no-window','-no-audio','-no-boot-anim','-no-snapshot','-wipe-data','-gpu','swiftshader_indirect') -PassThru
try {
  Write-Host 'Waiting for Android emulator boot...' -ForegroundColor Cyan
  ADB @('wait-for-device')
  $booted = $false
  for ($i=0; $i -lt 180; $i++) {
    $value = (& $script:Adb shell getprop sys.boot_completed 2>$null | Out-String).Trim()
    if ($value -eq '1') { $booted = $true; break }
    Start-Sleep -Seconds 2
  }
  if (-not $booted) { throw 'Emulator did not finish booting.' }

  ADB @('shell','settings','put','global','window_animation_scale','0') -AllowFail
  ADB @('shell','settings','put','global','transition_animation_scale','0') -AllowFail
  ADB @('shell','settings','put','global','animator_duration_scale','0') -AllowFail
  ADB @('install','-r','app/build/outputs/apk/debug/app-debug.apk')
  ADB @('shell','pm','clear','app.lomehakim.sos') -AllowFail
  ADB @('shell','am','start','-W','-n','app.lomehakim.sos/app.lomehakim.pilot.MainActivity')
  Start-Sleep -Seconds 2

  1..4 | ForEach-Object { UI 'tap-if-text' 'Wait' -AllowFail; Start-Sleep -Milliseconds 600 }
  UI 'tap-if-text' 'Close app' -AllowFail
  ADB @('shell','am','start','-W','-n','app.lomehakim.sos/app.lomehakim.pilot.MainActivity') -AllowFail
  Start-Sleep -Seconds 1

  Pull-UiDump 'initial.xml'; Capture-Screen 'initial.png'
  UI 'wait-text' 'מכינים את הרמזור בזמן רגוע'
  UI 'wait-text' 'הזנה ידנית'
  UI 'tap-text' 'הזנה ידנית'
  UI 'wait-text' 'הוספת אדם'
  UI 'tap-edit' '0'
  ADB @('shell','input','text','SmokeFriend')
  UI 'tap-edit' '1'
  ADB @('shell','input','text','0501234567')
  UI 'tap-text' 'הוסף'
  Start-Sleep -Seconds 2
  Pull-UiDump 'after-add.xml'; Capture-Screen 'after-add.png'; Save-AdbText @('logcat','-d') 'after-add-logcat.txt'
  UI 'wait-text' 'באילו כפתורי רמזור האדם הזה יופיע'
  UI 'tap-text' 'שמור'
  Start-Sleep -Seconds 1

  UI 'wait-text' 'לא מחכים לקצה'
  UI 'wait-text' 'לחיצה אחת כשאין מילים'
  UI 'not-text' 'פיילוט'
  UI 'wait-text' 'הרמזור שלך לאנשים שאתה בוחר וסומך עליהם'
  UI 'wait-text' 'האנשים שלי'
  UI 'wait-text' '1/8'
  UI 'wait-text' 'משהו מתחיל לעלות'
  UI 'wait-text' 'קשה לי עכשיו'
  UI 'wait-text' 'צריך עזרה עכשיו'
  Capture-Screen 'smoke-main.png'

  ADB @('logcat','-c') -AllowFail
  ADB @('shell','am','force-stop','app.lomehakim.sos')
  ADB @('shell','am','start','-W','-n','app.lomehakim.sos/app.lomehakim.pilot.MainActivity')
  Start-Sleep -Seconds 2
  Save-AdbText @('logcat','-d','-s','LoMehakimStore:V','AndroidRuntime:E','*:S') 'secure-store-restart-logcat.txt'
  Pull-UiDump 'after-restart.xml'; Capture-Screen 'after-restart.png'
  UI 'wait-text' 'אדם אחד מוגדר כאן'

  ADB @('shell','input','swipe','540','1750','540','650','500')
  Start-Sleep -Seconds 1
  UI 'wait-text' 'קווי תמיכה וחירום'
  UI 'wait-text' 'הצבעים = האנשים שלך בלבד'
  Pull-UiDump 'home.xml'

  ADB @('shell','am','force-stop','app.lomehakim.sos')
  ADB @('shell','am','start','-W','-a','app.lomehakim.pilot.RED','-n','app.lomehakim.sos/app.lomehakim.pilot.MainActivity')
  UI 'wait-text' 'עבור: SmokeFriend'
  UI 'wait-text' 'WhatsApp — הודעה מוכנה'
  UI 'not-text' 'נט״ל'; UI 'not-text' 'נפש אחת'; UI 'not-text' 'ער״ן'
  ADB @('shell','input','keyevent','4') -AllowFail

  ADB @('shell','pm','revoke','app.lomehakim.sos','android.permission.SEND_SMS') -AllowFail
  Save-AdbText @('shell','dumpsys','package','app.lomehakim.sos') 'permission-before-setup.txt'
  Require-FilePattern 'permission-before-setup.txt' 'android.permission.SEND_SMS: granted=false'
  ADB @('shell','am','start','-W','-n','app.lomehakim.sos/app.lomehakim.pilot.OneTapSetupActivity')
  UI 'wait-text' 'SmokeFriend'; UI 'tap-text' 'SmokeFriend'
  UI 'wait-text' 'SOS בלחיצה אחת'; UI 'wait-text' 'הפעל SOS בלחיצה אחת'; UI 'tap-text' 'הפעל SOS בלחיצה אחת'
  Start-Sleep -Seconds 1
  Pull-UiDump 'permission-dialog.xml'; Capture-Screen 'permission-dialog.png'; Save-AdbText @('shell','dumpsys','window','windows') 'permission-window.txt'
  $dialogFound = (Select-String -Path (Join-Path $EvidenceDir 'permission-window.txt'),(Join-Path $EvidenceDir 'permission-dialog.xml') -Pattern 'permissioncontroller|permission.ui|grantpermissions|permission' -Quiet)
  if (-not $dialogFound) { throw 'Android SEND_SMS permission dialog was not observed.' }
  ADB @('shell','pm','grant','app.lomehakim.sos','android.permission.SEND_SMS')
  Start-Sleep -Seconds 1
  Save-AdbText @('shell','dumpsys','package','app.lomehakim.sos') 'permission-after-setup.txt'
  Require-FilePattern 'permission-after-setup.txt' 'android.permission.SEND_SMS: granted=true'

  $telephony = @()
  $telephony += '--- gsm.sim.state ---'
  $telephony += (& $script:Adb shell getprop gsm.sim.state 2>$null | Out-String)
  $telephony += '--- gsm.operator.numeric ---'
  $telephony += (& $script:Adb shell getprop gsm.operator.numeric 2>$null | Out-String)
  $telephony += '--- telephony services ---'
  $telephony += (& $script:Adb shell service list 2>$null | Select-String -Pattern 'isub|isms|phone|telephony' | Out-String)
  $telephony | Set-Content -Encoding utf8 (Join-Path $EvidenceDir 'telephony-env.txt')

  ADB @('logcat','-c') -AllowFail
  ADB @('shell','am','force-stop','app.lomehakim.sos')
  ADB @('shell','am','start','-W','-n','app.lomehakim.sos/app.lomehakim.pilot.QuickHelpActivity') -AllowFail
  Start-Sleep -Seconds 3
  Save-AdbText @('shell','dumpsys','activity','activities') 'quick-help-activity.txt'
  Save-AdbText @('shell','dumpsys','package','app.lomehakim.sos') 'package.txt'
  Save-AdbText @('logcat','-d','-s','LoMehakimSOS:I','*:S') 'quick-help-logcat.txt'
  Pull-UiDump 'red.xml'; Capture-Screen 'smoke-red.png'

  $quickLog = Get-Content (Join-Path $EvidenceDir 'quick-help-logcat.txt') -Raw
  if ($quickLog -match 'ONE_PRESS_SMS_DISPATCH_REQUESTED') {
    if ($quickLog -notmatch 'ONE_PRESS_SMS_RESULT=OK') { throw 'Direct SMS dispatch was requested but OK callback was not observed.' }
    Add-Content (Join-Path $EvidenceDir 'telephony-env.txt') 'DIRECT_SMS_EMULATOR_PATH=PASS'
  } else {
    if ($quickLog -notmatch 'ONE_PRESS_DIRECT_UNAVAILABLE=(NO_DEFAULT_SMS_SUBSCRIPTION|NO_TELEPHONY_MESSAGING|SUBSCRIPTION_LOOKUP_ERROR)') { throw 'Neither direct SMS nor an allowed telephony-unavailable reason was observed.' }
    if ($quickLog -notmatch 'ONE_PRESS_FALLBACK=SMS_COMPOSER') { throw 'Safe SMS composer fallback was not observed.' }
    Require-FilePattern 'quick-help-activity.txt' 'topResumedActivity=.*com.android.messaging'
    Add-Content (Join-Path $EvidenceDir 'telephony-env.txt') 'DIRECT_SMS_EMULATOR_PATH=UNAVAILABLE_SAFE_FALLBACK_PASS'
  }
  UI 'not-text' 'נט״ל' -AllowFail; UI 'not-text' 'נפש אחת' -AllowFail; UI 'not-text' 'ער״ן' -AllowFail

  ADB @('shell','pm','revoke','app.lomehakim.sos','android.permission.SEND_SMS')
  ADB @('logcat','-c') -AllowFail
  ADB @('shell','am','force-stop','app.lomehakim.sos')
  ADB @('shell','am','start','-W','-n','app.lomehakim.sos/app.lomehakim.pilot.QuickHelpActivity') -AllowFail
  Start-Sleep -Seconds 2
  Save-AdbText @('logcat','-d','-s','LoMehakimSOS:I','*:S') 'fallback-logcat.txt'
  Save-AdbText @('shell','dumpsys','activity','activities') 'fallback-activity.txt'
  Require-FilePattern 'fallback-logcat.txt' 'ONE_PRESS_DIRECT_UNAVAILABLE=PERMISSION_NOT_GRANTED'
  Require-FilePattern 'fallback-logcat.txt' 'ONE_PRESS_FALLBACK=SMS_COMPOSER'
  Require-FilePattern 'fallback-activity.txt' 'topResumedActivity=.*com.android.messaging'

  ADB @('shell','am','force-stop','com.android.messaging') -AllowFail
  ADB @('shell','cmd','uimode','night','yes') -AllowFail
  ADB @('shell','settings','put','system','font_scale','1.30')
  ADB @('shell','am','force-stop','app.lomehakim.sos')
  ADB @('shell','am','start','-W','-n','app.lomehakim.sos/app.lomehakim.pilot.MainActivity')
  Start-Sleep -Seconds 4
  ADB @('shell','input','swipe','540','500','540','2050','500') -AllowFail
  ADB @('shell','input','swipe','540','500','540','2050','500') -AllowFail
  Start-Sleep -Seconds 1
  Save-AdbText @('shell','dumpsys','activity','activities') 'accessibility-activity.txt'
  Require-FilePattern 'accessibility-activity.txt' 'topResumedActivity=.*app.lomehakim.sos/app.lomehakim.pilot.MainActivity'
  Pull-UiDump 'accessibility.xml'; Capture-Screen 'accessibility-large-dark.png'
  UI 'wait-text' 'לא מחכים לקצה'; UI 'wait-text' 'משהו מתחיל לעלות'; UI 'wait-text' 'קשה לי עכשיו'; UI 'wait-text' 'צריך עזרה עכשיו'
  ADB @('shell','settings','put','system','font_scale','1.0') -AllowFail
  ADB @('shell','cmd','uimode','night','no') -AllowFail

  Save-AdbText @('shell','dumpsys','package','app.lomehakim.sos') 'package-final.txt'
  foreach ($p in @('android.permission.READ_CONTACTS','android.permission.READ_SMS','android.permission.RECEIVE_SMS','android.permission.CALL_PHONE','android.permission.ACCESS_FINE_LOCATION')) { Require-NoFilePattern 'package-final.txt' ([regex]::Escape($p)) }
  Require-FilePattern 'package-final.txt' ([regex]::Escape('android.permission.SEND_SMS'))
  Save-AdbText @('logcat','-d','*:E') 'errors-final.txt'
  Require-NoFilePattern 'errors-final.txt' 'FATAL EXCEPTION|AndroidRuntime.*app.lomehakim'

  $result = [ordered]@{
    schemaVersion = 1
    generatedAt = (Get-Date).ToUniversalTime().ToString('o')
    status = 'PASS'
    source = 'SOS Windows local emulator smoke'
    repositoryHead = (& git rev-parse HEAD).Trim()
    avd = $AvdName
    apiLevel = 35
    githubHostedMinutesUsed = 0
    physicalDeviceWithSimPassClaimed = $false
    note = 'Full local emulator smoke PASS. Real-device/SIM direct-send remains required before public release.'
  }
  $result | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 (Join-Path $EvidenceDir 'emulator-smoke-evidence.json')
  Write-Host 'SOS EMULATOR SMOKE PASS — GitHub-hosted minutes used: 0' -ForegroundColor Green
} finally {
  if ($emu -and -not $emu.HasExited) { Stop-Process -Id $emu.Id -Force -ErrorAction SilentlyContinue }
  ADB @('kill-server') -AllowFail
}
