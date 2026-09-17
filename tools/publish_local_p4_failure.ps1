param(
  [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path,
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT",
  [int]$OriginalExitCode = 1
)
$ErrorActionPreference='Stop'
Set-Location $RepoRoot
$statePath=Join-Path $RepoRoot 'docs\SOS_RC_STATE.json'
if(-not (Test-Path $statePath)){ exit 0 }
try{$state=Get-Content $statePath -Raw|ConvertFrom-Json}catch{ exit 0 }
$rc=$state.currentRc
if(-not $rc){ exit 0 }
$sha=[string]$rc.sha; $tree=[string]$rc.tree; $ref=[string]$rc.ref
if($sha -notmatch '^[0-9a-f]{40}$' -or $tree -notmatch '^[0-9a-f]{40}$' -or -not $ref.EndsWith($sha)){ exit 0 }
$out=Join-Path $OutputRoot $sha
if(-not (Test-Path $out)){ exit 0 }
$stamp=(Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$branch="evidence/sos-local-p4-failure-$sha-$stamp"
$temp=Join-Path $env:TEMP ("sos-local-p4-failure-"+$sha.Substring(0,12)+'-'+[guid]::NewGuid().ToString('N'))
try{
  & git fetch --no-tags origin $ref *> $null
  if($LASTEXITCODE -ne 0){ exit 0 }
  & git worktree add --detach $temp $sha *> $null
  if($LASTEXITCODE -ne 0){ exit 0 }
  & git -C $temp switch -c $branch *> $null
  if($LASTEXITCODE -ne 0){ exit 0 }
  $dest=Join-Path $temp ("evidence\local-p4-failure\$sha\$stamp")
  New-Item -ItemType Directory -Force -Path $dest|Out-Null
  $copy=@('SOURCE_COMMIT.txt','status.txt','REPRODUCIBILITY.txt','ARTIFACT_VERIFICATION.json','APK_BADGING.txt','APK_SIGNATURE.txt','ARTIFACT_METADATA.txt','NATIVE_LIBS_16KB_GATE.txt','ZIPALIGN_16KB.txt','SHA256SUMS.txt','build.log')
  foreach($name in $copy){$src=Join-Path $out $name;if(Test-Path $src){Copy-Item -Force $src (Join-Path $dest $name)}}
  Get-ChildItem $dest -File -ErrorAction SilentlyContinue | Where-Object {$_.Extension -in '.apk','.aab'} | Remove-Item -Force
  $receipt=[ordered]@{schemaVersion=1;kind='SOS_LOCAL_P4_FAILURE';result='FAIL';sourceRef=$ref;sourceSha=$sha;sourceTree=$tree;originalExitCode=$OriginalExitCode;generatedAtUtc=(Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ');binaryArtifactsPublished=$false}
  [IO.File]::WriteAllText((Join-Path $dest 'FAILURE_RECEIPT.json'),(($receipt|ConvertTo-Json -Depth 4)+"`n"),[Text.UTF8Encoding]::new($false))
  & git -C $temp add "evidence/local-p4-failure/$sha/$stamp" *> $null
  & git -C $temp -c user.name='SOS Local P4 Failure' -c user.email='sos-local-p4-failure@users.noreply.github.com' commit -m "evidence: local P4 failure $sha" *> $null
  if($LASTEXITCODE -ne 0){ exit 0 }
  & git -C $temp push origin "HEAD:refs/heads/$branch" *> $null
  if($LASTEXITCODE -eq 0){ Write-Host "LOCAL_P4_FAILURE_EVIDENCE_PUBLISHED=$branch" -ForegroundColor Yellow }
}catch{
  Write-Host "LOCAL_P4_FAILURE_EVIDENCE_WARNING=$($_.Exception.Message)" -ForegroundColor Yellow
}finally{
  & git worktree remove --force $temp 2>$null
  Remove-Item -Recurse -Force $temp -ErrorAction SilentlyContinue
}
exit 0
