param(
  [Parameter(Mandatory=$true)]
  [string]$RunnerToken,
  [string]$RunnerName = "sos-ci-$env:COMPUTERNAME",
  [string]$RunnerDir = "$env:USERPROFILE\sos-ci-runner",
  [switch]$InstallAsService
)

$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$RepoUrl='https://github.com/michaels7482-commits/11'

if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { throw 'Windows runner bootstrap only.' }
if (-not [Environment]::Is64BitOperatingSystem) { throw '64-bit Windows required.' }

if ($InstallAsService) {
  $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
  $principal=New-Object Security.Principal.WindowsPrincipal($identity)
  if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'InstallAsService requires an elevated PowerShell window.'
  }
}

New-Item -ItemType Directory -Force -Path $RunnerDir | Out-Null
Set-Location $RunnerDir
if (Test-Path '.runner') {
  Write-Host "SOS runner already configured at $RunnerDir; refusing silent replacement." -ForegroundColor Yellow
  exit 0
}

$release=Invoke-RestMethod -Uri 'https://api.github.com/repos/actions/runner/releases/latest' -Headers @{ 'User-Agent'='SOS-CI-Runner-Bootstrap' }
$asset=$release.assets | Where-Object { $_.name -match '^actions-runner-win-x64-.*\.zip$' } | Select-Object -First 1
if (-not $asset) { throw 'Latest Windows x64 Actions runner asset not found.' }
$zip=Join-Path $RunnerDir $asset.name
Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $zip

if ($asset.digest -and $asset.digest -match '^sha256:(.+)$') {
  $expected=$Matches[1].ToLowerInvariant()
  $actual=(Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actual -ne $expected) { throw "Runner archive digest mismatch: expected $expected got $actual" }
}

Expand-Archive -Path $zip -DestinationPath $RunnerDir -Force
Remove-Item $zip -Force

& .\config.cmd --unattended --url $RepoUrl --token $RunnerToken --name $RunnerName --labels 'sos-ci' --work '_work' --replace
if ($LASTEXITCODE -ne 0) { throw 'SOS runner registration failed.' }
$RunnerToken=$null
Remove-Variable RunnerToken -ErrorAction SilentlyContinue

if ($InstallAsService) {
  & .\svc.cmd install
  if ($LASTEXITCODE -ne 0) { throw 'SOS runner service installation failed.' }
  & .\svc.cmd start
  if ($LASTEXITCODE -ne 0) { throw 'SOS runner service start failed.' }
  Write-Host 'SOS self-hosted runner service is running.' -ForegroundColor Green
} else {
  Write-Host "Runner registered. Start with: cd `"$RunnerDir`" ; .\run.cmd" -ForegroundColor Green
}

Write-Host 'Boundary: this trusted runner executes repository workflow code on the local machine. Automatic PR execution remains disabled.' -ForegroundColor Yellow
