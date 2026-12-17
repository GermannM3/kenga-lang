"""Build file-level train/val/closed-test corpus of Kenga repository text.

Deterministic; deduplicates by content SHA-256; splits by file path hash so no
tokens from the same file cross splits. Writes corpus to minds/_kenga_lm_corpus/
(ignored working data) and manifest to docs/KENGA_LM_CORPUS_MANIFEST.json.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "minds" / "_kenga_lm_corpus"
MANIFEST = ROOT / "docs" / "KENGA_LM_CORPUS_MANIFEST.json"
CANDIDATE_GLOBS = [
    "README.md",
    "LICENSE",
    "docs/*.md",
    "examples/**/*.kenga",
    "examples/ml/*.txt",
    "kenga/**/*.kenga",
    "kenga/README.md",
    "scripts/*.py",
    "scripts/*.sh",
    "scripts/*.cmd",
]


def main():
    files = {}
    for pattern in CANDIDATE_GLOBS:
        for p in ROOT.glob(pattern):
            if not p.is_file():
                continue
            rel = p.relative_to(ROOT).as_posix()
            if rel.startswith("minds/") or "/_kenga_lm_corpus/" in rel:
                continue
            if rel.startswith("docs/KENGA_LM_POC_M1"):
                continue  # avoid self-referential corpus totals in M1 report
            raw = p.read_bytes()
            if not raw:
                continue
            digest = hashlib.sha256(raw).hexdigest()
            # deterministic content dedup: keep lexicographically first path
            prev = files.get(digest)
            if prev is None or rel < prev["path"]:
                files[digest] = {
                    "path": rel,
                    "sha256": digest,
                    "bytes": len(raw),
                    "text": raw.decode("utf-8", errors="replace").encode("ascii", errors="replace").decode("ascii"),
                }
    items = sorted(files.values(), key=lambda x: x["path"])
    splits = {"train": [], "val": [], "closed_test": []}
    manifest_files = []
    for item in items:
        bucket = int(hashlib.sha256(item["path"].encode("utf-8")).hexdigest()[:8], 16) % 10
        split = "closed_test" if bucket == 0 else ("val" if bucket == 1 else "train")
        splits[split].append(item)
        manifest_files.append({
            "path": item["path"], "bytes": item["bytes"], "sha256": item["sha256"],
            "split": split,
        })
    # guard against an unbelievably small val/test; do not rebalance based on content
    for split in ["train", "val", "closed_test"]:
        if not splits[split]:
            raise RuntimeError("empty split: " + split)
    OUT.mkdir(parents=True, exist_ok=True)
    totals = {}
    for split, items_s in splits.items():
        text = "\n\n".join(x["text"] for x in items_s)
        # normalize CRLF to LF for deterministic tokenization
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        (OUT / (split + ".txt")).write_text(text, encoding="utf-8", newline="\n")
        totals[split] = {"files": len(items_s), "chars": len(text),
                         "bytes": sum(x["bytes"] for x in items_s)}
    manifest = {
        "schema_version": 1,
        "kind": "kenga_lm_own_corpus_manifest",
        "source": "own kenga-lang repository files (docs/examples/compiler/scripts)",
        "license": "MIT (LICENSE in repository); every file belongs to this repository",
        "split_policy": "file-level deterministic path hash: hash%10==0 closed_test, ==1 val, else train; content SHA-256 dedup",
        "normalization": "non-ASCII characters/bytes replaced by '?' in M1 corpus for byte/char portability across lite and more-VM; raw repo files remain source",
        "no_cross_split_file_overlap": True,
        "totals": totals,
        "files": manifest_files,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8", newline="\n")
    print("corpus files:", len(items), "totals:", totals)
    print("manifest:", MANIFEST.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
