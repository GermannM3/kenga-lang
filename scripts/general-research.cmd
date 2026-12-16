@echo off
setlocal
cd /d "%~dp0\.."
if not exist bootstrap\bin\kenga-lite.exe (
  echo build lite first: bootstrap\build.cmd
  exit /b 1
)
where node >nul 2>&1 || (
  echo node required for wasm host
  exit /b 1
)
where python >nul 2>&1 || (
  echo python required for parity byte report
  exit /b 1
)
if not exist tb_general_research mkdir tb_general_research
bootstrap\bin\kenga-lite.exe emit-wasm examples\general_agent.kenga -o tb_general_research\general.hex >nul
if errorlevel 1 exit /b 1
node scripts\wasm-run.mjs tb_general_research\general.hex > tb_general_research\wasm.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run --lite examples\general_agent.kenga > tb_general_research\lite.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run examples\general_agent.kenga > tb_general_research\more.out
if errorlevel 1 exit /b 1
python scripts\living_parity.py --kind general_agent_report --prefix report_json= --files wasm=tb_general_research\wasm.out lite=tb_general_research\lite.out more=tb_general_research\more.out > tb_general_research\parity.json
if errorlevel 1 exit /b 1
type tb_general_research\parity.json
findstr /C:"\"ok\": true" tb_general_research\parity.json >nul
if errorlevel 1 exit /b 1
findstr /C:"\"status\":\"ok\"" tb_general_research\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"OK general_agent" tb_general_research\lite.out >nul
if errorlevel 1 exit /b 1
rmdir /s /q tb_general_research
echo general research full experiment ok: transfer + continual + self-improvement, wasm/lite/more canonical parity
exit /b 0
