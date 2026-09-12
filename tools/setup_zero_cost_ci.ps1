param(
  [switch]$InstallAsService
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

Write-Host 'SOS — Zero-Cost CI Setup' -ForegroundColor Cyan
Write-Host '========================'
Write-Host 'Private repo, local/self-hosted build + QA + emulator. No paid CI.'
Write-Host ''

$license=Read-Host 'Have you read and accepted the Android SDK License at https://developer.android.com/studio/terms ? Type YES to continue'
if ($license -ne 'YES') { throw 'Setup stopped: Android SDK License acceptance is required.' }

function Ensure-Winget {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'winget is not available. Install Microsoft App Installer first.' }
}
function Refresh-Path {
  $machine=[Environment]::GetEnvironmentVariable('Path','Machine')
  $user=[Environment]::GetEnvironmentVariable('Path','User')
  $env:Path="$machine;$user"
  $gitBin="$env:ProgramFiles\Git\bin"
  if (Test-Path (Join-Path $gitBin 'bash.exe')) { $env:Path="$gitBin;$env:Path" }
}
function Ensure-Package([string]$Command,[string]$WingetId,[string]$Label) {
  if (Get-Command $Command -ErrorAction SilentlyContinue) { Write-Host "OK: $Label command already available." -ForegroundColor Green; return }
  Ensure-Winget
  Write-Host "Installing $Label..." -ForegroundColor Cyan
  & winget install --id $WingetId --exact --accept-source-agreements --accept-package-agreements --silent
  if ($LASTEXITCODE -ne 0) { throw "Failed to install $Label" }
  Refresh-Path
}
function Ensure-WingetId([string]$WingetId,[string]$Label) {
  Ensure-Winget
  $listed=(& winget list --id $WingetId --exact --accept-source-agreements 2>$null | Out-String)
  if ($LASTEXITCODE -eq 0 -and $listed -match [regex]::Escape($WingetId)) {
    Write-Host "OK: $Label installed." -ForegroundColor Green
    return
  }
  Write-Host "Installing $Label..." -ForegroundColor Cyan
  & winget install --id $WingetId --exact --accept-source-agreements --accept-package-agreements --silent
  if ($LASTEXITCODE -ne 0) { throw "Failed to install $Label" }
  Refresh-Path
}
function Select-TemurinJava([int]$Major) {
  $root=Join-Path $env:ProgramFiles 'Eclipse Adoptium'
  $candidate=$null
  if (Test-Path $root) {
    $candidate=Get-ChildItem $root -Directory -ErrorAction SilentlyContinue |
      Where-Object { $_.Name -like "jdk-$Major*" } |
      Sort-Object Name -Descending |
      Select-Object -First 1
  }
  if (-not $candidate) { throw "Temurin Java $Major installation directory was not found under $root" }
  $env:JAVA_HOME=$candidate.FullName
  $env:Path="$(Join-Path $candidate.FullName 'bin');$env:Path"
  $first=((& java -version 2>&1) | Select-Object -First 1).ToString()
  if ($first -notmatch "version \"$Major(\.|\")") { throw "Failed to select Java $Major. Found: $first" }
  Write-Host "Selected Java $Major: $($candidate.FullName)" -ForegroundColor Green
}

Write-Host 'Step 1/5 — Windows prerequisites' -ForegroundColor Cyan
Ensure-Package 'git' 'Git.Git' 'Git for Windows'
Refresh-Path
if (-not (Get-Command bash -ErrorAction SilentlyContinue)) {
  $gitBin="$env:ProgramFiles\Git\bin"
  if (Test-Path (Join-Path $gitBin 'bash.exe')) { $env:Path="$gitBin;$env:Path" }
}
if (-not (Get-Command bash -ErrorAction SilentlyContinue)) { throw 'Git Bash was not found after Git installation.' }
Ensure-Package 'node' 'OpenJS.NodeJS' 'Node.js'
Ensure-Package 'python' 'Python.Python.3.13' 'Python 3.13'
Ensure-WingetId 'EclipseAdoptium.Temurin.17.JDK' 'Java 17 JDK'
Refresh-Path
Select-TemurinJava 17

Write-Host 'Step 2/5 — pinned Gradle 8.13' -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'setup_gradle_8_13.ps1')
if ($LASTEXITCODE -ne 0) { throw 'Gradle setup failed.' }
Refresh-Path
Select-TemurinJava 17

Write-Host 'Step 3/5 — Android SDK + API 35 emulator image' -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'setup_android_ci.ps1') -WithEmulator -AcceptAndroidSdkLicense
if ($LASTEXITCODE -ne 0) { throw 'Android SDK/emulator setup failed.' }
Refresh-Path
Select-TemurinJava 17

Write-Host 'Step 4/5 — local build + QA before runner registration' -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'local_ci.ps1') -Mode qa
if ($LASTEXITCODE -ne 0) { throw 'Local SOS build/QA failed. Runner registration is intentionally blocked until QA passes.' }

Write-Host 'Step 5/5 — repository self-hosted runner' -ForegroundColor Cyan
Write-Host 'Copy the short-lived token from GitHub: Settings → Actions → Runners → New self-hosted runner.'
Write-Host 'The token is used only for the registration call and is not written to project files.'
$secure=Read-Host 'Paste the one-time runner token' -AsSecureString
$ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $token=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
  if ([string]::IsNullOrWhiteSpace($token)) { throw 'Runner token was empty.' }
  $runnerScript=Join-Path $PSScriptRoot 'setup_self_hosted_runner.ps1'
  if ($InstallAsService) {
    & $runnerScript -RunnerToken $token -InstallAsService
  } else {
    & $runnerScript -RunnerToken $token
  }
  if ($LASTEXITCODE -ne 0) { throw 'SOS self-hosted runner setup failed.' }
} finally {
  if ($ptr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
  $token=$null; $secure=$null
}

Write-Host ''
Write-Host 'SOS zero-cost CI setup completed.' -ForegroundColor Green
Write-Host 'Java 17 was selected explicitly for SOS; Studio Shmidt may keep Java 21 on the same machine.'
Write-Host 'Next: start the runner/service and execute the self-hosted workflow. Emulator PASS still requires an actual local emulator run; real SIM/device PASS remains separate.'
