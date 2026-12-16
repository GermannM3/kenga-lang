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
if not exist tb_living_research mkdir tb_living_research
bootstrap\bin\kenga-lite.exe emit-wasm examples\living_agent.kenga -o tb_living_research\living.hex >nul
if errorlevel 1 exit /b 1
node scripts\wasm-run.mjs tb_living_research\living.hex > tb_living_research\wasm.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run --lite examples\living_agent.kenga > tb_living_research\lite.out
if errorlevel 1 exit /b 1
bootstrap\bin\kenga-lite.exe run examples\living_agent.kenga > tb_living_research\more.out
if errorlevel 1 exit /b 1
powershell -NoProfile -Command "$l=(Get-Content 'tb_living_research/lite.out' -Raw) -replace '\r',''; $w=(Get-Content 'tb_living_research/wasm.out' -Raw) -replace '\r',''; $m=(Get-Content 'tb_living_research/more.out' -Raw) -replace '\r',''; if ($l -ne $w -or $l -ne $m) { exit 1 }; if ($l -notmatch '\"status\":\"ok\"') { exit 1 }; if ($l -notmatch 'OK living_agent') { exit 1 }"
if errorlevel 1 (
  echo FAIL: living research full parity/assertions
  exit /b 1
)
rmdir /s /q tb_living_research
echo living research full experiment ok: 5 seeds x 4 groups, wasm/lite/more byte-identical
exit /b 0
