#!/usr/bin/env python3
"""Language Gate L2.1 — Runtime Stress conformance runner.
Runs 32 scenarios across wasm/lite/more/native with hard wall/RSS/input limits.
Generated deterministic large module graphs live in a temp directory; committed
tests/fixtures stay in tests/conformance_l2_1. Every test x env records exact
expected/actual, measured wall/RSS, budget status and pass/fail."""
import argparse
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "scripts" / "language_gate_l2_1_manifest.json"
DEFAULT_REPORT = ROOT / "docs" / "LANGUAGE_GATE_L2_1_REPORT.json"
ENVS = ["wasm", "lite", "more", "native"]


def find_exe():
    for p in [ROOT / "bootstrap" / "bin" / "kenga-lite.exe", ROOT / "bootstrap" / "bin" / "kenga-lite"]:
        if p.exists():
            return str(p)
    raise RuntimeError("kenga-lite not found")


def norm(b):
    return b.replace(b"\r\n", b"\n")


def _rss_from_proc(pid):
    try:
        txt = Path("/proc/%d/status" % pid).read_text()
        for line in txt.splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) * 1024, "vmhwm"
    except Exception:
        pass
    return 0, "unavailable"


def run_measured(cmd, timeout_s):
    """Run command; return exit/wall/RSS/stdout/stderr. POSIX uses wait4 for exact maxrss."""
    out_f = tempfile.TemporaryFile()
    err_f = tempfile.TemporaryFile()
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, cwd=str(ROOT), stdout=out_f, stderr=err_f, env=env)
    timed_out = False
    peak = 0
    method = "unavailable"
    if os.name == "posix":
        holder = {}

        def reap():
            try:
                _, status, ru = os.wait4(p.pid, 0)
                holder["status"] = status
                holder["ru"] = ru
            except Exception as e:
                holder["error"] = str(e)

        th = threading.Thread(target=reap)
        th.start()
        th.join(timeout_s)
        if th.is_alive():
            timed_out = True
            try:
                p.kill()
            except Exception:
                pass
            th.join(5)
        wall = time.perf_counter() - t0
        if "status" in holder:
            code = os.waitstatus_to_exitcode(holder["status"])
            p.returncode = code
            ru = holder.get("ru")
            if ru is not None:
                peak = int(ru.ru_maxrss) * (1024 if sys.platform.startswith("linux") else 1)
                method = "wait4_maxrss"
        else:
            p.wait()
            code = p.returncode if p.returncode is not None else -1
    else:
        try:
            import psutil
        except Exception:
            psutil = None
        proc = None
        if psutil is not None:
            try:
                proc = psutil.Process(p.pid)
            except Exception:
                proc = None
        while True:
            if proc is not None:
                try:
                    mi = proc.memory_info()
                    b = int(getattr(mi, "peak_wset", 0) or getattr(mi, "rss", 0) or 0)
                    if b > peak:
                        peak = b
                        method = "peak_wset" if hasattr(mi, "peak_wset") else "sampled_rss"
                except Exception:
                    pass
            if p.poll() is not None:
                break
            if time.perf_counter() - t0 > timeout_s:
                timed_out = True
                try:
                    p.kill()
                except Exception:
                    pass
                p.wait()
                break
            time.sleep(0.001)
        p.wait()
        wall = time.perf_counter() - t0
        code = p.returncode if p.returncode is not None else -1
    out_f.seek(0)
    err_f.seek(0)
    out = out_f.read()
    err = err_f.read()
    out_f.close()
    err_f.close()
    return {
        "exit": int(code),
        "timed_out": bool(timed_out),
        "wall_ms": round(wall * 1000.0, 3),
        "peak_rss_mib": round(peak / (1024.0 * 1024.0), 3) if peak else None,
        "rss_method": method,
        "stdout_raw": out,
        "stderr_raw": err,
    }


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def generate_case(base, gen):
    kind = gen["kind"]
    n = int(gen.get("modules", 0))
    root = base / "root.kenga"
    if kind == "chain":
        for i in range(n):
            p = base / ("m_%d.kenga" % i)
            if i == n - 1:
                if gen.get("missing"):
                    txt = ('module m_%d;\nimport "./missing.kenga" as next;\n'
                           'export fn step_%d(x: i64) -> i64 { return x + 1; }\n' % (i, i))
                else:
                    txt = ('module m_%d;\nexport fn step_%d(x: i64) -> i64 { return x + 1; }\n' % (i, i))
            else:
                txt = ('module m_%d;\nimport "./m_%d.kenga" as next;\n'
                       'export fn step_%d(x: i64) -> i64 { return next::step_%d(x + 1); }\n'
                       % (i, i + 1, i, i + 1))
            write_text(p, txt)
        write_text(root, 'module app;\nimport "./m_0.kenga" as m;\n'
                         'fn main() -> i64 { println(m::step_0(0)); return 0; }\n')
    elif kind == "cycle":
        for i in range(n):
            j = (i + 1) % n
            txt = ('module c_%d;\nimport "./c_%d.kenga" as next;\n'
                   'export fn f_%d(x: i64) -> i64 { return next::f_%d(x + 1); }\n' % (i, j, i, j))
            write_text(base / ("c_%d.kenga" % i), txt)
        write_text(root, 'module app;\nimport "./c_0.kenga" as c;\n'
                         'fn main() -> i64 { println(c::f_0(0)); return 0; }\n')
    elif kind == "wide":
        lines = ['module app;']
        calls = []
        for i in range(n):
            write_text(base / ("w_%d.kenga" % i),
                       'module w_%d;\nexport fn val_%d() -> i64 { return %d; }\n' % (i, i, i + 1))
            lines.append('import "./w_%d.kenga" as a_%d;' % (i, i))
            calls.append('a_%d::val_%d()' % (i, i))
        lines.append('fn main() -> i64 {')
        lines.append('    let total: i64 = 0;')
        for c in calls:
            lines.append('    total = total + %s;' % c)
        lines.append('    println(total);')
        lines.append('    return 0;')
        lines.append('}')
        write_text(root, '\n'.join(lines) + '\n')
    elif kind == "diamond":
        for i in range(n):
            p = base / ("d_%d.kenga" % i)
            if i + 2 < n:
                txt = ('module d_%d;\nimport "./d_%d.kenga" as c0;\nimport "./d_%d.kenga" as c1;\n'
                       'export fn base_%d() -> i64 { return %d; }\n'
                       'export fn edge_%d() -> i64 { return base_%d() + c0::base_%d() + c1::base_%d(); }\n'
                       % (i, i + 1, i + 2, i, i + 1, i, i, i + 1, i + 2))
            else:
                txt = ('module d_%d;\nexport fn base_%d() -> i64 { return %d; }\n'
                       'export fn edge_%d() -> i64 { return base_%d(); }\n' % (i, i, i + 1, i, i))
            write_text(p, txt)
        mid = n // 2 - 1
        last_edge = n - 3
        write_text(root, 'module app;\nimport "./d_0.kenga" as d0;\n'
                         'import "./d_%d.kenga" as dmid;\nimport "./d_%d.kenga" as dlast;\n'
                         'fn main() -> i64 {\n'
                         '    let total: i64 = d0::edge_0() + dmid::edge_%d() + dlast::edge_%d();\n'
                         '    println(total);\n    return 0;\n}\n' % (mid, last_edge, mid, last_edge))
    elif kind == "repeated":
        write_text(base / "shared.kenga",
                   'module shared;\nexport fn bump(x: i64) -> i64 { return x + 1; }\n')
        lines = ['module app;']
        calls = []
        for i in range(n):
            spec = "./shared.kenga" if i % 2 == 0 else "././shared.kenga"
            lines.append('import "%s" as s_%d;' % (spec, i))
            calls.append('s_%d::bump(0)' % i)
        lines.append('fn main() -> i64 {')
        lines.append('    let total: i64 = 0;')
        for c in calls:
            lines.append('    total = total + %s;' % c)
        lines.append('    println(total);')
        lines.append('    return 0;')
        lines.append('}')
        write_text(root, '\n'.join(lines) + '\n')
    else:
        raise RuntimeError("unknown generator kind: %s" % kind)
    return root


def scan_inputs(root):
    seen = set()
    stack = [root.resolve()]
    total = 0
    while stack:
        p = stack.pop()
        if p in seen:
            continue
        if not p.exists():
            continue
        seen.add(p)
        try:
            data = p.read_bytes().replace(b"\r\n", b"\n")
            text = data.decode("utf-8")
        except Exception:
            continue
        total += len(data)
        for line in text.splitlines():
            t = line.strip()
            if not t.startswith("import "):
                continue
            for spec in re.findall(r'"([^"]+)"', t):
                if spec.endswith(".kenga"):
                    q = (p.parent / spec).resolve()
                    if q not in seen:
                        stack.append(q)
    return {"files": len(seen), "modules": max(0, len(seen) - 1), "source_bytes": total}


def actual_for(test, env, root, exe, node, td, limits):
    base = Path(td) / (test["id"].replace("/", "_") + "_" + env)
    outcome = test["outcome"]
    run_timeout = limits[env]["wall_ms"] / 1000.0
    emit_timeout = limits["emit_timeout_ms"] / 1000.0
    build_timeout = limits["build_timeout_ms"] / 1000.0
    if env == "wasm":
        hx = Path(str(base) + ".hex")
        em = run_measured([exe, "emit-wasm", str(root), "-o", str(hx)], emit_timeout)
        stage = "emit-wasm"
        if outcome == "compile_error" or em["exit"] != 0 or em["timed_out"] or not hx.exists():
            out = {"exit": em["exit"], "stdout": norm(em["stdout_raw"]).decode("utf-8", errors="replace"),
                   "stderr": norm(em["stderr_raw"]).decode("utf-8", errors="replace"),
                   "stage": stage, "timed_out": em["timed_out"], "wall_ms": em["wall_ms"],
                   "peak_rss_mib": em["peak_rss_mib"], "rss_method": em["rss_method"]}
            return out, em
        rr = run_measured([node, str(ROOT / "scripts" / "wasm-run.mjs"), str(hx)], run_timeout)
        out = {"exit": rr["exit"], "stdout": norm(rr["stdout_raw"]).decode("utf-8", errors="replace"),
               "stderr": norm(rr["stderr_raw"]).decode("utf-8", errors="replace"),
               "stage": "run", "timed_out": rr["timed_out"], "wall_ms": rr["wall_ms"],
               "peak_rss_mib": rr["peak_rss_mib"], "rss_method": rr["rss_method"],
               "emit_wall_ms": em["wall_ms"]}
        return out, rr
    if env == "native":
        outb = Path(str(base) + "_bin")
        bm = run_measured([exe, "build", "--kv", str(root), "-o", str(outb)], build_timeout)
        if outcome == "compile_error" or bm["exit"] != 0 or bm["timed_out"]:
            out = {"exit": bm["exit"], "stdout": norm(bm["stdout_raw"]).decode("utf-8", errors="replace"),
                   "stderr": norm(bm["stderr_raw"]).decode("utf-8", errors="replace"),
                   "stage": "build", "timed_out": bm["timed_out"], "wall_ms": bm["wall_ms"],
                   "peak_rss_mib": bm["peak_rss_mib"], "rss_method": bm["rss_method"]}
            return out, bm
        exe2 = Path(str(outb) + (".exe" if os.name == "nt" else ""))
        if not exe2.exists():
            out = {"exit": 127, "stdout": norm(bm["stdout_raw"]).decode("utf-8", errors="replace"),
                   "stderr": norm(bm["stderr_raw"]).decode("utf-8", errors="replace") + "\nmissing built executable",
                   "stage": "build", "timed_out": False, "wall_ms": bm["wall_ms"],
                   "peak_rss_mib": bm["peak_rss_mib"], "rss_method": bm["rss_method"]}
            return out, bm
        rr = run_measured([str(exe2)], run_timeout)
        out = {"exit": rr["exit"], "stdout": norm(rr["stdout_raw"]).decode("utf-8", errors="replace"),
               "stderr": norm(rr["stderr_raw"]).decode("utf-8", errors="replace"),
               "stage": "run", "timed_out": rr["timed_out"], "wall_ms": rr["wall_ms"],
               "peak_rss_mib": rr["peak_rss_mib"], "rss_method": rr["rss_method"],
               "build_wall_ms": bm["wall_ms"]}
        return out, rr
    if env == "lite":
        cmd = [exe, "run", "--lite", str(root)]
    else:
        cmd = [exe, "run", str(root)]
    rr = run_measured(cmd, run_timeout)
    out = {"exit": rr["exit"], "stdout": norm(rr["stdout_raw"]).decode("utf-8", errors="replace"),
           "stderr": norm(rr["stderr_raw"]).decode("utf-8", errors="replace"),
           "stage": "run", "timed_out": rr["timed_out"], "wall_ms": rr["wall_ms"],
           "peak_rss_mib": rr["peak_rss_mib"], "rss_method": rr["rss_method"]}
    return out, rr


def budget_check(test, env, act, limits):
    if act["timed_out"]:
        return False
    stage = act["stage"]
    outcome = test["outcome"]
    if stage == "emit-wasm":
        return act["wall_ms"] <= limits["emit_timeout_ms"]
    if stage == "build":
        return act["wall_ms"] <= limits["build_timeout_ms"]
    if stage == "run":
        if act["wall_ms"] > limits[env]["wall_ms"]:
            return False
        if act["peak_rss_mib"] is not None and act["peak_rss_mib"] > limits[env]["peak_rss_mib"]:
            return False
        if act.get("emit_wall_ms") is not None and act["emit_wall_ms"] > limits["emit_timeout_ms"]:
            return False
        if act.get("build_wall_ms") is not None and act["build_wall_ms"] > limits["build_timeout_ms"]:
            return False
        return True
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(DEFAULT_REPORT))
    ap.add_argument("--init-manifest", action="store_true")
    args = ap.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    limits = manifest["limits"]
    exe = find_exe()
    node = os.environ.get("NODE", "node")
    td = tempfile.mkdtemp(prefix="kenga_l2_1_")
    report = {
        "schema_version": 1, "gate": "L2.1", "kind": "kenga_language_gate_l2_1_runtime_stress",
        "environment": {"platform": platform.platform(), "python": platform.python_version(),
                        "node": subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()},
        "method": {"expected_actual_status_per_env": True,
                   "normalize": "CRLF->LF only",
                   "limits": "per-env wall_ms/peak_rss_mib + emit/build timeouts + source input limits",
                   "compile_errors": "canonical L2-MOD/L2-TYPE errors exact across 4 envs",
                   "runs": "identical normalized stdout across all 4 envs; runtime errors exact per env",
                   "unsupported": "never counted as pass; no optional cells in L2.1"},
        "limits": limits, "tests": [], "checks": {},
    }
    counts = {"pass": 0, "fail": 0, "unsupported": 0, "skipped": 0}
    required_fail = 0
    input_fail = 0
    budget_fail = 0
    for test in manifest["tests"]:
        tid = test["id"]
        expected = test.setdefault("expected", {})
        if "generator" in test:
            root = generate_case(Path(td) / "generated" / tid.replace("/", "_"), test["generator"])
        else:
            root = ROOT / test["path"]
        input_meta = scan_inputs(root)
        expected_input = test.setdefault("input", {})
        if args.init_manifest and not expected_input:
            expected_input.update(input_meta)
        input_ok = (expected_input == input_meta and
                    input_meta["files"] <= limits["max_source_files_per_test"] and
                    input_meta["modules"] <= limits["max_generated_modules"] and
                    input_meta["source_bytes"] <= limits["max_source_bytes_per_test"])
        if not input_ok:
            input_fail += 1
        entry = {"id": tid, "category": test["category"], "outcome": test["outcome"],
                 "description": test["description"], "workload": test.get("workload"),
                 "input_expected": expected_input, "input_actual": input_meta, "input_ok": input_ok,
                 "envs": {}, "status": "pass"}
        if "path" in test:
            entry["path"] = test["path"]
        if "generator" in test:
            entry["generator"] = test["generator"]
        if not input_ok:
            entry["status"] = "fail"
        for env in ENVS:
            act, raw = actual_for(test, env, root, exe, node, td, limits)
            if env not in expected:
                if args.init_manifest:
                    expected[env] = {"exit": act["exit"], "stdout": act["stdout"], "stderr": act["stderr"]}
                else:
                    expected[env] = None
            exp = expected.get(env)
            b_ok = budget_check(test, env, act, limits)
            if not b_ok:
                budget_fail += 1
            if exp is None:
                status = "fail"
            else:
                match = (act["exit"] == exp["exit"] and not act["timed_out"]
                         and act["stdout"] == exp["stdout"] and act["stderr"] == exp["stderr"])
                status = "pass" if (match and b_ok) else "fail"
            entry["envs"][env] = {"required": True, "expected": exp, "actual": act,
                                  "status": status, "ok": status == "pass", "budget_ok": b_ok,
                                  "measurement": {
                                      "wall_ms": raw["wall_ms"],
                                      "peak_rss_mib": raw["peak_rss_mib"],
                                      "rss_method": raw["rss_method"],
                                      "timed_out": raw["timed_out"],
                                  }}
            counts[status] = counts.get(status, 0) + 1
            if status != "pass":
                required_fail += 1
                entry["status"] = "fail"
        report["tests"].append(entry)

    checks = report["checks"]
    parity_run = True
    parity_err = True
    controlled_rt = True
    for t in manifest["tests"]:
        exp = t.get("expected", {})
        if any(exp.get(e) is None for e in ENVS):
            parity_run = parity_err = controlled_rt = False
            continue
        if t["outcome"] == "run":
            outs = [exp[e]["stdout"] for e in ENVS]
            if len(set(outs)) != 1:
                parity_run = False
            if any(exp[e]["exit"] != 0 or exp[e]["stderr"] != "" for e in ENVS):
                parity_run = False
        elif t["outcome"] == "compile_error":
            errs = [(exp[e]["exit"], exp[e]["stdout"], exp[e]["stderr"]) for e in ENVS]
            if len(set(errs)) != 1:
                parity_err = False
            if any(x[0] == 0 or x[1] != "" or not x[2].startswith("kenga: compile error[L2-") for x in errs):
                parity_err = False
        elif t["outcome"] == "runtime_error":
            if any(exp[e]["exit"] == 0 or exp[e]["stderr"] == "" for e in ENVS):
                controlled_rt = False
    checks["all_required_pass"] = required_fail == 0
    checks["zero_required_fail"] = required_fail == 0
    checks["zero_required_unsupported"] = counts["unsupported"] == 0
    checks["zero_skipped"] = counts["skipped"] == 0
    checks["input_limits_ok"] = input_fail == 0
    checks["time_and_rss_limits_ok"] = budget_fail == 0
    checks["run_stdout_parity_4env"] = parity_run
    checks["compile_error_canonical_4env"] = parity_err
    checks["runtime_error_controlled_4env"] = controlled_rt
    checks["overall_ok"] = all(checks.values())
    report["summary"] = {
        "tests": len(report["tests"]),
        "required_env_cells": sum(len(t["envs"]) for t in report["tests"]),
        "status_counts": counts,
        "required_fail": required_fail,
        "required_unsupported": counts["unsupported"],
        "input_fail": input_fail,
        "budget_fail": budget_fail,
        "overall_ok": checks["overall_ok"],
    }
    if args.init_manifest:
        MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"gate": "L2.1", "ok": checks["overall_ok"], "summary": report["summary"],
                      "checks": checks, "report": str(out)}, ensure_ascii=False))
    return 0 if checks["overall_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
