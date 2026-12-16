#!/usr/bin/env bash
# Extended research run for Stage 4.1 (living_agent_v2.kenga, 5 seeds 201-205 x 4 groups):
# byte-identical triple parity with explicit raw/normalized/canonical byte report.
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

F=examples/living_agent_v2.kenga
if [[ -n "${KENGA_LIVING_V2_HEX:-}" && -f "${KENGA_LIVING_V2_HEX}" ]]; then
  cp "$KENGA_LIVING_V2_HEX" "$TMP/living_v2.hex"
else
  "$K" emit-wasm "$F" -o "$TMP/living_v2.hex" >/dev/null
fi
node scripts/wasm-run.mjs "$TMP/living_v2.hex" > "$TMP/wasm.out"
"$K" run --lite "$F" > "$TMP/lite.out"
"$K" run "$F" > "$TMP/more.out"
"$PY" scripts/living_parity.py --kind living_v2_report --prefix report_json= \
  --files "wasm=$TMP/wasm.out" "lite=$TMP/lite.out" "more=$TMP/more.out" > "$TMP/parity.json"
cat "$TMP/parity.json"
grep -q '"ok": true' "$TMP/parity.json"
grep -q '"protocol_version":2' "$TMP/lite.out"
grep -q '"status":"ok"' "$TMP/lite.out"
grep -q 'OK living_agent_v2' "$TMP/lite.out"
echo "living v2 research full experiment ok: seeds 201-205 x 4 groups, wasm/lite/more canonical parity"
