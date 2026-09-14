$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'

function Refresh-Path {
  $machine=[Environment]::GetEnvironmentVariable('Path','Machine')
  $user=[Environment]::GetEnvironmentVariable('Path','User')
  $env:Path="$machine;$user"
  $gitBin="$env:ProgramFiles\Git\bin"
  if (Test-Path (Join-Path $gitBin 'bash.exe')) { $env:Path="$gitBin;$env:Path" }
}
function Ensure-Winget {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'winget/App Installer is required for automatic checkpoint prerequisite repair.' }
}
function Test-Python38([string]$Command,[string[]]$PrefixArgs) {
  if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) { return $false }
  try {
    $output=& $Command @PrefixArgs -c 'import sys; print(1 if sys.version_info >= (3,8) else 0)' 2>$null
    if ($LASTEXITCODE -ne 0) { return $false }
    $last=($output | Select-Object -Last 1)
    return $null -ne $last -and $last.ToString().Trim() -eq '1'
  } catch { return $false }
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
  Ensure-Winget
  Write-Host 'Installing Git for Windows...' -ForegroundColor Cyan
  & winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
  if ($LASTEXITCODE -ne 0) { throw 'Git installation failed.' }
  Refresh-Path
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Git is unavailable after repair.' }

if (-not (Test-Python38 'python' @()) -and -not (Test-Python38 'py' @('-3'))) {
  Ensure-Winget
  Write-Host 'Installing Python 3.13 for verified checkpoint tooling...' -ForegroundColor Cyan
  & winget install --id Python.Python.3.13 --exact --accept-source-agreements --accept-package-agreements --silent
  if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 installation failed.' }
  Refresh-Path
}
if (-not (Test-Python38 'python' @()) -and -not (Test-Python38 'py' @('-3'))) {
  throw 'Python >=3.8 is unavailable after repair.'
}

Write-Host 'CHECKPOINT_PREREQS_PASS=1' -ForegroundColor Green
exit 0
