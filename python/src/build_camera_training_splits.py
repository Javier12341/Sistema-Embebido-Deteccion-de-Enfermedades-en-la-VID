from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASE = PROJECT_ROOT / "data" / "grouped_splits"
DEFAULT_MANIFEST = (
    PROJECT_ROOT / "data" / "camera_dataset" / "camera_manifest.csv"
)
DEFAULT_CAMERA_ROOT = PROJECT_ROOT
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "training_5class"
SPLITS = ("train", "val", "test")
LABELS = ("bacteriana", "mildiu", "oidio", "saludables", "no_hoja")


def image_files(directory: Path):
    extensions = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    return (
        path
        for path in sorted(directory.rglob("*"))
        if path.is_file() and path.suffix.lower() in extensions
    )


def content_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_camera_path(root: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def load_camera_rows(
    manifest_path: Path,
    camera_root: Path,
) -> tuple[list[dict[str, str]], dict[str, int]]:
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"No existe el manifiesto de camara: {manifest_path}"
        )
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    required = {
        "capture_id",
        "relative_roi_image",
        "label",
        "specimen_id",
        "source_image_id",
        "split",
    }
    if not rows:
        raise ValueError("El manifiesto de camara no contiene filas.")
    missing = required - set(rows[0])
    if missing:
        raise ValueError(f"Faltan columnas: {sorted(missing)}")

    group_splits: dict[str, set[str]] = defaultdict(set)
    group_labels: dict[str, set[str]] = defaultdict(set)
    unique_hashes: dict[str, dict[str, str]] = {}
    skipped_exact_duplicates = 0

    for row in rows:
        label = row["label"].strip()
        split = row["split"].strip()
        if label not in LABELS:
            raise ValueError(
                f"Etiqueta no valida en {row.get('capture_id')}: {label}"
            )
        if split not in SPLITS:
            raise ValueError(
                f"Split no valido en {row.get('capture_id')}: {split}"
            )
        group = row["specimen_id"].strip() or row["source_image_id"].strip()
        if not group:
            raise ValueError(
                f"{row.get('capture_id')} no tiene specimen_id ni source_image_id."
            )
        image_path = resolve_camera_path(
            camera_root, row["relative_roi_image"].strip()
        )
        if not image_path.exists():
            raise FileNotFoundError(f"No existe el ROI: {image_path}")
        row["_path"] = str(image_path)
        row["_group"] = group
        digest = content_sha256(image_path)
        if digest in unique_hashes:
            previous = unique_hashes[digest]
            if previous["split"] != split or previous["label"] != label:
                raise ValueError(
                    "Una imagen exacta aparece con etiquetas o splits distintos: "
                    f"{previous.get('capture_id')} y {row.get('capture_id')}"
                )
            skipped_exact_duplicates += 1
            continue
        unique_hashes[digest] = row
        group_splits[group].add(split)
        group_labels[group].add(label)

    leaking = {
        group: values for group, values in group_splits.items() if len(values) > 1
    }
    if leaking:
        raise ValueError(
            f"Hay {len(leaking)} specimen/source IDs presentes en varios splits."
        )
    inconsistent = {
        group: values for group, values in group_labels.items() if len(values) > 1
    }
    if inconsistent:
        raise ValueError(
            f"Hay {len(inconsistent)} specimen/source IDs con etiquetas distintas."
        )
    return list(unique_hashes.values()), {
        "exact_duplicates_skipped": skipped_exact_duplicates,
        "independent_groups": len(group_splits),
    }


def validate_output(output: Path) -> None:
    resolved = output.resolve()
    data_root = (PROJECT_ROOT / "data").resolve()
    if data_root not in resolved.parents:
        raise ValueError(f"El destino debe estar dentro de {data_root}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Combina los splits agrupados de cuatro clases con capturas de "
            "camara y crea un dataset experimental de cinco clases."
        )
    )
    parser.add_argument("--base-dir", type=Path, default=DEFAULT_BASE)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--camera-root", type=Path, default=DEFAULT_CAMERA_ROOT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--allow-incomplete",
        action="store_true",
        help="Permite materializar antes de reunir 30 grupos por clase.",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Reemplaza solo data/training_5class si ya existe.",
    )
    args = parser.parse_args()

    validate_output(args.output_dir)
    if not args.base_dir.exists():
        raise FileNotFoundError(
            f"No existe {args.base_dir}; materialice primero grouped_splits."
        )

    camera_rows, audit = load_camera_rows(args.manifest, args.camera_root)
    groups_by_label: dict[str, set[str]] = defaultdict(set)
    for row in camera_rows:
        groups_by_label[row["label"]].add(row["_group"])
    independent_counts = {
        label: len(groups_by_label[label]) for label in LABELS
    }
    insufficient = {
        label: count
        for label, count in independent_counts.items()
        if count < 30
    }
    if insufficient and not args.allow_incomplete:
        raise RuntimeError(
            "Piloto incompleto: se requieren 30 specimen/source IDs por clase. "
            f"Conteos: {insufficient}"
        )

    if args.output_dir.exists():
        if not args.replace:
            raise FileExistsError(
                f"Ya existe {args.output_dir}. Use --replace de forma explicita."
            )
        shutil.rmtree(args.output_dir)

    copied = Counter()
    for split in SPLITS:
        for label in LABELS[:-1]:
            source_dir = args.base_dir / split / label
            if not source_dir.exists():
                raise FileNotFoundError(f"Falta la clase base: {source_dir}")
            target_dir = args.output_dir / split / label
            target_dir.mkdir(parents=True, exist_ok=True)
            for source in image_files(source_dir):
                shutil.copy2(source, target_dir / source.name)
                copied[f"base_{split}_{label}"] += 1

    for row in camera_rows:
        source = Path(row["_path"])
        capture_id = row["capture_id"].strip()
        safe_id = "".join(
            char if char.isalnum() or char in "-_" else "_"
            for char in capture_id
        )
        target = (
            args.output_dir
            / row["split"]
            / row["label"]
            / f"camera_{safe_id}{source.suffix.lower()}"
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied[f"camera_{row['split']}_{row['label']}"] += 1

    summary = {
        "base_dir": str(args.base_dir),
        "camera_manifest": str(args.manifest),
        "output_dir": str(args.output_dir),
        "labels": list(LABELS),
        "independent_camera_groups": independent_counts,
        **audit,
        "copied": dict(sorted(copied.items())),
        "incomplete_pilot_allowed": bool(args.allow_incomplete),
    }
    summary_path = args.output_dir / "build_summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
