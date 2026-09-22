@echo off
setlocal EnableExtensions
title SOS - BIOS Virtualization + Auto Resume

net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "AUTO=%STARTUP%\SOS_AUTO_RESUME.cmd"

> "%AUTO%" echo @echo off
>>"%AUTO%" echo setlocal
>>"%AUTO%" echo start "REMOTE DESKTOP COMMANDER - KEEP OPEN" powershell -WindowStyle Minimized -NoExit -NoProfile -ExecutionPolicy Bypass -Command "npx @wonderwhy-er/desktop-commander@latest remote"
>>"%AUTO%" echo timeout /t 5 /nobreak ^>nul
>>"%AUTO%" echo if exist "%%USERPROFILE%%\sos-ci-runner\run.cmd" start "SOS GITHUB RUNNER" /min "%%USERPROFILE%%\sos-ci-runner\run.cmd"
>>"%AUTO%" echo exit /b

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show('המחשב ייכנס עכשיו ישירות ל-BIOS/UEFI.`n`nבלוח ASUS PRIME Z370-P:`nAdvanced > CPU Configuration > Intel Virtualization Technology > Enabled`n`nאחר כך F10 > Save & Exit.`n`nלא לשנות שום הגדרה אחרת.`n`nאחרי Windows: Remote Desktop Commander וה-SOS runner ינסו לעלות לבד.','SOS - הפעלת וירטואליזציה','OK','Information') | Out-Null"

shutdown /r /fw /t 5
