param(
  [string]$UpstreamCommit = '75048278f4866f0d8bde26f6f9aa3b8d39dca870'
)

$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$InstallRoot=Join-Path $env:LOCALAPPDATA 'RamzorSOS\DesktopCommanderFixed'
$PkgRoot=Join-Path $InstallRoot 'node_modules\@wonderwhy-er\desktop-commander'
$Entry=Join-Path $PkgRoot 'dist\index.js'
$Marker=Join-Path $InstallRoot 'PINNED_COMMIT.txt'
$Spec="github:wonderwhy-er/DesktopCommanderMCP#$UpstreamCommit"

function Test-Ready {
  if(-not (Test-Path -LiteralPath $Entry)){ return $false }
  if(-not (Test-Path -LiteralPath $Marker)){ return $false }
  return ((Get-Content -Raw -LiteralPath $Marker).Trim() -eq $UpstreamCommit)
}

if(Test-Ready){
  Write-Host "DESKTOP_COMMANDER_FIXED_READY commit=$UpstreamCommit"
  exit 0
}

$npm=Get-Command npm.cmd -ErrorAction SilentlyContinue
if(-not $npm){ $npm=Get-Command npm -ErrorAction SilentlyContinue }
if(-not $npm){ throw 'npm unavailable for fixed Desktop Commander install.' }

if(Test-Path -LiteralPath $InstallRoot){
  $backup="$InstallRoot.bad.$([DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss'))"
  Move-Item -LiteralPath $InstallRoot -Destination $backup -Force
}
New-Item -ItemType Directory -Force -Path $InstallRoot | Out-Null

& $npm.Source install --prefix $InstallRoot $Spec
if($LASTEXITCODE -ne 0){ throw "Fixed Desktop Commander install failed: $LASTEXITCODE" }
if(-not (Test-Path -LiteralPath $Entry)){ throw "Fixed Desktop Commander entrypoint missing: $Entry" }

[IO.File]::WriteAllText($Marker,$UpstreamCommit+[Environment]::NewLine,[Text.UTF8Encoding]::new($false))
$node=Get-Command node.exe -ErrorAction SilentlyContinue
if(-not $node){ $node=Get-Command node -ErrorAction Stop }
& $node.Source $Entry --help | Out-Null
if($LASTEXITCODE -ne 0){ throw "Fixed Desktop Commander smoke check failed: $LASTEXITCODE" }

Write-Host "DESKTOP_COMMANDER_FIXED_INSTALL_PASS commit=$UpstreamCommit entry=$Entry"
