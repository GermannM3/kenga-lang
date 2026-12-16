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
if not exist tb_wasm mkdir tb_wasm
for %%f in (examples\hello.kenga examples\selfhost\fact_lite.kenga examples\selfhost\bitops.kenga examples\selfhost\float_lite.kenga examples\selfhost\wasm_f64.kenga examples\selfhost\wasm_kit.kenga examples\selfhost\wasm_list.kenga examples\selfhost\wasm_nn.kenga examples\selfhost\wasm_str.kenga examples\selfhost\wasm_text.kenga examples\selfhost\wasm_report.kenga examples\selfhost\wasm_map.kenga examples\selfhost\wasm_data.kenga examples\agent_json.kenga) do (
  echo == wasm %%f
  bootstrap\bin\kenga-lite.exe emit-wasm %%f -o tb_wasm\out.hex
  if errorlevel 1 exit /b 1
  node scripts\wasm-run.mjs tb_wasm\out.hex > tb_wasm\wasm.out
  if errorlevel 1 exit /b 1
  bootstrap\bin\kenga-lite.exe run --lite %%f > tb_wasm\host.out
  if errorlevel 1 exit /b 1
  powershell -NoProfile -Command "$a=(Get-Content 'tb_wasm/host.out' -Raw) -replace '\r',''; $b=(Get-Content 'tb_wasm/wasm.out' -Raw) -replace '\r',''; if ($a -ne $b) { exit 1 }"
  if errorlevel 1 (
    echo FAIL: output mismatch for %%f
    exit /b 1
  )
)
echo == agent_json triple parity (wasm/lite/more)
bootstrap\bin\kenga-lite.exe run examples\agent_json.kenga > tb_wasm\more.out
if errorlevel 1 exit /b 1
powershell -NoProfile -Command "$m=(Get-Content 'tb_wasm/more.out' -Raw) -replace '\r',''; $h=(Get-Content 'tb_wasm/host.out' -Raw) -replace '\r',''; $w=(Get-Content 'tb_wasm/wasm.out' -Raw) -replace '\r',''; if ($m -ne $h -or $m -ne $w) { exit 1 }"
if errorlevel 1 (
  echo FAIL: agent_json parity mismatch
  exit /b 1
)
rmdir /s /q tb_wasm
echo WASM smoke ok
exit /b 0
