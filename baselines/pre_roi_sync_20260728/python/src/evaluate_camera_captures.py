from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

from grape_app.capture_store import CaptureStore
from grape_app.core import CAPTURE_ROOT, LABELS, PROJECT_ROOT


REPORTS_DIR = PROJECT_ROOT / "results" / "camera"


def plot_matrix(
    y_true: list[str],
    y_pred: list[str],
    title: str,
    output_path: Path,
) -> None:
    matrix = confusion_matrix(y_true, y_pred, labels=LABELS)
    plt.figure(figsize=(7.5, 6))
    sns.heatmap(
        matrix,
        annot=True,
        fmt="d",
        cmap="Greens",
        xticklabels=LABELS,
        yticklabels=LABELS,
        cbar=False,
    )
    plt.title(title)
    plt.xlabel("PredicciÃ³n")
    plt.ylabel("Etiqueta real")
    plt.tight_layout()
    plt.savefig(output_path, dpi=180)
    plt.close()


def metrics(y_true: list[str], y_pred: list[str]) -> dict:
    report = classification_report(
        y_true,
        y_pred,
        labels=LABELS,
        target_names=LABELS,
        output_dict=True,
        zero_division=0,
    )
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, labels=LABELS, average="macro")),
        "classification_report": report,
        "confusion_matrix": confusion_matrix(
            y_true,
            y_pred,
            labels=LABELS,
        ).tolist(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evalua capturas etiquetadas obtenidas desde la ESP32-S3-EYE."
    )
    parser.add_argument("--captures", type=Path, default=CAPTURE_ROOT)
    args = parser.parse_args()

    store = CaptureStore(args.captures)
    all_rows = store.rows()
    rows = [row for row in all_rows if row.get("etiqueta_real") in LABELS]
    if not rows:
        raise SystemExit(
            "No hay capturas con etiqueta real. Etiqueta las capturas desde la interfaz."
        )

    y_true = [row["etiqueta_real"] for row in rows]
    y_esp = [row["prediccion_esp"] for row in rows]
    y_laptop = [row["prediccion_laptop"] for row in rows]
    class_counts = Counter(y_true)
    duplicate_frame_ids = [
        frame_id
        for frame_id, count in Counter(row["frame_id"] for row in rows).items()
        if count > 1
    ]

    esp_metrics = metrics(y_true, y_esp)
    laptop_metrics = metrics(y_true, y_laptop)
    agreement = float(np.mean(np.asarray(y_esp) == np.asarray(y_laptop)))
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    esp_matrix_path = REPORTS_DIR / f"camera_confusion_esp32_{timestamp}.png"
    laptop_matrix_path = REPORTS_DIR / f"camera_confusion_laptop_{timestamp}.png"
    plot_matrix(y_true, y_esp, "Matriz de confusiÃ³n - ESP32", esp_matrix_path)
    plot_matrix(
        y_true,
        y_laptop,
        "Matriz de confusiÃ³n - laptop",
        laptop_matrix_path,
    )

    summary = {
        "evaluated_captures": len(rows),
        "class_counts": dict(class_counts),
        "minimum_30_per_class_met": all(class_counts[label] >= 30 for label in LABELS),
        "duplicate_frame_ids": duplicate_frame_ids,
        "esp32": esp_metrics,
        "laptop": laptop_metrics,
        "esp_laptop_agreement": agreement,
        "artifacts": {
            "esp32_confusion_matrix": str(esp_matrix_path),
            "laptop_confusion_matrix": str(laptop_matrix_path),
        },
    }
    output_path = REPORTS_DIR / f"camera_evaluation_{timestamp}.json"
    output_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"Capturas evaluadas: {len(rows)}")
    print(f"Conteo por clase: {dict(class_counts)}")
    print(f"ESP32 macro F1:  {esp_metrics['macro_f1']:.4f}")
    print(f"Laptop macro F1: {laptop_metrics['macro_f1']:.4f}")
    print(f"Acuerdo ESP/laptop: {agreement * 100:.2f}%")
    if duplicate_frame_ids:
        print(f"Advertencia: {len(duplicate_frame_ids)} frame_id repetidos.")
    if not summary["minimum_30_per_class_met"]:
        print("Piloto incompleto: aun no hay 30 capturas independientes por clase.")
    print(f"Reporte: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


