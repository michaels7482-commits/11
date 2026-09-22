param(
  [Parameter(Mandatory=$true)][string]$RunStartedUtc,
  [Parameter(Mandatory=$true)][int]$ExitCode,
  [switch]$RuntimePendingVisual
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$OutputRoot=Join-Path $env:USERPROFILE 'LO_MEHAKIM_SOS_OUTPUT'
$Started=[DateTime]::Parse($RunStartedUtc).ToUniversalTime()
$RuntimePending=($ExitCode -eq 0 -and $RuntimePendingVisual)
$DurablePassRequired=($ExitCode -eq 0 -and -not $RuntimePendingVisual)
$PersistenceRequired=($DurablePassRequired -or $RuntimePending)
$SourceSha='af6f71cc14e8721022f0e1aa442d11b9b4d52223'
$ApkSha='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'
$Utf8NoBom=[Text.UTF8Encoding]::new($false)

function Stop-Persist([string]$Message,[int]$Code=50){
  if($PersistenceRequired){
    Write-Host "P5_EVIDENCE_PERSIST_FAIL: $Message" -ForegroundColor Red
    exit $Code
  }
  Write-Host "P5_EVIDENCE_PERSIST_WARN: $Message" -ForegroundColor Yellow
  exit 0
}
function Resolve-GitBash {
  foreach($p in @(
    "$env:ProgramFiles\Git\bin\bash.exe",
    "$env:ProgramFiles\Git\usr\bin\bash.exe"
  )){
    if($p -and (Test-Path -LiteralPath $p)){ return $p }
  }
  return $null
}
function Resolve-Cygpath([string]$Bash){
  $p=Join-Path (Split-Path $Bash -Parent) 'cygpath.exe'
  if(Test-Path -LiteralPath $p){ return $p }
  $p=Join-Path (Split-Path (Split-Path $Bash -Parent) -Parent) 'usr\bin\cygpath.exe'
  if(Test-Path -LiteralPath $p){ return $p }
  return $null
}

$run=$null
$candidates=@(Get-ChildItem -LiteralPath $OutputRoot -Directory -Filter 'P5-*' -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTimeUtc -Descending)

if($PersistenceRequired){
  foreach($candidate in $candidates){
    $candidateReceipt=Join-Path $candidate.FullName 'p5\P5_RECEIPT.json'
    if(-not (Test-Path -LiteralPath $candidateReceipt)){ continue }
    try {
      $candidateJson=Get-Content -Raw -LiteralPath $candidateReceipt | ConvertFrom-Json
      if([string]::IsNullOrWhiteSpace([string]$candidateJson.startedUtc)){ continue }
      $candidateStarted=[DateTime]::Parse([string]$candidateJson.startedUtc).ToUniversalTime()
      if([Math]::Abs(($candidateStarted-$Started).TotalSeconds) -le 2){
        $run=$candidate
        break
      }
    } catch {}
  }
} else {
  $run=$candidates |
    Where-Object { $_.CreationTimeUtc -ge $Started.AddSeconds(-10) -or $_.LastWriteTimeUtc -ge $Started.AddSeconds(-10) } |
    Select-Object -First 1
}

if(-not $run){ Stop-Persist 'no current-run P5 directory matched the authoritative run-start identity.' 51 }

$src=Join-Path $run.FullName 'p5'
if(-not (Test-Path -LiteralPath $src)){ Stop-Persist "current-run p5 directory missing: $src" 52 }

$receipt=$null
$receiptSha=$null
if($DurablePassRequired -or $RuntimePending){
  $receipt=Join-Path $src 'P5_RECEIPT.json'
  if(-not (Test-Path -LiteralPath $receipt)){ Stop-Persist 'P5 PASS receipt missing before durable persistence.' 53 }

  try { $r=Get-Content -Raw -LiteralPath $receipt | ConvertFrom-Json }
  catch { Stop-Persist "P5 PASS receipt invalid JSON: $($_.Exception.Message)" 54 }

  if($r.schemaVersion -ne 1 -or $r.kind -ne 'SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT'){ Stop-Persist 'P5 PASS receipt schema/kind mismatch.' 55 }
  if($r.result -ne 'PASS' -or $r.p5Pass -ne $true -or $r.p6Eligible -ne $true){ Stop-Persist 'P5 receipt is not a genuine PASS/P6-eligible receipt.' 56 }
  try { $receiptStarted=[DateTime]::Parse([string]$r.startedUtc).ToUniversalTime() }
  catch { Stop-Persist 'P5 receipt startedUtc missing/invalid.' 56 }
  if([Math]::Abs(($receiptStarted-$Started).TotalSeconds) -gt 2){ Stop-Persist 'P5 receipt belongs to a different run start.' 56 }
  if([string]$r.sourceSha -ne $SourceSha){ Stop-Persist 'P5 receipt source SHA mismatch.' 57 }
  if(
    [string]$r.apkSha256 -ne $ApkSha -or
    [string]$r.p4ApkSha256 -ne $ApkSha -or
    [string]$r.installedApkSha256 -ne $ApkSha
  ){ Stop-Persist 'P5 receipt exact-APK identity mismatch.' 58 }
  if($r.checks.realSmsSent -ne $false){ Stop-Persist 'P5 receipt illegally claims a real SMS send.' 59 }
  $receiptSha=(Get-FileHash -LiteralPath $receipt -Algorithm SHA256).Hash.ToLowerInvariant()

  $bash=Resolve-GitBash
  if(-not $bash){ Stop-Persist 'Git Bash missing for canonical P5 receipt validation.' 60 }
  $cygpath=Resolve-Cygpath $bash
  if(-not $cygpath){ Stop-Persist 'cygpath missing for canonical P5 receipt validation.' 61 }
  $repoPosix=(& $cygpath -u $RepoRoot).Trim()
  $receiptPosix=(& $cygpath -u $receipt).Trim()
  if(-not $repoPosix -or -not $receiptPosix){ Stop-Persist 'could not map P5 receipt into Git Bash.' 62 }

  if($RuntimePending){
    & $bash -lc "cd '$repoPosix' && bash ci/p5_receipt_contract_check.sh '$receiptPosix' --runtime-only"
    if($LASTEXITCODE -ne 0){ Stop-Persist 'canonical P5 runtime-only receipt contract rejected runtime evidence.' 63 }

    $review=Join-Path $src 'P5_VISUAL_REVIEW.json'
    if(-not (Test-Path -LiteralPath $review)){ Stop-Persist 'hash-bound P5 visual-review template missing after runtime PASS.' 65 }
    try { $vr=Get-Content -Raw -LiteralPath $review | ConvertFrom-Json }
    catch { Stop-Persist "P5 visual-review template invalid JSON: $($_.Exception.Message)" 66 }
    if(
      $vr.schemaVersion -ne 1 -or
      $vr.kind -ne 'SOS_P5_VISUAL_REVIEW' -or
      $vr.result -ne 'REVIEW_REQUIRED' -or
      [string]$vr.sourceSha -ne $SourceSha -or
      [string]$vr.apkSha256 -ne $ApkSha -or
      [string]$vr.startedUtc -ne [string]$r.startedUtc -or
      [string]$vr.p5ReceiptSha256 -ne $receiptSha
    ){ Stop-Persist 'P5 visual-review template is not correctly bound/pending.' 67 }
  } else {
    & $bash -lc "cd '$repoPosix' && bash ci/p5_receipt_contract_check.sh '$receiptPosix'"
    if($LASTEXITCODE -ne 0){ Stop-Persist 'canonical P5 final receipt contract rejected PASS evidence.' 63 }
  }
}

$stamp=[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss')
$kind=if($DurablePassRequired){'pass'}elseif($RuntimePending){'runtime'}else{'local'}
$branch="evidence/sos-p5-$kind-$stamp"
$tmp=Join-Path $env:TEMP "sos-p5-evidence-$stamp"
$rel="evidence/p5/$kind-$stamp"

try {
  & git -C $RepoRoot worktree add --detach $tmp HEAD
  if($LASTEXITCODE -ne 0){ throw 'Could not create evidence worktree.' }

  & git -C $tmp switch -c $branch
  if($LASTEXITCODE -ne 0){ throw "Could not create evidence branch $branch." }

  $dest=Join-Path $tmp ($rel -replace '/','\')
  New-Item -ItemType Directory -Force -Path $dest | Out-Null

  $sourceFiles=@(Get-ChildItem -LiteralPath $src -Recurse -File -ErrorAction SilentlyContinue)
  $inventory=New-Object System.Collections.Generic.List[string]
  $inventory.Add("source_root=$src")
  $inventory.Add("source_sha=$SourceSha")
  $inventory.Add("canonical_apk_sha256=$ApkSha")
  $inventory.Add("file_count=$($sourceFiles.Count)")
  foreach($file in $sourceFiles){
    $relative=$file.FullName.Substring($src.Length).TrimStart('\','/')
    $hash=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    if($file.Extension -in @('.apk','.aab')){
      $inventory.Add("excluded_binary=$relative|bytes=$($file.Length)|sha256=$hash")
    } else {
      $inventory.Add("file=$relative|bytes=$($file.Length)|sha256=$hash")
    }
  }
  [IO.File]::WriteAllLines((Join-Path $dest 'P5_SOURCE_INVENTORY.txt'),$inventory,$Utf8NoBom)

  foreach($file in $sourceFiles){
    if($file.Extension -in @('.apk','.aab')){ continue }
    $relative=$file.FullName.Substring($src.Length).TrimStart('\','/')
    $target=Join-Path $dest $relative
    $targetDir=Split-Path $target -Parent
    if($targetDir){ New-Item -ItemType Directory -Force -Path $targetDir | Out-Null }
    Copy-Item -LiteralPath $file.FullName -Destination $target -Force
  }

  $controller=((& git -C $RepoRoot rev-parse HEAD) | Out-String).Trim()
  $pointer=[ordered]@{
    schemaVersion=1
    kind='SOS_P5_DURABLE_EVIDENCE_POINTER'
    result=if($DurablePassRequired){'PASS'}elseif($RuntimePending){'RUNTIME_PASS_PENDING_VISUAL'}else{'DIAGNOSTIC'}
    startedUtc=$Started.ToString('o')
    controllerCommit=$controller
    sourceSha=$SourceSha
    canonicalApkSha256=$ApkSha
    localP5ExitCode=$ExitCode
    sourceOutput=$run.FullName
    diagnosticOnly=($ExitCode -ne 0)
    runtimePass=($DurablePassRequired -or $RuntimePending)
    visualReviewPending=$RuntimePending
    p5Pass=$DurablePassRequired
    p5ReceiptSha256=$receiptSha
    binariesExcludedFromEvidenceBranch=$true
    generatedUtc=[DateTime]::UtcNow.ToString('o')
  }
  [IO.File]::WriteAllText(
    (Join-Path $dest 'P5_EVIDENCE_POINTER.json'),
    ($pointer | ConvertTo-Json -Depth 4),
    $Utf8NoBom
  )

  & git -C $tmp add $rel
  if($LASTEXITCODE -ne 0){ throw 'Could not stage P5 evidence.' }

  & git -C $tmp -c user.name='SOS P5 Evidence' -c user.email='sos-p5-evidence@users.noreply.github.com' commit -m "evidence: persist P5 $kind $stamp"
  if($LASTEXITCODE -ne 0){ throw 'Could not commit P5 evidence.' }
  $commit=((& git -C $tmp rev-parse HEAD) | Out-String).Trim()

  & git -C $tmp push origin "HEAD:refs/heads/$branch"
  if($LASTEXITCODE -ne 0){ throw 'Could not push P5 evidence branch.' }

  Write-Host "P5_EVIDENCE_PERSISTED_BRANCH=$branch" -ForegroundColor Green
  Write-Host "P5_EVIDENCE_PERSISTED_COMMIT=$commit" -ForegroundColor Green
  if($DurablePassRequired){
    Write-Host "P5_DURABLE_PASS_EVIDENCE=1" -ForegroundColor Green
  } elseif($RuntimePending) {
    Write-Host "P5_RUNTIME_EVIDENCE_PENDING_VISUAL=1" -ForegroundColor Green
  }
  exit 0
}
catch {
  if($PersistenceRequired){
    Write-Host "P5_EVIDENCE_PERSIST_FAIL: $($_.Exception.Message)" -ForegroundColor Red
    exit 64
  }
  Write-Host "P5_EVIDENCE_PERSIST_WARN: $($_.Exception.Message)" -ForegroundColor Yellow
  # Diagnostic persistence failure must never replace the real nonzero P5 exit code.
  exit 0
}
finally {
  if(Test-Path -LiteralPath $tmp){
    try { & git -C $RepoRoot worktree remove --force $tmp 2>$null | Out-Null } catch {}
  }
}
