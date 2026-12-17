"""Stage 5.6 runner: pilot (validation-only) + sharded extended research + four-field parity."""
import argparse
import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from general_v3_common import (  # noqa: E402
    NORMALIZATION, ROOT, canonical_json_bytes, emit_wasm, extract_report,
    normalize_bytes, parse_seeds, render_source_v3, run_runtime, single_parity,
)

EXPERIMENT = "kenga_general_agent_stage5_6_experience_intelligence"


def chunks(seq, size):
    for i in range(0, len(seq), size):
        yield seq[i:i + size]


def validate_report(rep, expected_seeds, mode):
    if rep.get("status") != "ok" or rep.get("experiment") != EXPERIMENT:
        raise RuntimeError("unexpected v3 report status/experiment")
    want_mode = "pilot_validation_split5" if mode == "pilot" else "final_closed_split3"
    want_split = 5 if mode == "pilot" else 3
    if rep.get("mode") != want_mode or rep.get("eval_split") != want_split:
        raise RuntimeError("unexpected v3 report mode/split: %s/%s" % (rep.get("mode"), rep.get("eval_split")))
    if rep.get("eval_seeds") != expected_seeds:
        raise RuntimeError("v3 eval_seeds mismatch")
    n = len(expected_seeds)
    if len(rep["memory_value"]["runs"]) != n * 8:
        raise RuntimeError("v3 memory_value run count mismatch")
    if len(rep["experience_selection"]["runs"]) != n * 5:
        raise RuntimeError("v3 experience_selection run count mismatch")
    if len(rep["capacity_efficiency"]["runs"]) != n * 4:
        raise RuntimeError("v3 capacity_efficiency run count mismatch")
    all_runs = (rep["memory_value"]["runs"] + rep["experience_selection"]["runs"] +
                rep["capacity_efficiency"]["runs"])
    if any(r.get("within_memory_budget") != 1 for r in all_runs):
        raise RuntimeError("v3 memory budget exceeded in some run")
    if any(r.get("restore_ok") != 1 for r in all_runs):
        raise RuntimeError("v3 snapshot restore check failed")
    expected_steps = 5 * 24
    if any(r.get("steps") != expected_steps for r in all_runs):
        raise RuntimeError("v3 equal step budget violated")


def run_process_bundle(src_path, tmpdir, tag, expected_seeds, mode):
    hex_path = Path(tmpdir) / (tag + ".hex")
    emit = emit_wasm(src_path, hex_path)
    outputs = {}
    meta = {"emit_ms": emit["emit_ms"], "runtimes": {}}
    for rt in ["wasm", "lite", "more"]:
        r = run_runtime(rt, src_path, hex_path)
        if r["exit"] != 0:
            raise RuntimeError("%s %s failed exit=%d: %s" %
                               (tag, rt, r["exit"], r["stderr"].decode(errors="replace")[:400]))
        outputs[rt] = r["stdout"]
        meta["runtimes"][rt] = {"wall_ms": r["wall_ms"], "bytes": len(r["stdout"])}
    rep = extract_report(outputs["lite"])
    validate_report(rep, expected_seeds, mode)
    par = single_parity(outputs)
    par["tag"] = tag
    if not par["ok"]:
        raise RuntimeError("v3 parity mismatch in %s: %s" % (tag, json.dumps(par["checks"])))
    return {
        "outputs": outputs,
        "reports": {env: extract_report(out) for env, out in outputs.items()},
        "parity": par,
        "meta": meta,
    }


def merge_extended(shards, pilot_report, seeds, shard_size):
    envs = ["wasm", "lite", "more"]
    combined_by_env = {}
    for env in envs:
        rs = [b["reports"][env] for b in shards]
        base = copy.deepcopy(rs[0])
        base["config_flags"] = {
            "run_pilot": 0, "run_final": 1, "sharded_execution": True,
            "shards": len(rs), "seeds_per_shard": shard_size,
            "pilot_validation_included": True,
        }
        base["eval_seeds"] = seeds
        base["sharding"] = {
            "reason": "fixed 512 MiB WASM bump heap is not freed between seeds",
            "shards": len(rs),
            "seeds_per_shard": shard_size,
            "seed_chunks": [list(x) for x in chunks(seeds, shard_size)],
            "same_algorithm_single_source": True,
            "only_config_literals_replaced": True,
        }
        base["memory_value"]["runs"] = [r for rep in rs for r in rep["memory_value"]["runs"]]
        base["experience_selection"]["runs"] = [r for rep in rs for r in rep["experience_selection"]["runs"]]
        base["capacity_efficiency"]["runs"] = [r for rep in rs for r in rep["capacity_efficiency"]["runs"]]
        base["pilot_validation"] = {
            "mode": pilot_report.get("mode"),
            "eval_split": pilot_report.get("eval_split"),
            "eval_seeds": pilot_report.get("eval_seeds"),
            "memory_value": copy.deepcopy(pilot_report["memory_value"]),
            "experience_selection": copy.deepcopy(pilot_report["experience_selection"]),
            "capacity_efficiency": copy.deepcopy(pilot_report["capacity_efficiency"]),
            "note": "pilot uses split5 validation only; closed split3 never read for pilot",
        }
        if len(base["memory_value"]["runs"]) != len(seeds) * 8:
            raise RuntimeError("merged memory_value count mismatch")
        if len(base["experience_selection"]["runs"]) != len(seeds) * 5:
            raise RuntimeError("merged experience_selection count mismatch")
        if len(base["capacity_efficiency"]["runs"]) != len(seeds) * 4:
            raise RuntimeError("merged capacity_efficiency count mismatch")
        combined_by_env[env] = base
    return combined_by_env


def combined_parity(bundles, combined_by_env):
    envs = ["wasm", "lite", "more"]
    files = {}
    canonical = {}
    norm_concat = {}
    for env in envs:
        raws = [b["outputs"][env] for b in bundles]
        norm = b"".join(normalize_bytes(x) for x in raws)
        canon = canonical_json_bytes(combined_by_env[env])
        files[env] = {
            "raw_bytes": sum(len(x) for x in raws),
            "normalized_bytes": len(norm),
            "canonical_json_bytes": len(canon),
            "canonical_sha256": hashlib.sha256(canon).hexdigest(),
        }
        canonical[env] = canon
        norm_concat[env] = norm
    first = envs[0]
    checks = {
        "canonical_json_lengths_equal": len({files[e]["canonical_json_bytes"] for e in envs}) == 1,
        "canonical_sha256_equal": len({files[e]["canonical_sha256"] for e in envs}) == 1,
        "canonical_json_content_equal": all(canonical[e] == canonical[first] for e in envs),
        "normalized_content_equal": all(norm_concat[e] == norm_concat[first] for e in envs),
        "per_process_parity_equal": all(b["parity"]["ok"] for b in bundles),
        "raw_bytes_preserved_in_report": True,
    }
    return {
        "schema_version": 1,
        "kind": "general_agent_v3_full_report",
        "normalization": NORMALIZATION,
        "files": files,
        "checks": checks,
        "process_count": len(bundles),
        "note": "raw/normalized bytes are totals over pilot+shards in fixed order; canonical JSON is merged report; four fields per environment independent",
        "ok": bool(all(checks.values())),
    }


def run_pilot(tmpdir):
    seeds = [501, 502, 503]
    src = Path(tmpdir) / "general_v3_pilot.kenga"
    src.write_text(render_source_v3("pilot", seeds=seeds), encoding="utf-8", newline="\n")
    return run_process_bundle(src, tmpdir, "pilot", seeds, "pilot")


def run_extended(seeds, shard_size, tmpdir, pilot_bundle=None):
    if pilot_bundle is None:
        pilot_bundle = run_pilot(tmpdir)
    all_bundles = [pilot_bundle]
    shard_parities = []
    shards = []
    for ci, chunk in enumerate(chunks(seeds, shard_size)):
        src = Path(tmpdir) / ("general_v3_shard_%02d.kenga" % ci)
        src.write_text(render_source_v3("extended", seeds=chunk), encoding="utf-8", newline="\n")
        b = run_process_bundle(src, tmpdir, "shard_%02d" % ci, chunk, "extended")
        all_bundles.append(b)
        shards.append(b)
        shard_parities.append({
            "tag": b["parity"]["tag"], "seeds": chunk,
            "files": b["parity"]["files"], "ok": b["parity"]["ok"],
        })
    pilot_rep = pilot_bundle["reports"]["lite"]
    combined_by_env = merge_extended(shards, pilot_rep, seeds, shard_size)
    par = combined_parity(all_bundles, combined_by_env)
    par["kind"] = "general_agent_v3_extended"
    par["shards"] = shard_parities
    par["pilot_files"] = pilot_bundle["parity"]["files"]
    par["pilot_ok"] = pilot_bundle["parity"]["ok"]
    if not par["ok"]:
        raise RuntimeError("v3 combined parity failed: " + json.dumps(par["checks"]))
    return {
        "parity": par, "combined": combined_by_env, "pilot": pilot_bundle,
        "bundles": all_bundles, "shard_parities": shard_parities,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["pilot", "extended"], required=True)
    ap.add_argument("--seeds", default="501-520")
    ap.add_argument("--shard-size", type=int, default=2)
    ap.add_argument("--report-out", default=None)
    ap.add_argument("--parity-out", default=None)
    args = ap.parse_args()
    seeds = parse_seeds(args.seeds)
    with tempfile.TemporaryDirectory() as td:
        if args.mode == "pilot":
            b = run_pilot(td)
            par = b["parity"]
            par["kind"] = "general_agent_v3_pilot"
            report = b["reports"]["lite"]
        else:
            res = run_extended(seeds, args.shard_size, td)
            par = res["parity"]
            report = res["combined"]["lite"]
    text = json.dumps(par, indent=2, ensure_ascii=False)
    print(text)
    if args.parity_out:
        p = Path(args.parity_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8", newline="\n")
    if args.report_out:
        p = Path(args.report_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report, separators=(",", ":"), ensure_ascii=False) + "\n",
                     encoding="utf-8", newline="\n")
    return 0 if par["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
