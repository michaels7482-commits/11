$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

$RunnerScript=Join-Path $PSScriptRoot 'setup_self_hosted_runner.ps1'
$RunnerDir=Join-Path $env:USERPROFILE 'sos-ci-runner'

function Ensure-Winget {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'winget is unavailable; Microsoft App Installer is required.' }
}

function Ensure-GitHubCli {
  if (Get-Command gh -ErrorAction SilentlyContinue) { return }
  Ensure-Winget
  Write-Host 'Installing GitHub CLI...' -ForegroundColor Cyan
  & winget install --id GitHub.cli --exact --accept-source-agreements --accept-package-agreements --silent
  if ($LASTEXITCODE -ne 0) { throw 'GitHub CLI installation failed.' }
  $machine=[Environment]::GetEnvironmentVariable('Path','Machine')
  $user=[Environment]::GetEnvironmentVariable('Path','User')
  $env:Path="$machine;$user"
  if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw 'GitHub CLI was installed but is not available on PATH.' }
}

function Test-IsAdministrator {
  $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
  $principal=New-Object Security.Principal.WindowsPrincipal($identity)
  return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

Write-Host 'SOS CI — one-shot runner bootstrap' -ForegroundColor Cyan
Write-Host '=================================='
Write-Host ''

if (Test-Path (Join-Path $RunnerDir '.runner')) {
  Write-Host 'Existing SOS runner registration found. Starting it now.' -ForegroundColor Cyan
  & $RunnerScript
  if ($LASTEXITCODE -ne 0) { throw 'Registered SOS runner could not be started.' }
  Write-Host 'SOS runner is online or starting. Queued exact-RC workflow can proceed.' -ForegroundColor Green
  exit 0
}

Ensure-GitHubCli
& gh auth status --hostname github.com 1>$null 2>$null
if ($LASTEXITCODE -ne 0) {
  throw 'GitHub CLI is not authenticated. Open GitHub CLI authentication once, then run START_SOS_CI.cmd again.'
}

Write-Host 'Requesting one-hour repository runner registration token through GitHub API...' -ForegroundColor Cyan
$token=(& gh api --method POST 'repos/michaels7482-commits/11/actions/runners/registration-token' --jq '.token' 2>$null | Select-Object -First 1).Trim()
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($token)) {
  throw 'GitHub CLI authentication lacks repository Administration(write) needed to create a runner registration token.'
}

try {
  if (Test-IsAdministrator) {
    & $RunnerScript -RunnerToken $token -InstallAsService
  } else {
    & $RunnerScript -RunnerToken $token
  }
  if ($LASTEXITCODE -ne 0) { throw 'SOS self-hosted runner bootstrap failed.' }
} finally {
  $token=$null
}

Write-Host ''
Write-Host 'SOS RUNNER READY — GitHub queued build should start automatically.' -ForegroundColor Green
