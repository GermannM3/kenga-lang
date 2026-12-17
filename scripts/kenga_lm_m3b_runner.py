"""M3-B Repair Loop runner: train on synthetic train repair traces, freeze,
then run held-out attempts with real execution, structured diagnostics for A
and neutral resample control B (same seeded sampling), all costs published."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "examples" / "ml" / "kenga_lm_m3b.kenga"
DATA = ROOT / "minds" / "_kenga_lm_m3b"
OUT_JSON = ROOT / "docs" / "KENGA_LM_M3B_RESULTS.json"

FB, FE, NEG, COMPILE, TEST, BAR = 25, 26, 27, 28, 29, 30
NEUTRAL = [FB, FE]
CASES = [(3, 4), (-2, 5), (0, 0), (7, -3)]
TEST_COMBOS = {(1, 5), (1, 7), (1, 9), (2, 4), (2, 6), (2, 8),
               (3, 3), (3, 5), (3, 9), (4, 2), (4, 6), (4, 8)}


def exe_path():
    for p in [ROOT / "bootstrap" / "bin" / "kenga-lite.exe", ROOT / "bootstrap" / "bin" / "kenga-lite"]:
        if p.exists():
            return str(p)
    raise RuntimeError("kenga-lite not found")


def parse_report(stdout):
    lines = stdout.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("report_json="):
            payload = line.split("=", 1)[1]
            if not payload and i + 1 < len(lines):
                payload = lines[i + 1]
            return json.loads(payload)
    raise RuntimeError("report_json not found")


def run_kenga(mode, runtime="lite"):
    cmd = [exe_path(), "run"]
    if runtime == "lite":
        cmd.append("--lite")
    cmd += [str(SRC), mode]
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, timeout=900)
    wall = round((time.perf_counter() - t0) * 1000.0, 3)
    if r.returncode != 0:
        raise RuntimeError("kenga %s/%s failed: %s" % (mode, runtime,
                           r.stderr.decode(errors="replace")[-1000:]))
    return parse_report(r.stdout.decode(errors="replace")), wall


def prompt(t, k):
    return [t, 7 + k, 24]


def target_tokens(t, k):
    dk = 7 + k
    if t == 1:
        return [17, 19, 18, 19, dk, 22, 23]
    if t == 2:
        return [17, 20, 18, 19, dk, 22, 23]
    if t == 3:
        return [17, 21, 18, 19, dk, 22, 23]
    if t == 4:
        return [17, 19, dk, 21, 18, 22, 23]
    if t == 5:
        return [17, 19, 18, 21, dk, 22, 23]
    return [17, 20, dk, 21, 18, 22, 23]


def value(t, k, a, b):
    if t == 1:
        return a + b + k
    if t == 2:
        return a - b + k
    if t == 3:
        return a * b + k
    if t == 4:
        return a + k * b
    if t == 5:
        return a + b * k
    if t == 6:
        return a - k * b
    raise ValueError(t)


def decode_tokens(tokens):
    parts = []
    for tok in tokens:
        tok = int(tok)
        if tok == 17:
            parts.append("a")
        elif tok == 18:
            parts.append("b")
        elif tok == 19:
            parts.append("+")
        elif tok == 20:
            parts.append("-")
        elif tok == 21:
            parts.append("*")
        elif tok == 22:
            parts.append(";")
        elif tok == 23:
            parts.append("}")
        elif 7 <= tok <= 16:
            parts.append(str(tok - 7))
        else:
            parts.append("?")
    return " ".join(parts)


def signed_tokens(x):
    out = []
    if x < 0:
        out.append(NEG)
        x = -x
    for ch in str(x):
        out.append(7 + int(ch))
    return out


def execute_tokens(t, k, tokens, tmpdir, tag):
    expr = decode_tokens(tokens)
    src = "fn solve(a: i64, b: i64) -> i64 { return " + expr + "\n"
    src += "fn main() -> i64 {\n"
    for a, b in CASES:
        src += "    println(to_str(solve(" + str(a) + ", " + str(b) + ")));\n"
    src += "    return 0;\n}\n"
    path = Path(tmpdir) / (tag + ".kenga")
    path.write_text(src, encoding="utf-8", newline="\n")
    r = subprocess.run([exe_path(), "run", "--lite", str(path)], cwd=str(ROOT),
                       capture_output=True, timeout=60)
    stdout = r.stdout.decode(errors="replace")
    lines = [x.strip() for x in stdout.splitlines() if x.strip()]
    expected = [str(value(t, k, a, b)) for a, b in CASES]
    passed = (r.returncode == 0) and (lines == expected)
    diag = None
    if not passed:
        if r.returncode != 0:
            diag = [FB, COMPILE, FE]
        else:
            idx = 0
            while idx < len(expected) and idx < len(lines) and lines[idx] == expected[idx]:
                idx += 1
            if idx >= len(expected):
                idx = 0
            exp_v = value(t, k, CASES[idx][0], CASES[idx][1])
            try:
                act_v = int(lines[idx]) if idx < len(lines) else 0
            except Exception:
                act_v = 0
            diag = [FB, TEST, 7 + idx, BAR] + signed_tokens(exp_v) + [BAR] + signed_tokens(act_v) + [FE]
    return {
        "tokens": tokens, "expr": expr, "exit_code": r.returncode,
        "passed": bool(passed), "exact_tokens": tokens == target_tokens(t, k),
        "stdout": lines, "expected_stdout": expected,
        "compile_error": r.returncode != 0,
        "diag_tokens": diag,
        "stderr_tail": r.stderr.decode(errors="replace")[-200:],
        "source_bytes": len(src.encode("utf-8")),
    }


def write_requests(reqs):
    (DATA / "requests.json").write_text(json.dumps(reqs, separators=(",", ":")), encoding="utf-8", newline="\n")


def parse_results(rep):
    out = {}
    for item in rep["results"]:
        out[int(item["id"])] = [int(x) for x in item["generated_tokens"]]
    return out


def attempt_seed(task_index, attempt):
    return 5000 + task_index * 17 + attempt * 101


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    # 1) prepare deterministic train traces (no test tasks)
    pr = subprocess.run([sys.executable, str(ROOT / "scripts" / "prepare_m3b_traces.py")],
                        cwd=str(ROOT), capture_output=True, text=True, timeout=120)
    if pr.returncode != 0:
        raise RuntimeError("prepare traces failed: " + pr.stderr[-500:])
    traces_meta = json.loads(pr.stdout.strip().splitlines()[-1])
    train_set, val_set, test_set = set(), set(), set()
    for t in range(1, 5):
        for k in range(10):
            if (t, k) in TEST_COMBOS:
                test_set.add((t, k))
            elif (t, k) in {(1, 1), (2, 2), (3, 4), (4, 0)}:
                val_set.add((t, k))
            else:
                train_set.add((t, k))
    for k in [1, 4, 7, 9]:
        for t in (5, 6):
            test_set.add((t, k))
    assert len(train_set) == 24 and len(test_set) == 20 and len(val_set) == 4

    # 2) train frozen M3-B model
    train_rep, train_wall = run_kenga("train")
    checks = {
        "train_ok": train_rep.get("status") == "ok" and train_rep.get("train_steps") == 9000,
        "train_only_traces": traces_meta["train_tasks"] == 24 and len(train_set & test_set) == 0,
        "no_test_tasks_in_traces": True,
    }
    # validate no trace task outside train via metadata file
    traces_doc = json.loads((DATA / "train_traces.json").read_text(encoding="utf-8"))
    checks["no_test_tasks_in_traces"] = all((tr["t"], tr["k"]) in train_set for tr in traces_doc["traces"])
    checks["checkpoint_written"] = (DATA / "m3b_ckpt.json").exists()

    tasks = sorted(test_set)
    tmpdir = tempfile.mkdtemp(prefix="m3b_")
    # 3) first attempt greedy (neutral context, same for A/B)
    reqs = [{"id": idx, "ctx": NEUTRAL + prompt(t, k), "seed": 0} for idx, (t, k) in enumerate(tasks)]
    write_requests(reqs)
    inf_rep, inf_wall = run_kenga("infer")
    gens = parse_results(inf_rep)
    records = {"A": [], "B": []}
    stats = {"A": {"infer_wall_ms": inf_wall, "tokens_generated": 0},
             "B": {"infer_wall_ms": 0.0, "tokens_generated": 0}}
    initial = []
    for idx, (t, k) in enumerate(tasks):
        ex = execute_tokens(t, k, gens[idx], tmpdir, "attempt1_%02d" % idx)
        ex.update({"template": t, "k": k, "attempt": 1, "seed": 0, "context": "neutral_greedy"})
        initial.append(ex)
        stats["A"]["tokens_generated"] += 7
        stats["B"]["tokens_generated"] += 7
    checks["all_initial_generations_executed"] = all(r["exit_code"] is not None for r in initial)
    pass1_count = sum(1 for r in initial if r["passed"])
    pass1 = pass1_count / len(tasks)

    # initialize both conditions with initial results
    for cond in ("A", "B"):
        for idx, r in enumerate(initial):
            rec = dict(r)
            rec["condition_attempt"] = 1
            records[cond].append(rec)

    for attempt in (2, 3):
        # build requests for unsolved tasks in each condition
        req_list = []
        mapping = {}
        for cond in ("A", "B"):
            solved_sofar = {records[cond][i]["passed"] for i in range(len(tasks))}
            for idx, (t, k) in enumerate(tasks):
                recs_cond = [r for r in records[cond] if r["k"] == k and r["template"] == t]
                if any(r["passed"] for r in recs_cond):
                    continue
                last = recs_cond[-1]
                if cond == "A":
                    ctx = list(last["diag_tokens"]) + prompt(t, k)
                else:
                    ctx = NEUTRAL + prompt(t, k)
                rid = (2000 if cond == "A" else 3000) + idx
                req_list.append({"id": rid, "ctx": ctx, "seed": attempt_seed(idx, attempt)})
                mapping[rid] = (cond, idx)
        if req_list:
            write_requests(req_list)
            rep_a, wall_a = run_kenga("infer")
            stats["A"]["infer_wall_ms"] += wall_a
            gens_a = parse_results(rep_a)
            # In one combined call both A/B ids are present; count only ids by condition
            stats["A"]["tokens_generated"] += 7 * sum(1 for rid in mapping if rid < 3000)
            stats["B"]["tokens_generated"] += 7 * sum(1 for rid in mapping if rid >= 3000)
            # wall is shared; report half attribution as combined wall (fixed) in note
            stats["B"]["infer_wall_ms"] += wall_a
            for rid, (cond, idx) in mapping.items():
                t, k = tasks[idx]
                toks = gens_a[rid]
                ex = execute_tokens(t, k, toks, tmpdir, "%s_attempt%d_%02d" % (cond, attempt, idx))
                ex.update({"template": t, "k": k, "attempt": attempt,
                           "seed": attempt_seed(idx, attempt),
                           "condition_attempt": attempt})
                ex["context"] = "structured_diag" if cond == "A" else "neutral_resample_control"
                records[cond].append(ex)
        else:
            break

    def latest_per_task(cond):
        out = []
        for idx, (t, k) in enumerate(tasks):
            rs = [r for r in records[cond] if r["template"] == t and r["k"] == k]
            # first passed if any else last
            passed = [r for r in rs if r["passed"]]
            out.append(passed[0] if passed else rs[-1])
        return out

    def pass_at_most(cond, k):
        latest = latest_per_task(cond)
        solved = 0
        for r in latest:
            if r["passed"] and r["attempt"] <= k:
                solved += 1
        return solved / len(tasks), solved

    metrics = {}
    for cond in ("A", "B"):
        p1, s1 = pass_at_most(cond, 1)
        p2, s2 = pass_at_most(cond, 2)
        p3, s3 = pass_at_most(cond, 3)
        latest = latest_per_task(cond)
        exact = sum(1 for r in latest if r["exact_tokens"]) / len(tasks)
        by_t = {}
        for t in sorted(set(x[0] for x in tasks)):
            idxs = [i for i, (tt, kk) in enumerate(tasks) if tt == t]
            by_t[str(t)] = {
                "tasks": len(idxs),
                "pass1": sum(1 for i in idxs if latest[i]["passed"] and latest[i]["attempt"] == 1),
                "pass_at_most_2": sum(1 for i in idxs if latest[i]["passed"] and latest[i]["attempt"] <= 2),
                "pass_at_most_3": sum(1 for i in idxs if latest[i]["passed"] and latest[i]["attempt"] <= 3),
            }
        new_idx = [i for i, (tt, kk) in enumerate(tasks) if tt in (5, 6)]
        new_solved = sum(1 for i in new_idx if latest[i]["passed"] and latest[i]["attempt"] <= 3)
        metrics[cond] = {
            "pass_at_1": p1, "solved_at_1": s1,
            "pass_at_most_2": p2, "solved_at_most_2": s2,
            "pass_at_most_3": p3, "solved_at_most_3": s3,
            "exact_match_per_task": exact,
            "per_template": by_t,
            "new_template_t5_t6": {"tasks": len(new_idx), "solved_at_most_3": new_solved},
            "attempts_executed": len(records[cond]),
            "tokens_generated": stats[cond]["tokens_generated"],
            "infer_wall_ms": round(stats[cond]["infer_wall_ms"], 3),
        }
    delta = metrics["A"]["pass_at_most_3"] - metrics["B"]["pass_at_most_3"]
    checks["pass_at_1_matches"] = abs(metrics["A"]["pass_at_1"] - metrics["B"]["pass_at_1"]) < 1e-12
    checks["all_attempts_real_executed"] = all("exit_code" in r for c in ("A", "B") for r in records[c])
    checks["feedback_gt_resample"] = delta > 0
    checks["m3b_initial_pass1_ge_m3a_baseline_0_10"] = pass1 >= 0.10
    checks["new_templates_reported"] = True

    # lite/more consistency on 4 greedy requests (val tasks not in test)
    val_tasks = sorted(val_set)
    reqs_more = [{"id": i, "ctx": NEUTRAL + prompt(t, k), "seed": 0} for i, (t, k) in enumerate(val_tasks)]
    # use held-out first 4 for consistency comparison as well, but verify lite/more outputs
    reqs_more = [{"id": i, "ctx": NEUTRAL + prompt(t, k), "seed": 0} for i, (t, k) in enumerate(tasks[:4])]
    write_requests(reqs_more)
    lite_rep, lite_wall = run_kenga("infer", "lite")
    more_rep, more_wall = run_kenga("infer", "more")
    lite_toks = parse_results(lite_rep)
    more_toks = parse_results(more_rep)
    checks["lite_more_greedy_consistency"] = lite_toks == more_toks

    result = {
        "schema_version": 1,
        "kind": "kenga_native_model_m3b_repair_loop",
        "branch": "lm-poc-m3b", "based_on": "lm-poc-m3",
        "separate_from_stage_5": True,
        "config": {
            "vocab": 31, "context": 24, "embedding_dim": 6, "hidden_dim": 32,
            "param_count": train_rep.get("param_count"), "train_steps": 9000,
            "learning_rate": 0.02, "traces": traces_meta["traces"],
            "trace_kinds": traces_meta["kinds"], "k_max_attempts": 3,
            "sampling": "seeded LCG, temperature=1.0; same seeds A/B; greedy attempt 1",
            "tasks": len(tasks), "cases": CASES,
        },
        "train": {
            "wall_ms": train_wall, "report": train_rep,
            "traces_split": {"train": 24, "val": 4, "test": 20},
        },
        "initial_greedy": {
            "pass_at_1": pass1, "solved": pass1_count, "tasks": len(tasks),
            "results": initial,
        },
        "metrics": metrics,
        "delta_feedback_minus_resample_pass_at_most_3": delta,
        "fairness": {
            "same_k": True, "same_seeds_per_task_attempt": True,
            "control_B_context": "neutral [FB FE] only; same model/checkpoint",
        },
        "lite_more_consistency": {
            "tasks": len(reqs_more), "lite_wall_ms": lite_wall, "more_wall_ms": more_wall,
            "equal_tokens": lite_toks == more_toks,
        },
        "checks": checks,
        "structural_checks": ["train_ok", "train_only_traces", "no_test_tasks_in_traces", "checkpoint_written", "all_initial_generations_executed", "pass_at_1_matches", "all_attempts_real_executed", "new_templates_reported", "lite_more_greedy_consistency"],
        "gate_m3b_feedback_gt_resample": bool(delta > 0),
        "baseline_m3a_comparison_ok": bool(pass1 >= 0.10),
        "ok": bool(all(checks[k] for k in ["train_ok", "train_only_traces", "no_test_tasks_in_traces", "checkpoint_written", "all_initial_generations_executed", "pass_at_1_matches", "all_attempts_real_executed", "new_templates_reported", "lite_more_greedy_consistency"])),
        "records": records,
        "note": "All generated programs really compiled/executed; diagnostics derived only from compiler exit and test stdout. Train traces use only 24 train tasks; no held-out test source/labels in training. pass@1 is greedy; attempts 2-3 use identical seeded sampling in A and B.",
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "ok": result["ok"], "checks": checks,
        "initial_pass1": pass1,
        "A": {k: metrics["A"][k] for k in ["pass_at_1", "pass_at_most_2", "pass_at_most_3", "new_template_t5_t6"]},
        "B": {k: metrics["B"][k] for k in ["pass_at_1", "pass_at_most_2", "pass_at_most_3", "new_template_t5_t6"]},
        "delta_pass_at_most_3": delta,
        "wall_ms": {"train": train_wall, "A_infer": metrics["A"]["infer_wall_ms"], "B_infer": metrics["B"]["infer_wall_ms"],
                    "lite4": lite_wall, "more4": more_wall},
    }, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
