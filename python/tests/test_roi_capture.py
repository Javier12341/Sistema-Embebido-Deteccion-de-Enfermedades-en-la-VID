from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np


SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from grape_app.capture_store import CaptureStore  # noqa: E402
from grape_app.core import (  # noqa: E402
    MODEL_INPUT_BYTES,
    Prediction,
    crop_camera_roi,
    fnv1a32,
    normalize_roi,
    resize_like_firmware,
    rgb565_to_rgb888,
)


class RoiTests(unittest.TestCase):
    def test_roi_is_clamped_to_frame(self) -> None:
        roi = normalize_roi(
            {"enabled": True, "x": 230, "y": -4, "width": 200, "height": 8}
        )
        self.assertEqual(roi["x"], 208)
        self.assertEqual(roi["y"], 0)
        self.assertEqual(roi["width"], 32)
        self.assertEqual(roi["height"], 32)

    def test_crop_and_nearest_resize_match_expected_pixels(self) -> None:
        image = np.arange(40 * 40 * 3, dtype=np.uint8).reshape(40, 40, 3)
        cropped, roi = crop_camera_roi(
            image,
            {"enabled": True, "x": 4, "y": 3, "width": 32, "height": 32},
        )
        self.assertEqual(cropped.shape, (32, 32, 3))
        self.assertTrue(np.array_equal(cropped[0, 0], image[3, 4]))
        resized = resize_like_firmware(cropped, 16, 16)
        self.assertTrue(np.array_equal(resized[1, 1], cropped[2, 2]))
        self.assertEqual(roi["width"], 32)

    def test_rgb565_little_endian_primary_colors(self) -> None:
        pixels = np.asarray([0xF800, 0x07E0, 0x001F], dtype="<u2")
        rgb = rgb565_to_rgb888(pixels.tobytes(), width=3, height=1)
        self.assertTrue(np.array_equal(rgb[0, 0], [255, 0, 0]))
        self.assertTrue(np.array_equal(rgb[0, 1], [0, 255, 0]))
        self.assertTrue(np.array_equal(rgb[0, 2], [0, 0, 255]))


class CaptureStoreTests(unittest.TestCase):
    def test_save_preserves_full_frame_roi_and_tensors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = CaptureStore(root)
            image = np.zeros((240, 240, 3), dtype=np.uint8)
            roi_image = np.full((176, 176, 3), 64, dtype=np.uint8)
            rgb565 = bytes(240 * 240 * 2)
            roi_rgb565 = bytes([0x24, 0x22]) * (176 * 176)
            tensor = bytes(MODEL_INPUT_BYTES)
            prediction = Prediction(
                best_label="bacteriana",
                confidence=0.9,
                margin=0.8,
                scores={
                    "bacteriana": 0.9,
                    "mildiu": 0.05,
                    "oidio": 0.03,
                    "saludables": 0.02,
                },
                raw_scores={
                    "bacteriana": 102,
                    "mildiu": -115,
                    "oidio": -120,
                    "saludables": -123,
                },
                inconclusive=False,
            )
            analysis = {
                "image": image,
                "rgb565": rgb565,
                "roi_image": roi_image,
                "roi_rgb565": roi_rgb565,
                "roi": {
                    "enabled": True,
                    "x": 32,
                    "y": 40,
                    "width": 176,
                    "height": 176,
                },
                "esp_input": tensor,
                "laptop_input": tensor,
                "esp": {
                    "frame_id": 123,
                    "class_name": "bacteriana",
                    "confidence": 0.9,
                    "latency_ms": 1900,
                    "probabilities": prediction.scores,
                },
                "laptop": prediction,
                "quality": {
                    "brightness": 100.0,
                    "contrast": 20.0,
                    "sharpness": 150.0,
                    "shadows": 1.0,
                    "overexposed": 0.0,
                    "valid": True,
                    "quality_score": 95.0,
                    "reasons": [],
                },
                "comparison": {
                    "same_class": True,
                    "max_raw_difference": 0,
                    "input_exact": True,
                    "input_different_values": 0,
                    "input_max_difference": 0,
                    "esp_input_fnv1a": f"{fnv1a32(tensor):08x}",
                    "laptop_input_fnv1a": f"{fnv1a32(tensor):08x}",
                    "firmware_input_fnv1a": f"{fnv1a32(tensor):08x}",
                },
                "device_status": {
                    "firmware": "grape-ai-wifi-1.2.0-roi",
                    "sensor": {"controls": {}},
                },
                "model_sha256": "abc123",
            }

            row = store.save(
                analysis,
                true_label="no_hoja",
                notes="test",
                lcd_brightness=50,
                source="otra",
                source_image_id="negative_001",
            )
            self.assertTrue((root / row["archivo"]).exists())
            self.assertTrue((root / row["archivo_roi"]).exists())
            self.assertEqual(
                (root / row["archivo_roi_rgb565"]).stat().st_size,
                len(roi_rgb565),
            )
            self.assertEqual(row["etiqueta_real"], "no_hoja")
            duplicate = store.find_duplicate(123, row["fnv1a_rgb565"])
            self.assertIsNotNone(duplicate)

            with store.csv_path.open(
                "r", encoding="utf-8-sig", newline=""
            ) as handle:
                stored = list(csv.DictReader(handle))
            self.assertEqual(len(stored), 1)
            self.assertEqual(stored[0]["roi_width"], "176")


if __name__ == "__main__":
    unittest.main()
