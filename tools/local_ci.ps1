param(
  [ValidateSet('all','build','qa','emulator')]
  [string]$Mode = 'all'
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

$EvidenceDir = Join-Path $RepoRoot 'artifacts\local-ci'
New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$EvidencePath = Join-Path $EvidenceDir "sos-local-ci-$Stamp.json"
$script:Steps = @()
$script:Status = 'PASS'
$script:Failure = $null

function Add-Step([string]$Name,[string]$Status,[double]$Seconds,[string]$Detail='') {
  $script:Steps += [ordered]@{ name=$Name; status=$Status; seconds=[math]::Round($Seconds,2); detail=$Detail }
}
function Invoke-Step([string]$Name,[scriptblock]$Action) {
  Write-Host "`n==> $Name" -ForegroundColor Cyan
  $sw = [Diagnostics.Stopwatch]::StartNew()
  try {
    $global:LASTEXITCODE = 0
    & $Action
    if ($LASTEXITCODE -ne 0) { throw "$Name exited with code $LASTEXITCODE" }
    $sw.Stop(); Add-Step $Name 'PASS' $sw.Elapsed.TotalSeconds
    Write-Host "PASS: $Name" -ForegroundColor Green
  } catch {
    $sw.Stop(); $script:Status='FAIL'; $script:Failure=$_.Exception.Message
    Add-Step $Name 'FAIL' $sw.Elapsed.TotalSeconds $_.Exception.Message
    Write-Host "FAIL: $Name - $($_.Exception.Message)" -ForegroundColor Red
    throw
  }
}
function Require-Command([string]$Name,[string]$Hint) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "Missing '$Name'. $Hint" }
}
function Ensure-GitBashPath {
  if (Get-Command bash -ErrorAction SilentlyContinue) { return }
  $candidates=@(
    "$env:ProgramFiles\Git\bin",
    "$env:ProgramFiles\Git\usr\bin",
    "${env:ProgramFiles(x86)}\Git\bin"
  ) | Where-Object { $_ -and (Test-Path (Join-Path $_ 'bash.exe')) }
  if ($candidates.Count -gt 0) {
    $env:Path="$($candidates[0]);$env:Path"
  }
}
function Resolve-AndroidHome {
  if ($env:ANDROID_HOME) { return $env:ANDROID_HOME }
  if ($env:ANDROID_SDK_ROOT) { return $env:ANDROID_SDK_ROOT }
  $default = Join-Path $env:LOCALAPPDATA 'Android\Sdk'
  if (Test-Path $default) { return $default }
  return $null
}
function Write-Evidence {
  $head=$null; try { $head=(& git rev-parse HEAD).Trim() } catch {}
  $apk='app\build\outputs\apk\debug\app-debug.apk'
  $apkHash=$null; $apkSize=$null
  if (Test-Path $apk) {
    $apkHash=(Get-FileHash $apk -Algorithm SHA256).Hash.ToLowerInvariant()
    $apkSize=(Get-Item $apk).Length
  }
  $obj=[ordered]@{
    schemaVersion=1
    generatedAt=(Get-Date).ToUniversalTime().ToString('o')
    source='SOS local zero-cost CI'
    mode=$Mode
    status=$script:Status
    failure=$script:Failure
    repositoryHead=$head
    apk=[ordered]@{ path=if(Test-Path $apk){$apk}else{$null}; sha256=$apkHash; bytes=$apkSize }
    steps=$script:Steps
    truthBoundary=[ordered]@{
      githubHostedUsed=$false
      githubHostedMinutesUsed=0
      physicalSimPassClaimed=$false
      physicalDevicePassClaimed=$false
      note='Local build/QA/emulator evidence does not replace real-device SIM testing.'
    }
  }
  $obj | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 $EvidencePath
  Write-Host "Evidence: $EvidencePath" -ForegroundColor Yellow
}

try {
  Invoke-Step 'Preflight' {
    Require-Command git 'Install Git for Windows.'
    Ensure-GitBashPath
    Require-Command bash 'Git Bash must be installed with Git for Windows.'
    Require-Command node 'Install Node.js 22+.'
    Require-Command python 'Install Python 3.'
    Require-Command java 'Install Java 17 JDK.'
    Require-Command gradle 'Install pinned Gradle 8.13 using tools/setup_gradle_8_13.ps1.'
    $inside=(& git rev-parse --is-inside-work-tree).Trim()
    if ($inside -ne 'true') { throw 'Run local CI from a Git checkout.' }
    $gradleText=(& gradle --version | Out-String)
    if ($gradleText -notmatch 'Gradle 8\.13') { throw 'Gradle 8.13 is required to match the canonical workflow.' }
    $javaText=((& java -version 2>&1) | Select-Object -First 1).ToString()
    if ($javaText -notmatch 'version "17(\.|\")') { throw "Java 17 is required; found: $javaText" }
    $androidHome=Resolve-AndroidHome
    if (-not $androidHome) { throw 'Android SDK not found. Run tools/setup_android_ci.ps1.' }
    $env:ANDROID_HOME=$androidHome; $env:ANDROID_SDK_ROOT=$androidHome
    $env:Path="$(Join-Path $androidHome 'platform-tools');$env:Path"
    $env:PYTHON_BIN='python'
  }

  if ($Mode -in @('all','build','qa','emulator')) {
    Invoke-Step 'Apply organization content' { & python tools/apply_org_config.py }
  }

  if ($Mode -in @('all','build','qa','emulator')) {
    Invoke-Step 'Build debug APK' { & gradle :app:assembleDebug --stacktrace }
    Invoke-Step 'Android 16 / 16KB Java-only boundary' {
      $apk='app\build\outputs\apk\debug\app-debug.apk'
      if (-not (Test-Path $apk)) { throw 'Debug APK was not produced.' }
      $gradle=Get-Content 'app\build.gradle' -Raw
      if ($gradle -notmatch 'compileSdk\s+36') { throw 'compileSdk 36 missing.' }
      if ($gradle -notmatch 'targetSdk\s+36') { throw 'targetSdk 36 missing.' }
      Add-Type -AssemblyName System.IO.Compression.FileSystem
      $zip=[IO.Compression.ZipFile]::OpenRead((Resolve-Path $apk))
      try {
        $native=@($zip.Entries | Where-Object { $_.FullName -match '(^|/)lib/.+\.so$' })
        if ($native.Count -gt 0) { throw 'Native .so library detected: explicit 16KB ELF alignment review is required.' }
      } finally { $zip.Dispose() }
    }
  }

  if ($Mode -in @('all','qa')) {
    Invoke-Step 'Release/privacy/PWA gates' { & bash tools/local_qa_gates.sh }
    Invoke-Step 'Android lint' { & gradle :app:lintDebug --stacktrace }
  }

  if ($Mode -in @('all','emulator')) {
    Invoke-Step 'Canonical Android emulator smoke' {
      & powershell -NoProfile -ExecutionPolicy Bypass -File tools/run_existing_emulator_smoke.ps1
    }
  }
} catch {
  if (-not $script:Failure) { $script:Failure=$_.Exception.Message }
  $script:Status='FAIL'
} finally {
  Write-Evidence
}

if ($script:Status -ne 'PASS') { exit 1 }
Write-Host "`nSOS LOCAL CI PASS ($Mode) — GitHub-hosted minutes used: 0" -ForegroundColor Green
exit 0
