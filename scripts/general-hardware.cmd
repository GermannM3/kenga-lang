@echo off
setlocal
cd /d "%~dp0\.."
where python >nul 2>&1 || (
  echo python required
  exit /b 1
)
python scripts\general_hardware.py --json-out docs\GENERAL_AGENT_HARDWARE.json
exit /b %ERRORLEVEL%
