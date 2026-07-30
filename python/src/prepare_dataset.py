from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import shutil
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
CLEAN_ALL_DIR = DATA_DIR / "clean_all"
SPLIT_DIR = DATA_DIR / "splits"
REPORTS_DIR = PROJECT_ROOT / "results" / "dataset"
ORIGINAL_DATASET = Path()

RANDOM_SEED = 42
TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
TEST_RATIO = 0.15

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

CLASS_MAP = {
    "Bacterial Rot": {
        "label": "bacteriana",
        "display_name": "Bacterial Rot / Mancha bacteriana",
        "note": "Confirmado por el equipo como la clase de mancha bacteriana.",
    },
    "Downey Mildew": {
        "label": "mildiu",
        "display_name": "Downy Mildew / Mildiu velloso",
        "note": "La carpeta original dice Downey; el termino usual en ingles es Downy.",
    },
    "Healthy Leaves": {
        "label": "saludables",
        "display_name": "Hojas saludables",
        "note": "",
    },
    "Powdery Mildew": {
        "label": "oidio",
        "display_name": "Powdery Mildew / Oidio",
        "note": "",
    },
}

LABEL_ORDER = ["bacteriana", "mildiu", "oidio", "saludables"]


@dataclass
class ImageRecord:
    original_label: str
    label: str
    original_path: Path
    clean_path: Path
    md5: str
    width: int
    height: int
    mode: str
    extension: str
    split: str = ""


def iter_image_files(folder: Path) -> Iterable[Path]:
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def md5_file(path: Path) -> str:
    hasher = hashlib.md5()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def reset_output_dirs() -> None:
    for folder in [CLEAN_ALL_DIR, SPLIT_DIR, REPORTS_DIR]:
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True, exist_ok=True)


def validate_image(path: Path) -> Tuple[int, int, str]:
    with Image.open(path) as image:
        image.verify()
    with Image.open(path) as image:
        width, height = image.size
        mode = image.mode
    return width, height, mode


def copy_unique_images() -> Tuple[List[ImageRecord], List[Dict[str, str]], List[Dict[str, str]]]:
    records: List[ImageRecord] = []
    duplicates: List[Dict[str, str]] = []
    invalid_images: List[Dict[str, str]] = []
    seen_by_hash: Dict[str, ImageRecord] = {}
    counters: Counter[str] = Counter()

    for original_class, metadata in CLASS_MAP.items():
        source_dir = ORIGINAL_DATASET / original_class
        label = metadata["label"]
        target_dir = CLEAN_ALL_DIR / label
        target_dir.mkdir(parents=True, exist_ok=True)

        if not source_dir.exists():
            invalid_images.append(
                {
                    "original_label": original_class,
                    "path": str(source_dir),
                    "error": "source folder does not exist",
                }
            )
            continue

        for original_path in iter_image_files(source_dir):
            try:
                width, height, mode = validate_image(original_path)
                digest = md5_file(original_path)
            except Exception as exc:
                invalid_images.append(
                    {
                        "original_label": original_class,
                        "path": str(original_path),
                        "error": repr(exc),
                    }
                )
                continue

            if digest in seen_by_hash:
                kept = seen_by_hash[digest]
                duplicates.append(
                    {
                        "md5": digest,
                        "duplicate_label": original_class,
                        "duplicate_path": str(original_path),
                        "kept_label": kept.original_label,
                        "kept_path": str(kept.original_path),
                    }
                )
                continue

            counters[label] += 1
            clean_name = f"{label}_{counters[label]:05d}{original_path.suffix.lower()}"
            clean_path = target_dir / clean_name
            shutil.copy2(original_path, clean_path)

            record = ImageRecord(
                original_label=original_class,
                label=label,
                original_path=original_path,
                clean_path=clean_path,
                md5=digest,
                width=width,
                height=height,
                mode=mode,
                extension=original_path.suffix.lower(),
            )
            records.append(record)
            seen_by_hash[digest] = record

    return records, duplicates, invalid_images


def split_records(records: List[ImageRecord]) -> None:
    rng = random.Random(RANDOM_SEED)
    by_label: Dict[str, List[ImageRecord]] = defaultdict(list)
    for record in records:
        by_label[record.label].append(record)

    for label, label_records in by_label.items():
        rng.shuffle(label_records)
        total = len(label_records)
        train_count = int(total * TRAIN_RATIO)
        val_count = int(total * VAL_RATIO)

        for index, record in enumerate(label_records):
            if index < train_count:
                record.split = "train"
            elif index < train_count + val_count:
                record.split = "val"
            else:
                record.split = "test"

            target_dir = SPLIT_DIR / record.split / label
            target_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(record.clean_path, target_dir / record.clean_path.name)


def write_csv(path: Path, rows: List[Dict[str, str]], fieldnames: List[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_reports(
    records: List[ImageRecord],
    duplicates: List[Dict[str, str]],
    invalid_images: List[Dict[str, str]],
) -> None:
    manifest_rows = [
        {
            "split": record.split,
            "label": record.label,
            "original_label": record.original_label,
            "clean_path": record.clean_path.relative_to(PROJECT_ROOT).as_posix(),
            "original_path": str(record.original_path),
            "md5": record.md5,
            "width": str(record.width),
            "height": str(record.height),
            "mode": record.mode,
            "extension": record.extension,
        }
        for record in sorted(records, key=lambda item: (item.split, item.label, item.clean_path.name))
    ]
    write_csv(
        REPORTS_DIR / "manifest_clean_dataset.csv",
        manifest_rows,
        [
            "split",
            "label",
            "original_label",
            "clean_path",
            "original_path",
            "md5",
            "width",
            "height",
            "mode",
            "extension",
        ],
    )

    write_csv(
        REPORTS_DIR / "duplicates_removed.csv",
        duplicates,
        ["md5", "duplicate_label", "duplicate_path", "kept_label", "kept_path"],
    )
    write_csv(REPORTS_DIR / "invalid_images.csv", invalid_images, ["original_label", "path", "error"])

    split_counts: Dict[str, Counter[str]] = defaultdict(Counter)
    clean_counts: Counter[str] = Counter()
    original_counts: Counter[str] = Counter()
    for record in records:
        clean_counts[record.label] += 1
        original_counts[record.original_label] += 1
        split_counts[record.split][record.label] += 1

    summary = {
        "original_dataset": str(ORIGINAL_DATASET),
        "clean_all_dir": CLEAN_ALL_DIR.relative_to(PROJECT_ROOT).as_posix(),
        "split_dir": SPLIT_DIR.relative_to(PROJECT_ROOT).as_posix(),
        "random_seed": RANDOM_SEED,
        "split_ratio": {"train": TRAIN_RATIO, "val": VAL_RATIO, "test": TEST_RATIO},
        "label_order": LABEL_ORDER,
        "class_map": CLASS_MAP,
        "clean_counts": dict(clean_counts),
        "split_counts": {split: dict(counts) for split, counts in split_counts.items()},
        "duplicates_removed": len(duplicates),
        "invalid_images": len(invalid_images),
    }
    (REPORTS_DIR / "dataset_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    markdown_lines = [
        "# Limpieza inicial del dataset NGLD",
        "",
        "## Objetivo",
        "",
        "Crear una version limpia y reproducible del dataset para entrenar una IA de",
        "clasificacion de enfermedades en hojas de vid, sin modificar los archivos",
        "originales.",
        "",
        "## Decisiones tomadas",
        "",
        f"- Semilla aleatoria fija: `{RANDOM_SEED}`.",
        f"- Division estratificada: `{TRAIN_RATIO:.0%}` train, `{VAL_RATIO:.0%}` val, `{TEST_RATIO:.0%}` test.",
        "- Se removieron duplicados exactos usando hash MD5.",
        "- Se conservaron los formatos originales de imagen.",
        "- Se normalizaron los nombres de carpetas/clases para el flujo de Python.",
        "",
        "## Mapeo de clases",
        "",
        "| Carpeta original | Etiqueta usada | Nota |",
        "| --- | --- | --- |",
    ]
    for original_label, metadata in CLASS_MAP.items():
        markdown_lines.append(
            f"| {original_label} | {metadata['label']} | {metadata['note']} |"
        )

    markdown_lines.extend(
        [
            "",
            "## Conteo limpio por clase",
            "",
            "| Clase | Imagenes unicas |",
            "| --- | ---: |",
        ]
    )
    for label in LABEL_ORDER:
        markdown_lines.append(f"| {label} | {clean_counts[label]} |")

    markdown_lines.extend(
        [
            "",
            "## Division train/val/test",
            "",
            "| Split | bacteriana | mildiu | oidio | saludables | Total |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for split in ["train", "val", "test"]:
        counts = split_counts[split]
        total = sum(counts.values())
        markdown_lines.append(
            f"| {split} | {counts['bacteriana']} | {counts['mildiu']} | "
            f"{counts['oidio']} | {counts['saludables']} | {total} |"
        )

    markdown_lines.extend(
        [
            "",
            "## Incidencias",
            "",
            f"- Imagenes invalidas: `{len(invalid_images)}`.",
            f"- Duplicados exactos removidos: `{len(duplicates)}`.",
            "",
            "## Recomendaciones para entrenamiento",
            "",
            "- Usar `class_weight` por el desbalance entre clases.",
            "- Usar aumentacion de datos en entrenamiento, no en validacion ni prueba.",
            "- Reportar accuracy, precision, recall, F1-score y matriz de confusion.",
            "- Separar un conjunto de prueba que no se toque durante el ajuste de parametros.",
            "- Validar despues con fotos propias tomadas en condiciones reales de campo.",
        ]
    )
    (REPORTS_DIR / "dataset_cleaning_report.md").write_text(
        "\n".join(markdown_lines),
        encoding="utf-8",
    )

    (PROJECT_ROOT / "python" / "config" / "labels.json").write_text(
        json.dumps({"labels": LABEL_ORDER, "class_map": CLASS_MAP}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Limpia el dataset NGLD y crea particiones reproducibles."
    )
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="Carpeta Grapes Disease Dataset con las cuatro clases originales.",
    )
    args = parser.parse_args()

    global ORIGINAL_DATASET
    ORIGINAL_DATASET = args.source.expanduser().resolve()
    if not ORIGINAL_DATASET.exists():
        raise FileNotFoundError(f"Original dataset not found: {ORIGINAL_DATASET}")

    reset_output_dirs()
    records, duplicates, invalid_images = copy_unique_images()
    split_records(records)
    write_reports(records, duplicates, invalid_images)

    print("Dataset preparado correctamente.")
    print(f"Imagenes unicas: {len(records)}")
    print(f"Duplicados removidos: {len(duplicates)}")
    print(f"Imagenes invalidas: {len(invalid_images)}")
    print(f"Dataset limpio: {CLEAN_ALL_DIR}")
    print(f"Dataset dividido: {SPLIT_DIR}")
    print(f"Reportes: {REPORTS_DIR}")


if __name__ == "__main__":
    main()

