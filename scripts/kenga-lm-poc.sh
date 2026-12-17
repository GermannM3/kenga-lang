#!/usr/bin/env bash
# M0/M1 Kenga-native LM PoC: own corpus manifest -> lite CPU training -> lite/more checkpoint inference.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required for orchestration" >&2; exit 1; fi
"$PY" scripts/kenga_lm_poc_runner.py
