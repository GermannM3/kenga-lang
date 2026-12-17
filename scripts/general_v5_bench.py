"""Host benchmark + aggregate summaries + four-field parity for Stage 5.8."""
import argparse
import copy
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from general_v5_common import (  # noqa: E402
    EXE, NODE, ROOT, SOURCE, emit_wasm, extract_report, normalize_bytes, single_parity,
)
from general_v3_bench import mean, run_measured, wasm_mem_stats  # noqa: E402

FIELDS = [
    "transfer_primary_permille", "independent_new_permille", "old_retention_permille",
    "base_old_retention_permille", "params_bytes_logical", "memory_bytes", "checkpoint_bytes",
    "steps_total", "experience_steps", "target_steps", "retrieval_calls", "retrieval_items_total",
    "lookups_total", "lookups_per_target_step",
]


def aggregate(runs):
    groups = {}
    for r in runs:
        groups.setdefault(r["condition"], []).append(r)
    out = {}
    for cond, rs in groups.items():
        d = {"runs": len(rs)}
        for f in FIELDS:
            d["mean_" + f] = mean([r.get(f) for r in rs])
        d["all_within_memory_budget"] = all(r.get("within_memory_budget") == 1 for r in rs)
        d["all_restore_ok"] = all(r.get("restore_ok") == 1 for r in rs)
        d["mean_prophet_serialized_bytes"] = mean([r.get("prophet", {}).get("serialized_bytes") for r in rs])
        d["mean_prophet_episodes"] = mean([r.get("prophet", {}).get("episodes") for r in rs])
        d["mean_prophet_facts"] = mean([r.get("prophet", {}).get("facts") for r in rs])
        d["mean_total_logical_bytes"] = round(d["mean_params_bytes_logical"] + d["mean_memory_bytes"], 3)
        out[cond] = d
    return out


def summarize_report(report):
    runs = report.get("runs", [])
    agg = aggregate(runs)
    gate = {}
    if all(c in agg for c in ["h4_useful", "h4_conflicting", "h8_no_memory"]):
        u = agg["h4_useful"]
        c = agg["h4_conflicting"]
        h8 = agg["h8_no_memory"]
        primary_ok = u["mean_transfer_primary_permille"] >= h8["mean_transfer_primary_permille"]
        conflict_ok = c["mean_transfer_primary_permille"] <= u["mean_transfer_primary_permille"]
        bytes_ok = u["mean_total_logical_bytes"] < h8["mean_total_logical_bytes"]
        checkpoint_ok = u["mean_checkpoint_bytes"] < h8["mean_checkpoint_bytes"]
        # deterministic report has no in-language timer (now_ms not available in WASM);
        # host wall is published separately and not a per-condition gate axis
        ms_ok = None
        cost_ok = bool(bytes_ok or checkpoint_ok)
        gate = {
            "primary_h4_useful_ge_h8_no_memory": bool(primary_ok),
            "conflict_not_better_than_useful": bool(conflict_ok),
            "cost_h4_useful_lt_h8_no_memory": cost_ok,
            "cost_components": {
                "total_logical_bytes_less": bool(bytes_ok),
                "checkpoint_bytes_less": bool(checkpoint_ok),
                "h4_useful_total_logical_bytes": u["mean_total_logical_bytes"],
                "h8_no_memory_total_logical_bytes": h8["mean_total_logical_bytes"],
                "h4_useful_checkpoint_bytes": u["mean_checkpoint_bytes"],
                "h8_no_memory_checkpoint_bytes": h8["mean_checkpoint_bytes"],
            },
            "overall_success": bool(primary_ok and conflict_ok and cost_ok),
        }
    return {
        "schema_version": report.get("schema_version"),
        "status": report.get("status"),
        "experiment": report.get("experiment"),
        "mode": report.get("mode"),
        "eval_split": report.get("eval_split"),
        "eval_seeds": report.get("eval_seeds"),
        "config_flags": report.get("config_flags"),
        "config": report.get("config"),
        "protocol": report.get("protocol"),
        "sharding": report.get("sharding"),
        "conditions": agg,
        "gate": gate,
        "prophet_portable_validation": report.get("prophet_portable_validation"),
        "hardware_validation": report.get("hardware_validation"),
    }


def subset_report(report, min_seed):
    out = copy.deepcopy(report)
    out["runs"] = [r for r in report["runs"] if r.get("seed", 0) >= min_seed]
    out["eval_seeds"] = [s for s in report.get("eval_seeds", []) if s >= min_seed]
    return out


def pilot_summary(ext):
    p = ext.get("pilot_validation")
    if not p:
        return None
    return {
        "mode": p.get("mode"), "eval_split": p.get("eval_split"), "eval_seeds": p.get("eval_seeds"),
        "note": p.get("note"),
        "summary": {
            "conditions": aggregate(p["runs"]),
            "prophet_portable_validation": p.get("prophet_portable_validation"),
        },
    }


def memory_breakdown(report, stats=None):
    runs = report.get("runs", [])
    max_mem = max((r["max_memory_bytes"] for r in runs), default=0)
    max_snap = max((r["checkpoint_bytes"] for r in runs), default=0)
    out = {
        "baseline": {
            "emitter": "chunked box buffers (Stage 5 baseline, unchanged)",
            "linear_memory_bytes": 536870912, "linear_memory_pages": 8192, "linear_memory_mib": 512.0,
            "allocator": "bump allocator, no GC; 512 MiB fixed baseline; no memory optimization claimed",
        },
        "logical_live_categories_from_report": {
            "memory_bytes_max": max_mem, "memory_budget_bytes": report["config"]["memory_budget_bytes"],
            "checkpoint_bytes_max": max_snap,
            "params_by_hidden": {"4": 25, "8": 49},
        },
    }
    if stats:
        bump = stats.get("bump_allocated_bytes")
        nb = stats.get("node_memory_before_instantiate") or {}
        na = stats.get("node_memory_after") or {}
        out["wasm_instrumentation"] = {
            "heap_before_bytes": stats.get("heap_before"), "heap_after_bytes": stats.get("heap_after"),
            "bump_allocated_bytes": bump,
            "linear_memory_reserved_bytes": stats.get("linear_memory_reserved_bytes"),
            "node_before_instantiate_rss_bytes": nb.get("rss"),
            "node_after_run_rss_bytes": na.get("rss"),
            "retained_temporary_and_allocator_overhead_bytes": max(0, bump - max_mem) if bump is not None else None,
            "note": "bump_allocated_bytes exact from exported kenga_heap; includes all default-seed conditions with no freeing",
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--example", default=str(SOURCE.relative_to(ROOT)))
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--extended-report", default=None)
    ap.add_argument("--extended-parity", default=None)
    ap.add_argument("--extended-wall-ms", type=float, default=None)
    args = ap.parse_args()
    example = ROOT / args.example
    result = {
        "schema_version": 1,
        "benchmark": "general_agent_v5_stage5_8_host",
        "example": args.example,
        "machine": {
            "platform": platform.platform(), "system": platform.system(),
            "machine": platform.machine(), "processor": platform.processor(),
            "cpu_count": os.cpu_count(), "ram_gib": None,
            "python": platform.python_version(),
            "node": subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout.strip(),
            "label": "current_local_host_i7_7700K_GTX1660SUPER_not_old_hardware",
        },
        "method": {
            "timing": "perf_counter around real child process wall-clock; WASM has no now_ms so per-condition wall is not in deterministic report; lookups/retrieval items exact, host wall/RSS published",
            "rss": "OS peak working set (Windows peak_wset) or VmHWM/RSS sampling; WASM includes Node process",
            "parity": "four independent fields per environment: raw_bytes, normalized_bytes (CRLF->LF only), canonical_json_bytes, canonical_sha256; required equal canonical length/SHA-256/content and normalized content; raw sizes published",
            "baseline_preserved": "chunked emitter and 512 MiB WASM linear memory unchanged; no optimization before/after in Stage 5.8",
            "energy": "not measured; only real target-host counters may be reported separately",
        },
    }
    with tempfile.TemporaryDirectory() as td:
        hex_path = Path(td) / "general_v5_full.hex"
        emit = emit_wasm(example, hex_path)
        result["full_experiment"] = {"wasm_emit": {"emit_ms": emit["emit_ms"], "chunked_emitter": True}, "runtimes": {}}
        outputs = {}
        reports = {}
        for rt in ["wasm", "lite", "more"]:
            if rt == "wasm":
                r = run_measured([NODE, str(ROOT / "scripts" / "wasm-run.mjs"), str(hex_path)],
                                 env={"KENGA_WASM_MEM_STATS": "1"})
            elif rt == "lite":
                r = run_measured([str(EXE), "run", "--lite", str(example)])
            else:
                r = run_measured([str(EXE), "run", str(example)])
            if r["exit"] != 0:
                print("%s full run failed: %s" % (rt, r["stderr"].decode(errors="replace")[:400]), file=sys.stderr)
                return 1
            outputs[rt] = r["stdout"]
            rep = extract_report(r["stdout"])
            reports[rt] = rep
            entry = {"wall_ms": r["wall_ms"], "peak_rss_mib": r["peak_rss_mib"], "rss_method": r["rss_method"],
                     "stdout_raw_bytes": len(r["stdout"]), "stdout_normalized_bytes": len(normalize_bytes(r["stdout"]))}
            if rt == "wasm":
                stats = wasm_mem_stats(r["stderr"])
                entry["wasm_mem_stats"] = stats
                result["memory_breakdown"] = memory_breakdown(rep, stats)
            result["full_experiment"]["runtimes"][rt] = entry
        par = single_parity(outputs)
        if not par["ok"]:
            print("four-field parity failed: " + json.dumps(par["checks"]), file=sys.stderr)
            return 1
        result["full_experiment"]["parity"] = par
        result["metrics_from_report"] = summarize_report(reports["lite"])
        if "memory_breakdown" not in result:
            result["memory_breakdown"] = memory_breakdown(reports["lite"], None)
    if args.extended_report:
        ext = json.loads(Path(args.extended_report).read_text(encoding="utf-8"))
        result["extended_research"] = {
            "seeds": ext.get("eval_seeds"), "runner_wall_ms": args.extended_wall_ms,
            "summary": summarize_report(ext), "pilot_validation": pilot_summary(ext),
            "fresh_only_704_720": {
                "seeds": [s for s in ext.get("eval_seeds", []) if s >= 704],
                "summary": summarize_report(subset_report(ext, 704)),
                "note": "subset excluding pilot-overlap seeds 701-703; full 701-720 aggregate is primary and no seed hidden/dropped",
            },
            "note": "20-seed extended run via transparent shards of the same single source; fixed 512 MiB bump heap cannot run all 20 seeds in one process",
        }
    if args.extended_parity:
        result["extended_parity"] = json.loads(Path(args.extended_parity).read_text(encoding="utf-8"))
    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.json_out:
        p = Path(args.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
