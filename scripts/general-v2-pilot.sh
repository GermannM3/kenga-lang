#!/usr/bin/env bash
# Stage 5.5 pilot: 36-combination coefficient grid + detector validation on
# seeds 401-403 (validation split5), triple parity, no closed test split3 used.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
"$PY" scripts/general_v2_runner.py --mode pilot "$@"
