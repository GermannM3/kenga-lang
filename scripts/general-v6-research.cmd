@echo off
setlocal
cd /d "%~dp0\.."
where python >nul 2>&1 || (
  echo python required
  exit /b 1
)
if "%GENERAL_V6_SEEDS%"=="" set GENERAL_V6_SEEDS=801-820
if "%GENERAL_V6_SHARD_SIZE%"=="" set GENERAL_V6_SHARD_SIZE=2
python scripts\general_v6_runner.py --mode extended --seeds "%GENERAL_V6_SEEDS%" --shard-size %GENERAL_V6_SHARD_SIZE% %*
exit /b %ERRORLEVEL%
