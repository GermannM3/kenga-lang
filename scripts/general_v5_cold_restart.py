"""Cold-restart process test for Stage 5.8 H4+useful memory (lite/more, JSON snapshot)."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from general_v5_common import EXE, NODE, render_source_v5, extract_report  # noqa: E402

OUT = ROOT / "docs" / "GENERAL_AGENT_V5_COLD_RESTART.json"
FIELDS = ["transfer_primary_permille", "independent_new_permille", "old_retention_permille",
          "retrieval_calls", "lookups_total", "retrieval_items_total"]


def run_src(src, runtime, td, tag):
    p = Path(td) / (tag + ".kenga")
    p.write_text(src, encoding="utf-8", newline="\n")
    cmd = [str(EXE), "run", "--lite", str(p)] if runtime == "lite" else [str(EXE), "run", str(p)]
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, timeout=600)
    wall = round((time.perf_counter() - t0) * 1000.0, 3)
    if r.returncode != 0:
        raise RuntimeError("cold run failed %s %s: %s" % (tag, runtime, r.stderr.decode(errors="replace")[-500:]))
    return extract_report(r.stdout), wall


def pick_h4(report):
    for r in report.get("runs", []):
        if r.get("condition") == "h4_useful":
            return {k: r.get(k) for k in FIELDS}
    raise RuntimeError("h4_useful missing")


def main():
    with tempfile.TemporaryDirectory() as td:
        cont = {}
        snapshots = {}
        for rt in ["lite", "more"]:
            src = render_source_v5("extended", seeds=[701], cold_out=1)
            rep, wall = run_src(src, rt, td, "cont_" + rt)
            cont[rt] = {"metrics": pick_h4(rep), "host_wall_ms": wall}
            for r in rep["runs"]:
                if r.get("condition") == "h4_useful" and r.get("cold_snapshot"):
                    snapshots[rt] = r["cold_snapshot"]
                    break
            if rt not in snapshots:
                raise RuntimeError("cold snapshot missing for " + rt)
        cold = {}
        for rt in ["lite", "more"]:
            src = render_source_v5("extended", seeds=[701], cold_out=0, cold_in=snapshots[rt])
            rep, wall = run_src(src, rt, td, "cold_" + rt)
            if rep.get("mode") != "cold_restart":
                raise RuntimeError("cold report mode wrong for " + rt)
            cr = rep.get("cold_restart") or {}
            cold[rt] = {"metrics": {k: cr.get(k) for k in FIELDS}, "host_wall_ms": wall,
                        "snapshot_bytes": len(snapshots[rt])}
        checks = {
            "cold_lite_equals_continuous_lite": cold["lite"]["metrics"] == cont["lite"]["metrics"],
            "cold_more_equals_continuous_more": cold["more"]["metrics"] == cont["more"]["metrics"],
            "cold_lite_equals_cold_more": cold["lite"]["metrics"] == cold["more"]["metrics"],
            "snapshot_nonempty": all(len(v) > 1000 for v in snapshots.values()),
        }
        result = {
            "schema_version": 1,
            "kind": "general_agent_v5_stage5_8_cold_restart",
            "checks": checks, "ok": all(checks.values()),
            "continuous": cont, "cold_restart": cold,
            "fields_compared": FIELDS,
            "note": "cold-restart runs are separate lite/more processes loading a JSON snapshot of post-experience model+Prophet memory; main WASM/lite/more parity report has no file I/O",
        }
        OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps({"ok": result["ok"], "checks": checks,
                          "cont_lite": cont["lite"]["metrics"], "cold_lite": cold["lite"]["metrics"]},
                         ensure_ascii=False))
        return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
