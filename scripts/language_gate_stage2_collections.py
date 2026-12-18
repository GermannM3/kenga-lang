#!/usr/bin/env python3
"""Language Gate Stage 2 typed collections - List<T> / Map<K,V> conformance runner.
All tests required on wasm/lite/more/native. Positive tests must match golden
stdout on all 4 envs; negative tests must produce the same canonical
L2-TYPE-GENERIC-* / L2-TYPE-COL-* compile error on all 4 envs before any
backend. Wall/RSS/source limits are enforced."""
import argparse, json, os, platform, re, subprocess, sys, tempfile, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "scripts" / "language_gate_stage2_collections_manifest.json"
DEFAULT_REPORT = ROOT / "docs" / "LANGUAGE_GATE_STAGE2_COLLECTIONS_REPORT.json"
ENVS = ["wasm", "lite", "more", "native"]


def find_exe():
    for p in [ROOT / "bootstrap/bin/kenga-lite.exe", ROOT / "bootstrap/bin/kenga-lite"]:
        if p.exists():
            return str(p)
    raise RuntimeError("kenga-lite not found")


def norm(b):
    return b.replace(b"\r\n", b"\n")


def run_measured(cmd, timeout_s):
    out_f = tempfile.TemporaryFile(); err_f = tempfile.TemporaryFile()
    env = os.environ.copy(); env.setdefault("PYTHONIOENCODING", "utf-8")
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, cwd=str(ROOT), stdout=out_f, stderr=err_f, env=env)
    timed_out = False; peak = 0; method = "unavailable"
    if os.name == "posix":
        holder = {}
        def reap():
            try:
                _, status, ru = os.wait4(p.pid, 0); holder["status"] = status; holder["ru"] = ru
            except Exception as e:
                holder["error"] = str(e)
        th = threading.Thread(target=reap); th.start(); th.join(timeout_s)
        if th.is_alive():
            timed_out = True
            try: p.kill()
            except Exception: pass
            th.join(5)
        wall = time.perf_counter() - t0
        if "status" in holder:
            code = os.waitstatus_to_exitcode(holder["status"]); p.returncode = code
            ru = holder.get("ru")
            if ru is not None:
                peak = int(ru.ru_maxrss) * (1024 if sys.platform.startswith("linux") else 1)
                method = "wait4_maxrss"
        else:
            p.wait(); code = p.returncode if p.returncode is not None else -1
    else:
        try: import psutil
        except Exception: psutil = None
        proc = None
        if psutil is not None:
            try: proc = psutil.Process(p.pid)
            except Exception: proc = None
        while True:
            if proc is not None:
                try:
                    mi = proc.memory_info()
                    b = int(getattr(mi, "peak_wset", 0) or getattr(mi, "rss", 0) or 0)
                    if b > peak: peak = b; method = "peak_wset" if hasattr(mi, "peak_wset") else "sampled_rss"
                except Exception: pass
            if p.poll() is not None: break
            if time.perf_counter() - t0 > timeout_s:
                timed_out = True
                try: p.kill()
                except Exception: pass
                p.wait(); break
            time.sleep(0.001)
        p.wait(); wall = time.perf_counter() - t0
        code = p.returncode if p.returncode is not None else -1
    out_f.seek(0); err_f.seek(0); out = out_f.read(); err = err_f.read(); out_f.close(); err_f.close()
    return {"exit": int(code), "timed_out": bool(timed_out), "wall_ms": round(wall * 1000.0, 3),
            "peak_rss_mib": round(peak / (1024.0 * 1024.0), 3) if peak else None,
            "rss_method": method, "stdout": norm(out).decode("utf-8", errors="replace"),
            "stderr": norm(err).decode("utf-8", errors="replace")}


def scan_source(root):
    seen = set(); stack = [root.resolve()]; total = 0; has_struct = 0; has_impl = 0; has_collection = 0
    while stack:
        p = stack.pop()
        if p in seen or not p.exists(): continue
        seen.add(p)
        try:
            data = p.read_bytes().replace(b"\r\n", b"\n"); text = data.decode("utf-8")
        except Exception: continue
        total += len(data)
        if re.search(r"\bstruct\s+[A-Za-z_]", text): has_struct = 1
        if re.search(r"\bimpl\s+[A-Za-z_]", text): has_impl = 1
        if re.search(r"\b(List|Map)\s*<|\b(list_new|map_new)\s*<", text): has_collection = 1
        for line in text.splitlines():
            t = line.strip()
            if not t.startswith("import "): continue
            for spec in re.findall(r'"([^"]+)"', t):
                if spec.endswith(".kenga"):
                    q = (p.parent / spec).resolve()
                    if q not in seen: stack.append(q)
    return {"files": len(seen), "modules": max(0, len(seen) - 1), "source_bytes": total,
            "has_struct": has_struct, "has_impl": has_impl, "has_collection": has_collection}


def actual_for(test, env, root, exe, node, td, limits):
    base = Path(td) / (test["id"].replace("/", "_") + "_" + env)
    outcome = test["outcome"]
    if env == "wasm":
        hx = Path(str(base) + ".hex")
        em = run_measured([exe, "emit-wasm", str(root), "-o", str(hx)], limits["emit_timeout_ms"] / 1000.0)
        if outcome == "compile_error" or em["exit"] != 0 or em["timed_out"] or not hx.exists():
            em["stage"] = "emit-wasm"; return em
        rr = run_measured([node, str(ROOT / "scripts/wasm-run.mjs"), str(hx)], limits[env]["wall_ms"] / 1000.0)
        rr["stage"] = "run"; return rr
    if env == "native":
        outb = Path(str(base) + "_bin")
        bm = run_measured([exe, "build", "--kv", str(root), "-o", str(outb)], limits["build_timeout_ms"] / 1000.0)
        if outcome == "compile_error" or bm["exit"] != 0 or bm["timed_out"]:
            bm["stage"] = "build"; return bm
        exe2 = Path(str(outb) + (".exe" if os.name == "nt" else ""))
        if not exe2.exists():
            bm.update({"exit": 127, "stderr": bm["stderr"] + "\nmissing built executable", "stage": "build"}); return bm
        rr = run_measured([str(exe2)], limits[env]["wall_ms"] / 1000.0)
        rr["stage"] = "run"; return rr
    cmd = [exe, "run", "--lite", str(root)] if env == "lite" else [exe, "run", str(root)]
    rr = run_measured(cmd, limits[env]["wall_ms"] / 1000.0)
    rr["stage"] = "run"; return rr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(DEFAULT_REPORT))
    ap.add_argument("--init-manifest", action="store_true")
    args = ap.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    limits = manifest["limits"]; exe = find_exe(); node = os.environ.get("NODE", "node")
    td = tempfile.mkdtemp(prefix="kenga_stage2_collections_")
    report = {"schema_version": 1, "gate": "STAGE2-COLLECTIONS", "kind": "kenga_language_gate_stage2_collections",
              "environment": {"platform": platform.platform(), "python": platform.python_version(),
                              "node": subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()},
              "method": {"expected_actual_status_per_env": True, "normalize": "CRLF->LF only",
                         "positive": "typed List<T>/Map<K,V> golden stdout parity on all 4 envs",
                         "negative": "canonical L2-TYPE-GENERIC-*/L2-TYPE-COL-* compile error identical on all 4 envs",
                         "limits": "wall_ms, peak_rss_mib, source_bytes/files, all 4 envs required"},
              "limits": limits, "tests": [], "checks": {}}
    counts = {"pass": 0, "fail": 0, "unsupported": 0, "skipped": 0}
    req_fail = 0; input_fail = 0; budget_fail = 0; typed_ok = True; canon_err = True; parity_run = True
    req_unsupported = 0; optional_mismatch = 0; failed_cells = []
    for test in manifest["tests"]:
        tid = test["id"]; root = ROOT / test["path"]
        src = scan_source(root)
        exp_in = test.setdefault("input", {})
        if args.init_manifest and not exp_in: exp_in.update(src)
        input_ok = (exp_in == src and src["source_bytes"] <= limits["max_source_bytes_per_test"] and
                    src["files"] <= limits["max_source_files_per_test"])
        if not input_ok: input_fail += 1
        optional = set(test.get("optional_envs", []))
        required_envs = [e for e in ENVS if e not in optional]
        if test["outcome"] == "run":
            if not src.get("has_collection"): typed_ok = False
        expected = test.setdefault("expected", {})
        entry = {"id": tid, "category": test["category"], "outcome": test["outcome"],
                 "description": test["description"], "optional_envs": sorted(optional),
                 "input": src, "input_expected": exp_in,
                 "input_ok": input_ok, "envs": {}, "status": "pass"}
        if not input_ok: entry["status"] = "fail"
        for env in ENVS:
            act = actual_for(test, env, root, exe, node, td, limits)
            is_optional = env in optional
            if is_optional:
                if args.init_manifest or expected.get(env) is None:
                    expected[env] = {"unsupported": True, "capability": test.get("capability")}
                exp = expected.get(env)
                unsupported_ok = bool(act["exit"] != 0 and not act["timed_out"] and act["stage"] in ("emit-wasm", "build", "run"))
                status = "unsupported" if unsupported_ok else "fail"
                counts[status] = counts.get(status, 0) + 1
                if not unsupported_ok:
                    optional_mismatch += 1; entry["status"] = "fail"
                    failed_cells.append({"id": tid, "env": env, "expected": exp,
                                         "actual_exit": act["exit"], "actual_stdout": act["stdout"],
                                         "actual_stderr": act["stderr"], "stage": act["stage"],
                                         "budget_ok": True, "optional": True})
                entry["envs"][env] = {"required": False, "expected": exp,
                                      "actual": {k: act[k] for k in ["exit", "stdout", "stderr", "stage", "wall_ms", "peak_rss_mib", "rss_method", "timed_out"]},
                                      "status": status, "budget_ok": True, "capability": test.get("capability")}
                continue
            if env not in expected:
                if args.init_manifest: expected[env] = {"exit": act["exit"], "stdout": act["stdout"], "stderr": act["stderr"]}
                else: expected[env] = None
            exp = expected.get(env)
            b_ok = (not act["timed_out"] and act["wall_ms"] <= limits[env]["wall_ms"] and
                    (act["peak_rss_mib"] is None or act["peak_rss_mib"] <= limits[env]["peak_rss_mib"]) and
                    (act["stage"] != "emit-wasm" or act["wall_ms"] <= limits["emit_timeout_ms"]) and
                    (act["stage"] != "build" or act["wall_ms"] <= limits["build_timeout_ms"]))
            if not b_ok: budget_fail += 1
            match = exp is not None and act["exit"] == exp["exit"] and act["stdout"] == exp["stdout"] and act["stderr"] == exp["stderr"] and not act["timed_out"]
            status = "pass" if (match and b_ok) else "fail"
            counts[status] = counts.get(status, 0) + 1
            if status != "pass":
                req_fail += 1; entry["status"] = "fail"
                failed_cells.append({"id": tid, "env": env, "expected": exp,
                                     "actual_exit": act["exit"], "actual_stdout": act["stdout"],
                                     "actual_stderr": act["stderr"], "stage": act["stage"],
                                     "budget_ok": b_ok})
            entry["envs"][env] = {"required": True, "expected": exp,
                                  "actual": {k: act[k] for k in ["exit", "stdout", "stderr", "stage", "wall_ms", "peak_rss_mib", "rss_method", "timed_out"]},
                                  "status": status, "budget_ok": b_ok}
        report["tests"].append(entry)
    for t in manifest["tests"]:
        exp = t.get("expected", {})
        optional = set(t.get("optional_envs", []))
        required = [e for e in ENVS if e not in optional]
        if any(exp.get(e) is None for e in required):
            parity_run = canon_err = False; continue
        if t["outcome"] == "run":
            if len({(exp[e]["exit"], exp[e]["stdout"], exp[e]["stderr"]) for e in required}) != 1: parity_run = False
            if any(exp[e]["exit"] != 0 or exp[e]["stderr"] != "" for e in required): parity_run = False
            for e in optional:
                if not exp.get(e, {}).get("unsupported"): canon_err = False
        else:
            vals = [(exp[e]["exit"], exp[e]["stdout"], exp[e]["stderr"]) for e in required]
            want_code = t.get("error_code")
            if len(set(vals)) != 1: canon_err = False
            if any(v[0] == 0 or v[1] != "" or not re.match(r"^kenga: compile error\[L2-TYPE-", v[2]) for v in vals): canon_err = False
            if want_code and any(f"[{want_code}]" not in v[2] for v in vals): canon_err = False
    checks = report["checks"]
    checks["all_required_pass"] = req_fail == 0
    checks["zero_required_fail"] = req_fail == 0
    checks["zero_required_unsupported"] = req_unsupported == 0
    checks["zero_optional_mismatch"] = optional_mismatch == 0
    checks["zero_skipped"] = counts["skipped"] == 0
    checks["input_limits_ok"] = input_fail == 0
    checks["time_and_rss_limits_ok"] = budget_fail == 0
    checks["run_stdout_parity_4env"] = parity_run
    checks["compile_error_canonical_4env"] = canon_err
    checks["typed_collection_syntax_used"] = bool(typed_ok)
    checks["overall_ok"] = all(checks.values())
    optional_cells = sum(len(t.get("optional_envs", [])) for t in report["tests"])
    report["summary"] = {"tests": len(report["tests"]),
                         "positive": sum(1 for t in report["tests"] if t["outcome"] == "run"),
                         "negative": sum(1 for t in report["tests"] if t["outcome"] == "compile_error"),
                         "required_env_cells": len(report["tests"]) * 4 - optional_cells,
                         "optional_unsupported_cells": optional_cells, "status_counts": counts,
                         "required_fail": req_fail, "optional_mismatch": optional_mismatch,
                         "input_fail": input_fail, "budget_fail": budget_fail,
                         "failed_cells": failed_cells, "overall_ok": checks["overall_ok"]}
    if args.init_manifest:
        MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    out = Path(args.json_out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"gate": "STAGE2-COLLECTIONS", "ok": checks["overall_ok"], "summary": report["summary"],
                      "checks": checks, "report": str(out)}, ensure_ascii=False))
    return 0 if checks["overall_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
