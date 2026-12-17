"""Build Kenga LM corpus v2: raw UTF-8, file-level train/val/closed-test splits (versioned).

M1 corpus manifest/splits stay untouched. Writes corpus to minds/_kenga_lm_corpus_v2/
(ignored working data), manifest docs/KENGA_LM_CORPUS_V2_MANIFEST.json, and bytes256.bin
used by Kenga byte-level BPE decode.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "minds" / "_kenga_lm_corpus_v2"
MANIFEST = ROOT / "docs" / "KENGA_LM_CORPUS_V2_MANIFEST.json"
GLOBS = [
    "README.md", "LICENSE", "docs/*.md", "examples/**/*.kenga", "examples/ml/*.txt",
    "kenga/**/*.kenga", "kenga/README.md", "scripts/*.py", "scripts/*.sh", "scripts/*.cmd",
]


def main():
    files = {}
    for pattern in GLOBS:
        for p in ROOT.glob(pattern):
            if not p.is_file():
                continue
            rel = p.relative_to(ROOT).as_posix()
            if rel.startswith("minds/") or "/_kenga_lm_corpus" in rel:
                continue
            if rel.startswith("docs/KENGA_LM_") or rel.startswith("docs/KENGA_LANGUAGE_MODEL"):
                continue  # protocols/results/manifest are not corpus text
            raw = p.read_bytes()
            if not raw:
                continue
            digest = hashlib.sha256(raw).hexdigest()
            prev = files.get(digest)
            if prev is None or rel < prev["path"]:
                files[digest] = {"path": rel, "sha256": digest, "bytes": len(raw), "raw": raw}
    items = sorted(files.values(), key=lambda x: x["path"])
    splits = {"train": [], "val": [], "closed_test": []}
    mfiles = []
    for it in items:
        bucket = int(hashlib.sha256(("v2:" + it["path"]).encode("utf-8")).hexdigest()[:8], 16) % 10
        split = "closed_test" if bucket == 0 else ("val" if bucket == 1 else "train")
        splits[split].append(it)
        mfiles.append({"path": it["path"], "bytes": it["bytes"], "sha256": it["sha256"], "split": split})
    for s in splits:
        if not splits[s]:
            raise RuntimeError("empty split " + s)
    OUT.mkdir(parents=True, exist_ok=True)
    totals = {}
    for split, its in splits.items():
        blob = b"\n\n".join(x["raw"].replace(b"\r\n", b"\n").replace(b"\r", b"\n") for x in its)
        (OUT / (split + ".txt")).write_bytes(blob)
        totals[split] = {"files": len(its), "bytes": len(blob), "utf8_chars": len(blob.decode("utf-8", errors="replace"))}
    (OUT / "bytes255.bin").write_bytes(bytes(range(1, 256)))
    manifest = {
        "schema_version": 2,
        "kind": "kenga_lm_own_corpus_manifest_v2",
        "version": "v2",
        "source": "own kenga-lang repository files (docs/examples/compiler/scripts/README/LICENSE)",
        "license": "MIT (LICENSE in repository); every file belongs to this repository",
        "normalization": "none (raw UTF-8 bytes); CRLF->LF only; M1 ASCII-normalized v1 manifest preserved separately",
        "split_policy": "file-level deterministic path hash with version prefix v2: hash('v2:'+path)%10==0 closed_test, ==1 val, else train; content SHA-256 dedup",
        "no_cross_split_file_overlap": True,
        "m1_manifest_preserved": "docs/KENGA_LM_CORPUS_MANIFEST.json",
        "totals": totals,
        "files": mfiles,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("corpus v2 files:", len(items), "totals:", totals)
    print("manifest:", MANIFEST.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
