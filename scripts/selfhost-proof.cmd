@echo off
setlocal
cd /d "%~dp0\.."

if not exist bootstrap\bin\kenga-lite.exe (
  echo build lite first: bootstrap\build.cmd
  exit /b 1
)
where gcc >nul 2>&1 || (
  echo no gcc found - use Git Bash: bash scripts/selfhost-proof.sh
  exit /b 1
)

if not exist tb_proof mkdir tb_proof

echo == gen0: emit-c --kv kenga\compiler\more.kenga
bootstrap\bin\kenga-lite.exe emit-c --kv kenga\compiler\more.kenga -o tb_proof\gen0.c
if errorlevel 1 exit /b 1
gcc -O2 -std=c99 -Ibootstrap/generated tb_proof\gen0.c -lm -o tb_proof\gen1.exe
if errorlevel 1 exit /b 1

echo == gen1 self-test
tb_proof\gen1.exe > tb_proof\gen1.out
if errorlevel 1 (
  echo FAIL: gen1 self-test failed
  rmdir /s /q tb_proof
  exit /b 1
)

echo == gen1 compiles more.kenga by itself -^> gen2.c
tb_proof\gen1.exe kenga\emit\lower_kv.kenga kenga\compiler\more.kenga tb_proof\gen2.c
if errorlevel 1 exit /b 1

fc /b tb_proof\gen0.c tb_proof\gen2.c >nul
if errorlevel 1 (
  echo FAIL: gen0.c != gen2.c ^(fixpoint broken^)
  rmdir /s /q tb_proof
  exit /b 1
)
echo == fixpoint: gen0.c == gen2.c ^(byte-identical^)

gcc -O2 -std=c99 -Ibootstrap/generated tb_proof\gen2.c -lm -o tb_proof\gen2.exe
if errorlevel 1 exit /b 1
tb_proof\gen2.exe > tb_proof\gen2.out
if errorlevel 1 (
  echo FAIL: gen2 self-test failed
  rmdir /s /q tb_proof
  exit /b 1
)
tb_proof\gen2.exe examples\hello.kenga > tb_proof\hello.out
if errorlevel 1 exit /b 1

rmdir /s /q tb_proof
echo OK: self-host fixpoint proven ^(gen1 -^> gen2 identical C; both self-tests pass; gen2 runs hello^)
exit /b 0
