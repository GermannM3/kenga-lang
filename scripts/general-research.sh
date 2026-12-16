#!/usr/bin/env bash
# Extended research run for Stage 5 General Agent (examples/general_agent.kenga):
# Transfer + Continual A->B->C->A' + Self-Improvement + portable Prophet validation,
# one unchanged source for WASM, native lite and more-VM with canonical JSON parity.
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

F=examples/general_agent.kenga
if [[ -n "${KENGA_GENERAL_HEX:-}" && -f "${KENGA_GENERAL_HEX}" ]]; then
  cp "$KENGA_GENERAL_HEX" "$TMP/general.hex"
else
  "$K" emit-wasm "$F" -o "$TMP/general.hex" >/dev/null
fi
node scripts/wasm-run.mjs "$TMP/general.hex" > "$TMP/wasm.out"
"$K" run --lite "$F" > "$TMP/lite.out"
"$K" run "$F" > "$TMP/more.out"
"$PY" scripts/living_parity.py --kind general_agent_report --prefix report_json= \
  --files "wasm=$TMP/wasm.out" "lite=$TMP/lite.out" "more=$TMP/more.out" > "$TMP/parity.json"
cat "$TMP/parity.json"
grep -q '"ok": true' "$TMP/parity.json"
grep -q '"status":"ok"' "$TMP/lite.out"
grep -q '"experiment":"kenga_general_agent_stage5"' "$TMP/lite.out"
grep -q '"equivalent_to_continuous":1' "$TMP/lite.out"
grep -q '"serialize_restore_equal":1' "$TMP/lite.out"
grep -q 'OK general_agent' "$TMP/lite.out"
echo "general research full experiment ok: transfer + continual + self-improvement, wasm/lite/more canonical parity"
