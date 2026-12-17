"""Shared helpers for Stage 5.5 General Agent V2 orchestration and parity."""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "bootstrap" / "bin" / ("kenga-lite.exe" if os.name == "nt" else "kenga-lite")
if not EXE.exists():
    alt = ROOT / "bootstrap" / "bin" / "kenga-lite.exe"
    if alt.exists():
        EXE = alt
NODE = shutil.which("node") or "node"
SOURCE = ROOT / "examples" / "general_agent_v2.kenga"
SMOKE_SOURCE = ROOT / "examples" / "general_agent_v2_smoke.kenga"

NORMALIZATION = "CRLF->LF only; canonical JSON = sorted keys, compact separators, UTF-8"


def parse_seeds(text):
    seeds = []
    for part in str(text).replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            seeds.extend(range(int(a), int(b) + 1))
        else:
            seeds.append(int(part))
    return seeds


def render_source(mode, seeds=None, source_path=None):
    """Render a config-literal variant of the same single source.

    Only protocol knobs are replaced. No algorithmic or output logic is changed.
    mode: pilot -> run pilot grid + iris3, no final; extended -> final only, no pilot/iris3;
    single -> final only for given seeds, no pilot/iris3.
    """
    src_path = Path(source_path) if source_path else SOURCE
    s = src_path.read_text(encoding="utf-8")
    pilot = 1 if mode == "pilot" else 0
    final = 1 if mode in ("extended", "single", "shard") else 0
    iris3 = 1 if mode == "pilot" else 0
    seed_list = seeds if seeds is not None else [401]
    seed_literal = json.dumps(seed_list, separators=(",", ":"))

    def repl_line(old, new):
        nonlocal s
        if old not in s:
            raise RuntimeError("config literal not found in source: " + old)
        s = s.replace(old, new, 1)

    repl_line("    let cfg_run_pilot: i64 = 1;", "    let cfg_run_pilot: i64 = %d;" % pilot)
    repl_line("    let cfg_run_final: i64 = 1;", "    let cfg_run_final: i64 = %d;" % final)
    repl_line("    let cfg_run_iris3: i64 = 1;", "    let cfg_run_iris3: i64 = %d;" % iris3)
    repl_line('    let cfg_eval_seeds: str = "[401]";', '    let cfg_eval_seeds: str = %s;' % json.dumps(seed_literal))
    return s


def extract_report(stdout):
    text = stdout.decode("utf-8", errors="strict")
    for line in text.splitlines():
        if line.startswith("report_json="):
            return json.loads(line[len("report_json="):])
    raise RuntimeError("report_json= line missing from runtime output")


def canonical_json_bytes(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def normalize_bytes(raw):
    return raw.replace(b"\r\n", b"\n")


def emit_wasm(src_path, out_hex):
    t0 = time.perf_counter()
    r = subprocess.run([str(EXE), "emit-wasm", str(src_path), "-o", str(out_hex)],
                       cwd=str(ROOT), capture_output=True)
    wall_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    if r.returncode != 0:
        raise RuntimeError("emit-wasm failed (%d): %s" %
                           (r.returncode, (r.stdout + r.stderr).decode(errors="replace")[:500]))
    return {"emit_ms": wall_ms, "hex_path": str(out_hex), "stdout": r.stdout.decode(errors="replace")}


def run_runtime(runtime, src_path, hex_path=None):
    if runtime == "wasm":
        if not hex_path:
            raise RuntimeError("wasm runtime needs emitted hex")
        cmd = [NODE, str(ROOT / "scripts" / "wasm-run.mjs"), str(hex_path)]
    elif runtime == "lite":
        cmd = [str(EXE), "run", "--lite", str(src_path)]
    elif runtime == "more":
        cmd = [str(EXE), "run", str(src_path)]
    else:
        raise ValueError("unknown runtime: " + str(runtime))
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True)
    return {
        "runtime": runtime,
        "cmd": [str(c) for c in cmd],
        "exit": r.returncode,
        "wall_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        "stdout": r.stdout,
        "stderr": r.stderr,
    }


def single_parity(outputs):
    """outputs: dict env -> raw stdout bytes. Returns Stage 5.5 four-field parity."""
    files = {}
    canonical_content = {}
    normalized_content = {}
    for env, raw in outputs.items():
        rep = extract_report(raw)
        canon = canonical_json_bytes(rep)
        norm = normalize_bytes(raw)
        files[env] = {
            "raw_bytes": len(raw),
            "normalized_bytes": len(norm),
            "canonical_json_bytes": len(canon),
            "canonical_sha256": __import__("hashlib").sha256(canon).hexdigest(),
        }
        canonical_content[env] = canon
        normalized_content[env] = norm
    envs = list(outputs.keys())
    first = envs[0]
    canon_equal = all(canonical_content[e] == canonical_content[first] for e in envs)
    norm_equal = all(normalized_content[e] == normalized_content[first] for e in envs)
    len_equal = len({files[e]["canonical_json_bytes"] for e in envs}) == 1
    sha_equal = len({files[e]["canonical_sha256"] for e in envs}) == 1
    return {
        "schema_version": 1,
        "normalization": NORMALIZATION,
        "files": files,
        "checks": {
            "canonical_json_lengths_equal": bool(len_equal),
            "canonical_sha256_equal": bool(sha_equal),
            "canonical_json_content_equal": bool(canon_equal),
            "normalized_content_equal": bool(norm_equal),
            "raw_bytes_preserved_in_report": True,
        },
        "ok": bool(canon_equal and norm_equal and len_equal and sha_equal),
    }
