from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

import numpy as np

from vid_capture.core import (
    crop_camera_roi,
    crop_rgb565,
    fnv1a32,
    normalize_roi,
    rgb565_to_rgb888,
)
from vid_capture.store import CaptureStore


class RoiTests(unittest.TestCase):
    def test_approved_roi(self) -> None:
        self.assertEqual(
            normalize_roi(None),
            {
                "enabled": True,
                "x": 40,
                "y": 55,
                "width": 160,
                "height": 160,
            },
        )

    def test_rgb565_roi_matches_image_crop(self) -> None:
        pixels = np.arange(240 * 240, dtype=np.uint16).reshape(240, 240)
        raw = pixels.astype("<u2").tobytes()
        roi = {"enabled": True, "x": 40, "y": 55, "width": 160, "height": 160}
        cropped_raw, normalized = crop_rgb565(raw, roi)
        full_rgb = rgb565_to_rgb888(raw)
        cropped_rgb, _ = crop_camera_roi(full_rgb, roi)
        decoded_roi = rgb565_to_rgb888(cropped_raw, 160, 160)
        self.assertEqual(normalized, roi)
        self.assertTrue(np.array_equal(decoded_roi, cropped_rgb))


class StoreTests(unittest.TestCase):
    def test_store_saves_full_and_roi_with_same_frame(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = CaptureStore(Path(directory))
            image = np.zeros((240, 240, 3), dtype=np.uint8)
            roi_image = np.full((160, 160, 3), 80, dtype=np.uint8)
            full_raw = bytes(240 * 240 * 2)
            roi_raw = bytes([0x20, 0x04]) * (160 * 160)
            capture = {
                "frame_id": 321,
                "image": image,
                "rgb565": full_raw,
                "roi_image": roi_image,
                "roi_rgb565": roi_raw,
                "roi": {
                    "enabled": True,
                    "x": 40,
                    "y": 55,
                    "width": 160,
                    "height": 160,
                },
                "quality": {
                    "brightness": 100.0,
                    "contrast": 20.0,
                    "sharpness": 100.0,
                    "shadows": 1.0,
                    "overexposed": 0.0,
                    "valid": True,
                    "quality_score": 100.0,
                    "reasons": [],
                },
                "sensor": {},
                "firmware": "test",
                "capture_method": "endpoint_captura",
                "device_status": {},
            }
            registration = {
                "etiqueta_real": "saludables",
                "fuente": "hoja_real",
                "plant_id": "P-SAL-001",
                "specimen_id": "P-SAL-001-H01",
                "source_image_id": "",
                "cara_hoja": "haz",
                "orientacion": "0",
                "tamano_hoja": "grande",
                "environment_id": "CAJA_V1",
                "session_id": "TEST",
                "operador": "QA",
                "notas": "",
            }
            row = store.save(capture, registration)
            self.assertEqual(row["frame_id"], "321")
            self.assertTrue((store.root / row["archivo_completo"]).exists())
            self.assertTrue((store.root / row["archivo_roi"]).exists())
            self.assertEqual(
                (store.root / row["archivo_roi_rgb565"]).stat().st_size,
                len(roi_raw),
            )
            self.assertEqual(
                row["fnv1a_completo_rgb565"],
                f"{fnv1a32(full_raw):08x}",
            )
            with store.csv_path.open(
                "r", encoding="utf-8-sig", newline=""
            ) as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 1)


if __name__ == "__main__":
    unittest.main()
