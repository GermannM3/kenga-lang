#!/usr/bin/env bash
# Fast CI smoke for Stage 5 General Agent (examples/general_agent_smoke.kenga):
# compact apparatus exercising fixed-point MLP, growth, snapshot checksum/restore,
# portable Prophet-compatible layer, mini transfer/continual/policy, triple parity
# with raw/normalized/canonical byte report, plus native Prophet bridge on lite/more
# (bridge is checked separately and never mixed into the triple-parity report).
set -euo pipefail
cd "$(dirname "$0")/.."

K=./bootstrap/bin/kenga-lite
if [[ ! -x "$K" && -x "$K.exe" ]]; then K="$K.exe"; fi
if [[ ! -x "$K" ]]; then echo "build kenga-lite first (bootstrap/build.sh or build.cmd)" >&2; exit 1; fi
command -v node >/dev/null 2>&1 || { echo "node required for wasm host" >&2; exit 1; }
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required for parity byte report" >&2; exit 1; fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

F=examples/general_agent_smoke.kenga
"$K" emit-wasm "$F" -o "$TMP/general_smoke.hex" >/dev/null
node scripts/wasm-run.mjs "$TMP/general_smoke.hex" > "$TMP/wasm.out"
"$K" run --lite "$F" > "$TMP/lite.out"
"$K" run "$F" > "$TMP/more.out"
"$PY" scripts/living_parity.py --kind general_agent_smoke --prefix report_json= \
  --files "wasm=$TMP/wasm.out" "lite=$TMP/lite.out" "more=$TMP/more.out" > "$TMP/parity.json"
cat "$TMP/parity.json"
grep -q '"ok": true' "$TMP/parity.json"
grep -q '"status":"ok"' "$TMP/lite.out"
grep -q '"kind":"general_agent_smoke"' "$TMP/lite.out"
grep -q '"equivalent":1' "$TMP/lite.out"
grep -q '"corrupt_rejected":1' "$TMP/lite.out"
grep -q '"serialize_restore_equal":1' "$TMP/lite.out"
grep -q 'OK general_agent_smoke' "$TMP/lite.out"

# Native Prophet bridge: lite/more only, separate from the portable layer report.
"$K" run --lite examples/general_prophet_bridge.kenga > "$TMP/bridge_lite.out"
grep -q 'OK general_prophet_bridge' "$TMP/bridge_lite.out"
"$K" run examples/general_prophet_bridge.kenga > "$TMP/bridge_more.out"
grep -q 'OK general_prophet_bridge' "$TMP/bridge_more.out"
echo "general smoke ok: wasm/lite/more normalized+canonical parity (raw bytes published above), native bridge separate"
