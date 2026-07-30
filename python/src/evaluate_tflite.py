from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from sklearn.metrics import classification_report, confusion_matrix
import tensorflow as tf

from classify_tflite import DEFAULT_MODEL, load_labels, prepare_image


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SPLIT_DIR = PROJECT_ROOT / "data" / "splits"
REPORTS_DIR = PROJECT_ROOT / "results" / "training"


def iter_test_images(labels: list[str]):
    for label_index, label in enumerate(labels):
        for path in sorted((SPLIT_DIR / "test" / label).glob("*")):
            if path.is_file():
                yield label_index, label, path


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluar modelo TFLite en el conjunto test.")
    parser.add_argument("--model", default=str(DEFAULT_MODEL), help="Ruta del modelo .tflite.")
    args = parser.parse_args()

    labels = load_labels()
    model_path = Path(args.model)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    interpreter = tf.lite.Interpreter(model_content=model_path.read_bytes())
    interpreter.allocate_tensors()
    input_details = interpreter.get_input_details()[0]
    output_details = interpreter.get_output_details()[0]

    y_true = []
    y_pred = []
    prediction_rows = []

    for true_index, true_label, image_path in iter_test_images(labels):
        image = prepare_image(image_path, input_details)
        interpreter.set_tensor(input_details["index"], image)
        interpreter.invoke()
        output = interpreter.get_tensor(output_details["index"])[0]

        scale, zero_point = output_details["quantization"]
        if output_details["dtype"] in (np.int8, np.uint8) and scale > 0:
            output = (output.astype(np.float32) - zero_point) * scale
        else:
            output = output.astype(np.float32)

        predicted_index = int(np.argmax(output))
        y_true.append(true_index)
        y_pred.append(predicted_index)

        row = {
            "path": image_path.relative_to(PROJECT_ROOT).as_posix(),
            "true_label": true_label,
            "predicted_label": labels[predicted_index],
            "confidence": f"{float(output[predicted_index]):.6f}",
        }
        for label, score in zip(labels, output):
            row[f"score_{label}"] = f"{float(score):.6f}"
        prediction_rows.append(row)

    report = classification_report(y_true, y_pred, target_names=labels, digits=4)
    report_path = REPORTS_DIR / "tflite_int8_classification_report.txt"
    report_path.write_text(report, encoding="utf-8")

    matrix = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(8, 6))
    sns.heatmap(
        matrix,
        annot=True,
        fmt="d",
        cmap="Greens",
        xticklabels=labels,
        yticklabels=labels,
    )
    plt.title("Matriz de confusion TFLite int8 - test")
    plt.xlabel("Prediccion")
    plt.ylabel("Clase real")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "tflite_int8_confusion_matrix.png", dpi=160)
    plt.close()

    predictions_path = REPORTS_DIR / "tflite_int8_predictions.csv"
    fieldnames = ["path", "true_label", "predicted_label", "confidence"] + [
        f"score_{label}" for label in labels
    ]
    with predictions_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(prediction_rows)

    print(report)
    print(f"Reporte: {report_path}")
    print(f"Matriz: {REPORTS_DIR / 'tflite_int8_confusion_matrix.png'}")
    print(f"Predicciones: {predictions_path}")


if __name__ == "__main__":
    main()

