param(
  [Parameter(Mandatory=$true)]
  [string]$RunnerToken,
  [string]$RunnerName = "sos-$env:COMPUTERNAME",
  [string]$RunnerDir = "$env:USERPROFILE\sos-zero-cost-runner",
  [switch]$InstallAsService,
  [switch]$StartForCurrentUser
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$RepoUrl = 'https://github.com/michaels7482-commits/11'

function Start-RunnerAsCurrentUser {
  param([string]$Directory)
  $run = Join-Path $Directory 'run.cmd'
  if (-not (Test-Path $run)) { throw "Runner launch script missing: $run" }

  $startup = [Environment]::GetFolderPath('Startup')
  $launcher = Join-Path $startup 'SOS-Zero-Cost-Runner.cmd'
  @(
    '@echo off',
    'if not "%SOS_JAVA_HOME%"=="" set "JAVA_HOME=%SOS_JAVA_HOME%"',
    'if not "%JAVA_HOME%"=="" set "PATH=%JAVA_HOME%\bin;%PATH%"',
    "cd /d `"$Directory`"",
    'call run.cmd'
  ) | Set-Content -Encoding ASCII $launcher

  $directoryPrefix = [IO.Path]::GetFullPath($Directory).TrimEnd('\') + '\'
  $already = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object {
      $_.ExecutablePath -and
      ([IO.Path]::GetFullPath($_.ExecutablePath)).StartsWith($directoryPrefix, [StringComparison]::OrdinalIgnoreCase) -and
      $_.Name -eq 'Runner.Listener.exe'
    } |
    Select-Object -First 1

  if ($already) {
    Write-Host "SOS runner is already active for this directory (PID $($already.ProcessId)); not starting a duplicate listener." -ForegroundColor Green
  } else {
    Start-Process -FilePath 'cmd.exe' -ArgumentList @('/c',('"' + $run + '"')) -WorkingDirectory $Directory -WindowStyle Hidden
    Start-Sleep -Seconds 2
    Write-Host 'SOS runner started for the current Windows user.' -ForegroundColor Green
  }
  Write-Host "Current-user SOS runner launch is installed at: $launcher" -ForegroundColor Green
}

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
  Write-Host "Existing SOS runner configuration found at $RunnerDir; keeping it." -ForegroundColor Yellow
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
} elseif ($StartForCurrentUser) {
  Start-RunnerAsCurrentUser -Directory $RunnerDir
} else {
  Write-Host "Runner registered. Start manually with: cd `"$RunnerDir`" ; .\run.cmd" -ForegroundColor Yellow
}

Write-Host 'Security/runtime boundary:' -ForegroundColor Yellow
Write-Host '- private repository and trusted branches only'
Write-Host '- zero GitHub-hosted minutes'
Write-Host '- current-user mode intentionally preserves access to Android SDK, Java and emulator acceleration'
