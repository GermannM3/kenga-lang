@echo off
setlocal
cd /d "%~dp0\.."
where python >nul 2>&1 || (
  echo python required
  exit /b 1
)
if "%GENERAL_V4_SEEDS%"=="" set GENERAL_V4_SEEDS=601-620
if "%GENERAL_V4_SHARD_SIZE%"=="" set GENERAL_V4_SHARD_SIZE=2
python scripts\general_v4_runner.py --mode extended --seeds "%GENERAL_V4_SEEDS%" --shard-size %GENERAL_V4_SHARD_SIZE% %*
exit /b %ERRORLEVEL%
