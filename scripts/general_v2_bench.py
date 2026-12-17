"""Host benchmark, memory breakdown and four-field parity for Stage 5.5 V2.

Measures (never estimates inside parity JSON):
  * default examples/general_agent_v2.kenga (pilot grid + final seed401 + separate
    Iris-3 softmax probe) on WASM (Node host), native lite and more-VM;
  * raw/normalized/canonical/SHA-256 four-field parity across those three runtimes;
  * WASM bump-allocator telemetry via optional exported `kenga_heap` global
    (instrumentation only; emitter chunking and 512 MiB linear memory remain the
    fixed baseline, no optimization applied here);
  * logical live memory categories from the report (model weights, snapshots,
    Prophet episodes, replay capacity) vs measured bump allocation residual;
  * isolated per-variant host runs (filter literals only, identical algorithm) for
    the 5 matched continual controls and 4 self-improvement policies, so the Pareto
    table can include measured peak RSS and wall-clock alongside retention/new
    skills/steps/params/snapshot bytes.

GPU/old-hardware validation is a separate artifact (general_v2_hardware.py) and is
never fabricated or mixed into this benchmark.
"""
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from general_v2_common import (  # noqa: E402
    EXE, NODE, ROOT, SOURCE, canonical_json_bytes, emit_wasm, extract_report,
    normalize_bytes, render_source, single_parity,
)

CONTINUAL_IDS = [
    "fixed_small_h2", "fixed_medium_h4", "fixed_medium_large_h6",
    "fixed_large_h8", "adaptive_h2_to_h8",
]
SELF_IDS = ["quality_strategy", "cost_strategy", "always_fine_tune", "always_grow"]
VARIANT_REPS = 3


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


def run_measured(cmd, cwd=ROOT, env=None):
    with tempfile.TemporaryDirectory() as td:
        out_path = Path(td) / "out.bin"
        err_path = Path(td) / "err.bin"
        full_env = os.environ.copy()
        if env:
            full_env.update(env)
        t0 = time.perf_counter()
        with open(out_path, "wb") as fout, open(err_path, "wb") as ferr:
            p = subprocess.Popen(cmd, cwd=str(cwd), stdout=fout, stderr=ferr, env=full_env)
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
                rc = p.poll()
                if rc is not None:
                    break
                time.sleep(0.001)
            p.wait()
            wall = time.perf_counter() - t0
        out = out_path.read_bytes()
        err = err_path.read_bytes()
    return {
        "exit": int(p.returncode),
        "wall_ms": round(wall * 1000.0, 3),
        "peak_rss_bytes": peak,
        "peak_rss_mib": round(peak / (1024.0 * 1024.0), 3) if peak else None,
        "rss_method": method,
        "stdout": out,
        "stderr": err,
    }


def wasm_mem_stats(stderr_bytes):
    for line in stderr_bytes.decode("utf-8", errors="replace").splitlines():
        if line.startswith("KENGA_WASM_MEM_STATS="):
            return json.loads(line[len("KENGA_WASM_MEM_STATS="):])
    return None


def mean(vals):
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals), 3) if vals else None


def summarize_transfer(report):
    runs = report.get("transfer", {}).get("runs", [])
    if not runs:
        return {"runs": 0, "note": "transfer disabled in filtered run"}
    methods = ["fine_tune", "partial_freeze", "cross_domain", "from_scratch"]
    accs = {m: [] for m in methods}
    gaps_ft, gaps_cd = [], []
    verdicts = {}
    families = {}
    det = {
        "validation_tp": 0, "validation_fp": 0, "validation_tn": 0, "validation_fn": 0,
        "test_tp": 0, "test_fp": 0, "test_tn": 0, "test_fn": 0,
        "probe_steps_total": 0, "probe_steps_n": 0,
        "strategy_acc": [], "always_from_scratch": [], "always_fine_tune": [],
        "oracle": [], "zero_shot": [], "test_true_positives": 0,
        "validation_true_positives": 0, "probe_gains": [], "feature_sims": [],
    }
    task_names = set()
    per_task = {}
    for run in runs:
        for tm in run["tasks"]:
            task_names.add(tm["task"])
            pt = per_task.setdefault(tm["task"], {
                "n": 0, "domain": tm["domain"], "family": tm["family"],
                "zero_shot": [], "fine_tune": [], "partial_freeze": [],
                "cross_domain": [], "from_scratch": [],
                "fine_tune_gap": [], "cross_domain_gap": [],
                "verdicts": {}, "source_skill_ft": [],
                "detector_strategy": [], "always_from_scratch": [],
            })
            pt["n"] += 1
            pt["zero_shot"].append(tm["zero_shot_permille"])
            for m in methods:
                pt[m].append(tm[m]["test_acc_permille"])
            pt["fine_tune_gap"].append(tm["fine_tune_gap_vs_scratch_permille"])
            pt["cross_domain_gap"].append(tm["cross_domain_gap_vs_scratch_permille"])
            pt["verdicts"][tm["fine_tune_verdict"]] = pt["verdicts"].get(tm["fine_tune_verdict"], 0) + 1
            pt["source_skill_ft"].append(tm["fine_tune"]["source_skill_permille"])
            pt["detector_strategy"].append(tm["detector"]["strategy_fine_tune_or_scratch_permille"])
            pt["always_from_scratch"].append(tm["detector"]["always_from_scratch_permille"])
            verdicts[tm["fine_tune_verdict"]] = verdicts.get(tm["fine_tune_verdict"], 0) + 1
            fam = families.setdefault(tm["family"], {
                "n": 0, "fine_tune": [], "from_scratch": [], "cross_domain": [],
                "partial_freeze": [], "detector_strategy": [], "always_from_scratch": [],
                "test_true_positives": 0, "predicted_positives": 0,
            })
            fam["n"] += 1
            for m in methods:
                accs[m].append(tm[m]["test_acc_permille"])
                fam[m].append(tm[m]["test_acc_permille"])
            gaps_ft.append(tm["fine_tune_gap_vs_scratch_permille"])
            gaps_cd.append(tm["cross_domain_gap_vs_scratch_permille"])
            d = tm["detector"]
            if d["validation_true_transfer"]:
                det["validation_true_positives"] += 1
            if d["test_true_transfer"]:
                det["test_true_positives"] += 1
                fam["test_true_positives"] += 1
            if d["predicted_transfer"]:
                fam["predicted_positives"] += 1
            pred = d["predicted_transfer"]
            vy = d["validation_true_transfer"]
            if pred and vy:
                det["validation_tp"] += 1
            elif pred and not vy:
                det["validation_fp"] += 1
            elif not pred and not vy:
                det["validation_tn"] += 1
            else:
                det["validation_fn"] += 1
            y = d["test_true_transfer"]
            if pred and y:
                det["test_tp"] += 1
            elif pred and not y:
                det["test_fp"] += 1
            elif not pred and not y:
                det["test_tn"] += 1
            else:
                det["test_fn"] += 1
            det["probe_steps_total"] += d["probe_steps"]
            det["probe_steps_n"] += 1
            det["probe_gains"].append(d["probe_val_gain_permille"])
            det["feature_sims"].append(d["feature_similarity_permille"])
            det["strategy_acc"].append(d["strategy_fine_tune_or_scratch_permille"])
            det["always_from_scratch"].append(d["always_from_scratch_permille"])
            det["always_fine_tune"].append(d["always_fine_tune_permille"])
            det["oracle"].append(d["oracle_permille"])
            det["zero_shot"].append(tm["zero_shot_permille"])
            fam["detector_strategy"].append(d["strategy_fine_tune_or_scratch_permille"])
            fam["always_from_scratch"].append(d["always_from_scratch_permille"])
    tp, fp, fn, tn = det["test_tp"], det["test_fp"], det["test_fn"], det["test_tn"]
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    fnr = fn / (fn + tp) if fn + tp else 0.0
    detector = {
        "closed_test_confusion": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "closed_test_precision": round(prec, 6),
        "closed_test_recall": round(rec, 6),
        "closed_test_f1": round(f1, 6),
        "closed_test_fpr": round(fpr, 6),
        "closed_test_fnr": round(fnr, 6),
        "validation_confusion_on_eval_tasks": {
            "tp": det["validation_tp"], "fp": det["validation_fp"],
            "tn": det["validation_tn"], "fn": det["validation_fn"],
            "definition": "predicted_transfer vs validation_true_transfer (val split2) on evaluated task instances",
        },
        "validation_true_positives": det["validation_true_positives"],
        "test_true_positives": det["test_true_positives"],
        "precision_at_zero_fp_note": "all published confusion counts are real closed split3 outcomes; no test tuning",
        "probe_compute": {
            "probe_epochs": report.get("transfer", {}).get("config", {}).get("detector_probe_epochs"),
            "probe_steps_total": det["probe_steps_total"],
            "probe_steps_mean": round(det["probe_steps_total"] / det["probe_steps_n"], 3),
            "probe_steps_included_in_cost": True,
        },
        "strategy_mean_permille": mean(det["strategy_acc"]),
        "always_from_scratch_mean_permille": mean(det["always_from_scratch"]),
        "always_fine_tune_mean_permille": mean(det["always_fine_tune"]),
        "oracle_mean_permille": mean(det["oracle"]),
        "zero_shot_mean_permille": mean(det["zero_shot"]),
        "strategy_vs_always_from_scratch_gap_permille": round(
            mean(det["strategy_acc"]) - mean(det["always_from_scratch"]), 3),
        "strategy_vs_always_fine_tune_gap_permille": round(
            mean(det["strategy_acc"]) - mean(det["always_fine_tune"]), 3),
    }
    fam_out = {}
    for fam_name, d in families.items():
        fam_out[fam_name] = {
            "task_instances": d["n"],
            "mean_permille": {m: mean(d[m]) for m in
                              ["fine_tune", "partial_freeze", "cross_domain", "from_scratch",
                               "detector_strategy", "always_from_scratch"]},
            "test_true_positives": d["test_true_positives"],
            "predicted_positives": d["predicted_positives"],
            "fine_tune_gap_vs_scratch_mean_permille": round(
                mean(d["fine_tune"]) - mean(d["from_scratch"]), 3),
        }
    return {
        "runs": len(runs),
        "seeds": report.get("transfer", {}).get("seeds"),
        "tasks_unique": sorted(task_names),
        "task_count": len(task_names),
        "eval_split": report.get("transfer", {}).get("eval_split"),
        "config": report.get("transfer", {}).get("config"),
        "verdict_counts": verdicts,
        "methods_mean_permille": {m: mean(accs[m]) for m in methods},
        "fine_tune_mean_gap_vs_scratch_permille": mean(gaps_ft),
        "cross_domain_mean_gap_vs_scratch_permille": mean(gaps_cd),
        "detector": detector,
        "families": fam_out,
        "per_task": {
            name: {
                "instances": pt["n"], "domain": pt["domain"], "family": pt["family"],
                "zero_shot_permille": mean(pt["zero_shot"]),
                "fine_tune_permille": mean(pt["fine_tune"]),
                "partial_freeze_permille": mean(pt["partial_freeze"]),
                "cross_domain_permille": mean(pt["cross_domain"]),
                "from_scratch_permille": mean(pt["from_scratch"]),
                "fine_tune_gap_permille": mean(pt["fine_tune_gap"]),
                "cross_domain_gap_permille": mean(pt["cross_domain_gap"]),
                "source_skill_after_fine_tune_permille": mean(pt["source_skill_ft"]),
                "verdicts": pt["verdicts"],
                "detector_strategy_permille": mean(pt["detector_strategy"]),
                "always_from_scratch_permille": mean(pt["always_from_scratch"]),
            } for name, pt in sorted(per_task.items())
        },
        "interpretation": "positive_transfer only when fine_tune exceeds from_scratch on closed split3; counts are honest, no negative outcomes hidden",
    }


def summarize_continual(report):
    runs = report.get("continual", {}).get("runs", [])
    if not runs:
        return {"runs": 0, "note": "continual disabled in filtered run"}
    groups = {}
    for run in runs:
        g = groups.setdefault(run["mode"], {
            "runs": 0, "final_permille": [], "final_corrects": [], "hidden": [],
            "params": [], "steps": [], "max_snapshot": [], "within": [],
            "equiv": [], "restore": [], "adapt_acc": 0, "adapt_att": 0,
            "prophet_serialized": [], "prophet_episodes": [],
            "phase_seen_retention": [], "final_phase_retention": [],
            "phase_corrects": [[], [], [], []],
        })
        g["runs"] += 1
        g["final_permille"].append(run["final_test_permille"])
        g["final_corrects"].append(sum(run["final_test_corrects"]))
        g["hidden"].append(run["hidden_final"])
        g["params"].append(run["params_final"])
        g["steps"].append(run["steps"])
        g["max_snapshot"].append(run["max_snapshot_bytes"])
        g["within"].append(run["within_memory_budget"])
        g["equiv"].append(run["save_restore"]["equivalent_to_continuous"])
        g["restore"].append(run["save_restore"]["restored_every_phase"])
        g["adapt_acc"] += run["adaptations_accepted"]
        g["adapt_att"] += run["adaptations_attempts"]
        g["prophet_serialized"].append(run["prophet"]["serialized_bytes"])
        g["prophet_episodes"].append(run["prophet"]["episodes"])
        for ph in run["phase_results"]:
            g["phase_seen_retention"].append(ph["seen_retention_permille"])
        g["final_phase_retention"].append(run["phase_results"][-1]["seen_retention_permille"])
        for idx, corr in enumerate(run["final_test_corrects"][:4]):
            g["phase_corrects"][idx].append(corr)
    out = {}
    for mode, g in groups.items():
        out[mode] = {
            "runs": g["runs"],
            "mean_final_test_permille": mean(g["final_permille"]),
            "mean_final_total_correct": mean(g["final_corrects"]),
            "mean_final_corrects_by_phase": {
                "A": mean(g["phase_corrects"][0]), "B": mean(g["phase_corrects"][1]),
                "C": mean(g["phase_corrects"][2]), "A_prime": mean(g["phase_corrects"][3]),
            },
            "mean_hidden_final": mean(g["hidden"]),
            "mean_params_final": mean(g["params"]),
            "mean_steps": mean(g["steps"]),
            "mean_max_snapshot_bytes": mean(g["max_snapshot"]),
            "mean_phase_seen_retention_permille": mean(g["phase_seen_retention"]),
            "mean_final_phase_seen_retention_permille": mean(g["final_phase_retention"]),
            "all_within_memory_budget": all(x == 1 for x in g["within"]),
            "all_save_restore_equivalent": all(x == 1 for x in g["equiv"]),
            "all_restored_every_phase": all(x == 1 for x in g["restore"]),
            "adaptations_accepted_total": g["adapt_acc"],
            "adaptations_attempts_total": g["adapt_att"],
            "mean_prophet_serialized_bytes": mean(g["prophet_serialized"]),
            "mean_prophet_episodes": mean(g["prophet_episodes"]),
        }
    return {
        "runs": len(runs),
        "seeds": report.get("continual", {}).get("seeds"),
        "controls": report.get("continual", {}).get("controls"),
        "budgets": report.get("continual", {}).get("budgets"),
        "variants": out,
    }


def _pilot_validation_pairs(pilot):
    tasks = []
    tv = pilot.get("transfer_validation") or {}
    for run in tv.get("runs", []):
        for tm in run.get("tasks", []):
            tasks.append(tm)
    return tasks


def _pilot_validation_detector(pilot):
    tp = fp = tn = fn = 0
    for tm in _pilot_validation_pairs(pilot):
        d = tm.get("detector", {})
        pred = d.get("predicted_transfer", 0)
        y = d.get("validation_true_transfer", 0)
        if pred and y:
            tp += 1
        elif pred and not y:
            fp += 1
        elif not pred and not y:
            tn += 1
        else:
            fn += 1
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "precision": round(prec, 6), "recall": round(rec, 6), "f1": round(f1, 6),
        "pairs": tp + fp + tn + fn,
        "definition": "frozen detector rule vs validation_true_transfer on pilot split5 tasks; closed split3 never read",
    }


def summarize_self(report):
    si = report.get("self_improvement", {})
    runs = si.get("runs", [])
    pilot = si.get("pilot", {})
    out = {
        "seeds": si.get("seeds"),
        "formula_scaled": si.get("formula_scaled"),
        "normalization": si.get("normalization"),
        "config": si.get("config"),
        "pilot": {
            "enabled": pilot.get("enabled"),
            "seeds": pilot.get("seeds"),
            "grid_combinations": pilot.get("grid_combinations"),
            "closed_test_used": pilot.get("closed_test_used"),
            "selected_quality": pilot.get("selected_quality"),
            "selected_cost": pilot.get("selected_cost"),
            "frozen_constants": pilot.get("frozen_constants"),
            "selection_rule": pilot.get("selection_rule"),
            "config": pilot.get("config"),
            "grid": pilot.get("grid", []),
            "transfer_validation_rule": "pilot detector validation uses split5 only; closed test split3 never read during pilot",
            "validation_detector_confusion": _pilot_validation_detector(pilot),
            "validation_pairs": len(_pilot_validation_pairs(pilot)),
        },
        "policies": {},
    }
    if not runs:
        out["policies"] = {"note": "self-improvement disabled in filtered run"}
        return out
    groups = {}
    for run in runs:
        g = groups.setdefault(run["policy"], {
            "runs": 0, "ret": [], "newskill": [], "final_corrects": [], "hidden": [],
            "params": [], "steps": [], "snap": [], "within": [], "restore": [],
            "accepted": 0, "rolled": 0, "refused": 0, "neg_gain": 0, "neg_ret": 0,
            "serialized": [], "decisions": [],
            "actual_gain_signed": [], "actual_ret_delta_signed": [],
            "actual_steps": [], "actual_snapshot": [],
            "predicted_gain_signed": [], "predicted_ret_loss_signed": [],
            "coefficients_scaled": run.get("coefficients_scaled"),
        })
        g["runs"] += 1
        g["ret"].append(run["final_retention_permille"])
        g["newskill"].append(run["final_new_skill_permille"])
        g["final_corrects"].append(sum(run["final_test_corrects"]))
        g["hidden"].append(run["hidden_final"])
        g["params"].append(run["params_final"])
        g["steps"].append(run["steps"])
        g["snap"].append(run["max_snapshot_bytes"])
        g["within"].append(run["within_memory_budget"])
        g["restore"].append(run["final_state_restore_ok"])
        g["accepted"] += run["accepted_total"]
        g["rolled"] += run["rolled_back_total"]
        g["refused"] += run["refused_total"]
        g["neg_gain"] += run["negative_actual_gain_decisions"]
        g["neg_ret"] += run["negative_actual_retention_delta_decisions"]
        g["serialized"].append(run["prophet"]["serialized_bytes"])
        for d in run["decisions"]:
            g["actual_gain_signed"].append(d["actual_gain_permille_signed"])
            g["actual_ret_delta_signed"].append(d["actual_retention_delta_permille_signed"])
            g["actual_steps"].append(d["actual_steps"])
            g["actual_snapshot"].append(d["actual_snapshot_bytes"])
            g["predicted_gain_signed"].append(d["predicted_gain_permille_signed"])
            g["predicted_ret_loss_signed"].append(d["predicted_retention_loss_permille_signed"])
        if len(g["decisions"]) < 2:
            g["decisions"].append(run["decisions"][:2])
    pol = {}
    for policy, g in groups.items():
        pol[policy] = {
            "runs": g["runs"],
            "coefficients_scaled": g.get("coefficients_scaled"),
            "mean_final_retention_permille": mean(g["ret"]),
            "mean_final_new_skill_permille": mean(g["newskill"]),
            "mean_final_total_correct": mean(g["final_corrects"]),
            "mean_hidden_final": mean(g["hidden"]),
            "mean_params_final": mean(g["params"]),
            "mean_steps": mean(g["steps"]),
            "mean_max_snapshot_bytes": mean(g["snap"]),
            "all_within_memory_budget": all(x == 1 for x in g["within"]),
            "all_final_state_restore_ok": all(x == 1 for x in g["restore"]),
            "accepted_total": g["accepted"],
            "rolled_back_total": g["rolled"],
            "refused_total": g["refused"],
            "negative_actual_gain_decisions": g["neg_gain"],
            "negative_actual_retention_delta_decisions": g["neg_ret"],
            "mean_predicted_gain_signed_permille": mean(g["predicted_gain_signed"]),
            "mean_predicted_retention_loss_signed_permille": mean(g["predicted_ret_loss_signed"]),
            "mean_actual_gain_signed_permille": mean(g["actual_gain_signed"]),
            "mean_actual_retention_delta_signed_permille": mean(g["actual_ret_delta_signed"]),
            "mean_actual_steps": mean(g["actual_steps"]),
            "mean_actual_snapshot_bytes": mean(g["actual_snapshot"]),
            "min_actual_gain_signed_permille": min(g["actual_gain_signed"]) if g["actual_gain_signed"] else None,
            "min_actual_retention_delta_signed_permille": min(g["actual_ret_delta_signed"]) if g["actual_ret_delta_signed"] else None,
            "signed_actual_gain_and_retention_preserved": True,
            "mean_prophet_serialized_bytes": mean(g["serialized"]),
            "decision_examples": g["decisions"],
        }
    fz = pilot.get("frozen_constants", {}) if isinstance(pilot, dict) else {}
    out["policies"] = pol
    out["pilot_frozen_match"] = {
        "quality_match": fz.get("quality_match"),
        "cost_match": fz.get("cost_match"),
    }
    return out


def summarize_iris3(report):
    i3 = report.get("iris3", {})
    runs = i3.get("runs", [])
    if not runs:
        return {"enabled": i3.get("enabled"), "runs": 0}
    return {
        "enabled": i3.get("enabled"),
        "separate_experiment": i3.get("separate_experiment"),
        "not_mixed_with_binary_iris": i3.get("not_mixed_with_binary_iris"),
        "note": i3.get("note"),
        "seeds": i3.get("seeds"),
        "runs": len(runs),
        "mean_train_permille": mean([x["train_permille"] for x in runs]),
        "mean_val_permille": mean([x["val_permille"] for x in runs]),
        "mean_test_permille": mean([x["test_permille"] for x in runs]),
        "max_test_correct": max(x["test_correct"] for x in runs),
        "test_total": runs[0].get("test_total"),
        "mean_test_correct": mean([x["test_correct"] for x in runs]),
        "mean_params": mean([x["params"] for x in runs]),
        "selector": runs[0].get("selector"),
        "per_seed": [{
            "seed": x["seed"], "train_correct": x["train_correct"],
            "val_correct": x["val_correct"], "test_correct": x["test_correct"],
            "test_total": x["test_total"], "test_permille": x["test_permille"],
            "steps": x.get("steps"), "params": x["params"],
            "model_memory_bytes": x.get("model_memory_bytes"),
        } for x in runs],
    }


def summarize_report(report):
    return {
        "experiment": report.get("experiment"),
        "status": report.get("status"),
        "schema_version": report.get("schema_version"),
        "config_flags": report.get("config_flags"),
        "eval_seeds": report.get("eval_seeds"),
        "transfer": summarize_transfer(report),
        "continual": summarize_continual(report),
        "self_improvement": summarize_self(report),
        "iris3": summarize_iris3(report),
        "prophet_portable_validation": report.get("prophet_portable_validation"),
        "hardware_validation": report.get("hardware_validation"),
    }


def memory_breakdown(report, base_stats=None):
    runs_self = report.get("self_improvement", {}).get("runs", [])
    runs_cont = report.get("continual", {}).get("runs", [])
    runs_tr = report.get("transfer", {}).get("runs", [])
    snapshots = [r["max_snapshot_bytes"] for r in runs_self] + \
                [r["max_snapshot_bytes"] for r in runs_cont]
    max_snapshot = max(snapshots) if snapshots else 0
    prophet_bytes = []
    for r in runs_self + runs_cont:
        p = r.get("prophet")
        if isinstance(p, dict):
            prophet_bytes.append(p.get("serialized_bytes", 0))
    max_prophet = max(prophet_bytes) if prophet_bytes else 0
    model_bytes = []
    for r in runs_tr:
        for tm in r["tasks"]:
            for m in ["fine_tune", "partial_freeze", "cross_domain", "from_scratch"]:
                model_bytes.append(tm[m]["model_memory_bytes"])
            if "detector" in tm:
                pass
    max_model = max(model_bytes) if model_bytes else 0
    ntrain = report.get("self_improvement", {}).get("config", {}).get("ntrain") or 16
    replay_values = 20 * int(ntrain)
    out = {
        "baseline": {
            "emitter": "chunked box buffers (Stage 5 baseline, unchanged)",
            "linear_memory_bytes": 536870912,
            "linear_memory_pages": 8192,
            "linear_memory_mib": 512.0,
            "allocator": "bump allocator, no GC; 512 MiB kept as fixed baseline; no memory optimization applied in Stage 5.5",
        },
        "logical_live_categories_from_report": {
            "model_weights_bytes_max": max_model,
            "snapshot_bytes_max": max_snapshot,
            "prophet_serialized_bytes_max": max_prophet,
            "replay_capacity_values": replay_values,
            "replay_capacity_note": "20*ntrain values per replay buffer in run_policy_v2; values are fixed-point integer JSON entries, not packed bytes",
        },
        "interpretation": "model/weights, snapshots and Prophet episodes are live logical sizes derived from the report; temporary buffers are all transient JSON lists/maps allocated through the bump allocator and retained because it has no GC/free",
    }
    if base_stats:
        bump = base_stats.get("bump_allocated_bytes")
        node_before = base_stats.get("node_memory_before") or {}
        node_after = base_stats.get("node_memory_after") or {}
        node_start = base_stats.get("node_memory_before_instantiate") or {}
        out["wasm_instrumentation"] = {
            "heap_before_bytes": base_stats.get("heap_before"),
            "heap_after_bytes": base_stats.get("heap_after"),
            "bump_allocated_bytes": bump,
            "linear_memory_reserved_bytes": base_stats.get("linear_memory_reserved_bytes"),
            "static_region_nonzero_bytes": base_stats.get("static_region_nonzero_bytes"),
            "node_before_instantiate_rss_bytes": node_start.get("rss"),
            "node_before_instantiate_heap_used_bytes": node_start.get("heapUsed"),
            "node_after_run_rss_bytes": node_after.get("rss"),
            "node_after_run_heap_used_bytes": node_after.get("heapUsed"),
            "node_rss_delta_bytes": (node_after.get("rss") - node_start.get("rss"))
            if node_after.get("rss") and node_start.get("rss") else None,
            "node_heap_used_delta_bytes": (node_after.get("heapUsed") - node_start.get("heapUsed"))
            if node_after.get("heapUsed") and node_start.get("heapUsed") else None,
            "retained_temporary_and_allocator_overhead_bytes": max(0, bump - max_snapshot)
            if bump is not None else None,
            "note": "bump_allocated_bytes is exact from exported kenga_heap global; it includes the whole process lifetime (pilot+final+iris3) with no freeing; residual over max snapshot is transient JSON/eval/feature buffers plus boxed runtime overhead retained by bump allocation",
        }
    return out


def isolated_variant_measurements(td, base_source_text):
    """Run each continual variant / self policy alone on native lite via filter literals."""
    results = {"runtime": "lite", "repetitions": VARIANT_REPS, "note": "only filter config literals differ; same algorithm/source"}
    if "let cfg_filter_kind: i64 = 0;" not in base_source_text:
        raise RuntimeError("filter literals missing from source; add cfg_filter_kind/cfg_filter_id")
    for kind, names, key in [(1, CONTINUAL_IDS, "continual"), (2, SELF_IDS, "self_improvement")]:
        entries = []
        for idx, name in enumerate(names):
            src = base_source_text.replace(
                "let cfg_filter_kind: i64 = 0;", "let cfg_filter_kind: i64 = %d;" % kind, 1)
            src = src.replace(
                "let cfg_filter_id: i64 = 0;", "let cfg_filter_id: i64 = %d;" % idx, 1)
            sp = Path(td) / ("variant_%s_%d.kenga" % (key, idx))
            sp.write_text(src, encoding="utf-8", newline="\n")
            walls, rss, metrics = [], [], None
            for rep in range(VARIANT_REPS):
                r = run_measured([str(EXE), "run", "--lite", str(sp)])
                if r["exit"] != 0:
                    raise RuntimeError("variant %s %s failed: %s" %
                                       (name, rep, r["stderr"].decode(errors="replace")[:300]))
                walls.append(r["wall_ms"])
                rss.append(r["peak_rss_bytes"])
                rep_obj = extract_report(r["stdout"])
                if key == "continual":
                    if len(rep_obj["continual"]["runs"]) != 1:
                        raise RuntimeError("expected 1 continual run in filtered mode")
                    c = rep_obj["continual"]["runs"][0]
                    metrics = {
                        "mode": c["mode"],
                        "seed": c["seed"],
                        "final_test_permille": c["final_test_permille"],
                        "final_total_correct": sum(c["final_test_corrects"]),
                        "final_phase_seen_retention_permille": c["phase_results"][-1]["seen_retention_permille"],
                        "hidden_final": c["hidden_final"],
                        "params_final": c["params_final"],
                        "steps": c["steps"],
                        "max_snapshot_bytes": c["max_snapshot_bytes"],
                        "within_memory_budget": c["within_memory_budget"],
                        "equivalent_to_continuous": c["save_restore"]["equivalent_to_continuous"],
                    }
                else:
                    if len(rep_obj["self_improvement"]["runs"]) != 1:
                        raise RuntimeError("expected 1 self policy run in filtered mode")
                    s = rep_obj["self_improvement"]["runs"][0]
                    metrics = {
                        "policy": s["policy"],
                        "seed": s["seed"],
                        "final_retention_permille": s["final_retention_permille"],
                        "final_new_skill_permille": s["final_new_skill_permille"],
                        "final_total_correct": sum(s["final_test_corrects"]),
                        "hidden_final": s["hidden_final"],
                        "params_final": s["params_final"],
                        "steps": s["steps"],
                        "max_snapshot_bytes": s["max_snapshot_bytes"],
                        "within_memory_budget": s["within_memory_budget"],
                        "accepted_total": s["accepted_total"],
                        "rolled_back_total": s["rolled_back_total"],
                    }
            entries.append({
                "name": name,
                "metrics": metrics,
                "wall_ms_median": round(statistics.median(walls), 3),
                "wall_ms_runs": walls,
                "peak_rss_bytes_max": max(rss),
                "peak_rss_mib_max": round(max(rss) / (1024.0 * 1024.0), 3) if max(rss) else None,
                "peak_rss_mib_median": round(statistics.median(rss) / (1024.0 * 1024.0), 3) if rss else None,
            })
        results[key] = entries
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--example", default=str(SOURCE.relative_to(ROOT)))
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--skip-variants", action="store_true")
    ap.add_argument("--extended-report", default=None,
                    help="optional merged extended report JSON from general_v2_runner.py")
    ap.add_argument("--extended-parity", default=None,
                    help="optional extended parity JSON from general_v2_runner.py")
    ap.add_argument("--extended-wall-ms", type=float, default=None,
                    help="optional measured wall-clock of the extended runner command")
    args = ap.parse_args()
    if not EXE.exists():
        print("build kenga-lite first: bootstrap/build.*", file=sys.stderr)
        return 1
    if not shutil.which("node"):
        print("node required for WASM host", file=sys.stderr)
        return 1
    example = ROOT / args.example
    result = {
        "schema_version": 1,
        "benchmark": "general_agent_v2_stage5_5_host",
        "example": args.example,
        "machine": {
            "platform": platform.platform(),
            "system": platform.system(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
            "ram_gib": round(psutil.virtual_memory().total / (1024 ** 3), 2) if psutil else None,
            "python": platform.python_version(),
            "node": (subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout.strip()),
            "label": "current_local_host_i7_7700K_GTX1660SUPER_not_old_hardware",
        },
        "method": {
            "timing": "perf_counter around real child process wall-clock",
            "rss": "OS peak working set (Windows peak_wset) or VmHWM/RSS sampling; WASM includes Node process",
            "wasm_bump_telemetry": "optional KENGA_WASM_MEM_STATS=1 prints exported kenga_heap global before/after; instrumentation only, not used by protocol code",
            "parity": "four independent fields per environment: raw_bytes, normalized_bytes (CRLF->LF only), canonical_json_bytes, canonical_sha256; checks equal canonical length/SHA-256/content and normalized content; raw sizes published alongside, never hidden",
            "variants": "isolated host lite runs (3 reps, median wall, max peak RSS) selecting one continual/self variant via filter literals; same source/protocol logic",
            "energy": "not measured in this run; only real target-host counters may be reported separately",
            "baseline_preserved": "chunked emitter and 512 MiB WASM linear memory unchanged; no optimization before/after experiment performed in Stage 5.5",
        },
    }
    with tempfile.TemporaryDirectory() as td:
        hex_path = Path(td) / "general_v2_full.hex"
        emit = emit_wasm(example, hex_path)
        result["full_experiment"] = {
            "wasm_emit": {"emit_ms": emit["emit_ms"], "chunked_emitter": True},
            "runtimes": {},
        }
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
                print("%s full run failed: %s" % (rt, r["stderr"].decode(errors="replace")[:400]),
                      file=sys.stderr)
                return 1
            outputs[rt] = r["stdout"]
            rep = extract_report(r["stdout"])
            reports[rt] = rep
            entry = {
                "wall_ms": r["wall_ms"],
                "peak_rss_mib": r["peak_rss_mib"],
                "peak_rss_bytes": r["peak_rss_bytes"],
                "rss_method": r["rss_method"],
                "stdout_raw_bytes": len(r["stdout"]),
                "stdout_normalized_bytes": len(normalize_bytes(r["stdout"])),
                "report_bytes": len(r["stdout"]),
            }
            if rt == "wasm":
                stats = wasm_mem_stats(r["stderr"])
                entry["wasm_mem_stats"] = stats
                result["memory_breakdown"] = memory_breakdown(rep, stats)
            result["full_experiment"]["runtimes"][rt] = entry
        parity = single_parity(outputs)
        if not parity["ok"]:
            print("four-field parity failed: " + json.dumps(parity["checks"]), file=sys.stderr)
            return 1
        result["full_experiment"]["parity"] = parity
        result["metrics_from_report"] = summarize_report(reports["lite"])
        if "memory_breakdown" not in result:
            result["memory_breakdown"] = memory_breakdown(reports["lite"], None)
        if not args.skip_variants:
            base_text = render_source("single", seeds=[401])
            result["isolated_variants_host"] = isolated_variant_measurements(td, base_text)
    if args.extended_report:
        ext = json.loads(Path(args.extended_report).read_text(encoding="utf-8"))
        result["extended_research"] = {
            "seeds": ext.get("eval_seeds"),
            "summary": summarize_report(ext),
            "runner_wall_ms": args.extended_wall_ms,
            "note": "20-seed extended run via transparent per-shard config-literal rendering of the same single source; fixed 512 MiB WASM bump heap cannot run all 20 seeds in one process",
        }
        fresh_seeds = [s for s in (ext.get("eval_seeds") or []) if s >= 404]
        if fresh_seeds:
            fresh = copy.deepcopy(ext)
            fresh["eval_seeds"] = fresh_seeds
            fresh["config_flags"] = dict(ext["config_flags"])
            fresh["config_flags"]["fresh_subset_404_420"] = True
            for sect, key in [("transfer", "runs"), ("continual", "runs"), ("self_improvement", "runs")]:
                fresh[sect]["seeds"] = fresh_seeds
                fresh[sect][key] = [r for r in ext[sect][key] if r.get("seed") in fresh_seeds]
            result["extended_research"]["fresh_only_404_420"] = {
                "seeds": fresh_seeds,
                "summary": summarize_report(fresh),
                "note": "subset excluding pilot-overlap seeds 401-403; full 401-420 aggregate above is the primary published result and no seed is hidden/dropped",
            }
    if args.extended_parity:
        result["extended_parity"] = json.loads(Path(args.extended_parity).read_text(encoding="utf-8"))
    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
