#!/usr/bin/env python3
"""Language Gate L2.2 — Real Programs runner.
Four multi-module applications (CLI, JSON analyzer, HTTP client, file indexer)
run on wasm/lite/more/native where capabilities allow. Portable core entrypoints
are required on all 4 envs; platform adapters are required on lite/more/native
and explicitly unsupported (never pass) on WASM MVP. Golden stdout/stderr,
report files, loopback HTTP logs, source sizes and artifact sizes are measured
and checked against manifest limits."""
import argparse
import hashlib
import http.server
import json
import os
import platform
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "scripts" / "language_gate_l2_2_manifest.json"
DEFAULT_REPORT = ROOT / "docs" / "LANGUAGE_GATE_L2_2_REPORT.json"
APPS = ROOT / "tests" / "apps_l2_2"
ENVS = ["wasm", "lite", "more", "native"]
PLATFORM_EXCEPTION = "WASM MVP has no platform-only argc/arg/files/http_request"


def find_exe():
    for p in [ROOT / "bootstrap" / "bin" / "kenga-lite.exe", ROOT / "bootstrap" / "bin" / "kenga-lite"]:
        if p.exists():
            return str(p)
    raise RuntimeError("kenga-lite not found")


def norm(b):
    return b.replace(b"\r\n", b"\n")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def run_measured(cmd, timeout_s):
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


def scan_source(root):
    seen = set()
    stack = [root.resolve()]
    total = 0
    while stack:
        p = stack.pop()
        if p in seen or not p.exists():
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


class LoopbackServer:
    def __init__(self):
        self.requests = []
        self.lock = threading.Lock()
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def _send(self, code, payload):
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def _record(self, body):
                rec = {"method": self.command, "path": self.path,
                       "content_type": self.headers.get("Content-Type", ""),
                       "body": body.decode("utf-8", errors="replace")}
                with outer.lock:
                    outer.requests.append(rec)

            def do_GET(self):
                self._record(b"")
                if self.path == "/ping":
                    payload = b'{"service":"kenga-http","status":"ok","items":[2,4,6]}'
                    self._send(200, payload)
                else:
                    self._send(404, b'{"error":"not_found"}')

            def do_POST(self):
                try:
                    n = int(self.headers.get("Content-Length", "0"))
                except Exception:
                    n = 0
                body = self.rfile.read(n) if n > 0 else b""
                self._record(body)
                if self.path == "/echo":
                    btxt = body.decode("utf-8", errors="replace")
                    esc = btxt.replace("\\", "\\\\").replace('"', '\\"')
                    payload = ('{"method":"POST","body":"%s","len":%d}' % (esc, len(body))).encode("utf-8")
                    self._send(200, payload)
                else:
                    self._send(404, b'{"error":"not_found"}')

        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self.base_url = "http://127.0.0.1:%d" % self.port
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        bad_port = s.getsockname()[1]
        s.close()
        self.bad_url = "http://127.0.0.1:%d/nope" % bad_port
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:
            pass


def prepare_env(test, env, td, srv, fixtures):
    wd = Path(td) / "scenarios" / test["id"].replace("/", "_") / env
    wd.mkdir(parents=True, exist_ok=True)
    ctx = {"base_url": srv.base_url, "bad_url": srv.bad_url,
           "term": fixtures["index_term"], "report_path": str(wd / "report.txt")}
    data_bytes = 0
    setup = test.get("setup", "none")
    if setup == "json_valid":
        p = wd / "input.json"
        data = fixtures["json_doc"].encode("utf-8")
        p.write_bytes(data)
        data_bytes += len(data)
        ctx["json_path"] = str(p)
    elif setup == "json_invalid":
        p = wd / "bad.json"
        data = fixtures["json_bad"].encode("utf-8")
        p.write_bytes(data)
        data_bytes += len(data)
        ctx["json_path"] = str(p)
    elif setup == "json_missing":
        ctx["json_path"] = str(wd / "absent.json")
    elif setup == "index_ok":
        pa = wd / "a.txt"
        pb = wd / "b.txt"
        da = fixtures["index_a"].encode("utf-8")
        db = fixtures["index_b"].encode("utf-8")
        pa.write_bytes(da)
        pb.write_bytes(db)
        pm = wd / "manifest.txt"
        mdata = (str(pa) + "\n" + str(pb) + "\n").encode("utf-8")
        pm.write_bytes(mdata)
        data_bytes += len(da) + len(db) + len(mdata)
        ctx["manifest_path"] = str(pm)
    elif setup == "index_missing_manifest":
        ctx["missing_manifest_path"] = str(wd / "absent_manifest.txt")
    elif setup == "index_missing_data":
        pm = wd / "manifest_missing.txt"
        pmissing = wd / "absent_data.txt"
        mdata = (str(pmissing) + "\n").encode("utf-8")
        pm.write_bytes(mdata)
        data_bytes += len(mdata)
        ctx["missing_data_manifest_path"] = str(pm)
    args = [a.format(**ctx) for a in test.get("args", [])]
    return {"workdir": wd, "ctx": ctx, "args": args, "data_bytes": data_bytes}


def actual_for(test, env, entry, args, exe, node, td, limits):
    base = Path(td) / "out" / (test["id"].replace("/", "_") + "_" + env)
    base.parent.mkdir(parents=True, exist_ok=True)
    run_timeout = limits[env]["wall_ms"] / 1000.0
    emit_timeout = limits["emit_timeout_ms"] / 1000.0
    build_timeout = limits["build_timeout_ms"] / 1000.0
    source_bytes = 0
    if env == "wasm":
        hx = Path(str(base) + ".hex")
        em = run_measured([exe, "emit-wasm", str(entry), "-o", str(hx)], emit_timeout)
        stage = "emit-wasm"
        if em["exit"] != 0 or em["timed_out"] or not hx.exists():
            return {"exit": em["exit"], "stdout": norm(em["stdout_raw"]).decode("utf-8", errors="replace"),
                    "stderr": norm(em["stderr_raw"]).decode("utf-8", errors="replace"),
                    "stage": stage, "timed_out": em["timed_out"], "wall_ms": em["wall_ms"],
                    "peak_rss_mib": em["peak_rss_mib"], "rss_method": em["rss_method"],
                    "artifact": {"kind": "wasm", "bytes": None}, "raw": em}
        wasm_bytes = hx.stat().st_size // 2
        rr = run_measured([node, str(ROOT / "scripts" / "wasm-run.mjs"), str(hx)], run_timeout)
        return {"exit": rr["exit"], "stdout": norm(rr["stdout_raw"]).decode("utf-8", errors="replace"),
                "stderr": norm(rr["stderr_raw"]).decode("utf-8", errors="replace"),
                "stage": "run", "timed_out": rr["timed_out"], "wall_ms": rr["wall_ms"],
                "peak_rss_mib": rr["peak_rss_mib"], "rss_method": rr["rss_method"],
                "emit_wall_ms": em["wall_ms"],
                "artifact": {"kind": "wasm", "bytes": wasm_bytes}, "raw": rr}
    if env == "native":
        outb = Path(str(base) + "_bin")
        bm = run_measured([exe, "build", "--kv", str(entry), "-o", str(outb)], build_timeout)
        if bm["exit"] != 0 or bm["timed_out"]:
            return {"exit": bm["exit"], "stdout": norm(bm["stdout_raw"]).decode("utf-8", errors="replace"),
                    "stderr": norm(bm["stderr_raw"]).decode("utf-8", errors="replace"),
                    "stage": "build", "timed_out": bm["timed_out"], "wall_ms": bm["wall_ms"],
                    "peak_rss_mib": bm["peak_rss_mib"], "rss_method": bm["rss_method"],
                    "artifact": {"kind": "native_exe", "bytes": None}, "raw": bm}
        exe2 = Path(str(outb) + (".exe" if os.name == "nt" else ""))
        if not exe2.exists():
            return {"exit": 127, "stdout": norm(bm["stdout_raw"]).decode("utf-8", errors="replace"),
                    "stderr": norm(bm["stderr_raw"]).decode("utf-8", errors="replace") + "\nmissing built executable",
                    "stage": "build", "timed_out": False, "wall_ms": bm["wall_ms"],
                    "peak_rss_mib": bm["peak_rss_mib"], "rss_method": bm["rss_method"],
                    "artifact": {"kind": "native_exe", "bytes": None}, "raw": bm}
        rr = run_measured([str(exe2)] + list(args), run_timeout)
        return {"exit": rr["exit"], "stdout": norm(rr["stdout_raw"]).decode("utf-8", errors="replace"),
                "stderr": norm(rr["stderr_raw"]).decode("utf-8", errors="replace"),
                "stage": "run", "timed_out": rr["timed_out"], "wall_ms": rr["wall_ms"],
                "peak_rss_mib": rr["peak_rss_mib"], "rss_method": rr["rss_method"],
                "build_wall_ms": bm["wall_ms"],
                "artifact": {"kind": "native_exe", "bytes": exe2.stat().st_size}, "raw": rr}
    if env == "lite":
        cmd = [exe, "run", "--lite", str(entry)] + list(args)
    else:
        cmd = [exe, "run", str(entry)] + list(args)
    rr = run_measured(cmd, run_timeout)
    return {"exit": rr["exit"], "stdout": norm(rr["stdout_raw"]).decode("utf-8", errors="replace"),
            "stderr": norm(rr["stderr_raw"]).decode("utf-8", errors="replace"),
            "stage": "run", "timed_out": rr["timed_out"], "wall_ms": rr["wall_ms"],
            "peak_rss_mib": rr["peak_rss_mib"], "rss_method": rr["rss_method"],
            "artifact": {"kind": "interpreted", "bytes": None,
                         "host_binary_bytes": os.path.getsize(exe)}, "raw": rr}


def budget_and_artifact(test, env, act, limits):
    if act["timed_out"]:
        return False, "timeout"
    stage = act["stage"]
    if stage == "emit-wasm":
        return act["wall_ms"] <= limits["emit_timeout_ms"], "emit"
    if stage == "build":
        return act["wall_ms"] <= limits["build_timeout_ms"], "build"
    if act["wall_ms"] > limits[env]["wall_ms"]:
        return False, "wall"
    if act["peak_rss_mib"] is not None and act["peak_rss_mib"] > limits[env]["peak_rss_mib"]:
        return False, "rss"
    if act.get("emit_wall_ms") is not None and act["emit_wall_ms"] > limits["emit_timeout_ms"]:
        return False, "emit_timeout"
    if act.get("build_wall_ms") is not None and act["build_wall_ms"] > limits["build_timeout_ms"]:
        return False, "build_timeout"
    art = act.get("artifact", {})
    kind = art.get("kind")
    if kind == "wasm":
        if art.get("bytes") is None or art["bytes"] <= 0 or art["bytes"] > limits["max_wasm_artifact_bytes"]:
            return False, "wasm_artifact"
    elif kind == "native_exe":
        if art.get("bytes") is None or art["bytes"] <= 0 or art["bytes"] > limits["max_native_artifact_bytes"]:
            return False, "native_artifact"
    elif kind == "interpreted":
        if not art.get("host_binary_bytes") or art["host_binary_bytes"] <= 0:
            return False, "host_binary"
    else:
        return False, "artifact_kind"
    return True, "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(DEFAULT_REPORT))
    ap.add_argument("--init-manifest", action="store_true")
    args = ap.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    limits = manifest["limits"]
    fixtures = manifest["fixtures"]
    exe = find_exe()
    node = os.environ.get("NODE", "node")
    td = tempfile.mkdtemp(prefix="kenga_l2_2_")
    srv = LoopbackServer()
    report = {
        "schema_version": 1, "gate": "L2.2", "kind": "kenga_language_gate_l2_2_real_programs",
        "environment": {"platform": platform.platform(), "python": platform.python_version(),
                        "node": subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()},
        "method": {"expected_actual_status_per_env": True,
                   "normalize": "CRLF->LF only",
                   "capabilities": "portable core required on wasm/lite/more/native; platform adapters required on lite/more/native and explicitly unsupported (never pass) on WASM MVP",
                   "golden": "exact stdout/stderr/exit in manifest; index report file golden; loopback HTTP request log",
                   "measure": "wall_ms, peak_rss_mib, source_bytes/files/modules, artifact bytes (wasm/native) or interpreted+host binary"},
        "limits": limits, "fixtures": fixtures, "projects": {}, "scenarios": [], "checks": {},
    }
    counts = {"pass": 0, "fail": 0, "unsupported": 0, "skipped": 0}
    required_fail = 0
    required_unsupported = 0
    required_skipped = 0
    optional_fail = 0
    input_fail = 0
    budget_fail = 0
    file_fail = 0
    failed_cells = []
    source_ok_all = True
    artifacts_ok_all = True
    try:
        for test in manifest["tests"]:
            tid = test["id"]
            project = test["project"]
            entry = APPS / test["project"] / test["entry"]
            src = scan_source(entry)
            if args.init_manifest and not test.get("input"):
                test["input"] = dict(src)
            expected_input = test.setdefault("input", {})
            input_ok = (expected_input == src and
                        src["files"] >= limits["min_project_modules"] and
                        src["files"] <= limits["max_source_files_per_project"] and
                        src["source_bytes"] <= limits["max_source_bytes_per_scenario"])
            if not input_ok:
                input_fail += 1
                source_ok_all = False
            proj_info = report["projects"].setdefault(project, {
                "portable": {"path": "tests/apps_l2_2/%s/portable.kenga" % project, "source": {}},
                "platform": {"path": "tests/apps_l2_2/%s/main.kenga" % project, "source": {}},
                "scenarios": [],
            })
            if tid.endswith("/portable"):
                proj_info["portable"]["source"] = src
            if test["entry"].endswith("main.kenga") and not proj_info["platform"]["source"]:
                proj_info["platform"]["source"] = src
            proj_info["scenarios"].append(tid)
            optional = set(test.get("optional_envs", []))
            required_envs = [e for e in ENVS if e not in optional]
            expected = test.setdefault("expected", {})
            entry_rec = {
                "id": tid, "project": project, "entry": test["entry"],
                "outcome": test["outcome"], "description": test["description"],
                "setup": test.get("setup", "none"), "args_template": test.get("args", []),
                "optional_envs": sorted(optional), "required_envs": required_envs,
                "capability": test.get("capability"), "input": src, "input_expected": expected_input,
                "input_ok": input_ok, "envs": {}, "status": "pass",
            }
            if not input_ok:
                entry_rec["status"] = "fail"
            expected_file = test.get("expected_file")
            for env in ENVS:
                prep = prepare_env(test, env, td, srv, fixtures)
                if env in optional:
                    hx = Path(td) / "unsupported" / (tid.replace("/", "_") + "_" + env + ".hex")
                    em = run_measured([exe, "emit-wasm", str(entry), "-o", str(hx)], limits["emit_timeout_ms"] / 1000.0)
                    combined = (em["stdout_raw"] + b"\n" + em["stderr_raw"]).decode("utf-8", errors="replace")
                    if args.init_manifest and not expected.get(env):
                        expected[env] = {"unsupported": True, "capability": test.get("capability")}
                    unsupported_ok = (em["exit"] != 0 and not em["timed_out"] and "wasm emit error:" in combined)
                    status = "unsupported" if unsupported_ok else "fail"
                    if not unsupported_ok:
                        optional_fail += 1
                    env_rec = {
                        "required": False, "capability": test.get("capability"),
                        "expected": expected.get(env),
                        "actual": {"exit": em["exit"], "stdout": norm(em["stdout_raw"]).decode("utf-8", errors="replace"),
                                   "stderr": norm(em["stderr_raw"]).decode("utf-8", errors="replace"),
                                   "stage": "emit-wasm", "timed_out": em["timed_out"],
                                   "wall_ms": em["wall_ms"], "peak_rss_mib": em["peak_rss_mib"]},
                        "status": status, "ok": unsupported_ok,
                    }
                    counts[status] = counts.get(status, 0) + 1
                    entry_rec["envs"][env] = env_rec
                    if not unsupported_ok:
                        entry_rec["status"] = "fail"
                    continue
                act = actual_for(test, env, entry, prep["args"], exe, node, td, limits)
                raw = act.pop("raw")
                b_ok, b_reason = budget_and_artifact(test, env, act, limits)
                if not b_ok:
                    budget_fail += 1
                    if b_reason.endswith("artifact") or b_reason == "host_binary":
                        artifacts_ok_all = False
                if env not in expected or (args.init_manifest and not expected.get(env)):
                    if args.init_manifest:
                        expected[env] = {"exit": act["exit"], "stdout": act["stdout"], "stderr": act["stderr"]}
                    else:
                        expected[env] = None
                exp = expected.get(env)
                match = False
                if exp is not None:
                    match = (act["exit"] == exp["exit"] and act["stdout"] == exp["stdout"]
                             and act["stderr"] == exp["stderr"] and not act["timed_out"])
                file_check = None
                if expected_file is not None and exp is not None:
                    rp = Path(prep["ctx"]["report_path"])
                    actual_file = norm(rp.read_bytes()).decode("utf-8", errors="replace") if rp.exists() else None
                    fok = actual_file == expected_file
                    if not fok:
                        file_fail += 1
                    file_check = {"kind": "report_txt", "ok": fok, "bytes": len(actual_file.encode("utf-8")) if actual_file is not None else 0,
                                  "sha256": sha(actual_file.encode("utf-8")) if actual_file is not None else None,
                                  "matches_golden": fok}
                status = "pass" if (match and b_ok and (file_check is None or file_check["ok"])) else "fail"
                counts[status] = counts.get(status, 0) + 1
                if status != "pass":
                    required_fail += 1
                    entry_rec["status"] = "fail"
                    failed_cells.append({
                        "id": tid, "env": env, "expected": exp,
                        "actual_exit": act["exit"], "actual_stdout": act["stdout"],
                        "actual_stderr": act["stderr"], "stage": act["stage"],
                        "budget_ok": b_ok, "budget_reason": b_reason,
                        "file_check": file_check,
                    })
                env_rec = {
                    "required": True, "expected": exp, "actual": act, "status": status,
                    "ok": status == "pass", "budget_ok": b_ok, "budget_reason": b_reason,
                    "data_bytes": prep["data_bytes"], "args": prep["args"],
                    "file_check": file_check,
                    "measurement": {"wall_ms": raw["wall_ms"], "peak_rss_mib": raw["peak_rss_mib"],
                                    "rss_method": raw["rss_method"], "timed_out": raw["timed_out"]},
                }
                entry_rec["envs"][env] = env_rec
            report["scenarios"].append(entry_rec)
    finally:
        srv.close()

    checks = report["checks"]
    # project structure / multi-module
    projects_ok = True
    for proj in ["cli_tool", "json_analyzer", "http_client", "file_indexer"]:
        info = report["projects"].get(proj)
        if not info or not info["portable"].get("source") or not info["platform"].get("source"):
            projects_ok = False
            continue
        if (info["portable"]["source"].get("files", 0) < limits["min_project_modules"] or
                info["platform"]["source"].get("files", 0) < limits["min_project_modules"]):
            projects_ok = False
    parity_run = True
    parity_golden = True
    runtime_controlled = True
    capability_ok = True
    single_source_ok = True
    for t in manifest["tests"]:
        exp = t.get("expected", {})
        required = [e for e in ENVS if e not in set(t.get("optional_envs", []))]
        state = next(x for x in report["scenarios"] if x["id"] == t["id"])
        for e in ENVS:
            ev = state["envs"].get(e)
            if e in required:
                if not ev or ev.get("status") != "pass":
                    parity_golden = parity_golden and False
            else:
                if not ev or ev.get("status") != "unsupported" or ev.get("required", True):
                    capability_ok = False
                if ev and ev.get("status") == "pass":
                    capability_ok = False
        if any(exp.get(e) is None for e in required):
            parity_run = False
            parity_golden = False
            runtime_controlled = False
            continue
        if t["outcome"] == "run":
            # Includes app-level error scenarios (exit 2/3/4), whose golden
            # stdout/stderr/exit must still be identical across required envs.
            outs = [(exp[e]["exit"], exp[e]["stdout"], exp[e]["stderr"]) for e in required]
            if len(set(outs)) != 1:
                parity_run = False
        elif t["outcome"] == "runtime_error":
            for e in required:
                x = exp[e]
                if x["exit"] == 0 or x["stderr"] == "":
                    runtime_controlled = False
        # same entry source for all envs is explicit in runner; sanity check expected env map
        if not t.get("input", {}).get("files", 0):
            single_source_ok = False
    checks["projects_multi_module_ok"] = projects_ok
    checks["single_source_entries_ok"] = single_source_ok
    checks["all_required_pass"] = required_fail == 0 and required_unsupported == 0 and required_skipped == 0 and input_fail == 0
    checks["zero_required_fail"] = required_fail == 0
    checks["zero_required_unsupported"] = required_unsupported == 0
    checks["zero_skipped"] = required_skipped == 0
    checks["input_limits_ok"] = input_fail == 0 and source_ok_all
    checks["time_and_rss_limits_ok"] = budget_fail == 0
    checks["artifact_sizes_ok"] = artifacts_ok_all
    checks["file_golden_ok"] = file_fail == 0
    checks["run_stdout_parity_required_envs"] = parity_run
    checks["golden_all_required_ok"] = parity_golden
    checks["runtime_error_controlled_required_envs"] = runtime_controlled
    checks["capability_contract_ok"] = capability_ok and optional_fail == 0
    checks["zero_optional_fail"] = optional_fail == 0
    # HTTP loopback contract
    reqs = list(srv.requests)
    get_ok = any(r["method"] == "GET" and r["path"] == "/ping" for r in reqs)
    post_ok = any(r["method"] == "POST" and r["path"] == "/echo" and r["body"] == "hello-l22"
                  and "text/plain" in r["content_type"] for r in reqs)
    checks["http_loopback_ok"] = bool(get_ok and post_ok)
    report["http"] = {"bind": "127.0.0.1", "external_network": False, "requests": reqs,
                      "get_ok": get_ok, "post_ok": post_ok}
    checks["overall_ok"] = all(checks.values())
    report["summary"] = {
        "projects": 4,
        "scenarios": len(report["scenarios"]),
        "required_env_cells": sum(len([e for e in ENVS if e not in set(t.get("optional_envs", []))]) for t in manifest["tests"]),
        "optional_unsupported_cells": sum(len(t.get("optional_envs", [])) for t in manifest["tests"]),
        "status_counts": counts,
        "required_fail": required_fail,
        "required_unsupported": required_unsupported,
        "required_skipped": required_skipped,
        "optional_fail": optional_fail,
        "input_fail": input_fail,
        "budget_fail": budget_fail,
        "file_fail": file_fail,
        "failed_cells": failed_cells,
        "overall_ok": checks["overall_ok"],
    }
    # project source summary for report
    for proj, info in report["projects"].items():
        info["modules_portable"] = info["portable"].get("source", {}).get("files", 0)
        info["modules_platform"] = info["platform"].get("source", {}).get("files", 0)
    if args.init_manifest:
        MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"gate": "L2.2", "ok": checks["overall_ok"], "summary": report["summary"],
                      "checks": checks, "report": str(out)}, ensure_ascii=False))
    return 0 if checks["overall_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
