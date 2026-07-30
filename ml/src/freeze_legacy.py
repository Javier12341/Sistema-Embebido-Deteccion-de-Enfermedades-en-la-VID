from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


LEGACY_FILES = [
    "models/grape_leaf_mobilenetv2_int8.tflite",
    "models/grape_leaf_mobilenetv2_float32.tflite",
    "models/best_initial_model.keras",
    "models/best_finetuned_model.keras",
    "models/final_model.keras",
    "models/inference_model.keras",
]


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest().upper()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--copy", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    destination = root / "baselines" / "legacy_v1"
    destination.mkdir(parents=True, exist_ok=True)
    records = []
    for relative in LEGACY_FILES:
        source = root / relative
        if not source.is_file():
            continue
        record = {
            "source": relative,
            "size_bytes": source.stat().st_size,
            "sha256": digest(source),
        }
        if args.copy:
            target = destination / "models" / source.name
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copy2(source, target)
            record["snapshot"] = str(target.relative_to(root)).replace("\\", "/")
        records.append(record)
    payload = {
        "baseline_id": "legacy_v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "immutable_by_policy": True,
        "files": records,
    }
    manifest = destination / "manifest.json"
    manifest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
