from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .config import CAPTURE_ROOT
from .core import CAPTURE_LABELS, fnv1a32


CSV_FIELDS = [
    "fecha",
    "capture_id",
    "frame_id",
    "archivo_completo",
    "archivo_roi",
    "archivo_completo_rgb565",
    "archivo_roi_rgb565",
    "archivo_metadatos",
    "etiqueta_real",
    "fuente",
    "plant_id",
    "specimen_id",
    "source_image_id",
    "cara_hoja",
    "orientacion",
    "tamano_hoja",
    "environment_id",
    "session_id",
    "operador",
    "brillo",
    "contraste",
    "nitidez",
    "sombras",
    "sobreexposicion",
    "calidad_valida",
    "puntaje_calidad",
    "motivos_calidad",
    "roi_enabled",
    "roi_x",
    "roi_y",
    "roi_width",
    "roi_height",
    "camera_format",
    "sensor_settings",
    "firmware_version",
    "metodo_captura",
    "fnv1a_completo_rgb565",
    "fnv1a_roi_rgb565",
    "notas",
]


class CaptureStore:
    def __init__(self, root: Path = CAPTURE_ROOT):
        self.root = Path(root)
        self.full_images = self.root / "images" / "full"
        self.roi_images = self.root / "images" / "roi"
        self.full_raw = self.root / "raw" / "full_rgb565"
        self.roi_raw = self.root / "raw" / "roi_rgb565"
        self.metadata = self.root / "metadata"
        self.csv_path = self.root / "captures.csv"
        for directory in (
            self.full_images,
            self.roi_images,
            self.full_raw,
            self.roi_raw,
            self.metadata,
        ):
            directory.mkdir(parents=True, exist_ok=True)
        if not self.csv_path.exists():
            self._write_rows([])

    def rows(self) -> list[dict[str, str]]:
        if not self.csv_path.exists():
            return []
        with self.csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))

    def find_duplicate(self, frame_id: int, raw_hash: str) -> dict[str, str] | None:
        for row in reversed(self.rows()):
            if row.get("frame_id") == str(frame_id):
                return row
            if row.get("fnv1a_completo_rgb565", "").lower() == raw_hash.lower():
                return row
        return None

    def save(
        self,
        capture: dict[str, Any],
        registration: dict[str, str],
    ) -> dict[str, str]:
        full_image = np.asarray(capture["image"], dtype=np.uint8)
        roi_image = np.asarray(capture["roi_image"], dtype=np.uint8)
        full_raw = bytes(capture["rgb565"])
        roi_raw = bytes(capture["roi_rgb565"])
        frame_id = int(capture["frame_id"])
        roi = capture["roi"]
        quality = capture["quality"]
        timestamp = datetime.now()
        label = registration.get("etiqueta_real", "sin_etiquetar")
        safe_label = label if label in CAPTURE_LABELS else "sin_etiquetar"
        capture_id = f"{timestamp:%Y%m%d_%H%M%S_%f}_frame_{frame_id}"
        basename = f"{capture_id}_{safe_label}"

        full_image_path = self.full_images / f"{basename}.png"
        roi_image_path = self.roi_images / f"{basename}_roi.png"
        full_raw_path = self.full_raw / f"{basename}.rgb565"
        roi_raw_path = self.roi_raw / f"{basename}_roi.rgb565"
        metadata_path = self.metadata / f"{basename}.json"

        Image.fromarray(full_image, mode="RGB").save(full_image_path, format="PNG")
        Image.fromarray(roi_image, mode="RGB").save(roi_image_path, format="PNG")
        full_raw_path.write_bytes(full_raw)
        roi_raw_path.write_bytes(roi_raw)

        relative = lambda path: str(path.relative_to(self.root))
        row = {
            "fecha": timestamp.isoformat(timespec="seconds"),
            "capture_id": capture_id,
            "frame_id": str(frame_id),
            "archivo_completo": relative(full_image_path),
            "archivo_roi": relative(roi_image_path),
            "archivo_completo_rgb565": relative(full_raw_path),
            "archivo_roi_rgb565": relative(roi_raw_path),
            "archivo_metadatos": relative(metadata_path),
            "etiqueta_real": label or "sin_etiquetar",
            "fuente": registration.get("fuente", "hoja_real"),
            "plant_id": registration.get("plant_id", "").strip(),
            "specimen_id": registration.get("specimen_id", "").strip(),
            "source_image_id": registration.get("source_image_id", "").strip(),
            "cara_hoja": registration.get("cara_hoja", "").strip(),
            "orientacion": registration.get("orientacion", "").strip(),
            "tamano_hoja": registration.get("tamano_hoja", "").strip(),
            "environment_id": registration.get("environment_id", "").strip(),
            "session_id": registration.get("session_id", "").strip(),
            "operador": registration.get("operador", "").strip(),
            "brillo": f"{float(quality['brightness']):.4f}",
            "contraste": f"{float(quality['contrast']):.4f}",
            "nitidez": f"{float(quality['sharpness']):.4f}",
            "sombras": f"{float(quality['shadows']):.4f}",
            "sobreexposicion": f"{float(quality['overexposed']):.4f}",
            "calidad_valida": "si" if quality.get("valid") else "no",
            "puntaje_calidad": f"{float(quality.get('quality_score', 0)):.2f}",
            "motivos_calidad": "; ".join(quality.get("reasons", [])),
            "roi_enabled": "si" if roi.get("enabled") else "no",
            "roi_x": str(int(roi.get("x", 0))),
            "roi_y": str(int(roi.get("y", 0))),
            "roi_width": str(int(roi.get("width", roi_image.shape[1]))),
            "roi_height": str(int(roi.get("height", roi_image.shape[0]))),
            "camera_format": "RGB565-LE",
            "sensor_settings": json.dumps(
                capture.get("sensor", {}),
                ensure_ascii=False,
                sort_keys=True,
            ),
            "firmware_version": str(capture.get("firmware", "")),
            "metodo_captura": str(capture.get("capture_method", "")),
            "fnv1a_completo_rgb565": f"{fnv1a32(full_raw):08x}",
            "fnv1a_roi_rgb565": f"{fnv1a32(roi_raw):08x}",
            "notas": registration.get("notas", "").strip(),
        }
        metadata_path.write_text(
            json.dumps(
                {
                    "registro": row,
                    "calidad_roi": quality,
                    "roi": roi,
                    "dispositivo": capture.get("device_status", {}),
                    "sensor": capture.get("sensor", {}),
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        with self.csv_path.open("a", encoding="utf-8-sig", newline="") as handle:
            csv.DictWriter(handle, fieldnames=CSV_FIELDS).writerow(row)
        return row

    def _write_rows(self, rows: list[dict[str, str]]) -> None:
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        with self.csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
