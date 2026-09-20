param(
  [Parameter(Mandatory=$true)][string]$EvidenceDir,
  [int]$ExitCode = 0
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot
$SourceSha='af6f71cc14e8721022f0e1aa442d11b9b4d52223'
$ApkSha='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'

if(-not (Test-Path -LiteralPath $EvidenceDir)){ throw "API36 evidence dir missing: $EvidenceDir" }
$Stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$Branch="evidence/sos-api36-local-$Stamp"
$Work=Join-Path $env:TEMP ("sos-api36-evidence-" + $PID)
try {
  git fetch origin candidate/sos-integrated-2026-09-12 | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not fetch canonical controller branch.' }
  git worktree add --detach $Work origin/candidate/sos-integrated-2026-09-12 | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not create isolated evidence worktree.' }
  git -C $Work checkout -b $Branch | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not create API36 evidence branch.' }

  $Dest=Join-Path $Work ("evidence\api36\runtime-$Stamp")
  New-Item -ItemType Directory -Force -Path $Dest | Out-Null
  $files=@(Get-ChildItem -LiteralPath $EvidenceDir -Recurse -File -ErrorAction Stop)
  $inventory=New-Object System.Collections.Generic.List[string]
  $inventory.Add("source_root=$EvidenceDir")
  $inventory.Add("source_sha=$SourceSha")
  $inventory.Add("apk_sha256=$ApkSha")
  $inventory.Add("local_exit_code=$ExitCode")
  $inventory.Add("file_count=$($files.Count)")
  foreach($file in $files){
    $rel=$file.FullName.Substring($EvidenceDir.Length).TrimStart('\','/')
    if($file.Extension -in @('.apk','.aab')){ 
      $inventory.Add("excluded_binary=$rel|bytes=$($file.Length)")
      continue
    }
    $target=Join-Path $Dest $rel
    $parent=Split-Path $target -Parent
    if($parent){ New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    Copy-Item -LiteralPath $file.FullName -Destination $target -Force
    $hash=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $inventory.Add("file=$rel|bytes=$($file.Length)|sha256=$hash")
  }
  [IO.File]::WriteAllLines((Join-Path $Dest 'API36_SOURCE_INVENTORY.txt'),$inventory,[Text.UTF8Encoding]::new($false))
  $nl=[Environment]::NewLine
  $pointer="source_sha=$SourceSha"+$nl+"apk_sha256=$ApkSha"+$nl+"local_exit_code=$ExitCode"+$nl
  [IO.File]::WriteAllText((Join-Path $Dest 'API36_EVIDENCE_POINTER.txt'),$pointer,[Text.UTF8Encoding]::new($false))

  git -C $Work add -- "evidence/api36/runtime-$Stamp"
  git -C $Work -c user.name="SOS Evidence" -c user.email="sos-evidence@local.invalid" commit -m "evidence(api36): persist local runtime $Stamp" | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not commit API36 evidence.' }
  git -C $Work push origin "HEAD:refs/heads/$Branch" | Out-Null
  if($LASTEXITCODE -ne 0){ throw 'Could not push API36 evidence branch.' }
  Write-Host "API36_EVIDENCE_PERSISTED_BRANCH=$Branch" -ForegroundColor Green
}
finally {
  if(Test-Path $Work){
    git worktree remove --force $Work 2>$null | Out-Null
    Remove-Item -LiteralPath $Work -Recurse -Force -ErrorAction SilentlyContinue
  }
}
