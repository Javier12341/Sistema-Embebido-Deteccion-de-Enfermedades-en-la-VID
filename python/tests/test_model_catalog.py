from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

PYTHON_SRC = Path(__file__).resolve().parents[1] / "src"
if str(PYTHON_SRC) not in sys.path:
    sys.path.insert(0, str(PYTHON_SRC))

from grape_app.model_catalog import ModelCatalog


class ModelCatalogTests(unittest.TestCase):
    def test_catalog_only_exposes_existing_published_models(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model_path = root / "model.tflite"
            model_path.write_bytes(b"model")
            sha = hashlib.sha256(b"model").hexdigest()
            registry = {
                "models": [
                    {
                        "model_id": "ready",
                        "display_name": "Ready",
                        "backend": "tflite",
                        "path": "model.tflite",
                        "labels": ["a", "b"],
                        "input_shape": [8, 8, 3],
                        "target": "test",
                        "domain": "test",
                        "preprocessing": "embedded_0_255",
                        "status": "published",
                        "sha256": sha,
                        "architecture": "test",
                        "version": "1",
                        "metrics": {},
                    },
                    {
                        "model_id": "experimental",
                        "display_name": "Experimental",
                        "backend": "tflite",
                        "path": "model.tflite",
                        "labels": ["a", "b"],
                        "input_shape": [8, 8, 3],
                        "target": "test",
                        "domain": "test",
                        "preprocessing": "embedded_0_255",
                        "status": "experimental",
                        "sha256": sha,
                        "architecture": "test",
                        "version": "0.1",
                        "metrics": {},
                    },
                    {
                        "model_id": "pending",
                        "display_name": "Pending",
                        "backend": "keras",
                        "path": "missing.keras",
                        "labels": ["a", "b"],
                        "input_shape": [8, 8, 3],
                        "target": "test",
                        "domain": "test",
                        "status": "candidate",
                        "sha256": "",
                        "architecture": "test",
                        "version": "0",
                        "metrics": {},
                    },
                ]
            }
            registry_path = root / "models" / "registry.json"
            registry_path.parent.mkdir()
            registry_path.write_text(json.dumps(registry), encoding="utf-8")
            catalog = ModelCatalog(registry_path)
            self.assertEqual(
                [entry.model_id for entry in catalog.published()],
                ["ready"],
            )
            self.assertFalse(catalog.get("pending").available)
            self.assertTrue(catalog.get("experimental").loadable)
            self.assertTrue(catalog.get("experimental").verify_hash())
            self.assertNotIn(
                "experimental",
                [entry.model_id for entry in catalog.published()],
            )


if __name__ == "__main__":
    unittest.main()
