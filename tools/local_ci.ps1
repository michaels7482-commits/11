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
$ArtifactEvidenceDir = Join-Path $EvidenceDir "artifacts-$Stamp"
New-Item -ItemType Directory -Force -Path $ArtifactEvidenceDir | Out-Null
$script:Steps = @()
$script:Status = 'PASS'
$script:Failure = $null
$script:ArtifactContractPassed = $false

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
function Ensure-Gradle813 {
  $needsBootstrap=$true
  if (Get-Command gradle -ErrorAction SilentlyContinue) {
    $text=(& gradle --version | Out-String)
    if ($LASTEXITCODE -eq 0 -and $text -match 'Gradle 8\.13') { $needsBootstrap=$false }
  }
  if ($needsBootstrap) {
    Write-Host 'Gradle 8.13 not available; running verified repository bootstrap.' -ForegroundColor Yellow
    . (Join-Path $RepoRoot 'tools\setup_gradle_8_13.ps1')
  }
  Require-Command gradle 'Verified Gradle bootstrap failed.'
  $gradleText=(& gradle --version | Out-String)
  if ($LASTEXITCODE -ne 0 -or $gradleText -notmatch 'Gradle 8\.13') {
    throw 'Gradle 8.13 is required to match the canonical workflow.'
  }
}
function Resolve-AndroidHome {
  if ($env:ANDROID_HOME) { return $env:ANDROID_HOME }
  if ($env:ANDROID_SDK_ROOT) { return $env:ANDROID_SDK_ROOT }
  $default = Join-Path $env:LOCALAPPDATA 'Android\Sdk'
  if (Test-Path $default) { return $default }
  return $null
}
function Read-ArtifactVerification {
  $path = Join-Path $ArtifactEvidenceDir 'ARTIFACT_VERIFICATION.json'
  if (-not (Test-Path $path)) { return $null }
  try { return Get-Content $path -Raw | ConvertFrom-Json } catch { return $null }
}
function Write-Evidence {
  $head=$null; try { $head=(& git rev-parse HEAD).Trim() } catch {}
  $artifact=Read-ArtifactVerification
  $obj=[ordered]@{
    schemaVersion=2
    generatedAt=(Get-Date).ToUniversalTime().ToString('o')
    source='SOS local zero-cost CI'
    mode=$Mode
    status=$script:Status
    failure=$script:Failure
    repositoryHead=$head
    artifactContractPassed=$script:ArtifactContractPassed
    artifacts=if($artifact){$artifact}else{$null}
    steps=$script:Steps
    truthBoundary=[ordered]@{
      githubHostedUsed=$false
      githubHostedMinutesUsed=0
      physicalSimPassClaimed=$false
      physicalDevicePassClaimed=$false
      playUploadReady=$false
      note='Local build/QA/emulator evidence does not replace real-device SIM testing or the protected signed-release path.'
    }
  }
  $obj | ConvertTo-Json -Depth 12 | Set-Content -Encoding UTF8 $EvidencePath
  Write-Host "Evidence: $EvidencePath" -ForegroundColor Yellow
}

try {
  Invoke-Step 'Toolchain preflight' {
    Require-Command git 'Install Git for Windows.'
    Ensure-GitBashPath
    Require-Command bash 'Git Bash must be installed with Git for Windows.'
    Require-Command python 'Install Python 3.'
    Require-Command java 'Install Java 17 JDK.'
    Ensure-Gradle813
    $inside=(& git rev-parse --is-inside-work-tree).Trim()
    if ($inside -ne 'true') { throw 'Run local CI from a Git checkout.' }
    $javaText=((& java -version 2>&1) | Select-Object -First 1).ToString()
    if ($javaText -notmatch 'version "17(\.|\")') { throw "Java 17 is required; found: $javaText" }
    $androidHome=Resolve-AndroidHome
    if (-not $androidHome) { throw 'Android SDK not found. Run tools/setup_android_ci.ps1 after explicit Android SDK license acceptance.' }
    $env:ANDROID_HOME=$androidHome; $env:ANDROID_SDK_ROOT=$androidHome
    $env:Path="$(Join-Path $androidHome 'platform-tools');$env:Path"
    $env:PYTHON_BIN='python'
  }

  Invoke-Step 'Exact provider/source checkout' {
    & bash ci/assert_provider_checkout.sh
  }

  Invoke-Step 'Canonical static product/release preflight' {
    & python tools/preflight_all.py
  }

  if ($Mode -in @('all','build','qa','emulator')) {
    Invoke-Step 'Build debug APK + structural release AAB' {
      & gradle :app:assembleDebug :app:bundleRelease --stacktrace
    }

    Invoke-Step 'Shared APK/AAB artifact contract' {
      & python tools/verify_android_candidate_artifacts.py `
        --apk 'app\build\outputs\apk\debug\app-debug.apk' `
        --aab 'app\build\outputs\bundle\release\app-release.aab' `
        --evidence-dir $ArtifactEvidenceDir
      if ($LASTEXITCODE -eq 0) { $script:ArtifactContractPassed=$true }
    }

    Invoke-Step 'Android lint debug + release' {
      & gradle :app:lintDebug :app:lintRelease --stacktrace
    }
  }

  if ($Mode -in @('all','qa')) {
    Invoke-Step 'Canonical PWA/runtime-adjacent QA' { & bash tools/local_qa_gates.sh }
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
if ($Mode -in @('all','build','qa','emulator') -and -not $script:ArtifactContractPassed) {
  Write-Error 'SOS LOCAL CI FAIL: artifact contract did not pass.'
  exit 1
}
Write-Host "`nSOS LOCAL CI PASS ($Mode) — canonical preflight + shared artifact contract; GitHub-hosted minutes used: 0" -ForegroundColor Green
exit 0
