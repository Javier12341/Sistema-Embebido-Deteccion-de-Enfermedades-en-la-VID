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


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prueba local de un modelo Keras experimental no publicado."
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

    model = tf.keras.models.load_model(args.model, compile=False)
    _, height, width, channels = model.input_shape
    if channels != 3:
        raise ValueError(f"El modelo espera {channels} canales.")
    if int(model.output_shape[-1]) != len(args.labels):
        raise ValueError(
            "La cantidad de etiquetas no coincide con la salida del modelo."
        )

    image = Image.open(args.image).convert("RGB").resize(
        (int(width), int(height)), Image.Resampling.BILINEAR
    )
    tensor = np.expand_dims(np.asarray(image, dtype=np.float32), axis=0)
    model(tensor, training=False)
    started = time.perf_counter()
    output = np.asarray(model(tensor, training=False))[0]
    elapsed_ms = (time.perf_counter() - started) * 1000.0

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
