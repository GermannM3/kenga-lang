"""Shared helpers for Stage 5.9 Memory Economics orchestration/parity."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from general_v2_common import (  # noqa: E402,F401
    EXE, NODE, NORMALIZATION, ROOT, canonical_json_bytes, emit_wasm,
    extract_report, normalize_bytes, parse_seeds, run_runtime, single_parity,
)

SOURCE = ROOT / "examples" / "general_agent_v6.kenga"
SMOKE_SOURCE = ROOT / "examples" / "general_agent_v6_smoke.kenga"


def render_source_v6(mode, seeds=None, source_path=None):
    """Render v6 pilot/final shard variant; only protocol config literals change."""
    src_path = Path(source_path) if source_path else SOURCE
    s = src_path.read_text(encoding="utf-8")
    pilot = 1 if mode == "pilot" else 0
    final = 0 if mode == "pilot" else 1
    split = 5 if mode == "pilot" else 3
    seed_list = list(seeds) if seeds is not None else ([801, 802, 803] if mode == "pilot" else [801])
    seed_literal = json.dumps(seed_list, separators=(",", ":"))

    def repl_line(old, new):
        nonlocal s
        if old not in s:
            raise RuntimeError("v6 config literal not found: " + old)
        s = s.replace(old, new, 1)

    repl_line("    let cfg_run_pilot: i64 = 0;", "    let cfg_run_pilot: i64 = %d;" % pilot)
    repl_line("    let cfg_run_final: i64 = 1;", "    let cfg_run_final: i64 = %d;" % final)
    repl_line("    let cfg_eval_split: i64 = 3;", "    let cfg_eval_split: i64 = %d;" % split)
    repl_line('    let cfg_eval_seeds: str = "[801]";',
              '    let cfg_eval_seeds: str = %s;' % json.dumps(seed_literal))
    return s
