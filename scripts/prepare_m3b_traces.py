"""Prepare deterministic M3-B synthetic train repair traces (train tasks only; no ML framework)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "minds" / "_kenga_lm_m3b"
OUT = DATA / "train_traces.json"

FB, FE, NEG, COMPILE, TEST, BAR = 25, 26, 27, 28, 29, 30


def is_val(t, k):
    return (t, k) in {(1, 1), (2, 2), (3, 4), (4, 0)}


TEST_COMBOS = {(1, 5), (1, 7), (1, 9), (2, 4), (2, 6), (2, 8),
               (3, 3), (3, 5), (3, 9), (4, 2), (4, 6), (4, 8)}


def split_sets():
    train = [(t, k) for t in range(1, 5) for k in range(10)
             if not is_val(t, k) and (t, k) not in TEST_COMBOS]
    val = [(1, 1), (2, 2), (3, 4), (4, 0)]
    test = sorted(TEST_COMBOS) + [(t, k) for k in [1, 4, 7, 9] for t in (5, 6)]
    return train, val, test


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


def signed_tokens(x):
    out = []
    if x < 0:
        out.append(NEG)
        x = -x
    for ch in str(x):
        out.append(7 + int(ch))
    return out


CASES = [(3, 4), (-2, 5), (0, 0), (7, -3)]


def test_feedback(true_t, true_k, wrong_t, wrong_k):
    for i, (a, b) in enumerate(CASES):
        exp = value(true_t, true_k, a, b)
        act = value(wrong_t, wrong_k, a, b)
        if exp != act:
            seq = [FB, TEST, 7 + i, BAR] + signed_tokens(exp) + [BAR] + signed_tokens(act) + [FE]
            return seq
    return None


def main():
    train, val, test = split_sets()
    train_set, val_set, test_set = set(train), set(val), set(test)
    assert not (train_set & test_set) and not (train_set & val_set) and not (val_set & test_set)
    traces = []
    for t, k in train:
        p = prompt(t, k)
        tgt = target_tokens(t, k)
        # neutral and generic compile-error traces
        traces.append({"ctx": [FB, FE] + p, "target": tgt, "kind": "neutral", "t": t, "k": k})
        traces.append({"ctx": [FB, COMPILE, FE] + p, "target": tgt, "kind": "compile", "t": t, "k": k})
        # wrong constant values
        for delta in (1, 3, 7):
            k2 = (k + delta) % 10
            fb = test_feedback(t, k, t, k2)
            if fb is not None:
                traces.append({"ctx": fb + p, "target": tgt, "kind": "wrong_k", "t": t, "k": k,
                               "wrong_t": t, "wrong_k": k2})
        # wrong template (T1..T4 only)
        t2 = (t % 4) + 1
        fb = test_feedback(t, k, t2, k)
        if fb is not None:
            traces.append({"ctx": fb + p, "target": tgt, "kind": "wrong_template", "t": t, "k": k,
                           "wrong_t": t2, "wrong_k": k})
    # guard: every trace task must be train
    for tr in traces:
        assert (tr["t"], tr["k"]) in train_set
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "schema_version": 1, "kind": "m3b_train_repair_traces",
        "split": "train_only", "train_tasks": len(train), "val_tasks": len(val),
        "test_tasks": len(test), "val_split": val, "test_split": test,
        "source": "synthetic_from_train_semantics_not_test",
        "cases": CASES, "traces": traces,
    }, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"traces": len(traces), "train_tasks": len(train),
                      "kinds": {k: sum(1 for x in traces if x["kind"] == k)
                                for k in sorted(set(x["kind"] for x in traces))}}))


if __name__ == "__main__":
    raise SystemExit(main())
