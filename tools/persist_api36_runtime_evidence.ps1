param(
  [Parameter(Mandatory=$true)][string]$EvidenceDir,
  [int]$ExitCode = 0,
  [ValidateSet('Runtime','Final')][string]$Stage = 'Runtime'
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot
$SourceSha='af6f71cc14e8721022f0e1aa442d11b9b4d52223'
$ApkSha='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'
$ArtifactBranch='artifacts/sos-local-p4-af6f71cc14e8721022f0e1aa442d11b9b4d52223'
$ArtifactCommit='99803e00d19d897495d131bacc5b27b080b18c5a'
$IndependentBranch='evidence/sos-p4-independent-af6f71cc14e8721022f0e1aa442d11b9b4d52223'
$IndependentCommit='d263e2632bfba35e48e6716684f77691e43f5d8b'

if(-not (Test-Path -LiteralPath $EvidenceDir)){ throw "API36 evidence dir missing: $EvidenceDir" }

if($Stage -eq 'Final'){
  $FinalReceipt=Join-Path $EvidenceDir 'API36_RECEIPT.json'
  if(-not (Test-Path -LiteralPath $FinalReceipt)){ throw "API36 final receipt missing: $FinalReceipt" }
  try { $r=Get-Content -Raw -LiteralPath $FinalReceipt | ConvertFrom-Json }
  catch { throw "API36 final receipt invalid JSON: $($_.Exception.Message)" }
  if($r.schemaVersion -ne 1 -or $r.kind -ne 'SOS_API36_SAME_APK_COMPATIBILITY_RECEIPT'){ throw 'API36 final receipt schema/kind mismatch.' }
  if($r.result -ne 'PASS' -or $r.api36Pass -ne $true){ throw 'API36 final receipt is not PASS.' }
  if([string]$r.sourceSha -ne $SourceSha -or [string]$r.apkSha256 -ne $ApkSha -or [string]$r.installedApkSha256 -ne $ApkSha){
    throw 'API36 final receipt source/APK identity mismatch.'
  }
  if($r.checks.realSmsSent -ne $false){ throw 'API36 final receipt illegally claims a real SMS send.' }

  $P5Receipt=Join-Path $EvidenceDir 'p5-prerequisite\P5_RECEIPT.json'
  if(-not (Test-Path -LiteralPath $P5Receipt)){ throw "API36 canonical P5 prerequisite receipt missing: $P5Receipt" }
  $Contract=Join-Path $RepoRoot 'tools\api36_same_apk_contract_check.py'
  $Python=Get-Command python -ErrorAction SilentlyContinue
  $Py=Get-Command py -ErrorAction SilentlyContinue
  if($Python){
    & $Python.Source $Contract $FinalReceipt $P5Receipt
  } elseif($Py) {
    & $Py.Source -3 $Contract $FinalReceipt $P5Receipt
  } else {
    throw 'Python 3 unavailable for canonical API36 final contract validation.'
  }
  if($LASTEXITCODE -ne 0){ throw 'Canonical API36 final contract rejected evidence before persistence.' }
}

$Stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$StageToken=$Stage.ToLowerInvariant()
$Branch="evidence/sos-api36-$StageToken-$Stamp"
$Work=Join-Path $env:TEMP ("sos-api36-evidence-" + $PID)
try {
  git fetch origin candidate/sos-integrated-2026-09-12 | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not fetch canonical controller branch.' }
  git worktree add --detach $Work origin/candidate/sos-integrated-2026-09-12 | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not create isolated evidence worktree.' }
  git -C $Work checkout -b $Branch | Out-Null
  if($LASTEXITCODE -ne 0){ throw "Could not create API36 evidence branch $Branch." }

  $Dest=Join-Path $Work ("evidence\api36\$StageToken-$Stamp")
  New-Item -ItemType Directory -Force -Path $Dest | Out-Null
  $files=@(Get-ChildItem -LiteralPath $EvidenceDir -Recurse -File -ErrorAction Stop)
  $inventory=New-Object System.Collections.Generic.List[string]
  $inventory.Add("source_root=$EvidenceDir")
  $inventory.Add("stage=$Stage")
  $inventory.Add("source_sha=$SourceSha")
  $inventory.Add("apk_sha256=$ApkSha")
  $inventory.Add("artifact_branch=$ArtifactBranch")
  $inventory.Add("artifact_commit=$ArtifactCommit")
  $inventory.Add("independent_evidence_branch=$IndependentBranch")
  $inventory.Add("independent_evidence_commit=$IndependentCommit")
  $inventory.Add("local_exit_code=$ExitCode")
  $inventory.Add("file_count=$($files.Count)")
  foreach($file in $files){
    $rel=$file.FullName.Substring($EvidenceDir.Length).TrimStart('\','/')
    $hash=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    if($file.Extension -in @('.apk','.aab')){
      $inventory.Add("excluded_binary=$rel|bytes=$($file.Length)|sha256=$hash")
      continue
    }
    $target=Join-Path $Dest $rel
    $parent=Split-Path $target -Parent
    if($parent){ New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    Copy-Item -LiteralPath $file.FullName -Destination $target -Force
    $inventory.Add("file=$rel|bytes=$($file.Length)|sha256=$hash")
  }
  [IO.File]::WriteAllLines((Join-Path $Dest 'API36_SOURCE_INVENTORY.txt'),$inventory,[Text.UTF8Encoding]::new($false))

  $pointer=[ordered]@{
    schemaVersion=1
    kind='SOS_API36_DURABLE_EVIDENCE_POINTER'
    result=if($Stage -eq 'Final'){'PASS'}else{'RUNTIME_EVIDENCE'}
    stage=$Stage
    sourceSha=$SourceSha
    canonicalApkSha256=$ApkSha
    artifactBranch=$ArtifactBranch
    artifactCommit=$ArtifactCommit
    independentEvidenceBranch=$IndependentBranch
    independentEvidenceCommit=$IndependentCommit
    localExitCode=$ExitCode
    binariesExcludedFromEvidenceBranch=$true
    generatedUtc=[DateTime]::UtcNow.ToString('o')
  }
  if($Stage -eq 'Final'){
    $pointer.api36ReceiptSha256=(Get-FileHash -LiteralPath (Join-Path $EvidenceDir 'API36_RECEIPT.json') -Algorithm SHA256).Hash.ToLowerInvariant()
  }
  [IO.File]::WriteAllText(
    (Join-Path $Dest 'API36_EVIDENCE_POINTER.json'),
    ($pointer | ConvertTo-Json -Depth 4),
    [Text.UTF8Encoding]::new($false)
  )

  git -C $Work add -- "evidence/api36/$StageToken-$Stamp"
  if($LASTEXITCODE -ne 0){ throw 'Could not stage API36 evidence.' }
  git -C $Work -c user.name="SOS Evidence" -c user.email="sos-evidence@local.invalid" commit -m "evidence(api36): persist $StageToken $Stamp" | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not commit API36 evidence.' }
  $commit=((& git -C $Work rev-parse HEAD) | Out-String).Trim()
  git -C $Work push origin "HEAD:refs/heads/$Branch" | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not push API36 evidence branch.' }
  Write-Host "API36_EVIDENCE_PERSISTED_BRANCH=$Branch" -ForegroundColor Green
  Write-Host "API36_EVIDENCE_PERSISTED_COMMIT=$commit" -ForegroundColor Green
}
finally {
  if(Test-Path $Work){
    git worktree remove --force $Work 2>$null | Out-Null
    Remove-Item -LiteralPath $Work -Recurse -Force -ErrorAction SilentlyContinue
  }
}
