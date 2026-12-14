#!/usr/bin/env bash
# Chicken-egg: .kenga -> emit-c --kv -> C99 -> native binary (no Rust).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -x bootstrap/bin/kenga-lite ]]; then
  echo "build lite first: bash bootstrap/build.sh" >&2
  exit 1
fi

echo "=== emit-c --kv examples/selfhost/kenga_lite.kenga ==="
./bootstrap/bin/kenga-lite emit-c --kv examples/selfhost/kenga_lite.kenga -o bootstrap/kenga_lite.gen.c

CC="${CC:-cc}"
command -v "$CC" >/dev/null 2>&1 || CC=gcc
$CC -O2 -std=c99 -Ibootstrap/generated bootstrap/kenga_lite.gen.c -lm -o bootstrap/bin/kenga-lite-gen

echo "=== run generated self-host lite ==="
./bootstrap/bin/kenga-lite-gen
echo "OK: chicken-egg path for lite works (no Rust)"
