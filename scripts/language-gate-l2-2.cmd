@echo off
setlocal
cd /d "%~dp0\.."
where python >nul 2>&1 || (
  echo python required
  exit /b 1
)
python scripts\language_gate_l2_2.py %*
exit /b %ERRORLEVEL%
