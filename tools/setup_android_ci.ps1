param(
  [string]$SdkRoot = "$env:LOCALAPPDATA\Android\Sdk",
  [switch]$WithEmulator,
  [switch]$AcceptAndroidSdkLicense
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$ToolsVersion = '15859902'
$ToolsFile = "commandlinetools-win-${ToolsVersion}_latest.zip"
$ToolsUrl = "https://dl.google.com/android/repository/$ToolsFile"
$ToolsSha256 = '90ae805d20434428bffcb699c290860f19bb5f66a67e6b330067e3de801fb04a'

if (-not $AcceptAndroidSdkLicense) {
  throw 'Android SDK installation requires explicit acceptance. Read https://developer.android.com/studio/terms and re-run with -AcceptAndroidSdkLicense if accepted.'
}
if (-not (Get-Command java -ErrorAction SilentlyContinue)) {
  throw 'Java 17 must be installed and available on PATH.'
}

New-Item -ItemType Directory -Force -Path $SdkRoot | Out-Null
$latest = Join-Path $SdkRoot 'cmdline-tools\latest'
$sdkmanager = Join-Path $latest 'bin\sdkmanager.bat'

if (-not (Test-Path $sdkmanager)) {
  $zip = Join-Path $env:TEMP $ToolsFile
  Write-Host "Downloading official Android command-line tools $ToolsVersion..." -ForegroundColor Cyan
  Invoke-WebRequest -UseBasicParsing -Uri $ToolsUrl -OutFile $zip
  $actual = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actual -ne $ToolsSha256) {
    Remove-Item $zip -Force -ErrorAction SilentlyContinue
    throw "Android command-line tools SHA-256 mismatch. Expected $ToolsSha256, got $actual"
  }

  $extract = Join-Path $env:TEMP "sos-android-tools-$ToolsVersion"
  Remove-Item -Recurse -Force $extract -ErrorAction SilentlyContinue
  New-Item -ItemType Directory -Force -Path $extract | Out-Null
  Expand-Archive -Path $zip -DestinationPath $extract -Force
  Remove-Item $zip -Force
  New-Item -ItemType Directory -Force -Path $latest | Out-Null
  Copy-Item -Path (Join-Path $extract 'cmdline-tools\*') -Destination $latest -Recurse -Force
  Remove-Item -Recurse -Force $extract -ErrorAction SilentlyContinue
}

$env:ANDROID_HOME = $SdkRoot
$env:ANDROID_SDK_ROOT = $SdkRoot
[Environment]::SetEnvironmentVariable('ANDROID_HOME',$SdkRoot,'User')
[Environment]::SetEnvironmentVariable('ANDROID_SDK_ROOT',$SdkRoot,'User')

1..250 | ForEach-Object { 'y' } | & $sdkmanager --licenses | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Android SDK license acceptance failed.' }

$packages = @('platform-tools','platforms;android-36','build-tools;36.0.0')
if ($WithEmulator) {
  $packages += @('emulator','system-images;android-35;google_apis;x86_64')
}

Write-Host "Installing Android packages: $($packages -join ', ')" -ForegroundColor Cyan
& $sdkmanager $packages
if ($LASTEXITCODE -ne 0) { throw 'Android SDK package installation failed.' }

$required = @(
  (Join-Path $SdkRoot 'platform-tools\adb.exe'),
  (Join-Path $SdkRoot 'platforms\android-36\android.jar'),
  (Join-Path $SdkRoot 'build-tools\36.0.0\zipalign.exe')
)
if ($WithEmulator) {
  $required += (Join-Path $SdkRoot 'emulator\emulator.exe')
}
foreach ($path in $required) {
  if (-not (Test-Path $path)) { throw "Missing required Android component: $path" }
}

Write-Host 'Android CI SDK bootstrap PASS' -ForegroundColor Green
Write-Host "ANDROID_HOME=$SdkRoot"
