param(
  [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path,
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT"
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Fail([string]$Message) { throw "SOS_LOCAL_P4_REMOTE_VERIFY_FAIL: $Message" }
function Git([string[]]$Args) {
  $out = & git @Args 2>&1
  if ($LASTEXITCODE -ne 0) { Fail "git $($Args -join ' ') failed: $($out -join ' ')" }
  return $out
}
function Write-Utf8NoBom([string]$Path,[string]$Text) {
  [IO.File]::WriteAllText($Path,($Text -replace "`r`n","`n"),$Utf8NoBom)
}
function Resolve-GitBash {
  $candidates = @(
    "$env:ProgramFiles\Git\bin\bash.exe",
    "$env:ProgramFiles\Git\usr\bin\bash.exe",
    "${env:ProgramFiles(x86)}\Git\bin\bash.exe"
  ) | Where-Object { $_ -and (Test-Path $_) }
  $cmd = Get-Command bash -ErrorAction SilentlyContinue
  if ($cmd -and $cmd.Source) { $candidates += $cmd.Source }
  foreach ($bash in ($candidates | Select-Object -Unique)) {
    & $bash -lc 'command -v cygpath >/dev/null 2>&1 && case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) exit 0 ;; *) exit 1 ;; esac' 2>$null
    if ($LASTEXITCODE -eq 0) { return $bash }
  }
  Fail 'Git-for-Windows Bash with cygpath was not found.'
}
function To-Posix([string]$Bash,[string]$Path) {
  $out = & $Bash -lc 'cygpath -u "$1"' _ $Path 2>&1
  if ($LASTEXITCODE -ne 0) { Fail "cygpath failed for $Path" }
  return ($out | Select-Object -Last 1).Trim()
}
function Resolve-PythonShim([string]$Bash) {
  $mode = $null
  try {
    $x = & python -c 'import sys; print(sys.version_info.major)' 2>$null
    if ($LASTEXITCODE -eq 0 -and (($x | Select-Object -Last 1).ToString().Trim() -eq '3')) { $mode='python' }
  } catch {}
  if (-not $mode) {
    try {
      $x = & py -3 -c 'import sys; print(sys.version_info.major)' 2>$null
      if ($LASTEXITCODE -eq 0 -and (($x | Select-Object -Last 1).ToString().Trim() -eq '3')) { $mode='py' }
    } catch {}
  }
  if (-not $mode) { Fail 'Python 3 is required for independent artifact verification.' }
  $root = Join-Path $env:TEMP ("sos-p4-verify-python-" + [guid]::NewGuid().ToString('N'))
  New-Item -ItemType Directory -Force -Path $root | Out-Null
  if ($mode -eq 'python') {
    $body = @'
#!/usr/bin/env bash
exec python "$@"
'@
  } else {
    $body = @'
#!/usr/bin/env bash
exec py -3 "$@"
'@
  }
  Write-Utf8NoBom (Join-Path $root 'python3') ($body + "`n")
  $posix = To-Posix $Bash (Join-Path $root 'python3')
  & $Bash -lc 'chmod +x "$1"' _ $posix | Out-Null
  if ($LASTEXITCODE -ne 0) { Fail 'Unable to prepare Python 3 verifier shim.' }
  return $root
}

Set-Location $RepoRoot
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Fail 'Git is unavailable.' }
$statePath = Join-Path $RepoRoot 'docs\SOS_RC_STATE.json'
if (-not (Test-Path $statePath)) { Fail 'SOS_RC_STATE.json missing.' }
$state = Get-Content $statePath -Raw | ConvertFrom-Json
if ($state.schemaVersion -ne 3 -or $state.status -ne 'FROZEN_ACCEPTED_P4_OPEN' -or $state.promotionAllowed -ne $false) {
  Fail "RC state is not frozen/P4-open: $($state.status)"
}
$rc = $state.currentRc
if (-not $rc) { Fail 'currentRc missing from state.' }
$ref = [string]$rc.ref
$sha = [string]$rc.sha
$tree = [string]$rc.tree
if ($ref -notmatch '^build/sos-rc-[0-9-]+-[0-9a-f]{40}$' -or $sha -notmatch '^[0-9a-f]{40}$' -or $tree -notmatch '^[0-9a-f]{40}$' -or -not $ref.EndsWith($sha)) {
  Fail 'currentRc ref/SHA/tree binding is invalid.'
}

$out = Join-Path $OutputRoot $sha
if (-not (Test-Path $out)) { Fail "local P4 output missing: $out" }
$required = @(
  'SOURCE_COMMIT.txt','status.txt','REPRODUCIBILITY.txt','ARTIFACT_VERIFICATION.json',
  'APK_BADGING.txt','APK_SIGNATURE.txt','ARTIFACT_METADATA.txt','NATIVE_LIBS_16KB_GATE.txt',
  'ZIPALIGN_16KB.txt','SHA256SUMS.txt','build.log'
)
foreach ($name in $required) {
  $p = Join-Path $out $name
  if (-not (Test-Path $p) -or (Get-Item $p).Length -le 0) { Fail "required local evidence missing/empty: $name" }
}
if ((Get-Content (Join-Path $out 'SOURCE_COMMIT.txt') -Raw).Trim() -ne $sha) { Fail 'local SOURCE_COMMIT mismatch.' }
if (-not (Select-String -Path (Join-Path $out 'status.txt') -SimpleMatch 'result=PASS' -Quiet)) { Fail 'local status is not PASS.' }
if (-not (Select-String -Path (Join-Path $out 'status.txt') -SimpleMatch 'reproducibility_requested=1' -Quiet)) { Fail 'local build was not reproducibility mode.' }
if (-not (Select-String -Path (Join-Path $out 'REPRODUCIBILITY.txt') -SimpleMatch 'REPRODUCIBILITY_PASS=1' -Quiet)) { Fail 'local reproducibility is not PASS.' }
$verify = Get-Content (Join-Path $out 'ARTIFACT_VERIFICATION.json') -Raw | ConvertFrom-Json
if ($verify.result -ne 'PASS' -or $verify.schemaVersion -ne 3 -or $verify.buildToolsVersion -ne '36.0.0' -or $verify.zipalign16k -ne 'PASS' -or $verify.aabSignatureState -ne 'UNSIGNED_VERIFIED' -or $verify.playUploadReady -ne $false) {
  Fail 'local ARTIFACT_VERIFICATION contract mismatch.'
}
$short = $sha.Substring(0,12)
$apk = Join-Path $out "LO_MEHAKIM_SOS_TEST_$short.apk"
$aab = Join-Path $out "LO_MEHAKIM_SOS_UNSIGNED_TEST_$short.aab"
if (-not (Test-Path $apk) -or (Get-Item $apk).Length -le 0) { Fail 'canonical APK missing.' }
if (-not (Test-Path $aab) -or (Get-Item $aab).Length -le 0) { Fail 'canonical AAB missing.' }
$apkHash = (Get-FileHash $apk -Algorithm SHA256).Hash.ToLowerInvariant()
$aabHash = (Get-FileHash $aab -Algorithm SHA256).Hash.ToLowerInvariant()
if ($verify.apk.sha256 -ne $apkHash -or $verify.aab.sha256 -ne $aabHash) { Fail 'local artifact bytes do not match verification JSON.' }

Git @('fetch','--no-tags','origin',$ref) | Out-Null
$fetched = (& git rev-parse FETCH_HEAD).Trim()
if ($fetched -ne $sha) { Fail "fetched RC mismatch: $fetched" }
$remote = (& git ls-remote --heads origin "refs/heads/$ref" 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or -not $remote) { Fail 'remote RC branch cannot be verified.' }
if (($remote -split '\s+')[0] -ne $sha) { Fail 'remote RC SHA changed.' }
$actualTree = (& git rev-parse "$sha^{tree}").Trim()
if ($actualTree -ne $tree) { Fail 'RC root tree mismatch.' }

$artifactBranch = "artifacts/sos-local-p4-$sha"
$existing = (& git ls-remote --heads origin "refs/heads/$artifactBranch" 2>$null | Out-String).Trim()
if (-not $existing) {
  $publishWt = Join-Path $env:TEMP ("sos-local-p4-artifacts-" + $short)
  if (Test-Path $publishWt) {
    & git worktree remove --force $publishWt 2>$null
    Remove-Item -Recurse -Force $publishWt -ErrorAction SilentlyContinue
  }
  try {
    Git @('worktree','add','--detach',$publishWt,$sha) | Out-Null
    $localBranch = "local-p4-artifacts-$short-$PID"
    & git -C $publishWt switch --orphan $localBranch | Out-Null
    if ($LASTEXITCODE -ne 0) { Fail 'unable to create isolated artifact branch.' }
    & git -C $publishWt rm -rf . 2>$null | Out-Null
    & git -C $publishWt clean -fdx 2>$null | Out-Null

    Copy-Item -Force $apk (Join-Path $publishWt 'SOS_CURRENT_TEST.apk')
    Copy-Item -Force $aab (Join-Path $publishWt 'SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab')
    Copy-Item -Force (Join-Path $out 'SOURCE_COMMIT.txt') (Join-Path $publishWt 'SOURCE_COMMIT.txt')
    Copy-Item -Force (Join-Path $out 'status.txt') (Join-Path $publishWt 'BUILD_STATUS.txt')
    foreach ($name in @('ARTIFACT_VERIFICATION.json','APK_BADGING.txt','APK_SIGNATURE.txt','ARTIFACT_METADATA.txt','NATIVE_LIBS_16KB_GATE.txt','ZIPALIGN_16KB.txt','REPRODUCIBILITY.txt')) {
      Copy-Item -Force (Join-Path $out $name) (Join-Path $publishWt $name)
    }
    Copy-Item -Force (Join-Path $out 'build.log') (Join-Path $publishWt 'BUILD_LOG.txt')
    Write-Utf8NoBom (Join-Path $publishWt 'SHA256SUMS.txt') ("$apkHash  SOS_CURRENT_TEST.apk`n$aabHash  SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab`n")
    Write-Utf8NoBom (Join-Path $publishWt 'ARTIFACT_MANIFEST.txt') (@"
artifact_branch=$artifactBranch
source_ref=$ref
source_sha=$sha
root_tree=$tree
provider=LOCAL_WINDOWS
apk=SOS_CURRENT_TEST.apk
aab=SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab
build_log=BUILD_LOG.txt
kind=candidate-test-evidence
artifact_verification_schema=3
build_tools_version=36.0.0
zipalign_16kb=PASS
aab_signature_state=UNSIGNED_VERIFIED
reproducibility=PASS
play_upload_ready=0
immutable_per_sha=1
canonical_outputs=1
no_rebuild_substitution=1
"@)
    Write-Utf8NoBom (Join-Path $publishWt 'BUILD_README.txt') (@"
SOS Android P4 artifact evidence
provider=LOCAL_WINDOWS
source_ref=$ref
source_sha=$sha
root_tree=$tree
reproducibility=PASS
independent_remote_retrieval=REQUIRED_NEXT
"@)
    & git -C $publishWt add -A
    & git -C $publishWt -c user.name='SOS Local P4 Artifacts' -c user.email='sos-local-p4@users.noreply.github.com' commit -m "artifacts: local P4 $sha" | Out-Null
    if ($LASTEXITCODE -ne 0) { Fail 'artifact evidence commit failed.' }
    & git -C $publishWt push origin "HEAD:refs/heads/$artifactBranch"
    if ($LASTEXITCODE -ne 0) {
      $race = (& git ls-remote --heads origin "refs/heads/$artifactBranch" 2>$null | Out-String).Trim()
      if (-not $race) { Fail 'immutable artifact publication failed.' }
    }
  } finally {
    & git worktree remove --force $publishWt 2>$null
    Remove-Item -Recurse -Force $publishWt -ErrorAction SilentlyContinue
  }
}

# Bind the remote branch back to the exact local bytes before the fresh verifier runs.
$remoteTracking = "refs/remotes/origin/sos-local-p4-$short"
& git fetch --force --no-tags origin "refs/heads/$artifactBranch`:$remoteTracking" | Out-Null
if ($LASTEXITCODE -ne 0) { Fail 'unable to fetch immutable artifact branch for byte binding.' }
$remoteVerifyText = (& git show "$remoteTracking`:ARTIFACT_VERIFICATION.json" 2>&1 | Out-String)
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($remoteVerifyText)) { Fail 'remote artifact verification JSON missing.' }
$remoteVerify = $remoteVerifyText | ConvertFrom-Json
if ($remoteVerify.apk.sha256 -ne $apkHash -or $remoteVerify.aab.sha256 -ne $aabHash) {
  Fail 'remote artifact branch hashes do not match the exact local build bytes.'
}

$bash = Resolve-GitBash
$pythonShim = Resolve-PythonShim $bash
$verifyWt = Join-Path $env:TEMP ("sos-p4-remote-verify-" + $short)
if (Test-Path $verifyWt) {
  & git worktree remove --force $verifyWt 2>$null
  Remove-Item -Recurse -Force $verifyWt -ErrorAction SilentlyContinue
}
$receipt = Join-Path $out 'P4_INDEPENDENT_RECEIPT.json'
try {
  Git @('worktree','add','--detach',$verifyWt,$sha) | Out-Null
  $posixWt = To-Posix $bash $verifyWt
  $posixReceipt = To-Posix $bash $receipt
  $posixShim = To-Posix $bash $pythonShim
  $env:SOS_EXPECTED_SOURCE_SHA = $sha
  $env:SOS_EXPECTED_ROOT_TREE = $tree
  $env:SOS_EXPECTED_SOURCE_REF = $ref
  & $bash -lc 'export PATH="$1:$PATH"; cd "$2"; bash ci/verify_remote_p4_artifact_branch.sh "$3" "$4"' _ $posixShim $posixWt $artifactBranch $posixReceipt
  if ($LASTEXITCODE -ne 0) { Fail 'fresh remote artifact retrieval/verifier failed.' }
} finally {
  & git worktree remove --force $verifyWt 2>$null
  Remove-Item -Recurse -Force $verifyWt -ErrorAction SilentlyContinue
  Remove-Item -Recurse -Force $pythonShim -ErrorAction SilentlyContinue
}

if (-not (Test-Path $receipt) -or (Get-Item $receipt).Length -le 0) { Fail 'independent verifier receipt missing.' }
$r = Get-Content $receipt -Raw | ConvertFrom-Json
if ($r.promotionEligible -ne $true -or $r.independentRetrievalVerified -ne $true) { Fail 'independent verifier did not grant promotion eligibility.' }

$evidenceBranch = "evidence/sos-p4-independent-$sha"
$existingEvidence = (& git ls-remote --heads origin "refs/heads/$evidenceBranch" 2>$null | Out-String).Trim()
if (-not $existingEvidence) {
  $receiptWt = Join-Path $env:TEMP ("sos-p4-independent-receipt-" + $short)
  if (Test-Path $receiptWt) {
    & git worktree remove --force $receiptWt 2>$null
    Remove-Item -Recurse -Force $receiptWt -ErrorAction SilentlyContinue
  }
  try {
    Git @('worktree','add','--detach',$receiptWt,$sha) | Out-Null
    & git -C $receiptWt switch -c $evidenceBranch | Out-Null
    if ($LASTEXITCODE -ne 0) { Fail 'unable to create independent evidence branch.' }
    $dest = Join-Path $receiptWt "evidence\p4\$sha"
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    Copy-Item -Force $receipt (Join-Path $dest 'P4_INDEPENDENT_RECEIPT.json')
    Write-Utf8NoBom (Join-Path $dest 'P4_CLOSURE.txt') (@"
result=PASS
source_ref=$ref
source_sha=$sha
root_tree=$tree
artifact_branch=$artifactBranch
apk_sha256=$apkHash
aab_sha256=$aabHash
reproducibility=PASS
independent_retrieval=PASS
no_rebuild_substitution=PASS
"@)
    & git -C $receiptWt add "evidence/p4/$sha"
    & git -C $receiptWt -c user.name='SOS P4 Independent Verifier' -c user.email='sos-p4-verifier@users.noreply.github.com' commit -m "evidence: independent P4 PASS $sha" | Out-Null
    if ($LASTEXITCODE -ne 0) { Fail 'independent receipt commit failed.' }
    & git -C $receiptWt push origin "HEAD:refs/heads/$evidenceBranch"
    if ($LASTEXITCODE -ne 0) { Fail 'independent receipt publication failed.' }
  } finally {
    & git worktree remove --force $receiptWt 2>$null
    Remove-Item -Recurse -Force $receiptWt -ErrorAction SilentlyContinue
  }
}

Write-Host 'SOS_P4_INDEPENDENT_PASS=1' -ForegroundColor Green
Write-Host "SOURCE_SHA=$sha" -ForegroundColor Green
Write-Host "ARTIFACT_BRANCH=$artifactBranch" -ForegroundColor Green
Write-Host "EVIDENCE_BRANCH=$evidenceBranch" -ForegroundColor Green
Write-Host "APK_SHA256=$apkHash" -ForegroundColor Green
Write-Host "AAB_SHA256=$aabHash" -ForegroundColor Green
exit 0
