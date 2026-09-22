param(
  [switch]$ApplyWindowsFixes
)

$ErrorActionPreference='Stop'
$OutRoot=Join-Path $env:USERPROFILE 'LO_MEHAKIM_SOS_OUTPUT\virtualization'
New-Item -ItemType Directory -Force -Path $OutRoot | Out-Null
$Stamp=[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss')
$Report=Join-Path $OutRoot "SOS_VIRTUALIZATION_DIAG_$Stamp.json"

function Get-FeatureState([string]$Name){
  try { return [string](Get-WindowsOptionalFeature -Online -FeatureName $Name -ErrorAction Stop).State }
  catch { return 'Unavailable' }
}
function Find-Executable([string[]]$Candidates,[string]$Name){
  foreach($p in $Candidates){ if($p -and (Test-Path -LiteralPath $p)){ return $p } }
  $cmd=Get-Command $Name -ErrorAction SilentlyContinue
  if($cmd){ return $cmd.Source }
  return $null
}

$cpu=Get-CimInstance Win32_Processor | Select-Object -First 1
$computer=Get-CimInstance Win32_ComputerSystem
$board=Get-CimInstance Win32_BaseBoard
$bios=Get-CimInstance Win32_BIOS
$firmwareVirtualization=$null; try { $firmwareVirtualization=[bool]$cpu.VirtualizationFirmwareEnabled } catch {}
$slat=$null; try { $slat=[bool]$cpu.SecondLevelAddressTranslationExtensions } catch {}
$vmMonitor=$null; try { $vmMonitor=[bool]$cpu.VMMonitorModeExtensions } catch {}
$hypervisorPresent=$false; try { $hypervisorPresent=[bool]$computer.HypervisorPresent } catch {}

$bcd=''; try { $bcd=(& bcdedit /enum '{current}' 2>&1 | Out-String) } catch {}
$hypervisorLaunch='Unknown'
if($bcd -match '(?im)^hypervisorlaunchtype\s+(\S+)'){ $hypervisorLaunch=$Matches[1] }
$featureHypervisorPlatform=Get-FeatureState 'HypervisorPlatform'
$featureVirtualMachinePlatform=Get-FeatureState 'VirtualMachinePlatform'
$featureHyperV=Get-FeatureState 'Microsoft-Hyper-V-All'

$sdkCandidates=@($env:ANDROID_SDK_ROOT,$env:ANDROID_HOME,(Join-Path $env:LOCALAPPDATA 'Android\Sdk'),(Join-Path $env:USERPROFILE 'AppData\Local\Android\Sdk')) | Where-Object { $_ }
$sdkRoot=$sdkCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
$adb=Find-Executable @($(if($sdkRoot){ Join-Path $sdkRoot 'platform-tools\adb.exe' }),(Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe')) 'adb.exe'
$emulator=Find-Executable @($(if($sdkRoot){ Join-Path $sdkRoot 'emulator\emulator.exe' }),(Join-Path $env:LOCALAPPDATA 'Android\Sdk\emulator\emulator.exe')) 'emulator.exe'

$accelCheck=''
if($emulator){ try { $accelCheck=(& $emulator -accel-check 2>&1 | Out-String).Trim() } catch { $accelCheck=$_.Exception.Message } }
# Fail closed. In particular, never treat strings such as "hypervisor driver is not installed" as success merely because they contain "installed".
$accelNegative = $accelCheck -match '(?i)(not\s+installed|not\s+usable|not\s+available|not\s+supported|failed|failure|error|disabled|requires|missing)'
$accelPositive = (-not $accelNegative) -and ($accelCheck -match '(?i)(WHPX.*(installed|usable|ready)|AEHD.*(installed|usable|ready)|accel(eration)?.*(OK|usable|ready)|hypervisor.*(usable|ready))')

$changes=@(); $rebootRequired=$false
if($ApplyWindowsFixes -and $firmwareVirtualization -eq $true){
  if($hypervisorLaunch -ne 'Auto'){
    try { & bcdedit /set hypervisorlaunchtype auto | Out-Null; if($LASTEXITCODE -eq 0){ $changes += 'hypervisorlaunchtype=Auto'; $rebootRequired=$true } } catch { $changes += 'hypervisorlaunchtype=FAILED' }
  }
  foreach($feature in @('HypervisorPlatform','VirtualMachinePlatform')){
    if((Get-FeatureState $feature) -eq 'Disabled'){
      try { Enable-WindowsOptionalFeature -Online -FeatureName $feature -All -NoRestart -ErrorAction Stop | Out-Null; $changes += "$feature=Enabled"; $rebootRequired=$true }
      catch { $changes += "$feature=ENABLE_FAILED" }
    }
  }
}

$decision=if($firmwareVirtualization -eq $false){ 'FIRMWARE_BLOCKED' }
elseif(-not $emulator){ 'FIRMWARE_OK_ANDROID_SDK_EMULATOR_MISSING' }
elseif($accelPositive){ 'ACCELERATION_READY_OR_PRESENT' }
else{ 'FIRMWARE_OK_WINDOWS_HYPERVISOR_OR_EMULATOR_REPAIR_NEEDED' }

$result=[ordered]@{
  schemaVersion=2; kind='SOS_WINDOWS_VIRTUALIZATION_DIAGNOSTIC'; generatedUtc=[DateTime]::UtcNow.ToString('o')
  computer=[ordered]@{manufacturer=[string]$computer.Manufacturer;model=[string]$computer.Model;baseBoardManufacturer=[string]$board.Manufacturer;baseBoardProduct=[string]$board.Product;biosManufacturer=[string]$bios.Manufacturer;biosVersion=([string[]]$bios.BIOSVersion)-join ';';cpu=[string]$cpu.Name}
  virtualization=[ordered]@{firmwareEnabled=$firmwareVirtualization;vmMonitorModeExtensions=$vmMonitor;slat=$slat;hypervisorPresent=$hypervisorPresent;hypervisorLaunchType=$hypervisorLaunch;HypervisorPlatform=$featureHypervisorPlatform;VirtualMachinePlatform=$featureVirtualMachinePlatform;HyperV=$featureHyperV}
  android=[ordered]@{sdkRoot=$sdkRoot;adb=$adb;emulator=$emulator;accelCheck=$accelCheck;accelNegative=$accelNegative;accelPositive=$accelPositive}
  repair=[ordered]@{requested=[bool]$ApplyWindowsFixes;changes=$changes;rebootRequired=$rebootRequired}
  decision=$decision
}
[IO.File]::WriteAllText($Report,($result|ConvertTo-Json -Depth 6),[Text.UTF8Encoding]::new($false))
$result|ConvertTo-Json -Depth 6
Write-Host "SOS_VIRTUALIZATION_REPORT=$Report"
if($firmwareVirtualization -eq $false){ exit 72 }
if($ApplyWindowsFixes -and $rebootRequired){ exit 73 }
if(-not $accelPositive){ exit 74 }
exit 0
