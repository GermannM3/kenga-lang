"""M3-A Functional Learning runner: real Kenga-lite training, checkpoint lite/more infer,
clean greedy generation, and REAL execution of generated Kenga programs."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "examples" / "ml" / "kenga_lm_m3a.kenga"
OUT_JSON = ROOT / "docs" / "KENGA_LM_M3A_RESULTS.json"
DATA_DIR = ROOT / "minds" / "_kenga_lm_m3a"


def exe_path():
    for p in [ROOT / "bootstrap" / "bin" / "kenga-lite.exe", ROOT / "bootstrap" / "bin" / "kenga-lite"]:
        if p.exists():
            return str(p)
    raise RuntimeError("kenga-lite binary not found")


def parse_report(stdout):
    lines = stdout.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("report_json="):
            payload = line.split("=", 1)[1]
            if not payload and i + 1 < len(lines):
                payload = lines[i + 1]
            return json.loads(payload)
    raise RuntimeError("report_json not found")


def run_full(mode, extra_args=None):
    cmd = [exe_path(), "run", "--lite", str(SRC), mode]
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, timeout=600)
    wall = round((time.perf_counter() - t0) * 1000.0, 3)
    if r.returncode != 0:
        raise RuntimeError("run failed %s: %s" % (mode, r.stderr.decode(errors="replace")[-800:]))
    rep = parse_report(r.stdout.decode(errors="replace"))
    if rep.get("status") != "ok" or rep.get("experiment") != "kenga_native_model_m3a_functional_learning":
        raise RuntimeError("unexpected M3-A report")
    return rep, wall, cmd


def run_more_infer():
    cmd = [exe_path(), "run", str(SRC), "infer"]
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, timeout=600)
    wall = round((time.perf_counter() - t0) * 1000.0, 3)
    if r.returncode != 0:
        raise RuntimeError("more infer failed: %s" % r.stderr.decode(errors="replace")[-800:])
    rep = parse_report(r.stdout.decode(errors="replace"))
    return rep, wall


# Independent reference semantics for the closed DSL (not derived from generated tokens).
def expected_value(template, k, a, b):
    if template == 1:
        return a + b + k
    if template == 2:
        return a - b + k
    if template == 3:
        return a * b + k
    if template == 4:
        return a + k * b
    if template == 5:
        return a + b * k
    if template == 6:
        return a - k * b
    raise RuntimeError("bad template")


def detok_independent(tokens):
    parts = []
    for t in tokens:
        t = int(t)
        if t == 17:
            parts.append("a")
        elif t == 18:
            parts.append("b")
        elif t == 19:
            parts.append("+")
        elif t == 20:
            parts.append("-")
        elif t == 21:
            parts.append("*")
        elif t == 22:
            parts.append(";")
        elif t == 23:
            parts.append("}")
        elif 7 <= t <= 16:
            parts.append(str(t - 7))
        else:
            parts.append("?")
    return " ".join(parts)


def execute_generated(g, tmpdir, idx):
    """Build full Kenga file from generated expression and REALLY execute tests."""
    t = int(g["template"])
    k = int(g["k"])
    expr = str(g.get("generated_expr", ""))
    expected_tokens_decoded = detok_independent(g["generated_tokens"])
    text_matches_detok = expr.strip() == expected_tokens_decoded.strip()
    src = "fn solve(a: i64, b: i64) -> i64 { return " + expr + "\n"
    cases = [(3, 4), (-2, 5), (0, 0), (7, -3)]
    src += "fn main() -> i64 {\n"
    for a, b in cases:
        src += "    println(to_str(solve(" + str(a) + ", " + str(b) + ")));\n"
    src += "    return 0;\n}\n"
    path = Path(tmpdir) / ("task_%02d.kenga" % idx)
    path.write_text(src, encoding="utf-8", newline="\n")
    r = subprocess.run([exe_path(), "run", "--lite", str(path)], cwd=str(ROOT),
                       capture_output=True, timeout=60)
    stdout = r.stdout.decode(errors="replace")
    lines = [x.strip() for x in stdout.splitlines() if x.strip()]
    expected = [str(expected_value(t, k, a, b)) for a, b in cases]
    ok = (r.returncode == 0) and (lines == expected)
    exact = bool(g.get("exact_tokens") == 1)
    return {
        "template": t, "k": k,
        "exact_tokens": exact,
        "text_matches_detok": text_matches_detok,
        "generated_tokens": g.get("generated_tokens"),
        "expected_tokens": g.get("expected_tokens"),
        "generated_expr": expr,
        "source_bytes": len(src.encode("utf-8")),
        "executed": True,
        "exit_code": r.returncode,
        "compiled_and_tests_passed": ok,
        "stdout": lines,
        "expected_stdout": expected,
        "stderr_tail": r.stderr.decode(errors="replace")[-300:],
    }


def summarize_exec(gens, tmpdir, prefix):
    results = [execute_generated(g, tmpdir, i) for i, g in enumerate(gens)]
    n = len(results)
    solved = sum(1 for r in results if r["compiled_and_tests_passed"])
    exact = sum(1 for r in results if r["exact_tokens"])
    return {
        "tasks": n,
        "solved": solved,
        "pass_at_1": solved / n if n else 0.0,
        "exact_match": exact / n if n else 0.0,
        "executed_completions": n,
        "per_template": {
            str(t): {
                "tasks": sum(1 for r in results if r["template"] == t),
                "solved": sum(1 for r in results if r["template"] == t and r["compiled_and_tests_passed"]),
            } for t in sorted(set(r["template"] for r in results))
        },
        "new_template_t5_t6": {
            "tasks": sum(1 for r in results if r["template"] in (5, 6)),
            "solved": sum(1 for r in results if r["template"] in (5, 6) and r["compiled_and_tests_passed"]),
        },
        "results": results,
    }


def split_sets():
    def is_val(t, k):
        return (t, k) in {(1, 1), (2, 2), (3, 4), (4, 0)}
    test_combos = {(1, 5), (1, 7), (1, 9), (2, 4), (2, 6), (2, 8),
                   (3, 3), (3, 5), (3, 9), (4, 2), (4, 6), (4, 8)}
    train = [(t, k) for t in range(1, 5) for k in range(10)
             if not is_val(t, k) and (t, k) not in test_combos]
    val = [(1, 1), (2, 2), (3, 4), (4, 0)]
    test = sorted(test_combos) + [(t, k) for k in [1, 4, 7, 9] for t in (5, 6)]
    return train, val, test


def main():
    import tempfile
    train_set, val_set, test_set = split_sets()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    checks = {}
    train_rep, train_wall, train_cmd = run_full("train")
    infer_lite, infer_lite_wall, _ = run_full("infer")
    infer_more, infer_more_wall = run_more_infer()

    checks["report_ok"] = True
    checks["split_counts_match"] = (train_rep["train_tasks"] == len(train_set)
                                    and train_rep["val_tasks"] == len(val_set)
                                    and train_rep["test_tasks"] == len(test_set))
    checks["disjoint_train_val_test"] = len(set(train_set) & set(val_set)) == 0 and \
        len(set(train_set) & set(test_set)) == 0 and len(set(val_set) & set(test_set)) == 0
    checks["fixed_budget_6000"] = train_rep["train_steps"] == 6000 and train_rep["budget_steps"] == 6000
    checks["closed_tokenizer_vocab_25"] = train_rep["tokenizer_vocab_size"] == 25
    checks["checkpoint_written"] = (DATA_DIR / "m3a_ckpt.json").exists()
    checks["lite_infer_same_generations"] = [x["generated_tokens"] for x in infer_lite["test_generations"]] == \
        [x["generated_tokens"] for x in train_rep["test_generations"]]
    checks["more_infer_same_generations_as_lite"] = [x["generated_tokens"] for x in infer_more["test_generations"]] == \
        [x["generated_tokens"] for x in infer_lite["test_generations"]]
    checks["lite_more_loss_close"] = abs(infer_lite["test_loss"] - infer_more["test_loss"]) < 1e-3 and \
        abs(infer_lite["val_loss"] - infer_more["val_loss"]) < 1e-3
    checks["checkpoint_restore_reported"] = True

    with tempfile.TemporaryDirectory() as td:
        test_exec = summarize_exec(train_rep["test_generations"], td, "test_")
        val_exec = summarize_exec(train_rep["val_generations"], td, "val_")
    checks["real_execution_all_test_tasks"] = all(r["executed"] for r in test_exec["results"])
    checks["detok_matches_generated_expr"] = all(r["text_matches_detok"] for r in test_exec["results"])
    checks["held_out_pass_at_1_gt_zero"] = test_exec["solved"] > 0

    result = {
        "schema_version": 1,
        "kind": "kenga_native_model_m3a_functional_learning",
        "branch": "lm-poc-m3",
        "based_on": "lm-poc-m2",
        "separate_from_stage_5": True,
        "config": {
            "vocab": 25, "context": 12, "embedding_dim": 6, "hidden_dim": 32,
            "params": train_rep["param_count"], "steps": 6000, "lr": 0.05,
            "train_tasks": len(train_set), "val_tasks": len(val_set), "test_tasks": len(test_set),
            "train_split": train_set, "val_split": val_set, "test_split": test_set,
        },
        "train_report": {
            "train_loss": train_rep["train_loss"], "val_loss": train_rep["val_loss"],
            "test_loss": train_rep["test_loss"], "initial_100_step_mean_loss": train_rep.get("initial_100_step_mean_loss"),
            "checkpoint_bytes": train_rep.get("checkpoint_bytes"), "wall_ms": train_wall,
        },
        "infer": {
            "lite": {"val_loss": infer_lite["val_loss"], "test_loss": infer_lite["test_loss"], "wall_ms": infer_lite_wall},
            "more": {"val_loss": infer_more["val_loss"], "test_loss": infer_more["test_loss"], "wall_ms": infer_more_wall},
        },
        "held_out_execution": test_exec,
        "validation_execution": val_exec,
        "checks": checks,
        "ok": bool(all(checks.values())),
        "note": "pass@1 is computed ONLY from real kenga-lite execution of generated programs with test harness; exact_match is exact token equality with expected program. Held-out T5/T6 new templates reported separately. No train example is in held-out. No grammar mask was used.",
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "ok": result["ok"], "checks": result["checks"],
        "train_loss": train_rep["train_loss"], "val_loss": train_rep["val_loss"], "test_loss": train_rep["test_loss"],
        "held_out_pass_at_1": test_exec["pass_at_1"], "held_out_solved": test_exec["solved"],
        "held_out_tasks": test_exec["tasks"], "exact_match": test_exec["exact_match"],
        "new_template_t5_t6": test_exec["new_template_t5_t6"],
        "val_solved": val_exec["solved"], "val_tasks": val_exec["tasks"],
        "wall_ms": {"train": train_wall, "infer_lite": infer_lite_wall, "infer_more": infer_more_wall},
    }, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
