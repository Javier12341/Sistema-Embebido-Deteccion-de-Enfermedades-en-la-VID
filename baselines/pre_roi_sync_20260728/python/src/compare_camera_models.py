from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image
from sklearn.metrics import classification_report, f1_score

from grape_app.capture_store import CaptureStore
from grape_app.core import CAPTURE_ROOT, DEFAULT_MODEL, LABELS, PROJECT_ROOT, TFLiteClassifier


REPORTS_DIR = PROJECT_ROOT / "results" / "camera"


def parse_model(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("Usa nombre=ruta_al_modelo.tflite")
    name, path = value.split("=", 1)
    return name.strip(), Path(path).expanduser()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compara modelos TFLite sobre las mismas capturas de camara."
    )
    parser.add_argument(
        "--model",
        action="append",
        type=parse_model,
        help="Modelo en formato nombre=ruta.tflite. El primero es la linea base.",
    )
    parser.add_argument("--captures", type=Path, default=CAPTURE_ROOT)
    args = parser.parse_args()

    models = args.model or [("actual_160", DEFAULT_MODEL)]
    store = CaptureStore(args.captures)
    rows = [row for row in store.rows() if row.get("etiqueta_real") in LABELS]
    if not rows:
        raise SystemExit("No hay capturas etiquetadas para comparar.")

    images: list[np.ndarray] = []
    y_true: list[str] = []
    for row in rows:
        image_path = store.root / row["archivo"]
        images.append(np.asarray(Image.open(image_path).convert("RGB")))
        y_true.append(row["etiqueta_real"])

    results: dict[str, dict] = {}
    for name, model_path in models:
        classifier = TFLiteClassifier(model_path)
        predictions: list[str] = []
        latencies: list[float] = []
        for image in images:
            started = time.perf_counter()
            prediction = classifier.predict_camera_array(image)
            latencies.append((time.perf_counter() - started) * 1000.0)
            predictions.append(prediction.best_label)

        report = classification_report(
            y_true,
            predictions,
            labels=LABELS,
            target_names=LABELS,
            output_dict=True,
            zero_division=0,
        )
        results[name] = {
            "path": str(model_path),
            "size_bytes": model_path.stat().st_size,
            "macro_f1": float(
                f1_score(y_true, predictions, labels=LABELS, average="macro")
            ),
            "median_latency_ms": float(np.median(latencies)),
            "recall_by_class": {
                label: float(report[label]["recall"]) for label in LABELS
            },
        }

    baseline_name = models[0][0]
    baseline_f1 = results[baseline_name]["macro_f1"]
    for name, result in results.items():
        recalls = result["recall_by_class"].values()
        result["replacement_gate"] = {
            "macro_f1_gain": result["macro_f1"] - baseline_f1,
            "gain_at_least_5_points": result["macro_f1"] >= baseline_f1 + 0.05,
            "all_recalls_at_least_70_percent": all(value >= 0.70 for value in recalls),
            "passes": (
                result["macro_f1"] >= baseline_f1 + 0.05
                and all(value >= 0.70 for value in recalls)
            ),
        }

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"camera_model_comparison_{timestamp}.json"
    output_path.write_text(
        json.dumps(
            {
                "captures": len(rows),
                "baseline": baseline_name,
                "results": results,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    for name, result in results.items():
        print(
            f"{name}: macro_F1={result['macro_f1']:.4f}, "
            f"mediana={result['median_latency_ms']:.1f} ms, "
            f"tamano={result['size_bytes'] / 1024:.1f} KiB, "
            f"reemplaza={'SI' if result['replacement_gate']['passes'] else 'NO'}"
        )
    print(f"Reporte: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


