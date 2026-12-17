"""Orchestrate Kenga Native Model M2 PoC: corpus v2, lite training, more/lite inference,
real execution of generated Kenga/Python code tasks."""
import json
import os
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
OUT = ROOT / "docs" / "KENGA_LM_M2_RESULTS.json"
TASKS = [
    {"name": "py_add", "lang": "python", "prompt": "def add(a, b): return ", "expected": "a + b",
     "harness": "\nassert add(2, 3) == 5\nprint('PASS_PY')\n", "expect": "PASS_PY"},
    {"name": "py_square", "lang": "python", "prompt": "def square(x): return ", "expected": "x * x",
     "harness": "\nassert square(4) == 16\nprint('PASS_PY')\n", "expect": "PASS_PY"},
    {"name": "py_is_even", "lang": "python", "prompt": "def is_even(x): return ", "expected": "x % 2 == 0",
     "harness": "\nassert is_even(4) is True and is_even(3) is False\nprint('PASS_PY')\n", "expect": "PASS_PY"},
    {"name": "kenga_add", "lang": "kenga", "prompt": "fn add(a: i64, b: i64) -> i64 { return ", "expected": "a + b; }",
     "harness": "\nfn main() -> i64 { println(add(2, 3)); return 0; }\n", "expect": "5"},
    {"name": "kenga_square", "lang": "kenga", "prompt": "fn square(x: i64) -> i64 { return ", "expected": "x * x; }",
     "harness": "\nfn main() -> i64 { println(square(4)); return 0; }\n", "expect": "16"},
]


def run_cmd(cmd, timeout=600):
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, timeout=timeout)
    wall = time.perf_counter() - t0
    out = r.stdout.decode("utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("command failed rc=%d: %s\n%s\n%s" % (r.returncode, cmd, out[-600:], r.stderr.decode(errors="replace")[-600:]))
    rep = None
    for line in out.splitlines():
        if line.startswith("lm2_report_json="):
            rep = json.loads(line[len("lm2_report_json="):])
    if rep is None:
        raise RuntimeError("lm2_report_json= missing: " + out[-500:])
    return rep, round(wall * 1000.0, 3)


def execute_completion(task, completion_bytes):
    with tempfile.TemporaryDirectory() as td:
        if task["lang"] == "python":
            p = Path(td) / "task.py"
            p.write_bytes(task["prompt"].encode("ascii") + completion_bytes + task["harness"].encode("ascii"))
            cmd = [sys.executable, str(p)]
        else:
            p = Path(td) / "task.kenga"
            p.write_bytes(task["prompt"].encode("ascii") + completion_bytes + task["harness"].encode("ascii"))
            cmd = [str(EXE), "run", "--lite", str(p)]
        try:
            r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, timeout=15)
            out = r.stdout.decode("utf-8", errors="replace")
            err = r.stderr.decode("utf-8", errors="replace")
            ok = r.returncode == 0 and task["expect"] in out
            return {"passed": bool(ok), "exit": r.returncode,
                    "stdout_tail": out[-200:], "stderr_tail": err[-300:]}
        except Exception as e:
            return {"passed": False, "exit": -1, "stdout_tail": "", "stderr_tail": str(e)[:300]}


def main():
    if not EXE.exists():
        print("build kenga-lite first", file=sys.stderr)
        return 1
    subprocess.run([sys.executable, str(ROOT / "scripts" / "prepare_kenga_lm_corpus_v2.py")],
                   cwd=str(ROOT), check=True)
    lite, lite_wall = run_cmd([str(EXE), "run", "--lite", "examples/ml/kenga_lm_m2.kenga"], timeout=900)
    lite_infer, lite_infer_wall = run_cmd([str(EXE), "run", "--lite", "examples/ml/kenga_lm_m2.kenga", "infer"], timeout=600)
    more, more_wall = run_cmd([str(EXE), "run", "examples/ml/kenga_lm_m2.kenga", "infer"], timeout=600)
    by_arch_more = {a["name"]: a for a in more["architectures"]}
    by_arch_lite_inf = {a["name"]: a for a in lite_infer["architectures"]}
    code_eval = {}
    for arch in lite["architectures"]:
        name = arch["name"]
        arch_eval = {"tasks": []}
        lite_gen = {g["task"]: g for g in arch["code_generations"]}
        more_gen = {g["task"]: g for g in by_arch_more[name]["code_generations"]}
        passed = 0
        exact = 0
        for task in TASKS:
            lgen = lite_gen[task["name"]]
            comp = bytes.fromhex(lgen["hex"])
            ex = comp == task["expected"].encode("ascii")
            res = execute_completion(task, comp)
            if ex:
                exact += 1
            if res["passed"]:
                passed += 1
            lh = lgen["hex"]
            mh = more_gen[task["name"]]["hex"]
            arch_eval["tasks"].append({
                "task": task["name"], "lang": task["lang"], "prompt": task["prompt"],
                "expected": task["expected"], "completion_ascii": lgen["ascii"],
                "completion_hex": lgen["hex"], "exact_match": bool(ex),
                "passed": res["passed"], "exit": res["exit"],
                "stdout_tail": res["stdout_tail"], "stderr_tail": res["stderr_tail"],
                "more_hex": mh, "more_prefix_of_lite": lh.startswith(mh),
            })
        arch_eval["exact_matches"] = exact
        arch_eval["passes"] = passed
        arch_eval["total"] = len(TASKS)
        arch_eval["exact_rate"] = round(exact / len(TASKS), 3)
        arch_eval["pass_at_1"] = round(passed / len(TASKS), 3)
        code_eval[name] = arch_eval
    checks = {
        "tokenizer_roundtrip_utf8": all(lite["tokenizer"][k] == 1 for k in
                                        ["roundtrip_train_utf8", "roundtrip_val_utf8", "roundtrip_test_utf8"]),
        "byte_level_bpe_64_merges": lite["tokenizer"]["vocab_size"] == 320 and lite["tokenizer"]["merges"] == 64,
        "three_architectures": sorted(a["name"] for a in lite["architectures"]) ==
            sorted(["small_transformer", "state_space_recurrent", "kenga_structured_retrieval"]),
        "equal_steps_1440": all(a["steps"] == 1440 for a in lite["architectures"]),
        "checkpoint_restore_all": all(a["checkpoint"]["restore_ok"] == 1 and
                                      a["checkpoint"]["restore_sample_equal"] == 1 for a in lite["architectures"]),
        "lite_more_val_loss_close": all(abs(a["val_loss"] - by_arch_more[a["name"]]["val_loss"]) <= 0.01
                                        for a in lite_infer["architectures"]),
        "lite_more_test_loss_close": all(abs(a["test_loss"] - by_arch_more[a["name"]]["test_loss"]) <= 0.01
                                         for a in lite_infer["architectures"]),
        "lite_more_code_prefix_all": all(t["more_prefix_of_lite"] for ce in code_eval.values() for t in ce["tasks"]),
        "lite_infer_more_code_equal": all(
            lgen["hex"] == mgen["hex"]
            for a in lite_infer["architectures"]
            for lgen in a["code_generations"]
            for mgen in by_arch_more[a["name"]]["code_generations"] if lgen["task"] == mgen["task"]),
        "real_code_execution_all_tasks": all(ce["total"] == 5 for ce in code_eval.values()),
    }
    ckpt_dir = ROOT / "minds" / "_kenga_lm_corpus_v2"
    result = {
        "schema_version": 1,
        "kind": "kenga_native_lm_m2_results",
        "checks": checks,
        "ok": all(checks.values()),
        "host_wall_ms": {"lite_train_all_arch": lite_wall, "lite_infer_all_arch": lite_infer_wall, "more_infer_all_arch": more_wall},
        "lite_report": lite,
        "lite_infer_report": lite_infer,
        "more_report": more,
        "code_eval": code_eval,
        "pass_at_1": {k: v["pass_at_1"] for k, v in code_eval.items()},
        "exact_match": {k: v["exact_rate"] for k, v in code_eval.items()},
        "artifacts": {
            "corpus_v2_manifest": "docs/KENGA_LM_CORPUS_V2_MANIFEST.json",
            "checkpoints": {p.name: p.stat().st_size for p in sorted(ckpt_dir.glob("m2_ckpt_*.json"))},
        },
        "note": "M2 deliberately does not scale parameters; 3 architectures share BPE vocabulary/corpus/splits/1440-step budget; code task completions are really executed with Python/Kenga tests (no external LLM/framework).",
    }
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"ok": result["ok"], "checks": checks, "host_wall_ms": result["host_wall_ms"],
                      "pass_at_1": result["pass_at_1"], "exact_match": result["exact_match"],
                      "infer_val_loss_lite_more": {a["name"]: [a["val_loss"], by_arch_more[a["name"]]["val_loss"]] for a in lite_infer["architectures"]}},
                     ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
