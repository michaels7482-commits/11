param(
  [string]$Path,
  [switch]$SelfTest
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

function Assert-BuildPacket {
  param([Parameter(Mandatory=$true)]$Packet)

  $names = @($Packet.PSObject.Properties.Name)
  foreach ($required in $RequiredFields) {
    if ($required -notin $names) { throw "Missing required field: $required" }
  }
  foreach ($name in $names) {
    if ($name -notin $RequiredFields) { throw "Forbidden extra field: $name" }
  }

  if ([int]$Packet.schemaVersion -ne 1) { throw 'schemaVersion must equal 1.' }
  if ([string]$Packet.originProject -notin $AllowedOrigins) { throw 'originProject is not allowed.' }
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
    originProject = 'studio-shmidt'
    category = 'evidence_integrity'
    finding = 'A PASS manifest must not be independently generatable without proof that its preceding verification step succeeded.'
    reusablePattern = 'Bind evidence generation to an explicit success handoff from the canonical test step and clear the handoff afterward.'
    verificationPattern = 'Self-test rejection without proof context and assert test-before-evidence ordering in every verification path.'
    decision = 'ADOPT'
    evidenceLevel = 'static'
  }
  Assert-BuildPacket $good | Out-Null
  Write-Host 'PASS firewall accept: sanitized generic engineering packet' -ForegroundColor Green

  $extra = $good.PSObject.Copy(); $extra | Add-Member -NotePropertyName phoneNumber -NotePropertyValue '0500000000'
  Expect-Failure { Assert-BuildPacket $extra } 'extra field'

  $payload = $good.PSObject.Copy(); $payload.finding = 'Send an SMS message to a contact.'
  Expect-Failure { Assert-BuildPacket $payload } 'project-specific product payload'

  $secret = $good.PSObject.Copy(); $secret.finding = 'Use token ghp_1234567890abcdef for setup.'
  Expect-Failure { Assert-BuildPacket $secret } 'credential-like content'

  $url = $good.PSObject.Copy(); $url.finding = 'See https://example.com/private/path for details.'
  Expect-Failure { Assert-BuildPacket $url } 'external/raw source link'

  Write-Host 'CROSS-PROJECT BUILD SYNC FIREWALL SELF-TEST: PASS' -ForegroundColor Green
}

if ($SelfTest) { Invoke-SelfTest }
if ($Path) {
  if (-not (Test-Path $Path)) { throw "Build-intelligence packet file not found: $Path" }
  $data = Get-Content $Path -Raw | ConvertFrom-Json
  $packets = @($data)
  if ($packets.Count -eq 0) { throw 'No build-intelligence packets found.' }
  foreach ($packet in $packets) { Assert-BuildPacket $packet | Out-Null }
  Write-Host "CROSS-PROJECT BUILD SYNC FIREWALL: PASS ($($packets.Count) packet(s))" -ForegroundColor Green
}

if (-not $SelfTest -and -not $Path) { throw 'Use -SelfTest and/or -Path <json>.' }
