param(
  [Parameter(Mandatory=$true)][string]$EvidenceDir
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
$Receipt=Join-Path $EvidenceDir 'P6_RECEIPT.json'
$Installed=Join-Path $EvidenceDir 'P6_FINAL_INSTALLED_BASE.apk'

function Fail([string]$Message,[int]$Code=1){
  Write-Host "P6_EVIDENCE_PERSIST_FAIL: $Message" -ForegroundColor Red
  exit $Code
}
function Resolve-Python3 {
  $python=Get-Command python -ErrorAction SilentlyContinue
  if($python){
    & $python.Source -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'
    if($LASTEXITCODE -eq 0){ return [pscustomobject]@{Exe=$python.Source;Args=@()} }
  }
  $py=Get-Command py -ErrorAction SilentlyContinue
  if($py){
    & $py.Source -3 -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'
    if($LASTEXITCODE -eq 0){ return [pscustomobject]@{Exe=$py.Source;Args=@('-3')} }
  }
  return $null
}

if(-not (Test-Path -LiteralPath $EvidenceDir)){ Fail "evidence dir missing: $EvidenceDir" 2 }
if(-not (Test-Path -LiteralPath $Receipt)){ Fail "P6 receipt missing: $Receipt" 3 }
if(-not (Test-Path -LiteralPath $Installed)){ Fail "final installed APK evidence missing: $Installed" 4 }
$installedSha=(Get-FileHash -LiteralPath $Installed -Algorithm SHA256).Hash.ToLowerInvariant()
if($installedSha -ne $ApkSha){ Fail "final installed APK hash mismatch: $installedSha" 5 }

$python=Resolve-Python3
if(-not $python){ Fail 'Python 3 unavailable for P6 receipt validation.' 6 }
& $python.Exe @($python.Args) (Join-Path $RepoRoot 'tools\check_p6_carrier_receipt.py') $Receipt $EvidenceDir
if($LASTEXITCODE -ne 0){ Fail 'P6 receipt rejected before persistence.' 7 }

$Stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$Branch="evidence/sos-p6-carrier-$Stamp"
$Work=Join-Path $env:TEMP ("sos-p6-evidence-" + $PID)

try {
  git fetch origin candidate/sos-integrated-2026-09-12 | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not fetch canonical controller branch.' }
  git worktree add --detach $Work origin/candidate/sos-integrated-2026-09-12 | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not create isolated P6 evidence worktree.' }
  git -C $Work checkout -b $Branch | Out-Null
  if($LASTEXITCODE -ne 0){ throw "Could not create P6 evidence branch $Branch." }

  $Dest=Join-Path $Work ("evidence\p6\carrier-$Stamp")
  New-Item -ItemType Directory -Force -Path $Dest | Out-Null
  $files=@(Get-ChildItem -LiteralPath $EvidenceDir -Recurse -File -ErrorAction Stop)
  $inventory=New-Object System.Collections.Generic.List[string]
  $inventory.Add("source_root=$EvidenceDir")
  $inventory.Add("source_sha=$SourceSha")
  $inventory.Add("apk_sha256=$ApkSha")
  $inventory.Add("artifact_branch=$ArtifactBranch")
  $inventory.Add("artifact_commit=$ArtifactCommit")
  $inventory.Add("independent_evidence_branch=$IndependentBranch")
  $inventory.Add("independent_evidence_commit=$IndependentCommit")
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

  [IO.File]::WriteAllLines((Join-Path $Dest 'P6_SOURCE_INVENTORY.txt'),$inventory,[Text.UTF8Encoding]::new($false))

  $receiptSha=(Get-FileHash -LiteralPath $Receipt -Algorithm SHA256).Hash.ToLowerInvariant()
  $pointer=[ordered]@{
    schemaVersion=1
    kind='SOS_P6_DURABLE_EVIDENCE_POINTER'
    result='PASS'
    sourceSha=$SourceSha
    canonicalApkSha256=$ApkSha
    p6ReceiptSha256=$receiptSha
    artifactBranch=$ArtifactBranch
    artifactCommit=$ArtifactCommit
    independentEvidenceBranch=$IndependentBranch
    independentEvidenceCommit=$IndependentCommit
    installedApkBinaryExcludedFromEvidenceBranch=$true
    installedApkSha256=$installedSha
    generatedUtc=[DateTime]::UtcNow.ToString('o')
  }
  [IO.File]::WriteAllText(
    (Join-Path $Dest 'P6_EVIDENCE_POINTER.json'),
    ($pointer | ConvertTo-Json -Depth 4),
    [Text.UTF8Encoding]::new($false)
  )

  git -C $Work add -- "evidence/p6/carrier-$Stamp"
  if($LASTEXITCODE -ne 0){ throw 'Could not stage P6 evidence.' }

  git -C $Work -c user.name='SOS P6 Evidence' -c user.email='sos-p6-evidence@users.noreply.github.com' commit -m "evidence(p6): persist carrier acceptance $Stamp" | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not commit P6 evidence.' }
  $commit=((& git -C $Work rev-parse HEAD) | Out-String).Trim()

  git -C $Work push origin "HEAD:refs/heads/$Branch" | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not push P6 evidence branch.' }

  Write-Host "P6_EVIDENCE_PERSISTED_BRANCH=$Branch" -ForegroundColor Green
  Write-Host "P6_EVIDENCE_PERSISTED_COMMIT=$commit" -ForegroundColor Green
  exit 0
}
catch {
  Write-Host "P6_EVIDENCE_PERSIST_FAIL: $($_.Exception.Message)" -ForegroundColor Red
  exit 8
}
finally {
  if(Test-Path -LiteralPath $Work){
    try { git worktree remove --force $Work 2>$null | Out-Null } catch {}
    Remove-Item -LiteralPath $Work -Recurse -Force -ErrorAction SilentlyContinue
  }
}
