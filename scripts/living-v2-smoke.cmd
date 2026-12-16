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
if not exist tb_living_v2 mkdir tb_living_v2
bootstrap\bin\kenga-lite.exe emit-wasm examples\living_agent_v2_smoke.kenga -o tb_living_v2\smoke.hex >nul
if errorlevel 1 exit /b 1
node scripts\wasm-run.mjs tb_living_v2\smoke.hex > tb_living_v2\wasm.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run --lite examples\living_agent_v2_smoke.kenga > tb_living_v2\lite.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run examples\living_agent_v2_smoke.kenga > tb_living_v2\more.out
if errorlevel 1 exit /b 1
python scripts\living_parity.py --kind living_v2_smoke --prefix SMOKE_REPORT= --files wasm=tb_living_v2\wasm.out lite=tb_living_v2\lite.out more=tb_living_v2\more.out > tb_living_v2\parity.json
if errorlevel 1 exit /b 1
type tb_living_v2\parity.json
findstr /C:"\"ok\": true" tb_living_v2\parity.json >nul
if errorlevel 1 exit /b 1
findstr /C:"\"status\":\"ok\"" tb_living_v2\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"\"accepted\":true" tb_living_v2\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"\"accepted\":false" tb_living_v2\lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"OK living_agent_v2_smoke" tb_living_v2\lite.out >nul
if errorlevel 1 exit /b 1
rmdir /s /q tb_living_v2
echo living v2 smoke ok: wasm/lite/more normalized+canonical parity (raw bytes published above)
exit /b 0
