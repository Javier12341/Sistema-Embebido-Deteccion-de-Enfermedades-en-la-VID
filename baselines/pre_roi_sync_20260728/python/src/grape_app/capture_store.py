from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .core import CAPTURE_ROOT, LABELS, fnv1a32


CSV_FIELDS = [
    "fecha",
    "frame_id",
    "archivo",
    "archivo_rgb565",
    "archivo_tensor_esp",
    "archivo_tensor_laptop",
    "archivo_metadatos",
    "etiqueta_real",
    "fuente",
    "prediccion_esp",
    "confianza_esp",
    "prediccion_laptop",
    "confianza_laptop",
    "coincidencia",
    "cuatro_probabilidades_esp",
    "cuatro_probabilidades_laptop",
    "brillo",
    "contraste",
    "nitidez",
    "sombras",
    "sobreexposicion",
    "brillo_lcd",
    "latencia_esp_ms",
    "diferencia_int8_maxima",
    "entrada_identica",
    "valores_entrada_diferentes",
    "diferencia_int8_entrada_maxima",
    "fnv1a_rgb565",
    "fnv1a_tensor_esp",
    "fnv1a_tensor_laptop",
    "fnv1a_tensor_firmware",
    "calidad_valida",
    "puntaje_calidad",
    "motivos_calidad",
    "notas",
]


class CaptureStore:
    def __init__(self, root: Path = CAPTURE_ROOT):
        self.root = Path(root)
        self.images_dir = self.root / "images"
        self.raw_dir = self.root / "rgb565"
        self.esp_tensor_dir = self.root / "tensors" / "esp32"
        self.laptop_tensor_dir = self.root / "tensors" / "laptop"
        self.metadata_dir = self.root / "metadata"
        self.csv_path = self.root / "captures.csv"
        for directory in (
            self.images_dir,
            self.raw_dir,
            self.esp_tensor_dir,
            self.laptop_tensor_dir,
            self.metadata_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def save(
        self,
        analysis: dict[str, Any],
        true_label: str,
        notes: str,
        lcd_brightness: int,
        source: str = "impresa",
    ) -> dict[str, str]:
        image = np.asarray(analysis["image"], dtype=np.uint8)
        rgb565 = bytes(analysis["rgb565"])
        esp_input = bytes(analysis["esp_input"])
        laptop_input = bytes(analysis["laptop_input"])
        esp = analysis["esp"]
        laptop = analysis["laptop"]
        quality = analysis["quality"]
        comparison = analysis["comparison"]
        frame_id = int(esp["frame_id"])
        timestamp = datetime.now()
        safe_label = true_label if true_label in LABELS else "sin_etiquetar"
        basename = (
            f"{timestamp:%Y%m%d_%H%M%S_%f}_"
            f"frame_{frame_id}_{safe_label}"
        )
        image_path = self.images_dir / f"{basename}.png"
        raw_path = self.raw_dir / f"{basename}.rgb565"
        esp_tensor_path = self.esp_tensor_dir / f"{basename}.int8"
        laptop_tensor_path = self.laptop_tensor_dir / f"{basename}.int8"
        metadata_path = self.metadata_dir / f"{basename}.json"
        Image.fromarray(image, mode="RGB").save(image_path, format="PNG")
        raw_path.write_bytes(rgb565)
        esp_tensor_path.write_bytes(esp_input)
        laptop_tensor_path.write_bytes(laptop_input)

        row = {
            "fecha": timestamp.isoformat(timespec="seconds"),
            "frame_id": str(frame_id),
            "archivo": str(image_path.relative_to(self.root)),
            "archivo_rgb565": str(raw_path.relative_to(self.root)),
            "archivo_tensor_esp": str(esp_tensor_path.relative_to(self.root)),
            "archivo_tensor_laptop": str(laptop_tensor_path.relative_to(self.root)),
            "archivo_metadatos": str(metadata_path.relative_to(self.root)),
            "etiqueta_real": true_label or "sin_etiquetar",
            "fuente": source.strip() or "otra",
            "prediccion_esp": str(esp.get("class_name", "")),
            "confianza_esp": f"{float(esp.get('confidence', 0.0)):.8f}",
            "prediccion_laptop": laptop.best_label,
            "confianza_laptop": f"{laptop.confidence:.8f}",
            "coincidencia": "si" if comparison["same_class"] else "no",
            "cuatro_probabilidades_esp": json.dumps(
                esp.get("probabilities", {}),
                ensure_ascii=False,
                sort_keys=True,
            ),
            "cuatro_probabilidades_laptop": json.dumps(
                laptop.scores,
                ensure_ascii=False,
                sort_keys=True,
            ),
            "brillo": f"{float(quality['brightness']):.4f}",
            "contraste": f"{float(quality['contrast']):.4f}",
            "nitidez": f"{float(quality['sharpness']):.4f}",
            "sombras": f"{float(quality['shadows']):.4f}",
            "sobreexposicion": f"{float(quality['overexposed']):.4f}",
            "brillo_lcd": str(int(lcd_brightness)),
            "latencia_esp_ms": str(int(esp.get("latency_ms", 0))),
            "diferencia_int8_maxima": str(int(comparison["max_raw_difference"])),
            "entrada_identica": "si" if comparison.get("input_exact") else "no",
            "valores_entrada_diferentes": str(
                int(comparison.get("input_different_values", -1))
            ),
            "diferencia_int8_entrada_maxima": str(
                int(comparison.get("input_max_difference", -1))
            ),
            "fnv1a_rgb565": f"{fnv1a32(rgb565):08x}",
            "fnv1a_tensor_esp": str(comparison.get("esp_input_fnv1a", "")),
            "fnv1a_tensor_laptop": str(comparison.get("laptop_input_fnv1a", "")),
            "fnv1a_tensor_firmware": str(
                comparison.get("firmware_input_fnv1a", "")
            ),
            "calidad_valida": "si" if quality.get("valid") else "no",
            "puntaje_calidad": f"{float(quality.get('quality_score', 0.0)):.2f}",
            "motivos_calidad": "; ".join(quality.get("reasons", [])),
            "notas": notes.strip(),
        }

        metadata = {
            "registro": row,
            "prediccion_esp32": esp,
            "prediccion_laptop": laptop.as_dict(),
            "comparacion": comparison,
            "calidad": quality,
        }
        metadata_path.write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        with self.csv_path.open("a", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writerow(row)
        return row

    def rows(self) -> list[dict[str, str]]:
        if not self.csv_path.exists():
            return []
        with self.csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))

    def update_label(
        self,
        relative_image_path: str,
        true_label: str,
    ) -> bool:
        normalized_label = true_label if true_label in LABELS else "sin_etiquetar"
        rows = self.rows()
        updated = False
        for row in rows:
            if row.get("archivo") != relative_image_path:
                continue
            row["etiqueta_real"] = normalized_label
            metadata_relative = row.get("archivo_metadatos", "")
            if metadata_relative:
                metadata_path = self.root / metadata_relative
                if metadata_path.exists():
                    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                    metadata.setdefault("registro", {})["etiqueta_real"] = normalized_label
                    metadata_path.write_text(
                        json.dumps(metadata, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
            updated = True
            break
        if updated:
            self._write_rows(rows)
        return updated

    def _ensure_schema(self) -> None:
        if not self.csv_path.exists() or self.csv_path.stat().st_size == 0:
            self._write_rows([])
            return
        with self.csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            current_fields = reader.fieldnames or []
            rows = list(reader)
        if current_fields == CSV_FIELDS:
            return
        backup = self.csv_path.with_name(
            f"{self.csv_path.stem}_antes_esquema_paridad.csv"
        )
        if not backup.exists():
            shutil.copy2(self.csv_path, backup)
        self._write_rows(rows)

    def _write_rows(self, rows: list[dict[str, str]]) -> None:
        temporary = self.csv_path.with_suffix(".csv.tmp")
        with temporary.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=CSV_FIELDS,
                extrasaction="ignore",
            )
            writer.writeheader()
            for row in rows:
                writer.writerow({field: row.get(field, "") for field in CSV_FIELDS})
        temporary.replace(self.csv_path)

