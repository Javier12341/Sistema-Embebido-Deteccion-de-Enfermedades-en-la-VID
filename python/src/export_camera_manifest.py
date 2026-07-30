from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CAPTURE_ROOT = PROJECT_ROOT / "data" / "captures"
DEFAULT_CSV = CAPTURE_ROOT / "captures.csv"
DEFAULT_OUTPUT = (
    PROJECT_ROOT / "data" / "camera_dataset" / "camera_manifest.csv"
)
LABELS = ("bacteriana", "mildiu", "oidio", "saludables", "no_hoja")
SPLITS = ("train", "val", "test")
RATIOS = {"train": 0.70, "val": 0.15, "test": 0.15}
OUTPUT_FIELDS = [
    "capture_id",
    "relative_full_image",
    "relative_roi_image",
    "label",
    "specimen_id",
    "source_image_id",
    "is_real_leaf",
    "split",
    "lighting_profile",
    "camera_format",
    "roi_x",
    "roi_y",
    "roi_width",
    "roi_height",
    "sensor_settings",
    "firmware_version",
    "model_sha256",
    "notes",
]


def choose_split(
    group_size: int,
    current: dict[str, int],
    targets: dict[str, float],
    rng: random.Random,
) -> str:
    candidates = list(SPLITS)
    rng.shuffle(candidates)

    def score(split: str) -> float:
        simulated = dict(current)
        simulated[split] += group_size
        return sum(
            ((simulated[name] - targets[name]) / max(targets[name], 1.0)) ** 2
            for name in SPLITS
        )

    return min(candidates, key=score)


def assign_group_splits(
    rows: list[dict[str, str]],
    seed: int,
) -> dict[str, str]:
    rng = random.Random(seed)
    assignments: dict[str, str] = {}
    for label in LABELS:
        groups: dict[str, int] = Counter(
            row["_group"] for row in rows if row["etiqueta_real"] == label
        )
        ordered = list(groups.items())
        rng.shuffle(ordered)
        ordered.sort(key=lambda item: item[1], reverse=True)
        total = sum(groups.values())
        targets = {name: total * ratio for name, ratio in RATIOS.items()}
        current = {name: 0 for name in SPLITS}
        for split, (group, size) in zip(SPLITS, ordered[: len(SPLITS)]):
            assignments[group] = split
            current[split] += size
        for group, size in ordered[len(SPLITS) :]:
            split = choose_split(size, current, targets, rng)
            assignments[group] = split
            current[split] += size
    return assignments


def project_relative_capture_path(value: str) -> str:
    path = Path(value)
    if path.is_absolute():
        return str(path)
    return str(Path("data") / "captures" / path)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Exporta capturas etiquetadas a un manifiesto sin fuga entre "
            "fotografias u hojas de origen."
        )
    )
    parser.add_argument("--captures-csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Reemplaza el manifiesto de camara existente.",
    )
    args = parser.parse_args()

    if args.output.exists() and not args.replace:
        raise FileExistsError(
            f"Ya existe {args.output}. Use --replace de forma explicita."
        )
    if not args.captures_csv.exists():
        raise FileNotFoundError(args.captures_csv)
    with args.captures_csv.open(
        "r", encoding="utf-8-sig", newline=""
    ) as handle:
        source_rows = list(csv.DictReader(handle))

    unique: dict[str, dict[str, str]] = {}
    group_labels: dict[str, set[str]] = defaultdict(set)
    skipped_missing_group = 0
    skipped_duplicates = 0
    for row in source_rows:
        label = row.get("etiqueta_real", "").strip()
        if label not in LABELS:
            continue
        group = (
            row.get("specimen_id", "").strip()
            or row.get("source_image_id", "").strip()
        )
        if not group:
            skipped_missing_group += 1
            continue
        key = (
            row.get("fnv1a_roi_rgb565", "").strip()
            or row.get("fnv1a_rgb565", "").strip()
            or row.get("frame_id", "").strip()
        )
        if not key:
            continue
        row["_group"] = group
        if key in unique:
            if unique[key]["etiqueta_real"] != label:
                raise ValueError(
                    f"El mismo fotograma {key} tiene etiquetas distintas."
                )
            skipped_duplicates += 1
            continue
        unique[key] = row
        group_labels[group].add(label)

    inconsistent = {
        group: labels for group, labels in group_labels.items() if len(labels) > 1
    }
    if inconsistent:
        raise ValueError(
            f"Hay {len(inconsistent)} specimen/source IDs con varias etiquetas."
        )
    rows = list(unique.values())
    if not rows:
        raise RuntimeError(
            "No hay capturas elegibles. Etiquete y complete specimen_id o "
            "source_image_id desde la interfaz."
        )

    assignments = assign_group_splits(rows, args.seed)
    exported: list[dict[str, str]] = []
    for row in rows:
        full = row.get("archivo", "")
        roi = row.get("archivo_roi", "") or full
        source = row.get("fuente", "").strip().lower()
        capture_id = Path(roi).stem or f"frame_{row.get('frame_id', '')}"
        exported.append(
            {
                "capture_id": capture_id,
                "relative_full_image": project_relative_capture_path(full),
                "relative_roi_image": project_relative_capture_path(roi),
                "label": row["etiqueta_real"],
                "specimen_id": row.get("specimen_id", "").strip(),
                "source_image_id": row.get("source_image_id", "").strip(),
                "is_real_leaf": (
                    "si"
                    if source in {"real", "hoja_real", "campo"}
                    else "no"
                ),
                "split": assignments[row["_group"]],
                "lighting_profile": "",
                "camera_format": row.get("camera_format", "RGB565-LE"),
                "roi_x": row.get("roi_x", ""),
                "roi_y": row.get("roi_y", ""),
                "roi_width": row.get("roi_width", ""),
                "roi_height": row.get("roi_height", ""),
                "sensor_settings": row.get("sensor_settings", ""),
                "firmware_version": row.get("firmware_version", ""),
                "model_sha256": row.get("model_sha256", ""),
                "notes": row.get("notas", ""),
            }
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        writer.writerows(exported)

    independent = Counter()
    for group, labels in group_labels.items():
        independent[next(iter(labels))] += 1
    split_counts = Counter((row["split"], row["label"]) for row in exported)
    summary = {
        "source_rows": len(source_rows),
        "unique_exported_frames": len(exported),
        "exact_or_frame_duplicates_skipped": skipped_duplicates,
        "rows_skipped_without_specimen_or_source": skipped_missing_group,
        "independent_groups_by_label": dict(independent),
        "split_counts": {
            f"{split}/{label}": split_counts[(split, label)]
            for split in SPLITS
            for label in LABELS
        },
        "seed": args.seed,
        "output": str(args.output),
    }
    summary_path = args.output.with_suffix(".summary.json")
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
