@echo off
setlocal
cd /d "%~dp0\.."
where python >nul 2>&1 || (
  echo python required
  exit /b 1
)
if "%GENERAL_V2_SEEDS%"=="" set GENERAL_V2_SEEDS=401-420
if "%GENERAL_V2_SHARD_SIZE%"=="" set GENERAL_V2_SHARD_SIZE=2
python scripts\general_v2_runner.py --mode extended --seeds "%GENERAL_V2_SEEDS%" --shard-size %GENERAL_V2_SHARD_SIZE% %*
exit /b %ERRORLEVEL%
