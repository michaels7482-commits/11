param(
  [Parameter(Mandatory=$true)][string]$P5Dir,
  [Parameter(Mandatory=$true)][string]$Apk,
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT"
)

$ErrorActionPreference='Stop'
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot
$ApkSha='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'
$Image='system-images;android-36;google_apis_playstore;x86_64'
$ImageToken='system-images\android-36\google_apis_playstore\x86_64'
$Stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$Out=Join-Path $OutputRoot "API36-$Stamp"
New-Item -ItemType Directory -Force -Path $Out | Out-Null
try { Start-Transcript -Path (Join-Path $Out 'API36_WINDOWS_TRANSCRIPT.log') -Force | Out-Null } catch {}

function Fail([string]$Message,[int]$Code=1){
  try {
    @(
      "result=FAIL",
      "exit_code=$Code",
      "message=$Message",
      "utc=$([DateTime]::UtcNow.ToString('o'))",
      "controller=$((& git rev-parse HEAD 2>$null) | Out-String).Trim()"
    ) | Set-Content -LiteralPath (Join-Path $Out 'API36_FAILURE.txt') -Encoding UTF8
  } catch {}
  Write-Host "API36_WINDOWS_FAIL: $Message" -ForegroundColor Red
  exit $Code
}
function Resolve-AndroidHome {
  foreach($p in @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,(Join-Path $env:LOCALAPPDATA 'Android\Sdk')) | Where-Object { $_ }){
    if(Test-Path $p){ return $p }
  }
  return $null
}
function Resolve-Python3 {
  $python=Get-Command python -ErrorAction SilentlyContinue
  if($python){
    try {
      & $python.Source -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'
      if($LASTEXITCODE -eq 0){ return [pscustomobject]@{Exe=$python.Source;PrefixArgs=@()} }
    } catch {}
  }
  $py=Get-Command py -ErrorAction SilentlyContinue
  if($py){
    try {
      & $py.Source -3 -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'
      if($LASTEXITCODE -eq 0){ return [pscustomobject]@{Exe=$py.Source;PrefixArgs=@('-3')} }
    } catch {}
  }
  return $null
}
function Test-Java17Plus([string]$JavaExe){
  if(-not $JavaExe -or -not (Test-Path $JavaExe)){ return $false }
  try {
    $out=@(& $JavaExe -XshowSettings:properties -version 2>&1)
    $line=@($out | Select-String -Pattern '^\s*java\.specification\.version\s*=\s*(.+)\s*$' | Select-Object -First 1)
    if(-not $line){ return $false }
    $m=[regex]::Match($line.Line,'=\s*([0-9]+)')
    return $m.Success -and ([int]$m.Groups[1].Value -ge 17)
  } catch { return $false }
}
function Resolve-Java17 {
  $java=Get-Command java -ErrorAction SilentlyContinue
  if($java -and (Test-Java17Plus $java.Source)){ return $java.Source }
  foreach($p in @(
    (Join-Path $env:ProgramFiles 'Android\Android Studio\jbr\bin\java.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Android Studio\jbr\bin\java.exe'),
    (Join-Path $env:LOCALAPPDATA 'RamzorSOS\PortableJDK17\bin\java.exe')
  )){
    if($p -and (Test-Java17Plus $p)){ return $p }
  }
  return $null
}
function Install-PortableJava17 {
  $Owned=Join-Path $env:LOCALAPPDATA 'RamzorSOS\PortableJDK17'
  $OwnedJava=Join-Path $Owned 'bin\java.exe'
  if(Test-Java17Plus $OwnedJava){ return $OwnedJava }
  $Url='https://aka.ms/download-jdk/microsoft-jdk-17-windows-x64.zip'
  $ShaUrl=$Url + '.sha256sum.txt'
  $Temp=Join-Path $env:TEMP ('sos-api36-jdk17-' + $PID)
  $Zip=Join-Path $Temp 'jdk17.zip'
  $ShaFile=Join-Path $Temp 'jdk17.sha256.txt'
  $Extract=Join-Path $Temp 'extract'
  $Log=Join-Path $Out 'API36_JAVA17_REPAIR.log'
  try {
    New-Item -ItemType Directory -Force -Path $Temp,$Extract | Out-Null
    Invoke-WebRequest -Uri $Url -OutFile $Zip -UseBasicParsing
    Invoke-WebRequest -Uri $ShaUrl -OutFile $ShaFile -UseBasicParsing
    $match=[regex]::Match((Get-Content -Raw -LiteralPath $ShaFile),'(?i)\b[0-9a-f]{64}\b')
    if(-not $match.Success){ throw 'Microsoft checksum file did not contain SHA256.' }
    $expected=$match.Value.ToLowerInvariant()
    $actual=(Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash.ToLowerInvariant()
    @("url=$Url","expected_sha256=$expected","actual_sha256=$actual") | Set-Content -LiteralPath $Log -Encoding UTF8
    if($actual -ne $expected){ throw 'Portable JDK SHA256 mismatch.' }
    Expand-Archive -LiteralPath $Zip -DestinationPath $Extract -Force
    $java=Get-ChildItem -LiteralPath $Extract -Recurse -Filter java.exe -File | Where-Object { $_.FullName -match '\\bin\\java\.exe
    if(-not $java){ throw 'Portable JDK contains no bin\java.exe.' }
    $home=Split-Path (Split-Path $java.FullName -Parent) -Parent
    if(Test-Path $Owned){ Remove-Item -LiteralPath $Owned -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Split-Path $Owned -Parent) | Out-Null
    Move-Item -LiteralPath $home -Destination $Owned
    if(-not (Test-Java17Plus $OwnedJava)){ throw 'Portable Java 17 validation failed after extraction.' }
    Add-Content -LiteralPath $Log -Value 'result=PASS'
    return $OwnedJava
  } catch {
    try { Add-Content -LiteralPath $Log -Value ('error=' + $_.Exception.Message) } catch {}
    return $null
  } finally {
    if(Test-Path $Temp){ Remove-Item -LiteralPath $Temp -Recurse -Force -ErrorAction SilentlyContinue }
  }
}
function Resolve-CommandLineTool([string]$Sdk,[string]$Name){
  foreach($candidate in @(
    (Join-Path $Sdk ("cmdline-tools\latest\bin\"+$Name)),
    (Join-Path $Sdk ("cmdline-tools\sos-current-15859902\bin\"+$Name))
  )){
    if(Test-Path $candidate){ return $candidate }
  }
  $root=Join-Path $Sdk 'cmdline-tools'
  if(-not (Test-Path $root)){ return $null }
  $all=Get-ChildItem $root -Recurse -Filter $Name -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTimeUtc -Descending
  if($all){ return $all[0].FullName }
  return $null
}
function Install-CurrentCommandLineTools([string]$Sdk){
  $Owned=Join-Path $Sdk 'cmdline-tools\sos-current-15859902'
  $SdkManager=Join-Path $Owned 'bin\sdkmanager.bat'
  if(Test-Path $SdkManager){ return }
  $Url='https://dl.google.com/android/repository/commandlinetools-win-15859902_latest.zip'
  $Expected='90ae805d20434428bffcb699c290860f19bb5f66a67e6b330067e3de801fb04a'
  $Temp=Join-Path $env:TEMP ('sos-api36-cmdline-' + $PID)
  $Zip=Join-Path $Temp 'cmdline.zip'
  $Extract=Join-Path $Temp 'extract'
  $Log=Join-Path $Out 'API36_CMDLINE_TOOLS_REPAIR.log'
  try {
    New-Item -ItemType Directory -Force -Path $Temp,$Extract | Out-Null
    Invoke-WebRequest -Uri $Url -OutFile $Zip -UseBasicParsing
    $actual=(Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash.ToLowerInvariant()
    @("url=$Url","expected_sha256=$Expected","actual_sha256=$actual") | Set-Content -LiteralPath $Log -Encoding UTF8
    if($actual -ne $Expected){ throw 'Command-Line Tools SHA256 mismatch.' }
    Expand-Archive -LiteralPath $Zip -DestinationPath $Extract -Force
    $payload=Join-Path $Extract 'cmdline-tools'
    if(-not (Test-Path (Join-Path $payload 'bin\sdkmanager.bat'))){ throw 'Unexpected Command-Line Tools archive layout.' }
    if(Test-Path $Owned){ Remove-Item -LiteralPath $Owned -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Split-Path $Owned -Parent) | Out-Null
    Move-Item -LiteralPath $payload -Destination $Owned
    Add-Content -LiteralPath $Log -Value 'result=PASS'
  } finally {
    if(Test-Path $Temp){ Remove-Item -LiteralPath $Temp -Recurse -Force -ErrorAction SilentlyContinue }
  }
}

if(-not (Test-Path -LiteralPath $P5Dir)){ Fail "P5 evidence directory missing: $P5Dir" 3 }
if(-not (Test-Path -LiteralPath $Apk)){ Fail "APK missing: $Apk" 4 }
$actual=(Get-FileHash -LiteralPath $Apk -Algorithm SHA256).Hash.ToLowerInvariant()
if($actual -ne $ApkSha){ Fail "APK identity mismatch: $actual" 5 }

$Bash=@("$env:ProgramFiles\Git\bin\bash.exe","$env:ProgramFiles\Git\usr\bin\bash.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if(-not $Bash){ Fail 'Git Bash is required.' 6 }
$Cygpath=Join-Path (Split-Path $Bash -Parent) 'cygpath.exe'
if(-not (Test-Path $Cygpath)){ $Cygpath=Join-Path (Split-Path (Split-Path $Bash -Parent) -Parent) 'usr\bin\cygpath.exe' }
if(-not (Test-Path $Cygpath)){ Fail 'cygpath.exe missing.' 7 }

$P5Receipt=Join-Path $P5Dir 'P5_RECEIPT.json'
if(-not (Test-Path $P5Receipt)){ Fail 'P5 receipt missing.' 8 }
$repoPosix=(& $Cygpath -u $RepoRoot).Trim()
$p5ReceiptPosix=(& $Cygpath -u (Resolve-Path $P5Receipt).Path).Trim()
& $Bash -lc "cd '$repoPosix' && bash ci/p5_receipt_contract_check.sh '$p5ReceiptPosix'"
if($LASTEXITCODE -ne 0){ Fail 'Canonical P5 prerequisite rejected.' 9 }

$Sdk=Resolve-AndroidHome
if(-not $Sdk){ Fail 'Android SDK not found.' 10 }
$env:ANDROID_HOME=$Sdk
$env:ANDROID_SDK_ROOT=$Sdk
Install-CurrentCommandLineTools $Sdk
$SdkManager=Resolve-CommandLineTool $Sdk 'sdkmanager.bat'
$AvdManager=Resolve-CommandLineTool $Sdk 'avdmanager.bat'
if(-not $SdkManager -or -not $AvdManager){ Fail 'sdkmanager/avdmanager unavailable.' 11 }

$Java=Resolve-Java17
if(-not $Java){ $Java=Install-PortableJava17 }
if(-not $Java){ Fail 'Java 17+ unavailable for Android SDK/AVD tools.' 12 }
$javaHome=Split-Path (Split-Path $Java -Parent) -Parent
$env:JAVA_HOME=$javaHome
$env:Path="$(Split-Path $Java -Parent);$env:Path"

$License=Join-Path $Sdk 'licenses\android-sdk-license'
if(-not (Test-Path $License)){ Fail 'Existing Android SDK license state missing; automatic license acceptance is forbidden.' 13 }

$Adb=Join-Path $Sdk 'platform-tools\adb.exe'
$Emulator=Join-Path $Sdk 'emulator\emulator.exe'
$ImageXml=Join-Path $Sdk 'system-images\android-36\google_apis_playstore\x86_64\package.xml'
if(-not (Test-Path $ImageXml)){
  Write-Host 'Installing API36 Google Play x86_64 system image using existing SDK license state...' -ForegroundColor Cyan
  & $SdkManager --verbose 'platform-tools' 'emulator' $Image 2>&1 | Tee-Object -FilePath (Join-Path $Out 'API36_SDKMANAGER_INSTALL.log')
  if($LASTEXITCODE -ne 0){ Fail 'API36 SDK package installation failed.' 14 }
}
foreach($path in @($Adb,$Emulator,$ImageXml)){ if(-not (Test-Path $path)){ Fail "API36 SDK component missing: $path" 15 } }

$accel=@(& $Emulator -accel-check 2>&1)
$accel | Set-Content -LiteralPath (Join-Path $Out 'API36_EMULATOR_ACCEL_CHECK.txt') -Encoding UTF8
if($LASTEXITCODE -ne 0){ Fail 'Hardware acceleration is unavailable; software-emulated API36 is rejected.' 16 }

$AvdHome=Join-Path $env:LOCALAPPDATA 'RamzorSOS\Api36Avd'
New-Item -ItemType Directory -Force -Path $AvdHome | Out-Null
$env:ANDROID_AVD_HOME=$AvdHome
$AvdName='SOS_API36_COMPAT_EXACT'
$Config=Join-Path $AvdHome "$AvdName.avd\config.ini"
if(Test-Path $Config){
  $cfg=(Get-Content -Raw -LiteralPath $Config) -replace '/','\'
  if($cfg -notmatch [regex]::Escape($ImageToken)){
    & $AvdManager delete avd --name $AvdName | Out-Null
  }
}
if(-not (Test-Path $Config)){
  'no' | & $AvdManager create avd --force --name $AvdName --package $Image --device 'pixel_6'
  if($LASTEXITCODE -ne 0){ Fail 'API36 AVD creation failed.' 17 }
}
if(-not (Test-Path $Config)){ Fail 'API36 AVD config missing.' 18 }
$cfg=(Get-Content -Raw -LiteralPath $Config) -replace '/','\'
if($cfg -notmatch [regex]::Escape($ImageToken)){ Fail 'API36 AVD is not bound to exact Android 16 Google Play x86_64 image.' 19 }

$port=$null
for($p=5682;$p -le 5780;$p+=2){
  if(-not ((& $Adb devices) -match "emulator-$p\s")){ $port=$p; break }
}
if(-not $port){ Fail 'No free emulator port found.' 20 }
$Serial="emulator-$port"
$emu=$null
$PythonShimDir=$null
try {
  $args=@('-avd',$AvdName,'-port',"$port",'-no-snapshot','-wipe-data','-no-window','-no-audio','-no-boot-anim','-gpu','swiftshader_indirect','-accel','on')
  $emu=Start-Process -FilePath $Emulator -ArgumentList $args -PassThru -WindowStyle Hidden
  $deadline=(Get-Date).AddMinutes(4)
  $booted=$false
  while((Get-Date) -lt $deadline){
    Start-Sleep -Seconds 2
    $state=(& $Adb -s $Serial get-state 2>$null | Out-String).Trim()
    if($state -eq 'device'){
      $boot=(& $Adb -s $Serial shell getprop sys.boot_completed 2>$null | Out-String).Trim()
      if($boot -eq '1'){ $booted=$true; break }
    }
  }
  if(-not $booted){ Fail 'API36 emulator did not complete boot within 4 minutes.' 21 }

  $Python=Resolve-Python3
  if(-not $Python){ Fail 'Python 3 unavailable for API36 harness.' 22 }
  $PythonShimDir=Join-Path $env:TEMP ('sos-api36-python3-' + $PID)
  New-Item -ItemType Directory -Force -Path $PythonShimDir | Out-Null
  $shim=Join-Path $PythonShimDir 'python3.cmd'
  $nl=[Environment]::NewLine
  if($Python.PrefixArgs.Count -gt 0){
    [IO.File]::WriteAllText($shim,('@echo off'+$nl+'"'+$Python.Exe+'" -3 %*'+$nl),[Text.ASCIIEncoding]::new())
  } else {
    [IO.File]::WriteAllText($shim,('@echo off'+$nl+'"'+$Python.Exe+'" %*'+$nl),[Text.ASCIIEncoding]::new())
  }

  $p5Posix=(& $Cygpath -u (Resolve-Path $P5Dir).Path).Trim()
  $apkPosix=(& $Cygpath -u (Resolve-Path $Apk).Path).Trim()
  $outPosix=(& $Cygpath -u $Out).Trim()
  $shimPosix=(& $Cygpath -u $PythonShimDir).Trim()
  $sdkPlatformPosix=(& $Cygpath -u (Join-Path $Sdk 'platform-tools')).Trim()
  $dollar=[char]36
  $cmd="cd '$repoPosix' && export ANDROID_SERIAL='$Serial' && export PATH='$shimPosix:$sdkPlatformPosix':"+$dollar+"PATH && bash ci/api36_same_apk_from_p5.sh '$p5Posix' '$apkPosix' '$outPosix'"
  & $Bash -lc $cmd
  if($LASTEXITCODE -ne 0){ Fail 'API36 same-APK runtime harness failed.' 23 }

  Write-Host "API36 AUTOMATED RUNTIME READY: $Out" -ForegroundColor Green
  Write-Host 'Persisting API36 runtime/visual evidence to a dedicated GitHub evidence branch...' -ForegroundColor Cyan
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $RepoRoot 'tools\persist_api36_runtime_evidence.ps1') -EvidenceDir $Out -ExitCode 0
  if($LASTEXITCODE -ne 0){
    Fail 'API36 runtime passed, but durable evidence persistence failed; no API36 PASS may be claimed.' 24
  }
  Write-Host 'Visual review remains REVIEW_REQUIRED; no API36 PASS is claimed yet.' -ForegroundColor Yellow
  exit 0
}
finally {
  if($Serial){ & $Adb -s $Serial emu kill *> $null }
  if($emu -and -not $emu.HasExited){ try { $emu.Kill() } catch {} }
  if($PythonShimDir -and (Test-Path $PythonShimDir)){ Remove-Item -LiteralPath $PythonShimDir -Recurse -Force -ErrorAction SilentlyContinue }
  try { Stop-Transcript | Out-Null } catch {}
}
 } | Select-Object -First 1
    if(-not $java){ throw 'Portable JDK contains no bin\java.exe.' }
    $home=Split-Path (Split-Path $java.FullName -Parent) -Parent
    if(Test-Path $Owned){ Remove-Item -LiteralPath $Owned -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Split-Path $Owned -Parent) | Out-Null
    Move-Item -LiteralPath $home -Destination $Owned
    if(-not (Test-Java17Plus $OwnedJava)){ throw 'Portable Java 17 validation failed after extraction.' }
    Add-Content -LiteralPath $Log -Value 'result=PASS'
    return $OwnedJava
  } catch {
    try { Add-Content -LiteralPath $Log -Value ('error=' + $_.Exception.Message) } catch {}
    return $null
  } finally {
    if(Test-Path $Temp){ Remove-Item -LiteralPath $Temp -Recurse -Force -ErrorAction SilentlyContinue }
  }
}
function Resolve-CommandLineTool([string]$Sdk,[string]$Name){
  foreach($candidate in @(
    (Join-Path $Sdk ("cmdline-tools\latest\bin\"+$Name)),
    (Join-Path $Sdk ("cmdline-tools\sos-current-15859902\bin\"+$Name))
  )){
    if(Test-Path $candidate){ return $candidate }
  }
  $root=Join-Path $Sdk 'cmdline-tools'
  if(-not (Test-Path $root)){ return $null }
  $all=Get-ChildItem $root -Recurse -Filter $Name -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTimeUtc -Descending
  if($all){ return $all[0].FullName }
  return $null
}
function Install-CurrentCommandLineTools([string]$Sdk){
  $Owned=Join-Path $Sdk 'cmdline-tools\sos-current-15859902'
  $SdkManager=Join-Path $Owned 'bin\sdkmanager.bat'
  if(Test-Path $SdkManager){ return }
  $Url='https://dl.google.com/android/repository/commandlinetools-win-15859902_latest.zip'
  $Expected='90ae805d20434428bffcb699c290860f19bb5f66a67e6b330067e3de801fb04a'
  $Temp=Join-Path $env:TEMP ('sos-api36-cmdline-' + $PID)
  $Zip=Join-Path $Temp 'cmdline.zip'
  $Extract=Join-Path $Temp 'extract'
  $Log=Join-Path $Out 'API36_CMDLINE_TOOLS_REPAIR.log'
  try {
    New-Item -ItemType Directory -Force -Path $Temp,$Extract | Out-Null
    Invoke-WebRequest -Uri $Url -OutFile $Zip -UseBasicParsing
    $actual=(Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash.ToLowerInvariant()
    @("url=$Url","expected_sha256=$Expected","actual_sha256=$actual") | Set-Content -LiteralPath $Log -Encoding UTF8
    if($actual -ne $Expected){ throw 'Command-Line Tools SHA256 mismatch.' }
    Expand-Archive -LiteralPath $Zip -DestinationPath $Extract -Force
    $payload=Join-Path $Extract 'cmdline-tools'
    if(-not (Test-Path (Join-Path $payload 'bin\sdkmanager.bat'))){ throw 'Unexpected Command-Line Tools archive layout.' }
    if(Test-Path $Owned){ Remove-Item -LiteralPath $Owned -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Split-Path $Owned -Parent) | Out-Null
    Move-Item -LiteralPath $payload -Destination $Owned
    Add-Content -LiteralPath $Log -Value 'result=PASS'
  } finally {
    if(Test-Path $Temp){ Remove-Item -LiteralPath $Temp -Recurse -Force -ErrorAction SilentlyContinue }
  }
}

if(-not (Test-Path -LiteralPath $P5Dir)){ Fail "P5 evidence directory missing: $P5Dir" 3 }
if(-not (Test-Path -LiteralPath $Apk)){ Fail "APK missing: $Apk" 4 }
$actual=(Get-FileHash -LiteralPath $Apk -Algorithm SHA256).Hash.ToLowerInvariant()
if($actual -ne $ApkSha){ Fail "APK identity mismatch: $actual" 5 }

$Bash=@("$env:ProgramFiles\Git\bin\bash.exe","$env:ProgramFiles\Git\usr\bin\bash.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if(-not $Bash){ Fail 'Git Bash is required.' 6 }
$Cygpath=Join-Path (Split-Path $Bash -Parent) 'cygpath.exe'
if(-not (Test-Path $Cygpath)){ $Cygpath=Join-Path (Split-Path (Split-Path $Bash -Parent) -Parent) 'usr\bin\cygpath.exe' }
if(-not (Test-Path $Cygpath)){ Fail 'cygpath.exe missing.' 7 }

$P5Receipt=Join-Path $P5Dir 'P5_RECEIPT.json'
if(-not (Test-Path $P5Receipt)){ Fail 'P5 receipt missing.' 8 }
$repoPosix=(& $Cygpath -u $RepoRoot).Trim()
$p5ReceiptPosix=(& $Cygpath -u (Resolve-Path $P5Receipt).Path).Trim()
& $Bash -lc "cd '$repoPosix' && bash ci/p5_receipt_contract_check.sh '$p5ReceiptPosix'"
if($LASTEXITCODE -ne 0){ Fail 'Canonical P5 prerequisite rejected.' 9 }

$Sdk=Resolve-AndroidHome
if(-not $Sdk){ Fail 'Android SDK not found.' 10 }
$env:ANDROID_HOME=$Sdk
$env:ANDROID_SDK_ROOT=$Sdk
Install-CurrentCommandLineTools $Sdk
$SdkManager=Resolve-CommandLineTool $Sdk 'sdkmanager.bat'
$AvdManager=Resolve-CommandLineTool $Sdk 'avdmanager.bat'
if(-not $SdkManager -or -not $AvdManager){ Fail 'sdkmanager/avdmanager unavailable.' 11 }

$Java=Resolve-Java17
if(-not $Java){ $Java=Install-PortableJava17 }
if(-not $Java){ Fail 'Java 17+ unavailable for Android SDK/AVD tools.' 12 }
$javaHome=Split-Path (Split-Path $Java -Parent) -Parent
$env:JAVA_HOME=$javaHome
$env:Path="$(Split-Path $Java -Parent);$env:Path"

$License=Join-Path $Sdk 'licenses\android-sdk-license'
if(-not (Test-Path $License)){ Fail 'Existing Android SDK license state missing; automatic license acceptance is forbidden.' 13 }

$Adb=Join-Path $Sdk 'platform-tools\adb.exe'
$Emulator=Join-Path $Sdk 'emulator\emulator.exe'
$ImageXml=Join-Path $Sdk 'system-images\android-36\google_apis_playstore\x86_64\package.xml'
if(-not (Test-Path $ImageXml)){
  Write-Host 'Installing API36 Google Play x86_64 system image using existing SDK license state...' -ForegroundColor Cyan
  & $SdkManager --verbose 'platform-tools' 'emulator' $Image 2>&1 | Tee-Object -FilePath (Join-Path $Out 'API36_SDKMANAGER_INSTALL.log')
  if($LASTEXITCODE -ne 0){ Fail 'API36 SDK package installation failed.' 14 }
}
foreach($path in @($Adb,$Emulator,$ImageXml)){ if(-not (Test-Path $path)){ Fail "API36 SDK component missing: $path" 15 } }

$accel=@(& $Emulator -accel-check 2>&1)
$accel | Set-Content -LiteralPath (Join-Path $Out 'API36_EMULATOR_ACCEL_CHECK.txt') -Encoding UTF8
if($LASTEXITCODE -ne 0){ Fail 'Hardware acceleration is unavailable; software-emulated API36 is rejected.' 16 }

$AvdHome=Join-Path $env:LOCALAPPDATA 'RamzorSOS\Api36Avd'
New-Item -ItemType Directory -Force -Path $AvdHome | Out-Null
$env:ANDROID_AVD_HOME=$AvdHome
$AvdName='SOS_API36_COMPAT_EXACT'
$Config=Join-Path $AvdHome "$AvdName.avd\config.ini"
if(Test-Path $Config){
  $cfg=(Get-Content -Raw -LiteralPath $Config) -replace '/','\'
  if($cfg -notmatch [regex]::Escape($ImageToken)){
    & $AvdManager delete avd --name $AvdName | Out-Null
  }
}
if(-not (Test-Path $Config)){
  'no' | & $AvdManager create avd --force --name $AvdName --package $Image --device 'pixel_6'
  if($LASTEXITCODE -ne 0){ Fail 'API36 AVD creation failed.' 17 }
}
if(-not (Test-Path $Config)){ Fail 'API36 AVD config missing.' 18 }
$cfg=(Get-Content -Raw -LiteralPath $Config) -replace '/','\'
if($cfg -notmatch [regex]::Escape($ImageToken)){ Fail 'API36 AVD is not bound to exact Android 16 Google Play x86_64 image.' 19 }

$port=$null
for($p=5682;$p -le 5780;$p+=2){
  if(-not ((& $Adb devices) -match "emulator-$p\s")){ $port=$p; break }
}
if(-not $port){ Fail 'No free emulator port found.' 20 }
$Serial="emulator-$port"
$emu=$null
$PythonShimDir=$null
try {
  $args=@('-avd',$AvdName,'-port',"$port",'-no-snapshot','-wipe-data','-no-window','-no-audio','-no-boot-anim','-gpu','swiftshader_indirect','-accel','on')
  $emu=Start-Process -FilePath $Emulator -ArgumentList $args -PassThru -WindowStyle Hidden
  $deadline=(Get-Date).AddMinutes(4)
  $booted=$false
  while((Get-Date) -lt $deadline){
    Start-Sleep -Seconds 2
    $state=(& $Adb -s $Serial get-state 2>$null | Out-String).Trim()
    if($state -eq 'device'){
      $boot=(& $Adb -s $Serial shell getprop sys.boot_completed 2>$null | Out-String).Trim()
      if($boot -eq '1'){ $booted=$true; break }
    }
  }
  if(-not $booted){ Fail 'API36 emulator did not complete boot within 4 minutes.' 21 }

  $Python=Resolve-Python3
  if(-not $Python){ Fail 'Python 3 unavailable for API36 harness.' 22 }
  $PythonShimDir=Join-Path $env:TEMP ('sos-api36-python3-' + $PID)
  New-Item -ItemType Directory -Force -Path $PythonShimDir | Out-Null
  $shim=Join-Path $PythonShimDir 'python3.cmd'
  $nl=[Environment]::NewLine
  if($Python.PrefixArgs.Count -gt 0){
    [IO.File]::WriteAllText($shim,('@echo off'+$nl+'"'+$Python.Exe+'" -3 %*'+$nl),[Text.ASCIIEncoding]::new())
  } else {
    [IO.File]::WriteAllText($shim,('@echo off'+$nl+'"'+$Python.Exe+'" %*'+$nl),[Text.ASCIIEncoding]::new())
  }

  $p5Posix=(& $Cygpath -u (Resolve-Path $P5Dir).Path).Trim()
  $apkPosix=(& $Cygpath -u (Resolve-Path $Apk).Path).Trim()
  $outPosix=(& $Cygpath -u $Out).Trim()
  $shimPosix=(& $Cygpath -u $PythonShimDir).Trim()
  $sdkPlatformPosix=(& $Cygpath -u (Join-Path $Sdk 'platform-tools')).Trim()
  $dollar=[char]36
  $cmd="cd '$repoPosix' && export ANDROID_SERIAL='$Serial' && export PATH='$shimPosix:$sdkPlatformPosix':"+$dollar+"PATH && bash ci/api36_same_apk_from_p5.sh '$p5Posix' '$apkPosix' '$outPosix'"
  & $Bash -lc $cmd
  if($LASTEXITCODE -ne 0){ Fail 'API36 same-APK runtime harness failed.' 23 }

  Write-Host "API36 AUTOMATED RUNTIME READY: $Out" -ForegroundColor Green
  Write-Host 'Persisting API36 runtime/visual evidence to a dedicated GitHub evidence branch...' -ForegroundColor Cyan
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $RepoRoot 'tools\persist_api36_runtime_evidence.ps1') -EvidenceDir $Out -ExitCode 0
  if($LASTEXITCODE -ne 0){
    Fail 'API36 runtime passed, but durable evidence persistence failed; no API36 PASS may be claimed.' 24
  }
  Write-Host 'Visual review remains REVIEW_REQUIRED; no API36 PASS is claimed yet.' -ForegroundColor Yellow
  exit 0
}
finally {
  if($Serial){ & $Adb -s $Serial emu kill *> $null }
  if($emu -and -not $emu.HasExited){ try { $emu.Kill() } catch {} }
  if($PythonShimDir -and (Test-Path $PythonShimDir)){ Remove-Item -LiteralPath $PythonShimDir -Recurse -Force -ErrorAction SilentlyContinue }
  try { Stop-Transcript | Out-Null } catch {}
}
