#!/usr/bin/env bash
# Stage 5.9 separate hardware validation (CPU v3 smoke reference + existing GEMM-only
# OpenCL probe + real nvidia-smi snapshot + old Acer manual pending).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
"$PY" scripts/general_v6_hardware.py "$@"
