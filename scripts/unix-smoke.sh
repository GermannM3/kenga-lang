#!/usr/bin/env bash
# Smoke demos for Linux / macOS / Git Bash - run this script, don't paste chat blocks.
# No Rust needed: builds kenga-lite from the C99 host and runs examples.
set -euo pipefail
cd "$(dirname "$0")/.."

K=""
if [[ -x bootstrap/bin/kenga-lite ]]; then K=bootstrap/bin/kenga-lite
elif [[ -x bootstrap/bin/kenga-lite.exe ]]; then K=bootstrap/bin/kenga-lite.exe
fi

if [[ -z "$K" ]]; then
  echo "==> building kenga-lite (C99 host, no Rust)"
  if command -v cc >/dev/null 2>&1 || command -v gcc >/dev/null 2>&1 || command -v clang >/dev/null 2>&1; then
    bash bootstrap/build.sh
  elif [[ -f bootstrap/build.cmd ]]; then
    cmd.exe //c "bootstrap\\build.cmd"
  else
    echo "no C compiler found (need cc/gcc/clang)" >&2
    exit 1
  fi
  if [[ -x bootstrap/bin/kenga-lite ]]; then K=bootstrap/bin/kenga-lite
  elif [[ -x bootstrap/bin/kenga-lite.exe ]]; then K=bootstrap/bin/kenga-lite.exe
  fi
fi

[[ -n "$K" ]] || { echo "kenga-lite missing" >&2; exit 1; }

echo "==> $($K version)"
$K
$K run examples/ml/autograd_tape.kenga
$K run examples/ml/mlp_autograd.kenga
$K run examples/ml/softmax_tape.kenga
$K run examples/control_elif.kenga
$K run --lite examples/selfhost/elif_lite.kenga
$K run --lite examples/hello.kenga
$K run --lite examples/native_lists.kenga
$K run --lite examples/selfhost/for_lite.kenga
echo "==> all ok"
