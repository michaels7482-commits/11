param(
  [Parameter(Mandatory=$false)]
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

function Start-ExistingRunner {
  param([string]$Dir)

  $resolvedDir=$null
  try { $resolvedDir=(Resolve-Path -LiteralPath $Dir -ErrorAction Stop).Path } catch { $resolvedDir=$Dir }

  # Never treat another project's GitHub Actions listener as the SOS runner.
  # This machine can host multiple self-hosted runners, so ownership is proven
  # by executable/service path under the canonical SOS runner directory.
  $listeners=@(Get-CimInstance Win32_Process -Filter "Name='Runner.Listener.exe'" -ErrorAction SilentlyContinue)
  foreach($listener in $listeners){
    $exe=[string]$listener.ExecutablePath
    $cmd=[string]$listener.CommandLine
    $owned=($exe -and $exe.StartsWith($resolvedDir,[System.StringComparison]::OrdinalIgnoreCase)) -or
           ($cmd -and $cmd.IndexOf($resolvedDir,[System.StringComparison]::OrdinalIgnoreCase) -ge 0)
    if($owned){
      Write-Host "SOS self-hosted runner is already running from $resolvedDir." -ForegroundColor Green
      return $true
    }
  }

  $services=@(Get-CimInstance Win32_Service -ErrorAction SilentlyContinue | Where-Object { $_.Name -like 'actions.runner.*' })
  foreach($service in $services){
    $path=[string]$service.PathName
    $owned=($path -and $path.IndexOf($resolvedDir,[System.StringComparison]::OrdinalIgnoreCase) -ge 0) -or
           ($service.Name -like 'actions.runner.*sos-ci-*')
    if(-not $owned){ continue }

    $svc=Get-Service -Name $service.Name -ErrorAction SilentlyContinue
    if(-not $svc){ continue }
    if($svc.Status -ne 'Running'){ Start-Service $svc.Name }
    $svc.Refresh()
    if($svc.Status -eq 'Running'){
      Write-Host "SOS self-hosted runner service is running: $($svc.Name)" -ForegroundColor Green
      return $true
    }
  }

  $run=Join-Path $resolvedDir 'run.cmd'
  if(Test-Path -LiteralPath $run){
    Start-Process -FilePath $run -WorkingDirectory $resolvedDir
    Start-Sleep -Seconds 2

    $ownedListener=@(Get-CimInstance Win32_Process -Filter "Name='Runner.Listener.exe'" -ErrorAction SilentlyContinue | Where-Object {
      ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($resolvedDir,[System.StringComparison]::OrdinalIgnoreCase)) -or
      ($_.CommandLine -and $_.CommandLine.IndexOf($resolvedDir,[System.StringComparison]::OrdinalIgnoreCase) -ge 0)
    })
    if($ownedListener.Count -gt 0){
      Write-Host "SOS self-hosted runner started from $resolvedDir." -ForegroundColor Green
      return $true
    }
    Write-Host 'SOS run.cmd launched but the SOS-owned Runner.Listener was not observed yet.' -ForegroundColor Yellow
  }
  return $false
}

# First try to revive any already-configured runner on this Windows machine,
# regardless of where its working directory lives. This path never needs a
# registration token and performs no new registration.
if (Start-ExistingRunner -Dir $RunnerDir) {
  exit 0
}

New-Item -ItemType Directory -Force -Path $RunnerDir | Out-Null
Set-Location $RunnerDir
if (Test-Path '.runner') {
  Write-Host "SOS runner already configured at $RunnerDir." -ForegroundColor Cyan

  if ($InstallAsService) {
    $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
    $principal=New-Object Security.Principal.WindowsPrincipal($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
      throw 'InstallAsService requires an elevated PowerShell window.'
    }

    $resolvedDir=(Resolve-Path -LiteralPath $RunnerDir).Path
    $ownedService=@(Get-CimInstance Win32_Service -ErrorAction SilentlyContinue | Where-Object {
      $_.Name -like 'actions.runner.*' -and $_.PathName -and
      $_.PathName.IndexOf($resolvedDir,[System.StringComparison]::OrdinalIgnoreCase) -ge 0
    } | Select-Object -First 1)

    if($ownedService.Count -eq 0){
      & .\svc.cmd install
      if ($LASTEXITCODE -ne 0) { throw 'SOS runner service installation failed for existing registration.' }
      $ownedService=@(Get-CimInstance Win32_Service -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -like 'actions.runner.*' -and $_.PathName -and
        $_.PathName.IndexOf($resolvedDir,[System.StringComparison]::OrdinalIgnoreCase) -ge 0
      } | Select-Object -First 1)
    }

    if($ownedService.Count -eq 0){ throw 'SOS runner service was not discoverable after installation.' }
    $serviceName=[string]$ownedService[0].Name
    Set-Service -Name $serviceName -StartupType Automatic
    Start-Service -Name $serviceName -ErrorAction SilentlyContinue
    $svc=Get-Service -Name $serviceName -ErrorAction Stop
    $svc.Refresh()
    if($svc.Status -ne 'Running'){ throw 'SOS runner service could not be started for existing registration.' }
    Write-Host "SOS runner persistence READY: $serviceName is Automatic + Running." -ForegroundColor Green
    exit 0
  }

  if (-not (Start-ExistingRunner -Dir $RunnerDir)) { throw 'Registered SOS runner could not be started.' }
  exit 0
}

if ([string]::IsNullOrWhiteSpace($RunnerToken)) { throw 'Runner token is required only for first-time registration.' }

if ($InstallAsService) {
  $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
  $principal=New-Object Security.Principal.WindowsPrincipal($identity)
  if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'InstallAsService requires an elevated PowerShell window.'
  }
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

& .\config.cmd --unattended --url $RepoUrl --token $RunnerToken --name $RunnerName --work '_work' --replace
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
  if (-not (Start-ExistingRunner -Dir $RunnerDir)) { throw 'SOS runner registered but could not be started.' }
}

Write-Host 'Boundary: this trusted runner executes repository workflow code on the local machine. Automatic PR execution remains disabled.' -ForegroundColor Yellow
