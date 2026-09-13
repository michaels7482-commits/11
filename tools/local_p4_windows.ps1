param(
  [switch]$Worker,
  [string]$ExpectedRef,
  [string]$ExpectedSha,
  [string]$OutputRoot
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$CanonicalCandidateRef = 'candidate/sos-integrated-2026-09-12'

function Fail([string]$Message) { throw "SOS_LOCAL_P4_FAIL: $Message" }
function Require-Command([string]$Name,[string]$Hint) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { Fail "Missing '$Name'. $Hint" }
}
function Invoke-Git([string[]]$Args) {
  $output = & git @Args 2>&1
  if ($LASTEXITCODE -ne 0) { Fail "git $($Args -join ' ') failed: $($output -join ' ')" }
  return $output
}
function Get-LiveRc {
  # Source of truth must come from the freshly fetched canonical candidate, not from
  # potentially stale docs in the user's currently open checkout. This fetch never
  # checks out or moves the working tree.
  Invoke-Git @('fetch','--no-tags','origin',$CanonicalCandidateRef) | Out-Null
  $candidateSha = (& git rev-parse FETCH_HEAD 2>&1 | Out-String).Trim()
  if ($LASTEXITCODE -ne 0 -or $candidateSha -notmatch '^[0-9a-f]{40}$') {
    Fail 'Unable to resolve freshly fetched canonical candidate SHA.'
  }

  $files = @(
    'docs/EXECUTION_PRIORITY.md',
    'docs/SOS_RELEASE_TRUTH_HE.md'
  )
  $found = @()
  foreach ($path in $files) {
    $spec = "${candidateSha}:$path"
    $text = (& git show $spec 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($text)) {
      Fail "Unable to read live source-of-truth file from origin candidate: $path"
    }
    $m = [regex]::Match($text, 'build/sos-rc-[0-9-]+-([0-9a-f]{40})')
    if (-not $m.Success) { Fail "No full-SHA frozen RC found in live $path" }
    $found += [pscustomobject]@{ Ref=$m.Value; Sha=$m.Groups[1].Value }
  }
  if ($found[0].Ref -ne $found[1].Ref -or $found[0].Sha -ne $found[1].Sha) {
    Fail 'Live EXECUTION_PRIORITY and SOS_RELEASE_TRUTH disagree on the RC.'
  }
  return [pscustomobject]@{ Ref=$found[0].Ref; Sha=$found[0].Sha; CandidateSha=$candidateSha }
}
function Test-GitBash([string]$Bash) {
  if (-not $Bash -or -not (Test-Path $Bash)) { return $false }
  & $Bash -lc 'command -v cygpath >/dev/null 2>&1 && case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) exit 0 ;; *) exit 1 ;; esac' 2>$null
  return $LASTEXITCODE -eq 0
}
function Resolve-Bash {
  # Prefer Git for Windows explicitly. A generic PATH "bash" may be WSL and cannot
  # safely operate the Windows SDK/cygpath shim used by this runner.
  $candidates = New-Object System.Collections.Generic.List[string]
  foreach ($path in @(
    "$env:ProgramFiles\Git\bin\bash.exe",
    "$env:ProgramFiles\Git\usr\bin\bash.exe",
    "${env:ProgramFiles(x86)}\Git\bin\bash.exe"
  )) {
    if ($path) { $candidates.Add($path) }
  }
  $cmd = Get-Command bash -ErrorAction SilentlyContinue
  if ($cmd -and $cmd.Source) { $candidates.Add($cmd.Source) }
  foreach ($bash in ($candidates | Select-Object -Unique)) {
    if (Test-GitBash $bash) { return $bash }
  }
  Fail 'Git Bash with cygpath/MSYS was not found. WSL bash is not accepted for this Windows P4 path.'
}
function Test-Python3Command([string]$Command,[string[]]$PrefixArgs) {
  try {
    $output = & $Command @PrefixArgs -c 'import sys; print(sys.version_info.major)' 2>$null
    if ($LASTEXITCODE -ne 0) { return $false }
    $last = ($output | Select-Object -Last 1)
    return $null -ne $last -and $last.ToString().Trim() -eq '3'
  } catch {
    return $false
  }
}
function Resolve-PythonCommand {
  if ((Get-Command python -ErrorAction SilentlyContinue) -and (Test-Python3Command 'python' @())) { return 'python' }
  if ((Get-Command py -ErrorAction SilentlyContinue) -and (Test-Python3Command 'py' @('-3'))) { return 'py -3' }
  Fail 'An executable Python 3 interpreter was not found. Windows Store aliases and non-Python-3 commands are rejected.'
}
function Get-JavaMajor([string]$JavaExe) {
  try {
    $line = ((& $JavaExe -version 2>&1) | Select-Object -First 1).ToString()
    if ($line -match 'version\s+"(?<major>\d+)') { return [int]$Matches.major }
  } catch {}
  return -1
}
function Resolve-Java17Home {
  $homes = New-Object System.Collections.Generic.List[string]
  if ($env:JAVA_HOME) { $homes.Add($env:JAVA_HOME) }
  $javaCmd = Get-Command java -ErrorAction SilentlyContinue
  if ($javaCmd -and $javaCmd.Source) { $homes.Add((Split-Path (Split-Path $javaCmd.Source -Parent) -Parent)) }
  $fixed = @(
    "$env:ProgramFiles\Android\Android Studio\jbr",
    "$env:ProgramFiles\Eclipse Adoptium",
    "$env:ProgramFiles\Microsoft"
  )
  foreach ($root in $fixed) {
    if (-not $root -or -not (Test-Path $root)) { continue }
    if (Test-Path (Join-Path $root 'bin\java.exe')) { $homes.Add($root) }
    Get-ChildItem $root -Directory -ErrorAction SilentlyContinue | ForEach-Object { $homes.Add($_.FullName) }
  }
  $jdks = Join-Path $env:USERPROFILE '.jdks'
  if (Test-Path $jdks) { Get-ChildItem $jdks -Directory -ErrorAction SilentlyContinue | ForEach-Object { $homes.Add($_.FullName) } }
  foreach ($home in ($homes | Select-Object -Unique)) {
    $java = Join-Path $home 'bin\java.exe'
    if ((Test-Path $java) -and (Get-JavaMajor $java) -eq 17) { return $home }
  }
  Fail 'Java 17 was not found. Android Studio JBR is reused only when it is actually Java 17.'
}
function Resolve-AndroidSdk {
  $candidates = @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,(Join-Path $env:LOCALAPPDATA 'Android\Sdk')) | Where-Object { $_ }
  foreach ($sdk in ($candidates | Select-Object -Unique)) {
    $required = @(
      (Join-Path $sdk 'platforms\android-36\android.jar'),
      (Join-Path $sdk 'build-tools\36.0.0\aapt2.exe'),
      (Join-Path $sdk 'build-tools\36.0.0\apksigner.bat'),
      (Join-Path $sdk 'build-tools\36.0.0\zipalign.exe')
    )
    if (($required | Where-Object { -not (Test-Path $_) }).Count -eq 0) { return $sdk }
  }
  Fail 'Android Studio SDK is missing android-36 or complete Build Tools 36.0.0. No license is accepted automatically.'
}
function Ensure-Gradle813([string]$JavaHome) {
  $gradleBat = Join-Path $env:USERPROFILE 'tools\gradle-8.13\bin\gradle.bat'
  if (-not (Test-Path $gradleBat)) {
    $env:JAVA_HOME = $JavaHome
    $env:Path = "$(Join-Path $JavaHome 'bin');$env:Path"
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $RepoRoot 'tools\setup_gradle_8_13.ps1')
    if ($LASTEXITCODE -ne 0) { Fail 'Verified Gradle 8.13 bootstrap failed.' }
  }
  if (-not (Test-Path $gradleBat)) { Fail 'Gradle 8.13 was not found after bootstrap.' }
  return $gradleBat
}
function Write-Utf8NoBom([string]$Path,[string]$Text) {
  [IO.File]::WriteAllText($Path,($Text -replace "`r`n","`n"),$Utf8NoBom)
}
function To-Posix([string]$Bash,[string]$WindowsPath) {
  $out = & $Bash -lc 'cygpath -u "$1"' _ $WindowsPath 2>&1
  if ($LASTEXITCODE -ne 0) { Fail "cygpath failed for $WindowsPath" }
  return ($out | Select-Object -Last 1).Trim()
}
function Prepare-WindowsShimEnvironment([string]$Bash,[string]$Sdk,[string]$GradleBat,[string]$PythonCommand) {
  $shimRoot = Join-Path $env:TEMP ("sos-p4-shim-" + [guid]::NewGuid().ToString('N'))
  $shimSdk = Join-Path $shimRoot 'sdk'
  $shimTools = Join-Path $shimSdk 'build-tools\36.0.0'
  $shimBin = Join-Path $shimRoot 'bin'
  New-Item -ItemType Directory -Force -Path $shimTools,$shimBin,(Join-Path $shimSdk 'platforms') | Out-Null
  Copy-Item -Recurse -Force (Join-Path $Sdk 'build-tools\36.0.0\*') $shimTools
  Copy-Item -Recurse -Force (Join-Path $Sdk 'platforms\android-36') (Join-Path $shimSdk 'platforms\android-36')

  $aaptShim = @'
#!/usr/bin/env bash
exec "$(dirname "$0")/aapt2.exe" "$@"
'@
  $zipalignShim = @'
#!/usr/bin/env bash
exec "$(dirname "$0")/zipalign.exe" "$@"
'@
  $apksignerShim = @'
#!/usr/bin/env bash
exec java -jar "$(dirname "$0")/lib/apksigner.jar" "$@"
'@
  $aaptShim = $aaptShim -replace '\\"','"'
  $zipalignShim = $zipalignShim -replace '\\"','"'
  $apksignerShim = $apksignerShim -replace '\\"','"'
  Write-Utf8NoBom (Join-Path $shimTools 'aapt2') $aaptShim
  Write-Utf8NoBom (Join-Path $shimTools 'zipalign') $zipalignShim
  Write-Utf8NoBom (Join-Path $shimTools 'apksigner') $apksignerShim

  $pythonExec = if ($PythonCommand -eq 'python') { 'exec python "$@"' } else { 'exec py -3 "$@"' }
  $pythonExec = $pythonExec -replace '\\"','"'
  $pythonShim = @'
#!/usr/bin/env bash
if [ "${1:-}" = "tools/verify_android_candidate_artifacts.py" ]; then
  export ANDROID_HOME="$SOS_REAL_ANDROID_HOME"
  export ANDROID_SDK_ROOT="$SOS_REAL_ANDROID_HOME"
fi
__PYTHON_EXEC__
'@
  $pythonShim = ($pythonShim -replace '\\"','"').Replace('__PYTHON_EXEC__',$pythonExec)
  Write-Utf8NoBom (Join-Path $shimBin 'python3') $pythonShim

  $gradleShim = @'
#!/usr/bin/env bash
exec cmd.exe //d //s //c "set \"ANDROID_HOME=$SOS_WINDOWS_SHIM_SDK\"&& set \"ANDROID_SDK_ROOT=$SOS_WINDOWS_SHIM_SDK\"&& \"$SOS_GRADLE_BAT\" $*"
'@
  Write-Utf8NoBom (Join-Path $shimBin 'gradle') $gradleShim

  foreach ($path in @((Join-Path $shimTools 'aapt2'),(Join-Path $shimTools 'zipalign'),(Join-Path $shimTools 'apksigner'),(Join-Path $shimBin 'python3'),(Join-Path $shimBin 'gradle'))) {
    $posix = To-Posix $Bash $path
    & $Bash -lc 'chmod +x "$1"' _ $posix | Out-Null
    if ($LASTEXITCODE -ne 0) { Fail "chmod failed for local shim: $path" }
  }

  $env:SOS_REAL_ANDROID_HOME = $Sdk
  $env:SOS_GRADLE_BAT = $GradleBat
  $env:SOS_WINDOWS_SHIM_SDK = $shimSdk
  $env:ANDROID_HOME = To-Posix $Bash $shimSdk
  $env:ANDROID_SDK_ROOT = $env:ANDROID_HOME
  $env:Path = "$shimBin;$env:Path"
  return $shimRoot
}
function Copy-EvidenceIfPresent([string]$Dist,[string]$Destination) {
  if (-not (Test-Path $Dist)) { return }
  Remove-Item -Recurse -Force $Destination -ErrorAction SilentlyContinue
  New-Item -ItemType Directory -Force -Path $Destination | Out-Null
  Copy-Item -Recurse -Force (Join-Path $Dist '*') $Destination
  Write-Host "LOCAL_P4_EVIDENCE=$Destination" -ForegroundColor Yellow
}

if (-not $Worker) {
  Set-Location $RepoRoot
  Require-Command git 'Git for Windows is required.'
  $rc = Get-LiveRc
  Write-Host "SOS local P4 truth: $CanonicalCandidateRef @ $($rc.CandidateSha)" -ForegroundColor DarkCyan
  Write-Host "SOS local P4 target: $($rc.Ref) @ $($rc.Sha)" -ForegroundColor Cyan
  Invoke-Git @('fetch','--no-tags','origin',$rc.Ref) | Out-Null
  $remote = (& git ls-remote --heads origin "refs/heads/$($rc.Ref)" 2>&1 | Out-String).Trim()
  if ($LASTEXITCODE -ne 0 -or -not $remote) { Fail 'Unable to verify frozen RC from origin.' }
  $remoteSha = ($remote -split '\s+')[0]
  if ($remoteSha -ne $rc.Sha) { Fail "Remote RC mismatch: expected $($rc.Sha), got $remoteSha" }

  $worktree = Join-Path $env:TEMP ("sos-p4-" + $rc.Sha.Substring(0,12))
  if (Test-Path $worktree) {
    & git worktree remove --force $worktree 2>$null
    Remove-Item -Recurse -Force $worktree -ErrorAction SilentlyContinue
  }
  Invoke-Git @('worktree','add','--detach',$worktree,$rc.Sha) | Out-Null
  $out = if ($OutputRoot) { $OutputRoot } else { Join-Path $env:USERPROFILE ("LO_MEHAKIM_SOS_OUTPUT\" + $rc.Sha) }
  try {
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $worktree 'tools\local_p4_windows.ps1') -Worker -ExpectedRef $rc.Ref -ExpectedSha $rc.Sha -OutputRoot $out
    if ($LASTEXITCODE -ne 0) { Fail "Local P4 worker exited $LASTEXITCODE; failure evidence, when produced, is preserved at $out" }
    Write-Host "SOS LOCAL P4 PASS — evidence copied to $out" -ForegroundColor Green
  } finally {
    & git worktree remove --force $worktree 2>$null
  }
  exit 0
}

Set-Location $RepoRoot
if ($ExpectedRef -notmatch '^build/sos-rc-[0-9-]+-[0-9a-f]{40}$') { Fail 'Worker ExpectedRef is not a full-SHA frozen RC.' }
if ($ExpectedSha -notmatch '^[0-9a-f]{40}$' -or -not $ExpectedRef.EndsWith($ExpectedSha)) { Fail 'Worker ExpectedSha does not bind to ExpectedRef.' }
$head = (& git rev-parse HEAD).Trim()
if ($head -ne $ExpectedSha) { Fail "Worker HEAD mismatch: $head != $ExpectedSha" }
foreach ($name in @('RELEASE_STORE_FILE','RELEASE_STORE_PASSWORD','RELEASE_KEY_ALIAS','RELEASE_KEY_PASSWORD')) {
  if (Test-Path "Env:$name") { Fail "Release signing variable must be absent in candidate build: $name" }
}

$bash = Resolve-Bash
$pythonCommand = Resolve-PythonCommand
$javaHome = Resolve-Java17Home
$env:JAVA_HOME = $javaHome
$env:Path = "$(Join-Path $javaHome 'bin');$env:Path"
$sdk = Resolve-AndroidSdk
$gradleBat = Ensure-Gradle813 $javaHome
$shimRoot = $null
$dist = Join-Path $RepoRoot 'dist\ci'
if (-not $OutputRoot) { $OutputRoot = Join-Path $env:USERPROFILE ("LO_MEHAKIM_SOS_OUTPUT\" + $ExpectedSha) }
try {
  $shimRoot = Prepare-WindowsShimEnvironment $bash $sdk $gradleBat $pythonCommand
  $env:SOS_VERIFY_REPRODUCIBLE = '1'
  $env:SOS_REQUIRE_FROZEN_RC = '1'
  $env:SOS_EXPECTED_SOURCE_SHA = $ExpectedSha
  $env:SOS_EXPECTED_SOURCE_REF = $ExpectedRef

  Write-Host "Using Android Studio SDK: $sdk" -ForegroundColor Cyan
  Write-Host "Using Java 17: $javaHome" -ForegroundColor Cyan
  Write-Host 'Delegating to canonical build entrypoint...' -ForegroundColor Cyan
  & $bash 'ci/android_candidate_build.sh'
  if ($LASTEXITCODE -ne 0) { Fail "Canonical build exited $LASTEXITCODE" }

  $status = Join-Path $dist 'status.txt'
  $source = Join-Path $dist 'SOURCE_COMMIT.txt'
  $repro = Join-Path $dist 'REPRODUCIBILITY.txt'
  $verify = Join-Path $dist 'ARTIFACT_VERIFICATION.json'
  $log = Join-Path $dist 'build.log'
  foreach ($path in @($status,$source,$repro,$verify,$log)) {
    if (-not (Test-Path $path) -or (Get-Item $path).Length -le 0) { Fail "Required evidence missing/empty: $path" }
  }
  if (-not (Select-String -Path $status -SimpleMatch 'result=PASS' -Quiet)) { Fail 'status.txt is not PASS.' }
  if ((Get-Content $source -Raw).Trim() -ne $ExpectedSha) { Fail 'SOURCE_COMMIT mismatch.' }
  if (-not (Select-String -Path $repro -SimpleMatch 'REPRODUCIBILITY_PASS=1' -Quiet)) { Fail 'Reproducibility evidence missing.' }
  $artifact = Get-Content $verify -Raw | ConvertFrom-Json
  if ($artifact.result -ne 'PASS' -or $artifact.schemaVersion -ne 3 -or $artifact.buildToolsVersion -ne '36.0.0' -or $artifact.zipalign16k -ne 'PASS' -or $artifact.aabSignatureState -ne 'UNSIGNED_VERIFIED') {
    Fail 'ARTIFACT_VERIFICATION contract mismatch.'
  }
  Copy-EvidenceIfPresent $dist $OutputRoot
  Write-Host "LOCAL_P4_OUTPUT=$OutputRoot" -ForegroundColor Yellow
} finally {
  Copy-EvidenceIfPresent $dist $OutputRoot
  if ($shimRoot -and (Test-Path $shimRoot)) { Remove-Item -Recurse -Force $shimRoot -ErrorAction SilentlyContinue }
}
