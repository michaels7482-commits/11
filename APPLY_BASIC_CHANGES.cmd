@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel%==0 (
  py -3 tools\apply_operator_config.py
) else (
  python tools\apply_operator_config.py
)
if errorlevel 1 (
  echo.
  echo SOS basic-change validation FAILED. Do not build or publish this state.
  exit /b 1
)
echo.
echo SOS basic changes applied and checked successfully.
exit /b 0
