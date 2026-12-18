#!/usr/bin/env bash
# Kenga Language Gate L1: Core Semantics conformance across wasm/lite/more/native.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python3
if ! "$PY" --version >/dev/null 2>&1; then PY=python; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
"$PY" scripts/language_gate_l1.py "$@"
