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
  echo python required for parity report
  exit /b 1
)
if not exist tb_general_v4_smoke mkdir tb_general_v4_smoke
bootstrap\bin\kenga-lite.exe emit-wasm examples\general_agent_v4_smoke.kenga -o tb_general_v4_smoke\smoke.hex >nul
if errorlevel 1 exit /b 1
node scripts\wasm-run.mjs tb_general_v4_smoke\smoke.hex > tb_general_v4_smoke\wasm.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run --lite examples\general_agent_v4_smoke.kenga > tb_general_v4_smoke\lite.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run examples\general_agent_v4_smoke.kenga > tb_general_v4_smoke\more.out
if errorlevel 1 exit /b 1
python scripts\general_v2_parity.py --kind general_agent_v4_smoke --prefix report_json= --files wasm=tb_general_v4_smoke\wasm.out lite=tb_general_v4_smoke\lite.out more=tb_general_v4_smoke\more.out > tb_general_v4_smoke\parity.json
if errorlevel 1 exit /b 1
type tb_general_v4_smoke\parity.json
findstr /C:"\"ok\": true" tb_general_v4_smoke\parity.json >nul
if errorlevel 1 exit /b 1
findstr /C:"\"status\":\"ok\"" tb_general_v4_smoke\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"\"kind\":\"general_agent_v4_smoke\"" tb_general_v4_smoke\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"\"memory_probe_ok\":1" tb_general_v4_smoke\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"\"forget_probe_ok\":1" tb_general_v4_smoke\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"\"equal_budget_probe_ok\":1" tb_general_v4_smoke\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"\"equivalent\":1" tb_general_v4_smoke\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"\"serialize_restore_equal\":1" tb_general_v4_smoke\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"OK general_agent_v4_smoke" tb_general_v4_smoke\lite.out >nul
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run --lite examples\general_prophet_bridge.kenga > tb_general_v4_smoke\bridge_lite.out
if errorlevel 1 exit /b 1
findstr /C:"OK general_prophet_bridge" tb_general_v4_smoke\bridge_lite.out >nul
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run examples\general_prophet_bridge.kenga > tb_general_v4_smoke\bridge_more.out
if errorlevel 1 exit /b 1
findstr /C:"OK general_prophet_bridge" tb_general_v4_smoke\bridge_more.out >nul
if errorlevel 1 exit /b 1
rmdir /s /q tb_general_v4_smoke
echo general v4 smoke ok: wasm/lite/more four-field parity, memory probes, native bridge separate
exit /b 0
