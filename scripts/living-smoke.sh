#!/usr/bin/env bash
# Fast CI smoke for Stage 4 Living Intelligence (one seed, tiny workload).
# Checks three-runtime parity of the compact apparatus smoke example and the
# native Prophet bridge. Designed to stay well under 5 seconds per runtime
# (full 5-seed x 4-control research run is scripts/living-research.sh).
set -euo pipefail
cd "$(dirname "$0")/.."

K=./bootstrap/bin/kenga-lite
if [[ ! -x "$K" && -x "$K.exe" ]]; then K="$K.exe"; fi
if [[ ! -x "$K" ]]; then echo "build kenga-lite first (bootstrap/build.sh or build.cmd)" >&2; exit 1; fi
command -v node >/dev/null 2>&1 || { echo "node required for wasm host" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

F=examples/living_agent_smoke.kenga
"$K" emit-wasm "$F" -o "$TMP/smoke.hex" >/dev/null
node scripts/wasm-run.mjs "$TMP/smoke.hex" | tr -d '\r' > "$TMP/wasm.out"
"$K" run --lite "$F" | tr -d '\r' > "$TMP/lite.out"
"$K" run "$F" | tr -d '\r' > "$TMP/more.out"
diff -u "$TMP/lite.out" "$TMP/wasm.out"
diff -u "$TMP/lite.out" "$TMP/more.out"
grep -q '"status":"ok"' "$TMP/lite.out"
grep -q '"accepted":true' "$TMP/lite.out"
grep -q '"accepted":false' "$TMP/lite.out"
grep -q '"checksum_mismatch"' "$TMP/lite.out"
grep -q 'OK living_agent_smoke' "$TMP/lite.out"
echo "living smoke ok: wasm/lite/more byte-identical (1 seed, 4 controls + accept/rollback)"

# Prophet bridge is native lite/more only (Memory/Prophet builtins are not in WASM).
"$K" run --lite examples/living_prophet_bridge.kenga > "$TMP/bridge_lite.out"
"$K" run examples/living_prophet_bridge.kenga > "$TMP/bridge_more.out"
grep -q 'OK living_prophet_bridge' "$TMP/bridge_lite.out"
grep -q 'OK living_prophet_bridge' "$TMP/bridge_more.out"
echo "living prophet bridge ok (lite/more)"
