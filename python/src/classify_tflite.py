from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
import tensorflow as tf


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "python" / "config" / "training_config.json"
DEFAULT_MODEL = PROJECT_ROOT / "models" / "grape_leaf_mobilenetv2_int8.tflite"


def load_labels() -> list[str]:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return config["labels"]


def prepare_image(path: Path, input_details: dict) -> np.ndarray:
    _, height, width, channels = input_details["shape"]
    if channels != 3:
        raise ValueError(f"El modelo espera {channels} canales, no RGB.")

    image = Image.open(path).convert("RGB").resize((width, height), Image.Resampling.BILINEAR)
    array = np.asarray(image, dtype=np.float32)

    dtype = input_details["dtype"]
    scale, zero_point = input_details["quantization"]
    if dtype in (np.int8, np.uint8):
        array = array / scale + zero_point
        array = np.clip(array, np.iinfo(dtype).min, np.iinfo(dtype).max).astype(dtype)
    else:
        array = array.astype(dtype)

    return np.expand_dims(array, axis=0)


def classify(model_path: Path, image_path: Path) -> tuple[str, dict[str, float]]:
    labels = load_labels()
    interpreter = tf.lite.Interpreter(model_content=model_path.read_bytes())
    interpreter.allocate_tensors()
    input_details = interpreter.get_input_details()[0]
    output_details = interpreter.get_output_details()[0]

    image = prepare_image(image_path, input_details)
    interpreter.set_tensor(input_details["index"], image)
    interpreter.invoke()
    output = interpreter.get_tensor(output_details["index"])[0]

    scale, zero_point = output_details["quantization"]
    if output_details["dtype"] in (np.int8, np.uint8) and scale > 0:
        output = (output.astype(np.float32) - zero_point) * scale
    else:
        output = output.astype(np.float32)

    scores = {label: float(score) for label, score in zip(labels, output)}
    best_label = max(scores, key=scores.get)
    return best_label, scores


def main() -> None:
    parser = argparse.ArgumentParser(description="Clasificar hoja de vid con modelo TFLite.")
    parser.add_argument("image", help="Ruta de la imagen.")
    parser.add_argument("--model", default=str(DEFAULT_MODEL), help="Ruta del modelo .tflite.")
    args = parser.parse_args()

    best_label, scores = classify(Path(args.model), Path(args.image))
    print("\nResultados:")
    for label, score in sorted(scores.items(), key=lambda item: item[1], reverse=True):
        print(f"  {label:12s}: {score * 100:6.2f}%")
    print(f"\nDiagnostico: {best_label} ({scores[best_label] * 100:.2f}%)")


if __name__ == "__main__":
    main()

