param(
  [string]$Path,
  [switch]$SelfTest,
  [ValidateSet('studio-shmidt','sos')]
  [string]$ReceiverProject
)

$ErrorActionPreference = 'Stop'

$AllowedOrigins = @('studio-shmidt','sos')
$AllowedCategories = @(
  'ci','build_toolchain','android_compatibility','accessibility','privacy_security',
  'evidence_integrity','performance','offline_recovery','storage_recovery','testing','release_process'
)
$AllowedDecisions = @('ADOPT','REJECT','DEFER')
$AllowedEvidence = @('research','static','executed')
$RequiredFields = @(
  'schemaVersion','originProject','category','finding','reusablePattern',
  'verificationPattern','decision','evidenceLevel'
)
$MaxPacketFileBytes = 131072
$MaxPacketsPerFile = 50

$ForbiddenText = @(
  'https?://',
  'www\.',
  '[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}',
  '(?<!\d)(?:\+?\d[\d\-\s]{7,}\d)(?!\d)',
  'sk-[A-Za-z0-9_-]{10,}',
  'gh[pousr]_[A-Za-z0-9]{10,}',
  'github_pat_[A-Za-z0-9_]+',
  'bearer\s+[A-Za-z0-9._-]+',
  '\bSOS\b|emergency|one.?tap|traffic.?light|\bSMS\b|contact|phone|message',
  'חירום|מצוקה|רמזור|איש\s+קשר|טלפון|הודעה',
  'Studio\s+Shmidt|HumanSource|DerivedArtifact|avatar|song|video|music',
  'סטודיו\s+שמידט|אווטאר|שיר|וידאו|מוזיקה'
)

function Get-ExpectedOriginForPath {
  param([Parameter(Mandatory=$true)][string]$PacketPath)
  $leaf = [IO.Path]::GetFileName($PacketPath).ToLowerInvariant()
  switch ($leaf) {
    'from-sos.generic.json' { return 'sos' }
    'from-studio.generic.json' { return 'studio-shmidt' }
    default { throw "Forbidden build-intelligence channel filename: $leaf" }
  }
}

function Assert-ReceiverDirection {
  param(
    [Parameter(Mandatory=$true)][string]$ExpectedOrigin,
    [Parameter(Mandatory=$true)][string]$Receiver
  )
  if ($ExpectedOrigin -eq $Receiver) {
    throw "Self-origin build intelligence is forbidden for receiver $Receiver."
  }
}

function Assert-BuildPacket {
  param(
    [Parameter(Mandatory=$true)]$Packet,
    [string]$ExpectedOrigin
  )

  $names = @($Packet.PSObject.Properties.Name)
  foreach ($required in $RequiredFields) {
    if ($required -notin $names) { throw "Missing required field: $required" }
  }
  foreach ($name in $names) {
    if ($name -notin $RequiredFields) { throw "Forbidden extra field: $name" }
  }

  if ([int]$Packet.schemaVersion -ne 1) { throw 'schemaVersion must equal 1.' }
  if ([string]$Packet.originProject -notin $AllowedOrigins) { throw 'originProject is not allowed.' }
  if ($ExpectedOrigin -and [string]$Packet.originProject -ne $ExpectedOrigin) {
    throw "originProject does not match the directional channel; expected $ExpectedOrigin."
  }
  if ([string]$Packet.category -notin $AllowedCategories) { throw 'category is not allowed.' }
  if ([string]$Packet.decision -notin $AllowedDecisions) { throw 'decision is not allowed.' }
  if ([string]$Packet.evidenceLevel -notin $AllowedEvidence) { throw 'evidenceLevel is not allowed.' }

  foreach ($field in @('finding','reusablePattern','verificationPattern')) {
    $value = [string]$Packet.$field
    if ([string]::IsNullOrWhiteSpace($value)) { throw "$field must not be empty." }
    if ($value.Length -gt 500) { throw "$field exceeds 500 characters." }
    if ($value.Contains("`n") -or $value.Contains("`r")) { throw "$field must be a single abstracted line, not raw code/log content." }
    foreach ($pattern in $ForbiddenText) {
      if ($value -match $pattern) { throw "$field contains blocked project-specific, personal, credential or payload content." }
    }
  }

  return $true
}

function Get-PacketFingerprint {
  param([Parameter(Mandatory=$true)]$Packet)
  $parts = @(
    [string]$Packet.originProject,
    [string]$Packet.category,
    [string]$Packet.finding,
    [string]$Packet.reusablePattern,
    [string]$Packet.verificationPattern
  ) | ForEach-Object { $_.Trim().ToLowerInvariant() }
  return ($parts -join "`n")
}

function Assert-NoDuplicatePackets {
  param([Parameter(Mandatory=$true)][object[]]$Packets)
  $seen = @{}
  foreach ($packet in $Packets) {
    $fingerprint = Get-PacketFingerprint $packet
    if ($seen.ContainsKey($fingerprint)) {
      throw 'Duplicate build-intelligence packet detected; deduplicate before cross-project transfer.'
    }
    $seen[$fingerprint] = $true
  }
}

function Expect-Failure {
  param([scriptblock]$Action,[string]$Label)
  try {
    & $Action | Out-Null
  } catch {
    Write-Host "PASS firewall reject: $Label" -ForegroundColor Green
    return
  }
  throw "Firewall self-test expected rejection but accepted: $Label"
}

function Invoke-SelfTest {
  $good = [pscustomobject]@{
    schemaVersion = 1
    originProject = 'sos'
    category = 'storage_recovery'
    finding = 'Unreadable existing persistence must not be treated as an empty writable model.'
    reusablePattern = 'Fail closed on read or migration failure and preserve existing bytes until an explicit recovery path succeeds.'
    verificationPattern = 'Use a structural regression gate plus a failure-injection test and require both in release verification.'
    decision = 'ADOPT'
    evidenceLevel = 'static'
  }
  Assert-BuildPacket $good -ExpectedOrigin 'sos' | Out-Null
  Assert-NoDuplicatePackets -Packets @($good)
  Assert-ReceiverDirection -ExpectedOrigin 'sos' -Receiver 'studio-shmidt'
  if ((Get-ExpectedOriginForPath 'from-sos.generic.json') -ne 'sos') { throw 'SOS channel origin mapping failed.' }
  if ((Get-ExpectedOriginForPath 'from-studio.generic.json') -ne 'studio-shmidt') { throw 'Studio channel origin mapping failed.' }
  Write-Host 'PASS firewall accept: sanitized directional engineering packet' -ForegroundColor Green

  $extra = $good.PSObject.Copy(); $extra | Add-Member -NotePropertyName phoneNumber -NotePropertyValue '0500000000'
  Expect-Failure { Assert-BuildPacket $extra -ExpectedOrigin 'sos' } 'extra field'

  $payload = $good.PSObject.Copy(); $payload.finding = 'Send an SMS message to a contact.'
  Expect-Failure { Assert-BuildPacket $payload -ExpectedOrigin 'sos' } 'project-specific product payload'

  $secret = $good.PSObject.Copy(); $secret.finding = 'Use token ghp_1234567890abcdef for setup.'
  Expect-Failure { Assert-BuildPacket $secret -ExpectedOrigin 'sos' } 'credential-like content'

  $url = $good.PSObject.Copy(); $url.finding = 'See https://example.com/private/path for details.'
  Expect-Failure { Assert-BuildPacket $url -ExpectedOrigin 'sos' } 'external/raw source link'

  Expect-Failure { Assert-BuildPacket $good -ExpectedOrigin 'studio-shmidt' } 'direction/origin mismatch'
  Expect-Failure { Get-ExpectedOriginForPath 'unexpected.json' } 'non-generic channel filename'
  Expect-Failure { Assert-ReceiverDirection -ExpectedOrigin 'sos' -Receiver 'sos' } 'self-origin receiver direction'
  Expect-Failure { Assert-NoDuplicatePackets -Packets @($good, $good.PSObject.Copy()) } 'duplicate generic packet'

  Write-Host 'CROSS-PROJECT BUILD SYNC FIREWALL SELF-TEST: PASS' -ForegroundColor Green
}

if ($SelfTest) { Invoke-SelfTest }
if ($Path) {
  if (-not $ReceiverProject) { throw 'ReceiverProject is required when validating a directional packet file.' }
  if (-not (Test-Path $Path)) { throw "Build-intelligence packet file not found: $Path" }
  $fileInfo = Get-Item $Path
  if ($fileInfo.Length -gt $MaxPacketFileBytes) { throw "Build-intelligence packet file exceeds $MaxPacketFileBytes bytes." }
  $expectedOrigin = Get-ExpectedOriginForPath $Path
  Assert-ReceiverDirection -ExpectedOrigin $expectedOrigin -Receiver $ReceiverProject
  $data = Get-Content $Path -Raw | ConvertFrom-Json
  $packets = @($data)
  if ($packets.Count -eq 0) { throw 'No build-intelligence packets found.' }
  if ($packets.Count -gt $MaxPacketsPerFile) { throw "Too many build-intelligence packets; max is $MaxPacketsPerFile." }
  foreach ($packet in $packets) { Assert-BuildPacket $packet -ExpectedOrigin $expectedOrigin | Out-Null }
  Assert-NoDuplicatePackets -Packets $packets
  Write-Host "CROSS-PROJECT BUILD SYNC FIREWALL: PASS ($($packets.Count) packet(s), origin=$expectedOrigin, receiver=$ReceiverProject)" -ForegroundColor Green
}

if (-not $SelfTest -and -not $Path) { throw 'Use -SelfTest and/or -Path <directional .generic.json> -ReceiverProject <receiver>.' }
