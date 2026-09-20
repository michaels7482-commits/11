param(
  [Parameter(Mandatory=$true)][string]$RunStartedUtc,
  [Parameter(Mandatory=$true)][int]$ExitCode
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$OutputRoot=Join-Path $env:USERPROFILE 'LO_MEHAKIM_SOS_OUTPUT'
$Started=[DateTime]::Parse($RunStartedUtc).ToUniversalTime()

$run=Get-ChildItem -LiteralPath $OutputRoot -Directory -Filter 'P5-*' -ErrorAction SilentlyContinue |
  Where-Object { $_.LastWriteTimeUtc -ge $Started.AddSeconds(-10) } |
  Sort-Object LastWriteTimeUtc -Descending |
  Select-Object -First 1

if(-not $run){
  Write-Host 'P5_EVIDENCE_PERSIST_SKIP: no current-run P5 directory found.' -ForegroundColor Yellow
  exit 0
}

$src=Join-Path $run.FullName 'p5'
if(-not (Test-Path -LiteralPath $src)){
  Write-Host "P5_EVIDENCE_PERSIST_SKIP: current-run p5 directory missing: $src" -ForegroundColor Yellow
  exit 0
}

$stamp=[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss')
$branch="evidence/sos-p5-local-$stamp"
$tmp=Join-Path $env:TEMP "sos-p5-evidence-$stamp"
$rel="evidence/p5/runtime-$stamp"

try {
  & git -C $RepoRoot worktree add --detach $tmp HEAD
  if($LASTEXITCODE -ne 0){ throw 'Could not create evidence worktree.' }

  & git -C $tmp switch -c $branch
  if($LASTEXITCODE -ne 0){ throw "Could not create evidence branch $branch." }

  $dest=Join-Path $tmp ($rel -replace '/','\')
  New-Item -ItemType Directory -Force -Path $dest | Out-Null

  $sourceFiles=@(Get-ChildItem -LiteralPath $src -Recurse -File -ErrorAction SilentlyContinue)
  @(
    "source_root=$src",
    "file_count=$($sourceFiles.Count)",
    $sourceFiles | ForEach-Object {
      $relative=$_.FullName.Substring($src.Length).TrimStart('\\','/')
      "file=$relative|bytes=$($_.Length)|mtime_utc=$($_.LastWriteTimeUtc.ToString('o'))"
    }
  ) | Set-Content -LiteralPath (Join-Path $dest 'P5_SOURCE_INVENTORY.txt') -Encoding UTF8

  foreach($file in $sourceFiles){
    if($file.Extension -in @('.apk','.aab')){ continue }
    $relative=$file.FullName.Substring($src.Length).TrimStart('\\','/')
    $target=Join-Path $dest $relative
    $targetDir=Split-Path $target -Parent
    if($targetDir){ New-Item -ItemType Directory -Force -Path $targetDir | Out-Null }
    Copy-Item -LiteralPath $file.FullName -Destination $target -Force
  }

  $copied=@(Get-ChildItem -LiteralPath $dest -Recurse -File -ErrorAction SilentlyContinue)
  if($copied.Count -le 1){
    Write-Host "P5_EVIDENCE_PERSIST_WARN: source contained no diagnostic files beyond generated inventory/pointer." -ForegroundColor Yellow
  }

  # Evidence branches must not duplicate promoted APK/AAB bytes.
  Get-ChildItem -LiteralPath $dest -Recurse -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Extension -in @('.apk','.aab') } |
    Remove-Item -Force -ErrorAction SilentlyContinue

  $controller=((& git -C $RepoRoot rev-parse HEAD) | Out-String).Trim()
  @(
    "started_utc=$($Started.ToString('o'))",
    "controller_commit=$controller",
    "local_p5_exit_code=$ExitCode",
    "source_output=$($run.FullName)",
    "diagnostic_only=$([int]($ExitCode -ne 0))",
    "p5_pass=$([int]($ExitCode -eq 0))"
  ) | Set-Content -LiteralPath (Join-Path $dest 'P5_EVIDENCE_POINTER.txt') -Encoding UTF8

  & git -C $tmp add $rel
  if($LASTEXITCODE -ne 0){ throw 'Could not stage P5 evidence.' }

  & git -C $tmp -c user.name='SOS P5 Evidence' -c user.email='sos-p5-evidence@users.noreply.github.com' commit -m "evidence: persist P5 runtime $stamp"
  if($LASTEXITCODE -ne 0){ throw 'Could not commit P5 evidence.' }

  & git -C $tmp push origin "HEAD:refs/heads/$branch"
  if($LASTEXITCODE -ne 0){ throw 'Could not push P5 evidence branch.' }

  Write-Host "P5_EVIDENCE_PERSISTED_BRANCH=$branch" -ForegroundColor Green
  exit 0
}
catch {
  Write-Host "P5_EVIDENCE_PERSIST_WARN: $($_.Exception.Message)" -ForegroundColor Yellow
  # Evidence-persistence failure must never replace the real P5 exit code.
  exit 0
}
finally {
  if(Test-Path -LiteralPath $tmp){
    try { & git -C $RepoRoot worktree remove --force $tmp 2>$null | Out-Null } catch {}
  }
}
