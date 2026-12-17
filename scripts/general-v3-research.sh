#!/usr/bin/env bash
# Stage 5.6 extended research: pilot 501-503 validation-only + final seeds 501-520
# (transparent 2-seed shards under fixed 512 MiB bump heap, four-field parity).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
SEEDS="${GENERAL_V3_SEEDS:-501-520}"
SHARD="${GENERAL_V3_SHARD_SIZE:-2}"
"$PY" scripts/general_v3_runner.py --mode extended --seeds "$SEEDS" --shard-size "$SHARD" "$@"
