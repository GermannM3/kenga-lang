"""Host benchmark + aggregate summaries + gate 5.9 + four-field parity."""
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
from general_v6_common import (  # noqa: E402
    EXE, NODE, ROOT, SOURCE, emit_wasm, extract_report, normalize_bytes, single_parity,
)
from general_v3_bench import mean, run_measured, wasm_mem_stats  # noqa: E402

FIELDS = [
    "transfer_primary_permille", "independent_new_permille", "old_retention_permille",
    "base_old_retention_permille", "params_bytes_logical", "memory_bytes",
    "total_footprint_bytes", "serialized_before_fit_bytes", "memory_entries_before_fit",
    "memory_entries_after_fit", "memory_truncated_entries", "snapshot_bytes",
    "steps_total", "experience_steps", "target_steps", "retrieval_calls",
    "retrieval_items_total", "lookups_total", "lookups_per_target_step_x1000",
]

CONDITIONS = [
    "h4_no_memory", "h8_no_memory", "h4_useful_raw_b600", "h4_useful_raw_b1200",
    "h4_useful_raw_b2400", "h4_useful_proto", "h4_useful_skill",
    "h4_conflicting_proto", "h4_useful_proto_cap0", "h4_useful_proto_cap1",
    "h4_useful_proto_cap4",
]


def aggregate(runs):
    groups = {}
    for r in runs:
        groups.setdefault(r["condition"], []).append(r)
    out = {}
    for cond, rs in groups.items():
        d = {"runs": len(rs)}
        for f in FIELDS:
            d["mean_" + f] = round(mean([r.get(f) for r in rs]), 4)
        d["all_within_state_budget"] = all(r.get("within_state_budget") == 1 for r in rs)
        d["all_restore_ok"] = all(r.get("restore_ok") == 1 for r in rs)
        d["state_budget_bytes"] = rs[0].get("state_budget_bytes")
        d["memory_repr"] = rs[0].get("memory_repr")
        d["retrieval_cap_per_step"] = rs[0].get("retrieval_cap_per_step")
        out[cond] = d
    return out


def protocol_eval(name, agg, useful, base, conflict, budget=None):
    if not all(c in agg for c in [useful, base, conflict]):
        return None
    u = agg[useful]
    b = agg[base]
    c = agg[conflict]
    transfer_ok = u["mean_transfer_primary_permille"] >= b["mean_transfer_primary_permille"]
    transfer_conflict_ok = u["mean_transfer_primary_permille"] > c["mean_transfer_primary_permille"]
    indep_ok = u["mean_independent_new_permille"] >= b["mean_independent_new_permille"]
    indep_conflict_ok = u["mean_independent_new_permille"] > c["mean_independent_new_permille"]
    metric = None
    if transfer_ok and transfer_conflict_ok:
        metric = "transfer_primary"
    elif indep_ok and indep_conflict_ok:
        metric = "independent_new"
    cost_valid = True
    if budget is not None:
        cost_valid = (u["mean_total_footprint_bytes"] <= budget) and bool(u["all_within_state_budget"])
    else:
        cost_valid = bool(u["all_within_state_budget"])
    return {
        "protocol": name, "useful": useful, "baseline": base, "conflict_control": conflict,
        "metric_trigger": metric,
        "useful_transfer": u["mean_transfer_primary_permille"],
        "baseline_transfer": b["mean_transfer_primary_permille"],
        "useful_independent": u["mean_independent_new_permille"],
        "baseline_independent": b["mean_independent_new_permille"],
        "conflict_transfer": c["mean_transfer_primary_permille"],
        "conflict_independent": c["mean_independent_new_permille"],
        "transfer_ge_baseline": bool(transfer_ok),
        "transfer_useful_gt_conflict": bool(transfer_conflict_ok),
        "independent_ge_baseline": bool(indep_ok),
        "independent_useful_gt_conflict": bool(indep_conflict_ok),
        "cost_report_valid": bool(cost_valid),
        "success": bool(metric is not None and cost_valid),
    }


def summarize_report(report):
    runs = report.get("runs", [])
    agg = aggregate(runs)
    protocols = []
    if agg:
        p = protocol_eval("equal_state_600_proto", agg, "h4_useful_proto", "h8_no_memory", "h4_conflicting_proto", 600)
        if p: protocols.append(p)
        p = protocol_eval("equal_state_600_skill", agg, "h4_useful_skill", "h8_no_memory", "h4_conflicting_proto", 600)
        if p: protocols.append(p)
        p = protocol_eval("equal_state_600_raw", agg, "h4_useful_raw_b600", "h8_no_memory", "h4_conflicting_proto", 600)
        if p: protocols.append(p)
        p = protocol_eval("equal_state_1200_raw", agg, "h4_useful_raw_b1200", "h8_no_memory", "h4_conflicting_proto", 1200)
        if p: protocols.append(p)
        p = protocol_eval("equal_state_2400_raw", agg, "h4_useful_raw_b2400", "h8_no_memory", "h4_conflicting_proto", 2400)
        if p: protocols.append(p)
        p = protocol_eval("equal_params_proto", agg, "h4_useful_proto", "h4_no_memory", "h4_conflicting_proto", None)
        if p: protocols.append(p)
        p = protocol_eval("equal_params_skill", agg, "h4_useful_skill", "h4_no_memory", "h4_conflicting_proto", None)
        if p: protocols.append(p)
        p = protocol_eval("equal_RAM_cap2", agg, "h4_useful_proto", "h4_no_memory", "h4_conflicting_proto", 600)
        if p: protocols.append(p)
        cap_grid = {}
        for cond, cap in [("h4_useful_proto_cap0", 0), ("h4_useful_proto_cap1", 1),
                          ("h4_useful_proto", 2), ("h4_useful_proto_cap4", 4)]:
            if cond in agg:
                d = agg[cond]
                cap_grid[str(cap)] = {
                    "condition": cond,
                    "transfer": d["mean_transfer_primary_permille"],
                    "independent": d["mean_independent_new_permille"],
                    "old": d["mean_old_retention_permille"],
                    "lookups_total": d["mean_lookups_total"],
                    "lookups_x1000_per_target_step": d["mean_lookups_per_target_step_x1000"],
                    "retrieval_calls": d["mean_retrieval_calls"],
                    "memory_bytes": d["mean_memory_bytes"],
                    "total_footprint": d["mean_total_footprint_bytes"],
                }
        gate = {
            "protocols": protocols,
            "cap_grid": cap_grid,
            "overall_success": any(p["success"] for p in protocols),
        }
    else:
        gate = {"protocols": [], "cap_grid": {}, "overall_success": False}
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
    max_mem = max((r["memory_bytes"] for r in runs), default=0)
    max_total = max((r["total_footprint_bytes"] for r in runs), default=0)
    max_snap = max((r["snapshot_bytes"] for r in runs), default=0)
    out = {
        "baseline": {
            "emitter": "chunked box buffers (Stage 5 baseline, unchanged)",
            "linear_memory_bytes": 536870912, "linear_memory_pages": 8192, "linear_memory_mib": 512.0,
            "allocator": "bump allocator, no GC; 512 MiB fixed baseline; no memory optimization claimed",
        },
        "logical_live_categories_from_report": {
            "memory_bytes_max": max_mem, "total_footprint_bytes_max": max_total,
            "snapshot_bytes_max": max_snap,
            "params_bytes": {"H4": 200, "H8": 392},
            "state_budgets": [600, 1200, 2400],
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
            "retained_temporary_and_allocator_overhead_bytes": max(0, bump - max_total) if bump is not None else None,
            "note": "bump_allocated_bytes exact from exported kenga_heap; includes all default-seed 11 conditions with no freeing",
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
        "benchmark": "general_agent_v6_stage5_9_host",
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
            "timing": "perf_counter around real child process wall-clock; deterministic report has no in-language timer; lookups/calls/bytes exact",
            "rss": "OS peak working set (Windows peak_wset) or VmHWM/RSS sampling; WASM includes Node process",
            "parity": "four independent fields per environment: raw_bytes, normalized_bytes (CRLF->LF only), canonical_json_bytes, canonical_sha256; required equal canonical length/SHA-256/content and normalized content; raw sizes published",
            "baseline_preserved": "chunked emitter and 512 MiB WASM linear memory unchanged; no optimization before/after in Stage 5.9",
            "energy": "not measured; only real target-host counters may be reported separately",
        },
    }
    with tempfile.TemporaryDirectory() as td:
        hex_path = Path(td) / "general_v6_full.hex"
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
            reports[rt] = extract_report(r["stdout"])
            entry = {"wall_ms": r["wall_ms"], "peak_rss_mib": r["peak_rss_mib"], "rss_method": r["rss_method"],
                     "stdout_raw_bytes": len(r["stdout"]), "stdout_normalized_bytes": len(normalize_bytes(r["stdout"]))}
            if rt == "wasm":
                stats = wasm_mem_stats(r["stderr"])
                entry["wasm_mem_stats"] = stats
                result["memory_breakdown"] = memory_breakdown(reports[rt], stats)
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
            "fresh_only_804_820": {
                "seeds": [s for s in ext.get("eval_seeds", []) if s >= 804],
                "summary": summarize_report(subset_report(ext, 804)),
                "note": "subset excluding pilot-overlap seeds 801-803; full 801-820 aggregate is primary and no seed hidden/dropped",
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
