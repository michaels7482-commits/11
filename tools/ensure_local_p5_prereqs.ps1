param(
  [string]$EvidenceDir = ''
)

$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'

function Refresh-Path {
  $machine=[Environment]::GetEnvironmentVariable('Path','Machine')
  $user=[Environment]::GetEnvironmentVariable('Path','User')
  $env:Path="$machine;$user"
  $gitBin="$env:ProgramFiles\Git\bin"
  if(Test-Path (Join-Path $gitBin 'bash.exe')){ $env:Path="$gitBin;$env:Path" }
}
function Ensure-Winget {
  if(-not (Get-Command winget -ErrorAction SilentlyContinue)){
    throw 'winget/App Installer is required only when Git or Python 3 must be repaired automatically.'
  }
}
function Test-Python3([string]$Command,[string[]]$PrefixArgs) {
  if(-not (Get-Command $Command -ErrorAction SilentlyContinue)){ return $false }
  try {
    $output=& $Command @PrefixArgs -c 'import sys; print(sys.version_info.major)' 2>$null
    if($LASTEXITCODE -ne 0){ return $false }
    $last=($output | Select-Object -Last 1)
    return $null -ne $last -and $last.ToString().Trim() -eq '3'
  } catch { return $false }
}
function Ensure-GitBash {
  if(-not (Get-Command git -ErrorAction SilentlyContinue)){
    Ensure-Winget
    Write-Host 'Installing Git for Windows...' -ForegroundColor Cyan
    & winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
    if($LASTEXITCODE -ne 0){ throw 'Git installation failed.' }
    Refresh-Path
  }
  $bashCandidates=@(
    "$env:ProgramFiles\Git\bin\bash.exe",
    "$env:ProgramFiles\Git\usr\bin\bash.exe"
  ) | Where-Object { $_ -and (Test-Path $_) }
  if($bashCandidates.Count -eq 0){ throw 'Git Bash is unavailable after Git repair.' }
  Write-Host "P5_PREREQ_OK: Git + Bash" -ForegroundColor Green
}
function Ensure-Python3 {
  if(Test-Python3 'python' @()){ Write-Host 'P5_PREREQ_OK: Python 3 (python)' -ForegroundColor Green; return }
  if(Test-Python3 'py' @('-3')){ Write-Host 'P5_PREREQ_OK: Python 3 (py -3)' -ForegroundColor Green; return }
  Ensure-Winget
  Write-Host 'Installing Python 3...' -ForegroundColor Cyan
  & winget install --id Python.Python.3.13 --exact --accept-source-agreements --accept-package-agreements --silent
  if($LASTEXITCODE -ne 0){ throw 'Python 3 installation failed.' }
  Refresh-Path
  if(-not (Test-Python3 'python' @()) -and -not (Test-Python3 'py' @('-3'))){
    throw 'A real Python 3 interpreter is still unavailable after repair.'
  }
  Write-Host 'P5_PREREQ_OK: Python 3 installed' -ForegroundColor Green
}
function Resolve-Sdk {
  foreach($sdk in @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,(Join-Path $env:LOCALAPPDATA 'Android\Sdk')) | Where-Object { $_ }){
    if(Test-Path $sdk){ return $sdk }
  }
  return $null
}

function Write-PrereqEvidence([string]$Result,[string]$Message) {
  if([string]::IsNullOrWhiteSpace($EvidenceDir)){ return }
  try {
    New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null
    @(
      "result=$Result",
      "message=$Message",
      "utc=$([DateTime]::UtcNow.ToString('o'))",
      "android_home=$env:ANDROID_HOME",
      "android_sdk_root=$env:ANDROID_SDK_ROOT",
      "java_home=$env:JAVA_HOME"
    ) | Set-Content -LiteralPath (Join-Path $EvidenceDir 'LOCAL_PREREQ_RESULT.txt') -Encoding UTF8
  } catch {
    Write-Host "P5_PREREQ_EVIDENCE_WARN: $($_.Exception.Message)" -ForegroundColor Yellow
  }
}

try {
  Write-Host 'SOS local P5 prerequisite self-heal' -ForegroundColor Cyan
  Write-Host '===================================' -ForegroundColor Cyan

  Ensure-GitBash
  Ensure-Python3

  $sdk=Resolve-Sdk
  if(-not $sdk){
    throw 'Android SDK was not found. P5 runner can repair emulator components only inside an existing Android SDK; it will not install Android Studio or accept SDK licenses automatically.'
  }
  $env:ANDROID_HOME=$sdk
  $env:ANDROID_SDK_ROOT=$sdk

  # Deliberately do NOT require Java, Gradle, platform 36 or Build Tools 36.
  # P5 consumes the already-promoted APK and performs no product build.
  Write-Host "P5_PREREQ_OK: Android SDK root exists at $sdk" -ForegroundColor Green
  Write-Host 'P5_PREREQS_PASS=1' -ForegroundColor Green
  Write-PrereqEvidence 'PASS' "Android SDK root exists at $sdk"
  exit 0
}
catch {
  $message=$_.Exception.Message
  Write-PrereqEvidence 'FAIL' $message
  Write-Host "P5_PREREQ_FAIL: $message" -ForegroundColor Red
  exit 1
}
