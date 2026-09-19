param(
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT"
)

$ErrorActionPreference='Stop'
$Utf8NoBom=[Text.UTF8Encoding]::new($false)
$RepoRoot=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path

$RcSha='af6f71cc14e8721022f0e1aa442d11b9b4d52223'
$ApkSha='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'

function Fail([string]$Message,[int]$Code=2) {
  Write-Host "P6_HANDOFF_BLOCKED: $Message" -ForegroundColor Red
  exit $Code
}
function Sha256([string]$Path) {
  (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}
function RequireCheck($Checks,[string]$Key,$Expected) {
  $actual=$Checks.$Key
  if($actual -ne $Expected){ Fail "P5 receipt check mismatch: $Key expected=$Expected actual=$actual" 11 }
}

if(-not (Test-Path $OutputRoot)){ Fail "P5 output root not found: $OutputRoot" 3 }

$selected=$null
$dirs=Get-ChildItem -LiteralPath $OutputRoot -Directory -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTimeUtc -Descending

foreach($dir in $dirs){
  $receipt=Join-Path $dir.FullName 'p5\P5_RECEIPT.json'
  $apk=Join-Path $dir.FullName 'p4\SOS_CURRENT_TEST.apk'
  if(-not (Test-Path $receipt) -or -not (Test-Path $apk)){ continue }

  try { $r=Get-Content -Raw -LiteralPath $receipt | ConvertFrom-Json } catch { continue }

  if($r.schemaVersion -ne 1){ continue }
  if($r.kind -ne 'SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT'){ continue }
  if($r.result -ne 'PASS' -or $r.p5Pass -ne $true -or $r.p6Eligible -ne $true){ continue }
  if($r.deviceClass -ne 'EMULATOR'){ continue }
  if($r.sourceSha -ne $RcSha){ continue }
  if($r.apkSha256 -ne $ApkSha){ continue }
  if($r.p4ApkSha256 -and $r.p4ApkSha256 -ne $ApkSha){ continue }
  if($r.installedApkSha256 -and $r.installedApkSha256 -ne $ApkSha){ continue }

  $actual=Sha256 $apk
  if($actual -ne $ApkSha){ continue }

  try {
    RequireCheck $r.checks 'installLaunch' 'PASS'
    RequireCheck $r.checks 'privateTargetPersistence' 'PASS'
    RequireCheck $r.checks 'redInAppTarget' 'PASS'
    RequireCheck $r.checks 'permissionDeniedSafeFallback' 'PASS'
    RequireCheck $r.checks 'permissionDeniedFallbackActivity' 'PASS'
    RequireCheck $r.checks 'accessibilityLargeDark' 'PASS'
    RequireCheck $r.checks 'unexpectedSensitivePermissions' 'ABSENT'
    RequireCheck $r.checks 'fatalCrash' 'ABSENT'
    RequireCheck $r.checks 'realSmsSent' $false
  } catch {
    continue
  }

  $selected=[pscustomobject]@{
    Root=$dir.FullName
    Receipt=$receipt
    Apk=$apk
    ReceiptObject=$r
  }
  break
}

if(-not $selected){
  Fail 'No canonical P5 PASS receipt + exact immutable P4 APK pair was found. P6 cannot be prepared.' 4
}

$handoffDir=Join-Path $selected.Root 'P6_HANDOFF'
New-Item -ItemType Directory -Force -Path $handoffDir | Out-Null

$meta=[ordered]@{
  schemaVersion=1
  kind='SOS_P6_HANDOFF_PREPARED'
  result='READY_FOR_PHYSICAL_DEVICE'
  p6Pass=$false
  sourceSha=$RcSha
  apkSha256=$ApkSha
  p5Receipt=$selected.Receipt
  exactApk=$selected.Apk
  p5DeviceClass='EMULATOR'
  p5Contract='PASS'
  p6Required='PHYSICAL_ANDROID_SIM_CARRIER'
  productRebuildAllowed=$false
}
$metaPath=Join-Path $handoffDir 'P6_HANDOFF_PREPARED.json'
[IO.File]::WriteAllText(
  $metaPath,
  ($meta | ConvertTo-Json -Depth 5),
  $Utf8NoBom
)

$runner=Join-Path $handoffDir 'RUN_P6_PHYSICAL.cmd'
$lines=@(
  '@echo off',
  'setlocal',
  'cd /d "%~dp0\..\..\.."',
  'title SOS RAMZOR - P6 PHYSICAL SAME APK',
  'echo =================================================',
  'echo SOS P6 - PHYSICAL ANDROID + SIM - SAME APK',
  'echo =================================================',
  'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "tools\run_p6_from_p5_windows.ps1" -Handoff "%~dp0P6_HANDOFF_PREPARED.json"',
  'exit /b %ERRORLEVEL%'
)
[IO.File]::WriteAllLines($runner,$lines,$Utf8NoBom)

Write-Host "P6_HANDOFF_READY: $metaPath" -ForegroundColor Green
Write-Host "P6_RUNNER_READY: $runner" -ForegroundColor Green
Write-Host 'No P6 PASS claimed. Physical Android + SIM/carrier acceptance remains mandatory.' -ForegroundColor Yellow
exit 0
