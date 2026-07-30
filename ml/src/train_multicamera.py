from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import time
from collections import Counter
from pathlib import Path, PureWindowsPath
from typing import Any

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import numpy as np
import tensorflow as tf
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    recall_score,
)


ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "ml" / "config" / "candidates.json"
MANIFEST_PATH = (
    ROOT
    / "data"
    / "multicamera_v1"
    / "manifests"
    / "master_manifest_v1.csv"
)
RUNS_ROOT = ROOT / "results" / "training_multicamera_v1"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def portable_source_path(raw_path: str, source_root: Path) -> Path:
    direct = Path(raw_path)
    if direct.is_file():
        return direct

    windows_parts = PureWindowsPath(raw_path).parts
    lowered = [part.lower() for part in windows_parts]
    if "vid_ai" in lowered:
        root_index = lowered.index("vid_ai")
        candidate = source_root.joinpath(*windows_parts[root_index + 1 :])
        if candidate.is_file():
            return candidate

    normalized_parts = Path(raw_path.replace("\\", "/")).parts
    normalized_lower = [part.lower() for part in normalized_parts]
    if "vid_ai" in normalized_lower:
        root_index = normalized_lower.index("vid_ai")
        candidate = source_root.joinpath(*normalized_parts[root_index + 1 :])
        if candidate.is_file():
            return candidate

    raise FileNotFoundError(
        f"No se pudo resolver la imagen '{raw_path}' debajo de {source_root}."
    )


def load_rows(path: Path, source_root: Path = ROOT) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        row["path_original"] = row["path"]
        row["path"] = str(portable_source_path(row["path"], source_root))
    return rows


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def candidate_spec(config: dict[str, Any], target: str, candidate: str) -> dict:
    for item in config["targets"][target]["candidates"]:
        if item["id"] == candidate:
            return item
    valid = [item["id"] for item in config["targets"][target]["candidates"]]
    raise ValueError(f"Candidato invalido. Opciones para {target}: {valid}")


def split_rows(
    rows: list[dict[str, str]],
    validation_fold: int,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    cross_validation = [
        row for row in rows if row["evaluation_role"] == "cross_validation"
    ]
    train = [row for row in cross_validation if int(row["fold"]) != validation_fold]
    validation = [
        row for row in cross_validation if int(row["fold"]) == validation_fold
    ]
    external = [
        row for row in rows if row["evaluation_role"] != "cross_validation"
    ]
    train_groups = {row["group_id"] for row in train}
    validation_groups = {row["group_id"] for row in validation}
    overlap = train_groups & validation_groups
    if overlap:
        raise RuntimeError(f"Fuga de grupos entre train/val: {sorted(overlap)[:10]}")
    return train, validation, external


def balanced_limit(
    rows: list[dict[str, str]],
    labels: list[str],
    per_class: int,
) -> list[dict[str, str]]:
    limited: list[dict[str, str]] = []
    for label in labels:
        limited.extend(
            [row for row in rows if row["label"] == label][:per_class]
        )
    return limited


def row_weight(row: dict[str, str], target: str) -> float:
    device = row["source_device"]
    if target == "eye":
        return {"esp32_s3_eye": 1.0, "iphone_13": 0.55}.get(device, 0.45)
    if target == "s3":
        return {"iphone_13": 1.0, "esp32_s3_eye": 0.65}.get(device, 0.50)
    return {"iphone_13": 1.0, "esp32_s3_eye": 1.0}.get(device, 0.75)


def balanced_weights(
    rows: list[dict[str, str]],
    labels: list[str],
    target: str,
) -> np.ndarray:
    counts = Counter(row["label"] for row in rows)
    class_factor = {
        label: len(rows) / (len(labels) * max(1, counts[label])) for label in labels
    }
    weights = np.asarray(
        [class_factor[row["label"]] * row_weight(row, target) for row in rows],
        dtype=np.float32,
    )
    return weights / max(float(weights.mean()), 1e-6)


def decode_image(
    path: tf.Tensor,
    label: tf.Tensor,
    weight: tf.Tensor,
    image_size: int,
) -> tuple[tf.Tensor, tf.Tensor, tf.Tensor]:
    payload = tf.io.read_file(path)
    image = tf.io.decode_image(payload, channels=3, expand_animations=False)
    image.set_shape((None, None, 3))
    image = tf.image.resize(image, (image_size, image_size), antialias=True)
    return tf.cast(image, tf.float32), label, weight


def simulate_rgb565(image: tf.Tensor) -> tf.Tensor:
    red = tf.round(image[..., 0] * (31.0 / 255.0)) * (255.0 / 31.0)
    green = tf.round(image[..., 1] * (63.0 / 255.0)) * (255.0 / 63.0)
    blue = tf.round(image[..., 2] * (31.0 / 255.0)) * (255.0 / 31.0)
    return tf.stack((red, green, blue), axis=-1)


def augment_image(
    image: tf.Tensor,
    label: tf.Tensor,
    weight: tf.Tensor,
    augmenter: tf.keras.Sequential,
) -> tuple[tf.Tensor, tf.Tensor, tf.Tensor]:
    image = augmenter(image, training=True)
    image = tf.image.random_saturation(image, 0.72, 1.28)
    gamma = tf.random.uniform((), 0.78, 1.25)
    image = tf.image.adjust_gamma(tf.clip_by_value(image, 0.0, 255.0), gamma)
    image = tf.cond(
        tf.random.uniform(()) < 0.45,
        lambda: simulate_rgb565(image),
        lambda: image,
    )
    noise = tf.random.normal(tf.shape(image), stddev=tf.random.uniform((), 0.0, 5.0))
    image = tf.clip_by_value(image + noise, 0.0, 255.0)
    return image, label, weight


def make_dataset(
    rows: list[dict[str, str]],
    labels: list[str],
    image_size: int,
    batch_size: int,
    target: str,
    training: bool,
    seed: int,
) -> tf.data.Dataset:
    paths = np.asarray([row["path"] for row in rows])
    indices = np.asarray([labels.index(row["label"]) for row in rows], dtype=np.int32)
    one_hot = tf.one_hot(indices, len(labels))
    weights = balanced_weights(rows, labels, target) if training else np.ones(len(rows))
    dataset = tf.data.Dataset.from_tensor_slices((paths, one_hot, weights))
    if training:
        dataset = dataset.shuffle(len(rows), seed=seed, reshuffle_each_iteration=True)
    dataset = dataset.map(
        lambda path, label, weight: decode_image(
            path, label, weight, image_size
        ),
        num_parallel_calls=tf.data.AUTOTUNE,
    )
    if training:
        augmenter = tf.keras.Sequential(
            [
                tf.keras.layers.RandomFlip("horizontal_and_vertical", seed=seed),
                tf.keras.layers.RandomRotation(
                    0.08, fill_mode="reflect", seed=seed + 1
                ),
                tf.keras.layers.RandomTranslation(
                    0.08, 0.08, fill_mode="reflect", seed=seed + 2
                ),
                tf.keras.layers.RandomZoom(
                    (-0.12, 0.12), (-0.12, 0.12), seed=seed + 3
                ),
                tf.keras.layers.RandomContrast(0.20, seed=seed + 4),
                tf.keras.layers.RandomBrightness(
                    0.18, value_range=(0.0, 255.0), seed=seed + 5
                ),
            ],
            name="training_only_augmentation",
        )
        dataset = dataset.map(
            lambda image, label, weight: augment_image(
                image, label, weight, augmenter
            ),
            num_parallel_calls=tf.data.AUTOTUNE,
        )
    return dataset.batch(batch_size).prefetch(tf.data.AUTOTUNE)


def build_backbone(spec: dict[str, Any]) -> tuple[tf.keras.Model, Any]:
    size = int(spec["input_size"])
    architecture = spec["architecture"]
    kwargs = {
        "input_shape": (size, size, 3),
        "include_top": False,
        "weights": "imagenet",
    }
    if architecture == "mobilenetv2":
        backbone = tf.keras.applications.MobileNetV2(
            alpha=float(spec["alpha"]), **kwargs
        )
        preprocess = tf.keras.layers.Rescaling(1.0 / 127.5, offset=-1.0)
    elif architecture == "mobilenetv3small":
        backbone = tf.keras.applications.MobileNetV3Small(
            alpha=float(spec["alpha"]), include_preprocessing=True, **kwargs
        )
        preprocess = tf.keras.layers.Identity()
    elif architecture == "mobilenetv3large":
        backbone = tf.keras.applications.MobileNetV3Large(
            alpha=float(spec.get("alpha", 1.0)),
            include_preprocessing=True,
            **kwargs,
        )
        preprocess = tf.keras.layers.Identity()
    elif architecture == "efficientnetb0":
        backbone = tf.keras.applications.EfficientNetB0(**kwargs)
        preprocess = tf.keras.layers.Identity()
    elif architecture == "efficientnetv2b0":
        backbone = tf.keras.applications.EfficientNetV2B0(
            include_preprocessing=True, **kwargs
        )
        preprocess = tf.keras.layers.Identity()
    else:
        raise ValueError(f"Backbone no compatible: {architecture}")
    return backbone, preprocess


def build_model(
    spec: dict[str, Any],
    class_count: int,
) -> tuple[tf.keras.Model, tf.keras.Model | None]:
    size = int(spec["input_size"])
    inputs = tf.keras.Input((size, size, 3), name="image_rgb_0_255")
    if spec["architecture"] == "separable_cnn":
        x = tf.keras.layers.Rescaling(1.0 / 255.0)(inputs)
        for filters in (16, 32, 64, 96):
            x = tf.keras.layers.SeparableConv2D(
                filters, 3, padding="same", use_bias=False
            )(x)
            x = tf.keras.layers.BatchNormalization()(x)
            x = tf.keras.layers.ReLU()(x)
            x = tf.keras.layers.MaxPool2D()(x)
        backbone = None
    else:
        backbone, preprocess = build_backbone(spec)
        backbone.trainable = False
        x = backbone(preprocess(inputs), training=False)
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(float(spec["dropout"]))(x)
    outputs = tf.keras.layers.Dense(
        class_count, activation="softmax", name="probabilities"
    )(x)
    return tf.keras.Model(inputs, outputs, name=spec["id"]), backbone


def compile_model(model: tf.keras.Model, learning_rate: float) -> None:
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate),
        loss="categorical_crossentropy",
        metrics=["accuracy"],
    )


def unfreeze_top(backbone: tf.keras.Model | None, layer_count: int) -> bool:
    if backbone is None or layer_count <= 0:
        return False
    backbone.trainable = True
    boundary = max(0, len(backbone.layers) - layer_count)
    for layer in backbone.layers[:boundary]:
        layer.trainable = False
    for layer in backbone.layers[boundary:]:
        if isinstance(layer, tf.keras.layers.BatchNormalization):
            layer.trainable = False
    return True


def callbacks(run_dir: Path, stage: str, patience: int) -> list[Any]:
    return [
        tf.keras.callbacks.EarlyStopping(
            monitor="val_loss",
            patience=patience,
            restore_best_weights=True,
        ),
        tf.keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.4,
            patience=max(2, patience // 2),
            min_lr=1e-6,
        ),
        tf.keras.callbacks.CSVLogger(run_dir / f"history_{stage}.csv"),
    ]


def expected_calibration_error(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    bins: int = 10,
) -> float:
    confidence = probabilities.max(axis=1)
    predictions = probabilities.argmax(axis=1)
    correct = predictions == y_true
    error = 0.0
    for lower in np.linspace(0.0, 1.0, bins, endpoint=False):
        upper = lower + 1.0 / bins
        mask = (confidence >= lower) & (confidence < upper)
        if mask.any():
            error += float(mask.mean()) * abs(
                float(correct[mask].mean()) - float(confidence[mask].mean())
            )
    return error


def predict_dataset(
    model: tf.keras.Model,
    dataset: tf.data.Dataset,
) -> tuple[np.ndarray, np.ndarray, float]:
    y_true: list[np.ndarray] = []
    probabilities: list[np.ndarray] = []
    started = time.perf_counter()
    for images, labels, _ in dataset:
        probabilities.append(np.asarray(model(images, training=False)))
        y_true.append(np.asarray(labels).argmax(axis=1))
    elapsed = time.perf_counter() - started
    return (
        np.concatenate(y_true),
        np.concatenate(probabilities),
        1000.0 * elapsed / max(1, sum(len(values) for values in y_true)),
    )


def metrics(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    labels: list[str],
    active_labels: list[str] | None = None,
) -> dict[str, Any]:
    y_pred = probabilities.argmax(axis=1)
    reported_labels = active_labels or labels
    label_indices = [labels.index(label) for label in reported_labels]
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(
            f1_score(y_true, y_pred, labels=label_indices, average="macro")
        ),
        "recall_per_class": {
            label: float(value)
            for label, value in zip(
                reported_labels,
                recall_score(
                    y_true,
                    y_pred,
                    labels=label_indices,
                    average=None,
                    zero_division=0,
                ),
            )
        },
        "ece_10_bins": expected_calibration_error(y_true, probabilities),
        "confusion_matrix": confusion_matrix(
            y_true, y_pred, labels=label_indices
        ).tolist(),
        "classification_report": classification_report(
            y_true,
            y_pred,
            labels=label_indices,
            target_names=reported_labels,
            output_dict=True,
            zero_division=0,
        ),
    }


def evaluate_by_domain(
    model: tf.keras.Model,
    rows: list[dict[str, str]],
    labels: list[str],
    image_size: int,
    batch_size: int,
    target: str,
    seed: int,
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    domains = {
        "combined": rows,
        "legacy": [row for row in rows if row["domain"] == "legacy"],
        "esp32_s3_eye": [
            row for row in rows if row["source_device"] == "esp32_s3_eye"
        ],
        "iphone_13": [row for row in rows if row["source_device"] == "iphone_13"],
    }
    for domain, subset in domains.items():
        if not subset:
            continue
        dataset = make_dataset(
            subset, labels, image_size, batch_size, target, False, seed
        )
        y_true, probabilities, latency = predict_dataset(model, dataset)
        active_labels = labels[:4] if domain == "legacy" else labels
        domain_metrics = metrics(
            y_true,
            probabilities,
            labels,
            active_labels=active_labels,
        )
        domain_metrics["metric_labels"] = active_labels
        domain_metrics["sample_count"] = len(subset)
        domain_metrics["latency_ms_per_image"] = latency
        result[domain] = domain_metrics
    return result


def convert_int8(
    model: tf.keras.Model,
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
            image = tf.image.resize(image, (image_size, image_size), antialias=True)
            yield [tf.expand_dims(tf.cast(image, tf.float32), axis=0)]

    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = representative
    converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    converter.inference_input_type = tf.int8
    converter.inference_output_type = tf.int8
    output_path.write_bytes(converter.convert())


def write_run_manifest(
    run_dir: Path,
    payload: dict[str, Any],
) -> None:
    (run_dir / "run.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=True),
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Entrenamiento multicamara V1")
    parser.add_argument("--target", choices=("eye", "s3", "laptop"), required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--fold", type=int, choices=range(5), default=0)
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument(
        "--source-root",
        type=Path,
        default=ROOT,
        help="Raiz que contiene data/, usada al reubicar el proyecto o en Colab.",
    )
    parser.add_argument("--epochs-head", type=int)
    parser.add_argument("--epochs-finetune", type=int)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Ejecuta una epoca con una muestra pequena y no publica resultados.",
    )
    args = parser.parse_args()

    config = load_json(args.config)
    spec = candidate_spec(config, args.target, args.candidate)
    labels = list(config["labels"])
    train_rows, validation_rows, external_rows = split_rows(
        load_rows(args.manifest, args.source_root.resolve()), args.fold
    )
    if args.smoke_test:
        train_rows = balanced_limit(train_rows, labels, 20)
        validation_rows = balanced_limit(validation_rows, labels, 8)
    report = {
        "target": args.target,
        "candidate": args.candidate,
        "fold": args.fold,
        "spec": spec,
        "train_samples": len(train_rows),
        "validation_samples": len(validation_rows),
        "external_samples": len(external_rows),
        "train_groups": len({row["group_id"] for row in train_rows}),
        "validation_groups": len({row["group_id"] for row in validation_rows}),
        "manifest_sha256": sha256_file(args.manifest),
        "source_root": str(args.source_root.resolve()),
        "tensorflow": tf.__version__,
    }
    if args.dry_run:
        print(json.dumps(report, indent=2))
        return 0

    seed = int(config["seed"]) + args.fold
    tf.keras.utils.set_random_seed(seed)
    training = config["training"]
    batch_size = int(training["batch_size"])
    image_size = int(spec["input_size"])
    fold_name = (
        f"smoke_fold_{args.fold}" if args.smoke_test else f"fold_{args.fold}"
    )
    run_dir = RUNS_ROOT / args.target / args.candidate / fold_name
    run_dir.mkdir(parents=True, exist_ok=True)
    write_run_manifest(run_dir, {**report, "status": "running"})

    train_dataset = make_dataset(
        train_rows, labels, image_size, batch_size, args.target, True, seed
    )
    validation_dataset = make_dataset(
        validation_rows,
        labels,
        image_size,
        batch_size,
        args.target,
        False,
        seed,
    )
    model, backbone = build_model(spec, len(labels))
    compile_model(model, float(training["learning_rate_head"]))
    head_epochs = (
        1
        if args.smoke_test
        else (args.epochs_head or int(training["epochs_head"]))
    )
    model.fit(
        train_dataset,
        validation_data=validation_dataset,
        epochs=head_epochs,
        callbacks=callbacks(
            run_dir, "head", int(training["early_stopping_patience"])
        ),
    )
    if not args.smoke_test and unfreeze_top(
        backbone, int(spec.get("fine_tune_layers", 0))
    ):
        compile_model(model, float(training["learning_rate_finetune"]))
        fine_epochs = args.epochs_finetune or int(training["epochs_finetune"])
        model.fit(
            train_dataset,
            validation_data=validation_dataset,
            epochs=fine_epochs,
            callbacks=callbacks(
                run_dir,
                "finetune",
                int(training["early_stopping_patience"]),
            ),
        )

    keras_path = run_dir / "model.keras"
    model.save(keras_path)
    evaluation = evaluate_by_domain(
        model,
        validation_rows,
        labels,
        image_size,
        batch_size,
        args.target,
        seed,
    )
    artifacts = {
        "keras": {
            "path": str(keras_path),
            "size_bytes": keras_path.stat().st_size,
            "sha256": sha256_file(keras_path),
        }
    }
    if config["targets"][args.target]["format"] == "int8":
        primary_device = config["targets"][args.target]["primary_domain"]
        representative = [
            row for row in train_rows if row["source_device"] == primary_device
        ]
        if not representative:
            representative = train_rows
        tflite_path = run_dir / "model_int8.tflite"
        convert_int8(model, representative, image_size, tflite_path)
        artifacts["tflite_int8"] = {
            "path": str(tflite_path),
            "size_bytes": tflite_path.stat().st_size,
            "sha256": sha256_file(tflite_path),
        }

    final_report = {
        **report,
        "status": "candidate_complete",
        "labels": labels,
        "evaluation": evaluation,
        "artifacts": artifacts,
        "publication": "not_published_until_cross_fold_gates_pass",
        "smoke_test": args.smoke_test,
    }
    write_run_manifest(run_dir, final_report)
    print(json.dumps(final_report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
