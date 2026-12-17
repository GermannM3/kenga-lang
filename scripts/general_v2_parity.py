"""Stage 5.5 four-field parity reporter (raw/normalized/canonical/SHA-256).

Usage:
  python scripts/general_v2_parity.py --kind general_v2_smoke --prefix report_json= \
      --files wasm=a.out lite=b.out more=c.out [--json-out parity.json]

Normalization is explicit and minimal: CRLF->LF only. Raw bytes are never hidden.
Checks equality of canonical JSON length, SHA-256 and content across all given
environments, plus normalized content. Historical Stage 4/4.1 reports are not touched.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from general_v2_common import NORMALIZATION, canonical_json_bytes, extract_report, normalize_bytes  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="general_v2_report")
    ap.add_argument("--prefix", default="report_json=")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--files", nargs="+", required=True)
    args = ap.parse_args()
    outputs = {}
    for spec in args.files:
        if "=" not in spec:
            print("bad file spec: " + spec, file=sys.stderr)
            return 2
        label, path = spec.split("=", 1)
        outputs[label] = Path(path).read_bytes()
    try:
        from general_v2_common import single_parity
        result = single_parity(outputs)
    except Exception as e:
        print("parity failed: " + str(e), file=sys.stderr)
        return 1
    result["kind"] = args.kind
    result["prefix"] = args.prefix
    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.json_out:
        p = Path(args.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
