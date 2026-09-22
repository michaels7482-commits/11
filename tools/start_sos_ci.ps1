$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

$RunnerScript=Join-Path $PSScriptRoot 'setup_self_hosted_runner.ps1'
$RunnerDir=Join-Path $env:USERPROFILE 'sos-ci-runner'
$RegistrationUri='https://api.github.com/repos/michaels7482-commits/11/actions/runners/registration-token'

function Test-IsAdministrator {
  $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
  $principal=New-Object Security.Principal.WindowsPrincipal($identity)
  return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Ensure-UserRunnerAutostart {
  $scriptPath=(Resolve-Path -LiteralPath $PSCommandPath).Path
  $runKey='HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
  $command='powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $scriptPath + '"'
  New-Item -Path $runKey -Force | Out-Null
  New-ItemProperty -Path $runKey -Name 'SOSGitHubRunner' -PropertyType String -Value $command -Force | Out-Null
  Write-Host 'SOS runner user-logon persistence READY (HKCU Run fallback).' -ForegroundColor Green
}


function Get-TokenFromGh {
  if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { return $null }
  & gh auth status --hostname github.com 1>$null 2>$null
  if ($LASTEXITCODE -ne 0) { return $null }
  try {
    $value=(& gh api --method POST 'repos/michaels7482-commits/11/actions/runners/registration-token' --jq '.token' 2>$null | Select-Object -First 1)
    if ($LASTEXITCODE -eq 0 -and $value) { return $value.ToString().Trim() }
  } catch {}
  return $null
}

function Get-TokenFromGitCredential {
  if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return $null }
  $credential=$null
  try {
    $request="protocol=https`nhost=github.com`n`n"
    $response=$request | & git credential fill 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $response) { return $null }
    $passwordLine=$response | Where-Object { $_ -like 'password=*' } | Select-Object -First 1
    if (-not $passwordLine) { return $null }
    $credential=$passwordLine.Substring('password='.Length)
    if ([string]::IsNullOrWhiteSpace($credential)) { return $null }
    $headers=@{
      'Accept'='application/vnd.github+json'
      'Authorization'="Bearer $credential"
      'X-GitHub-Api-Version'='2026-03-10'
      'User-Agent'='SOS-CI-Runner-Bootstrap'
    }
    $result=Invoke-RestMethod -Method Post -Uri $RegistrationUri -Headers $headers
    if ($result -and -not [string]::IsNullOrWhiteSpace($result.token)) {
      return $result.token.ToString().Trim()
    }
  } catch {
    return $null
  } finally {
    $credential=$null
  }
  return $null
}

Write-Host 'SOS CI — one-shot runner bootstrap' -ForegroundColor Cyan
Write-Host '=================================='
Write-Host ''

if (Test-Path (Join-Path $RunnerDir '.runner')) {
  Write-Host 'Existing SOS runner registration found. Starting it now.' -ForegroundColor Cyan
  if (Test-IsAdministrator) {
    & $RunnerScript -InstallAsService
  } else {
    Ensure-UserRunnerAutostart
    & $RunnerScript
  }
  if ($LASTEXITCODE -ne 0) { throw 'Registered SOS runner could not be started.' }
  Write-Host 'SOS runner is online or starting. Queued exact-RC workflow can proceed.' -ForegroundColor Green
  exit 0
}

Write-Host 'No existing SOS runner registration. Acquiring a one-hour registration token without storing credentials...' -ForegroundColor Cyan
$token=Get-TokenFromGh
if ([string]::IsNullOrWhiteSpace($token)) {
  $token=Get-TokenFromGitCredential
}
if ([string]::IsNullOrWhiteSpace($token)) {
  throw 'Automatic GitHub authentication was unavailable. GitHub CLI auth or an existing Git Credential Manager login with repository Administration(write) is required once.'
}

try {
  if (Test-IsAdministrator) {
    & $RunnerScript -RunnerToken $token -InstallAsService
  } else {
    Ensure-UserRunnerAutostart
    & $RunnerScript -RunnerToken $token
  }
  if ($LASTEXITCODE -ne 0) { throw 'SOS self-hosted runner bootstrap failed.' }
} finally {
  $token=$null
}

Write-Host ''
Write-Host 'SOS RUNNER READY — GitHub queued build should start automatically.' -ForegroundColor Green
