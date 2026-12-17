#!/usr/bin/env bash
# Kenga Native Model M3-A Functional Learning: closed Kenga mini-DSL, token LM,
# clean greedy generation, real kenga-lite execution of every held-out completion.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
"$PY" scripts/kenga_lm_m3a_runner.py "$@"
