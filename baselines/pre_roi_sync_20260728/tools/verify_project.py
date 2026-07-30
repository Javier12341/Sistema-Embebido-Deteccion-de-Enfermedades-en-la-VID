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
            esp_path = resolved.get("archivo_tensor_esp")
            laptop_path = resolved.get("archivo_tensor_laptop")
            metadata_path = resolved.get("archivo_metadatos")
            if rgb565_path and rgb565_path.stat().st_size != 240 * 240 * 2:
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
    check_captures(problems)
    check_models(problems)
    check_notebooks(problems)
    check_manifest(problems)
    print(f"Problemas: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
