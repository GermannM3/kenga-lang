#!/usr/bin/env python3
"""Reproducible NN benchmark orchestrator for docs/BENCH.md.

Measures wall time and approximate peak RSS of separate processes:
  - Iris MLP 4->10->3 (online SGD 180 epochs; plus time-to-147/150 for batch refs)
  - int8 qdot batch: 64 rows x 2048 dims x 2000 reps
  - living growth + drift demo (XOR: 1->2 neurons, then labels flip)
  - cold start: bare runtime / imports

Requirements: built bootstrap/bin/kenga-lite(.exe). Optional: numpy, torch, psutil,
gcc/cc (for C baseline). Missing optional competitors are skipped honestly.

Run from repository root:
  python scripts/bench_nn.py
  python scripts/bench_nn.py --reps 5
"""
import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def find_kenga():
    for rel in ("bootstrap/bin/kenga-lite.exe", "bootstrap/bin/kenga-lite"):
        p = os.path.join(ROOT, rel)
        if os.path.isfile(p):
            return p
    return None


def rss_kb(pid, psutil_mod):
    if psutil_mod is not None:
        try:
            return int(psutil_mod.Process(pid).memory_info().rss // 1024)
        except Exception:
            return 0
    if os.name == "nt":
        return 0
    try:
        with open(f"/proc/{pid}/status", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
    except Exception:
        pass
    return 0


def run_measured(cmd, cwd=ROOT, psutil_mod=None, timeout=300):
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace")
    peak = 0
    while True:
        r = rss_kb(p.pid, psutil_mod)
        if r > peak:
            peak = r
        if p.poll() is not None:
            break
        if time.perf_counter() - t0 > timeout:
            p.kill()
            break
        time.sleep(0.005)
    out = p.stdout.read() if p.stdout else ""
    rc = p.wait()
    wall = time.perf_counter() - t0
    return {"rc": rc, "wall": wall, "rss_mb": (peak / 1024.0) if peak else None, "out": out}


def median_run(cmd, reps, psutil_mod, validate=None):
    runs = []
    for _ in range(reps):
        r = run_measured(cmd, psutil_mod=psutil_mod)
        if r["rc"] != 0:
            print(f"FAILED rc={r['rc']} cmd={' '.join(cmd)}\n{r['out']}", file=sys.stderr)
            return None
        if validate is not None:
            msg = validate(r["out"])
            if msg:
                print(f"VALIDATION FAILED ({msg}) cmd={' '.join(cmd)}\n{r['out']}", file=sys.stderr)
                return None
        runs.append(r)
    walls = [x["wall"] for x in runs]
    rsss = [x["rss_mb"] for x in runs if x["rss_mb"] is not None]
    return {
        "wall": statistics.median(walls),
        "rss_mb": statistics.median(rsss) if rsss else None,
        "out": runs[-1]["out"],
        "runs": reps,
    }


def fmt_ms(s):
    return f"{s * 1000:.1f} ms" if s < 1.0 else f"{s:.2f} s"


def fmt_rss(x):
    return "n/a" if x is None else f"{x:.1f} MiB"


def check_contains(sub):
    def _v(out):
        return None if sub in out else f"missing {sub!r}"
    return _v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3, help="process repetitions; median is reported")
    ap.add_argument("--json", default="", help="optional path to write raw JSON")
    args = ap.parse_args()
    reps = max(1, args.reps)
    kenga = find_kenga()
    if not kenga:
        print("build kenga-lite first: bootstrap/build.cmd (Windows) or bash bootstrap/build.sh", file=sys.stderr)
        return 2
    try:
        import psutil
    except Exception:
        psutil = None
    if psutil is None:
        print("note: psutil not installed; RSS is unavailable on Windows (pip install psutil)", file=sys.stderr)

    ref = os.path.join(ROOT, "scripts", "bench_ref.py")
    have_numpy = subprocess.run([sys.executable, "-c", "import numpy"], cwd=ROOT,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    have_torch = subprocess.run([sys.executable, "-c", "import torch"], cwd=ROOT,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    cc = shutil.which("gcc") or shutil.which("cc") or shutil.which("clang")

    tmp = tempfile.mkdtemp(prefix="kenga-bench-")
    try:
        native = {}
        build_notes = {}
        for name, src in (
            ("iris", "examples/ml/bench_iris.kenga"),
            ("qdot", "examples/ml/bench_qdot.kenga"),
            ("qdot_packed", "examples/ml/bench_qdot_packed.kenga"),
            ("living", "examples/ml/living_grow.kenga"),
            ("mem_unpacked", "examples/ml/bench_i8mem_unpacked.kenga"),
            ("mem_packed", "examples/ml/bench_i8mem_packed.kenga"),
        ):
            out_exe = os.path.join(tmp, "bench_" + name)
            t0 = time.perf_counter()
            r = subprocess.run([kenga, "build", "--kv", src, "-o", out_exe], cwd=ROOT,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               encoding="utf-8", errors="replace")
            dt = time.perf_counter() - t0
            exe = out_exe + (".exe" if os.name == "nt" and os.path.exists(out_exe + ".exe") else "")
            if r.returncode != 0 or not os.path.exists(exe):
                print(f"build failed for {src}:\n{r.stdout}", file=sys.stderr)
                return 1
            native[name] = exe
            build_notes[name] = {"build_s": dt, "size_bytes": os.path.getsize(exe)}

        c_exe = None
        if cc:
            c_exe = os.path.join(tmp, "bench_qdot_ref" + (".exe" if os.name == "nt" else ""))
            r = subprocess.run([cc, "-O2", "-std=c99", "scripts/bench_qdot_ref.c", "-o", c_exe],
                               cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            if r.returncode != 0:
                print(f"C baseline build failed:\n{r.stdout}", file=sys.stderr)
                c_exe = None

        rows = []
        def add(section, name, cmd, validate, note=""):
            res = median_run(cmd, reps, psutil, validate)
            if res is None:
                return None
            res.update({"section": section, "name": name, "note": note, "cmd": " ".join(cmd)})
            rows.append(res)
            return res

        # --- Iris MLP ---
        add("iris", "Kenga host (release binary, --lite)", [kenga, "run", "--lite", "examples/ml/bench_iris.kenga"],
            check_contains("acc=147/150"), "online SGD, 180 epochs, f64, KV-free host VM")
        add("iris", "Kenga native (emit-c + gcc)", [native["iris"]],
            check_contains("acc=147/150"), "online SGD, 180 epochs, f64, compiled binary")
        add("iris", "Pure Python (stdlib only)", [sys.executable, ref, "iris_pure"],
            check_contains("acc=147/150"), "same online SGD 180 epochs")
        if have_numpy:
            add("iris", "NumPy (same online SGD)", [sys.executable, ref, "iris_numpy_online"],
                check_contains("acc=147/150"), "same per-sample loop, numpy arrays")
            add("iris", "NumPy (vectorized batch, time-to-target)", [sys.executable, ref, "iris_numpy_batch"],
                check_contains("acc=147/150"), "full-batch lr=0.7 until 147/150 (551 ep)")
        if have_torch:
            add("iris", "PyTorch CPU (vectorized batch, 1 thread)", [sys.executable, ref, "iris_torch_batch"],
                check_contains("acc=147/150"), "full-batch lr=1.0 until 147/150 (551 ep); includes import")

        # --- qdot int8 batch ---
        qcheck = check_contains("checksum=225708800000")
        add("qdot", "Kenga host (release binary, --lite)", [kenga, "run", "--lite", "examples/ml/bench_qdot.kenga"],
            qcheck, "64 rows x 2048 x 2000 reps")
        add("qdot", "Kenga native (emit-c + gcc)", [native["qdot"]],
            qcheck, "same workload, compiled binary")
        qpcheck = check_contains("checksum=225708800000")
        add("qdot", "Kenga host packed (7 int8/word)", [kenga, "run", "--lite", "examples/ml/bench_qdot_packed.kenga"],
            qpcheck, "same workload, packed weights (7x less weight-list RAM)")
        add("qdot", "Kenga native packed (7 int8/word)", [native["qdot_packed"]],
            qpcheck, "same workload, packed kernel unpacks bytes")
        if c_exe:
            add("qdot", "C (-O2, packed int8_t)", [c_exe], qcheck, "same arithmetic, packed bytes, int64 acc")
        if have_numpy:
            add("qdot", "NumPy int32 matvec", [sys.executable, ref, "qdot_numpy"], qcheck, "includes astype/sum per rep")
        if have_torch:
            add("qdot", "PyTorch int32 matvec (1 thread)", [sys.executable, ref, "qdot_torch"], qcheck, "includes import/sum per rep")

        # --- int8 memory: 1.4M values unpacked vs packed 7 bytes/word ---
        add("i8mem", "Kenga native unpacked (1 value per KVal)",
            [native["mem_unpacked"]], check_contains("mode=unpacked items=1400000 list_bytes=22400000"),
            "1.4M weights in plain Kenga list")
        add("i8mem", "Kenga native packed (7 values/word)",
            [native["mem_packed"]], check_contains("mode=packed items=1400000 words=200000 list_bytes=3200000"),
            "same 1.4M values, packed list; weight list bytes 7x smaller")

        # --- living growth + drift ---
        lval = lambda out: (
            None if ("XOR solved: 4/4 hidden=2" in out and
                     "frozen_baseline_after_drift=0/4" in out and
                     "after_drift=4/4" in out) else "living output mismatch"
        )
        add("living", "Kenga host (release binary, --lite)", [kenga, "run", "--lite", "examples/ml/living_grow.kenga"],
            lval, "1->2 neurons on plateau; XOR 4/4; drift recovery online")
        add("living", "Kenga native (emit-c + gcc)", [native["living"]], lval, "same scenario, compiled binary")
        add("living", "Pure Python reference", [sys.executable, ref, "living_pure"],
            check_contains("living ref=pure xor=4/4 hidden=2 epochs=58 frozen=0/4 after_drift=4/4"), "same algorithm")

        # --- cold start ---
        add("cold", "Kenga version", [kenga, "version"], check_contains("kenga"), "one binary, zero install")
        add("cold", "Python -c pass", [sys.executable, "-c", "pass"], None, "bare interpreter")
        if have_numpy:
            add("cold", "Python import numpy", [sys.executable, "-c", "import numpy"], None, "import only")
        if have_torch:
            add("cold", "Python import torch", [sys.executable, "-c", "import torch; torch.set_num_threads(1)"], None, "import only, 1 thread")

        # --- metadata ---
        meta = {
            "date": time.strftime("%Y-%m-%d"),
            "platform": platform.platform(),
            "processor": platform.processor(),
            "python": sys.version.split()[0],
            "kenga": os.path.relpath(kenga, ROOT).replace("\\", "/"),
            "kenga_bin_bytes": os.path.getsize(kenga),
            "kenga_version": subprocess.run([kenga, "version"], cwd=ROOT, stdout=subprocess.PIPE,
                                            text=True).stdout.strip(),
            "numpy": have_numpy,
            "torch": have_torch,
            "c_compiler": cc or "",
            "builds": build_notes,
            "reps": reps,
            "psutil": psutil is not None,
        }
        print("## ENV")
        print(f"- date: {meta['date']}; os: {meta['platform']}; python: {meta['python']}")
        print(f"- kenga: {meta['kenga_version']} ({meta['kenga_bin_bytes']} bytes)")
        print(f"- numpy={have_numpy} torch={have_torch} C={cc or 'none'} reps={reps}")
        for k, v in build_notes.items():
            print(f"- build {k}: {v['build_s']:.2f} s, binary {v['size_bytes']} bytes")

        print("\n## Iris MLP 4->10->3 (f64, Iris 150 rows)")
        print("| Implementation | wall median | peak RSS | result | note |")
        print("|---|---:|---:|---|---|")
        for r in rows:
            if r["section"] != "iris":
                continue
            resline = [ln for ln in r["out"].splitlines() if ln.startswith("iris ")]
            result = resline[-1] if resline else "?"
            print(f"| {r['name']} | {fmt_ms(r['wall'])} | {fmt_rss(r['rss_mb'])} | `{result}` | {r['note']} |")

        print("\n## int8 qdot batch (64 rows x 2048 dims x 2000 reps = 262.1M MACs)")
        print("| Implementation | wall median | peak RSS | checksum | note |")
        print("|---|---:|---:|---|---|")
        for r in rows:
            if r["section"] != "qdot":
                continue
            resline = [ln for ln in r["out"].splitlines() if ln.startswith("qdot")]
            result = resline[-1] if resline else "?"
            print(f"| {r['name']} | {fmt_ms(r['wall'])} | {fmt_rss(r['rss_mb'])} | `{result}` | {r['note']} |")

        print("\n## int8 weight memory (1.4M quantized values, native Kenga)")
        print("| Implementation | wall median | peak RSS | weight list bytes | note |")
        print("|---|---:|---:|---:|---|")
        for r in rows:
            if r["section"] != "i8mem":
                continue
            resline = [ln for ln in r["out"].splitlines() if ln.startswith("i8mem ")]
            result = resline[-1] if resline else "?"
            lb = "?"
            for part in result.split():
                if part.startswith("list_bytes="):
                    lb = part.split("=", 1)[1]
            print(f"| {r['name']} | {fmt_ms(r['wall'])} | {fmt_rss(r['rss_mb'])} | {lb} | {r['note']} |")

        print("\n## Living growth + concept drift (XOR)")
        print("| Implementation | wall median | peak RSS | output |")
        print("|---|---:|---:|---|")
        for r in rows:
            if r["section"] != "living":
                continue
            resline = [ln for ln in r["out"].splitlines() if ln.startswith(("XOR solved:", "living ref=")) or "frozen_baseline_after_drift=" in ln or ln.startswith("after_drift=")]
            result = "; ".join(resline)
            print(f"| {r['name']} | {fmt_ms(r['wall'])} | {fmt_rss(r['rss_mb'])} | `{result}` |")

        print("\n## Cold start / import overhead")
        print("| Command | wall median | peak RSS | note |")
        print("|---|---:|---:|---|")
        for r in rows:
            if r["section"] != "cold":
                continue
            print(f"| {r['name']} | {fmt_ms(r['wall'])} | {fmt_rss(r['rss_mb'])} | {r['note']} |")

        if args.json:
            with open(args.json, "w", encoding="utf-8") as f:
                json.dump({"meta": meta, "rows": rows}, f, ensure_ascii=False, indent=2)
            print(f"\nwrote {args.json}")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
