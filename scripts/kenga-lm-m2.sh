#!/usr/bin/env bash
# Stage M2 Kenga-native LM PoC: corpus v2 raw UTF-8 -> byte-level BPE -> 3 architectures
# equal budget on lite CPU -> lite/more checkpoint inference -> real executed code tasks.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
"$PY" scripts/kenga_lm_m2_runner.py
