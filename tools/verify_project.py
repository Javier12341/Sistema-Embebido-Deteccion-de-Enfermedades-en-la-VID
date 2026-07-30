from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_MODEL_SHA256 = (
    "a442e16bafce5f98eb3909dc82455508e5821474b92633d75501591b0b6bd77c"
)
CLASSES = ("bacteriana", "mildiu", "oidio", "saludables")
MAX_APP_PARTITION_BYTES = 6 * 1024 * 1024


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fail(message: str, problems: list[str]) -> None:
    print(f"[ERROR] {message}")
    problems.append(message)


def check_required(problems: list[str]) -> None:
    required = [
        ROOT / "python" / "src" / "app.py",
        ROOT / "python" / "config" / "training_config.json",
        ROOT / "models" / "grape_leaf_mobilenetv2_int8.tflite",
        ROOT / "firmware" / "source" / "main" / "main.cc",
        ROOT / "firmware" / "bin" / "esp32_s3_eye_grape_ai.bin",
        ROOT / "data" / "captures" / "captures.csv",
    ]
    for path in required:
        if not path.exists():
            fail(f"Falta {path.relative_to(ROOT)}", problems)


def check_python(problems: list[str]) -> None:
    files = sorted((ROOT / "python" / "src").rglob("*.py"))
    for path in files:
        try:
            compile(path.read_text(encoding="utf-8-sig"), str(path), "exec")
        except Exception as error:
            fail(f"Python invalido en {path.relative_to(ROOT)}: {error}", problems)
    print(f"[OK] Python: {len(files)} archivos")


def check_dataset(problems: list[str]) -> None:
    total = 0
    for split in ("train", "val", "test"):
        for label in CLASSES:
            folder = ROOT / "data" / "splits" / split / label
            if not folder.exists():
                fail(f"Falta {folder.relative_to(ROOT)}", problems)
                continue
            total += sum(path.is_file() for path in folder.iterdir())
    print(f"[OK] Dataset: {total} imagenes")


def check_captures(problems: list[str]) -> None:
    capture_root = ROOT / "data" / "captures"
    csv_path = capture_root / "captures.csv"
    if not csv_path.exists():
        return

    path_columns = (
        "archivo",
        "archivo_rgb565",
        "archivo_roi",
        "archivo_roi_rgb565",
        "archivo_tensor_esp",
        "archivo_tensor_laptop",
        "archivo_metadatos",
    )
    missing = 0
    invalid = 0
    exact_tensors = 0
    rows = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    for row in rows:
        resolved = {}
        for column in path_columns:
            value = row.get(column, "").strip()
            if value:
                path = capture_root / Path(value.replace("\\", "/"))
                resolved[column] = path
                if not path.exists():
                    missing += 1
        if any(not path.exists() for path in resolved.values()):
            continue

        try:
            rgb565_path = resolved.get("archivo_rgb565")
            roi_rgb565_path = resolved.get("archivo_roi_rgb565")
            esp_path = resolved.get("archivo_tensor_esp")
            laptop_path = resolved.get("archivo_tensor_laptop")
            metadata_path = resolved.get("archivo_metadatos")
            if rgb565_path and rgb565_path.stat().st_size != 240 * 240 * 2:
                invalid += 1
            if roi_rgb565_path:
                roi_width = int(row.get("roi_width") or 240)
                roi_height = int(row.get("roi_height") or 240)
                if roi_rgb565_path.stat().st_size != roi_width * roi_height * 2:
                    invalid += 1
            if esp_path and esp_path.stat().st_size != 160 * 160 * 3:
                invalid += 1
            if laptop_path and laptop_path.stat().st_size != 160 * 160 * 3:
                invalid += 1
            if esp_path and laptop_path:
                if esp_path.read_bytes() == laptop_path.read_bytes():
                    exact_tensors += 1
                else:
                    invalid += 1
            if metadata_path:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                metadata_frame = str(metadata["registro"]["frame_id"])
                if metadata_frame != str(row["frame_id"]):
                    invalid += 1
        except Exception:
            invalid += 1
    if missing:
        fail(f"Capturas: {missing} archivos referenciados no existen", problems)
    if invalid:
        fail(f"Capturas: {invalid} controles de integridad fallaron", problems)
    unique = len({row.get("fnv1a_rgb565") for row in rows if row.get("fnv1a_rgb565")})
    print(
        f"[OK] Capturas: {len(rows)} registros, {unique} hashes RGB565, "
        f"{exact_tensors} pares de tensores exactos"
    )


def check_grouped_splits(problems: list[str]) -> None:
    manifest_path = (
        ROOT / "results" / "dataset" / "manifest_grouped_splits.csv"
    )
    grouped_root = ROOT / "data" / "grouped_splits"
    if not manifest_path.exists() and not grouped_root.exists():
        return
    if not manifest_path.exists() or not grouped_root.exists():
        fail("Particion agrupada incompleta: falta manifiesto o imagenes", problems)
        return

    with manifest_path.open("r", encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    groups: dict[str, set[str]] = {}
    exact_hashes: dict[str, set[str]] = {}
    for row in rows:
        group_id = row.get("group_id", "").strip()
        split = row.get("split", "").strip()
        if not group_id or split not in {"train", "val", "test"}:
            fail("Particion agrupada: fila sin group_id o split valido", problems)
            continue
        groups.setdefault(group_id, set()).add(split)
        exact_hashes.setdefault(row.get("md5", ""), set()).add(split)

    leakage = sum(len(splits) > 1 for splits in groups.values())
    exact_leakage = sum(
        bool(digest) and len(splits) > 1
        for digest, splits in exact_hashes.items()
    )
    materialized = sum(path.is_file() for path in grouped_root.rglob("*"))
    if leakage:
        fail(f"Particion agrupada: {leakage} grupos cruzan particiones", problems)
    if exact_leakage:
        fail(
            f"Particion agrupada: {exact_leakage} hashes exactos cruzan particiones",
            problems,
        )
    if materialized != len(rows):
        fail(
            "Particion agrupada: "
            f"{materialized} archivos materializados para {len(rows)} filas",
            problems,
        )
    print(
        f"[OK] Particion agrupada: {len(rows)} imagenes, "
        f"{len(groups)} grupos, fuga={leakage}"
    )


def verify_hash_csv(
    root: Path,
    manifest_path: Path,
    path_column: str,
    hash_column: str,
    problems: list[str],
) -> int:
    checked = 0
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    for row in rows:
        relative = row[path_column].replace("\\", "/")
        path = root / Path(relative)
        if not path.exists():
            fail(f"Hash local: falta {path}", problems)
            continue
        expected_size = row.get("size_bytes")
        if expected_size and path.stat().st_size != int(expected_size):
            fail(f"Hash local: tamano distinto en {path}", problems)
            continue
        if sha256(path).lower() != row[hash_column].lower():
            fail(f"Hash local: contenido distinto en {path}", problems)
            continue
        checked += 1
    return checked


def check_frozen_baseline(problems: list[str]) -> None:
    baseline = ROOT / "baselines" / "stable_20260725"
    manifest = baseline / "SHA256SUMS.csv"
    if not manifest.exists():
        fail("Falta la instantanea estable stable_20260725", problems)
        return
    checked = verify_hash_csv(
        baseline,
        manifest,
        "relative_path",
        "sha256",
        problems,
    )
    print(f"[OK] Linea base congelada: {checked} archivos verificados")


def check_firmware_profiles(problems: list[str]) -> None:
    releases = (
        ("roi_v1_2", ("optimized", "ansi")),
        ("roi_v1_2_1", ("ansi",)),
    )
    for release, profiles in releases:
        profiles_root = ROOT / "firmware" / "experiments" / release
        for profile in profiles:
            check_firmware_profile(
                profiles_root,
                release,
                profile,
                problems,
            )


def check_firmware_profile(
    profiles_root: Path,
    release: str,
    profile: str,
    problems: list[str],
) -> None:
    root = profiles_root / profile
    manifest = root / "sha256.csv"
    app = root / "esp32_s3_eye_grape_ai.bin"
    if not manifest.exists() or not app.exists():
        fail(
            f"Firmware experimental incompleto: {release}/{profile}",
            problems,
        )
        return
    checked = verify_hash_csv(
        root,
        manifest,
        "File",
        "SHA256",
        problems,
    )
    if app.stat().st_size >= MAX_APP_PARTITION_BYTES:
        fail(
            f"Firmware {profile} excede la particion de 6 MiB",
            problems,
        )
    print(
        f"[OK] Firmware {release}/{profile}: {checked} archivos, "
        f"app={app.stat().st_size:,} bytes"
    )


def check_models(problems: list[str]) -> None:
    model_path = ROOT / "models" / "grape_leaf_mobilenetv2_int8.tflite"
    source_path = (
        ROOT
        / "firmware"
        / "source"
        / "main"
        / "model"
        / "grape_leaf_model_data.cc"
    )
    if not model_path.exists() or not source_path.exists():
        return

    model = model_path.read_bytes()
    model_hash = hashlib.sha256(model).hexdigest()
    if model_hash != EXPECTED_MODEL_SHA256:
        fail(f"SHA-256 inesperado para el TFLite: {model_hash}", problems)

    source = source_path.read_text(encoding="ascii")
    embedded = bytes(
        int(value, 16) for value in re.findall(r"0x([0-9a-fA-F]{2})", source)
    )
    if model != embedded:
        fail("El modelo TFLite no coincide con el arreglo del firmware", problems)
    print(f"[OK] Modelo: {len(model):,} bytes, SHA-256 verificado")


def check_notebooks(problems: list[str]) -> None:
    notebooks = sorted((ROOT / "python" / "notebooks").glob("*.ipynb"))
    for path in notebooks:
        try:
            notebook = json.loads(path.read_text(encoding="utf-8"))
            if notebook.get("nbformat") != 4:
                raise ValueError("nbformat no es 4")
        except Exception as error:
            fail(f"Notebook invalido {path.name}: {error}", problems)
    print(f"[OK] Notebooks: {len(notebooks)}")


def check_manifest(problems: list[str]) -> None:
    manifest_path = ROOT / "MANIFEST_SHA256.csv"
    if not manifest_path.exists():
        fail("Falta MANIFEST_SHA256.csv", problems)
        return

    checked = 0
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            path = ROOT / Path(row["path"])
            if not path.exists():
                fail(f"Manifest: falta {row['path']}", problems)
                continue
            if path.stat().st_size != int(row["bytes"]):
                fail(f"Manifest: tamaño distinto en {row['path']}", problems)
                continue
            if sha256(path).lower() != row["sha256"].lower():
                fail(f"Manifest: hash distinto en {row['path']}", problems)
                continue
            checked += 1
    print(f"[OK] Manifest SHA-256: {checked} archivos")


def main() -> int:
    print(f"Verificando: {ROOT}")
    problems: list[str] = []
    check_required(problems)
    check_python(problems)
    check_dataset(problems)
    check_grouped_splits(problems)
    check_captures(problems)
    check_models(problems)
    check_frozen_baseline(problems)
    check_firmware_profiles(problems)
    check_notebooks(problems)
    check_manifest(problems)
    print(f"Problemas: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
