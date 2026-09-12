param(
  [Parameter(Mandatory=$true)]
  [string]$Script,
  [string[]]$Arguments = @(),
  [int]$TimeoutSeconds = 7200
)

$ErrorActionPreference = 'Stop'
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
