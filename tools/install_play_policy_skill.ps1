param(
  [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
)

$ErrorActionPreference='Stop'

function Fail([string]$Message,[int]$Code=2) {
  Write-Host "PLAY_POLICY_SKILL_FAIL: $Message" -ForegroundColor Red
  exit $Code
}

$android=Get-Command android -ErrorAction SilentlyContinue
if(-not $android){
  Fail 'Official Android CLI is not installed/available. No fallback copy of the Google skill is used.' 3
}

Set-Location $ProjectRoot
Write-Host 'Installing/updating official Google Android play-policy-insights skill into this project...' -ForegroundColor Cyan

& android skills add play-policy-insights --project=.
if($LASTEXITCODE -ne 0){
  Fail 'android skills add play-policy-insights failed.' 4
}

Write-Host 'PLAY_POLICY_SKILL_READY=1' -ForegroundColor Green
Write-Host 'Source of skill: official android/skills repository maintained by Google/Android.' -ForegroundColor Green
exit 0
