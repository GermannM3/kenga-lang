@echo off
setlocal
cd /d "%~dp0\.."

if not exist bootstrap\bin\kenga-lite.exe (
  echo build lite first: bootstrap\build.cmd
  exit /b 1
)

echo === emit-c --kv examples\selfhost\kenga_lite.kenga ===
bootstrap\bin\kenga-lite.exe emit-c --kv examples\selfhost\kenga_lite.kenga -o bootstrap\kenga_lite.gen.c
if errorlevel 1 exit /b 1

set VCVARS=C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat
if exist "%VCVARS%" (
  call "%VCVARS%" >nul
  cl /nologo /O2 /TC /Ibootstrap\generated bootstrap\kenga_lite.gen.c /Fe:bootstrap\bin\kenga-lite-gen.exe /Fo:bootstrap\bin\kenga_lite_gen.obj /link winhttp.lib
  if errorlevel 1 exit /b 1
) else (
  where gcc >nul 2>&1
  if errorlevel 1 (
    echo no compiler found ^(need MSVC vcvars or gcc^)
    exit /b 1
  )
  gcc -O2 -std=c99 -Ibootstrap\generated bootstrap\kenga_lite.gen.c -lm -o bootstrap\bin\kenga-lite-gen.exe
  if errorlevel 1 exit /b 1
)

echo.
echo === run generated self-host lite ===
bootstrap\bin\kenga-lite-gen.exe
if errorlevel 1 exit /b 1
echo.
echo OK: chicken-egg path for lite works (no Rust)
