#!/usr/bin/env bash
# Chicken-egg for the FULL compiler: kenga/compiler/more.kenga -> emit-c --kv -> C99 -> native.
# The generated binary runs the whole more self-test (kenga-more ok) and can execute user files.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -x bootstrap/bin/kenga-lite ]]; then
  echo "build lite first: bash bootstrap/build.sh" >&2
  exit 1
fi

echo "=== emit-c --kv kenga/compiler/more.kenga ==="
./bootstrap/bin/kenga-lite emit-c --kv kenga/compiler/more.kenga -o bootstrap/more.gen.c

CC="${CC:-cc}"
command -v "$CC" >/dev/null 2>&1 || CC=gcc
$CC -O2 -std=c99 -Ibootstrap/generated bootstrap/more.gen.c -lm -o bootstrap/bin/kenga-more-gen

echo "=== self-test of generated full compiler ==="
./bootstrap/bin/kenga-more-gen
echo "OK: full more compiler rebuilt from Kenga (no Rust)"
