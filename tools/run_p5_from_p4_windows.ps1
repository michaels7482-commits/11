param(
  [string]$AvdName = 'sos-api35-p5'
)

$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'

$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

$RcSha='af6f71cc14e8721022f0e1aa442d11b9b4d52223'
$ApkSha='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'
$ArtifactBranch="artifacts/sos-local-p4-$RcSha"
$EvidenceBranch="evidence/sos-p4-independent-$RcSha"
$EvidencePath="evidence/p4/$RcSha/P4_INDEPENDENT_RECEIPT.json"

$RunStartedUtc=$null
foreach($candidate in @($env:SOS_P5_RUN_STARTED_UTC,$env:P5_RUN_STARTED_UTC)){
  if([string]::IsNullOrWhiteSpace($candidate)){ continue }
  try {
    $RunStartedUtc=[DateTime]::Parse($candidate).ToUniversalTime().ToString('o')
    break
  } catch {}
}
if(-not $RunStartedUtc){ $RunStartedUtc=[DateTime]::UtcNow.ToString('o') }
$env:SOS_P5_RUN_STARTED_UTC=$RunStartedUtc

$Stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$OutBase=if($env:SOS_P5_OUT_ROOT){$env:SOS_P5_OUT_ROOT}else{Join-Path $env:USERPROFILE 'LO_MEHAKIM_SOS_OUTPUT'}
$OutRoot=Join-Path $OutBase "P5-$Stamp"
$P4=Join-Path $OutRoot 'p4'
$P5=Join-Path $OutRoot 'p5'
New-Item -ItemType Directory -Force -Path $P4,$P5 | Out-Null
try {
  Start-Transcript -Path (Join-Path $OutRoot 'P5_WINDOWS_TRANSCRIPT.log') -Force | Out-Null
} catch {
  Write-Host "P5_TRANSCRIPT_WARN: $($_.Exception.Message)" -ForegroundColor Yellow
}

function Fail([string]$Message,[int]$Code=1) {
  try {
    if($P5){
      New-Item -ItemType Directory -Force -Path $P5 | Out-Null
      @(
        "result=FAIL",
        "exit_code=$Code",
        "message=$Message",
        "utc=$([DateTime]::UtcNow.ToString('o'))",
        "controller=$((& git rev-parse HEAD 2>$null) | Out-String).Trim()"
      ) | Set-Content -LiteralPath (Join-Path $P5 'P5_FAILURE.txt') -Encoding UTF8
    }
  } catch {
    Write-Host "P5_FAILURE_RECORD_WARN: $($_.Exception.Message)" -ForegroundColor Yellow
  }
  Write-Host "P5_LOCAL_FAIL: $Message" -ForegroundColor Red
  exit $Code
}
function Resolve-AndroidHome {
  foreach($p in @($env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,(Join-Path $env:LOCALAPPDATA 'Android\Sdk')) | Where-Object { $_ }) {
    if(Test-Path $p){ return $p }
  }
  return $null
}
function Require([string]$Command,[string]$Hint) {
  if(-not (Get-Command $Command -ErrorAction SilentlyContinue)){ Fail "$Command missing. $Hint" 20 }
}
function Resolve-Python3 {
  $python=Get-Command python -ErrorAction SilentlyContinue
  if($python){
    try {
      & $python.Source -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'
      if($LASTEXITCODE -eq 0){
        return [pscustomobject]@{ Exe=$python.Source; PrefixArgs=@(); Label='python' }
      }
    } catch {}
  }
  $py=Get-Command py -ErrorAction SilentlyContinue
  if($py){
    try {
      & $py.Source -3 -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'
      if($LASTEXITCODE -eq 0){
        return [pscustomobject]@{ Exe=$py.Source; PrefixArgs=@('-3'); Label='py -3' }
      }
    } catch {}
  }
  return $null
}
function Resolve-CommandLineTool([string]$Sdk,[string]$ToolName) {
  $latest=Join-Path $Sdk ("cmdline-tools\latest\bin\" + $ToolName)
  if(Test-Path $latest){ return $latest }

  $pinnedCurrent=Join-Path $Sdk ("cmdline-tools\sos-current-15859902\bin\" + $ToolName)
  if(Test-Path $pinnedCurrent){ return $pinnedCurrent }

  $root=Join-Path $Sdk 'cmdline-tools'
  if(-not (Test-Path $root)){ return $null }

  $candidates=Get-ChildItem $root -Recurse -Filter $ToolName -File -ErrorAction SilentlyContinue
  if(-not $candidates){ return $null }

  $ranked=@(
    foreach($f in $candidates){
      $versionDir=Split-Path (Split-Path $f.FullName -Parent) -Parent
      $versionName=Split-Path $versionDir -Leaf
      $parsed=$versionName -as [version]
      if(-not $parsed){ $parsed=[version]'0.0' }
      [pscustomobject]@{
        FullName=$f.FullName
        Version=$parsed
        LastWriteTimeUtc=$f.LastWriteTimeUtc
      }
    }
  )
  return ($ranked | Sort-Object Version,LastWriteTimeUtc -Descending | Select-Object -First 1 -ExpandProperty FullName)
}
function Resolve-SdkManager([string]$Sdk) {
  return Resolve-CommandLineTool $Sdk 'sdkmanager.bat'
}
function Resolve-AvdManager([string]$Sdk) {
  return Resolve-CommandLineTool $Sdk 'avdmanager.bat'
}
function Install-P5CurrentCommandLineTools([string]$Sdk,[string]$EvidenceDir) {
  $Owned=Join-Path $Sdk 'cmdline-tools\sos-current-15859902'
  $OwnedSdkManager=Join-Path $Owned 'bin\sdkmanager.bat'
  if(Test-Path $OwnedSdkManager){ return $OwnedSdkManager }

  # Current stable Windows Command-Line Tools published by Android Developers.
  # Pinned by archive ID and SHA-256 from the official download page.
  $Url='https://dl.google.com/android/repository/commandlinetools-win-15859902_latest.zip'
  $ExpectedSha256='90ae805d20434428bffcb699c290860f19bb5f66a67e6b330067e3de801fb04a'
  $TempRoot=Join-Path $env:TEMP ('sos-p5-cmdline-current-' + $PID)
  $Zip=Join-Path $TempRoot 'commandlinetools-win-15859902_latest.zip'
  $Extract=Join-Path $TempRoot 'extract'
  $Log=Join-Path $EvidenceDir 'CMDLINE_TOOLS_CURRENT_REPAIR.log'

  try {
    New-Item -ItemType Directory -Force -Path $TempRoot,$Extract | Out-Null
    @(
      "url=$Url",
      "expected_sha256=$ExpectedSha256",
      "destination=$Owned",
      'source=developer.android.com/studio current stable command-line tools',
      'license_policy=existing android-sdk-license only'
    ) | Set-Content -LiteralPath $Log -Encoding UTF8

    Write-Host 'Downloading current official Android Command-Line Tools for isolated P5 repair...' -ForegroundColor Cyan
    Invoke-WebRequest -Uri $Url -OutFile $Zip -UseBasicParsing
    if(-not (Test-Path $Zip)){ throw 'Current Command-Line Tools download did not create a ZIP.' }

    $ActualSha256=(Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash.ToLowerInvariant()
    Add-Content -LiteralPath $Log -Value "actual_sha256=$ActualSha256"
    if($ActualSha256 -ne $ExpectedSha256){ throw "Command-Line Tools SHA256 mismatch: $ActualSha256" }

    Expand-Archive -LiteralPath $Zip -DestinationPath $Extract -Force
    $Payload=Join-Path $Extract 'cmdline-tools'
    if(-not (Test-Path (Join-Path $Payload 'bin\sdkmanager.bat'))){
      throw 'Official current Command-Line Tools archive layout is unexpected.'
    }

    if(Test-Path $Owned){ Remove-Item -LiteralPath $Owned -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Split-Path $Owned -Parent) | Out-Null
    Move-Item -LiteralPath $Payload -Destination $Owned

    if(-not (Test-Path $OwnedSdkManager)){ throw 'Current Command-Line Tools repair did not produce sdkmanager.bat.' }
    Add-Content -LiteralPath $Log -Value 'result=PASS'
    return $OwnedSdkManager
  }
  catch {
    try {
      Add-Content -LiteralPath $Log -Value 'result=FAIL'
      Add-Content -LiteralPath $Log -Value ('error=' + $_.Exception.Message)
    } catch {}
    throw
  }
  finally {
    if(Test-Path $TempRoot){ Remove-Item -LiteralPath $TempRoot -Recurse -Force -ErrorAction SilentlyContinue }
  }
}
function Install-P5PortableJava17([string]$EvidenceDir) {
  $Owned=Join-Path $env:LOCALAPPDATA 'RamzorSOS\PortableJDK17'
  $OwnedJava=Join-Path $Owned 'bin\java.exe'
  $Log=Join-Path $EvidenceDir 'PORTABLE_JAVA17_REPAIR.log'
  if(Test-Path $OwnedJava){
    $env:JAVA_HOME=$Owned
    $env:Path="$(Join-Path $Owned 'bin');$env:Path"
    return [pscustomobject]@{ Java=$OwnedJava; Source='MICROSOFT_OPENJDK17_PORTABLE' }
  }

  $Url='https://aka.ms/download-jdk/microsoft-jdk-17-windows-x64.zip'
  $ShaUrl=$Url + '.sha256sum.txt'
  $TempRoot=Join-Path $env:TEMP ('sos-p5-jdk17-' + $PID)
  $Zip=Join-Path $TempRoot 'microsoft-jdk-17-windows-x64.zip'
  $ShaFile=Join-Path $TempRoot 'microsoft-jdk-17-windows-x64.zip.sha256sum.txt'
  $Extract=Join-Path $TempRoot 'extract'

  try {
    New-Item -ItemType Directory -Force -Path $TempRoot,$Extract | Out-Null
    @(
      "url=$Url",
      "checksum_url=$ShaUrl",
      "destination=$Owned",
      'source=Microsoft Build of OpenJDK 17 LTS portable ZIP',
      'admin_required=false'
    ) | Set-Content -LiteralPath $Log -Encoding UTF8

    Write-Host 'No usable Java found. Downloading portable Microsoft OpenJDK 17 LTS for sdkmanager only...' -ForegroundColor Cyan
    Invoke-WebRequest -Uri $Url -OutFile $Zip -UseBasicParsing
    Invoke-WebRequest -Uri $ShaUrl -OutFile $ShaFile -UseBasicParsing
    $shaText=Get-Content -Raw -LiteralPath $ShaFile
    $match=[regex]::Match($shaText,'(?i)\b[0-9a-f]{64}\b')
    if(-not $match.Success){ throw 'Microsoft OpenJDK checksum file did not contain SHA256.' }
    $ExpectedSha256=$match.Value.ToLowerInvariant()
    $ActualSha256=(Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash.ToLowerInvariant()
    Add-Content -LiteralPath $Log -Value "expected_sha256=$ExpectedSha256"
    Add-Content -LiteralPath $Log -Value "actual_sha256=$ActualSha256"
    if($ActualSha256 -ne $ExpectedSha256){ throw "Portable JDK SHA256 mismatch: $ActualSha256" }

    Expand-Archive -LiteralPath $Zip -DestinationPath $Extract -Force
    $java=Get-ChildItem -LiteralPath $Extract -Recurse -Filter java.exe -File -ErrorAction Stop |
      Where-Object { $_.FullName -match '\\bin\\java\.exe$' } |
      Select-Object -First 1
    if(-not $java){ throw 'Portable JDK archive contains no bin\java.exe.' }
    $javaHome=Split-Path (Split-Path $java.FullName -Parent) -Parent
    if(Test-Path $Owned){ Remove-Item -LiteralPath $Owned -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Split-Path $Owned -Parent) | Out-Null
    Move-Item -LiteralPath $javaHome -Destination $Owned
    if(-not (Test-Path $OwnedJava)){ throw 'Portable JDK extraction did not produce bin\java.exe.' }

    $env:JAVA_HOME=$Owned
    $env:Path="$(Join-Path $Owned 'bin');$env:Path"
    Add-Content -LiteralPath $Log -Value 'result=PASS'
    return [pscustomobject]@{ Java=$OwnedJava; Source='MICROSOFT_OPENJDK17_PORTABLE' }
  }
  catch {
    try {
      Add-Content -LiteralPath $Log -Value 'result=FAIL'
      Add-Content -LiteralPath $Log -Value ('error=' + $_.Exception.Message)
    } catch {}
    throw
  }
  finally {
    if(Test-Path $TempRoot){ Remove-Item -LiteralPath $TempRoot -Recurse -Force -ErrorAction SilentlyContinue }
  }
}
function Test-Java17Plus([string]$JavaExe) {
  if(-not $JavaExe -or -not (Test-Path $JavaExe)){ return $false }
  try {
    $out=@(& $JavaExe -XshowSettings:properties -version 2>&1)
    $line=@($out | Select-String -Pattern '^\s*java\.specification\.version\s*=\s*(.+)\s*$' | Select-Object -First 1)
    if(-not $line){ return $false }
    $m=[regex]::Match($line.Line,'=\s*([0-9]+)')
    if(-not $m.Success){ return $false }
    return ([int]$m.Groups[1].Value -ge 17)
  } catch {
    return $false
  }
}
function Resolve-SdkJava {
  $java=Get-Command java -ErrorAction SilentlyContinue
  if($java -and (Test-Java17Plus $java.Source)){
    return [pscustomobject]@{ Java=$java.Source; Source='PATH_JAVA17_PLUS' }
  }

  $candidates=@(
    (Join-Path $env:ProgramFiles 'Android\Android Studio\jbr\bin\java.exe'),
    (Join-Path $env:ProgramFiles 'Android\Android Studio\jre\bin\java.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Android Studio\jbr\bin\java.exe')
  ) | Where-Object { $_ -and (Test-Path $_) -and (Test-Java17Plus $_) }

  if($candidates.Count -gt 0){
    $javaExe=$candidates[0]
    $javaBin=Split-Path $javaExe -Parent
    $javaHome=Split-Path $javaBin -Parent
    $env:JAVA_HOME=$javaHome
    $env:Path="$javaBin;$env:Path"
    return [pscustomobject]@{ Java=$javaExe; Source='ANDROID_STUDIO_JBR' }
  }

  try {
    return Install-P5PortableJava17 $P5
  } catch {
    Write-Host "Portable Java 17 repair failed: $($_.Exception.Message)" -ForegroundColor Yellow
    return $null
  }
}

function Refresh-P5ProcessPath {
  $machine=[Environment]::GetEnvironmentVariable('Path','Machine')
  $user=[Environment]::GetEnvironmentVariable('Path','User')
  $parts=@($machine,$user,$env:Path) | Where-Object { $_ }
  $env:Path=($parts -join ';')
}
function Resolve-P5AndroidCli {
  $cmd=Get-Command android.exe -ErrorAction SilentlyContinue
  if(-not $cmd){ $cmd=Get-Command android -ErrorAction SilentlyContinue }
  if($cmd){ return $cmd.Source }

  $candidates=@(
    (Join-Path $env:LOCALAPPDATA 'AndroidCLI\android.exe'),
    (Join-Path $env:LOCALAPPDATA 'Android\cli\android.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\AndroidCLI\android.exe'),
    (Join-Path $env:USERPROFILE '.local\bin\android.exe')
  ) | Where-Object { $_ -and (Test-Path $_) }
  if($candidates.Count -gt 0){ return $candidates[0] }
  return $null
}
function Install-P5AndroidCliLocal([string]$EvidenceDir) {
  $existing=Resolve-P5AndroidCli
  if($existing){ return $existing }

  $curl=Get-Command curl.exe -ErrorAction SilentlyContinue
  if(-not $curl){ return $null }

  $TempRoot=Join-Path $env:TEMP ('sos-p5-android-cli-' + $PID)
  $Installer=Join-Path $TempRoot 'android-cli-install.cmd'
  $Log=Join-Path $EvidenceDir 'ANDROID_CLI_INSTALL.log'
  $Url='https://dl.google.com/android/cli/latest/windows_x86_64/install.cmd'

  try {
    New-Item -ItemType Directory -Force -Path $TempRoot | Out-Null
    @(
      "url=$Url",
      'install_scope=current_user',
      'admin_required=false',
      'download_method=curl.exe',
      'source=developer.android.com/tools/agents/android-cli/download'
    ) | Set-Content -LiteralPath $Log -Encoding UTF8

    & $curl.Source -fsSL $Url -o $Installer
    $curlCode=$LASTEXITCODE
    Add-Content -LiteralPath $Log -Value "curl_exit_code=$curlCode"
    if($curlCode -ne 0 -or -not (Test-Path $Installer)){ throw 'Official Android CLI install.cmd download failed.' }

    $installerSha=(Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash.ToLowerInvariant()
    Add-Content -LiteralPath $Log -Value "installer_sha256=$installerSha"

    $quoted='"' + $Installer + '"'
    & cmd.exe /d /s /c $quoted
    $installCode=$LASTEXITCODE
    Add-Content -LiteralPath $Log -Value "installer_exit_code=$installCode"
    if($installCode -ne 0){ throw "Official Android CLI local installer failed with exit code $installCode." }

    Refresh-P5ProcessPath
    $resolved=Resolve-P5AndroidCli
    if(-not $resolved){
      $resolved=Get-ChildItem -LiteralPath $env:LOCALAPPDATA -Filter android.exe -File -Recurse -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -match '(?i)AndroidCLI|Android[\/]cli' } |
        Select-Object -First 1 -ExpandProperty FullName
    }
    if(-not $resolved -or -not (Test-Path $resolved)){ throw 'Android CLI installer completed but android.exe could not be resolved.' }

    $version=@(& $resolved --no-metrics --version 2>&1)
    $versionCode=$LASTEXITCODE
    Add-Content -LiteralPath $Log -Value "android_cli=$resolved"
    Add-Content -LiteralPath $Log -Value "version_exit_code=$versionCode"
    $version | ForEach-Object { Add-Content -LiteralPath $Log -Value ("version=" + $_.ToString()) }
    if($versionCode -ne 0){ throw 'Installed Android CLI failed --version.' }

    Add-Content -LiteralPath $Log -Value 'result=PASS'
    return $resolved
  }
  catch {
    try {
      Add-Content -LiteralPath $Log -Value 'result=FAIL'
      Add-Content -LiteralPath $Log -Value ('error=' + $_.Exception.Message)
    } catch {}
    return $null
  }
  finally {
    if(Test-Path $TempRoot){ Remove-Item -LiteralPath $TempRoot -Recurse -Force -ErrorAction SilentlyContinue }
  }
}
function Try-P5AndroidCliSdkRepair([string]$Sdk,[string]$EvidenceDir,[string]$PackageId) {
  $Log=Join-Path $EvidenceDir 'ANDROID_CLI_SDK_REPAIR.log'
  $cli=Install-P5AndroidCliLocal $EvidenceDir
  if(-not $cli){
    @(
      'result=UNAVAILABLE',
      'reason=android_cli_not_resolved'
    ) | Set-Content -LiteralPath $Log -Encoding UTF8
    return $false
  }

  $SystemImagePackage='system-images/android-35/google_apis_playstore/x86_64'
  $argsPrefix=@("--sdk=$Sdk",'--no-metrics')

  try {
    $version=@(& $cli --no-metrics --version 2>&1)
    @(
      "android_cli=$cli",
      "sdk_root=$Sdk",
      "sdkmanager_package=$PackageId",
      "android_cli_system_image=$SystemImagePackage",
      "version_exit_code=$LASTEXITCODE"
    ) | Set-Content -LiteralPath $Log -Encoding UTF8
    $version | ForEach-Object { Add-Content -LiteralPath $Log -Value ("version=" + $_.ToString()) }

    $listOutput=@(& $cli @argsPrefix sdk list 'system-images/android-35/google_apis_playstore/x86_64|platform-tools|emulator' --all 2>&1)
    $listCode=$LASTEXITCODE
    Add-Content -LiteralPath $Log -Value "list_exit_code=$listCode"
    $listOutput | ForEach-Object { Add-Content -LiteralPath $Log -Value ("list=" + $_.ToString()) }
    if($listCode -ne 0){ return $false }

    $installOutput=@('N' | & $cli @argsPrefix sdk install 'platform-tools' 'emulator' $SystemImagePackage 2>&1)
    $installCode=$LASTEXITCODE
    Add-Content -LiteralPath $Log -Value "install_exit_code=$installCode"
    $installOutput | ForEach-Object { Add-Content -LiteralPath $Log -Value ("install=" + $_.ToString()) }
    if($installCode -ne 0){ return $false }

    $Adb=Join-Path $Sdk 'platform-tools\adb.exe'
    $Emulator=Join-Path $Sdk 'emulator\emulator.exe'
    $SystemImage=Join-Path $Sdk 'system-images\android-35\google_apis_playstore\x86_64\package.xml'
    $ok=(Test-Path $Adb) -and (Test-Path $Emulator) -and (Test-Path $SystemImage)
    Add-Content -LiteralPath $Log -Value ("components_present=" + $ok.ToString().ToLowerInvariant())
    if($ok){ Add-Content -LiteralPath $Log -Value 'result=PASS' } else { Add-Content -LiteralPath $Log -Value 'result=INCOMPLETE' }
    return $ok
  }
  catch {
    try {
      Add-Content -LiteralPath $Log -Value 'result=FAIL'
      Add-Content -LiteralPath $Log -Value ('error=' + $_.Exception.Message)
    } catch {}
    return $false
  }
}
function Repair-P5EmulatorToolchain([string]$Sdk) {
  $Adb=Join-Path $Sdk 'platform-tools\adb.exe'
  $Emulator=Join-Path $Sdk 'emulator\emulator.exe'
  $AvdManager=Resolve-AvdManager $Sdk
  $SystemImage=Join-Path $Sdk 'system-images\android-35\google_apis_playstore\x86_64\package.xml'
  $needRepair=(-not (Test-Path $Adb)) -or (-not (Test-Path $Emulator)) -or (-not $AvdManager) -or (-not (Test-Path $SystemImage))
  if(-not $needRepair){ return }

  $SdkManager=Resolve-SdkManager $Sdk
  $LicenseFile=Join-Path $Sdk 'licenses\android-sdk-license'
  if(-not (Test-Path $LicenseFile)){
    Fail 'P5 emulator components are missing and no existing Android SDK license state is available. No Android SDK license was accepted automatically.' 31
  }

  # First package-repair failover: Google's current native Android CLI.
  # It can install SDK packages without depending on Java. We still use the
  # classic emulator.exe/avdmanager acceptance path because android emulator is
  # currently disabled on Windows.
  Write-Host 'Trying Android CLI SDK repair before Java/sdkmanager fallback...' -ForegroundColor Cyan
  $AndroidCliRepairOk=Try-P5AndroidCliSdkRepair $Sdk $P5 'system-images;android-35;google_apis_playstore;x86_64'
  if($AndroidCliRepairOk){
    $AvdManager=Resolve-AvdManager $Sdk
    if(-not $AvdManager){
      try {
        [void](Install-P5CurrentCommandLineTools $Sdk $P5)
        $AvdManager=Resolve-AvdManager $Sdk
      } catch {}
    }
    $Adb=Join-Path $Sdk 'platform-tools\adb.exe'
    $Emulator=Join-Path $Sdk 'emulator\emulator.exe'
    $SystemImage=Join-Path $Sdk 'system-images\android-35\google_apis_playstore\x86_64\package.xml'
    if((Test-Path $Adb) -and (Test-Path $Emulator) -and $AvdManager -and (Test-Path $SystemImage)){
      Write-Host 'P5 Android CLI SDK repair PASS.' -ForegroundColor Green
      return
    }
  }

  if(-not $SdkManager){
    try {
      $SdkManager=Install-P5CurrentCommandLineTools $Sdk $P5
    } catch {
      Fail "Current checksum-pinned Android Command-Line Tools fallback failed: $($_.Exception.Message)" 32
    }
  }

  $SdkJava=Resolve-SdkJava
  if(-not $SdkJava){
    $RepairLog=Join-Path $P5 'SDKMANAGER_REPAIR.log'
    [IO.File]::WriteAllLines(
      $RepairLog,
      @(
        "sdkmanager=$SdkManager",
        "sdk_root=$Sdk",
        "java=NOT_FOUND",
        "JAVA_HOME=$env:JAVA_HOME",
        "classification=SDKMANAGER_JAVA_MISSING"
      ),
      [Text.UTF8Encoding]::new($false)
    )
    Fail "sdkmanager requires Java 17+, but no compatible PATH Java, Android Studio JBR, or verified portable OpenJDK fallback was available. Diagnostic evidence: $RepairLog" 32
  }

  Write-Host "P5 SDK Java: $($SdkJava.Java) [$($SdkJava.Source)]" -ForegroundColor Cyan
  Write-Host 'Diagnosing P5 emulator component availability before repair...' -ForegroundColor Cyan
  $RepairLog=Join-Path $P5 'SDKMANAGER_REPAIR.log'
  $PackageId='system-images;android-35;google_apis_playstore;x86_64'
  $Diag=@(
    "sdkmanager=$SdkManager",
    "sdk_root=$Sdk",
    "requested=platform-tools|emulator|$PackageId",
    "license_file=$LicenseFile"
  )

  $JavaCmd=Get-Command java -ErrorAction SilentlyContinue
  if($JavaCmd){
    # java -version writes normal version text to STDERR. Under Windows
    # PowerShell 5 + ErrorActionPreference=Stop that can surface as a
    # NativeCommandError even when java exits 0, aborting P5 before sdkmanager.
    $SavedErrorActionPreference=$ErrorActionPreference
    try {
      $ErrorActionPreference='Continue'
      $JavaInfo=@(& $JavaCmd.Source -version 2>&1)
      $JavaInfoExitCode=$LASTEXITCODE
    } finally {
      $ErrorActionPreference=$SavedErrorActionPreference
    }
    if($JavaInfoExitCode -ne 0){ Fail "Resolved Java failed -version with exit code $JavaInfoExitCode." 32 }
    $Diag += "java=$($JavaCmd.Source)"
    $Diag += "java_source=$($SdkJava.Source)"
    $Diag += "java_version_exit_code=$JavaInfoExitCode"
    $Diag += @($JavaInfo | ForEach-Object { "java_info=$($_.ToString())" })
  } else {
    $Diag += 'java=NOT_ON_PATH_AFTER_RESOLUTION'
    if($env:JAVA_HOME){ $Diag += "JAVA_HOME=$env:JAVA_HOME" }
  }

  try {
    $head=Invoke-WebRequest -Uri 'https://dl.google.com/android/repository/repository2-1.xml' -Method Head -UseBasicParsing -TimeoutSec 20
    $Diag += "google_repo_http=$([int]$head.StatusCode)"
  } catch {
    $Diag += "google_repo_http=ERROR"
    $Diag += "google_repo_error=$($_.Exception.Message)"
  }

  $SavedErrorActionPreference=$ErrorActionPreference
  try {
    $ErrorActionPreference='Continue'
    $ListOutput=@(& $SdkManager "--sdk_root=$Sdk" --list 2>&1)
    $ListCode=$LASTEXITCODE
  } finally {
    $ErrorActionPreference=$SavedErrorActionPreference
  }
  $PackageVisible=(@($ListOutput | Select-String -SimpleMatch $PackageId).Count -gt 0)
  $Diag += "list_exit_code=$ListCode"
  $Diag += "package_visible=$($PackageVisible.ToString().ToLowerInvariant())"
  $Diag += '--- SDKMANAGER --list ---'
  $Diag += @($ListOutput | ForEach-Object { $_.ToString() })

  if($ListCode -ne 0 -or -not $PackageVisible){
    $Diag += '--- FALLBACK CURRENT COMMAND-LINE TOOLS 15859902 ---'
    try {
      $FallbackSdkManager=Install-P5CurrentCommandLineTools $Sdk $P5
      $Diag += "fallback_sdkmanager=$FallbackSdkManager"
      $SdkManager=$FallbackSdkManager
      $SavedErrorActionPreference=$ErrorActionPreference
      try {
        $ErrorActionPreference='Continue'
        $ListOutput=@(& $SdkManager "--sdk_root=$Sdk" --list 2>&1)
        $ListCode=$LASTEXITCODE
      } finally {
        $ErrorActionPreference=$SavedErrorActionPreference
      }
      $PackageVisible=(@($ListOutput | Select-String -SimpleMatch $PackageId).Count -gt 0)
      $Diag += "fallback_list_exit_code=$ListCode"
      $Diag += "fallback_package_visible=$($PackageVisible.ToString().ToLowerInvariant())"
      $Diag += @($ListOutput | ForEach-Object { $_.ToString() })
    } catch {
      $Diag += "fallback_error=$($_.Exception.Message)"
    }
  }

  if($ListCode -ne 0 -or -not $PackageVisible){
    [IO.File]::WriteAllLines($RepairLog,$Diag,[Text.UTF8Encoding]::new($false))
    if($ListCode -ne 0){
      Fail "sdkmanager --list failed even after current checksum-pinned official Command-Line Tools fallback. Diagnostic evidence: $RepairLog" 32
    }
    Fail "Required API35 Google Play x86_64 package is not visible even after current checksum-pinned official Command-Line Tools fallback. Diagnostic evidence: $RepairLog" 32
  }

  Write-Host 'Repairing P5 emulator components using existing Android SDK license state only...' -ForegroundColor Cyan
  $SavedErrorActionPreference=$ErrorActionPreference
  try {
    $ErrorActionPreference='Continue'
    $RepairOutput=@('N' | & $SdkManager "--sdk_root=$Sdk" --verbose 'platform-tools' 'emulator' $PackageId 2>&1)
    $RepairCode=$LASTEXITCODE
  } finally {
    $ErrorActionPreference=$SavedErrorActionPreference
  }
  $Diag += '--- SDKMANAGER INSTALL ---'
  $Diag += "install_exit_code=$RepairCode"
  $Diag += @($RepairOutput | ForEach-Object { $_.ToString() })
  [IO.File]::WriteAllLines($RepairLog,$Diag,[Text.UTF8Encoding]::new($false))
  $RepairOutput | ForEach-Object { Write-Host $_ }
  if($RepairCode -ne 0){
    Fail "P5 emulator component repair failed. Diagnostic evidence: $RepairLog. No Android SDK license was accepted automatically." 32
  }

  $AvdManager=Resolve-AvdManager $Sdk
  foreach($p in @($Adb,$Emulator,$AvdManager,$SystemImage)){
    if(-not $p -or -not (Test-Path $p)){ Fail "P5 emulator repair completed but required component is still missing: $p" 33 }
  }
}
function CmdBinaryRedirect([string]$GitObject,[string]$Destination) {
  # cmd.exe performs the byte-preserving redirection. Build the command with
  # PowerShell's format operator; backslash is not a PowerShell quote escape.
  $command='git show "{0}" > "{1}"' -f $GitObject,$Destination
  & cmd.exe /d /s /c $command
  if($LASTEXITCODE -ne 0 -or -not (Test-Path $Destination)){ Fail "git extraction failed: $GitObject" 21 }
}
function GitTextUtf8NoBom([string]$GitObject,[string]$Destination) {
  $lines=@(& git show $GitObject)
  if($LASTEXITCODE -ne 0){ Fail "git text extraction failed: $GitObject" 25 }
  $text=($lines -join "`n") + "`n"
  [IO.File]::WriteAllText($Destination,$text,[Text.UTF8Encoding]::new($false))
  if(-not (Test-Path $Destination) -or (Get-Item -LiteralPath $Destination).Length -eq 0){
    Fail "git text extraction produced no evidence: $GitObject" 25
  }
}

Write-Host 'SOS P5 — exact same canonical APK / NO REBUILD' -ForegroundColor Cyan
Write-Host "source=$RcSha"
Write-Host "apk_sha256=$ApkSha"

Require git 'Git for Windows is required.'
$gitBashCandidates=@(
  "$env:ProgramFiles\Git\bin\bash.exe",
  "$env:ProgramFiles\Git\usr\bin\bash.exe"
) | Where-Object { $_ -and (Test-Path $_) }
if($gitBashCandidates.Count -eq 0){ Fail 'Git Bash is required for the canonical P5 harness.' 22 }
$Bash=$gitBashCandidates[0]
$Cygpath=Join-Path (Split-Path $Bash -Parent) 'cygpath.exe'
if(-not (Test-Path $Cygpath)){
  $Cygpath=Join-Path (Split-Path (Split-Path $Bash -Parent) -Parent) 'usr\bin\cygpath.exe'
}
if(-not (Test-Path $Cygpath)){ Fail 'cygpath.exe not found with Git Bash.' 23 }

$Python3=Resolve-Python3
if(-not $Python3){ Fail 'A real Python 3 interpreter is required by the canonical UI harness.' 29 }

# The canonical Bash harness intentionally calls python3. Windows may expose
# Python 3 as python.exe or only through the py -3 launcher. Resolve either
# form, then create a per-run POSIX shim instead of mutating machine-wide tooling.
$PythonCommand=[string]$Python3.Exe
$PythonPrefixArgs=@($Python3.PrefixArgs)

$PythonShimDir=$null
$PythonShimPosix=$null
$NeedsPythonShim=$false
& $Bash -lc "python3 -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)' >/dev/null 2>&1"
if($LASTEXITCODE -ne 0){ $NeedsPythonShim=$true }

Write-Host '[1/6] Resolving immutable P4 artifact/evidence refs...' -ForegroundColor Cyan
$ArtifactSourceRef="refs/remotes/origin/$ArtifactBranch"
$EvidenceSourceRef="refs/remotes/origin/$EvidenceBranch"
$ArtifactLocalRef='refs/remotes/origin/p5-artifact'
$EvidenceLocalRef='refs/remotes/origin/p5-evidence'

& git show-ref --verify --quiet $ArtifactSourceRef
$HasArtifactRef=($LASTEXITCODE -eq 0)
& git show-ref --verify --quiet $EvidenceSourceRef
$HasEvidenceRef=($LASTEXITCODE -eq 0)

if($HasArtifactRef -and $HasEvidenceRef){
  & git update-ref $ArtifactLocalRef $ArtifactSourceRef
  if($LASTEXITCODE -ne 0){ Fail 'Could not bind preloaded canonical P4 artifact ref.' 24 }
  & git update-ref $EvidenceLocalRef $EvidenceSourceRef
  if($LASTEXITCODE -ne 0){ Fail 'Could not bind preloaded canonical P4 evidence ref.' 24 }
  Write-Host 'Using P4 artifact/evidence refs already present from immutable checkout; no additional repository authentication required.' -ForegroundColor Green
} else {
  Write-Host 'Preloaded P4 refs unavailable; attempting authenticated origin fetch for local/manual execution.' -ForegroundColor Yellow
  & git fetch --no-tags origin `
    "refs/heads/$ArtifactBranch`:$ArtifactLocalRef" `
    "refs/heads/$EvidenceBranch`:$EvidenceLocalRef"
  if($LASTEXITCODE -ne 0){ Fail 'Could not resolve canonical P4 artifact/evidence branches from preloaded refs or authenticated origin fetch.' 24 }
}

$Apk=Join-Path $P4 'SOS_CURRENT_TEST.apk'
$Receipt=Join-Path $P4 'P4_INDEPENDENT_RECEIPT.json'
CmdBinaryRedirect 'refs/remotes/origin/p5-artifact:SOS_CURRENT_TEST.apk' $Apk
GitTextUtf8NoBom "refs/remotes/origin/p5-evidence`:$EvidencePath" $Receipt

$actual=(Get-FileHash -LiteralPath $Apk -Algorithm SHA256).Hash.ToLowerInvariant()
if($actual -ne $ApkSha){ Fail "Canonical APK hash mismatch: $actual" 26 }
$r=Get-Content -Raw -LiteralPath $Receipt | ConvertFrom-Json
if($r.result -ne 'PASS' -or $r.promotionEligible -ne $true -or $r.independentRetrievalVerified -ne $true){ Fail 'P4 receipt is not an independent promotable PASS.' 27 }
if($r.sourceSha -ne $RcSha -or $r.apk.sha256 -ne $ApkSha){ Fail 'P4 receipt identity mismatch.' 28 }

$InputContract=Join-Path $RepoRoot 'ci\p5_input_contract_check.py'
$StateFile=Join-Path $RepoRoot 'docs\SOS_RC_STATE.json'
if(-not (Test-Path $InputContract)){ Fail 'P5 canonical input contract checker missing.' 28 }
if(-not (Test-Path $StateFile)){ Fail 'Canonical RC state missing.' 28 }
$InputContractArgs=@($Python3.PrefixArgs) + @($InputContract,$StateFile,$Receipt,$Apk)
& $Python3.Exe @InputContractArgs
if($LASTEXITCODE -ne 0){ Fail 'P5 canonical input contract rejected the RC/receipt/APK binding.' 28 }

Write-Host 'P4 exact-byte identity + canonical state binding PASS.' -ForegroundColor Green

Write-Host '[2/6] Resolving local Android emulator toolchain...' -ForegroundColor Cyan
$Sdk=Resolve-AndroidHome
if(-not $Sdk){ Fail 'Android SDK not found. P5_LOCAL_NEEDS_ANDROID_SETUP=1' 30 }
Repair-P5EmulatorToolchain $Sdk
$Adb=Join-Path $Sdk 'platform-tools\adb.exe'
$CompatZip='C:\SOS\emulator-windows_x64-15004761.zip'
$CompatExe='C:\SOS\emu36410\emulator\emulator.exe'
$CompatZipSha='9f2855bfe98e80728e61d45b0ea72ba22f64952c9330559fa4e2cd3698a32231'
$VerifiedCompat=$false
if((Test-Path -LiteralPath $CompatZip) -and (Test-Path -LiteralPath $CompatExe)){
  try {
    $VerifiedCompat=((Get-FileHash -LiteralPath $CompatZip -Algorithm SHA256).Hash.ToLowerInvariant() -eq $CompatZipSha)
  } catch {}
}
if($env:SOS_P5_EMULATOR_EXE -and (Test-Path -LiteralPath $env:SOS_P5_EMULATOR_EXE)){
  $Emulator=$env:SOS_P5_EMULATOR_EXE
} elseif($VerifiedCompat) {
  $Emulator=$CompatExe
  Write-Host 'Using checksum-verified Android Emulator 36.4.10 compatibility lane.' -ForegroundColor Cyan
} else {
  $Emulator=Join-Path $Sdk 'emulator\emulator.exe'
}
$AvdManager=Resolve-AvdManager $Sdk
if(-not $AvdManager -or -not (Test-Path $AvdManager)){ Fail 'avdmanager.bat not found after toolchain resolution.' 33 }

$env:ANDROID_HOME=$Sdk
$env:ANDROID_SDK_ROOT=$Sdk
$env:Path="$(Join-Path $Sdk 'platform-tools');$(Join-Path $Sdk 'emulator');$env:Path"

Write-Host '[3/6] Preparing dedicated P5 AVD...' -ForegroundColor Cyan
$ExpectedImageToken='system-images\android-35\google_apis_playstore\x86_64'
$AvdHome=if($env:ANDROID_AVD_HOME){$env:ANDROID_AVD_HOME}else{Join-Path $env:USERPROFILE '.android\avd'}
$EffectiveAvdName=$AvdName
$avds=(& $Emulator -list-avds) -join "`n"
if($avds -match "(?m)^$([regex]::Escape($EffectiveAvdName))$"){
  $cfg=Join-Path $AvdHome "$EffectiveAvdName.avd\config.ini"
  $matchesExpected=$false
  if(Test-Path $cfg){
    $cfgText=Get-Content -Raw -LiteralPath $cfg
    $normalized=($cfgText -replace '/','\')
    if($normalized -match [regex]::Escape($ExpectedImageToken)){ $matchesExpected=$true }
  }
  if(-not $matchesExpected){
    $EffectiveAvdName="$AvdName-exact35"
    Write-Host "Existing AVD '$AvdName' is not proven API35/google_apis_playstore/x86_64; using isolated '$EffectiveAvdName' instead." -ForegroundColor Yellow
  }
}
$avds=(& $Emulator -list-avds) -join "`n"
if($avds -notmatch "(?m)^$([regex]::Escape($EffectiveAvdName))$"){
  'no' | & $AvdManager create avd --force --name $EffectiveAvdName --package 'system-images;android-35;google_apis_playstore;x86_64' --device 'pixel_6'
  if($LASTEXITCODE -ne 0){ Fail 'AVD creation failed.' 34 }
}
$EffectiveConfig=Join-Path $AvdHome "$EffectiveAvdName.avd\config.ini"
if(-not (Test-Path $EffectiveConfig)){ Fail "AVD config missing after preparation: $EffectiveConfig" 34 }
$EffectiveConfigText=(Get-Content -Raw -LiteralPath $EffectiveConfig) -replace '/','\'
if($EffectiveConfigText -notmatch [regex]::Escape($ExpectedImageToken)){ Fail "Prepared AVD is not bound to $ExpectedImageToken" 34 }

$port=$null
for($p=5554;$p -le 5680;$p+=2){
  $used=(& $Adb devices | Select-String "emulator-$p\s") -ne $null
  if(-not $used){ $port=$p; break }
}
if(-not $port){ Fail 'No free Android emulator console port was found.' 35 }
$Serial="emulator-$port"
$emu=$null

try {
  Write-Host "[4/6] Starting $EffectiveAvdName as $Serial..." -ForegroundColor Cyan
  $baseArgs=@('-avd',$EffectiveAvdName,'-port',"$port",'-no-snapshot','-no-window','-no-audio','-no-boot-anim','-gpu','host','-feature','-Vulkan','-camera-back','none','-camera-front','none')
  $bootLimit=240
  $UiSmokeTimeout=20
  $virtEvidence=New-Object System.Collections.Generic.List[string]
  try {
    $virtEvidence.Add("utc=$([DateTime]::UtcNow.ToString('o'))")
    $virtEvidence.Add("computer=$env:COMPUTERNAME")
    $virtEvidence.Add("os=$([Environment]::OSVersion.VersionString)")
    $cpu=Get-CimInstance Win32_Processor -ErrorAction Stop | Select-Object -First 1
    if($cpu){
      $virtEvidence.Add("cpu_name=$($cpu.Name)")
      $virtEvidence.Add("virtualization_firmware_enabled=$($cpu.VirtualizationFirmwareEnabled)")
      $virtEvidence.Add("second_level_address_translation=$($cpu.SecondLevelAddressTranslationExtensions)")
      $virtEvidence.Add("vm_monitor_mode_extensions=$($cpu.VMMonitorModeExtensions)")
    }
  } catch {
    $virtEvidence.Add("cpu_probe_error=$($_.Exception.Message)")
  }
  try {
    $whpx=Get-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform -ErrorAction Stop
    $virtEvidence.Add("whpx_state=$($whpx.State)")
  } catch {
    $virtEvidence.Add("whpx_probe_error=$($_.Exception.Message)")
  }
  try {
    $systemInfo=@(& systeminfo.exe 2>&1)
    $systemInfo | Where-Object { $_ -match '(?i)Hyper-V|Virtualization|VM Monitor|Second Level Address Translation|Data Execution Prevention' } |
      ForEach-Object { $virtEvidence.Add("systeminfo=$($_.ToString())") }
  } catch {
    $virtEvidence.Add("systeminfo_probe_error=$($_.Exception.Message)")
  }
  [IO.File]::WriteAllLines((Join-Path $P5 'WINDOWS_VIRTUALIZATION_STATE.txt'),$virtEvidence,[Text.UTF8Encoding]::new($false))

  $AccelCheck=@(& $Emulator -accel-check 2>&1)
  $AccelExit=$LASTEXITCODE
  [IO.File]::WriteAllLines((Join-Path $P5 'EMULATOR_ACCEL_CHECK.txt'),@($AccelCheck | ForEach-Object { $_.ToString() }),[Text.UTF8Encoding]::new($false))
  if($AccelExit -ne 0){
    Fail 'Hardware virtualization is unavailable. See WINDOWS_VIRTUALIZATION_STATE.txt + EMULATOR_ACCEL_CHECK.txt. Software-emulated Android is a rejected P5 lane; no slow fallback was started.' 38
  }
  $args=@($baseArgs)
  $emu=Start-Process -FilePath $Emulator -ArgumentList $args -PassThru -WindowStyle Hidden

  $ready=$false
  for($i=0;$i -lt $bootLimit;$i++){
    Start-Sleep -Seconds 1
    try {
      $state=(& $Adb -s $Serial get-state 2>$null).Trim()
      if($state -eq 'device'){
        $boot=(& $Adb -s $Serial shell getprop sys.boot_completed 2>$null).Trim()
        if($boot -eq '1'){ $ready=$true; break }
      }
    } catch {}
    if($emu.HasExited){ Fail "Emulator exited early with code $($emu.ExitCode)." 36 }
  }
  if(-not $ready){ Fail 'Android emulator did not finish booting.' 37 }

  # Stabilize the post-boot UI channel before UIAutomator-driven acceptance.
  # This mutates only transient emulator state; the frozen APK/source remain untouched.
  try { & $Adb -s $Serial shell input keyevent KEYCODE_WAKEUP | Out-Null } catch {}
  try { & $Adb -s $Serial shell wm dismiss-keyguard | Out-Null } catch {}
  try { & $Adb -s $Serial shell settings put system screen_off_timeout 2147483647 | Out-Null } catch {}
  Start-Sleep -Seconds 2

  Write-Host '[5/6] Running canonical P5 harness on exact P4 APK...' -ForegroundColor Cyan
  if($NeedsPythonShim){
    $PythonPosix=(& $Cygpath -u $PythonCommand).Trim()
    if(-not $PythonPosix){ Fail 'Could not map the resolved Python 3 executable into Git Bash.' 29 }
    $PythonShimDir=Join-Path $env:TEMP "sos-p5-python3-$PID"
    New-Item -ItemType Directory -Force -Path $PythonShimDir | Out-Null
    $PythonShim=Join-Path $PythonShimDir 'python3'
    $PrefixText=''
    if($PythonPrefixArgs.Count -gt 0){
      $PrefixText=($PythonPrefixArgs -join ' ') + ' '
    }
    $ShimText="#!/usr/bin/env bash`nexec `"$PythonPosix`" $PrefixText`"`$@`"`n"
    [IO.File]::WriteAllText($PythonShim,$ShimText,[Text.UTF8Encoding]::new($false))
    $PythonShimPosix=(& $Cygpath -u $PythonShimDir).Trim()
    if(-not $PythonShimPosix){ Fail 'Could not map the per-run Python 3 shim into Git Bash.' 29 }
    & $Bash -lc "PATH='$PythonShimPosix':`$PATH python3 -c 'import sys; raise SystemExit(0 if sys.version_info.major == 3 else 1)'"
    if($LASTEXITCODE -ne 0){ Fail 'Per-run Python 3 bridge failed validation.' 29 }
    Write-Host 'Using an ephemeral python3 bridge for the canonical Git Bash harness.' -ForegroundColor Cyan
  }
  $RepoPosix=(& $Cygpath -u $RepoRoot).Trim()
  $P4Posix=(& $Cygpath -u $P4).Trim()
  $P5Posix=(& $Cygpath -u $P5).Trim()
  $env:ANDROID_SERIAL=$Serial
  $PythonPathPrefix=''
  if($PythonShimPosix){ $PythonPathPrefix="export PATH='$PythonShimPosix':`$PATH && " }
  $HarnessLog=Join-Path $P5 'P5_HARNESS.log'
  $PreviousEap=$ErrorActionPreference
  $ErrorActionPreference='Continue'
  $HarnessOutput=@(& $Bash -lc "cd '$RepoPosix' && $PythonPathPrefix export ANDROID_SERIAL='$Serial' && export SOS_UI_SMOKE_TIMEOUT='$UiSmokeTimeout' && export SOS_P5_RUN_STARTED_UTC='$RunStartedUtc' && bash -x ci/p5_emulator_from_p4.sh '$P4Posix' '$P5Posix'" 2>&1)
  $HarnessExit=$LASTEXITCODE
  $ErrorActionPreference=$PreviousEap
  [IO.File]::WriteAllLines($HarnessLog,@($HarnessOutput | ForEach-Object { $_.ToString() }),[Text.UTF8Encoding]::new($false))
  $HarnessOutput | ForEach-Object { Write-Host $_ }
  if($HarnessExit -ne 0){ Fail "Canonical P5 harness failed with exit code $HarnessExit. Evidence: $P5" 40 }

  $P5Receipt=Join-Path $P5 'P5_RECEIPT.json'
  if(-not (Test-Path $P5Receipt)){ Fail 'P5 receipt missing after harness PASS.' 41 }
  $p5r=Get-Content -Raw -LiteralPath $P5Receipt | ConvertFrom-Json
  if(
    $p5r.result -ne 'PASS' -or
    $p5r.p5Pass -ne $true -or
    $p5r.apkSha256 -ne $ApkSha -or
    $p5r.p4ApkSha256 -ne $ApkSha -or
    $p5r.installedApkSha256 -ne $ApkSha -or
    $p5r.p6Eligible -ne $true -or
    $p5r.checks.installedExactApk -ne 'PASS' -or
    $p5r.checks.permissionDeniedFallbackExactTargetMessage -ne 'PASS' -or
    $p5r.checks.realSmsSent -ne $false
  ){
    Fail 'P5 receipt failed final exact-artifact/fallback-identity/P6 eligibility verification.' 42
  }

  $VisualTemplate=Join-Path $RepoRoot 'ci\p5_make_visual_review_template.py'
  if(-not (Test-Path $VisualTemplate)){ Fail 'P5 visual-review template generator missing.' 43 }
  $VisualArgs=@($Python3.PrefixArgs) + @($VisualTemplate,$P5)
  & $Python3.Exe @VisualArgs
  if($LASTEXITCODE -ne 0 -or -not (Test-Path (Join-Path $P5 'P5_VISUAL_REVIEW.json'))){
    Fail 'Could not create the hash-bound P5 visual-review sidecar.' 43
  }

  Write-Host '[6/6] P5 RUNTIME PASS — SAME EXACT APK — VISUAL REVIEW PENDING' -ForegroundColor Green
  Write-Host "P5_RECEIPT=$P5Receipt" -ForegroundColor Green
  Write-Host "P5_VISUAL_REVIEW=$(Join-Path $P5 'P5_VISUAL_REVIEW.json')" -ForegroundColor Green
  Write-Host "APK_SHA256=$ApkSha" -ForegroundColor Green
  Write-Host 'P6/API36 remain locked until FINAL visual contract PASS.' -ForegroundColor Yellow
  exit 0
}
finally {
  try { & $Adb -s $Serial emu kill | Out-Null } catch {}
  if($emu -and -not $emu.HasExited){ Stop-Process -Id $emu.Id -Force -ErrorAction SilentlyContinue }
  if($PythonShimDir -and (Test-Path $PythonShimDir)){
    Remove-Item -LiteralPath $PythonShimDir -Recurse -Force -ErrorAction SilentlyContinue
  }
}
