param(
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT",
  [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
)

$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'

function Find-P4EvidenceDir {
  if (-not (Test-Path $OutputRoot)) { return $null }
  foreach ($dir in (Get-ChildItem $OutputRoot -Directory -ErrorAction SilentlyContinue | Sort-Object LastWriteTimeUtc -Descending)) {
    $status=Join-Path $dir.FullName 'status.txt'
    $src=Join-Path $dir.FullName 'SOURCE_COMMIT.txt'
    $rep=Join-Path $dir.FullName 'REPRODUCIBILITY.txt'
    $meta=Join-Path $dir.FullName 'ARTIFACT_VERIFICATION.json'
    if ((Test-Path $status) -and (Test-Path $src) -and (Test-Path $rep) -and (Test-Path $meta) -and
        (Select-String -Path $status -Pattern '^result=PASS\s*$' -Quiet) -and
        (Select-String -Path $rep -Pattern '^REPRODUCIBILITY_PASS=1\s*$' -Quiet)) { return $dir.FullName }
  }
  return $null
}
function Resolve-Adb {
  $c=Get-Command adb -ErrorAction SilentlyContinue; if($c){return $c.Source}
  $xs=@()
  if($env:ANDROID_HOME){$xs+=(Join-Path $env:ANDROID_HOME 'platform-tools\adb.exe')}
  if($env:ANDROID_SDK_ROOT){$xs+=(Join-Path $env:ANDROID_SDK_ROOT 'platform-tools\adb.exe')}
  if($env:LOCALAPPDATA){$xs+=(Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe')}
  return ($xs|Where-Object{$_ -and (Test-Path $_)}|Select-Object -First 1)
}
function Resolve-Bash {
  $c=Get-Command bash.exe -ErrorAction SilentlyContinue
  if($c -and $c.Source -notmatch 'Windows\\System32\\bash.exe$'){return $c.Source}
  $xs=@('C:\Program Files\Git\bin\bash.exe','C:\Program Files\Git\usr\bin\bash.exe')
  return ($xs|Where-Object{Test-Path $_}|Select-Object -First 1)
}

$evidence=Find-P4EvidenceDir
if(-not $evidence){ Write-Host 'P5_AUTOMATED_CORE_SKIP: no complete local P4 PASS evidence.' -ForegroundColor Yellow; exit 0 }
$adb=Resolve-Adb
$bash=Resolve-Bash
if(-not $adb -or -not $bash){ Write-Host 'P5_AUTOMATED_CORE_SKIP: adb or Git Bash unavailable.' -ForegroundColor Yellow; exit 0 }

& $adb start-server | Out-Null
$emus=@()
foreach($line in (& $adb devices 2>$null)){
  if($line -match '^(emulator-\d+)\s+device(?:\s|$)'){ $emus += $Matches[1] }
}
if($emus.Count -ne 1){ Write-Host "P5_AUTOMATED_CORE_SKIP: need exactly one running emulator; found $($emus.Count)." -ForegroundColor Yellow; exit 0 }

$cygpath=Join-Path (Split-Path $bash -Parent) 'cygpath.exe'
if(-not (Test-Path $cygpath)){ $cygpath='C:\Program Files\Git\usr\bin\cygpath.exe' }
if(-not (Test-Path $cygpath)){ Write-Host 'P5_AUTOMATED_CORE_SKIP: cygpath unavailable.' -ForegroundColor Yellow; exit 0 }
$unixEvidence=(& $cygpath -u $evidence | Out-String).Trim()
$unixRepo=(& $cygpath -u $RepoRoot | Out-String).Trim()

$cmd="cd '$unixRepo' && bash ci/p5_route_acceptance.sh '$unixEvidence' '$($emus[0])' && bash ci/p5_emulator_acceptance.sh '$unixEvidence' '$($emus[0])' && python3 tools/finalize_p5_receipt.py '$unixEvidence/P5_EMULATOR/P5_AUTOMATED_CORE_RECEIPT.txt'"
& $bash -lc $cmd
$rc=$LASTEXITCODE
if($rc -ne 0){ Write-Host "P5_AUTOMATED_CORE_FAIL exit=$rc" -ForegroundColor Red; exit $rc }
Write-Host 'P5_AUTOMATED_CORE_PASS: exact-route runtime checks + provider-neutral emulator core completed; fail-closed receipt gaps audited.' -ForegroundColor Green
exit 0
