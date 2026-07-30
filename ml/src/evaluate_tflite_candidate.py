from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import tensorflow as tf

from train_multicamera import (
    CONFIG_PATH,
    MANIFEST_PATH,
    ROOT,
    load_json,
    load_rows,
    metrics,
    split_rows,
)


RUNS_ROOT = ROOT / "results" / "training_multicamera_v1"


def quantize(values: np.ndarray, details: dict[str, Any]) -> np.ndarray:
    dtype = np.dtype(details["dtype"])
    scale, zero_point = details["quantization"]
    if not np.issubdtype(dtype, np.integer) or scale == 0:
        return values.astype(dtype)
    limits = np.iinfo(dtype)
    quantized = np.rint(values / scale + zero_point)
    return np.clip(quantized, limits.min, limits.max).astype(dtype)


def dequantize(values: np.ndarray, details: dict[str, Any]) -> np.ndarray:
    scale, zero_point = details["quantization"]
    if scale == 0:
        return values.astype(np.float32)
    return (values.astype(np.float32) - zero_point) * scale


def input_contract(details: dict[str, Any]) -> str:
    dtype = np.dtype(details["dtype"])
    scale, _ = details["quantization"]
    if dtype == np.dtype(np.int8) and 0 < scale < 0.1:
        return "rgb_normalized_minus1_plus1"
    return "rgb_0_255"


def prepare_image(
    path: str, image_size: int, contract: str
) -> np.ndarray:
    payload = tf.io.read_file(path)
    image = tf.io.decode_image(payload, channels=3, expand_animations=False)
    image.set_shape((None, None, 3))
    image = tf.image.resize(image, (image_size, image_size), antialias=True)
    values = np.asarray(image, dtype=np.float32)
    if contract == "rgb_normalized_minus1_plus1":
        values = values / 127.5 - 1.0
    return np.expand_dims(values, axis=0)


def evaluate_rows(
    interpreter: tf.lite.Interpreter,
    rows: list[dict[str, str]],
    labels: list[str],
    image_size: int,
    active_labels: list[str] | None = None,
) -> dict[str, Any]:
    input_details = interpreter.get_input_details()[0]
    output_details = interpreter.get_output_details()[0]
    contract = input_contract(input_details)
    true_indices: list[int] = []
    probabilities: list[np.ndarray] = []
    started = time.perf_counter()

    for row in rows:
        image = prepare_image(row["path"], image_size, contract)
        interpreter.set_tensor(
            input_details["index"], quantize(image, input_details)
        )
        interpreter.invoke()
        output = interpreter.get_tensor(output_details["index"])[0]
        probabilities.append(dequantize(output, output_details))
        true_indices.append(labels.index(row["label"]))

    elapsed = time.perf_counter() - started
    result = metrics(
        np.asarray(true_indices, dtype=np.int32),
        np.asarray(probabilities, dtype=np.float32),
        labels,
        active_labels=active_labels,
    )
    result["metric_labels"] = active_labels or labels
    result["sample_count"] = len(rows)
    result["latency_ms_per_image"] = (
        1000.0 * elapsed / max(1, len(rows))
    )
    return result


def tensor_metadata(details: dict[str, Any]) -> dict[str, Any]:
    scale, zero_point = details["quantization"]
    return {
        "name": details["name"],
        "shape": [int(value) for value in details["shape"]],
        "dtype": np.dtype(details["dtype"]).name,
        "scale": float(scale),
        "zero_point": int(zero_point),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evalua un TFLite candidato sobre el fold que lo genero."
    )
    parser.add_argument("--target", choices=("eye", "s3"), required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--fold", type=int, choices=range(5), default=0)
    parser.add_argument("--artifact", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        help="Ruta del informe; por defecto usa int8_evaluation.json en el fold.",
    )
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    args = parser.parse_args()

    run_dir = RUNS_ROOT / args.target / args.candidate / f"fold_{args.fold}"
    run_path = run_dir / "run.json"
    if not run_path.is_file():
        raise FileNotFoundError(f"No existe la ejecucion: {run_path}")
    run = load_json(run_path)
    artifact = args.artifact or Path(
        run["artifacts"]["tflite_int8"]["path"]
    )
    if not artifact.is_file():
        raise FileNotFoundError(f"No existe el TFLite: {artifact}")

    config = load_json(args.config)
    labels = list(config["labels"])
    _, validation_rows, _ = split_rows(
        load_rows(args.manifest, args.source_root.resolve()), args.fold
    )
    image_size = int(run["spec"]["input_size"])
    interpreter = tf.lite.Interpreter(model_path=str(artifact))
    interpreter.allocate_tensors()

    domains = {
        "combined": validation_rows,
        "legacy": [
            row for row in validation_rows if row["domain"] == "legacy"
        ],
        "esp32_s3_eye": [
            row
            for row in validation_rows
            if row["source_device"] == "esp32_s3_eye"
        ],
        "iphone_13": [
            row
            for row in validation_rows
            if row["source_device"] == "iphone_13"
        ],
    }
    evaluation: dict[str, Any] = {}
    comparison: dict[str, Any] = {}
    for domain, subset in domains.items():
        if not subset:
            continue
        active_labels = labels[:4] if domain == "legacy" else labels
        evaluation[domain] = evaluate_rows(
            interpreter, subset, labels, image_size, active_labels
        )
        float_metrics = run["evaluation"].get(domain, {})
        comparison[domain] = {
            "float_macro_f1": float(float_metrics.get("macro_f1", 0.0)),
            "int8_macro_f1": evaluation[domain]["macro_f1"],
            "macro_f1_drop": float(float_metrics.get("macro_f1", 0.0))
            - evaluation[domain]["macro_f1"],
            "float_accuracy": float(float_metrics.get("accuracy", 0.0)),
            "int8_accuracy": evaluation[domain]["accuracy"],
        }

    input_details = interpreter.get_input_details()[0]
    output_details = interpreter.get_output_details()[0]
    report = {
        "target": args.target,
        "candidate": args.candidate,
        "fold": args.fold,
        "artifact": str(artifact.resolve()),
        "input": {
            **tensor_metadata(input_details),
            "contract": input_contract(input_details),
        },
        "output": tensor_metadata(output_details),
        "evaluation": evaluation,
        "comparison_to_float": comparison,
    }
    output_path = args.output or (run_dir / "int8_evaluation.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=True), encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
