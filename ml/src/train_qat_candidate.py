from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

import keras as keras3
import numpy as np
import tensorflow as tf
import tensorflow_model_optimization as tfmot
import tf_keras as keras2

from train_multicamera import (
    CONFIG_PATH,
    MANIFEST_PATH,
    ROOT,
    RUNS_ROOT,
    candidate_spec,
    load_json,
    load_rows,
    make_dataset,
    metrics,
    predict_dataset,
    sha256_file,
    split_rows,
)


def normalize_dataset(dataset: tf.data.Dataset) -> tf.data.Dataset:
    return dataset.map(
        lambda images, labels, weights: (
            images / 127.5 - 1.0,
            labels,
            weights,
        ),
        num_parallel_calls=tf.data.AUTOTUNE,
    ).prefetch(tf.data.AUTOTUNE)


def build_flat_mobilenetv2(
    source: keras3.Model,
    spec: dict[str, Any],
    class_count: int,
) -> keras2.Model:
    image_size = int(spec["input_size"])
    inputs = keras2.Input(
        (image_size, image_size, 3), name="normalized_rgb_minus1_plus1"
    )
    backbone = keras2.applications.MobileNetV2(
        alpha=float(spec["alpha"]),
        input_shape=(image_size, image_size, 3),
        include_top=False,
        weights=None,
        input_tensor=inputs,
    )
    boundary = max(0, len(backbone.layers) - int(spec["fine_tune_layers"]))
    for layer in backbone.layers[:boundary]:
        layer.trainable = False
    for layer in backbone.layers[boundary:]:
        layer.trainable = not isinstance(
            layer, keras2.layers.BatchNormalization
        )
    x = keras2.layers.GlobalAveragePooling2D()(backbone.output)
    x = keras2.layers.Dropout(float(spec["dropout"]))(x)
    outputs = keras2.layers.Dense(
        class_count, activation="softmax", name="probabilities"
    )(x)
    model = keras2.Model(inputs, outputs, name=f"{spec['id']}_qat_source")
    source_weights = source.get_weights()
    if len(source_weights) != len(model.get_weights()):
        raise RuntimeError(
            "La arquitectura TF-Keras no coincide con los pesos Keras 3."
        )
    model.set_weights(source_weights)
    return model


def verify_transfer(
    source: keras3.Model,
    transferred: keras2.Model,
    image_size: int,
) -> float:
    raw = np.random.default_rng(42).uniform(
        0.0, 255.0, (1, image_size, image_size, 3)
    ).astype(np.float32)
    source_output = np.asarray(source(raw, training=False))
    target_output = np.asarray(
        transferred(raw / 127.5 - 1.0, training=False)
    )
    difference = float(np.max(np.abs(source_output - target_output)))
    if difference > 1e-5:
        raise RuntimeError(
            f"La transferencia de pesos no es equivalente: {difference}"
        )
    return difference


def evaluate_by_domain(
    model: keras2.Model,
    rows: list[dict[str, str]],
    labels: list[str],
    image_size: int,
    batch_size: int,
    target: str,
    seed: int,
) -> dict[str, Any]:
    domains = {
        "combined": rows,
        "legacy": [row for row in rows if row["domain"] == "legacy"],
        "esp32_s3_eye": [
            row for row in rows if row["source_device"] == "esp32_s3_eye"
        ],
        "iphone_13": [
            row for row in rows if row["source_device"] == "iphone_13"
        ],
    }
    result: dict[str, Any] = {}
    for domain, subset in domains.items():
        if not subset:
            continue
        dataset = normalize_dataset(
            make_dataset(
                subset,
                labels,
                image_size,
                batch_size,
                target,
                False,
                seed,
            )
        )
        y_true, probabilities, latency = predict_dataset(model, dataset)
        active_labels = labels[:4] if domain == "legacy" else labels
        domain_metrics = metrics(
            y_true, probabilities, labels, active_labels=active_labels
        )
        domain_metrics["metric_labels"] = active_labels
        domain_metrics["sample_count"] = len(subset)
        domain_metrics["latency_ms_per_image"] = latency
        result[domain] = domain_metrics
    return result


def convert_qat_int8(
    model: keras2.Model,
    representative_rows: list[dict[str, str]],
    image_size: int,
    output_path: Path,
) -> None:
    paths = [row["path"] for row in representative_rows[:200]]

    def representative():
        for path in paths:
            payload = tf.io.read_file(path)
            image = tf.io.decode_image(
                payload, channels=3, expand_animations=False
            )
            image = tf.image.resize(
                image, (image_size, image_size), antialias=True
            )
            normalized = tf.cast(image, tf.float32) / 127.5 - 1.0
            yield [tf.expand_dims(normalized, axis=0)]

    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = representative
    converter.target_spec.supported_ops = [
        tf.lite.OpsSet.TFLITE_BUILTINS_INT8
    ]
    converter.inference_input_type = tf.int8
    converter.inference_output_type = tf.int8
    output_path.write_bytes(converter.convert())


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ajuste consciente de cuantizacion para MobileNetV2."
    )
    parser.add_argument("--target", choices=("eye", "s3"), required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--fold", type=int, choices=range(5), default=0)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=1e-5)
    parser.add_argument(
        "--convert-only",
        action="store_true",
        help="Reutiliza qat_weights.h5 y repite evaluacion/exportacion.",
    )
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    args = parser.parse_args()

    config = load_json(args.config)
    spec = candidate_spec(config, args.target, args.candidate)
    if spec["architecture"] != "mobilenetv2":
        raise ValueError(
            "Este flujo QAT validado admite solamente MobileNetV2."
        )
    labels = list(config["labels"])
    train_rows, validation_rows, _ = split_rows(
        load_rows(args.manifest, args.source_root.resolve()), args.fold
    )
    source_run_dir = (
        RUNS_ROOT / args.target / args.candidate / f"fold_{args.fold}"
    )
    source_run = load_json(source_run_dir / "run.json")
    source_path = Path(source_run["artifacts"]["keras"]["path"])
    source = keras3.models.load_model(source_path, compile=False)

    image_size = int(spec["input_size"])
    transferred = build_flat_mobilenetv2(source, spec, len(labels))
    transfer_difference = verify_transfer(source, transferred, image_size)
    quant_aware = tfmot.quantization.keras.quantize_model(transferred)
    quant_aware.compile(
        optimizer=keras2.optimizers.Adam(args.learning_rate),
        loss="categorical_crossentropy",
        metrics=["accuracy"],
    )

    seed = int(config["seed"]) + args.fold
    batch_size = int(config["training"]["batch_size"])
    train_dataset = normalize_dataset(
        make_dataset(
            train_rows,
            labels,
            image_size,
            batch_size,
            args.target,
            True,
            seed,
        )
    )
    validation_dataset = normalize_dataset(
        make_dataset(
            validation_rows,
            labels,
            image_size,
            batch_size,
            args.target,
            False,
            seed,
        )
    )
    qat_dir = source_run_dir / "qat"
    qat_dir.mkdir(parents=True, exist_ok=True)
    weights_path = qat_dir / "qat_weights.h5"
    if args.convert_only:
        if not weights_path.is_file():
            raise FileNotFoundError(
                f"No existen pesos QAT para reutilizar: {weights_path}"
            )
        quant_aware.load_weights(weights_path)
        elapsed = 0.0
    else:
        started = time.perf_counter()
        quant_aware.fit(
            train_dataset,
            validation_data=validation_dataset,
            epochs=args.epochs,
            callbacks=[
                keras2.callbacks.EarlyStopping(
                    monitor="val_loss", patience=3, restore_best_weights=True
                ),
                keras2.callbacks.ReduceLROnPlateau(
                    monitor="val_loss",
                    patience=2,
                    factor=0.4,
                    min_lr=1e-7,
                ),
                keras2.callbacks.CSVLogger(qat_dir / "history_qat.csv"),
            ],
        )
        elapsed = time.perf_counter() - started
        quant_aware.save_weights(weights_path)
    evaluation = evaluate_by_domain(
        quant_aware,
        validation_rows,
        labels,
        image_size,
        batch_size,
        args.target,
        seed,
    )

    representative = [
        row
        for row in train_rows
        if row["source_device"]
        == config["targets"][args.target]["primary_domain"]
    ]
    if not representative:
        representative = train_rows
    tflite_path = qat_dir / "model_qat_int8.tflite"
    convert_qat_int8(
        quant_aware,
        representative,
        image_size,
        tflite_path,
    )
    report = {
        "target": args.target,
        "candidate": args.candidate,
        "fold": args.fold,
        "status": "qat_candidate_complete",
        "source_model": str(source_path),
        "source_model_sha256": sha256_file(source_path),
        "transfer_max_abs_difference": transfer_difference,
        "epochs_requested": args.epochs,
        "learning_rate": args.learning_rate,
        "mode": "convert_only" if args.convert_only else "train_and_convert",
        "training_seconds": elapsed,
        "evaluation_float_qat": evaluation,
        "artifacts": {
            "qat_weights": {
                "path": str(weights_path),
                "size_bytes": weights_path.stat().st_size,
                "sha256": sha256_file(weights_path),
            },
            "tflite_int8": {
                "path": str(tflite_path),
                "size_bytes": tflite_path.stat().st_size,
                "sha256": sha256_file(tflite_path),
            },
        },
        "publication": "not_published_until_cross_fold_gates_pass",
    }
    (qat_dir / "qat_run.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=True), encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
