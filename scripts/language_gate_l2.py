#!/usr/bin/env python3
"""Language Gate L2.0 — Module & Type Contract conformance runner.
Every test x environment records expected/actual/status; unsupported is never pass.
L2 module files are checked by the shared front-end before any backend runs, so
compile errors are canonical across wasm/lite/more/native; valid programs must
produce identical normalized stdout on all four."""
import argparse
import json
import os
import platform
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "scripts" / "language_gate_l2_manifest.json"
DEFAULT_REPORT = ROOT / "docs" / "LANGUAGE_GATE_L2_REPORT.json"
ENVS = ["wasm", "lite", "more", "native"]


def find_exe():
    for p in [ROOT / "bootstrap" / "bin" / "kenga-lite.exe", ROOT / "bootstrap" / "bin" / "kenga-lite"]:
        if p.exists():
            return str(p)
    raise RuntimeError("kenga-lite not found")


def norm(b):
    return b.replace(b"\r\n", b"\n")


def run_cmd(cmd, timeout=60):
    t0 = time.perf_counter()
    try:
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, timeout=timeout)
        return {"exit": int(r.returncode), "stdout": norm(r.stdout).decode("utf-8", errors="replace"),
                "stderr": norm(r.stderr).decode("utf-8", errors="replace"), "timed_out": False,
                "wall_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
    except subprocess.TimeoutExpired:
        return {"exit": -9, "stdout": "", "stderr": "TIMEOUT", "timed_out": True,
                "wall_ms": round((time.perf_counter() - t0) * 1000.0, 3)}


def actual_for(test, env, exe, node, td):
    src = ROOT / test["path"]
    base = Path(td) / (test["id"].replace("/", "_") + "_" + env)
    outcome = test["outcome"]
    if env == "wasm":
        hx = Path(str(base) + ".hex")
        r = run_cmd([exe, "emit-wasm", str(src), "-o", str(hx)], 60)
        r["stage"] = "emit-wasm"
        if outcome == "compile_error" or r["exit"] != 0 or not hx.exists():
            return r
        rr = run_cmd([node, str(ROOT / "scripts" / "wasm-run.mjs"), str(hx)], 30)
        rr["stage"] = "run"
        return rr
    if env == "native":
        outb = Path(str(base) + "_bin")
        r = run_cmd([exe, "build", "--kv", str(src), "-o", str(outb)], 60)
        r["stage"] = "build"
        if outcome == "compile_error" or r["exit"] != 0:
            return r
        exe2 = Path(str(outb) + (".exe" if os.name == "nt" else ""))
        if not exe2.exists():
            return {"exit": 127, "stdout": r["stdout"], "stderr": r["stderr"] + "\nmissing built executable",
                    "timed_out": False, "wall_ms": 0.0, "stage": "build"}
        rr = run_cmd([str(exe2)], 30)
        rr["stage"] = "run"
        return rr
    if env == "lite":
        r = run_cmd([exe, "run", "--lite", str(src)], 30)
    else:
        r = run_cmd([exe, "run", str(src)], 30)
    r["stage"] = "run"
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(DEFAULT_REPORT))
    ap.add_argument("--init-manifest", action="store_true")
    args = ap.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    exe = find_exe()
    node = os.environ.get("NODE", "node")
    td = tempfile.mkdtemp(prefix="kenga_l2_")
    report = {
        "schema_version": 1, "gate": "L2.0", "kind": "kenga_language_gate_l2",
        "environment": {"platform": platform.platform(), "python": platform.python_version(),
                        "node": subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()},
        "method": {"expected_actual_status_per_env": True,
                   "normalize": "CRLF->LF only",
                   "compile_errors": "canonical shared front-end (host preflight) exact exit/stdout/stderr per env",
                   "runs": "identical normalized stdout across all four environments",
                   "unsupported": "never counted as pass; no optional cells in L2.0"},
        "tests": [], "checks": {},
    }
    counts = {"pass": 0, "fail": 0, "unsupported": 0, "skipped": 0}
    required_fail = 0
    required_unsupported = 0
    for test in manifest["tests"]:
        tid = test["id"]
        expected = test.setdefault("expected", {})
        entry = {"id": tid, "category": test["category"], "path": test["path"], "outcome": test["outcome"],
                 "description": test["description"], "envs": {}, "status": "pass"}
        for env in ENVS:
            act = actual_for(test, env, exe, node, td)
            actual = {"exit": act["exit"], "stdout": act["stdout"], "stderr": act["stderr"],
                      "stage": act.get("stage"), "wall_ms": act["wall_ms"], "timed_out": act["timed_out"]}
            if env not in expected:
                if args.init_manifest:
                    expected[env] = {"exit": actual["exit"], "stdout": actual["stdout"], "stderr": actual["stderr"]}
                else:
                    expected[env] = None
            exp = expected.get(env)
            if exp is None:
                status = "fail"
            else:
                match = (actual["exit"] == exp["exit"] and not actual["timed_out"]
                         and actual["stdout"] == exp["stdout"] and actual["stderr"] == exp["stderr"])
                status = "pass" if match else "fail"
            entry["envs"][env] = {"required": True, "expected": exp, "actual": actual,
                                  "status": status, "ok": status == "pass"}
            counts[status] = counts.get(status, 0) + 1
            if status != "pass":
                required_fail += 1
                entry["status"] = "fail"
        report["tests"].append(entry)

    checks = report["checks"]
    parity_run = True
    parity_err = True
    for t in manifest["tests"]:
        exp = t.get("expected", {})
        if any(exp.get(e) is None for e in ENVS):
            parity_run = False
            parity_err = False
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
    checks["all_required_pass"] = required_fail == 0 and required_unsupported == 0
    checks["zero_required_fail"] = required_fail == 0
    checks["zero_required_unsupported"] = required_unsupported == 0
    checks["run_stdout_parity_4env"] = parity_run
    checks["compile_error_canonical_4env"] = parity_err
    checks["overall_ok"] = all(checks.values())
    report["summary"] = {
        "tests": len(report["tests"]),
        "required_env_cells": sum(len(t["envs"]) for t in report["tests"]),
        "status_counts": counts,
        "required_fail": required_fail,
        "required_unsupported": required_unsupported,
        "overall_ok": checks["overall_ok"],
    }
    if args.init_manifest:
        MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"gate": "L2.0", "ok": checks["overall_ok"], "summary": report["summary"],
                      "checks": checks, "report": str(out)}, ensure_ascii=False))
    return 0 if checks["overall_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
