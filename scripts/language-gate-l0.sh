#!/usr/bin/env bash
# Kenga Gate L0: 10-program WASM/lite/more/native parity matrix + CLI/files/HTTP tool.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python3
if ! "$PY" --version >/dev/null 2>&1; then PY=python; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
"$PY" scripts/language_gate_l0.py "$@"
