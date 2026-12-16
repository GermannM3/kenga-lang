#!/usr/bin/env bash
# Extended research run: full frozen Stage 4 Living Intelligence experiment
# (5 seeds x 4 control groups) on WASM, native lite and more-VM, with
# byte-identical triple parity of the complete JSON report. Slower than the
# fast CI smoke; run locally or via manual workflow_dispatch job.
set -euo pipefail
cd "$(dirname "$0")/.."

K=./bootstrap/bin/kenga-lite
if [[ ! -x "$K" && -x "$K.exe" ]]; then K="$K.exe"; fi
if [[ ! -x "$K" ]]; then echo "build kenga-lite first (bootstrap/build.sh or build.cmd)" >&2; exit 1; fi
command -v node >/dev/null 2>&1 || { echo "node required for wasm host" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

F=examples/living_agent.kenga
"$K" emit-wasm "$F" -o "$TMP/living.hex" >/dev/null
node scripts/wasm-run.mjs "$TMP/living.hex" | tr -d '\r' > "$TMP/wasm.out"
"$K" run --lite "$F" | tr -d '\r' > "$TMP/lite.out"
"$K" run "$F" | tr -d '\r' > "$TMP/more.out"
diff -u "$TMP/lite.out" "$TMP/wasm.out"
diff -u "$TMP/lite.out" "$TMP/more.out"
grep -q '"status":"ok"' "$TMP/lite.out"
grep -q '"schema_version":1,"model_version":1,"status":"ok"' "$TMP/lite.out"
grep -q 'OK living_agent' "$TMP/lite.out"
echo "living research full experiment ok: 5 seeds x 4 groups, wasm/lite/more byte-identical"
