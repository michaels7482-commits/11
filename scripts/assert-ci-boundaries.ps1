$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

$machineLockPath = Join-Path $RepoRoot 'scripts/run-with-machine-lock.ps1'
$selfHostedWorkflowPath = Join-Path $RepoRoot '.github/workflows/zero-cost-self-hosted.yml'

foreach ($path in @($machineLockPath,$selfHostedWorkflowPath)) {
  if (-not (Test-Path $path)) { throw "CI boundary input missing: $path" }
}

$machineLock = Get-Content $machineLockPath -Raw
$selfHosted = Get-Content $selfHostedWorkflowPath -Raw

if ($machineLock -notmatch '(?s)-File\s+\$Firewall\s+-Path\s+\$packet\.FullName\s+-ReceiverProject\s+[''"]sos[''"]') {
  throw 'Locked SOS CI must validate every build-intelligence packet with ReceiverProject sos.'
}
if ($machineLock -notmatch '\$BoundaryGate\s*=\s*Join-Path\s+\$PSScriptRoot\s+[''"]assert-ci-boundaries\.ps1[''"]') {
  throw 'Locked SOS CI must bind the CI boundary contract.'
}
if ($machineLock -notmatch '(?s)Run-SyntaxGate\s*\r?\nRun-BoundaryGate\s*\r?\nRun-Firewall') {
  throw 'Locked SOS CI must run syntax → boundary → firewall in that order before heavy work.'
}
if ($selfHosted -notmatch 'assert-ci-boundaries\.ps1') {
  throw 'Self-hosted workflow must invoke the CI boundary contract independently before the machine lock.'
}
if ($selfHosted -notmatch 'run-with-machine-lock\.ps1') {
  throw 'Self-hosted verification must delegate heavy work through the shared machine-lock boundary.'
}
if ($selfHosted -match '(?im)^\s*pull_request\s*:') {
  throw 'Private self-hosted verification must not execute automatically from pull_request.'
}
if ($selfHosted -notmatch 'actions/checkout@[0-9a-f]{40}') {
  throw 'Self-hosted checkout must stay pinned to an immutable 40-character commit SHA.'
}
if ($selfHosted -notmatch 'persist-credentials:\s*false') {
  throw 'Self-hosted checkout must keep persist-credentials false.'
}

Write-Host 'CI BOUNDARY CONTRACT: PASS — independent workflow guard, locked ordering and private self-hosted safety are authoritative.' -ForegroundColor Green
exit 0
