#!/usr/bin/env bash
# Kenga Native Model M3-B Repair Loop: train on synthetic train repair traces, freeze,
# held-out feedback vs resample control, real execution, diagnostics, cost report.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
"$PY" scripts/kenga_lm_m3b_runner.py "$@"
