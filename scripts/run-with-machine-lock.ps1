param(
  [Parameter(Mandatory=$true)]
  [string]$Script,
  [string[]]$Arguments = @(),
  [int]$TimeoutSeconds = 7200
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Firewall = Join-Path $PSScriptRoot 'assert-cross-project-build-sync.ps1'
$PacketRoot = Join-Path $RepoRoot 'build-intelligence'

function Run-Firewall {
  if (-not (Test-Path $Firewall)) {
    if (Test-Path $PacketRoot) { throw 'Build-intelligence packets exist but the sync firewall is missing.' }
    return
  }

  & powershell -NoProfile -ExecutionPolicy Bypass -File $Firewall -SelfTest
  if ($LASTEXITCODE -ne 0) { throw "Cross-project build sync firewall self-test failed with exit code $LASTEXITCODE." }

  if (Test-Path $PacketRoot) {
    $packets = @(Get-ChildItem $PacketRoot -File -Filter '*.json' | Sort-Object FullName)
    foreach ($packet in $packets) {
      & powershell -NoProfile -ExecutionPolicy Bypass -File $Firewall -Path $packet.FullName
      if ($LASTEXITCODE -ne 0) { throw "Cross-project build-intelligence packet rejected: $($packet.Name)" }
    }
  }
}

Run-Firewall

$MutexName = 'SHMIDT_ZERO_COST_CI_MACHINE_LOCK_V1'
$mutex = New-Object System.Threading.Mutex -ArgumentList $false, $MutexName
$acquired = $false

try {
  Write-Host "Waiting for shared SHMIDT CI machine lock: $MutexName" -ForegroundColor Cyan
  try {
    $acquired = $mutex.WaitOne([TimeSpan]::FromSeconds($TimeoutSeconds))
  } catch [System.Threading.AbandonedMutexException] {
    $acquired = $true
    Write-Host 'Previous CI owner exited unexpectedly; taking the abandoned machine lock.' -ForegroundColor Yellow
  }

  if (-not $acquired) {
    throw "Timed out after $TimeoutSeconds seconds waiting for the shared SHMIDT CI machine lock."
  }

  Write-Host "Acquired shared SHMIDT CI machine lock. Running: $Script $($Arguments -join ' ')" -ForegroundColor Green
  & powershell -NoProfile -ExecutionPolicy Bypass -File $Script @Arguments
  $code = $LASTEXITCODE
  if ($code -ne 0) { throw "Locked CI command failed with exit code $code." }
} finally {
  if ($acquired) {
    try { $mutex.ReleaseMutex() } catch {}
  }
  $mutex.Dispose()
}

Write-Host 'Released shared SHMIDT CI machine lock.' -ForegroundColor Green
exit 0
