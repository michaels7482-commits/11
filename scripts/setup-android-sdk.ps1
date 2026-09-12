param(
  [string]$SdkRoot = "$env:LOCALAPPDATA\Android\Sdk",
  [switch]$AcceptAndroidSdkLicense
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$ToolsVersion = '15859902'
$ToolsFile = "commandlinetools-win-${ToolsVersion}_latest.zip"
$ToolsUrl = "https://dl.google.com/android/repository/$ToolsFile"
$ToolsSha256 = '90ae805d20434428bffcb699c290860f19bb5f66a67e6b330067e3de801fb04a'

if (-not $AcceptAndroidSdkLicense) {
  throw 'Android SDK installation requires acceptance of the Android SDK License.'
}
if (-not (Get-Command java -ErrorAction SilentlyContinue)) {
  throw 'Java 17 must be available before Android SDK setup.'
}

New-Item -ItemType Directory -Force -Path $SdkRoot | Out-Null
$latest = Join-Path $SdkRoot 'cmdline-tools\latest'
$sdkmanager = Join-Path $latest 'bin\sdkmanager.bat'

if (-not (Test-Path $sdkmanager)) {
  $temp = Join-Path $env:TEMP $ToolsFile
  Write-Host "Downloading official Android command-line tools $ToolsVersion..." -ForegroundColor Cyan
  Invoke-WebRequest -UseBasicParsing -Uri $ToolsUrl -OutFile $temp
  $actual = (Get-FileHash $temp -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actual -ne $ToolsSha256) {
    Remove-Item $temp -Force -ErrorAction SilentlyContinue
    throw "Android command-line tools SHA-256 mismatch. Expected $ToolsSha256, got $actual"
  }
  $extract = Join-Path $env:TEMP "sos-android-tools-$ToolsVersion"
  Remove-Item -Recurse -Force $extract -ErrorAction SilentlyContinue
  New-Item -ItemType Directory -Force -Path $extract | Out-Null
  Expand-Archive -Path $temp -DestinationPath $extract -Force
  Remove-Item $temp -Force
  Remove-Item -Recurse -Force $latest -ErrorAction SilentlyContinue
  New-Item -ItemType Directory -Force -Path $latest | Out-Null
  Copy-Item -Path (Join-Path $extract 'cmdline-tools\*') -Destination $latest -Recurse -Force
  Remove-Item -Recurse -Force $extract -ErrorAction SilentlyContinue
}

if (-not (Test-Path $sdkmanager)) { throw 'sdkmanager installation failed.' }
$env:ANDROID_HOME = $SdkRoot
$env:ANDROID_SDK_ROOT = $SdkRoot
[Environment]::SetEnvironmentVariable('ANDROID_HOME',$SdkRoot,'User')
[Environment]::SetEnvironmentVariable('ANDROID_SDK_ROOT',$SdkRoot,'User')

Write-Host 'Accepting Android SDK package licenses...' -ForegroundColor Cyan
1..200 | ForEach-Object { 'y' } | & $sdkmanager --licenses | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Android SDK license acceptance failed.' }

Write-Host 'Installing SOS Android packages...' -ForegroundColor Cyan
& $sdkmanager 'platform-tools' 'platforms;android-36' 'build-tools;36.0.0' 'emulator' 'system-images;android-35;google_apis;x86_64'
if ($LASTEXITCODE -ne 0) { throw 'Android SDK package installation failed.' }

foreach ($path in @(
  (Join-Path $SdkRoot 'platform-tools\adb.exe'),
  (Join-Path $SdkRoot 'platforms\android-36\android.jar'),
  (Join-Path $SdkRoot 'build-tools\36.0.0\zipalign.exe'),
  (Join-Path $SdkRoot 'emulator\emulator.exe')
)) {
  if (-not (Test-Path $path)) { throw "Required Android SDK component missing: $path" }
}

Write-Host "Android SDK bootstrap PASS: $SdkRoot" -ForegroundColor Green
