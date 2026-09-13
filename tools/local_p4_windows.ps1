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
  $files = @(
    (Join-Path $RepoRoot 'docs\EXECUTION_PRIORITY.md'),
    (Join-Path $RepoRoot 'docs\SOS_RELEASE_TRUTH_HE.md')
  )
  $found = @()
  foreach ($path in $files) {
    if (-not (Test-Path $path)) { Fail "Source-of-truth file missing: $path" }
    $text = Get-Content $path -Raw
    $m = [regex]::Match($text, 'build/sos-rc-[0-9-]+-([0-9a-f]{40})')
    if (-not $m.Success) { Fail "No full-SHA frozen RC found in $path" }
    $found += [pscustomobject]@{ Ref=$m.Value; Sha=$m.Groups[1].Value }
  }
  if ($found[0].Ref -ne $found[1].Ref -or $found[0].Sha -ne $found[1].Sha) {
    Fail 'EXECUTION_PRIORITY and SOS_RELEASE_TRUTH disagree on the live RC.'
  }
  return $found[0]
}
function Resolve-Bash {
  $cmd = Get-Command bash -ErrorAction SilentlyContinue
  if ($cmd) { return $cmd.Source }
  $candidates = @(
    "$env:ProgramFiles\Git\bin\bash.exe",
    "$env:ProgramFiles\Git\usr\bin\bash.exe",
    "${env:ProgramFiles(x86)}\Git\bin\bash.exe"
  ) | Where-Object { $_ -and (Test-Path $_) }
  if (-not $candidates) { Fail 'Git Bash was not found. Git for Windows is required.' }
  return $candidates[0]
}
function Resolve-PythonCommand {
  if (Get-Command python -ErrorAction SilentlyContinue) { return 'python' }
  if (Get-Command py -ErrorAction SilentlyContinue) { return 'py -3' }
  Fail 'Python 3 was not found on Windows PATH.'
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
  if ($javaCmd -and $javaCmd.Source) {
    $homes.Add((Split-Path (Split-Path $javaCmd.Source -Parent) -Parent))
  }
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
  $out = & $Bash -lc "cygpath -u '$($WindowsPath -replace "'","'\"'\"'")'" 2>&1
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

  Write-Utf8NoBom (Join-Path $shimTools 'aapt2') "#!/usr/bin/env bash`nexec \"\$(dirname \"\$0\")/aapt2.exe\" \"\$@\"`n"
  Write-Utf8NoBom (Join-Path $shimTools 'zipalign') "#!/usr/bin/env bash`nexec \"\$(dirname \"\$0\")/zipalign.exe\" \"\$@\"`n"
  Write-Utf8NoBom (Join-Path $shimTools 'apksigner') "#!/usr/bin/env bash`nexec java -jar \"\$(dirname \"\$0\")/lib/apksigner.jar\" \"\$@\"`n"

  $pythonExec = if ($PythonCommand -eq 'python') { 'exec python "$@"' } else { 'exec py -3 "$@"' }
  $pythonShim = @"
#!/usr/bin/env bash
if [ "`${1:-}" = "tools/verify_android_candidate_artifacts.py" ]; then
  export ANDROID_HOME="`$SOS_REAL_ANDROID_HOME"
  export ANDROID_SDK_ROOT="`$SOS_REAL_ANDROID_HOME"
fi
$pythonExec
"@
  Write-Utf8NoBom (Join-Path $shimBin 'python3') $pythonShim
  $gradleShim = @"
#!/usr/bin/env bash
exec cmd.exe //d //s //c "\"`$SOS_GRADLE_BAT\" `$*"
"@
  Write-Utf8NoBom (Join-Path $shimBin 'gradle') $gradleShim

  foreach ($path in @((Join-Path $shimTools 'aapt2'),(Join-Path $shimTools 'zipalign'),(Join-Path $shimTools 'apksigner'),(Join-Path $shimBin 'python3'),(Join-Path $shimBin 'gradle'))) {
    $posix = To-Posix $Bash $path
    & $Bash -lc "chmod +x '$posix'" | Out-Null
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

if (-not $Worker) {
  Set-Location $RepoRoot
  Require-Command git 'Git for Windows is required.'
  $rc = Get-LiveRc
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
    if ($LASTEXITCODE -ne 0) { Fail "Local P4 worker exited $LASTEXITCODE" }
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

  $dist = Join-Path $RepoRoot 'dist\ci'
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

  if (-not $OutputRoot) { $OutputRoot = Join-Path $env:USERPROFILE ("LO_MEHAKIM_SOS_OUTPUT\" + $ExpectedSha) }
  Remove-Item -Recurse -Force $OutputRoot -ErrorAction SilentlyContinue
  New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null
  Copy-Item -Recurse -Force (Join-Path $dist '*') $OutputRoot
  Write-Host "LOCAL_P4_OUTPUT=$OutputRoot" -ForegroundColor Yellow
} finally {
  if ($shimRoot -and (Test-Path $shimRoot)) { Remove-Item -Recurse -Force $shimRoot -ErrorAction SilentlyContinue }
}
