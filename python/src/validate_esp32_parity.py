from __future__ import annotations

import argparse
import csv
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from grape_app.core import (
    DEFAULT_MODEL,
    PROJECT_ROOT,
    TFLiteClassifier,
    compare_predictions,
    rgb565_to_rgb888,
)
from grape_app.esp_client import Esp32Client


REPORTS_DIR = PROJECT_ROOT / "results" / "parity"


def wait_for_prediction(
    client: Esp32Client,
    request_id: int,
    timeout_seconds: float,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        prediction = client.prediction()
        if (
            prediction.get("valid")
            and not prediction.get("running")
            and int(prediction.get("request_id", 0)) == request_id
        ):
            return prediction
        time.sleep(0.20)
    raise TimeoutError(f"La inferencia #{request_id} no termino a tiempo.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compara ESP32 y laptop usando exactamente el mismo frame RGB565."
    )
    parser.add_argument("--count", type=int, default=20, help="Cantidad de pruebas.")
    parser.add_argument("--timeout", type=float, default=15.0)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    args = parser.parse_args()

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    classifier = TFLiteClassifier(args.model)
    client = Esp32Client()
    rows: list[dict[str, Any]] = []

    try:
        status = client.status()
        print(
            f"ESP32 conectado. Firmware={status.get('firmware')} "
            f"frame={status.get('latest_frame_id')}"
        )
        for index in range(1, args.count + 1):
            accepted = client.infer()
            request_id = int(accepted["request_id"])
            esp_prediction = wait_for_prediction(client, request_id, args.timeout)
            frame_id = int(esp_prediction["frame_id"])
            raw_frame, actual_id = client.inference_frame(frame_id)
            if actual_id != frame_id:
                raise ValueError(f"Frame esperado {frame_id}; recibido {actual_id}.")
            esp_input, input_frame_id, firmware_input_hash = (
                client.inference_input(frame_id)
            )
            if input_frame_id != frame_id:
                raise ValueError(
                    f"Tensor esperado para frame {frame_id}; "
                    f"recibido para {input_frame_id}."
                )

            image = rgb565_to_rgb888(raw_frame)
            prepared = classifier.prepare_camera_array(image)
            laptop_input = prepared.tobytes(order="C")
            laptop_prediction = classifier.predict_prepared(prepared)
            comparison = compare_predictions(
                esp_prediction,
                laptop_prediction,
                esp_input,
                laptop_input,
            )
            row = {
                "test": index,
                "request_id": request_id,
                "frame_id": frame_id,
                "esp_class": esp_prediction["class_name"],
                "laptop_class": laptop_prediction.best_label,
                "same_class": comparison["same_class"],
                "max_raw_difference": comparison["max_raw_difference"],
                "input_exact": comparison["input_exact"],
                "input_different_values": comparison["input_different_values"],
                "input_max_difference": comparison["input_max_difference"],
                "esp_input_fnv1a": comparison["esp_input_fnv1a"],
                "laptop_input_fnv1a": comparison["laptop_input_fnv1a"],
                "firmware_input_fnv1a": firmware_input_hash,
                "esp_raw": esp_prediction["raw_scores_int8"],
                "laptop_raw": laptop_prediction.raw_scores,
            }
            rows.append(row)
            print(
                f"[{index:02d}/{args.count}] frame={frame_id} "
                f"ESP={row['esp_class']} laptop={row['laptop_class']} "
                f"entrada={'identica' if row['input_exact'] else 'diferente'} "
                f"clase={'igual' if row['same_class'] else 'diferente'} "
                f"dif_int8={row['max_raw_difference']}"
            )
    finally:
        client.close()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = REPORTS_DIR / f"paridad_esp32_{timestamp}.json"
    csv_path = REPORTS_DIR / f"paridad_esp32_{timestamp}.csv"
    same_class_rate = sum(bool(row["same_class"]) for row in rows) / len(rows)
    exact_input_rate = sum(bool(row["input_exact"]) for row in rows) / len(rows)
    maximum_difference = max(int(row["max_raw_difference"]) for row in rows)
    summary = {
        "tests": len(rows),
        "exact_input_rate": exact_input_rate,
        "same_class_rate": same_class_rate,
        "maximum_int8_difference": maximum_difference,
        "acceptance": (
            exact_input_rate == 1.0
            and same_class_rate == 1.0
            and maximum_difference <= 2
        ),
        "rows": rows,
    }
    json_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        fieldnames = [
            "test",
            "request_id",
            "frame_id",
            "esp_class",
            "laptop_class",
            "same_class",
            "max_raw_difference",
            "input_exact",
            "input_different_values",
            "input_max_difference",
            "esp_input_fnv1a",
            "laptop_input_fnv1a",
            "firmware_input_fnv1a",
            "esp_raw",
            "laptop_raw",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            csv_row = row.copy()
            csv_row["esp_raw"] = json.dumps(csv_row["esp_raw"], sort_keys=True)
            csv_row["laptop_raw"] = json.dumps(
                csv_row["laptop_raw"],
                sort_keys=True,
            )
            writer.writerow(csv_row)

    print(f"\nEntradas int8 identicas: {exact_input_rate * 100:.1f}%")
    print(f"Coincidencia de clase: {same_class_rate * 100:.1f}%")
    print(f"Diferencia int8 maxima: {maximum_difference}")
    print(f"Criterio de aceptacion: {'CUMPLE' if summary['acceptance'] else 'NO CUMPLE'}")
    print(f"Reporte: {json_path}")
    return 0 if summary["acceptance"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

