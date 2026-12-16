#!/usr/bin/env bash
# Fast CI smoke for Stage 4.1 (living_agent_v2_smoke.kenga):
# A_guard acceptance, closed A_test, 3-runtime parity and raw/normalized/canonical bytes.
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

F=examples/living_agent_v2_smoke.kenga
"$K" emit-wasm "$F" -o "$TMP/smoke.hex" >/dev/null
node scripts/wasm-run.mjs "$TMP/smoke.hex" > "$TMP/wasm.out"
"$K" run --lite "$F" > "$TMP/lite.out"
"$K" run "$F" > "$TMP/more.out"
"$PY" scripts/living_parity.py --kind living_v2_smoke --prefix SMOKE_REPORT= \
  --files "wasm=$TMP/wasm.out" "lite=$TMP/lite.out" "more=$TMP/more.out" > "$TMP/parity.json"
cat "$TMP/parity.json"
grep -q '"ok": true' "$TMP/parity.json"
grep -q '"status":"ok"' "$TMP/lite.out"
grep -q '"accepted":true' "$TMP/lite.out"
grep -q '"accepted":false' "$TMP/lite.out"
grep -q '"bad_protocol":"unsupported_protocol_version"' "$TMP/lite.out"
grep -q '"checksum":"checksum_mismatch"' "$TMP/lite.out"
grep -q 'OK living_agent_v2_smoke' "$TMP/lite.out"
echo "living v2 smoke ok: wasm/lite/more normalized+canonical parity (raw bytes published above)"
