from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
from PIL import Image
import tensorflow as tf


DEFAULT_LABELS = (
    "bacteriana",
    "mildiu",
    "oidio",
    "saludables",
    "no_hoja",
)


def quantize(values: np.ndarray, details: dict) -> np.ndarray:
    dtype = np.dtype(details["dtype"])
    scale, zero_point = details["quantization"]
    if not np.issubdtype(dtype, np.integer) or scale == 0:
        return values.astype(dtype)
    limits = np.iinfo(dtype)
    result = np.rint(values / scale + zero_point)
    return np.clip(result, limits.min, limits.max).astype(dtype)


def dequantize(values: np.ndarray, details: dict) -> np.ndarray:
    scale, zero_point = details["quantization"]
    if scale == 0:
        return values.astype(np.float32)
    return (values.astype(np.float32) - zero_point) * scale


def prepare_image(path: Path, details: dict) -> np.ndarray:
    _, height, width, channels = details["shape"]
    if channels != 3:
        raise ValueError(f"El modelo espera {channels} canales.")
    image = Image.open(path).convert("RGB").resize(
        (int(width), int(height)), Image.Resampling.BILINEAR
    )
    values = np.asarray(image, dtype=np.float32)
    scale, _ = details["quantization"]
    if np.dtype(details["dtype"]) == np.dtype(np.int8) and 0 < scale < 0.1:
        values = values / 127.5 - 1.0
    return np.expand_dims(quantize(values, details), axis=0)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prueba local de un TFLite experimental no publicado."
    )
    parser.add_argument("image", type=Path, help="Imagen que se desea evaluar.")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument(
        "--labels",
        nargs="+",
        default=list(DEFAULT_LABELS),
        help="Etiquetas en el orden exacto de salida.",
    )
    args = parser.parse_args()

    if not args.image.is_file():
        raise FileNotFoundError(f"No existe la imagen: {args.image}")
    if not args.model.is_file():
        raise FileNotFoundError(f"No existe el modelo: {args.model}")

    interpreter = tf.lite.Interpreter(model_path=str(args.model))
    interpreter.allocate_tensors()
    input_details = interpreter.get_input_details()[0]
    output_details = interpreter.get_output_details()[0]
    if int(output_details["shape"][-1]) != len(args.labels):
        raise ValueError(
            "La cantidad de etiquetas no coincide con la salida del modelo."
        )

    tensor = prepare_image(args.image, input_details)
    started = time.perf_counter()
    interpreter.set_tensor(input_details["index"], tensor)
    interpreter.invoke()
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    output = dequantize(
        interpreter.get_tensor(output_details["index"])[0], output_details
    )
    ranking = sorted(
        zip(args.labels, output.tolist()),
        key=lambda item: item[1],
        reverse=True,
    )
    margin = ranking[0][1] - ranking[1][1]

    print(f"\nModelo: {args.model}")
    print(f"Imagen: {args.image}\n")
    for label, probability in ranking:
        print(f"  {label:12s} {probability * 100:7.2f}%")
    print(
        f"\nPrediccion experimental: {ranking[0][0]} "
        f"({ranking[0][1] * 100:.2f}%)"
    )
    print(f"Margen: {margin * 100:.2f}% | Inferencia: {elapsed_ms:.1f} ms")
    if ranking[0][1] < 0.60 or margin < 0.15:
        print("Estado: NO CONCLUYENTE")
    else:
        print("Estado: concluyente")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
