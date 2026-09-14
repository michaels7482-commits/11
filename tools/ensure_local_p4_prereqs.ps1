$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'

function Refresh-Path {
  $machine=[Environment]::GetEnvironmentVariable('Path','Machine')
  $user=[Environment]::GetEnvironmentVariable('Path','User')
  $env:Path="$machine;$user"
  $gitBin="$env:ProgramFiles\Git\bin"
  if (Test-Path (Join-Path $gitBin 'bash.exe')) { $env:Path="$gitBin;$env:Path" }
}
function Ensure-Winget {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'winget/App Installer is required for automatic local prerequisite repair.' }
}
function Ensure-Package([string]$Command,[string]$WingetId,[string]$Label) {
  if (Get-Command $Command -ErrorAction SilentlyContinue) { Write-Host "PREREQ_OK: $Label" -ForegroundColor Green; return }
  Ensure-Winget
  Write-Host "Installing $Label..." -ForegroundColor Cyan
  & winget install --id $WingetId --exact --accept-source-agreements --accept-package-agreements --silent
  if ($LASTEXITCODE -ne 0) { throw "Failed to install $Label" }
  Refresh-Path
  if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) { throw "$Label was installed but '$Command' is still unavailable." }
}
function Test-Python3([string]$Command,[string[]]$PrefixArgs) {
  if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) { return $false }
  try {
    $output=& $Command @PrefixArgs -c 'import sys; print(sys.version_info.major)' 2>$null
    if ($LASTEXITCODE -ne 0) { return $false }
    $last=($output | Select-Object -Last 1)
    return $null -ne $last -and $last.ToString().Trim() -eq '3'
  } catch { return $false }
}
function Ensure-Python3 {
  if (Test-Python3 'python' @()) { Write-Host 'PREREQ_OK: Python 3 (python)' -ForegroundColor Green; return }
  if (Test-Python3 'py' @('-3')) { Write-Host 'PREREQ_OK: Python 3 (py -3)' -ForegroundColor Green; return }
  Ensure-Winget
  Write-Host 'Installing real Python 3; Windows Store aliases do not count...' -ForegroundColor Cyan
  & winget install --id Python.Python.3.13 --exact --accept-source-agreements --accept-package-agreements --silent
  if ($LASTEXITCODE -ne 0) { throw 'Python 3 installation failed.' }
  Refresh-Path
  if (-not (Test-Python3 'python' @()) -and -not (Test-Python3 'py' @('-3'))) {
    throw 'A real Python 3 interpreter is still unavailable after repair.'
  }
  Write-Host 'PREREQ_OK: real Python 3 installed' -ForegroundColor Green
}
function Get-JavaMajor([string]$JavaExe) {
  try {
    $line=((& $JavaExe -version 2>&1) | Select-Object -First 1).ToString()
    if ($line -match 'version\s+"(?<major>\d+)') { return [int]$Matches.major }
  } catch {}
  return -1
}
function Find-Java17Home {
  $homes=New-Object System.Collections.Generic.List[string]
  if ($env:JAVA_HOME) { $homes.Add($env:JAVA_HOME) }
  foreach ($root in @("$env:ProgramFiles\Android\Android Studio\jbr","$env:ProgramFiles\Eclipse Adoptium","$env:ProgramFiles\Microsoft")) {
    if (-not $root -or -not (Test-Path $root)) { continue }
    if (Test-Path (Join-Path $root 'bin\java.exe')) { $homes.Add($root) }
    Get-ChildItem $root -Directory -ErrorAction SilentlyContinue | ForEach-Object { $homes.Add($_.FullName) }
  }
  $jdks=Join-Path $env:USERPROFILE '.jdks'
  if (Test-Path $jdks) { Get-ChildItem $jdks -Directory -ErrorAction SilentlyContinue | ForEach-Object { $homes.Add($_.FullName) } }
  foreach ($home in ($homes | Select-Object -Unique)) {
    $java=Join-Path $home 'bin\java.exe'
    if ((Test-Path $java) -and (Get-JavaMajor $java) -eq 17) { return $home }
  }
  return $null
}
function Ensure-Java17 {
  $home=Find-Java17Home
  if (-not $home) {
    Ensure-Winget
    Write-Host 'Installing Java 17 (Eclipse Temurin)...' -ForegroundColor Cyan
    & winget install --id EclipseAdoptium.Temurin.17.JDK --exact --accept-source-agreements --accept-package-agreements --silent
    if ($LASTEXITCODE -ne 0) { throw 'Java 17 installation failed.' }
    Refresh-Path
    $home=Find-Java17Home
  }
  if (-not $home) { throw 'Java 17 is still unavailable after repair.' }
  $env:JAVA_HOME=$home
  $env:Path="$(Join-Path $home 'bin');$env:Path"
  Write-Host "PREREQ_OK: Java 17 at $home" -ForegroundColor Green
}
function Resolve-Sdk {
  foreach ($sdk in @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,(Join-Path $env:LOCALAPPDATA 'Android\Sdk')) | Where-Object { $_ }) {
    if (Test-Path $sdk) { return $sdk }
  }
  return $null
}
function Resolve-SdkManager([string]$Sdk) {
  $latest=Join-Path $Sdk 'cmdline-tools\latest\bin\sdkmanager.bat'
  if (Test-Path $latest) { return $latest }
  $root=Join-Path $Sdk 'cmdline-tools'
  if (Test-Path $root) {
    return (Get-ChildItem $root -Recurse -Filter sdkmanager.bat -File -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName)
  }
  return $null
}
function Ensure-Android36 {
  $sdk=Resolve-Sdk
  if (-not $sdk) { throw 'Android SDK was not found. Android Studio must have an SDK location configured.' }
  $required=@(
    (Join-Path $sdk 'platforms\android-36\android.jar'),
    (Join-Path $sdk 'build-tools\36.0.0\aapt2.exe'),
    (Join-Path $sdk 'build-tools\36.0.0\apksigner.bat'),
    (Join-Path $sdk 'build-tools\36.0.0\zipalign.exe')
  )
  $missing=@($required | Where-Object { -not (Test-Path $_) })
  if ($missing.Count -gt 0) {
    $sdkmanager=Resolve-SdkManager $sdk
    if (-not $sdkmanager) { throw 'Android SDK 36/Build Tools 36.0.0 are missing and sdkmanager is unavailable.' }
    Write-Host 'Repairing Android platform 36 + Build Tools 36.0.0 using existing license state only...' -ForegroundColor Cyan
    'N' | & $sdkmanager 'platforms;android-36' 'build-tools;36.0.0'
    if ($LASTEXITCODE -ne 0) { throw 'Android SDK repair stopped. No Android license was accepted automatically.' }
    $missing=@($required | Where-Object { -not (Test-Path $_) })
    if ($missing.Count -gt 0) { throw 'Android SDK repair completed without all required platform/build-tool files.' }
  }
  $env:ANDROID_HOME=$sdk
  $env:ANDROID_SDK_ROOT=$sdk
  Write-Host "PREREQ_OK: Android SDK 36 + Build Tools 36.0.0 at $sdk" -ForegroundColor Green
}

Write-Host 'SOS local P4 prerequisite self-heal' -ForegroundColor Cyan
Write-Host '===================================' -ForegroundColor Cyan
Ensure-Package 'git' 'Git.Git' 'Git for Windows'
Refresh-Path
if (-not (Get-Command bash -ErrorAction SilentlyContinue)) {
  $gitBash="$env:ProgramFiles\Git\bin\bash.exe"
  if (Test-Path $gitBash) { $env:Path="$(Split-Path $gitBash -Parent);$env:Path" }
}
if (-not (Get-Command bash -ErrorAction SilentlyContinue)) { throw 'Git Bash is unavailable after Git repair.' }
Ensure-Python3
Ensure-Java17
Ensure-Android36
Write-Host 'LOCAL_P4_PREREQS_PASS=1' -ForegroundColor Green
exit 0
