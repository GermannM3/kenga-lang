"""Host benchmark + aggregate summaries + four-field parity for Stage 5.7."""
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
from general_v4_common import (  # noqa: E402
    EXE, NODE, ROOT, SOURCE, emit_wasm, extract_report, normalize_bytes, single_parity,
)
from general_v3_bench import mean, run_measured, wasm_mem_stats  # noqa: E402

PHASE_NAMES = ["A_geom_peak_center", "B_logic_implies", "C_tabular_band", "D_geom_rise_line", "E_logic_xor3"]
MEAN_FIELDS = [
    "old_retention_permille", "new_skill_permille", "final_seen_permille",
    "memory_bytes", "max_memory_bytes", "snapshot_bytes", "params", "steps",
    "storage_precision_permille", "storage_recall_permille",
    "retrieval_precision_permille", "retrieval_recall_permille",
    "saved_total", "saved_useful", "useful_generated",
    "retrieved_total", "retrieved_useful", "available_useful",
    "episodes_items", "forgotten_items",
]


def aggregate_runs(runs, key):
    groups = {}
    for run in runs:
        groups.setdefault(run.get(key), []).append(run)
    out = {}
    for name, rs in groups.items():
        d = {"runs": len(rs)}
        for f in MEAN_FIELDS:
            d["mean_" + f] = mean([r.get(f) for r in rs])
        d["all_within_memory_budget"] = all(r.get("within_memory_budget") == 1 for r in rs)
        d["all_restore_ok"] = all(r.get("restore_ok") == 1 for r in rs)
        d["mean_phase_permille"] = {
            PHASE_NAMES[i]: mean([r.get("phase_permille", [None] * 5)[i] for r in rs])
            for i in range(5)
        }
        d["mean_phase_val_gain"] = {
            PHASE_NAMES[i]: mean([r.get("phase_val_gain", [None] * 5)[i] for r in rs])
            for i in range(5)
        }
        out[name] = d
    return out


def add_deltas(base, target):
    return {
        "old_retention_delta_permille": round(target["mean_old_retention_permille"] - base["mean_old_retention_permille"], 3),
        "new_skill_delta_permille": round(target["mean_new_skill_permille"] - base["mean_new_skill_permille"], 3),
        "final_seen_delta_permille": round(target["mean_final_seen_permille"] - base["mean_final_seen_permille"], 3),
    }


def summarize_report(report):
    fact_runs = report.get("factorial", {}).get("runs", [])
    cap_runs = report.get("capacity_efficiency", {}).get("runs", [])
    fact_agg = aggregate_runs(fact_runs, "condition")
    cap_agg = aggregate_runs(cap_runs, "cell")
    fact_deltas = {}
    if "no_memory" in fact_agg:
        base = fact_agg["no_memory"]
        for cond, d in fact_agg.items():
            if cond != "no_memory":
                fact_deltas[cond] = add_deltas(base, d)
        for field in ["store_all_nearest", "store_all_utility", "store_selected_nearest", "store_selected_utility"]:
            pass
        # factorial main effects: storage (selected - all) and retrieval (utility - nearest) averaged over levels
        def avg(cond_list):
            return {k: sum(fact_agg[c][k] for c in cond_list) / 4.0 for k in
                    ["mean_final_seen_permille", "mean_old_retention_permille", "mean_new_skill_permille"]}
        all_c = ["store_all_nearest", "store_all_utility", "store_selected_nearest", "store_selected_utility"]
        selected = ["store_selected_nearest", "store_selected_utility"]
        allstore = ["store_all_nearest", "store_all_utility"]
        nearest = ["store_all_nearest", "store_selected_nearest"]
        utility = ["store_all_utility", "store_selected_utility"]
        if all(c in fact_agg for c in all_c):
            def m3(cs, key):
                return round(sum(fact_agg[c][key] for c in cs) / 2.0, 3)
            fact_deltas["storage_effect_selected_minus_all"] = {
                k: round(m3(selected, k) - m3(allstore, k), 3)
                for k in ["mean_final_seen_permille", "mean_old_retention_permille", "mean_new_skill_permille"]
            }
            fact_deltas["retrieval_effect_utility_minus_nearest"] = {
                k: round(m3(utility, k) - m3(nearest, k), 3)
                for k in ["mean_final_seen_permille", "mean_old_retention_permille", "mean_new_skill_permille"]
            }
            fact_deltas["interaction_selected_utility_minus_others"] = {
                k: round(fact_agg["store_selected_utility"][k]
                         - (fact_agg["store_all_nearest"][k] + fact_agg["store_all_utility"][k]
                            + fact_agg["store_selected_nearest"][k]) / 3.0, 3)
                for k in ["mean_final_seen_permille", "mean_old_retention_permille", "mean_new_skill_permille"]
            }
    cap_deltas = {}
    if "h8_no_memory" in cap_agg:
        base = cap_agg["h8_no_memory"]
        for cell, d in cap_agg.items():
            if cell != "h8_no_memory":
                cap_deltas[cell] = add_deltas(base, d)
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
        "factorial": {"runs": len(fact_runs), "cells": fact_agg, "deltas": fact_deltas},
        "capacity_efficiency": {"runs": len(cap_runs), "cells": cap_agg, "deltas_vs_h8_no_memory": cap_deltas},
        "hardware_validation": report.get("hardware_validation"),
    }


def subset_report(report, min_seed):
    out = copy.deepcopy(report)
    for sect in ["factorial", "capacity_efficiency"]:
        out[sect]["runs"] = [r for r in report[sect]["runs"] if r.get("seed", 0) >= min_seed]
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
            "factorial": {"runs": len(p["factorial"]["runs"]),
                          "cells": aggregate_runs(p["factorial"]["runs"], "condition")},
            "capacity_efficiency": {"runs": len(p["capacity_efficiency"]["runs"]),
                                    "cells": aggregate_runs(p["capacity_efficiency"]["runs"], "cell")},
        },
    }


def memory_breakdown(report, stats=None):
    all_runs = report["factorial"]["runs"] + report["capacity_efficiency"]["runs"]
    max_mem = max((r["max_memory_bytes"] for r in all_runs), default=0)
    max_snap = max((r["snapshot_bytes"] for r in all_runs), default=0)
    out = {
        "baseline": {
            "emitter": "chunked box buffers (Stage 5 baseline, unchanged)",
            "linear_memory_bytes": 536870912, "linear_memory_pages": 8192, "linear_memory_mib": 512.0,
            "allocator": "bump allocator, no GC; 512 MiB fixed baseline; no memory optimization claimed",
        },
        "logical_live_categories_from_report": {
            "memory_bytes_max": max_mem,
            "memory_budget_bytes": report["config"]["memory_budget_bytes"],
            "snapshot_bytes_max": max_snap,
            "params_by_hidden": {"2": 13, "4": 25, "8": 49},
        },
    }
    if stats:
        bump = stats.get("bump_allocated_bytes")
        nb = stats.get("node_memory_before_instantiate") or {}
        na = stats.get("node_memory_after") or {}
        out["wasm_instrumentation"] = {
            "heap_before_bytes": stats.get("heap_before"),
            "heap_after_bytes": stats.get("heap_after"),
            "bump_allocated_bytes": bump,
            "linear_memory_reserved_bytes": stats.get("linear_memory_reserved_bytes"),
            "node_before_instantiate_rss_bytes": nb.get("rss"),
            "node_after_run_rss_bytes": na.get("rss"),
            "node_rss_delta_bytes": (na.get("rss") - nb.get("rss")) if nb.get("rss") and na.get("rss") else None,
            "retained_temporary_and_allocator_overhead_bytes": max(0, bump - max_mem) if bump is not None else None,
            "note": "bump_allocated_bytes exact from exported kenga_heap; includes all default-seed runs with no freeing; residual over max logical memory is transient JSON/eval/retrieval buffers retained by bump allocation",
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
        "benchmark": "general_agent_v4_stage5_7_host",
        "example": args.example,
        "machine": {
            "platform": platform.platform(), "system": platform.system(),
            "machine": platform.machine(), "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
            "ram_gib": None,
            "python": platform.python_version(),
            "node": subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout.strip(),
            "label": "current_local_host_i7_7700K_GTX1660SUPER_not_old_hardware",
        },
        "method": {
            "timing": "perf_counter around real child process wall-clock",
            "rss": "OS peak working set (Windows peak_wset) or VmHWM/RSS sampling; WASM includes Node process",
            "wasm_bump_telemetry": "optional KENGA_WASM_MEM_STATS=1 prints exported kenga_heap global before/after; instrumentation only",
            "parity": "four independent fields per environment: raw_bytes, normalized_bytes (CRLF->LF only), canonical_json_bytes, canonical_sha256; required equal canonical length/SHA-256/content and normalized content; raw sizes published",
            "baseline_preserved": "chunked emitter and 512 MiB WASM linear memory unchanged; no optimization before/after in Stage 5.7",
            "energy": "not measured; only real target-host counters may be reported separately",
        },
    }
    with tempfile.TemporaryDirectory() as td:
        hex_path = Path(td) / "general_v4_full.hex"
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
            "fresh_only_604_620": {
                "seeds": [s for s in ext.get("eval_seeds", []) if s >= 604],
                "summary": summarize_report(subset_report(ext, 604)),
                "note": "subset excluding pilot-overlap seeds 601-603; full 601-620 aggregate is primary and no seed is hidden/dropped",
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
