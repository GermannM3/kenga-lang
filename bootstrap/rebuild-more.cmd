@echo off
setlocal
cd /d "%~dp0\.."

if not exist bootstrap\bin\kenga-lite.exe (
  echo build lite first: bootstrap\build.cmd
  exit /b 1
)

echo === emit-c --kv kenga\compiler\more.kenga ===
bootstrap\bin\kenga-lite.exe emit-c --kv kenga\compiler\more.kenga -o bootstrap\more.gen.c
if errorlevel 1 exit /b 1

set VCVARS=C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat
if exist "%VCVARS%" (
  call "%VCVARS%" >nul
  cl /nologo /O2 /TC /Ibootstrap\generated bootstrap\more.gen.c /Fe:bootstrap\bin\kenga-more-gen.exe /Fo:bootstrap\bin\kenga_more_gen.obj
  if errorlevel 1 exit /b 1
) else (
  where gcc >nul 2>&1
  if errorlevel 1 (
    echo no compiler found ^(need MSVC vcvars or gcc^)
    exit /b 1
  )
  gcc -O2 -std=c99 -Ibootstrap\generated bootstrap\more.gen.c -lm -o bootstrap\bin\kenga-more-gen.exe
  if errorlevel 1 exit /b 1
)

echo.
echo === self-test of generated full compiler ===
bootstrap\bin\kenga-more-gen.exe
if errorlevel 1 exit /b 1
echo.
echo OK: full more compiler rebuilt from Kenga (no Rust)
