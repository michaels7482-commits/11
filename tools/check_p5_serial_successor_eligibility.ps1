param(
  [long]$RunId = 35626407788,
  [int]$QueueCeilingHours = 24
)
$ErrorActionPreference='Stop'
$Repo='michaels7482-commits/11'
function Fail([string]$m,[int]$c=2){ Write-Host "P5_SUCCESSOR_NOT_ELIGIBLE: $m" -ForegroundColor Yellow; exit $c }
if(-not (Get-Command gh -ErrorAction SilentlyContinue)){ Fail 'GitHub CLI unavailable' 10 }

$runJson=(& gh api "repos/$Repo/actions/runs/$RunId" 2>$null | Out-String)
if($LASTEXITCODE -ne 0){ Fail 'cannot read owner run' 11 }
$run=$runJson | ConvertFrom-Json
$created=[DateTimeOffset]::Parse($run.created_at).UtcDateTime
$jobsJson=(& gh api "repos/$Repo/actions/runs/$RunId/jobs?per_page=100" 2>$null | Out-String)
if($LASTEXITCODE -ne 0){ Fail 'cannot read owner jobs' 12 }
$jobs=$jobsJson | ConvertFrom-Json
$artJson=(& gh api "repos/$Repo/actions/runs/$RunId/artifacts?per_page=100" 2>$null | Out-String)
if($LASTEXITCODE -ne 0){ Fail 'cannot read owner artifacts' 13 }
$arts=$artJson | ConvertFrom-Json

$running=@($jobs.jobs | Where-Object { $_.status -eq 'in_progress' })
if($running.Count -gt 0){ Fail 'heavy owner is running; overlap forbidden' 20 }
if([int]$arts.total_count -gt 0){ Fail 'owner has runtime artifacts; evidence must be processed before successor' 21 }

# Durable P5 evidence is persisted on timestamped evidence/sos-p5-runtime-* or
# evidence/sos-p5-pass-* branches. A branch timestamp at/after this owner's
# created_at is enough to fail closed and force evidence processing first.
$refsJson=(& gh api "repos/$Repo/git/matching-refs/heads/evidence/sos-p5" 2>$null | Out-String)
if($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($refsJson)){
  $refs=@($refsJson | ConvertFrom-Json)
  foreach($ref in $refs){
    if([string]$ref.ref -match 'refs/heads/evidence/sos-p5-(runtime|pass)-(\d{8})-(\d{6})$'){
      $stamp=[DateTime]::ParseExact(($Matches[2]+$Matches[3]),'yyyyMMddHHmmss',[Globalization.CultureInfo]::InvariantCulture,[Globalization.DateTimeStyles]::AssumeUniversal).ToUniversalTime()
      if($stamp -ge $created.AddMinutes(-2)){ Fail "durable P5 $($Matches[1]) evidence exists in current owner window: $($ref.ref)" 21 }
    }
  }
}

$eligible=$false
if($run.status -eq 'queued'){
  $age=[DateTime]::UtcNow-$created
  if($age.TotalHours -lt $QueueCeilingHours){ Fail "owner still queued below ${QueueCeilingHours}h ceiling" 22 }
  $eligible=$true
} elseif($run.status -eq 'completed') {
  $eligible=$true
} else {
  Fail "owner status is $($run.status); serialized transfer not safe" 23
}
if(-not $eligible){ Fail 'eligibility not proven' 24 }
Write-Host "P5_SERIAL_SUCCESSOR_ELIGIBLE=1 owner_run=$RunId artifacts=0 running_jobs=0 durable_runtime_or_pass_evidence=0" -ForegroundColor Green
exit 0
