param(
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT",
  [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path,
  [string]$AvdName = 'sos-api35-local'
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
function Resolve-AndroidHome {
  if($env:ANDROID_HOME -and (Test-Path $env:ANDROID_HOME)){return $env:ANDROID_HOME}
  if($env:ANDROID_SDK_ROOT -and (Test-Path $env:ANDROID_SDK_ROOT)){return $env:ANDROID_SDK_ROOT}
  if($env:LOCALAPPDATA){$p=Join-Path $env:LOCALAPPDATA 'Android\Sdk'; if(Test-Path $p){return $p}}
  return $null
}
function Resolve-Adb {
  $c=Get-Command adb -ErrorAction SilentlyContinue; if($c){return $c.Source}
  $home=Resolve-AndroidHome; if($home){$p=Join-Path $home 'platform-tools\adb.exe'; if(Test-Path $p){return $p}}
  return $null
}
function Resolve-Bash {
  $c=Get-Command bash.exe -ErrorAction SilentlyContinue
  if($c -and $c.Source -notmatch 'Windows\\System32\\bash.exe$'){return $c.Source}
  $xs=@('C:\Program Files\Git\bin\bash.exe','C:\Program Files\Git\usr\bin\bash.exe')
  return ($xs|Where-Object{Test-Path $_}|Select-Object -First 1)
}
function Get-AuthorizedEmulators([string]$Adb) {
  $r=@()
  foreach($line in (& $Adb devices 2>$null)){
    if($line -match '^(emulator-\d+)\s+device(?:\s|$)'){ $r += $Matches[1] }
  }
  return @($r)
}

$evidence=Find-P4EvidenceDir
if(-not $evidence){ Write-Host 'P5_AUTOMATED_CORE_SKIP: no complete local P4 PASS evidence.' -ForegroundColor Yellow; exit 0 }
$adb=Resolve-Adb
$bash=Resolve-Bash
if(-not $adb -or -not $bash){ Write-Host 'P5_AUTOMATED_CORE_SKIP: adb or Git Bash unavailable.' -ForegroundColor Yellow; exit 0 }

& $adb start-server | Out-Null
$emus=Get-AuthorizedEmulators $adb
$startedProcess=$null
$startedSerial=$null

if($emus.Count -eq 0){
  $androidHome=Resolve-AndroidHome
  $emulator=if($androidHome){Join-Path $androidHome 'emulator\emulator.exe'}else{$null}
  $avdmanager=if($androidHome){Join-Path $androidHome 'cmdline-tools\latest\bin\avdmanager.bat'}else{$null}
  $systemImage=if($androidHome){Join-Path $androidHome 'system-images\android-35\google_apis\x86_64'}else{$null}
  if(-not $androidHome -or -not (Test-Path $emulator) -or -not (Test-Path $avdmanager) -or -not (Test-Path $systemImage)){
    Write-Host 'P5_AUTOMATED_CORE_SKIP: emulator prerequisites are not already installed. No SDK license was accepted or package downloaded automatically.' -ForegroundColor Yellow
    exit 0
  }
  $avdList=(& $emulator -list-avds 2>$null) -join "`n"
  if($avdList -notmatch "(?m)^$([regex]::Escape($AvdName))$"){
    Write-Host "Creating existing-image AVD $AvdName without downloading components..." -ForegroundColor Cyan
    'no' | & $avdmanager create avd --force --name $AvdName --package 'system-images;android-35;google_apis;x86_64' --device 'pixel_6'
    if($LASTEXITCODE -ne 0){ Write-Host 'P5_AUTOMATED_CORE_SKIP: AVD creation failed.' -ForegroundColor Yellow; exit 0 }
  }
  $args=@('-avd',$AvdName,'-no-snapshot','-no-window','-no-audio','-no-boot-anim','-gpu','swiftshader_indirect','-camera-back','none','-camera-front','none')
  Write-Host "Starting headless Android emulator $AvdName for P5..." -ForegroundColor Cyan
  $startedProcess=Start-Process -FilePath $emulator -ArgumentList $args -PassThru -WindowStyle Hidden
  $ready=$false
  for($i=0;$i -lt 180;$i++){
    Start-Sleep -Seconds 1
    $emus=Get-AuthorizedEmulators $adb
    if($emus.Count -eq 1){
      $boot=(& $adb -s $emus[0] shell getprop sys.boot_completed 2>$null | Out-String).Trim()
      if($boot -eq '1'){ $ready=$true; $startedSerial=$emus[0]; break }
    }
  }
  if(-not $ready){
    if($startedProcess -and -not $startedProcess.HasExited){Stop-Process -Id $startedProcess.Id -Force -ErrorAction SilentlyContinue}
    Write-Host 'P5_AUTOMATED_CORE_SKIP: emulator did not become ready.' -ForegroundColor Yellow
    exit 0
  }
}

$emus=Get-AuthorizedEmulators $adb
if($emus.Count -ne 1){
  if($startedSerial){try{& $adb -s $startedSerial emu kill | Out-Null}catch{}}
  Write-Host "P5_AUTOMATED_CORE_SKIP: need exactly one running emulator; found $($emus.Count)." -ForegroundColor Yellow
  exit 0
}
$serial=$emus[0]

$cygpath=Join-Path (Split-Path $bash -Parent) 'cygpath.exe'
if(-not (Test-Path $cygpath)){ $cygpath='C:\Program Files\Git\usr\bin\cygpath.exe' }
if(-not (Test-Path $cygpath)){ Write-Host 'P5_AUTOMATED_CORE_SKIP: cygpath unavailable.' -ForegroundColor Yellow; exit 0 }
$unixEvidence=(& $cygpath -u $evidence | Out-String).Trim()
$unixRepo=(& $cygpath -u $RepoRoot | Out-String).Trim()

try {
  $cmd="cd '$unixRepo' && bash ci/p5_route_acceptance.sh '$unixEvidence' '$serial' && bash ci/p5_emulator_acceptance.sh '$unixEvidence' '$serial' && python3 tools/finalize_p5_receipt.py '$unixEvidence/P5_EMULATOR/P5_AUTOMATED_CORE_RECEIPT.txt' && bash ci/p5_no_sim_acceptance.sh '$unixEvidence' '$serial'"
  & $bash -lc $cmd
  $rc=$LASTEXITCODE
  if($rc -ne 0){ Write-Host "P5_AUTOMATED_CORE_FAIL exit=$rc" -ForegroundColor Red; exit $rc }
  Write-Host 'P5_AUTOMATED_CORE_PASS: route + emulator core + dynamic gap audit + no-SIM oracle completed as far as this emulator permits.' -ForegroundColor Green
} finally {
  if($startedSerial){ try { & $adb -s $startedSerial emu kill | Out-Null } catch {} }
  if($startedProcess -and -not $startedProcess.HasExited){ Stop-Process -Id $startedProcess.Id -Force -ErrorAction SilentlyContinue }
}
exit 0
