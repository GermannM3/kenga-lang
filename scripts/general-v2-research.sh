#!/usr/bin/env bash
# Stage 5.5 extended research: pilot (401-403 validation) + extended seeds 401-420
# via transparent shards of the single source (fixed 512 MiB WASM bump heap),
# four-field parity raw/normalized/canonical/SHA-256 for WASM/lite/more.
# Env: GENERAL_V2_SEEDS (default 401-420), GENERAL_V2_SHARD_SIZE (default 2).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python
if ! "$PY" --version >/dev/null 2>&1; then PY=python3; fi
if ! "$PY" --version >/dev/null 2>&1; then echo "python required" >&2; exit 1; fi
SEEDS="${GENERAL_V2_SEEDS:-401-420}"
SHARD="${GENERAL_V2_SHARD_SIZE:-2}"
"$PY" scripts/general_v2_runner.py --mode extended --seeds "$SEEDS" --shard-size "$SHARD" "$@"
