param(
  [switch]$InstallAsService
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Repository = 'michaels7482-commits/11'
$WorkflowFile = 'zero-cost-self-hosted.yml'
Set-Location $RepoRoot

function Ensure-Winget {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'winget is unavailable. Install Microsoft App Installer first.' }
}
function Refresh-Path {
  $env:Path = ([Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User'))
}
function Ensure-Package {
  param([string]$Command,[string]$WingetId,[string]$Label)
  if (Get-Command $Command -ErrorAction SilentlyContinue) { Write-Host "OK: $Label" -ForegroundColor Green; return }
  Ensure-Winget
  Write-Host "Installing $Label..." -ForegroundColor Cyan
  & winget install --id $WingetId --exact --accept-source-agreements --accept-package-agreements --silent
  if ($LASTEXITCODE -ne 0) { throw "winget failed installing $Label" }
  Refresh-Path
}
function Ensure-WingetId {
  param([string]$WingetId,[string]$Label)
  Ensure-Winget
  $listed = (& winget list --id $WingetId --exact --accept-source-agreements 2>$null | Out-String)
  if ($LASTEXITCODE -eq 0 -and $listed -match [regex]::Escape($WingetId)) {
    Write-Host "OK: $Label installed." -ForegroundColor Green
    return
  }
  Write-Host "Installing $Label..." -ForegroundColor Cyan
  & winget install --id $WingetId --exact --accept-source-agreements --accept-package-agreements --silent
  if ($LASTEXITCODE -ne 0) { throw "winget failed installing $Label" }
  Refresh-Path
}
function Select-Java17 {
  $root = Join-Path $env:ProgramFiles 'Eclipse Adoptium'
  $candidate = Get-ChildItem $root -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -like 'jdk-17*' } |
    Sort-Object Name -Descending |
    Select-Object -First 1
  if (-not $candidate) { throw "Temurin Java 17 was not found under $root" }
  $env:JAVA_HOME = $candidate.FullName
  $env:Path = "$(Join-Path $candidate.FullName 'bin');$env:Path"
  [Environment]::SetEnvironmentVariable('SOS_JAVA_HOME',$candidate.FullName,'User')
  $line = ((& java -version 2>&1) | Select-Object -First 1).ToString()
  if ($line -notmatch 'version "17(\.|\")') { throw "Java 17 selection failed: $line" }
  Write-Host "Selected Java 17: $($candidate.FullName)" -ForegroundColor Green
}
function Wait-RunnerOnline {
  param([string]$RepositoryName,[string]$Label)
  for ($i=0; $i -lt 60; $i++) {
    $raw = (& gh api "repos/$RepositoryName/actions/runners?per_page=100" 2>&1 | Out-String)
    if ($LASTEXITCODE -eq 0) {
      $payload = $raw | ConvertFrom-Json
      $runner = @($payload.runners) | Where-Object {
        $_.status -eq 'online' -and (@($_.labels | ForEach-Object { $_.name }) -contains $Label)
      } | Select-Object -First 1
      if ($runner) {
        Write-Host "ONLINE runner verified by GitHub: $($runner.name) [$Label]" -ForegroundColor Green
        return $runner.name
      }
    }
    Start-Sleep -Seconds 1
  }
  throw "Runner registration/start completed locally, but GitHub did not report an ONLINE runner with label '$Label'."
}
function Invoke-FreshExactHeadVerification {
  param([string]$RepositoryName,[string]$Workflow)

  $branch = (& git branch --show-current).Trim()
  $headSha = (& git rev-parse HEAD).Trim()
  if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($headSha)) { throw 'Could not resolve the local Git HEAD for exact-head SOS verification.' }
  if ([string]::IsNullOrWhiteSpace($branch)) { throw 'Detached HEAD is not allowed for the zero-cost SOS bootstrap.' }
  $trusted = ($branch -eq 'main' -or $branch -eq 'release-readiness-2026-09-12' -or $branch -like 'ci/*')
  if (-not $trusted) { throw "Refusing to dispatch SOS self-hosted verification from untrusted branch '$branch'." }

  $beforeJson = (& gh run list --repo $RepositoryName --workflow $Workflow --branch $branch --event workflow_dispatch --limit 100 --json databaseId,headSha 2>&1 | Out-String)
  if ($LASTEXITCODE -ne 0) { throw 'Could not snapshot existing SOS workflow_dispatch runs before fresh verification.' }
  $beforeRuns = @()
  if (-not [string]::IsNullOrWhiteSpace($beforeJson)) { $beforeRuns = @($beforeJson | ConvertFrom-Json) }
  $existingIds = @($beforeRuns | ForEach-Object { [string]$_.databaseId })

  Write-Host "Dispatching fresh SOS self-hosted verification for $branch @ $headSha" -ForegroundColor Cyan
  & gh workflow run $Workflow --repo $RepositoryName --ref $branch -f mode=all
  if ($LASTEXITCODE -ne 0) { throw 'Could not dispatch the fresh SOS self-hosted verification workflow.' }

  $run = $null
  for ($i=0; $i -lt 60; $i++) {
    $json = (& gh run list --repo $RepositoryName --workflow $Workflow --branch $branch --event workflow_dispatch --limit 100 --json databaseId,headSha,status,conclusion,url,createdAt 2>&1 | Out-String)
    if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($json)) {
      $runs = @($json | ConvertFrom-Json)
      $run = $runs |
        Where-Object { $_.headSha -eq $headSha -and $existingIds -notcontains [string]$_.databaseId } |
        Sort-Object createdAt -Descending |
        Select-Object -First 1
      if ($run) { break }
    }
    Start-Sleep -Seconds 1
  }
  if (-not $run) { throw "GitHub accepted SOS workflow dispatch, but no NEW workflow_dispatch run for exact head $headSha became visible." }

  Write-Host "Fresh SOS exact-head run found: $($run.databaseId)" -ForegroundColor Green
  & gh run watch $run.databaseId --repo $RepositoryName --exit-status
  if ($LASTEXITCODE -ne 0) { throw "Fresh exact-head SOS self-hosted verification failed. Run: $($run.databaseId)" }

  $finalJson = (& gh run view $run.databaseId --repo $RepositoryName --json headSha,status,conclusion,url 2>&1 | Out-String)
  if ($LASTEXITCODE -ne 0) { throw "Could not read final SOS status for run $($run.databaseId)." }
  $final = $finalJson | ConvertFrom-Json
  if ($final.headSha -ne $headSha) { throw "SOS run $($run.databaseId) completed for unexpected head $($final.headSha); expected $headSha." }
  if ($final.status -ne 'completed' -or $final.conclusion -ne 'success') { throw "SOS run $($run.databaseId) did not complete successfully: status=$($final.status), conclusion=$($final.conclusion)." }

  return [pscustomobject]@{
    RunId = [string]$run.databaseId
    HeadSha = $headSha
    Url = [string]$final.url
  }
}

Write-Host 'SOS — Zero-Cost CI Setup' -ForegroundColor Cyan
Write-Host '========================'
Write-Host 'Private repository. No paid CI. Self-hosted GitHub minutes: 0.'
Write-Host 'Default mode runs under your Windows user so Android SDK/emulator stay visible.'
Write-Host ''
$license = $env:SHMIDT_ANDROID_SDK_LICENSE_ACCEPTED
if ($license -ne 'YES') {
  $license = Read-Host 'Have you read and accepted the Android SDK License at https://developer.android.com/studio/terms ? Type YES to continue'
}
if ($license -ne 'YES') { throw 'Setup stopped because Android SDK license acceptance is required.' }

Write-Host 'Step 1/5 — prerequisites' -ForegroundColor Cyan
Ensure-Package -Command 'git' -WingetId 'Git.Git' -Label 'Git for Windows'
Ensure-Package -Command 'python' -WingetId 'Python.Python.3.13' -Label 'Python 3'
Ensure-Package -Command 'node' -WingetId 'OpenJS.NodeJS' -Label 'Node.js'
Ensure-Package -Command 'gh' -WingetId 'GitHub.cli' -Label 'GitHub CLI'
Ensure-WingetId -WingetId 'EclipseAdoptium.Temurin.17.JDK' -Label 'Java 17 JDK'
Refresh-Path
Select-Java17

Write-Host 'Step 2/5 — Android SDK + real local Build/QA under shared machine lock' -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'setup-android-sdk.ps1') -AcceptAndroidSdkLicense
if ($LASTEXITCODE -ne 0) { throw 'Android SDK setup failed.' }
& (Join-Path $PSScriptRoot 'run-with-machine-lock.ps1') -Script (Join-Path $PSScriptRoot 'local-ci.ps1') -Arguments @('-Mode','all')
if ($LASTEXITCODE -ne 0) { throw 'Local SOS Build/QA failed. Runner registration is blocked until this passes.' }

Write-Host 'Step 3/5 — GitHub browser authorization' -ForegroundColor Cyan
& gh auth status --hostname github.com *> $null
if ($LASTEXITCODE -ne 0) {
  Write-Host 'GitHub will open in the browser for one approval; no runner token needs to be copied.' -ForegroundColor Yellow
  & gh auth login --hostname github.com --web --git-protocol https --skip-ssh-key --scopes repo
  if ($LASTEXITCODE -ne 0) { throw 'GitHub browser authorization did not complete.' }
}
$tokenJson = (& gh api --method POST 'repos/michaels7482-commits/11/actions/runners/registration-token' 2>&1 | Out-String)
if ($LASTEXITCODE -ne 0) { throw "Could not create short-lived runner token. GitHub CLI said: $tokenJson" }
$tokenObj = $tokenJson | ConvertFrom-Json
$token = [string]$tokenObj.token
if ([string]::IsNullOrWhiteSpace($token)) { throw 'GitHub returned an empty runner token.' }

Write-Host 'Step 4/5 — register/start private SOS runner + ONLINE verification' -ForegroundColor Cyan
try {
  $runnerScript = Join-Path $PSScriptRoot 'setup-self-hosted-runner.ps1'
  if ($InstallAsService) { & $runnerScript -RunnerToken $token -InstallAsService }
  else { & $runnerScript -RunnerToken $token -StartForCurrentUser }
  if ($LASTEXITCODE -ne 0) { throw 'SOS self-hosted runner setup failed.' }
} finally {
  $token = $null
  $tokenObj = $null
  $tokenJson = $null
}
$onlineRunner = Wait-RunnerOnline -RepositoryName $Repository -Label 'sos-zero-cost'

Write-Host 'Step 5/5 — fresh exact-head Build + QA + emulator verification' -ForegroundColor Cyan
$verification = Invoke-FreshExactHeadVerification -RepositoryName $Repository -Workflow $WorkflowFile

Write-Host ''
Write-Host 'SOS ZERO-COST SETUP + VERIFICATION PASS boundary:' -ForegroundColor Green
Write-Host '- local Build + QA executed before runner registration under the shared Studio/SOS machine lock'
Write-Host "- private self-hosted runner ONLINE verified by GitHub: $onlineRunner"
if (-not $InstallAsService) { Write-Host '- current-user startup launcher installed so Android SDK/emulator remain visible after logon' }
Write-Host "- NEW exact-head self-hosted verification SUCCESS: run $($verification.RunId) @ $($verification.HeadSha)"
Write-Host '- self-hosted workflow executed Build + QA + full API 35 emulator smoke'
Write-Host '- GitHub-hosted minutes used by this lane: 0'
Write-Host '- real-device/SIM direct-send remains separate and is NOT claimed by this setup'
