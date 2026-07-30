from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from collections import defaultdict
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate multicamera_v1.")
    parser.add_argument("dataset", type=Path)
    args = parser.parse_args()
    root = args.dataset.resolve()
    manifest = root / "manifests" / "multicamera_manifest.csv"
    errors: list[str] = []

    if not manifest.exists():
        print(f"ERROR: missing manifest: {manifest}")
        return 1

    with manifest.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    image_ids = [row["image_id"] for row in rows]
    if len(image_ids) != len(set(image_ids)):
        errors.append("image_id is not unique")

    groups: dict[str, list[dict]] = defaultdict(list)
    included_hashes: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row in rows:
        groups[row["split_group_id"]].append(row)
        path = root / Path(row["dataset_path"])
        if not path.exists():
            errors.append(f"missing dataset file for {row['image_id']}: {path}")
            continue
        actual_hash = sha256_file(path)
        if actual_hash != row["sha256"]:
            errors.append(
                f"hash mismatch for {row['image_id']}: {actual_hash} != {row['sha256']}"
            )
        if row["include"] == "yes":
            included_hashes[(row["source_device"], row["sha256"])].append(
                row["image_id"]
            )

    for group_id, group in groups.items():
        labels = {row["label"] for row in group}
        if len(labels) != 1:
            errors.append(
                f"split group {group_id} contains conflicting labels: {sorted(labels)}"
            )

    for key, duplicates in included_hashes.items():
        if len(duplicates) > 1:
            errors.append(f"included exact duplicate {key}: {duplicates}")

    expected = {
        "rows": 545,
        "included": 544,
        "esp32_s3_eye": 282,
        "iphone_13": 263,
    }
    actual = {
        "rows": len(rows),
        "included": sum(row["include"] == "yes" for row in rows),
        "esp32_s3_eye": sum(
            row["source_device"] == "esp32_s3_eye" for row in rows
        ),
        "iphone_13": sum(row["source_device"] == "iphone_13" for row in rows),
    }
    for key, value in expected.items():
        if actual[key] != value:
            errors.append(f"{key}: expected {value}, found {actual[key]}")

    if errors:
        print("VALIDATION FAILED")
        for error in errors:
            print(f"- {error}")
        return 1

    print("VALIDATION PASSED")
    print(f"- rows: {actual['rows']}")
    print(f"- included: {actual['included']}")
    print(f"- split groups: {len(groups)}")
    print(f"- files and SHA-256 hashes: OK")
    print(f"- included exact duplicates: 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
