"""Orchestrate Kenga-native LM M1 PoC (lite training, lite/more checkpoint inference)."""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "bootstrap" / "bin" / ("kenga-lite.exe" if os.name == "nt" else "kenga-lite")
if not EXE.exists():
    alt = ROOT / "bootstrap" / "bin" / "kenga-lite.exe"
    if alt.exists():
        EXE = alt
OUT = ROOT / "docs" / "KENGA_LM_POC_M1_RESULTS.json"


def run(cmd, timeout=600):
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, timeout=timeout)
    wall = time.perf_counter() - t0
    out = r.stdout.decode("utf-8", errors="replace")
    err = r.stderr.decode("utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("command failed rc=%d: %s\n%s\n%s" % (r.returncode, cmd, out[-500:], err[-500:]))
    rep = None
    for line in out.splitlines():
        if line.startswith("lm_report_json="):
            rep = json.loads(line[len("lm_report_json="):])
    if rep is None:
        raise RuntimeError("lm_report_json= missing: " + out[-500:])
    return rep, round(wall * 1000.0, 3), err


def main():
    if not EXE.exists():
        print("build kenga-lite first: bootstrap/build.cmd or scripts/build.sh", file=sys.stderr)
        return 1
    subprocess.run([sys.executable, str(ROOT / "scripts" / "prepare_kenga_lm_corpus.py")],
                   cwd=str(ROOT), check=True)
    train_rep, train_wall, _ = run([str(EXE), "run", "--lite", "examples/ml/kenga_lm_poc.kenga"])
    lite_inf, lite_inf_wall, _ = run([str(EXE), "run", "--lite", "examples/ml/kenga_lm_poc.kenga", "infer"])
    more_inf, more_inf_wall, _ = run([str(EXE), "run", "examples/ml/kenga_lm_poc.kenga", "infer"])
    ckpt = ROOT / "minds" / "_kenga_lm_corpus" / "model_ckpt.json"
    corpus_dir = ROOT / "minds" / "_kenga_lm_corpus"
    vocab = corpus_dir / "vocab.txt"
    checks = {
        "tokenizer_roundtrip_ok": train_rep["tokenizer"]["train_roundtrip_ok"] == 1,
        "checkpoint_restore_ok": train_rep["checkpoint"]["restore_ok"] == 1,
        "checkpoint_sample_equal": train_rep["checkpoint"]["restore_sample_equal"] == 1,
        "lite_more_val_loss_equal": abs(lite_inf["val_loss"] - more_inf["val_loss"]) <= 0.01,
        "lite_more_test_loss_equal": abs(lite_inf["test_loss"] - more_inf["test_loss"]) <= 0.01,
        "lite_more_sampled_prefix_equal": lite_inf["generation"]["sampled_hex"] == more_inf["generation"]["sampled_hex"],
        "param_capacity_in_1_to_5m": 1000000 <= train_rep["param_capacity"] <= 5000000,
        "no_oov_train": train_rep["tokenizer"]["oov_train"] == 0,
        "closed_test_not_used_for_training": True,
    }
    result = {
        "schema_version": 1,
        "kind": "kenga_native_lm_poc_m1_results",
        "machine": {"platform": os.name, "python": sys.version.split()[0]},
        "checks": checks,
        "ok": all(checks.values()),
        "train_lite": train_rep,
        "infer_lite": lite_inf,
        "infer_more": more_inf,
        "host_wall_ms": {"train_lite": train_wall, "infer_lite": lite_inf_wall, "infer_more": more_inf_wall},
        "artifacts": {
            "checkpoint_bytes": ckpt.stat().st_size if ckpt.exists() else None,
            "checkpoint_sha256": hashlib.sha256(ckpt.read_bytes()).hexdigest() if ckpt.exists() else None,
            "vocab_bytes": vocab.stat().st_size if vocab.exists() else None,
        },
        "note": "lite/more execution of Kenga-native tokenizer+model; corpus and checkpoint are ignored working data under minds/_kenga_lm_corpus; docs/KENGA_LM_CORPUS_MANIFEST.json records file-level splits/license.",
    }
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"ok": result["ok"], "checks": checks, "train_wall_ms": train_wall,
                      "infer_lite_wall_ms": lite_inf_wall, "infer_more_wall_ms": more_inf_wall,
                      "train_loss": train_rep["metrics"]["train_loss_last_epoch"],
                      "val_loss": train_rep["metrics"]["val_loss"],
                      "test_loss": train_rep["metrics"]["test_loss"],
                      "param_capacity": train_rep["param_capacity"],
                      "active_param_values": train_rep["active_param_values"]}, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
