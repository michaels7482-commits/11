param([string]$SdkRoot = "$env:LOCALAPPDATA\Android\Sdk")
$ErrorActionPreference='Stop'

function Fail([string]$Message,[int]$Code=2){
  Write-Host "P5_WINDOWS_SDK_FAIL: $Message" -ForegroundColor Red
  exit $Code
}

$required=@(
  (Join-Path $SdkRoot 'platform-tools\adb.exe'),
  (Join-Path $SdkRoot 'emulator\emulator.exe'),
  (Join-Path $SdkRoot 'platforms\android-35\android.jar')
)
foreach($p in $required){ if(-not (Test-Path -LiteralPath $p)){ Fail "missing $p" 10 } }

$sdkmanager=Join-Path $SdkRoot 'cmdline-tools\latest\bin\sdkmanager.bat'
if(-not (Test-Path -LiteralPath $sdkmanager)){ Fail 'sdkmanager missing' 11 }

$packages=(& $sdkmanager --list_installed 2>$null | Out-String)
if($LASTEXITCODE -ne 0){ Fail 'sdkmanager installed-package inventory failed' 12 }
if($packages -notmatch '(?m)^\s*system-images;android-35;(google_apis_playstore|google_apis);x86_64\s+\|'){ Fail 'API35 x86_64 emulator system image missing' 13 }

$adb=Join-Path $SdkRoot 'platform-tools\adb.exe'
$emu=Join-Path $SdkRoot 'emulator\emulator.exe'
& $adb version | Out-Null
if($LASTEXITCODE -ne 0){ Fail 'adb execution failed' 14 }
$accel=(& $emu -accel-check 2>&1 | Out-String).Trim()
$accelExit=$LASTEXITCODE
$negative=$accel -match '(?i)(not\s+installed|not\s+usable|not\s+available|not\s+supported|failed|failure|error|disabled|requires|missing)'
$positive=($accelExit -eq 0) -and (-not $negative) -and ($accel -match '(?i)((WHPX|AEHD|GVM).*installed\s+and\s+usable|accel(eration)?.*(OK|usable|ready)|hypervisor.*usable)')
if(-not $positive){ Fail "hardware acceleration not proven: $accel" 15 }

$drive=(Get-Item $SdkRoot).PSDrive
if($drive.Free -lt 12GB){ Fail "less than 12GB free on SDK drive: $([math]::Round($drive.Free/1GB,1))GB" 16 }
$os=Get-CimInstance Win32_OperatingSystem
if([int64]$os.FreePhysicalMemory*1KB -lt 3GB){ Fail 'less than 3GB currently free physical RAM' 17 }

Write-Host 'P5_WINDOWS_SDK_RUNTIME_PASS=1' -ForegroundColor Green
exit 0
