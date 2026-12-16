#!/usr/bin/env bash
# Separate Stage 5.4 hardware validation. Not part of triple parity.
# Writes docs/GENERAL_AGENT_HARDWARE.json for the current host only.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
"$PY" scripts/general_hardware.py --json-out docs/GENERAL_AGENT_HARDWARE.json
