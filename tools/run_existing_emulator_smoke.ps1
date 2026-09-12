param(
  [string]$AvdName = 'sos-api35-local'
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

function Resolve-AndroidHome {
  if ($env:ANDROID_HOME) { return $env:ANDROID_HOME }
  if ($env:ANDROID_SDK_ROOT) { return $env:ANDROID_SDK_ROOT }
  $default = Join-Path $env:LOCALAPPDATA 'Android\Sdk'
  if (Test-Path $default) { return $default }
  return $null
}

$androidHome = Resolve-AndroidHome
if (-not $androidHome) { throw 'Android SDK not found.' }
$adb = Join-Path $androidHome 'platform-tools\adb.exe'
$emulator = Join-Path $androidHome 'emulator\emulator.exe'
$avdmanager = Join-Path $androidHome 'cmdline-tools\latest\bin\avdmanager.bat'
foreach ($p in @($adb,$emulator,$avdmanager)) {
  if (-not (Test-Path $p)) { throw "Required Android emulator component missing: $p" }
}
if (-not (Get-Command bash -ErrorAction SilentlyContinue)) {
  throw 'Git Bash is required. Install Git for Windows with bash.exe available on PATH.'
}

$env:ANDROID_HOME = $androidHome
$env:ANDROID_SDK_ROOT = $androidHome
$env:Path = "$(Join-Path $androidHome 'platform-tools');$(Join-Path $androidHome 'emulator');$env:Path"

# Create the AVD once if needed.
$avdList = (& $emulator -list-avds) -join "`n"
if ($avdList -notmatch "(?m)^$([regex]::Escape($AvdName))$") {
  Write-Host "Creating local AVD $AvdName..." -ForegroundColor Cyan
  'no' | & $avdmanager create avd --force --name $AvdName --package 'system-images;android-35;google_apis;x86_64' --device 'pixel_6'
  if ($LASTEXITCODE -ne 0) { throw 'AVD creation failed.' }
}

# Extract the exact smoke script embedded in the canonical workflow so local and
# hosted smoke logic cannot silently drift apart.
$workflow = Join-Path $RepoRoot '.github\workflows\emulator-smoke.yml'
$lines = Get-Content $workflow
$stepIndex = -1
for ($i=0; $i -lt $lines.Count; $i++) {
  if ($lines[$i] -eq '      - name: Emulator smoke test') { $stepIndex = $i; break }
}
if ($stepIndex -lt 0) { throw 'Canonical Emulator smoke test step not found.' }
$scriptIndex = -1
for ($i=$stepIndex; $i -lt $lines.Count; $i++) {
  if ($lines[$i] -eq '          script: |') { $scriptIndex = $i + 1; break }
  if ($i -gt $stepIndex -and $lines[$i] -match '^      - name:') { break }
}
if ($scriptIndex -lt 0) { throw 'Canonical emulator script block not found.' }

$scriptLines = New-Object System.Collections.Generic.List[string]
for ($i=$scriptIndex; $i -lt $lines.Count; $i++) {
  $line = $lines[$i]
  if ($line -match '^      - name:') { break }
  if ($line.StartsWith('            ')) {
    $scriptLines.Add($line.Substring(12))
  } elseif ([string]::IsNullOrWhiteSpace($line)) {
    $scriptLines.Add('')
  } else {
    throw "Unexpected indentation while extracting emulator smoke script at line $($i+1)."
  }
}
if ($scriptLines.Count -lt 20) { throw 'Extracted emulator smoke script is unexpectedly short.' }

$tempScript = Join-Path $env:TEMP "sos-emulator-smoke-$([Guid]::NewGuid().ToString('N')).sh"
[IO.File]::WriteAllLines($tempScript, $scriptLines, [Text.UTF8Encoding]::new($false))

$emuProcess = $null
try {
  & $adb kill-server | Out-Null
  $args = @(
    '-avd',$AvdName,
    '-no-snapshot',
    '-no-window',
    '-no-audio',
    '-no-boot-anim',
    '-gpu','swiftshader_indirect',
    '-camera-back','none',
    '-camera-front','none'
  )
  Write-Host "Starting Android emulator $AvdName..." -ForegroundColor Cyan
  $emuProcess = Start-Process -FilePath $emulator -ArgumentList $args -PassThru -WindowStyle Hidden

  & $adb wait-for-device
  $ready = $false
  for ($i=0; $i -lt 180; $i++) {
    $boot = (& $adb shell getprop sys.boot_completed 2>$null).Trim()
    if ($boot -eq '1') { $ready = $true; break }
    Start-Sleep -Seconds 1
  }
  if (-not $ready) { throw 'Android emulator did not finish booting within 180 seconds.' }

  Write-Host 'Running the exact canonical emulator smoke script locally...' -ForegroundColor Cyan
  & bash $tempScript
  if ($LASTEXITCODE -ne 0) { throw "Canonical emulator smoke script failed with exit code $LASTEXITCODE" }
  Write-Host 'PASS: canonical Android emulator smoke (local/self-hosted)' -ForegroundColor Green
} finally {
  try { & $adb emu kill | Out-Null } catch {}
  if ($emuProcess -and -not $emuProcess.HasExited) {
    Stop-Process -Id $emuProcess.Id -Force -ErrorAction SilentlyContinue
  }
  Remove-Item $tempScript -Force -ErrorAction SilentlyContinue
}
