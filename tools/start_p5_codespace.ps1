param(
  [int]$MIN_FREE_CORE_HOURS = 4,
  [double]$MIN_FREE_STORAGE_GB_MONTH = 8
)

$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$Repo='michaels7482-commits/11'
$Branch='candidate/sos-integrated-2026-09-12'
$Devcontainer='.devcontainer/p5/devcontainer.json'
$DisplayName='SOS-P5-EXACT-APK'
$IdleTimeout='15m'
$Retention='1h'

function Fail([string]$Message,[int]$Code=2) {
  Write-Host "P5_CODESPACES_BLOCKED: $Message" -ForegroundColor Red
  exit $Code
}
function GhJson([string[]]$Args,[int]$Code) {
  $raw=& gh @Args 2>&1
  if($LASTEXITCODE -ne 0){ Fail (($raw | Out-String).Trim()) $Code }
  try { return (($raw | Out-String) | ConvertFrom-Json) }
  catch { Fail "GitHub response was not valid JSON for: gh $($Args -join ' ')" $Code }
}

if(-not (Get-Command gh -ErrorAction SilentlyContinue)){
  Fail 'GitHub CLI (gh) is not installed. No Codespace was created.' 10
}
& gh auth status --hostname github.com 1>$null 2>$null
if($LASTEXITCODE -ne 0){
  Fail 'GitHub CLI is not authenticated. No Codespace was created.' 11
}

$user=GhJson @('api','/user') 12
$username=[string]$user.login
$plan=([string]$user.plan.name).ToLowerInvariant()
if([string]::IsNullOrWhiteSpace($username)){ Fail 'Could not identify the authenticated GitHub user.' 13 }

switch($plan){
  'free' { $includedCoreHours=120.0; $includedStorageGbMonth=15.0 }
  'pro'  { $includedCoreHours=180.0; $includedStorageGbMonth=20.0 }
  default { Fail "GitHub plan '$plan' is not covered by this no-cost personal-account guard." 14 }
}

$now=Get-Date
$usagePath="/users/$username/settings/billing/usage/summary?year=$($now.Year)&month=$($now.Month)&product=codespaces"
$usage=GhJson @('api',$usagePath) 15
$items=@($usage.usageItems)
$usedCoreHours=0.0
$usedStorageGbMonth=0.0
$netAmount=0.0
foreach($item in $items){
  if(([string]$item.product).ToLowerInvariant() -ne 'codespaces'){ continue }
  $netAmount += [double]$item.netAmount
  $sku=([string]$item.sku).ToLowerInvariant()
  $qty=[double]$item.grossQuantity
  if($sku -match '^codespaces_compute_d(2|4|8|16|32)$'){
    $usedCoreHours += $qty * [double]$Matches[1]
  } elseif($sku -in @('codespaces_storage','codespaces_prebuild_storage')) {
    $usedStorageGbMonth += $qty
  }
}

if($netAmount -gt 0.000001){
  Fail (("Current Codespaces usage already contains billable net amount {0:N2}; zero-cost guard refuses new compute." -f $netAmount)) 16
}
$remainingCore=[math]::Max(0.0,$includedCoreHours-$usedCoreHours)
$remainingStorage=[math]::Max(0.0,$includedStorageGbMonth-$usedStorageGbMonth)
if($remainingCore -lt $MIN_FREE_CORE_HOURS){
  Fail "Only $([math]::Round($remainingCore,2)) included core-hours remain; requires at least $MIN_FREE_CORE_HOURS." 17
}
if($remainingStorage -lt $MIN_FREE_STORAGE_GB_MONTH){
  Fail "Only $([math]::Round($remainingStorage,2)) included GB-month storage remain; requires at least $MIN_FREE_STORAGE_GB_MONTH." 18
}

$encodedRef=[uri]::EscapeDataString($Branch)
$machines=GhJson @('api','--method','GET',"repos/$Repo/codespaces/machines?ref=$encodedRef") 19
$candidates=@($machines.machines | Where-Object {
  ([string]$_.operating_system).ToLowerInvariant() -eq 'linux' -and
  [int]$_.cpus -ge 2 -and
  [double]$_.memory_in_bytes -ge 8GB -and
  [double]$_.storage_in_bytes -ge 32GB
} | Sort-Object @{Expression={[int]$_.cpus}}, @{Expression={[double]$_.memory_in_bytes}}, @{Expression={[double]$_.storage_in_bytes}})
if($candidates.Count -eq 0){ Fail 'No available Linux Codespaces machine meets 2 CPU / 8 GB RAM / 32 GB storage.' 20 }
$machine=$candidates[0]

# Conservative compute guard: require enough remaining included core-hours for
# at least a 30-minute session on the selected machine, in addition to the fixed floor above.
$sessionCoreNeed=[double]$machine.cpus * 0.5
if($remainingCore -lt [math]::Max($MIN_FREE_CORE_HOURS,$sessionCoreNeed)){
  Fail "Selected machine would not fit the remaining included compute guard." 21
}

Write-Host 'SOS P5 Codespaces â ZERO-COST GUARD PASS' -ForegroundColor Green
Write-Host "plan=$plan remaining_core_hours=$([math]::Round($remainingCore,2)) remaining_storage_gb_month=$([math]::Round($remainingStorage,2))"
Write-Host "machine=$($machine.name) cpus=$($machine.cpus) memory_gb=$([math]::Round([double]$machine.memory_in_bytes/1GB,1))"
Write-Host 'Creating Codespace. This script never changes budgets, payment methods, or spending limits.' -ForegroundColor Cyan

$args=@(
  'codespace','create',
  '-R',$Repo,
  '-b',$Branch,
  '--devcontainer-path',$Devcontainer,
  '-m',[string]$machine.name,
  '--display-name',$DisplayName,
  '--idle-timeout',$IdleTimeout,
  '--retention-period',$Retention,
  '--status'
)
$out=& gh @args 2>&1
$rc=$LASTEXITCODE
$out | ForEach-Object { Write-Host $_ }
if($rc -ne 0){ Fail 'Codespace creation did not complete. No P5 PASS is claimed.' 22 }

Write-Host 'P5_CODESPACE_CREATED=1' -ForegroundColor Green
Write-Host 'The P5 devcontainer will run the current-gate dispatcher automatically. PASS is valid only if immutable P5 evidence is published.' -ForegroundColor Yellow
exit 0
