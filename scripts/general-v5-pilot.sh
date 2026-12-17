#!/usr/bin/env bash
# Stage 5.8 pilot: seeds 701-703 validation-only (split5), closed split3 never read.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
"$PY" scripts/general_v5_runner.py --mode pilot "$@"
