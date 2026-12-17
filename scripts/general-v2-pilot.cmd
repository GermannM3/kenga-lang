@echo off
setlocal
cd /d "%~dp0\.."
where python >nul 2>&1 || (
  echo python required
  exit /b 1
)
python scripts\general_v2_runner.py --mode pilot %*
exit /b %ERRORLEVEL%
