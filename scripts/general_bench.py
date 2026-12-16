"""Host benchmark for Stage 5 General Agent experiment.

Measures actual host-side wall-clock time and peak RSS for:
  * the frozen full research experiment examples/general_agent.kenga
    on WASM (Node host), native lite and more-VM (raw/normalized/canonical bytes);
  * isolated fixed-point training and inference probes using the same
    Q=1024 4-input H=4 compact MLP kernels (scripts/general_probe_{train,infer}.kenga).

Timings and RSS are measured here, never estimated inside parity JSON.
Probe counts are per-runtime so kernel time dominates startup; both raw wall
time and startup-subtracted kernel time are reported. Peak RSS is OS reported
working set where available (Windows peak_wset) or sampled VmHWM on Linux;
WASM RSS includes the Node host process. Compilation (emit-wasm) time is
reported separately. GPU/old-Acer hardware validation is separate and not
faked here; energy is reported only if a real counter is available on the
target host (none is fabricated by this benchmark).
"""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import psutil
except Exception:
    psutil = None

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "bootstrap" / "bin" / ("kenga-lite.exe" if os.name == "nt" else "kenga-lite")
if not EXE.exists():
    alt = ROOT / "bootstrap" / "bin" / "kenga-lite.exe"
    if alt.exists():
        EXE = alt
NODE = shutil.which("node") or "node"

TRAIN_COUNTS = {"wasm": 100000, "lite": 100000, "more": 1500}
INFER_COUNTS = {"wasm": 300000, "lite": 300000, "more": 10000}


def _peak_rss_bytes(proc, fallback_pid):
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
    if method == "unavailable" and os.path.exists("/proc/%d/status" % fallback_pid):
        try:
            txt = Path("/proc/%d/status" % fallback_pid).read_text()
            m = re.search(r"VmHWM:\s+(\d+)\s+kB", txt)
            if m:
                peak = max(peak, int(m.group(1)) * 1024)
                method = "vmhwm"
        except Exception:
            pass
    return peak, method


def run_measured(cmd, cwd=ROOT):
    with tempfile.TemporaryDirectory() as td:
        out_path = Path(td) / "out.bin"
        err_path = Path(td) / "err.bin"
        t0 = time.perf_counter()
        with open(out_path, "wb") as fout, open(err_path, "wb") as ferr:
            p = subprocess.Popen(cmd, cwd=str(cwd), stdout=fout, stderr=ferr)
            proc = None
            if psutil is not None:
                try:
                    proc = psutil.Process(p.pid)
                except Exception:
                    proc = None
            peak = 0
            method = "unavailable"
            while True:
                b, m = _peak_rss_bytes(proc, p.pid)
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
        "peak_rss_mib": round(peak / (1024.0 * 1024.0), 3) if peak else None,
        "rss_method": method,
        "stdout": out,
        "stderr": err,
    }


def parse_report(text):
    for line in text.splitlines():
        if line.startswith("report_json="):
            return json.loads(line[len("report_json="):])
    return None


def mean(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return round(sum(vals) / len(vals), 3)


def transfer_summary(report):
    runs = report["transfer"]["runs"]
    methods = ["zero_shot", "fine_tune", "partial_freeze", "cross_domain", "from_scratch"]
    per_method = {}
    verdicts = {"positive_transfer": 0, "neutral_transfer": 0, "negative_transfer": 0}
    relations = {"same_domain": 0, "cross_domain": 0}
    tasks = []
    gaps_ft = []
    gaps_cd = []
    steps = {m: {"hit": 0, "total": 0, "hits_steps": []} for m in methods}
    params = []
    model_bytes = []
    for run in runs:
        for tm in run["tasks"]:
            tasks.append(tm["task"])
            verdicts[tm["fine_tune_verdict"]] = verdicts.get(tm["fine_tune_verdict"], 0) + 1
            relations[tm["primary_relation"]] = relations.get(tm["primary_relation"], 0) + 1
            gaps_ft.append(tm["fine_tune_gap_vs_scratch_permille"])
            gaps_cd.append(tm["cross_domain_gap_vs_scratch_permille"])
            steps["zero_shot"]["total"] += 1
            for m in ["fine_tune", "partial_freeze", "cross_domain", "from_scratch"]:
                rec = tm[m]
                steps[m]["total"] += 1
                if rec["steps_to_target"] >= 0:
                    steps[m]["hit"] += 1
                    steps[m]["hits_steps"].append(rec["steps_to_target"])
                params.append(rec["params"])
                model_bytes.append(rec["model_memory_bytes"])
    for m in methods:
        accs = []
        correct = []
        source_skill = []
        for run in runs:
            for tm in run["tasks"]:
                if m == "zero_shot":
                    accs.append(tm["zero_shot_permille"])
                    correct.append(tm["zero_shot_correct"])
                else:
                    rec = tm[m]
                    accs.append(rec["test_acc_permille"])
                    correct.append(rec["test_correct"])
                    source_skill.append(rec["source_skill_permille"])
        st = steps[m]
        per_method[m] = {
            "mean_acc_permille": mean(accs),
            "min_acc_permille": min(accs) if accs else None,
            "max_acc_permille": max(accs) if accs else None,
            "mean_correct": mean(correct),
            "mean_source_skill_permille": mean(source_skill) if source_skill else None,
            "steps_to_target_hit": st["hit"],
            "steps_to_target_total": st["total"],
            "steps_to_target_hit_rate_permille": (st["hit"] * 1000 // st["total"]) if st["total"] else None,
            "steps_to_target_mean_on_hit": mean(st["hits_steps"]),
        }
    return {
        "tasks_unique": sorted(set(tasks)),
        "runs": len(runs),
        "verdict_counts": verdicts,
        "primary_relation_counts": relations,
        "fine_tune_mean_gap_vs_scratch_permille": mean(gaps_ft),
        "cross_domain_mean_gap_vs_scratch_permille": mean(gaps_cd),
        "methods": per_method,
        "mean_params": mean(params),
        "mean_model_memory_bytes": mean(model_bytes),
        "transfer_gap_interpretation": "positive_transfer only when fine_tune exceeds from_scratch; neutral/negative counted honestly",
    }


def continual_summary(report):
    groups = {}
    phase_names = ["A", "B", "C", "A_prime"]
    for run in report["continual"]["runs"]:
        g = groups.setdefault(run["mode"], {
            "runs": 0, "final_permille": [], "hidden": [], "params": [], "steps": [],
            "max_snapshot_bytes": [], "adapt_accepted": 0, "adapt_attempts": 0,
            "equivalent": 0, "restore_ok": 0, "prophet_episodes": [], "prophet_retrievals": [],
            "phase_corrects": {p: [] for p in phase_names},
        })
        g["runs"] += 1
        g["final_permille"].append(run["final_test_permille"])
        g["hidden"].append(run["hidden_final"])
        g["params"].append(run["params_final"])
        g["steps"].append(run["steps"])
        g["max_snapshot_bytes"].append(run["max_snapshot_bytes"])
        g["adapt_accepted"] += run["adaptations_accepted"]
        g["adapt_attempts"] += run["adaptations_attempts"]
        if run["save_restore"]["equivalent_to_continuous"] == 1:
            g["equivalent"] += 1
        if run["save_restore"]["restored_every_phase"] == 1:
            g["restore_ok"] += 1
        g["prophet_episodes"].append(run["prophet"]["episodes"])
        g["prophet_retrievals"].append(run["prophet"]["retrievals"])
        for i, p in enumerate(phase_names):
            g["phase_corrects"][p].append(run["final_test_corrects"][i])
    out = {}
    for mode, g in groups.items():
        out[mode] = {
            "runs": g["runs"],
            "mean_final_permille": mean(g["final_permille"]),
            "mean_final_corrects_by_phase": {p: mean(g["phase_corrects"][p]) for p in phase_names},
            "mean_hidden_final": mean(g["hidden"]),
            "mean_params_final": mean(g["params"]),
            "mean_steps": mean(g["steps"]),
            "mean_max_snapshot_bytes": mean(g["max_snapshot_bytes"]),
            "adaptations_accepted_total": g["adapt_accepted"],
            "adaptations_attempts_total": g["adapt_attempts"],
            "save_restore_equivalent_runs": g["equivalent"],
            "restored_every_phase_runs": g["restore_ok"],
            "mean_prophet_episodes": mean(g["prophet_episodes"]),
            "mean_prophet_retrievals": mean(g["prophet_retrievals"]),
        }
    return out


def self_summary(report):
    groups = {}
    phase_names = ["A", "B", "C", "A_prime"]
    for run in report["self_improvement"]["runs"]:
        g = groups.setdefault(run["policy"], {
            "runs": 0, "retention": [], "hidden": [], "params": [], "steps": [], "snapshot": [],
            "accepted": 0, "rolled": 0, "refused": 0, "value_rej": 0,
            "actions": {"use_memory": 0, "fine_tune": 0, "grow": 0, "refuse": 0},
            "accepted_by_phase": {p: 0 for p in phase_names},
            "rolled_by_phase": {p: 0 for p in phase_names},
            "actual_gain_sum": 0,
            "negative_actual_gain": 0,
            "retention_drop_events": 0,
            "phase_corrects": {p: [] for p in phase_names},
        })
        g["runs"] += 1
        g["retention"].append(run["final_retention_permille"])
        g["hidden"].append(run["hidden_final"])
        g["params"].append(run["params_final"])
        g["steps"].append(run["steps"])
        g["snapshot"].append(run["max_snapshot_bytes"])
        g["accepted"] += run["accepted_total"]
        g["rolled"] += run["rolled_back_total"]
        g["refused"] += run["refused_total"]
        g["value_rej"] += run["value_gate_rejections"]
        for p, c in zip(phase_names, run["final_test_corrects"]):
            g["phase_corrects"][p].append(c)
        for d in run["decisions"]:
            g["actions"][d["action"]] = g["actions"].get(d["action"], 0) + 1
            if d["accepted"] == 1:
                g["accepted_by_phase"][d["phase"]] += 1
            if d["rolled_back"] == 1:
                g["rolled_by_phase"][d["phase"]] += 1
            g["actual_gain_sum"] += d["actual_gain_permille"]
            if d["actual_gain_permille"] < 0:
                g["negative_actual_gain"] += 1
            if d["retention_delta_permille"] < 0:
                g["retention_drop_events"] += 1
    out = {}
    for pol, g in groups.items():
        out[pol] = {
            "runs": g["runs"],
            "mean_final_retention_permille": mean(g["retention"]),
            "mean_final_corrects_by_phase": {p: mean(g["phase_corrects"][p]) for p in phase_names},
            "mean_hidden_final": mean(g["hidden"]),
            "mean_params_final": mean(g["params"]),
            "mean_steps": mean(g["steps"]),
            "mean_max_snapshot_bytes": mean(g["snapshot"]),
            "accepted_total": g["accepted"],
            "rolled_back_total": g["rolled"],
            "refused_total": g["refused"],
            "value_gate_rejections": g["value_rej"],
            "action_decisions": g["actions"],
            "actual_gain_permille_sum": g["actual_gain_sum"],
            "negative_actual_gain_decisions": g["negative_actual_gain"],
            "retention_drop_events": g["retention_drop_events"],
        }
    return out


def report_metrics(report):
    return {
        "transfer": transfer_summary(report),
        "continual_controls": continual_summary(report),
        "self_improvement_policies": self_summary(report),
        "prophet_portable_validation": report.get("prophet_portable_validation"),
        "hardware_validation_status": report.get("hardware_validation"),
    }


def full_cmd(example, runtime, hex_path):
    src = str(ROOT / example)
    if runtime == "wasm":
        return [NODE, str(ROOT / "scripts" / "wasm-run.mjs"), str(hex_path)]
    if runtime == "lite":
        return [str(EXE), "run", "--lite", src]
    return [str(EXE), "run", src]


def probe_source(probe, count):
    path = ROOT / "scripts" / ("general_probe_train.kenga" if probe == "train" else "general_probe_infer.kenga")
    s = path.read_text(encoding="utf-8")
    old = "let count: i64 = 1000;" if probe == "train" else "let count: i64 = 10000;"
    if old not in s:
        raise RuntimeError("probe count literal not found in " + str(path))
    return s.replace(old, "let count: i64 = %d;" % count, 1)


def run_probe(probe, runtime, count, tmpdir):
    src = probe_source(probe, count)
    tag = "%s_%s_%d" % (probe, runtime, count)
    ksrc = Path(tmpdir) / (tag + ".kenga")
    ksrc.write_text(src, encoding="utf-8", newline="\n")
    if runtime == "wasm":
        hexp = Path(tmpdir) / (tag + ".hex")
        er = subprocess.run([str(EXE), "emit-wasm", str(ksrc), "-o", str(hexp)], cwd=str(ROOT), capture_output=True)
        if er.returncode != 0:
            raise RuntimeError("probe wasm emit failed: " + (er.stdout + er.stderr).decode(errors="replace")[:300])
        cmd = [NODE, str(ROOT / "scripts" / "wasm-run.mjs"), str(hexp)]
    elif runtime == "lite":
        cmd = [str(EXE), "run", "--lite", str(ksrc)]
    else:
        cmd = [str(EXE), "run", str(ksrc)]
    return run_measured(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wasm-hex", default=None, help="reuse an already emitted full WASM hex (skip emit)")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--example", default="examples/general_agent.kenga")
    ap.add_argument("--benchmark-name", default="general_agent_stage5_host")
    args = ap.parse_args()
    if not EXE.exists():
        print("build kenga-lite first: bootstrap/build.*", file=sys.stderr)
        return 1
    if not shutil.which("node"):
        print("node required for WASM host", file=sys.stderr)
        return 1
    result = {
        "schema_version": 1,
        "benchmark": args.benchmark_name,
        "example": args.example,
        "machine": {
            "platform": platform.platform(),
            "system": platform.system(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
            "ram_gib": round(psutil.virtual_memory().total / (1024 ** 3), 2) if psutil else None,
            "python": platform.python_version(),
        },
        "method": {
            "timing": "perf_counter around real child process wall-clock",
            "rss": "OS peak working set (Windows peak_wset) or VmHWM/RSS sampling; WASM includes Node process",
            "probes": "isolated same-kernel 4-input Q=1024 H=4 fixed-point training/inference workloads; startup measured with count=0 and subtracted from kernel time",
            "compilation_time": "emit-wasm measured separately in full_experiment.wasm_emit.emit_ms",
            "energy": "not measured in this run; only real target-host counters may be reported separately",
            "probe_counts": {"train": TRAIN_COUNTS, "infer": INFER_COUNTS},
        },
    }
    with tempfile.TemporaryDirectory() as td:
        full_runtimes = {}
        normalized = {}
        canonical = {}
        raw_sizes = {}
        if args.wasm_hex:
            hex_path = Path(args.wasm_hex)
            emit_info = {"reused": str(hex_path), "emit_ms": None}
        else:
            hex_path = Path(td) / "general_full.hex"
            t0 = time.perf_counter()
            er = subprocess.run([str(EXE), "emit-wasm", str(ROOT / args.example), "-o", str(hex_path)],
                                cwd=str(ROOT), capture_output=True)
            emit_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            if er.returncode != 0:
                print("full wasm emit failed: " + (er.stdout + er.stderr).decode(errors="replace")[:300], file=sys.stderr)
                return 1
            emit_info = {"reused": None, "emit_ms": emit_ms}
        result["full_experiment"] = {"wasm_emit": emit_info, "runtimes": {}}
        report_for_summary = None
        for rt in ["wasm", "lite", "more"]:
            r = run_measured(full_cmd(args.example, rt, hex_path))
            if r["exit"] != 0:
                print(rt + " full run failed: " + r["stderr"].decode(errors="replace")[:300], file=sys.stderr)
                return 1
            txt = r["stdout"].decode("utf-8", errors="replace")
            rep = parse_report(txt)
            if rep is None:
                print(rt + " report_json missing", file=sys.stderr)
                return 1
            if report_for_summary is None:
                report_for_summary = rep
            norm = r["stdout"].replace(b"\r\n", b"\n")
            normalized[rt] = norm
            raw_sizes[rt] = len(r["stdout"])
            canon = json.dumps(rep, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            canonical[rt] = canon
            full_runtimes[rt] = {
                "wall_ms": r["wall_ms"],
                "peak_rss_mib": r["peak_rss_mib"],
                "rss_method": r["rss_method"],
                "raw_output_bytes": len(r["stdout"]),
                "normalized_output_bytes": len(norm),
                "canonical_json_bytes": len(canon),
                "canonical_json_sha256": hashlib.sha256(canon).hexdigest(),
                "report_bytes": len(txt),
            }
        result["full_experiment"]["runtimes"] = full_runtimes
        result["full_experiment"]["triple_parity"] = {
            "normalization": "CRLF->LF only; canonical JSON = sorted keys, compact separators, UTF-8",
            "raw_output_bytes": raw_sizes,
            "normalized_output_bytes": {k: len(v) for k, v in normalized.items()},
            "canonical_json_bytes": {k: len(v) for k, v in canonical.items()},
            "all_raw_bytes_equal": len(set(raw_sizes.values())) == 1,
            "all_normalized_bytes_equal": len({len(v) for v in normalized.values()}) == 1,
            "wasm_equals_lite_normalized": normalized["wasm"] == normalized["lite"],
            "lite_equals_more_normalized": normalized["lite"] == normalized["more"],
            "canonical_json_equal": canonical["wasm"] == canonical["lite"] == canonical["more"],
        }
        if report_for_summary is not None:
            result["metrics_from_report"] = report_metrics(report_for_summary)
        result["probes"] = {}
        cache = {}
        for probe, counts in [("train", TRAIN_COUNTS), ("infer", INFER_COUNTS)]:
            pres = {}
            for rt in ["wasm", "lite", "more"]:
                n = counts[rt]
                r = run_probe(probe, rt, n, td)
                if r["exit"] != 0:
                    print("probe failed", probe, rt, n, r["stderr"].decode(errors="replace")[:200], file=sys.stderr)
                    return 1
                key = (probe, rt, 0)
                if key not in cache:
                    cache[key] = run_probe(probe, rt, 0, td)
                start_ms = cache[key]["wall_ms"]
                wall_ms = r["wall_ms"]
                kernel_ms = max(0.0, wall_ms - start_ms)
                pres[rt] = {
                    "count": n,
                    "wall_ms": wall_ms,
                    "startup_ms": start_ms,
                    "kernel_ms": round(kernel_ms, 3),
                    "ns_per_op": round(kernel_ms * 1e6 / n, 2) if n > 0 else None,
                    "peak_rss_mib": r["peak_rss_mib"],
                    "rss_method": r["rss_method"],
                    "output": r["stdout"].decode("utf-8", errors="replace").strip(),
                }
            result["probes"][probe] = pres
    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
