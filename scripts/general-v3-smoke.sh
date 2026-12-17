#!/usr/bin/env bash
# Fast CI smoke for Stage 5.6 Experience Intelligence (examples/general_agent_v3_smoke.kenga):
# compact apparatus smoke with four-field parity (raw/normalized/canonical/SHA-256),
# memory select/far/filter probes, equal step-budget schedule, fixed-point MLP,
# snapshot/restore, portable Prophet layer and separate native Prophet bridge.
set -euo pipefail
cd "$(dirname "$0")/.."
K=./bootstrap/bin/kenga-lite
if [[ ! -x "$K" && -x "$K.exe" ]]; then K="$K.exe"; fi
if [[ ! -x "$K" ]]; then echo "build kenga-lite first (bootstrap/build.sh or build.cmd)" >&2; exit 1; fi
command -v node >/dev/null 2>&1 || { echo "node required for wasm host" >&2; exit 1; }
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required for parity report" >&2; exit 1; fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
F=examples/general_agent_v3_smoke.kenga
"$K" emit-wasm "$F" -o "$TMP/v3_smoke.hex" >/dev/null
node scripts/wasm-run.mjs "$TMP/v3_smoke.hex" > "$TMP/wasm.out"
"$K" run --lite "$F" > "$TMP/lite.out"
"$K" run "$F" > "$TMP/more.out"
"$PY" scripts/general_v2_parity.py --kind general_agent_v3_smoke --prefix report_json= \
  --files "wasm=$TMP/wasm.out" "lite=$TMP/lite.out" "more=$TMP/more.out" > "$TMP/parity.json"
cat "$TMP/parity.json"
grep -q '"ok": true' "$TMP/parity.json"
grep -q '"status":"ok"' "$TMP/lite.out"
grep -q '"kind":"general_agent_v3_smoke"' "$TMP/lite.out"
grep -q '"memory_probe_ok":1' "$TMP/lite.out"
grep -q '"forget_probe_ok":1' "$TMP/lite.out"
grep -q '"equal_budget_probe_ok":1' "$TMP/lite.out"
grep -q '"equivalent":1' "$TMP/lite.out"
grep -q '"serialize_restore_equal":1' "$TMP/lite.out"
grep -q 'OK general_agent_v3_smoke' "$TMP/lite.out"
"$K" run --lite examples/general_prophet_bridge.kenga > "$TMP/bridge_lite.out"
grep -q 'OK general_prophet_bridge' "$TMP/bridge_lite.out"
"$K" run examples/general_prophet_bridge.kenga > "$TMP/bridge_more.out"
grep -q 'OK general_prophet_bridge' "$TMP/bridge_more.out"
echo "general v3 smoke ok: wasm/lite/more four-field parity, memory probes, native bridge separate"
