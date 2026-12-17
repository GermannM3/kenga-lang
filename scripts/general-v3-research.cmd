@echo off
setlocal
cd /d "%~dp0\.."
where python >nul 2>&1 || (
  echo python required
  exit /b 1
)
if "%GENERAL_V3_SEEDS%"=="" set GENERAL_V3_SEEDS=501-520
if "%GENERAL_V3_SHARD_SIZE%"=="" set GENERAL_V3_SHARD_SIZE=2
python scripts\general_v3_runner.py --mode extended --seeds "%GENERAL_V3_SEEDS%" --shard-size %GENERAL_V3_SHARD_SIZE% %*
exit /b %ERRORLEVEL%
