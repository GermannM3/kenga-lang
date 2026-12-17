#!/usr/bin/env bash
# Stage 5.8 extended research: pilot 701-703 validation-only + final seeds 701-720
# (transparent 2-seed shards under fixed 512 MiB bump heap, four-field parity).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
SEEDS="${GENERAL_V5_SEEDS:-701-720}"
SHARD="${GENERAL_V5_SHARD_SIZE:-2}"
"$PY" scripts/general_v5_runner.py --mode extended --seeds "$SEEDS" --shard-size "$SHARD" "$@"
