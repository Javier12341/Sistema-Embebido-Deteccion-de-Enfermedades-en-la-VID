from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = PROJECT_ROOT / "results" / "dataset"
DEFAULT_MANIFEST = REPORTS_DIR / "manifest_clean_dataset.csv"
DEFAULT_OUTPUT = REPORTS_DIR / "near_duplicate_candidates.csv"
DEFAULT_SUMMARY = REPORTS_DIR / "near_duplicate_summary.json"


def resolve_project_path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def difference_hash(path: Path, size: int = 8) -> int:
    image = Image.open(path).convert("L").resize(
        (size + 1, size), Image.Resampling.LANCZOS
    )
    pixels = np.asarray(image)
    bits = pixels[:, :-1] > pixels[:, 1:]
    value = 0
    for bit in bits.reshape(-1):
        value = (value << 1) | int(bit)
    return value


def audit(manifest_path: Path, threshold: int) -> pd.DataFrame:
    manifest = pd.read_csv(manifest_path)
    records = []
    for row in manifest.itertuples(index=False):
        records.append(
            {
                "split": row.split,
                "label": row.label,
                "clean_path": row.clean_path,
                "original_path": row.original_path,
                "hash": difference_hash(resolve_project_path(row.clean_path)),
            }
        )

    candidates = []
    for label in sorted(manifest["label"].unique()):
        class_records = [record for record in records if record["label"] == label]
        for index, first in enumerate(class_records):
            for second in class_records[index + 1 :]:
                if first["split"] == second["split"]:
                    continue
                distance = (first["hash"] ^ second["hash"]).bit_count()
                if distance <= threshold:
                    candidates.append(
                        {
                            "label": label,
                            "split_a": first["split"],
                            "split_b": second["split"],
                            "hamming_distance": distance,
                            "clean_path_a": first["clean_path"],
                            "clean_path_b": second["clean_path"],
                            "original_path_a": first["original_path"],
                            "original_path_b": second["original_path"],
                        }
                    )
    return pd.DataFrame(candidates)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Detectar candidatos a casi duplicados entre splits."
    )
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--threshold", type=int, default=2)
    args = parser.parse_args()

    candidates = audit(args.manifest, args.threshold)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    candidates.to_csv(args.output, index=False, encoding="utf-8-sig")

    affected = set(candidates.get("clean_path_a", [])) | set(
        candidates.get("clean_path_b", [])
    )
    by_class = (
        candidates.groupby("label").size().to_dict()
        if not candidates.empty
        else {}
    )
    summary = {
        "method": "difference hash 64-bit",
        "hamming_threshold": args.threshold,
        "cross_split_candidate_pairs": int(len(candidates)),
        "affected_unique_images": len(affected),
        "candidate_pairs_by_class": {
            label: int(count) for label, count in by_class.items()
        },
        "interpretation": (
            "Son candidatos para revision, no duplicados confirmados automaticamente."
        ),
    }
    args.summary.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

