#!/usr/bin/env bash
# Stage 5.7 extended research: pilot 601-603 validation-only + final seeds 601-620
# (transparent 2-seed shards under fixed 512 MiB bump heap, four-field parity).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
SEEDS="${GENERAL_V4_SEEDS:-601-620}"
SHARD="${GENERAL_V4_SHARD_SIZE:-2}"
"$PY" scripts/general_v4_runner.py --mode extended --seeds "$SEEDS" --shard-size "$SHARD" "$@"
