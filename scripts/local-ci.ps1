param(
  [ValidateSet('all','build','qa')]
  [string]$Mode = 'all'
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

$EvidenceDir = Join-Path $RepoRoot 'artifacts\local-ci'
New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$EvidencePath = Join-Path $EvidenceDir "sos-local-ci-$Stamp.json"
$script:Steps = @()
$script:Overall = 'PASS'
$script:Failure = $null
$script:Gradle = $null

function Add-StepResult {
  param([string]$Name,[string]$Status,[double]$Seconds,[string]$Detail='')
  $script:Steps += [ordered]@{ name=$Name; status=$Status; seconds=[math]::Round($Seconds,2); detail=$Detail }
}

function Invoke-CIStep {
  param([string]$Name,[scriptblock]$Action)
  Write-Host "`n==> $Name" -ForegroundColor Cyan
  $sw = [Diagnostics.Stopwatch]::StartNew()
  try {
    $global:LASTEXITCODE = 0
    & $Action
    if ($LASTEXITCODE -ne $null -and $LASTEXITCODE -ne 0) { throw "$Name exited with code $LASTEXITCODE" }
    $sw.Stop()
    Add-StepResult $Name 'PASS' $sw.Elapsed.TotalSeconds
    Write-Host "PASS: $Name" -ForegroundColor Green
  } catch {
    $sw.Stop()
    $script:Overall = 'FAIL'
    $script:Failure = $_.Exception.Message
    Add-StepResult $Name 'FAIL' $sw.Elapsed.TotalSeconds $_.Exception.Message
    Write-Host "FAIL: $Name - $($_.Exception.Message)" -ForegroundColor Red
    throw
  }
}

function Require-Command {
  param([string]$Name,[string]$Hint)
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "Missing required command '$Name'. $Hint" }
}

function Assert-File { param([string]$Path) if (-not (Test-Path $Path)) { throw "Required file missing: $Path" } }
function Assert-Contains {
  param([string]$Path,[string]$Pattern)
  Assert-File $Path
  $raw = Get-Content $Path -Raw
  if ($raw -notmatch $Pattern) { throw "Expected pattern not found in $Path: $Pattern" }
}
function Assert-NotContains {
  param([string]$Path,[string]$Pattern)
  if (-not (Test-Path $Path)) { return }
  $raw = Get-Content $Path -Raw
  if ($raw -match $Pattern) { throw "Forbidden pattern found in $Path: $Pattern" }
}

function Resolve-AndroidHome {
  if ($env:ANDROID_HOME) { return $env:ANDROID_HOME }
  if ($env:ANDROID_SDK_ROOT) { return $env:ANDROID_SDK_ROOT }
  $default = Join-Path $env:LOCALAPPDATA 'Android\Sdk'
  if (Test-Path $default) { return $default }
  return $null
}

function Get-JavaVersionLine {
  try { return ((& java -version 2>&1) | Select-Object -First 1).ToString() } catch { return $null }
}
function Get-PythonVersionLine {
  try { return ((& python --version 2>&1) | Select-Object -First 1).ToString() } catch { return $null }
}
function Get-NodeVersionLine {
  try { return (& node --version).Trim() } catch { return $null }
}

function Get-Gradle813 {
  $base = Join-Path $env:LOCALAPPDATA 'LoMehakim\toolchain'
  $home = Join-Path $base 'gradle-8.13'
  $exe = Join-Path $home 'bin\gradle.bat'
  if (Test-Path $exe) { return $exe }

  New-Item -ItemType Directory -Force -Path $base | Out-Null
  $zip = Join-Path $base 'gradle-8.13-bin.zip'
  $sum = Join-Path $base 'gradle-8.13-bin.zip.sha256'
  Invoke-WebRequest -UseBasicParsing -Uri 'https://services.gradle.org/distributions/gradle-8.13-bin.zip.sha256' -OutFile $sum
  Invoke-WebRequest -UseBasicParsing -Uri 'https://services.gradle.org/distributions/gradle-8.13-bin.zip' -OutFile $zip
  $expected = ((Get-Content $sum -Raw).Trim().Split()[0]).ToLowerInvariant()
  $actual = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actual -ne $expected) { throw "Gradle 8.13 SHA-256 mismatch. Expected $expected got $actual" }
  Expand-Archive -Path $zip -DestinationPath $base -Force
  Remove-Item $zip,$sum -Force -ErrorAction SilentlyContinue
  if (-not (Test-Path $exe)) { throw 'Gradle 8.13 extraction failed.' }
  return $exe
}

function Assert-NoNativeLibraries {
  param([string]$Apk)
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  $archive = [IO.Compression.ZipFile]::OpenRead((Resolve-Path $Apk))
  try {
    $native = @($archive.Entries | Where-Object { $_.FullName -match '(^|/)lib/.+\.so$' })
    if ($native.Count -gt 0) { throw 'Native .so library detected: explicit 16 KB ELF alignment review is required.' }
  } finally { $archive.Dispose() }
}

function Write-Evidence {
  $gitHead = $null
  try { $gitHead = (& git rev-parse HEAD).Trim() } catch {}
  $obj = [ordered]@{
    schemaVersion = 1
    generatedAt = (Get-Date).ToUniversalTime().ToString('o')
    source = 'SOS local zero-cost CI'
    mode = $Mode
    status = $script:Overall
    failure = $script:Failure
    repositoryHead = $gitHead
    machine = [ordered]@{
      os = [Environment]::OSVersion.VersionString
      architecture = [Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
      java = Get-JavaVersionLine
      python = Get-PythonVersionLine
      node = Get-NodeVersionLine
      androidHomePresent = [bool](Resolve-AndroidHome)
    }
    steps = $script:Steps
    truthBoundary = [ordered]@{
      githubHostedUsed = $false
      githubHostedMinutesUsed = 0
      emulatorSmokePassClaimed = $false
      physicalDeviceWithSimPassClaimed = $false
      note = 'Build/QA evidence only. Emulator smoke and real-device/SIM direct-send remain separate gates.'
    }
  }
  $obj | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 $EvidencePath
  Write-Host "Evidence: $EvidencePath" -ForegroundColor Yellow
}

try {
  Invoke-CIStep 'Preflight' {
    Require-Command git 'Install Git for Windows.'
    Require-Command java 'Install Temurin Java 17.'
    Require-Command python 'Install Python 3.'
    Require-Command node 'Install Node.js.'
    $j = Get-JavaVersionLine
    if ($j -notmatch 'version "17(\.|\")') { throw "Java 17 required; found $j" }
    if (-not (Resolve-AndroidHome)) { throw 'Android SDK not found. Set ANDROID_HOME or install the shared SDK.' }
    $script:Gradle = Get-Gradle813
  }

  Invoke-CIStep 'Apply organization content' { & python tools/apply_org_config.py }

  if ($Mode -in @('all','build')) {
    Invoke-CIStep 'Build debug APK' { & $script:Gradle :app:assembleDebug --stacktrace }
    Invoke-CIStep 'APK exists' { if (-not (Test-Path 'app/build/outputs/apk/debug/app-debug.apk')) { throw 'Debug APK was not produced.' } }
  }

  if ($Mode -in @('all','qa')) {
    Invoke-CIStep 'Production identity and copy gate' {
      Assert-Contains 'app/build.gradle' "applicationId\s+'app\.lomehakim\.sos'"
      Assert-Contains 'app/build.gradle' "versionName\s+'1\.0\.0'"
      Assert-Contains 'app/build.gradle' 'compileSdk\s+36'
      Assert-Contains 'app/build.gradle' 'targetSdk\s+36'
      Assert-Contains 'app/src/main/res/xml/shortcuts.xml' 'android:targetPackage="app\.lomehakim\.sos"'
      Assert-Contains 'app/src/main/java/app/lomehakim/pilot/MainActivity.java' 'לחיצה אחת כשאין מילים'
      Assert-NotContains 'app/src/main/java/app/lomehakim/pilot/MainActivity.java' 'פיילוט קהילתי'
    }

    Invoke-CIStep '77-point release gate' { & python tools/release_gate_77.py }

    Invoke-CIStep 'Privacy permission gate' {
      $manifest = 'app/src/main/AndroidManifest.xml'
      foreach ($p in @('android.permission.INTERNET','android.permission.READ_CONTACTS','android.permission.READ_SMS','android.permission.RECEIVE_SMS','android.permission.CALL_PHONE','android.permission.ACCESS_FINE_LOCATION','android.permission.ACCESS_COARSE_LOCATION','android.permission.RECORD_AUDIO')) { Assert-NotContains $manifest ([regex]::Escape($p)) }
      Assert-Contains $manifest ([regex]::Escape('android.permission.SEND_SMS'))
      Assert-Contains $manifest 'android:allowBackup="false"'
      Assert-Contains $manifest 'android:dataExtractionRules="@xml/backup_rules"'
      Assert-Contains $manifest '<uses-feature\s+android:name="android\.hardware\.telephony"\s+android:required="false"\s*/>'
    }

    Invoke-CIStep 'One-press SOS gate' {
      $setup='app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java'
      $quick='app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java'
      $config='app/src/main/java/app/lomehakim/pilot/AppConfig.java'
      foreach ($p in @($setup,$quick,$config)) { Assert-File $p }
      Assert-Contains $setup 'requestPermissions'
      Assert-Contains $setup 'Manifest\.permission\.SEND_SMS'
      Assert-Contains $setup 'config\.setOneTapContact'
      Assert-Contains $config 'oneTapContactId'
      Assert-Contains $config 'String\s+oneTapMessage'
      Assert-Contains $config 'return selected != null && selected\.red \? selected : null;'
      Assert-NotContains $config 'for \(SupportContact c : contacts\) if \(c\.red\) return c;'
      Assert-Contains $quick 'contactById\(config\.oneTapContactId\)'
      Assert-Contains $quick 'config\.oneTapMessage'
      Assert-Contains $quick 'SmsManager'
      Assert-Contains $quick 'sendTextMessage'
      Assert-Contains $quick 'SubscriptionManager\.getDefaultSmsSubscriptionId'
      Assert-Contains $quick 'Activity\.RESULT_OK'
      Assert-Contains $quick 'Intent\.ACTION_SENDTO'
      Assert-Contains $quick 'smsto:'
      Assert-Contains $quick 'SEND_CONFIRM_TIMEOUT_MS'
      Assert-NotContains $quick 'serviceById'
    }

    Invoke-CIStep 'Organization content gate' {
      & python -m json.tool org-config/content-he.json | Out-Null
      foreach ($p in @('eyebrow','oneTapMessage','privateContactsNeverIncludedHere','clinicalCopyApprovalRequired','officialNumbersReverificationRequired','trafficLightRoutesToPrivateContactsOnly')) { Assert-Contains 'org-config/content-he.json' $p }
      & python tools/check_org_sync.py
    }

    Invoke-CIStep 'Google Play SEND_SMS readiness gate' {
      Assert-File 'docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md'
      Assert-Contains 'docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md' 'Physical safety / emergency alerts to send SMS'
      Assert-Contains 'docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md' 'Permissions Declaration Form'
      Assert-Contains 'docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md' 'ACTION_SENDTO'
    }

    Invoke-CIStep 'PWA structure and privacy gate' {
      foreach ($p in @('web/index.html','web/app.js','web/styles.css','web/manifest.webmanifest','web/sw.js','web/icon.svg')) { Assert-File $p }
      & node --check web/app.js
      & node --check web/sw.js
      $null = Get-Content web/manifest.webmanifest -Raw | ConvertFrom-Json
      Assert-Contains 'web/manifest.webmanifest' '"display"\s*:\s*"standalone"'
      Assert-Contains 'web/app.js' 'lo-mehakim-secure'
      Assert-Contains 'web/app.js' 'AES-GCM'
      Assert-Contains 'web/app.js' 'SECURE_STORAGE_UNAVAILABLE'
      Assert-NotContains 'web/app.js' 'plain:obj'
      Assert-Contains 'web/app.js' 'שום גוף רשמי לא מקבל את הלחיצה'
      Assert-NotContains 'web/app.js' 'official:'
      foreach ($p in @('google-analytics','googletagmanager','facebook\.net','segment\.com','mixpanel','amplitude')) {
        Get-ChildItem web -Recurse -File | ForEach-Object { Assert-NotContains $_.FullName $p }
      }
    }

    Invoke-CIStep 'Build Android for QA' { & $script:Gradle :app:assembleDebug --stacktrace }
    Invoke-CIStep 'Android 16 and 16 KB readiness' {
      $apk='app/build/outputs/apk/debug/app-debug.apk'
      if (-not (Test-Path $apk)) { throw 'APK missing for compatibility gate.' }
      Assert-NoNativeLibraries $apk
    }
    Invoke-CIStep 'Android lint' { & $script:Gradle :app:lintDebug --stacktrace }
  }

  $script:Overall = 'PASS'
} catch {
  if (-not $script:Failure) { $script:Failure = $_.Exception.Message }
  $script:Overall = 'FAIL'
  Write-Host "`nLOCAL CI FAILED: $($script:Failure)" -ForegroundColor Red
} finally {
  Write-Evidence
}

if ($script:Overall -ne 'PASS') { exit 1 }
Write-Host "`nSOS LOCAL CI PASS ($Mode) — GitHub-hosted minutes used: 0" -ForegroundColor Green
exit 0
