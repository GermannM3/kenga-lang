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
if not exist tb_living mkdir tb_living
bootstrap\bin\kenga-lite.exe emit-wasm examples\living_agent_smoke.kenga -o tb_living\smoke.hex >nul
if errorlevel 1 exit /b 1
node scripts\wasm-run.mjs tb_living\smoke.hex > tb_living\wasm.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run --lite examples\living_agent_smoke.kenga > tb_living\lite.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run examples\living_agent_smoke.kenga > tb_living\more.out
if errorlevel 1 exit /b 1
powershell -NoProfile -Command "$l=(Get-Content 'tb_living/lite.out' -Raw) -replace '\r',''; $w=(Get-Content 'tb_living/wasm.out' -Raw) -replace '\r',''; $m=(Get-Content 'tb_living/more.out' -Raw) -replace '\r',''; if ($l -ne $w -or $l -ne $m) { exit 1 }; if ($l -notmatch '\"status\":\"ok\"') { exit 1 }; if ($l -notmatch '\"accepted\":true') { exit 1 }; if ($l -notmatch '\"accepted\":false') { exit 1 }; if ($l -notmatch '\"checksum_mismatch\"') { exit 1 }"
if errorlevel 1 (
  echo FAIL: living smoke parity/assertions
  exit /b 1
)
echo living smoke ok: wasm/lite/more byte-identical (1 seed, 4 controls + accept/rollback)
bootstrap\bin\kenga-lite.exe run --lite examples\living_prophet_bridge.kenga > tb_living\bridge_lite.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run examples\living_prophet_bridge.kenga > tb_living\bridge_more.out
if errorlevel 1 exit /b 1
findstr /C:"OK living_prophet_bridge" tb_living\bridge_lite.out >nul
if errorlevel 1 exit /b 1
findstr /C:"OK living_prophet_bridge" tb_living\bridge_more.out >nul
if errorlevel 1 exit /b 1
rmdir /s /q tb_living
echo living prophet bridge ok (lite/more)
exit /b 0
