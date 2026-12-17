#!/usr/bin/env python3
"""Gate L0: language parity matrix (WASM/lite/more/native) + non-ML CLI/files/HTTP.
Measurements: wall-clock and peak RSS per program/environment, hard limits from
scripts/language_gate_l0_manifest.json. No external network: HTTP uses 127.0.0.1."""
import argparse
import hashlib
import json
import os
import platform
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "scripts" / "language_gate_l0_manifest.json"
DEFAULT_REPORT = ROOT / "docs" / "LANGUAGE_GATE_L0_REPORT.json"
TOOL = ROOT / "examples" / "language" / "l0_tool.kenga"


def find_exe():
    for p in [ROOT / "bootstrap" / "bin" / "kenga-lite.exe", ROOT / "bootstrap" / "bin" / "kenga-lite"]:
        if p.exists():
            return str(p)
    raise RuntimeError("kenga-lite not found; run bootstrap/build.sh or build.cmd first")


def norm(b):
    return b.replace(b"\r\n", b"\n")


def sha(b):
    return hashlib.sha256(b).hexdigest()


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
                # Linux ru_maxrss is KiB; macOS is bytes.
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
        "stderr": err,
    }


# ---------------- local loopback HTTP server ----------------
def run_http_server(port_file, log_file):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    log_path = Path(log_file)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send(self, code, body):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _record(self, body):
            with log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"method": self.command, "path": self.path,
                                    "content_type": self.headers.get("Content-Type", ""),
                                    "body": body}, separators=(",", ":")) + "\n")

        def do_GET(self):
            self._record("")
            if self.path == "/ping":
                self._send(200, "pong-l0")
            else:
                self._send(404, "not-found")

        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(n).decode("utf-8", errors="replace") if n else ""
            self._record(body)
            if self.path == "/echo":
                self._send(200, "echo:" + body)
            else:
                self._send(404, "not-found")

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    port_file = Path(port_file)
    port_file.write_text(str(srv.server_address[1]), encoding="utf-8")
    try:
        srv.serve_forever(poll_interval=0.05)
    except Exception:
        pass
    finally:
        try:
            srv.server_close()
        except Exception:
            pass


def start_http_server(td):
    port_file = Path(td) / "http_port.txt"
    log_file = Path(td) / "http_log.jsonl"
    proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--http-server",
                             str(port_file), str(log_file)], cwd=str(ROOT),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    port = None
    for _ in range(200):
        if port_file.exists():
            try:
                port = int(port_file.read_text(encoding="utf-8").strip())
                break
            except Exception:
                pass
        if proc.poll() is not None:
            raise RuntimeError("local HTTP server exited early")
        time.sleep(0.02)
    if port is None:
        proc.kill()
        raise RuntimeError("local HTTP server did not start")
    return proc, port, log_file


def closed_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(DEFAULT_REPORT))
    ap.add_argument("--http-server", nargs=2, default=None)
    ap.add_argument("--init-manifest", action="store_true")
    args = ap.parse_args()
    if args.http_server:
        run_http_server(args.http_server[0], args.http_server[1])
        return 0

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    limits = manifest["limits"]
    exe = find_exe()
    node = os.environ.get("NODE", "node")
    report = {
        "schema_version": 1,
        "gate": "L0",
        "kind": "kenga_language_gate_l0",
        "environment": {
            "platform": platform.platform(), "python": platform.python_version(),
            "machine": platform.machine(), "executable": str(Path(exe).relative_to(ROOT)),
            "node": subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip(),
        },
        "limits": limits,
        "method": {
            "parity": "normalized stdout (CRLF->LF) + SHA-256 + semantic markers; expected hash/bytes from manifest; all four environments equal",
            "environments": ["wasm (emit-wasm + node scripts/wasm-run.mjs)", "lite (kenga-lite run --lite)",
                             "more (kenga-lite run)", "native (kenga-lite build --kv + executable)"],
            "timing": "perf_counter around actual child process wall-time (includes interpreter/Node startup)",
            "rss": "POSIX wait4 ru_maxrss or Windows psutil peak_wset/sampled_rss",
            "limits_enforced": True,
        },
        "programs": [],
        "checks": {},
    }
    checks = report["checks"]
    td = tempfile.mkdtemp(prefix="kenga_l0_")
    expected = manifest.get("expected", {})
    all_programs_ok = True
    try:
        for prog in manifest["programs"]:
            name = prog["name"]
            path = ROOT / prog["path"]
            hex_path = Path(td) / (name + ".hex")
            out_base = Path(td) / name
            native_exe = Path(str(out_base) + (".exe" if os.name == "nt" else ""))
            entry = {
                "name": name, "path": prog["path"], "capabilities": prog["capabilities"],
                "markers": prog["markers"], "envs": {}, "parity": False, "ok": False,
            }
            # build/emit artifacts
            em = run_measured([exe, "emit-wasm", str(path), "-o", str(hex_path)], limits["emit_timeout_ms"] / 1000.0)
            entry["wasm_emit"] = {"exit": em["exit"], "wall_ms": em["wall_ms"], "ok": em["exit"] == 0 and not em["timed_out"] and hex_path.exists(),
                                  "stderr_tail": em["stderr"].decode(errors="replace")[-300:]}
            bd = run_measured([exe, "build", "--kv", str(path), "-o", str(out_base)], limits["build_timeout_ms"] / 1000.0)
            entry["native_build"] = {"exit": bd["exit"], "wall_ms": bd["wall_ms"],
                                     "ok": bd["exit"] == 0 and not bd["timed_out"] and native_exe.exists(),
                                     "stderr_tail": bd["stderr"].decode(errors="replace")[-300:]}
            run_cmds = {}
            if entry["wasm_emit"]["ok"]:
                run_cmds["wasm"] = [node, str(ROOT / "scripts" / "wasm-run.mjs"), str(hex_path)]
            if entry["native_build"]["ok"]:
                run_cmds["native"] = [str(native_exe)]
            run_cmds["lite"] = [exe, "run", "--lite", str(path)]
            run_cmds["more"] = [exe, "run", str(path)]
            outputs = {}
            env_ok = True
            for env in ["wasm", "lite", "more", "native"]:
                if env not in run_cmds:
                    entry["envs"][env] = {"ok": False, "error": "build/emit failed"}
                    env_ok = False
                    continue
                r = run_measured(run_cmds[env], limits[env]["wall_ms"] / 1000.0)
                raw = r["stdout_raw"]
                norm_b = norm(raw)
                out_sha = sha(norm_b)
                markers_ok = all(m.encode("utf-8") in norm_b for m in prog["markers"])
                lim = limits[env]
                wall_ok = (not r["timed_out"]) and r["wall_ms"] <= lim["wall_ms"]
                rss_ok = r["peak_rss_mib"] is not None and r["peak_rss_mib"] <= lim["peak_rss_mib"]
                exp_ok = False
                if name in expected:
                    exp_ok = (out_sha == expected[name]["sha256"] and len(norm_b) == expected[name]["normalized_bytes"])
                e_ok = (r["exit"] == 0 and not r["timed_out"] and markers_ok and wall_ok and rss_ok and exp_ok)
                entry["envs"][env] = {
                    "exit": r["exit"], "timed_out": r["timed_out"],
                    "wall_ms": r["wall_ms"], "peak_rss_mib": r["peak_rss_mib"], "rss_method": r["rss_method"],
                    "stdout_raw_bytes": len(raw), "stdout_normalized_bytes": len(norm_b),
                    "stdout_sha256": out_sha, "stderr_bytes": len(r["stderr"]),
                    "stderr_tail": r["stderr"].decode(errors="replace")[-300:],
                    "markers_ok": markers_ok, "expected_ok": exp_ok,
                    "wall_limit_ms": lim["wall_ms"], "rss_limit_mib": lim["peak_rss_mib"],
                    "wall_ok": wall_ok, "rss_ok": rss_ok, "ok": e_ok,
                }
                outputs[env] = norm_b
                if not e_ok:
                    env_ok = False
            parity = len(outputs) == 4 and len(set(sha(v) for v in outputs.values())) == 1 and all(v == list(outputs.values())[0] for v in outputs.values())
            entry["parity"] = bool(parity)
            structural_ok = all(
                r.get("exit") == 0 and not r.get("timed_out") and r.get("markers_ok") and
                r.get("wall_ok") and r.get("rss_ok") for r in entry["envs"].values())
            if (name not in expected) and args.init_manifest and structural_ok and parity and entry["wasm_emit"]["ok"] and entry["native_build"]["ok"]:
                first = outputs["lite"]
                expected[name] = {"sha256": sha(first), "normalized_bytes": len(first)}
                for env in ["wasm", "lite", "more", "native"]:
                    entry["envs"][env]["expected_ok"] = True
                    entry["envs"][env]["ok"] = True
            entry["ok"] = bool(all(e.get("ok") for e in entry["envs"].values()) and parity and entry["wasm_emit"]["ok"] and entry["native_build"]["ok"])
            if not entry["ok"]:
                all_programs_ok = False
            report["programs"].append(entry)

        # ---------------- non-ML CLI/files/HTTP tool ----------------
        tool = {"source": str(TOOL.relative_to(ROOT))}
        tool_out = Path(td) / "l0_tool"
        tool_exe = Path(str(tool_out) + (".exe" if os.name == "nt" else ""))
        tb = run_measured([exe, "build", "--kv", str(TOOL), "-o", str(tool_out)], limits["build_timeout_ms"] / 1000.0)
        tool["native_build"] = {"exit": tb["exit"], "wall_ms": tb["wall_ms"],
                                "ok": tb["exit"] == 0 and not tb["timed_out"] and tool_exe.exists(),
                                "stderr_tail": tb["stderr"].decode(errors="replace")[-300:]}
        wh = run_measured([exe, "emit-wasm", str(TOOL), "-o", str(Path(td) / "l0_tool.hex")], limits["emit_timeout_ms"] / 1000.0)
        werr = (wh["stderr"] + wh["stdout_raw"]).decode(errors="replace")
        tool["wasm_negative"] = {
            "exit": wh["exit"], "timed_out": wh["timed_out"],
            "ok": (wh["exit"] != 0 and not wh["timed_out"] and "wasm emit error" in werr),
            "stderr_tail": werr[-300:],
            "note": "WASM does not promise files/network; negative test requires clear emit error, not silent garbage",
        }
        srv_proc, port, log_file = start_http_server(td)
        scenarios = {}
        try:
            good = f"http://127.0.0.1:{port}"
            bad = f"http://127.0.0.1:{closed_port()}/nope"
            test_defs = [
                ("cli_ok", ["cli", "hello-l0"], 0, "cli_mode=echo\ncli_arg=hello-l0\n"),
                ("cli_missing", ["cli"], 2, "cli_missing_arg=1\n"),
                ("cli_unknown", ["nope"], 3, "unknown_mode=nope\n"),
                ("files", ["files", None], 0,
                 "file_write=1\nfile_append=1\nfile_exists=1\nfile_missing=0\nfile_len=17\nfile_content_ok=1\n"),
                ("http_get", ["http_get", good + "/ping"], 0, "http_body=pong-l0\n"),
                ("http_post", ["http_post", good + "/echo", "hello-l0"], 0, "http_body=echo:hello-l0\n"),
                ("http_err", ["http_err", bad], 0, "http_err=1\n"),
            ]
            tool_ok = tool["native_build"]["ok"] and tool["wasm_negative"]["ok"]
            for sc_name, sc_args, exp_exit, exp_stdout in test_defs:
                sc = {"expected_exit": exp_exit, "expected_stdout": exp_stdout, "envs": {}, "ok": True}
                for env in ["lite", "native"]:
                    if env == "lite":
                        cmd = [exe, "run", "--lite", str(TOOL)]
                    elif tool["native_build"]["ok"]:
                        cmd = [str(tool_exe)]
                    else:
                        sc["envs"][env] = {"ok": False, "error": "native build failed"}
                        sc["ok"] = False
                        continue
                    args2 = list(sc_args)
                    if args2 and args2[0] == "files":
                        d = Path(td) / ("files_" + env)
                        d.mkdir(parents=True, exist_ok=True)
                        args2[1] = str(d)
                    r = run_measured(cmd + args2, limits["tool"]["wall_ms"] / 1000.0)
                    nb = norm(r["stdout_raw"]).decode("utf-8", errors="replace")
                    lim = limits["tool"]
                    wall_ok = (not r["timed_out"]) and r["wall_ms"] <= lim["wall_ms"]
                    rss_ok = r["peak_rss_mib"] is not None and r["peak_rss_mib"] <= lim["peak_rss_mib"]
                    out_ok = (r["exit"] == exp_exit and nb == exp_stdout and wall_ok and rss_ok)
                    file_ok = True
                    if sc_name == "files" and env in ("lite", "native"):
                        fp = Path(td) / ("files_" + env) / "l0_state.txt"
                        file_ok = fp.exists() and norm(fp.read_bytes()).decode("utf-8", errors="replace") == manifest["tool"]["expected_file_content"]
                        out_ok = out_ok and file_ok
                    sc["envs"][env] = {
                        "exit": r["exit"], "wall_ms": r["wall_ms"], "peak_rss_mib": r["peak_rss_mib"],
                        "rss_method": r["rss_method"], "stdout_sha256": sha(norm(r["stdout_raw"])),
                        "stdout": nb, "expected_ok": nb == exp_stdout and r["exit"] == exp_exit,
                        "file_ok": file_ok, "wall_ok": wall_ok, "rss_ok": rss_ok, "ok": out_ok,
                        "stderr_tail": r["stderr"].decode(errors="replace")[-300:],
                    }
                    if not out_ok:
                        sc["ok"] = False
                        tool_ok = False
                # parity between lite and native for deterministic outcomes
                if "lite" in sc["envs"] and "native" in sc["envs"]:
                    l, n = sc["envs"]["lite"], sc["envs"]["native"]
                    sc["parity_lite_native"] = (l.get("stdout") == n.get("stdout") and l.get("exit") == n.get("exit"))
                    if not sc["parity_lite_native"]:
                        sc["ok"] = False
                        tool_ok = False
                scenarios[sc_name] = sc
        finally:
            try:
                srv_proc.terminate()
                srv_proc.wait(timeout=5)
            except Exception:
                try:
                    srv_proc.kill()
                except Exception:
                    pass
        http_log = []
        if log_file.exists():
            for line in log_file.read_text(encoding="utf-8").splitlines():
                try:
                    http_log.append(json.loads(line))
                except Exception:
                    pass
        got_get = any(x["method"] == "GET" and x["path"] == "/ping" for x in http_log)
        got_post = any(x["method"] == "POST" and x["path"] == "/echo" and x["body"] == "hello-l0"
                       and "text/plain" in x.get("content_type", "") for x in http_log)
        tool["http_server"] = {"bind": "127.0.0.1", "external_network": False, "requests": http_log,
                               "get_ok": got_get, "post_ok": got_post}
        tool["scenarios"] = scenarios
        tool["ok"] = bool(tool_ok and got_get and got_post)
        report["tool"] = tool

        checks["programs_all_ok"] = bool(all_programs_ok)
        checks["programs_parity_4env"] = bool(all(p["parity"] for p in report["programs"]))
        checks["programs_expected_match"] = bool(all(
            all(e.get("expected_ok") for e in p["envs"].values()) for p in report["programs"]))
        checks["programs_limits_ok"] = bool(all(
            all(e.get("wall_ok") and e.get("rss_ok") for e in p["envs"].values()) for p in report["programs"]))
        checks["tool_all_ok"] = bool(tool["ok"])
        checks["tool_wasm_negative_ok"] = bool(tool["wasm_negative"]["ok"])
        checks["http_loopback_only"] = bool(got_get and got_post)
        checks["overall_ok"] = bool(all(checks.values()))
        report["summary"] = {
            "programs": len(report["programs"]),
            "programs_ok": sum(1 for p in report["programs"] if p["ok"]),
            "tool_scenarios": len(tool["scenarios"]),
            "tool_scenarios_ok": sum(1 for s in tool["scenarios"].values() if s["ok"]),
            "overall_ok": checks["overall_ok"],
        }
        if args.init_manifest:
            manifest["expected"] = expected
            MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps({
            "gate": "L0", "ok": checks["overall_ok"],
            "programs_ok": report["summary"]["programs_ok"],
            "tool_scenarios_ok": report["summary"]["tool_scenarios_ok"],
            "checks": checks, "report": str(out_path),
        }, ensure_ascii=False))
        return 0 if checks["overall_ok"] else 1
    finally:
        try:
            import shutil
            shutil.rmtree(td, ignore_errors=True)
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
