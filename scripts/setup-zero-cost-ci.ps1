param(
  [switch]$InstallAsService,
  [switch]$NoService
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

function Test-IsAdmin {
  $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principal = New-Object Security.Principal.WindowsPrincipal($identity)
  return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Ensure-Winget {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'winget is unavailable. Install Microsoft App Installer first.' }
}
function Refresh-Path {
  $env:Path = ([Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User'))
}
function Ensure-Package {
  param([string]$Command,[string]$WingetId,[string]$Label)
  if (Get-Command $Command -ErrorAction SilentlyContinue) { Write-Host "OK: $Label" -ForegroundColor Green; return }
  Ensure-Winget
  Write-Host "Installing $Label..." -ForegroundColor Cyan
  & winget install --id $WingetId --exact --accept-source-agreements --accept-package-agreements --silent
  if ($LASTEXITCODE -ne 0) { throw "winget failed installing $Label" }
  Refresh-Path
}
function Select-Java17 {
  $root = Join-Path $env:ProgramFiles 'Eclipse Adoptium'
  $candidate = Get-ChildItem $root -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -like 'jdk-17*' } |
    Sort-Object Name -Descending |
    Select-Object -First 1
  if (-not $candidate) { throw "Temurin Java 17 was not found under $root" }
  $env:JAVA_HOME = $candidate.FullName
  $env:Path = "$(Join-Path $candidate.FullName 'bin');$env:Path"
  [Environment]::SetEnvironmentVariable('JAVA_HOME',$candidate.FullName,'User')
  $line = ((& java -version 2>&1) | Select-Object -First 1).ToString()
  if ($line -notmatch 'version "17(\.|\")') { throw "Java 17 selection failed: $line" }
}

$UseService = -not $NoService
if ($InstallAsService) { $UseService = $true }
if ($UseService -and -not (Test-IsAdmin)) {
  Write-Host 'Windows will ask once for administrator approval so the private runner can stay active.' -ForegroundColor Yellow
  $args = @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"' + $PSCommandPath + '"'),'-InstallAsService')
  $p = Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $args -Wait -PassThru
  exit $p.ExitCode
}

Write-Host 'SOS — Zero-Cost CI Setup' -ForegroundColor Cyan
Write-Host '========================'
Write-Host 'Private repository. No paid CI. Self-hosted GitHub minutes: 0.'
Write-Host ''
$license = Read-Host 'Have you read and accepted the Android SDK License at https://developer.android.com/studio/terms ? Type YES to continue'
if ($license -ne 'YES') { throw 'Setup stopped because Android SDK license acceptance is required.' }

Write-Host 'Step 1/4 — prerequisites' -ForegroundColor Cyan
Ensure-Package -Command 'git' -WingetId 'Git.Git' -Label 'Git for Windows'
Ensure-Package -Command 'python' -WingetId 'Python.Python.3.13' -Label 'Python 3'
Ensure-Package -Command 'node' -WingetId 'OpenJS.NodeJS' -Label 'Node.js'
Ensure-Package -Command 'gh' -WingetId 'GitHub.cli' -Label 'GitHub CLI'
Ensure-Package -Command 'java' -WingetId 'EclipseAdoptium.Temurin.17.JDK' -Label 'Java 17 JDK'
Refresh-Path
Select-Java17

Write-Host 'Step 2/4 — Android SDK + real local Build/QA' -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'setup-android-sdk.ps1') -AcceptAndroidSdkLicense
if ($LASTEXITCODE -ne 0) { throw 'Android SDK setup failed.' }
& (Join-Path $PSScriptRoot 'local-ci.ps1') -Mode all
if ($LASTEXITCODE -ne 0) { throw 'Local SOS Build/QA failed. Runner registration is blocked until this passes.' }

Write-Host 'Step 3/4 — GitHub browser authorization' -ForegroundColor Cyan
& gh auth status --hostname github.com *> $null
if ($LASTEXITCODE -ne 0) {
  Write-Host 'GitHub will open in the browser for one approval; no runner token needs to be copied.' -ForegroundColor Yellow
  & gh auth login --hostname github.com --web --git-protocol https --skip-ssh-key --scopes repo
  if ($LASTEXITCODE -ne 0) { throw 'GitHub browser authorization did not complete.' }
}
$tokenJson = (& gh api --method POST 'repos/michaels7482-commits/11/actions/runners/registration-token' 2>&1 | Out-String)
if ($LASTEXITCODE -ne 0) { throw "Could not create short-lived runner token. GitHub CLI said: $tokenJson" }
$tokenObj = $tokenJson | ConvertFrom-Json
$token = [string]$tokenObj.token
if ([string]::IsNullOrWhiteSpace($token)) { throw 'GitHub returned an empty runner token.' }

Write-Host 'Step 4/4 — register and start private SOS runner' -ForegroundColor Cyan
try {
  $runnerScript = Join-Path $PSScriptRoot 'setup-self-hosted-runner.ps1'
  if ($UseService) { & $runnerScript -RunnerToken $token -InstallAsService }
  else { & $runnerScript -RunnerToken $token }
  if ($LASTEXITCODE -ne 0) { throw 'SOS self-hosted runner setup failed.' }
} finally {
  $token = $null
  $tokenObj = $null
  $tokenJson = $null
}

Write-Host ''
Write-Host 'SOS ZERO-COST SETUP PASS boundary:' -ForegroundColor Green
Write-Host '- local Build + QA executed before runner registration'
Write-Host '- private self-hosted runner registered'
if ($UseService) { Write-Host '- private runner service started' }
Write-Host '- GitHub-hosted minutes used by this lane: 0'
Write-Host '- emulator smoke is NOT claimed by this setup'
Write-Host '- real-device/SIM direct-send is NOT claimed by this setup'
