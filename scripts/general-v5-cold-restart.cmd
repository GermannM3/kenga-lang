@echo off
setlocal
cd /d "%~dp0\.."
where python >nul 2>&1 || (
  echo python required
  exit /b 1
)
python scripts\general_v5_cold_restart.py %*
exit /b %ERRORLEVEL%
