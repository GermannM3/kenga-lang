#!/usr/bin/env bash
# WASM target smoke: Kenga -> .wasm hex -> Node host, no C compiler for the target.
# Also checks a standalone release-style directory (kenga + flat wasm.kenga + wasm-run.mjs).
set -euo pipefail
cd "$(dirname "$0")/.."

K=./bootstrap/bin/kenga-lite
if [[ ! -x "$K" && -x "$K.exe" ]]; then K="$K.exe"; fi
if [[ ! -x "$K" ]]; then echo "build kenga-lite first (bootstrap/build.sh or build.cmd)" >&2; exit 1; fi
command -v node >/dev/null 2>&1 || { echo "node required for wasm host" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

for f in examples/hello.kenga examples/selfhost/fact_lite.kenga examples/selfhost/bitops.kenga examples/selfhost/float_lite.kenga examples/selfhost/wasm_f64.kenga examples/selfhost/wasm_kit.kenga examples/selfhost/wasm_list.kenga examples/selfhost/wasm_nn.kenga examples/selfhost/wasm_str.kenga examples/selfhost/wasm_text.kenga examples/selfhost/wasm_report.kenga examples/selfhost/wasm_map.kenga examples/selfhost/wasm_data.kenga examples/agent_json.kenga examples/json_tree.kenga examples/agent_runtime.kenga; do
  name="$(basename "$f" .kenga)"
  "$K" emit-wasm "$f" -o "$TMP/$name.hex" >/dev/null
  node scripts/wasm-run.mjs "$TMP/$name.hex" > "$TMP/$name.wasm.out"
  "$K" run --lite "$f" > "$TMP/$name.host.out"
  tr -d '\r' < "$TMP/$name.host.out" > "$TMP/$name.host.norm"
  tr -d '\r' < "$TMP/$name.wasm.out" > "$TMP/$name.wasm.norm"
  diff -u "$TMP/$name.host.norm" "$TMP/$name.wasm.norm"
  echo "wasm ok: $f"
done

# Triple parity: the same agent_json.kenga / json_tree.kenga runs on WASM, native lite and more-VM.
for name in agent_json json_tree agent_runtime; do
  "$K" run "examples/$name.kenga" > "$TMP/$name.more.out"
  tr -d '\r' < "$TMP/$name.more.out" > "$TMP/$name.more.norm"
  diff -u "$TMP/$name.host.norm" "$TMP/$name.more.norm"
  echo "$name triple parity ok (wasm/lite/more)"
done

# standalone release layout: flat kenga + flat wasm.kenga + flat wasm-run.mjs
mkdir -p "$TMP/standalone"
cp "$K" "$TMP/standalone/kenga"
cp kenga/emit/wasm.kenga "$TMP/standalone/wasm.kenga"
cp scripts/wasm-run.mjs "$TMP/standalone/wasm-run.mjs"
cp examples/hello.kenga "$TMP/standalone/hello.kenga"
(
  cd "$TMP/standalone"
  ./kenga emit-wasm hello.kenga -o hello.hex >/dev/null
  node wasm-run.mjs hello.hex | tr -d '\r' > hello.out
  grep -q "hello from kenga" hello.out
  grep -q "^42$" hello.out
)
echo "wasm standalone ok"
