"""Host benchmark for Stage 4 Living Intelligence experiment.

Measures actual host-side wall-clock time and peak RSS for:
  * the frozen full research experiment examples/living_agent.kenga
    on WASM (Node host), native lite and more-VM;
  * isolated fixed-point training and inference probes using the same
    i64 Q=1024 MLP kernels (scripts/living_probe_{train,infer}.kenga).

Timings and RSS are measured here, never estimated inside parity JSON.
Probe counts are chosen per runtime so kernel time dominates startup;
both raw wall time and startup-subtracted kernel time are reported.
Peak RSS is OS reported working set where available (Windows peak_wset)
or sampled VmHWM on Linux; WASM RSS includes the Node host process.
"""
import argparse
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
import hashlib
from pathlib import Path

try:
    import psutil  # optional but gives peak_wset on Windows
except Exception:
    psutil = None

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "bootstrap" / "bin" / ("kenga-lite.exe" if os.name == "nt" else "kenga-lite")
if not EXE.exists():
    alt = ROOT / "bootstrap" / "bin" / "kenga-lite.exe"
    if alt.exists():
        EXE = alt
NODE = shutil.which("node") or "node"

TRAIN_COUNTS = {"wasm": 200000, "lite": 200000, "more": 3000}
INFER_COUNTS = {"wasm": 500000, "lite": 500000, "more": 20000}


def _peak_rss_bytes(proc, fallback_pid):
    peak = 0
    method = "unavailable"
    if psutil is not None:
        try:
            mi = proc.memory_info()
            rss = int(mi.rss)
            peak = max(peak, rss)
            method = "sampled_rss"
            if hasattr(mi, "peak_wset") and mi.peak_wset:
                peak = max(peak, int(mi.peak_wset))
                method = "peak_wset"
        except Exception:
            pass
    if method == "unavailable" and os.path.exists(f"/proc/{fallback_pid}/status"):
        try:
            txt = Path(f"/proc/{fallback_pid}/status").read_text()
            m = re.search(r"VmHWM:\s+(\d+)\s+kB", txt)
            if m:
                peak = max(peak, int(m.group(1)) * 1024)
                method = "vmhwm"
        except Exception:
            pass
    return peak, method


def run_measured(cmd, cwd=ROOT):
    """Run child process, return actual wall ms, peak RSS, stdout/stderr bytes."""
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
                if proc is not None:
                    b, m = _peak_rss_bytes(proc, p.pid)
                    if b > peak:
                        peak = b
                    if m != "unavailable":
                        method = m
                else:
                    b, m = _peak_rss_bytes(None, p.pid)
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


def summary_from_report(report):
    out = {}
    for g in report["groups"]:
        s = g["summary"]
        out[g["mode"]] = {
            "acc_a_before_permille": s["acc_a_before_permille"],
            "retention_a_permille": s["retention_a_permille"],
            "acc_b_permille": s["acc_b_permille"],
            "total_steps": s["total_steps"],
            "mean_steps": s["mean_steps"],
            "mean_params": s["mean_params"],
            "max_params": s["max_params"],
            "max_hidden": s["max_hidden"],
            "adaptations_total": s["adaptations_total"],
            "adaptation_attempts_total": s["adaptation_attempts_total"],
            "mean_model_bytes": s["mean_model_bytes"],
            "mean_snapshot_bytes": s["mean_snapshot_bytes"],
            "max_snapshot_bytes": s["max_snapshot_bytes"],
        }
    return out


def full_cmd(example, runtime, hex_path):
    src = str(ROOT / example)
    if runtime == "wasm":
        return [NODE, str(ROOT / "scripts" / "wasm-run.mjs"), str(hex_path)]
    if runtime == "lite":
        return [str(EXE), "run", "--lite", src]
    return [str(EXE), "run", src]


def probe_source(probe, count):
    path = ROOT / "scripts" / ("living_probe_train.kenga" if probe == "train" else "living_probe_infer.kenga")
    s = path.read_text(encoding="utf-8")
    if probe == "train":
        old = "let count: i64 = 1000;"
    else:
        old = "let count: i64 = 10000;"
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
    ap.add_argument("--wasm-hex", default=None, help="reuse an already emitted full WASM hex (skip ~90s emit)")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--example", default="examples/living_agent.kenga")
    ap.add_argument("--benchmark-name", default="living_agent_host_v1")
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
            "probes": "isolated same-kernel fixed-point training/inference workloads; startup measured with count=0 and subtracted from kernel time",
            "probe_counts": {"train": TRAIN_COUNTS, "infer": INFER_COUNTS},
        },
    }

    with tempfile.TemporaryDirectory() as td:
        # Full experiment
        full_runtimes = {}
        normalized = {}
        canonical = {}
        raw_sizes = {}
        if args.wasm_hex:
            hex_path = Path(args.wasm_hex)
            emit_info = {"reused": str(hex_path), "emit_ms": None}
        else:
            hex_path = Path(td) / "living_full.hex"
            t0 = time.perf_counter()
            er = subprocess.run([str(EXE), "emit-wasm", str(ROOT / args.example), "-o", str(hex_path)],
                                cwd=str(ROOT), capture_output=True)
            emit_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            if er.returncode != 0:
                print("full wasm emit failed: " + (er.stdout + er.stderr).decode(errors="replace")[:300], file=sys.stderr)
                return 1
            emit_info = {"reused": None, "emit_ms": emit_ms}
        result["full_experiment"] = {"wasm_emit": emit_info, "runtimes": {}}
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
                "summary": summary_from_report(rep),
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
            "wasm_equals_lite_raw": raw_sizes["wasm"] == raw_sizes["lite"],
            "lite_equals_more_raw": raw_sizes["lite"] == raw_sizes["more"],
            "canonical_json_equal": canonical["wasm"] == canonical["lite"] == canonical["more"],
        }

        # Probes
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
