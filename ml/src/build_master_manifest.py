from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold


LABELS = ["bacteriana", "mildiu", "oidio", "saludables", "no_hoja"]
IPHONE_REVIEW_HOLDOUT = {"IPH-O03", "IPH-O04"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def old_samples(root: Path, manifest: Path) -> list[dict[str, object]]:
    samples: list[dict[str, object]] = []
    for index, row in enumerate(read_csv(manifest), start=1):
        path = root / row["clean_path"]
        samples.append(
            {
                "sample_id": f"LEG-{index:05d}",
                "domain": "legacy",
                "source_device": "dataset_original",
                "label": row["label"],
                "path": str(path.resolve()),
                "sha256": "",
                "group_id": f"legacy::{row['group_id']}",
                "specimen_id": row["group_id"],
                "quality_valid": "yes",
                "quality_reasons": "",
                "source_status": "clean_grouped",
                "legacy_split": row["split"],
                "evaluation_role": "cross_validation",
                "fold": -1,
            }
        )
    return samples


def multicamera_samples(
    root: Path,
    manifest: Path,
) -> list[dict[str, object]]:
    dataset_root = manifest.parents[1]
    samples: list[dict[str, object]] = []
    for row in read_csv(manifest):
        if row.get("include", "").strip().lower() != "yes":
            continue
        group = row["split_group_id"]
        holdout = (
            row["source_device"] == "iphone_13" and group in IPHONE_REVIEW_HOLDOUT
        )
        path = dataset_root / row["dataset_path"]
        samples.append(
            {
                "sample_id": row["image_id"],
                "domain": "multicamera",
                "source_device": row["source_device"],
                "label": row["label"],
                "path": str(path.resolve()),
                "sha256": row["sha256"],
                "group_id": f"multicamera::{group}",
                "specimen_id": row["canonical_specimen_id"],
                "quality_valid": row["quality_valid"],
                "quality_reasons": row["quality_reasons"],
                "source_status": row["status"],
                "legacy_split": "",
                "evaluation_role": (
                    "iphone_review_holdout" if holdout else "cross_validation"
                ),
                "fold": -1,
            }
        )
    return samples


def assign_grouped_folds(
    samples: list[dict[str, object]],
    folds: int,
    seed: int,
) -> None:
    eligible = [
        sample
        for sample in samples
        if sample["evaluation_role"] == "cross_validation"
    ]
    for domain in ("legacy", "multicamera"):
        subset = [sample for sample in eligible if sample["domain"] == domain]
        labels = np.asarray([LABELS.index(str(sample["label"])) for sample in subset])
        groups = np.asarray([str(sample["group_id"]) for sample in subset])
        splitter = StratifiedGroupKFold(
            n_splits=folds,
            shuffle=True,
            random_state=seed,
        )
        placeholder = np.zeros(len(subset), dtype=np.uint8)
        for fold, (_, validation_indices) in enumerate(
            splitter.split(placeholder, labels, groups)
        ):
            for index in validation_indices:
                subset[int(index)]["fold"] = fold


def validate(samples: list[dict[str, object]], verify_hashes: bool) -> dict:
    missing: list[str] = []
    bad_hashes: list[str] = []
    group_folds: dict[str, set[int]] = defaultdict(set)
    for sample in samples:
        path = Path(str(sample["path"]))
        if not path.is_file():
            missing.append(str(path))
            continue
        expected = str(sample["sha256"])
        if verify_hashes and expected and sha256_file(path).lower() != expected.lower():
            bad_hashes.append(str(path))
        if int(sample["fold"]) >= 0:
            group_folds[str(sample["group_id"])].add(int(sample["fold"]))
    leaking = {
        group: sorted(folds)
        for group, folds in group_folds.items()
        if len(folds) != 1
    }
    if missing or bad_hashes or leaking:
        raise RuntimeError(
            json.dumps(
                {
                    "missing": missing[:20],
                    "bad_hashes": bad_hashes[:20],
                    "group_leakage": leaking,
                },
                indent=2,
            )
        )
    counts = Counter(
        (
            str(sample["domain"]),
            str(sample["source_device"]),
            str(sample["label"]),
            str(sample["evaluation_role"]),
        )
        for sample in samples
    )
    return {
        "sample_count": len(samples),
        "unique_groups": len({str(sample["group_id"]) for sample in samples}),
        "counts": [
            {
                "domain": key[0],
                "source_device": key[1],
                "label": key[2],
                "evaluation_role": key[3],
                "count": value,
            }
            for key, value in sorted(counts.items())
        ],
    }


def write_csv(path: Path, samples: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(samples[0])
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(samples)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Construye el manifiesto maestro sin copiar imagenes."
    )
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--verify-hashes", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    root = args.root.resolve()
    old_manifest = root / "results" / "dataset" / "manifest_grouped_splits.csv"
    camera_manifest = (
        root
        / "data"
        / "multicamera_v1"
        / "manifests"
        / "multicamera_manifest.csv"
    )
    output = args.output or (
        root
        / "data"
        / "multicamera_v1"
        / "manifests"
        / "master_manifest_v1.csv"
    )
    samples = old_samples(root, old_manifest)
    samples.extend(multicamera_samples(root, camera_manifest))
    assign_grouped_folds(samples, args.folds, args.seed)
    summary = validate(samples, args.verify_hashes)
    write_csv(output, samples)
    summary.update(
        {
            "schema_version": 1,
            "folds": args.folds,
            "seed": args.seed,
            "manifest": str(output),
            "manifest_sha256": sha256_file(output),
            "review_holdout_groups": sorted(IPHONE_REVIEW_HOLDOUT),
        }
    )
    summary_path = output.with_suffix(".summary.json")
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=True),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
