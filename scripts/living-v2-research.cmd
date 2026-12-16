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
if not exist tb_living_v2_research mkdir tb_living_v2_research
bootstrap\bin\kenga-lite.exe emit-wasm examples\living_agent_v2.kenga -o tb_living_v2_research\living_v2.hex >nul
if errorlevel 1 exit /b 1
node scripts\wasm-run.mjs tb_living_v2_research\living_v2.hex > tb_living_v2_research\wasm.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run --lite examples\living_agent_v2.kenga > tb_living_v2_research\lite.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run examples\living_agent_v2.kenga > tb_living_v2_research\more.out
if errorlevel 1 exit /b 1
python scripts\living_parity.py --kind living_v2_report --prefix report_json= --files wasm=tb_living_v2_research\wasm.out lite=tb_living_v2_research\lite.out more=tb_living_v2_research\more.out > tb_living_v2_research\parity.json
if errorlevel 1 exit /b 1
type tb_living_v2_research\parity.json
findstr /C:"\"ok\": true" tb_living_v2_research\parity.json >nul
if errorlevel 1 exit /b 1
findstr /C:"OK living_agent_v2" tb_living_v2_research\lite.out >nul
if errorlevel 1 exit /b 1
rmdir /s /q tb_living_v2_research
echo living v2 research full experiment ok: seeds 201-205 x 4 groups, wasm/lite/more canonical parity
exit /b 0
