param(
  [Parameter(Mandatory=$true)]
  [string]$RunnerToken,
  [string]$RunnerName = "sos-$env:COMPUTERNAME",
  [string]$RunnerDir = "$env:USERPROFILE\sos-zero-cost-runner",
  [switch]$InstallAsService
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$RepoUrl = 'https://github.com/michaels7482-commits/11'

if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { throw 'This bootstrap is Windows-only.' }
if (-not [Environment]::Is64BitOperatingSystem) { throw '64-bit Windows is required.' }

if ($InstallAsService) {
  $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principal = New-Object Security.Principal.WindowsPrincipal($identity)
  if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Installing the runner as a Windows service requires administrator approval.'
  }
}

New-Item -ItemType Directory -Force -Path $RunnerDir | Out-Null
Set-Location $RunnerDir

if (-not (Test-Path '.runner')) {
  $release = Invoke-RestMethod -Uri 'https://api.github.com/repos/actions/runner/releases/latest' -Headers @{ 'User-Agent'='SOS-Zero-Cost-Runner-Bootstrap' }
  $asset = $release.assets | Where-Object { $_.name -match '^actions-runner-win-x64-.*\.zip$' } | Select-Object -First 1
  if (-not $asset) { throw 'Could not locate the official Windows x64 GitHub Actions runner asset.' }

  $zip = Join-Path $RunnerDir $asset.name
  Write-Host "Downloading $($asset.name)..." -ForegroundColor Cyan
  Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $zip -UseBasicParsing

  if ($asset.digest -and $asset.digest -match '^sha256:(.+)$') {
    $expected = $Matches[1].ToLowerInvariant()
    $actual = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected) { throw "Runner SHA-256 mismatch. Expected $expected got $actual" }
    Write-Host 'Runner archive digest verified.' -ForegroundColor Green
  } else {
    Write-Host "Runner SHA-256: $((Get-FileHash $zip -Algorithm SHA256).Hash)" -ForegroundColor Yellow
  }

  Expand-Archive -Path $zip -DestinationPath $RunnerDir -Force
  Remove-Item $zip -Force

  Write-Host 'Registering repository-level SOS runner...' -ForegroundColor Cyan
  & .\config.cmd --unattended --url $RepoUrl --token $RunnerToken --name $RunnerName --labels 'sos-zero-cost' --work '_work' --replace
  if ($LASTEXITCODE -ne 0) { throw 'GitHub runner registration failed.' }
  Write-Host 'SOS runner registered.' -ForegroundColor Green
} else {
  Write-Host "Existing SOS runner configuration found at $RunnerDir; registration is not overwritten." -ForegroundColor Yellow
}

$RunnerToken = $null
Remove-Variable RunnerToken -ErrorAction SilentlyContinue

if ($InstallAsService) {
  & .\svc.cmd status *> $null
  if ($LASTEXITCODE -ne 0) {
    & .\svc.cmd install
    if ($LASTEXITCODE -ne 0) { throw 'Runner service installation failed.' }
  }
  & .\svc.cmd start
  if ($LASTEXITCODE -ne 0) {
    & .\svc.cmd status
    if ($LASTEXITCODE -ne 0) { throw 'Runner service could not be started.' }
  }
  Write-Host 'SOS self-hosted runner service is active or already running.' -ForegroundColor Green
} else {
  Write-Host "Runner registered. Start manually with: cd `"$RunnerDir`" ; .\run.cmd" -ForegroundColor Yellow
}

Write-Host 'Security boundary: private repository, trusted branches only, zero GitHub-hosted minutes.' -ForegroundColor Yellow
