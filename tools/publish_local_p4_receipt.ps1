param(
  [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path,
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT"
)

$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'

function Write-Utf8NoBom([string]$Path,[string]$Text) {
  [IO.File]::WriteAllText($Path,$Text,[Text.UTF8Encoding]::new($false))
}

function Find-PassEvidenceDir {
  if (-not (Test-Path $OutputRoot)) { return $null }
  $dirs=Get-ChildItem $OutputRoot -Directory -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending
  foreach ($dir in $dirs) {
    $status=Join-Path $dir.FullName 'status.txt'
    $source=Join-Path $dir.FullName 'SOURCE_COMMIT.txt'
    $repro=Join-Path $dir.FullName 'REPRODUCIBILITY.txt'
    $verify=Join-Path $dir.FullName 'ARTIFACT_VERIFICATION.json'
    if (-not (Test-Path $status) -or -not (Test-Path $source) -or -not (Test-Path $repro) -or -not (Test-Path $verify)) { continue }
    if (-not (Select-String -Path $status -SimpleMatch 'result=PASS' -Quiet)) { continue }
    if (-not (Select-String -Path $repro -SimpleMatch 'REPRODUCIBILITY_PASS=1' -Quiet)) { continue }
    $sha=(Get-Content $source -Raw).Trim()
    if ($sha -notmatch '^[0-9a-f]{40}$') { continue }
    $artifact=Get-Content $verify -Raw | ConvertFrom-Json
    if ($artifact.result -ne 'PASS' -or $artifact.schemaVersion -ne 3) { continue }
    $apk=Get-ChildItem $dir.FullName -Filter '*.apk' -File -ErrorAction SilentlyContinue | Sort-Object Length -Descending | Select-Object -First 1
    $aab=Get-ChildItem $dir.FullName -Filter '*.aab' -File -ErrorAction SilentlyContinue | Sort-Object Length -Descending | Select-Object -First 1
    if ($apk -and $aab -and $apk.Length -gt 0 -and $aab.Length -gt 0) {
      return [pscustomobject]@{ Dir=$dir.FullName; Sha=$sha; Apk=$apk; Aab=$aab; Artifact=$artifact }
    }
  }
  return $null
}

Set-Location $RepoRoot
$evidence=Find-PassEvidenceDir
if (-not $evidence) { Write-Host 'LOCAL_P4_RECEIPT_SKIP: no complete P4 PASS evidence found.' -ForegroundColor Yellow; exit 0 }

$apkHash=(Get-FileHash $evidence.Apk.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
$aabHash=(Get-FileHash $evidence.Aab.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
$log=Join-Path $evidence.Dir 'build.log'
$logHash=if (Test-Path $log) { (Get-FileHash $log -Algorithm SHA256).Hash.ToLowerInvariant() } else { $null }
$branch="evidence/sos-local-p4-$($evidence.Sha)"
$receiptPath="evidence/local-p4/$($evidence.Sha)/LOCAL_P4_RECEIPT.json"

$receipt=[ordered]@{
  schemaVersion=1
  kind='SOS_LOCAL_P4_RECEIPT'
  result='PASS'
  sourceSha=$evidence.Sha
  generatedAtUtc=(Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
  reproducibilityPass=$true
  buildToolsVersion=$evidence.Artifact.buildToolsVersion
  zipalign16k=$evidence.Artifact.zipalign16k
  aabSignatureState=$evidence.Artifact.aabSignatureState
  playUploadReady=$evidence.Artifact.playUploadReady
  binaryAssetsPublished=$false
  apk=[ordered]@{ name=$evidence.Apk.Name; size=$evidence.Apk.Length; sha256=$apkHash }
  aab=[ordered]@{ name=$evidence.Aab.Name; size=$evidence.Aab.Length; sha256=$aabHash }
  buildLogSha256=$logHash
}
$receiptJson=$receipt | ConvertTo-Json -Depth 6

$existing=(& git ls-remote --heads origin "refs/heads/$branch" 2>$null | Out-String).Trim()
if ($LASTEXITCODE -ne 0) { Write-Host 'LOCAL_P4_RECEIPT_WARN: cannot query remote evidence branch; local P4 PASS remains valid.' -ForegroundColor Yellow; exit 0 }
if ($existing) {
  & git fetch --no-tags origin "refs/heads/$branch:refs/remotes/origin/$branch" | Out-Null
  if ($LASTEXITCODE -ne 0) { throw 'Existing receipt branch could not be fetched.' }
  $current=(& git show "origin/$branch`:$receiptPath" 2>$null | Out-String).Trim()
  if (-not $current) { throw 'Existing receipt branch is missing the expected receipt; refusing overwrite.' }
  $obj=$current | ConvertFrom-Json
  if ($obj.sourceSha -ne $evidence.Sha -or $obj.apk.sha256 -ne $apkHash -or $obj.aab.sha256 -ne $aabHash) {
    throw 'Existing receipt branch conflicts with current local P4 evidence; refusing overwrite.'
  }
  Write-Host "LOCAL_P4_RECEIPT_ALREADY_PUBLISHED=$branch" -ForegroundColor Green
  exit 0
}

$temp=Join-Path $env:TEMP ("sos-local-p4-receipt-" + $evidence.Sha.Substring(0,12))
if (Test-Path $temp) {
  & git worktree remove --force $temp 2>$null
  Remove-Item -Recurse -Force $temp -ErrorAction SilentlyContinue
}
try {
  & git worktree add --detach $temp $evidence.Sha | Out-Null
  if ($LASTEXITCODE -ne 0) { throw 'Unable to create exact-SHA receipt worktree.' }
  & git -C $temp switch -c $branch | Out-Null
  if ($LASTEXITCODE -ne 0) { throw 'Unable to create local receipt branch.' }
  $dest=Join-Path $temp "evidence\local-p4\$($evidence.Sha)"
  New-Item -ItemType Directory -Force -Path $dest | Out-Null
  Write-Utf8NoBom (Join-Path $dest 'LOCAL_P4_RECEIPT.json') ($receiptJson + "`n")
  foreach ($name in @('SOURCE_COMMIT.txt','status.txt','REPRODUCIBILITY.txt','ARTIFACT_METADATA.txt','ARTIFACT_VERIFICATION.json','APK_SIGNATURE.txt','ZIPALIGN_16KB.txt','SHA256SUMS.txt','DEVICE_SMOKE.txt')) {
    $src=Join-Path $evidence.Dir $name
    if (Test-Path $src) { Copy-Item -Force $src (Join-Path $dest $name) }
  }
  if ($logHash) { Write-Utf8NoBom (Join-Path $dest 'BUILD_LOG_SHA256.txt') ($logHash + "`n") }
  & git -C $temp add "evidence/local-p4/$($evidence.Sha)"
  & git -C $temp -c user.name='SOS Local P4' -c user.email='sos-local-p4@users.noreply.github.com' commit -m "evidence: local P4 PASS $($evidence.Sha)" | Out-Null
  if ($LASTEXITCODE -ne 0) { throw 'Unable to commit local P4 receipt.' }
  & git -C $temp push origin "HEAD:refs/heads/$branch"
  if ($LASTEXITCODE -ne 0) { Write-Host 'LOCAL_P4_RECEIPT_WARN: push failed; local P4 PASS remains valid and evidence stays local.' -ForegroundColor Yellow; exit 0 }
  Write-Host "LOCAL_P4_RECEIPT_PUBLISHED=$branch" -ForegroundColor Green
} finally {
  & git worktree remove --force $temp 2>$null
  Remove-Item -Recurse -Force $temp -ErrorAction SilentlyContinue
}
exit 0
