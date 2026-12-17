@echo off
setlocal
cd /d "%~dp0\.."
where python >nul 2>&1 || (
  echo python required
  exit /b 1
)
if "%GENERAL_V5_SEEDS%"=="" set GENERAL_V5_SEEDS=701-720
if "%GENERAL_V5_SHARD_SIZE%"=="" set GENERAL_V5_SHARD_SIZE=2
python scripts\general_v5_runner.py --mode extended --seeds "%GENERAL_V5_SEEDS%" --shard-size %GENERAL_V5_SHARD_SIZE% %*
exit /b %ERRORLEVEL%
