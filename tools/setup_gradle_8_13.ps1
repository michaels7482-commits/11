param(
  [string]$InstallRoot = "$env:USERPROFILE\tools"
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Version = '8.13'
$ExpectedSha256 = '20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78'
$File = "gradle-$Version-bin.zip"
$Url = "https://services.gradle.org/distributions/$File"
$GradleHome = Join-Path $InstallRoot "gradle-$Version"

if (Test-Path (Join-Path $GradleHome 'bin\gradle.bat')) {
  Write-Host "Gradle $Version already installed at $GradleHome" -ForegroundColor Green
} else {
  New-Item -ItemType Directory -Force -Path $InstallRoot | Out-Null
  $zip = Join-Path $env:TEMP $File
  Write-Host "Downloading Gradle $Version..." -ForegroundColor Cyan
  Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $zip
  $actual = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actual -ne $ExpectedSha256) {
    Remove-Item $zip -Force -ErrorAction SilentlyContinue
    throw "Gradle archive SHA-256 mismatch. Expected $ExpectedSha256, got $actual"
  }
  Write-Host 'Gradle checksum verified.' -ForegroundColor Green
  Expand-Archive -Path $zip -DestinationPath $InstallRoot -Force
  Remove-Item $zip -Force
}

$bin = Join-Path $GradleHome 'bin'
$userPath = [Environment]::GetEnvironmentVariable('Path','User')
if (($userPath -split ';') -notcontains $bin) {
  $newPath = if ([string]::IsNullOrWhiteSpace($userPath)) { $bin } else { "$userPath;$bin" }
  [Environment]::SetEnvironmentVariable('Path',$newPath,'User')
}
$env:Path = "$bin;$env:Path"

& (Join-Path $bin 'gradle.bat') --version
if ($LASTEXITCODE -ne 0) { throw 'Gradle verification failed.' }
Write-Host "Gradle $Version bootstrap PASS" -ForegroundColor Green
