"""Separate Stage 5.4 hardware validation (NOT part of triple-parity report).

Validates:
  * CPU reference: compact agent smoke on native lite;
  * existing OpenCL GEMM path (bootstrap/generated/rt_matmul_cl.inc.c, generated
    by kenga/emit/rt_matmul_cl.kenga) via a separately compiled probe; this is
    a GEMM-path hardware check only, not the agent MLP and not semantics;
  * real host GPU counters via nvidia-smi when available (snapshot only, not
    integrated energy);
  * old Acer Aspire V3-771 has no SSH access: status is manual-pending; this
    script NEVER labels current machine results as old-hardware validation.

No new CUDA backend is added. JSON output is optional and separate from
docs/GENERAL_AGENT_BENCH.json / parity report.
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "bootstrap" / "bin" / ("kenga-lite.exe" if os.name == "nt" else "kenga-lite")
if not EXE.exists():
    alt = ROOT / "bootstrap" / "bin" / "kenga-lite.exe"
    if alt.exists():
        EXE = alt


def run(cmd, timeout=120, cwd=ROOT):
    t0 = time.perf_counter()
    try:
        r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, timeout=timeout)
        return {
            "cmd": [str(c) for c in cmd],
            "exit": r.returncode,
            "wall_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "stdout": r.stdout.decode("utf-8", errors="replace"),
            "stderr": r.stderr.decode("utf-8", errors="replace"),
        }
    except Exception as e:
        return {"cmd": [str(c) for c in cmd], "exit": -1, "wall_ms": None,
                "stdout": "", "stderr": str(e)}


def nvidia_snapshot():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return {"available": False, "reason": "nvidia-smi not found"}
    # Real instantaneous counters only; not integrated energy.
    query = "name,driver_version,memory.total,power.draw,temperature.gpu,utilization.gpu"
    r = run([exe, "--query-gpu=" + query, "--format=csv,noheader"], timeout=30)
    if r["exit"] != 0:
        return {"available": False, "reason": "nvidia-smi query failed", "stderr": r["stderr"][:300]}
    out = r["stdout"].strip().splitlines()
    return {
        "available": True,
        "raw_csv": out,
        "query": query,
        "interpretation": "instantaneous nvidia-smi snapshot, not integrated energy; not fused with parity report",
    }


def gpu_probe():
    if os.name != "nt":
        return {"status": "skipped", "reason": "existing OpenCL GEMM path is Windows-only dynamic loader"}
    inc = ROOT / "bootstrap" / "generated" / "rt_matmul_cl.inc.c"
    src = ROOT / "scripts" / "general_hardware_opencl_probe.c"
    gcc = shutil.which("gcc") or shutil.which("cc")
    if not inc.exists():
        return {"status": "skipped", "reason": "bootstrap/generated/rt_matmul_cl.inc.c missing"}
    if not gcc:
        return {"status": "skipped", "reason": "C compiler not found"}
    with tempfile.TemporaryDirectory() as td:
        exe = Path(td) / "opencl_probe.exe"
        cr = run([gcc, "-O2", "-I", str(ROOT), str(src), "-o", str(exe)], timeout=120)
        if cr["exit"] != 0 or not exe.exists():
            return {"status": "compile_failed", "compile_stderr": cr["stderr"][:500]}
        rr = run([str(exe)], timeout=120)
        lines = rr["stdout"].strip().splitlines()
        return {
            "status": "ok" if rr["exit"] == 0 else "failed",
            "exit": rr["exit"],
            "wall_ms": rr["wall_ms"],
            "lines": lines,
            "stderr": rr["stderr"].strip(),
            "scope": "existing GEMM OpenCL emitter path only; separate from agent MLP/parity; no new CUDA backend",
        }


def cpu_reference():
    if not EXE.exists():
        return {"status": "skipped", "reason": "kenga-lite missing"}
    r = run([str(EXE), "run", "--lite", str(ROOT / "examples" / "general_agent_smoke.kenga")], timeout=60)
    return {
        "status": "ok" if r["exit"] == 0 and "OK general_agent_smoke" in r["stdout"] else "failed",
        "exit": r["exit"],
        "wall_ms": r["wall_ms"],
        "output_bytes": len(r["stdout"].encode("utf-8")),
        "note": "CPU reference smoke for apparatus only; full extended host benchmark is in docs/GENERAL_AGENT_BENCH.json",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    result = {
        "schema_version": 1,
        "kind": "general_agent_stage5_hardware_validation",
        "separate_from_triple_parity": True,
        "machine": {
            "platform": platform.platform(),
            "system": platform.system(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
            "host_label": "current_local_host_only_not_old_hardware",
        },
        "cpu_reference": cpu_reference(),
        "existing_opencl_path": {
            "inspected_files": [
                "kenga/emit/rt_matmul_cl.kenga",
                "bootstrap/generated/rt_matmul_cl.inc.c",
                "examples/ml/matmul_cl.kenga",
                "kenga/README.md",
            ],
            "finding": "existing OpenCL GEMM emitter is a leftover Windows-only dynamic-loader path; lite/more/emit-wasm do not use it for the agent; no CUDA backend added",
            "probe": gpu_probe(),
        },
        "gpu_real_counters_snapshot": nvidia_snapshot(),
        "energy": {
            "integrated_energy_measured": False,
            "note": "only real counters shown as snapshot above; no energy estimate fabricated",
        },
        "old_hardware": {
            "target": "old Acer Aspire V3-771",
            "ssh_access": False,
            "status": "manual_run_required",
            "validation_claimed": False,
            "note": "i7-7700K/GTX1660 SUPER results on this host are NOT old-hardware validation",
            "manual_command": "bash scripts/general-hardware.sh (or scripts\\general-hardware.cmd) on the old machine; copy docs/GENERAL_AGENT_HARDWARE_OLD_ACER.json manually",
        },
    }
    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
