@echo off
setlocal
cd /d "%~dp0\\.."
where python >nul 2>&1 || (
  echo python required
  exit /b 1
)
python scripts\\kenga_lm_m3a_runner.py %*
exit /b %ERRORLEVEL%
