param(
  [string]$OutputRoot = "$env:USERPROFILE\LO_MEHAKIM_SOS_OUTPUT"
)

$ErrorActionPreference='Stop'
$Utf8NoBom=[Text.UTF8Encoding]::new($false)

function Fail([string]$Message,[int]$Code=2) {
  Write-Host "P6_HANDOFF_BLOCKED: $Message" -ForegroundColor Red
  exit $Code
}
function Write-Utf8NoBom([string]$Path,[string[]]$Lines) {
  [IO.File]::WriteAllLines($Path,$Lines,$Utf8NoBom)
}
function Sha256([string]$Path) {
  (Get-FileHash -Algorithm SHA256 $Path).Hash.ToLowerInvariant()
}
function P5LinePass([string]$Path,[string]$Key) {
  return (Select-String -Path $Path -Pattern ("^"+[regex]::Escape($Key)+"=PASS\s*$") -Quiet)
}

if (-not (Test-Path $OutputRoot)) { Fail 'P4 evidence root not found.' }
$dirs=Get-ChildItem $OutputRoot -Directory -ErrorAction SilentlyContinue | Sort-Object LastWriteTimeUtc -Descending
$selected=$null
foreach ($dir in $dirs) {
  $status=Join-Path $dir.FullName 'status.txt'
  $source=Join-Path $dir.FullName 'SOURCE_COMMIT.txt'
  $repro=Join-Path $dir.FullName 'REPRODUCIBILITY.txt'
  $verify=Join-Path $dir.FullName 'ARTIFACT_VERIFICATION.json'
  $device=Join-Path $dir.FullName 'DEVICE_SMOKE.txt'
  $p5=Join-Path $dir.FullName 'P5_ACCEPTANCE.txt'
  if (-not (Test-Path $status) -or -not (Test-Path $source) -or -not (Test-Path $repro) -or -not (Test-Path $verify) -or -not (Test-Path $device) -or -not (Test-Path $p5)) { continue }
  if (-not (Select-String -Path $status -Pattern '^result=PASS\s*$' -Quiet)) { continue }
  if (-not (Select-String -Path $repro -Pattern '^REPRODUCIBILITY_PASS=1\s*$' -Quiet)) { continue }
  $sha=(Get-Content $source -Raw).Trim().ToLowerInvariant()
  if ($sha -notmatch '^[0-9a-f]{40}$') { continue }
  try { $meta=Get-Content $verify -Raw | ConvertFrom-Json } catch { continue }
  if ($meta.result -ne 'PASS' -or $meta.schemaVersion -ne 3 -or $meta.buildToolsVersion -ne '36.0.0' -or $meta.zipalign16k -ne 'PASS' -or $meta.aabSignatureState -ne 'UNSIGNED_VERIFIED' -or $meta.playUploadReady -ne $false) { continue }
  if (-not (Select-String -Path $device -Pattern '^result=PASS\s*$' -Quiet)) { continue }
  if (-not (Select-String -Path $device -Pattern '^device_type=physical\s*$' -Quiet)) { continue }
  if (-not (Select-String -Path $device -Pattern '^physical_baseline_authority=1\s*$' -Quiet)) { continue }
  if (-not (Select-String -Path $device -Pattern '^sms_sent=0\s*$' -Quiet)) { continue }
  if (-not (Select-String -Path $device -Pattern '^p6_send_path_tested=0\s*$' -Quiet)) { continue }
  if (-not (Select-String -Path $p5 -Pattern '^result=PASS\s*$' -Quiet)) { continue }
  if (-not (Select-String -Path $p5 -Pattern '^full_p5=1\s*$' -Quiet)) { continue }
  if (-not (Select-String -Path $p5 -Pattern ("^source_sha="+[regex]::Escape($sha)+"\s*$") -Quiet)) { continue }
  $requiredP5=@('launcher_home','home_red_to_quickhelp','widget_to_quickhelp','static_shortcut_to_home','rtl','dark_mode','text_130','talkback','permission_denied','no_sim_or_no_default_sms','no_sms_handler','whatsapp_absent','exact_red_target','encrypted_persistence')
  $p5Ok=$true
  foreach($oracle in $requiredP5){ if(-not (P5LinePass $p5 $oracle)){ $p5Ok=$false; break } }
  if(-not $p5Ok){ continue }
  $apk=@(Get-ChildItem $dir.FullName -Filter 'LO_MEHAKIM_SOS_TEST_*.apk' -File -ErrorAction SilentlyContinue)
  if ($apk.Count -ne 1 -or $apk[0].Length -le 0) { continue }
  $apkSha=Sha256 $apk[0].FullName
  if ($apkSha -ne ([string]$meta.apk.sha256).ToLowerInvariant()) { continue }
  if (-not (Select-String -Path $p5 -Pattern ("^apk_sha256="+[regex]::Escape($apkSha)+"\s*$") -Quiet)) { continue }
  $precheck=Join-Path $dir.FullName 'PHYSICAL_EVIDENCE\PHYSICAL_PRECHECK.json'
  if (-not (Test-Path $precheck)) { continue }
  try { $phys=Get-Content $precheck -Raw | ConvertFrom-Json } catch { continue }
  if ($phys.result -ne 'PHYSICAL_BASELINE_PASS' -or $phys.authority -ne 'P5_PHYSICAL_BASELINE_ONLY' -or $phys.sourceCommit -ne $sha -or $phys.apkSha256 -ne $apkSha) { continue }
  $selected=[pscustomobject]@{ Dir=$dir.FullName; Sha=$sha; Apk=$apk[0].FullName; ApkSha=$apkSha; Physical=$phys; P5=$p5 }
  break
}

if (-not $selected) {
  Fail 'No exact-SHA P4 PASS + full P5 PASS + physical baseline evidence exists yet. P6 cannot be prepared.' 3
}

$handoffDir=Join-Path $selected.Dir 'P6_HANDOFF'
New-Item -ItemType Directory -Force -Path $handoffDir | Out-Null
$receipt=Join-Path $handoffDir 'P6_HANDOFF_PREPARED.txt'
Write-Utf8NoBom $receipt @(
  'result=READY_FOR_PHYSICAL_TARGET_DEVICE_INTERACTION',
  'p6_pass_claimed=0',
  'p5_prerequisite=PASS',
  "source_sha=$($selected.Sha)",
  "apk_sha256=$($selected.ApkSha)",
  "device_manufacturer=$($selected.Physical.manufacturer)",
  "device_model=$($selected.Physical.model)",
  "api_level=$($selected.Physical.apiLevel)",
  'required_next=PHYSICAL_TARGET_DEVICE_INTERACTION',
  'required_cases=single_sim,dual_sim,no_default_sms,SEND_SMS_allow,SEND_SMS_deny,sms_success,sms_failure,uncertain_timeout,delayed_callback,explicit_resend_after_failure,process_death,reboot,whatsapp_standard,whatsapp_business,whatsapp_absent,widget_after_reboot',
  'automatic_sms_execution=0',
  'automatic_permission_mutation=0',
  'uninstall_or_data_clear=0'
)

$cmd=Join-Path $handoffDir 'RUN_S22_PHYSICAL_ACCEPTANCE.cmd'
$cmdLines=@(
  '@echo off',
  'setlocal EnableExtensions',
  'title SOS RAMZOR - P6 PHYSICAL ACCEPTANCE',
  'echo =================================================',
  'echo SOS RAMZOR - P6 PHYSICAL ACCEPTANCE',
  "echo Exact source: $($selected.Sha)",
  "echo APK SHA256 : $($selected.ApkSha)",
  'echo P5 prerequisite: PASS',
  'echo =================================================',
  'echo.',
  'echo This gate requires real Android + SIM/carrier interaction.',
  'echo It does NOT auto-send SMS, auto-change permissions, uninstall, or clear app data.',
  'echo Follow the on-screen acceptance checklist and preserve evidence for each case.',
  'echo.',
  'echo P6 PASS is forbidden until all required cases are recorded against this exact APK.',
  'pause'
)
Write-Utf8NoBom $cmd $cmdLines

Write-Host "P6_HANDOFF_READY: $handoffDir" -ForegroundColor Green
Write-Host 'No P6 PASS claimed. Full P5 was verified; physical target-device SIM/carrier interaction is the remaining P6 authority.' -ForegroundColor Yellow
exit 0
