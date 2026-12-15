#!/usr/bin/env bash
# Self-host proof for the full Kenga compiler (more.kenga):
#   gen0: C99 host  --emit-c --kv-->  more.gen0.c  --cc-->  kenga-more-gen1
#   gen1: runs the whole more self-test, then compiles more.kenga by itself
#         (runs kenga/emit/lower_kv.kenga on the more VM) -> more.gen2.c
#   check: gen0.c == gen2.c (byte-identical fixpoint)
#   gen2: compiled from gen2.c, must also pass the self-test and run a program.
# One command proof, no Rust involved:
#   bash scripts/selfhost-proof.sh
set -euo pipefail
cd "$(dirname "$0")/.."

K=./bootstrap/bin/kenga-lite
if [[ ! -x "$K" && -x "$K.exe" ]]; then K="$K.exe"; fi
if [[ ! -x "$K" ]]; then
  echo "build kenga-lite first: bash bootstrap/build.sh (or bootstrap\\build.cmd)" >&2
  exit 1
fi

CC="${CC:-cc}"
command -v "$CC" >/dev/null 2>&1 || CC=gcc
command -v "$CC" >/dev/null 2>&1 || { echo "no C compiler (cc/gcc)" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "== gen0: $K emit-c --kv kenga/compiler/more.kenga"
"$K" emit-c --kv kenga/compiler/more.kenga -o "$TMP/more.gen0.c"
"$CC" -O2 -std=c99 -Ibootstrap/generated "$TMP/more.gen0.c" -lm -o "$TMP/kenga-more-gen1"

out="$("$TMP/kenga-more-gen1" | tail -1)"
[[ "$out" == "kenga-more ok" ]] || { echo "FAIL: gen1 self-test: $out" >&2; exit 1; }
echo "== gen1 self-test: $out"

echo "== gen1 compiles more.kenga by itself -> more.gen2.c"
"$TMP/kenga-more-gen1" kenga/emit/lower_kv.kenga kenga/compiler/more.kenga "$TMP/more.gen2.c"

if ! cmp -s "$TMP/more.gen0.c" "$TMP/more.gen2.c"; then
  echo "FAIL: gen0.c != gen2.c (fixpoint broken)" >&2
  exit 1
fi
echo "== fixpoint: gen0.c == gen2.c (byte-identical, $(wc -c < "$TMP/more.gen2.c") bytes)"

"$CC" -O2 -std=c99 -Ibootstrap/generated "$TMP/more.gen2.c" -lm -o "$TMP/kenga-more-gen2"
out2="$("$TMP/kenga-more-gen2" | tail -1)"
[[ "$out2" == "kenga-more ok" ]] || { echo "FAIL: gen2 self-test: $out2" >&2; exit 1; }
hello="$("$TMP/kenga-more-gen2" examples/hello.kenga | head -1)"
[[ "$hello" == "hello from kenga" ]] || { echo "FAIL: gen2 run hello: $hello" >&2; exit 1; }

echo "OK: self-host fixpoint proven (gen1 -> gen2 identical C; both self-tests pass; gen2 runs hello)"
