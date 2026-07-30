from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image


LABELS = ("bacteriana", "mildiu", "oidio", "saludables", "no_hoja")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}

# The iPhone files do not contain specimen metadata. These ranges were recovered
# from acquisition order and reviewed against contact sheets from both cameras.
IPHONE_GROUPS = {
    "bacteriana": [
        (1, 6, "IPH-B01", "UVA_P006-H029", "high"),
        (7, 14, "IPH-B02", "UVA_P006-H030", "high"),
        (15, 23, "IPH-B03", "UVA_P007-H031", "high"),
        (24, 31, "IPH-B04", "UVA_P007-H032", "high"),
        (32, 38, "IPH-B05", "UVA_P007-H033", "high"),
        (39, 44, "IPH-B06", "UVA_P008-H034", "high"),
        (45, 49, "IPH-B07", "UVA_P008-H035", "high"),
        (50, 55, "IPH-B08", "UVA_P008-H036", "high"),
        (56, 61, "IPH-B09", "UVA_P008-H037", "high"),
        (62, 67, "IPH-B10", "UVA_P008-H038", "high"),
    ],
    "mildiu": [
        (1, 6, "IPH-M01", "UVA_P005-H020", "high"),
        (7, 12, "IPH-M02", "UVA_P005-H021", "high"),
        (13, 18, "IPH-M03", "UVA_P005-H022", "high"),
        (19, 24, "IPH-M04", "UVA_P005-H023", "high"),
        (25, 30, "IPH-M05", "UVA_P005-H024", "high"),
        (31, 36, "IPH-M06", "UVA_P006-H025", "high"),
        (37, 42, "IPH-M07", "UVA_P006-H026", "high"),
        (43, 48, "IPH-M08", "UVA_P006-H027", "high"),
        (49, 54, "IPH-M09", "UVA_P006-H028", "high"),
    ],
    "saludables": [
        (1, 6, "IPH-S01", "UVA_P001-H01", "high"),
        (7, 12, "IPH-S02", "UVA_P001-H02", "high"),
        (13, 17, "IPH-S03", "UVA_P001-H03", "high"),
        (18, 23, "IPH-S04", "UVA_P001-H04", "high"),
        (24, 29, "IPH-S05", "UVA_P002-H05", "high"),
        (30, 33, "IPH-S06", "UVA_P002-H06", "high"),
        (34, 39, "IPH-S07", "UVA_P002-H07", "high"),
        (40, 44, "IPH-S08", "UVA_P002-H08", "high"),
        (45, 51, "IPH-S09", "UVA_P002-H09", "high"),
        (52, 57, "IPH-S10", "UVA_P003-H010", "high"),
    ],
    # Only six physical leaves are visible in the iPhone oidio sequence.
    # Four cross-camera matches are strong; two remain deliberately unresolved.
    "oidio": [
        (1, 6, "IPH-O01", "UVA_P003-H011", "medium"),
        (7, 12, "IPH-O02", "UVA_P003-H012", "medium"),
        (13, 16, "IPH-O03", "", "unresolved"),
        (17, 22, "IPH-O04", "", "unresolved"),
        (23, 28, "IPH-O05", "UVA_P004-H018", "medium"),
        (29, 34, "IPH-O06", "UVA_P004-H019", "high"),
    ],
}

SPECIMEN_ALIASES = {
    "UVA_P007-H034": "UVA_P008-H034",
    "UVA_P003-H013": "UVA_P004-H013",
    "UVA_P008-NH017}": "UVA_P008-NH017",
}

ESP_NEGATIVE_GROUPS = {
    "NEG_EMPTY_BASE": {1, 2, 3, 13, 14, 20, 23, 25, 33, 38, 39, 51, 52},
    "NEG_HAND": {4, 5, 6, 7, 24, 42},
    "NEG_BAG": {8, 9},
    "NEG_MATCHBOX": {10},
    "NEG_RING": {11, 12},
    "NEG_BLACK_PAPER": {15, 16, 17},
    "NEG_PURPLE_PAPER": {18, 19},
    "NEG_BILL10": {21, 22},
    "NEG_RED_CHIP": {26},
    "NEG_DEBRIS": {27},
    "NEG_BLACK_DEBRIS": {28, 29},
    "NEG_TINY_OBJECT": {30},
    "NEG_ELECTRONIC_PARTS": {31, 32, 40, 41},
    "NEG_PANEL_EDGE": {34},
    "NEG_MARK": {35},
    "NEG_COIN": {36},
    "NEG_OTHER_LEAF_COIN": {37},
    "NEG_BRACELET": {43, 44},
    "NEG_GLASSES": {45},
    "NEG_LIGHTER": {46},
    "NEG_RECTANGLES": {47},
    "NEG_ID_CARD": {48},
    "NEG_MONEY": {49},
    "NEG_STRIP": {50},
}

IPHONE_NEGATIVE_GROUPS = {
    "NEG_EMPTY_BASE": {1, 2, 19, 20, 22, 36, 37, 38, 50},
    "NEG_HAND": {3, 4, 5, 6, 21, 41, 51},
    "NEG_BAG": {7, 8},
    "NEG_MATCHBOX": {9},
    "NEG_RING": {10, 11},
    "NEG_BLACK_PAPER": {12, 13, 14},
    "NEG_PURPLE_PAPER": {15, 16},
    "NEG_BILL10": {17, 18},
    "NEG_RED_CHIP": {23},
    "NEG_DEBRIS": {24},
    "NEG_BLACK_DEBRIS": {25, 26},
    "NEG_TINY_OBJECT": {27},
    "NEG_ELECTRONIC_PARTS": {28, 29, 30, 39, 40},
    "NEG_PANEL_EDGE": {31, 32},
    "NEG_MARK": {33},
    "NEG_COIN": {34, 35},
    "NEG_BRACELET": {42, 43},
    "NEG_GLASSES": {44},
    "NEG_LIGHTER": {45},
    "NEG_RECTANGLES": {46},
    "NEG_ID_CARD": {47},
    "NEG_MONEY": {48},
    "NEG_STRIP": {49},
}

MANIFEST_FIELDS = [
    "image_id",
    "source_device",
    "label",
    "original_path",
    "dataset_path",
    "sha256",
    "pixel_sha256",
    "dhash64",
    "width",
    "height",
    "capture_datetime",
    "capture_id",
    "frame_id",
    "plant_id",
    "source_specimen_id",
    "local_specimen_id",
    "canonical_specimen_id",
    "cross_device_match_confidence",
    "split_group_id",
    "cara_hoja",
    "orientacion",
    "tamano_hoja",
    "environment_id",
    "session_id",
    "operador",
    "camera_format",
    "firmware_version",
    "quality_valid",
    "quality_score",
    "quality_reasons",
    "roi_x",
    "roi_y",
    "roi_width",
    "roi_height",
    "include",
    "status",
    "notes",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build an auditable multicamera grape-leaf dataset."
    )
    parser.add_argument("--esp-root", type=Path, required=True)
    parser.add_argument("--iphone-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def image_fingerprints(path: Path) -> dict[str, str | int]:
    with Image.open(path) as opened:
        image = opened.convert("RGB")
        width, height = image.size
        pixels = np.asarray(image, dtype=np.uint8)
        pixel_sha = hashlib.sha256(pixels.tobytes()).hexdigest()
        gray = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        values = np.asarray(gray, dtype=np.int16)
        bits = values[:, 1:] > values[:, :-1]
        dhash = 0
        for bit in bits.flatten():
            dhash = (dhash << 1) | int(bit)
    return {
        "width": width,
        "height": height,
        "pixel_sha256": pixel_sha,
        "dhash64": f"{dhash:016x}",
    }


def capture_time_from_iphone(path: Path) -> str:
    match = re.search(
        r"photo_(\d{4}-\d{2}-\d{2})_(\d{2})-(\d{2})-(\d{2})", path.stem
    )
    if not match:
        return ""
    value = f"{match.group(1)}T{match.group(2)}:{match.group(3)}:{match.group(4)}"
    return datetime.fromisoformat(value).isoformat()


def iphone_sort_key(path: Path) -> tuple[str, bool, str]:
    is_numbered_copy = bool(re.search(r"\s\(\d+\)$", path.stem))
    return (capture_time_from_iphone(path), is_numbered_copy, path.name.lower())


def normalize_specimen(value: str) -> str:
    return SPECIMEN_ALIASES.get(value.strip(), value.strip())


def iphone_group_for(label: str, index: int) -> tuple[str, str, str]:
    if label == "no_hoja":
        for group_id, members in IPHONE_NEGATIVE_GROUPS.items():
            if index in members:
                return group_id, group_id, "semantic_visual_match"
        local_id = f"IPH-NH-UNMAPPED-{index:03d}"
        return local_id, "", "unresolved"
    for start, end, local_id, canonical_id, confidence in IPHONE_GROUPS[label]:
        if start <= index <= end:
            return local_id, canonical_id, confidence
    return f"IPH-{label[:1].upper()}-UNMAPPED-{index:03d}", "", "unresolved"


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def copy_image(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def build_esp_rows(esp_root: Path, output: Path) -> list[dict]:
    csv_path = esp_root / "captures.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing ESP32 capture manifest: {csv_path}")

    rows: list[dict] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        captures = list(csv.DictReader(handle))

    class_counters: Counter[str] = Counter()
    for sequence, capture in enumerate(captures, start=1):
        label = capture["etiqueta_real"].strip()
        class_counters[label] += 1
        class_index = class_counters[label]
        source = esp_root / Path(capture["archivo_roi"].replace("\\", "/"))
        if not source.exists():
            raise FileNotFoundError(f"Missing ESP32 ROI: {source}")
        source_specimen = capture["specimen_id"].strip()
        canonical_specimen = normalize_specimen(source_specimen)
        if label == "no_hoja":
            for group_id, members in ESP_NEGATIVE_GROUPS.items():
                if class_index in members:
                    canonical_specimen = group_id
                    break
        image_id = f"EYE-{sequence:04d}"
        suffix = source.suffix.lower()
        relative = Path("images") / "esp32_eye" / label / f"{image_id}{suffix}"
        destination = output / relative
        copy_image(source, destination)
        fp = image_fingerprints(source)

        quality_valid = capture["calidad_valida"].strip().lower()
        status = "ready"
        include = "yes"
        notes = capture.get("notas", "").strip()
        if quality_valid != "si":
            status = "review_quality"
            notes = "; ".join(
                part
                for part in (
                    notes,
                    f"Quality warning: {capture.get('motivos_calidad', '').strip()}",
                )
                if part
            )
        if label == "no_hoja" and class_index == 37:
            if status == "ready":
                status = "review_label_semantics"
            notes = "; ".join(
                part
                for part in (
                    notes,
                    "Negative contains a non-target leaf and a coin; confirm scope of no_hoja",
                )
                if part
            )
        if source_specimen != canonical_specimen:
            notes = "; ".join(
                part
                for part in (
                    notes,
                    (
                        f"Negative scene grouped from {source_specimen}"
                        if label == "no_hoja"
                        else f"Canonical specimen normalized from {source_specimen}"
                    ),
                )
                if part
            )

        rows.append(
            {
                "image_id": image_id,
                "source_device": "esp32_s3_eye",
                "label": label,
                "original_path": str(source.resolve()),
                "dataset_path": relative.as_posix(),
                "sha256": sha256_file(source),
                **fp,
                "capture_datetime": capture["fecha"],
                "capture_id": capture["capture_id"],
                "frame_id": capture["frame_id"],
                "plant_id": capture["plant_id"],
                "source_specimen_id": source_specimen,
                "local_specimen_id": canonical_specimen,
                "canonical_specimen_id": canonical_specimen,
                "cross_device_match_confidence": (
                    "semantic_visual_match"
                    if label == "no_hoja"
                    else "source_metadata"
                ),
                "split_group_id": canonical_specimen,
                "cara_hoja": capture["cara_hoja"],
                "orientacion": capture["orientacion"],
                "tamano_hoja": capture["tamano_hoja"],
                "environment_id": capture["environment_id"],
                "session_id": capture["session_id"],
                "operador": capture["operador"],
                "camera_format": capture["camera_format"],
                "firmware_version": capture["firmware_version"],
                "quality_valid": quality_valid,
                "quality_score": capture["puntaje_calidad"],
                "quality_reasons": capture["motivos_calidad"],
                "roi_x": capture["roi_x"],
                "roi_y": capture["roi_y"],
                "roi_width": capture["roi_width"],
                "roi_height": capture["roi_height"],
                "include": include,
                "status": status,
                "notes": notes,
            }
        )
    return rows


def build_iphone_rows(iphone_root: Path, output: Path) -> list[dict]:
    rows: list[dict] = []
    global_sequence = 0

    for label in LABELS:
        class_dir = iphone_root / label
        sources = sorted(
            (
                path
                for path in class_dir.iterdir()
                if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
            ),
            key=iphone_sort_key,
        )
        for class_index, source in enumerate(sources, start=1):
            global_sequence += 1
            local_specimen, canonical_match, confidence = iphone_group_for(
                label, class_index
            )
            image_id = f"IPH-{global_sequence:04d}"
            suffix = source.suffix.lower()
            relative = Path("images") / "iphone" / label / f"{image_id}{suffix}"
            fp = image_fingerprints(source)

            rows.append(
                {
                    "image_id": image_id,
                    "source_device": "iphone_13",
                    "label": label,
                    "original_path": str(source.resolve()),
                    "dataset_path": relative.as_posix(),
                    "sha256": sha256_file(source),
                    **fp,
                    "capture_datetime": capture_time_from_iphone(source),
                    "capture_id": source.stem,
                    "frame_id": "",
                    "plant_id": (
                        canonical_match.split("-")[0] if canonical_match else ""
                    ),
                    "source_specimen_id": "",
                    "local_specimen_id": local_specimen,
                    "canonical_specimen_id": canonical_match or local_specimen,
                    "cross_device_match_confidence": confidence,
                    "split_group_id": canonical_match or local_specimen,
                    "cara_hoja": "unknown",
                    "orientacion": "unknown",
                    "tamano_hoja": "unknown",
                    "environment_id": "IPHONE_CONTROLLED_ENV",
                    "session_id": "S_20260729_IPHONE",
                    "operador": "unknown",
                    "camera_format": "JPEG_RGB",
                    "firmware_version": "iOS_camera",
                    "quality_valid": "pending_review",
                    "quality_score": "",
                    "quality_reasons": "",
                    "roi_x": "",
                    "roi_y": "",
                    "roi_width": "",
                    "roi_height": "",
                    "include": "yes",
                    "status": (
                        "ready_paired"
                        if canonical_match
                        else "ready_local_group_unpaired"
                    ),
                    "notes": f"Original filename: {source.name}",
                }
            )

    exact_groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        exact_groups[row["sha256"]].append(row)
    for group in exact_groups.values():
        if len(group) <= 1:
            continue
        group.sort(
            key=lambda row: (
                row["capture_datetime"],
                bool(re.search(r"\s\(\d+\)$", Path(row["original_path"]).stem)),
                row["original_path"].lower(),
            )
        )
        for duplicate in group[1:]:
            duplicate["include"] = "no"
            duplicate["status"] = "exact_duplicate"
            duplicate["notes"] += f"; exact duplicate of {group[0]['image_id']}"

    for row in rows:
        source = Path(row["original_path"])
        destination = output / row["dataset_path"]
        if row["include"] == "yes":
            copy_image(source, destination)
        else:
            rejected = (
                output
                / "rejected"
                / "exact_duplicates"
                / row["label"]
                / source.name
            )
            copy_image(source, rejected)
            row["dataset_path"] = rejected.relative_to(output).as_posix()
    return rows


def hamming_hex(left: str, right: str) -> int:
    return (int(left, 16) ^ int(right, 16)).bit_count()


def duplicate_reports(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    exact: list[dict] = []
    exact_groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        exact_groups[(row["source_device"], row["sha256"])].append(row)
    for (source_device, sha256), group in exact_groups.items():
        if len(group) > 1:
            exact.append(
                {
                    "source_device": source_device,
                    "sha256": sha256,
                    "count": len(group),
                    "image_ids": "|".join(item["image_id"] for item in group),
                    "paths": "|".join(item["original_path"] for item in group),
                }
            )

    near: list[dict] = []
    by_segment: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        if row["include"] == "yes":
            by_segment[(row["source_device"], row["label"])].append(row)
    for (source_device, label), group in by_segment.items():
        for index, left in enumerate(group):
            for right in group[index + 1 :]:
                distance = hamming_hex(left["dhash64"], right["dhash64"])
                if distance <= 3 and left["sha256"] != right["sha256"]:
                    near.append(
                        {
                            "source_device": source_device,
                            "label": label,
                            "image_id_a": left["image_id"],
                            "image_id_b": right["image_id"],
                            "dhash_distance": distance,
                            "same_split_group": (
                                left["split_group_id"] == right["split_group_id"]
                            ),
                            "path_a": left["original_path"],
                            "path_b": right["original_path"],
                        }
                    )
    return exact, near


def build_summary(
    esp_rows: list[dict],
    iphone_rows: list[dict],
    exact: list[dict],
    near: list[dict],
) -> dict:
    all_rows = esp_rows + iphone_rows

    def class_counts(rows: list[dict], included_only: bool = False) -> dict[str, int]:
        values = (
            row["label"]
            for row in rows
            if not included_only or row["include"] == "yes"
        )
        return dict(sorted(Counter(values).items()))

    unresolved = [
        row
        for row in iphone_rows
        if row["cross_device_match_confidence"] == "unresolved"
    ]
    quality_review = [row for row in esp_rows if row["status"] == "review_quality"]
    roi_sizes = Counter(
        f"{row['roi_width']}x{row['roi_height']}" for row in esp_rows
    )
    return {
        "dataset_version": "multicamera_v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "grain": "one image per manifest row",
        "sources": {
            "esp32_s3_eye": {
                "rows": len(esp_rows),
                "included": sum(row["include"] == "yes" for row in esp_rows),
                "class_counts": class_counts(esp_rows),
                "quality_review_count": len(quality_review),
                "roi_sizes": dict(sorted(roi_sizes.items())),
            },
            "iphone_13": {
                "rows": len(iphone_rows),
                "included": sum(row["include"] == "yes" for row in iphone_rows),
                "class_counts_raw": class_counts(iphone_rows),
                "class_counts_included": class_counts(iphone_rows, True),
                "unresolved_cross_camera_rows": len(unresolved),
            },
        },
        "combined": {
            "rows": len(all_rows),
            "included": sum(row["include"] == "yes" for row in all_rows),
            "class_counts_included": class_counts(all_rows, True),
            "exact_duplicate_groups": len(exact),
            "near_duplicate_candidates": len(near),
            "unique_split_groups": len(
                {row["split_group_id"] for row in all_rows if row["include"] == "yes"}
            ),
        },
        "known_metadata_corrections": SPECIMEN_ALIASES,
    }


def write_report(output: Path, summary: dict, rows: list[dict]) -> None:
    esp = summary["sources"]["esp32_s3_eye"]
    iphone = summary["sources"]["iphone_13"]
    combined = summary["combined"]
    unresolved_groups = sorted(
        {
            row["local_specimen_id"]
            for row in rows
            if row["source_device"] == "iphone_13"
            and row["cross_device_match_confidence"] == "unresolved"
        }
    )
    content = f"""# Auditoria del dataset multicamara v1

## Alcance

Esta version deriva de fuentes inmutables recibidas de la ESP32-S3-EYE y del
iPhone 13. La unidad del manifiesto es una imagen. Las imagenes no deben
dividirse al azar: `split_group_id` es la unidad minima para train/val/test.

## Inventario validado

| Fuente | Registros | Incluidos | Observaciones |
|---|---:|---:|---|
| ESP32-S3-EYE | {esp['rows']} | {esp['included']} | ROI exacto usado para adquisicion |
| iPhone 13 | {iphone['rows']} | {iphone['included']} | Un duplicado exacto aislado |
| Total | {combined['rows']} | {combined['included']} | Dos dominios de camara |

### Distribucion incluida

| Clase | ESP32-S3-EYE | iPhone 13 | Total |
|---|---:|---:|---:|
"""
    for label in LABELS:
        eye_count = esp["class_counts"].get(label, 0)
        iphone_count = iphone["class_counts_included"].get(label, 0)
        content += f"| {label} | {eye_count} | {iphone_count} | {eye_count + iphone_count} |\n"

    content += f"""
## Hallazgos

1. **Alta:** las dos camaras representan dominios distintos. Deben conservarse
   en columnas y carpetas separadas, y las metricas deben reportarse por camara.
2. **Alta:** todas las imagenes de una misma hoja, incluso si proceden de ambas
   camaras, deben permanecer en la misma particion mediante `split_group_id`.
3. **Media:** {esp['quality_review_count']} ROI de ESP32-S3-EYE quedaron marcados
   por la regla automatica de calidad. Se conservan, pero requieren revision
   antes del entrenamiento.
4. **Media:** existen dos cambios de `plant_id` durante la captura de una misma
   hoja (`H013` y `H034`). El origen permanece intacto y el manifiesto usa el ID
   mayoritario como canonico.
5. **Media:** {iphone['unresolved_cross_camera_rows']} imagenes del iPhone
   pertenecen a grupos locales cuya correspondencia exacta con una hoja ESP32
   no es suficientemente segura. Grupos: {', '.join(unresolved_groups) or 'ninguno'}.
6. **Baja:** un nombre de negativo contiene una llave final accidental. Se
   normaliza solo en el manifiesto derivado.
7. **Informativa:** los ROI ESP32 tienen tamanos {', '.join(f'{k}: {v}' for k, v in esp['roi_sizes'].items())}.
   El entrenamiento debe aplicar un preprocesamiento documentado y unico.

## Duplicados

- Grupos de duplicados exactos: {combined['exact_duplicate_groups']}.
- Pares candidatos a casi duplicado por dHash: {combined['near_duplicate_candidates']}.
- Solo los duplicados exactos se excluyeron automaticamente. Los candidatos
  cercanos necesitan revision visual y no se eliminaron.

## Uso recomendado

1. Revisar `reports/issues.csv` y `reports/near_duplicates.csv`.
2. Confirmar o corregir los grupos locales `IPH-O03` e `IPH-O04`.
3. Asignar train/val/test por `split_group_id`, con estratificacion por clase.
4. Aplicar aumentacion solo despues de crear la division.
5. Entrenar un candidato combinado y evaluar por separado ESP32-S3-EYE e iPhone.
6. Mantener un conjunto de prueba con hojas fisicas nunca vistas en entrenamiento.

## Criterio para combinar

Se recomienda un unico modelo robusto a ambas camaras, pero no una mezcla
indiscriminada de archivos. El manifiesto conserva `source_device`, y la
evaluacion debe publicar macro F1, recall por clase y matriz de confusion para
cada camara, ademas del resultado combinado.
"""
    report_path = output / "reports" / "AUDIT_REPORT.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(content, encoding="utf-8")


def write_readme(output: Path) -> None:
    content = """# Multicamera v1

Dataset derivado y auditable para hojas de vid capturadas con ESP32-S3-EYE e
iPhone 13. Las fuentes originales se mantienen fuera de esta carpeta.

## Contenido

- `images/esp32_eye`: ROI de la ESP32-S3-EYE.
- `images/iphone`: imagenes originales del iPhone incluidas.
- `rejected/exact_duplicates`: copias exactas excluidas.
- `manifests/multicamera_manifest.csv`: manifiesto maestro.
- `reports`: auditoria, incidencias y candidatos a duplicado.

## Regla principal

Nunca dividir filas individualmente. Utilice `split_group_id` para que todas
las vistas de una misma hoja queden en una sola particion.
"""
    (output / "README.md").write_text(content, encoding="utf-8")


def main() -> None:
    args = parse_args()
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit(
            f"Output directory is not empty: {output}. Use a new version directory."
        )
    output.mkdir(parents=True, exist_ok=True)

    esp_rows = build_esp_rows(args.esp_root.resolve(), output)
    iphone_rows = build_iphone_rows(args.iphone_root.resolve(), output)
    all_rows = esp_rows + iphone_rows
    exact, near = duplicate_reports(all_rows)
    summary = build_summary(esp_rows, iphone_rows, exact, near)

    manifests = output / "manifests"
    write_csv(manifests / "esp32_eye_manifest.csv", esp_rows, MANIFEST_FIELDS)
    write_csv(manifests / "iphone_manifest.csv", iphone_rows, MANIFEST_FIELDS)
    write_csv(manifests / "multicamera_manifest.csv", all_rows, MANIFEST_FIELDS)
    write_csv(
        output / "reports" / "exact_duplicates.csv",
        exact,
        ["source_device", "sha256", "count", "image_ids", "paths"],
    )
    write_csv(
        output / "reports" / "near_duplicates.csv",
        near,
        [
            "source_device",
            "label",
            "image_id_a",
            "image_id_b",
            "dhash_distance",
            "same_split_group",
            "path_a",
            "path_b",
        ],
    )

    issues: list[dict] = []
    for row in all_rows:
        if row["status"] not in {"ready", "ready_paired"}:
            issues.append(
                {
                    "severity": (
                        "medium"
                        if row["status"]
                        in {"review_quality", "ready_local_group_unpaired"}
                        else "low"
                    ),
                    "image_id": row["image_id"],
                    "source_device": row["source_device"],
                    "label": row["label"],
                    "status": row["status"],
                    "split_group_id": row["split_group_id"],
                    "notes": row["notes"],
                }
            )
    write_csv(
        output / "reports" / "issues.csv",
        issues,
        [
            "severity",
            "image_id",
            "source_device",
            "label",
            "status",
            "split_group_id",
            "notes",
        ],
    )
    (output / "reports" / "audit_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    write_report(output, summary, all_rows)
    write_readme(output)

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
