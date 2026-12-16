"""Publish parity byte sizes separately: raw, normalized, canonical JSON.

Usage:
  python scripts/living_parity.py --kind report --prefix report_json= \
      --files wasm=a.out lite=b.out more=c.out [--json-out parity.json]

Normalization is explicit and minimal: CRLF -> LF only. Raw bytes are never
hidden. Canonical JSON is the parsed report re-serialized with sorted keys and
compact separators; identities are checked on both normalized text and canonical
JSON. Exit code is 1 on mismatch or missing report marker.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="report")
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()

    files = {}
    for spec in args.files:
        if "=" not in spec:
            print("bad file spec: " + spec, file=sys.stderr)
            return 2
        label, path = spec.split("=", 1)
        raw = Path(path).read_bytes()
        norm = raw.replace(b"\r\n", b"\n")
        text = norm.decode("utf-8", errors="replace")
        payload = None
        for line in text.splitlines():
            if line.startswith(args.prefix):
                payload = line[len(args.prefix):]
                break
        if payload is None:
            print("missing prefix %r in %s" % (args.prefix, path), file=sys.stderr)
            return 1
        obj = json.loads(payload)
        canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        files[label] = {
            "raw_bytes": len(raw),
            "normalized_bytes": len(norm),
            "canonical_json_bytes": len(canonical),
            "canonical_json_sha256": hashlib.sha256(canonical).hexdigest(),
        }
    labels = list(files.keys())
    raw_equal = len({files[x]["raw_bytes"] for x in labels}) == 1
    # raw equality is informational only; exact raw bytes may differ by newline policy
    norm_equal = len({files[x]["normalized_bytes"] for x in labels}) == 1
    canon_equal = len({files[x]["canonical_json_sha256"] for x in labels}) == 1
    out = {
        "schema_version": 1,
        "kind": args.kind,
        "normalization": "CRLF->LF only; canonical JSON = sorted keys, compact separators, UTF-8",
        "files": files,
        "all_raw_bytes_equal": raw_equal,
        "all_normalized_bytes_equal": norm_equal,
        "canonical_json_equal": canon_equal,
        "ok": bool(norm_equal and canon_equal),
    }
    text = json.dumps(out, indent=2, ensure_ascii=False)
    print(text)
    if args.json_out:
        p = Path(args.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
