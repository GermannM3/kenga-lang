"""Separate Stage 5.7 hardware validation (NOT part of parity report).

Validates only:
  * CPU reference: compact general_agent_v4_smoke.kenga on native lite;
  * existing OpenCL GEMM path via separately compiled probe
    (bootstrap/generated/rt_matmul_cl.inc.c from kenga/emit/rt_matmul_cl.kenga);
    GEMM-path hardware check only, never agent MLP/semantics and never Neural Core GPU claim;
  * real host GPU counters via nvidia-smi snapshot (not integrated energy);
  * old Acer Aspire V3-771 remains manual_run_required; current i7-7700K/GTX 1660 SUPER
    results are NOT old-hardware validation.

No new CUDA backend is added. Output is separate from GENERAL_AGENT_V4_BENCH.json.
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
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
    query = "name,driver_version,memory.total,power.draw,temperature.gpu,utilization.gpu"
    r = run([exe, "--query-gpu=" + query, "--format=csv,noheader"], timeout=30)
    if r["exit"] != 0:
        return {"available": False, "reason": "nvidia-smi query failed", "stderr": r["stderr"][:300]}
    return {
        "available": True,
        "raw_csv": r["stdout"].strip().splitlines(),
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
        return {
            "status": "ok" if rr["exit"] == 0 else "failed",
            "exit": rr["exit"],
            "wall_ms": rr["wall_ms"],
            "lines": rr["stdout"].strip().splitlines(),
            "stderr": rr["stderr"].strip(),
            "scope": "existing GEMM OpenCL emitter path only; separate from agent MLP/parity; no new CUDA backend; never claim Neural Core runs on GPU",
        }


def cpu_reference():
    if not EXE.exists():
        return {"status": "skipped", "reason": "kenga-lite missing"}
    r = run([str(EXE), "run", "--lite", str(ROOT / "examples" / "general_agent_v4_smoke.kenga")], timeout=60)
    return {
        "status": "ok" if r["exit"] == 0 and "OK general_agent_v4_smoke" in r["stdout"] else "failed",
        "exit": r["exit"],
        "wall_ms": r["wall_ms"],
        "output_bytes": len(r["stdout"].encode("utf-8")),
        "note": "CPU reference compact v3 apparatus only; full host benchmark is in docs/GENERAL_AGENT_V4_BENCH.json",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    result = {
        "schema_version": 1,
        "kind": "general_agent_v4_stage5_7_hardware_validation",
        "separate_from_parity": True,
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
            "manual_command": "bash scripts/general-v4-hardware.sh (or scripts\\general-v4-hardware.cmd) on the old machine; copy resulting JSON manually",
        },
        "neural_core_gpu_note": "no claim that Neural Core/agent MLP runs on GPU; only existing OpenCL GEMM probe is exercised",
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
