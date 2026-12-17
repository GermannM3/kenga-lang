"""Host benchmark + aggregate summaries + four-field parity for Stage 5.6."""
import argparse
import copy
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import psutil
except Exception:
    psutil = None

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from general_v3_common import (  # noqa: E402
    EXE, NODE, ROOT, SOURCE, canonical_json_bytes, emit_wasm, extract_report,
    normalize_bytes, single_parity,
)

PHASE_NAMES = ["A_geom_v", "B_logic_xor", "C_tabular_1d", "D_geom_v_shift", "E_logic_ctx_or"]
MEAN_FIELDS = [
    "old_retention_permille", "new_skill_permille", "final_seen_permille",
    "memory_bytes", "max_memory_bytes", "snapshot_bytes", "params", "steps",
    "storage_precision_permille", "storage_recall_permille",
    "retrieval_precision_permille", "retrieval_recall_permille",
    "saved_total", "saved_useful", "useful_generated",
    "retrieved_total", "retrieved_useful", "available_useful",
    "consolidations", "merged_samples", "forgotten_items",
    "episodes_items", "facts_items", "replay_items", "procedures_items",
]


def mean(vals):
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals), 3) if vals else None


def aggregate_runs(runs, key):
    groups = {}
    for run in runs:
        g = groups.setdefault(run.get(key), [])
        g.append(run)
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
        d["mean_phase_val_permille"] = {
            PHASE_NAMES[i]: mean([r.get("phase_val_permille", [None] * 5)[i] for r in rs])
            for i in range(5)
        }
        out[name] = d
    return out


def add_deltas(base, target, label):
    return {
        "old_retention_delta_permille": round(target["mean_old_retention_permille"] - base["mean_old_retention_permille"], 3),
        "new_skill_delta_permille": round(target["mean_new_skill_permille"] - base["mean_new_skill_permille"], 3),
        "final_seen_delta_permille": round(target["mean_final_seen_permille"] - base["mean_final_seen_permille"], 3),
    }


def summarize_report(report):
    mv_runs = report.get("memory_value", {}).get("runs", [])
    sel_runs = report.get("experience_selection", {}).get("runs", [])
    cap_runs = report.get("capacity_efficiency", {}).get("runs", [])
    mv_agg = aggregate_runs(mv_runs, "policy")
    sel_agg = aggregate_runs(sel_runs, "policy")
    cap_agg = aggregate_runs(cap_runs, "cell")
    deltas = {}
    if "no_memory" in mv_agg:
        base = mv_agg["no_memory"]
        for cond, d in mv_agg.items():
            if cond != "no_memory":
                deltas[cond] = add_deltas(base, d, cond)
        if "irrelevant_memory" in mv_agg:
            deltas["irrelevant_penalty_vs_no_memory"] = add_deltas(base, mv_agg["irrelevant_memory"], "irrelevant")
        if "oracle_memory" in mv_agg and "all_memory" in mv_agg:
            deltas["oracle_minus_all_memory"] = add_deltas(mv_agg["all_memory"], mv_agg["oracle_memory"], "oracle-all")
    sel_deltas = {}
    if "keep_everything" in sel_agg:
        for pol, d in sel_agg.items():
            if pol != "keep_everything":
                sel_deltas[pol] = add_deltas(sel_agg["keep_everything"], d, pol)
    cap_deltas = {}
    if "h8_no_memory" in cap_agg:
        for cell, d in cap_agg.items():
            if cell != "h8_no_memory":
                cap_deltas[cell] = add_deltas(cap_agg["h8_no_memory"], d, cell)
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
        "memory_value": {"runs": len(mv_runs), "conditions": mv_agg, "deltas_vs_no_memory": deltas},
        "experience_selection": {"runs": len(sel_runs), "policies": sel_agg, "deltas_vs_keep_everything": sel_deltas},
        "capacity_efficiency": {"runs": len(cap_runs), "cells": cap_agg, "deltas_vs_h8_no_memory": cap_deltas},
        "hardware_validation": report.get("hardware_validation"),
    }


def subset_report(report, min_seed):
    out = copy.deepcopy(report)
    for sect in ["memory_value", "experience_selection", "capacity_efficiency"]:
        out[sect]["runs"] = [r for r in report[sect]["runs"] if r.get("seed", 0) >= min_seed]
    out["eval_seeds"] = [s for s in report.get("eval_seeds", []) if s >= min_seed]
    return out


def pilot_summary(ext_report):
    p = ext_report.get("pilot_validation")
    if not p:
        return None
    return {
        "mode": p.get("mode"), "eval_split": p.get("eval_split"),
        "eval_seeds": p.get("eval_seeds"),
        "note": p.get("note"),
        "summary": {
            "memory_value": {
                "runs": len(p["memory_value"]["runs"]),
                "conditions": aggregate_runs(p["memory_value"]["runs"], "policy"),
            },
            "experience_selection": {
                "runs": len(p["experience_selection"]["runs"]),
                "policies": aggregate_runs(p["experience_selection"]["runs"], "policy"),
            },
            "capacity_efficiency": {
                "runs": len(p["capacity_efficiency"]["runs"]),
                "cells": aggregate_runs(p["capacity_efficiency"]["runs"], "cell"),
            },
        },
    }


def peak_rss(proc, pid):
    peak = 0
    method = "unavailable"
    if psutil is not None and proc is not None:
        try:
            mi = proc.memory_info()
            peak = max(peak, int(mi.rss))
            method = "sampled_rss"
            if hasattr(mi, "peak_wset") and mi.peak_wset:
                peak = max(peak, int(mi.peak_wset))
                method = "peak_wset"
        except Exception:
            pass
    if method == "unavailable" and os.path.exists("/proc/%d/status" % pid):
        try:
            txt = Path("/proc/%d/status" % pid).read_text()
            m = re.search(r"VmHWM:\s+(\d+)\s+kB", txt)
            if m:
                peak = max(peak, int(m.group(1)) * 1024)
                method = "vmhwm"
        except Exception:
            pass
    return peak, method


def run_measured(cmd, env=None):
    with tempfile.TemporaryDirectory() as td:
        out_path = Path(td) / "out.bin"
        err_path = Path(td) / "err.bin"
        full_env = os.environ.copy()
        if env:
            full_env.update(env)
        t0 = time.perf_counter()
        with open(out_path, "wb") as fout, open(err_path, "wb") as ferr:
            p = subprocess.Popen(cmd, cwd=str(ROOT), stdout=fout, stderr=ferr, env=full_env)
            proc = None
            if psutil is not None:
                try:
                    proc = psutil.Process(p.pid)
                except Exception:
                    proc = None
            peak = 0
            method = "unavailable"
            while True:
                b, m = peak_rss(proc, p.pid)
                if b > peak:
                    peak = b
                if m != "unavailable":
                    method = m
                if p.poll() is not None:
                    break
                time.sleep(0.001)
            p.wait()
            wall = time.perf_counter() - t0
        return {
            "exit": int(p.returncode),
            "wall_ms": round(wall * 1000.0, 3),
            "peak_rss_mib": round(peak / (1024.0 * 1024.0), 3) if peak else None,
            "rss_method": method,
            "stdout": out_path.read_bytes(),
            "stderr": err_path.read_bytes(),
        }


def wasm_mem_stats(stderr_bytes):
    for line in stderr_bytes.decode("utf-8", errors="replace").splitlines():
        if line.startswith("KENGA_WASM_MEM_STATS="):
            return json.loads(line[len("KENGA_WASM_MEM_STATS="):])
    return None


def memory_breakdown(report, stats=None):
    mv = report["memory_value"]["runs"]
    sel = report["experience_selection"]["runs"]
    cap = report["capacity_efficiency"]["runs"]
    max_mem = max((r["max_memory_bytes"] for r in mv + sel + cap), default=0)
    max_snap = max((r["snapshot_bytes"] for r in mv + sel + cap), default=0)
    out = {
        "baseline": {
            "emitter": "chunked box buffers (Stage 5 baseline, unchanged)",
            "linear_memory_bytes": 536870912,
            "linear_memory_pages": 8192,
            "linear_memory_mib": 512.0,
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
            "note": "bump_allocated_bytes exact from exported kenga_heap; includes all 17+ runs for default seed with no freeing; residual over max logical memory is transient JSON/eval/retrieval buffers retained by bump allocation",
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
        "benchmark": "general_agent_v3_stage5_6_host",
        "example": args.example,
        "machine": {
            "platform": platform.platform(),
            "system": platform.system(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
            "ram_gib": round(psutil.virtual_memory().total / (1024 ** 3), 2) if psutil else None,
            "python": platform.python_version(),
            "node": subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout.strip(),
            "label": "current_local_host_i7_7700K_GTX1660SUPER_not_old_hardware",
        },
        "method": {
            "timing": "perf_counter around real child process wall-clock",
            "rss": "OS peak working set (Windows peak_wset) or VmHWM/RSS sampling; WASM includes Node process",
            "wasm_bump_telemetry": "optional KENGA_WASM_MEM_STATS=1 prints exported kenga_heap global before/after; instrumentation only",
            "parity": "four independent fields per environment: raw_bytes, normalized_bytes (CRLF->LF only), canonical_json_bytes, canonical_sha256; required equal canonical length/SHA-256/content and normalized content; raw sizes published",
            "baseline_preserved": "chunked emitter and 512 MiB WASM linear memory unchanged; no optimization before/after in Stage 5.6",
            "energy": "not measured; only real target-host counters may be reported separately",
        },
    }
    with tempfile.TemporaryDirectory() as td:
        hex_path = Path(td) / "general_v3_full.hex"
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
            entry = {
                "wall_ms": r["wall_ms"], "peak_rss_mib": r["peak_rss_mib"],
                "rss_method": r["rss_method"],
                "stdout_raw_bytes": len(r["stdout"]),
                "stdout_normalized_bytes": len(normalize_bytes(r["stdout"])),
            }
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
            "seeds": ext.get("eval_seeds"),
            "runner_wall_ms": args.extended_wall_ms,
            "summary": summarize_report(ext),
            "pilot_validation": pilot_summary(ext),
            "fresh_only_504_520": {
                "seeds": [s for s in ext.get("eval_seeds", []) if s >= 504],
                "summary": summarize_report(subset_report(ext, 504)),
                "note": "subset excluding pilot-overlap seeds 501-503; full 501-520 aggregate is primary and no seed is hidden/dropped",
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
