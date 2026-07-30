from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

import numpy as np
import tensorflow as tf
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.utils.class_weight import compute_class_weight


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "python" / "config" / "candidate_models.json"
DEFAULT_SPLITS = PROJECT_ROOT / "data" / "training_5class"
DEFAULT_CAMERA_CALIBRATION = PROJECT_ROOT / "data" / "camera_dataset" / "calibration"
MODELS_DIR = PROJECT_ROOT / "models" / "candidates"
REPORTS_DIR = PROJECT_ROOT / "results" / "candidates"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def set_reproducible_seed(seed: int) -> None:
    np.random.seed(seed)
    tf.random.set_seed(seed)


def load_datasets(
    split_dir: Path,
    image_size: int,
    batch_size: int,
    seed: int,
    class_names: list[str],
):
    common = {
        "image_size": (image_size, image_size),
        "batch_size": batch_size,
        "label_mode": "categorical",
        "class_names": class_names,
    }
    train = tf.keras.utils.image_dataset_from_directory(
        split_dir / "train", shuffle=True, seed=seed, **common
    )
    val = tf.keras.utils.image_dataset_from_directory(
        split_dir / "val", shuffle=False, **common
    )
    test = tf.keras.utils.image_dataset_from_directory(
        split_dir / "test", shuffle=False, **common
    )
    loaded_class_names = train.class_names
    autotune = tf.data.AUTOTUNE
    return (
        train.prefetch(autotune),
        val.prefetch(autotune),
        test.prefetch(autotune),
        loaded_class_names,
    )


def camera_augmentation() -> tf.keras.Sequential:
    return tf.keras.Sequential(
        [
            tf.keras.layers.RandomFlip("horizontal_and_vertical"),
            tf.keras.layers.RandomRotation(0.08, fill_mode="reflect"),
            tf.keras.layers.RandomTranslation(0.08, 0.08, fill_mode="reflect"),
            tf.keras.layers.RandomZoom((-0.12, 0.12), (-0.12, 0.12)),
            tf.keras.layers.RandomContrast(0.20),
            tf.keras.layers.RandomBrightness(0.20, value_range=(0.0, 255.0)),
        ],
        name="camera_augmentation",
    )


def build_mobilenet(spec: dict, classes: int, name: str) -> tf.keras.Model:
    size = spec["image_size"]
    inputs = tf.keras.Input((size, size, 3), name="image_rgb_0_255")
    x = camera_augmentation()(inputs)
    x = tf.keras.layers.Rescaling(1.0 / 127.5, offset=-1.0)(x)
    x = tf.keras.layers.GaussianNoise(0.04)(x)
    backbone = tf.keras.applications.MobileNetV2(
        input_shape=(size, size, 3),
        include_top=False,
        weights="imagenet",
        alpha=spec["alpha"],
    )
    backbone.trainable = False
    x = backbone(x, training=False)
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(spec["dropout"])(x)
    outputs = tf.keras.layers.Dense(classes, activation="softmax")(x)
    return tf.keras.Model(inputs, outputs, name=name)


def build_compact_cnn(spec: dict, classes: int, name: str) -> tf.keras.Model:
    size = spec["image_size"]
    inputs = tf.keras.Input((size, size, 3), name="image_rgb_0_255")
    x = camera_augmentation()(inputs)
    x = tf.keras.layers.Rescaling(1.0 / 255.0)(x)
    x = tf.keras.layers.GaussianNoise(0.02)(x)
    for filters in (16, 32, 64, 96):
        x = tf.keras.layers.SeparableConv2D(
            filters, 3, padding="same", use_bias=False
        )(x)
        x = tf.keras.layers.BatchNormalization()(x)
        x = tf.keras.layers.ReLU()(x)
        x = tf.keras.layers.MaxPool2D()(x)
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(spec["dropout"])(x)
    outputs = tf.keras.layers.Dense(classes, activation="softmax")(x)
    return tf.keras.Model(inputs, outputs, name=name)


def build_model(spec: dict, classes: int, name: str) -> tf.keras.Model:
    if spec["architecture"] == "mobilenetv2":
        return build_mobilenet(spec, classes, name)
    if spec["architecture"] == "compact_cnn":
        return build_compact_cnn(spec, classes, name)
    raise ValueError(f"Arquitectura no soportada: {spec['architecture']}")


def compile_model(model: tf.keras.Model, learning_rate: float) -> None:
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate),
        loss="categorical_crossentropy",
        metrics=["accuracy"],
    )


def class_weights(train_dir: Path, class_names: list[str]) -> dict[int, float]:
    labels: list[int] = []
    for index, class_name in enumerate(class_names):
        count = sum(path.is_file() for path in (train_dir / class_name).iterdir())
        labels.extend([index] * count)
    weights = compute_class_weight(
        class_weight="balanced",
        classes=np.arange(len(class_names)),
        y=np.asarray(labels),
    )
    return {index: float(value) for index, value in enumerate(weights)}


def callbacks(candidate: str, stage: str, patience: int):
    output = MODELS_DIR / candidate
    output.mkdir(parents=True, exist_ok=True)
    return [
        tf.keras.callbacks.EarlyStopping(
            monitor="val_loss", patience=patience, restore_best_weights=True
        ),
        tf.keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss", factor=0.4, patience=3, min_lr=1e-6
        ),
        tf.keras.callbacks.CSVLogger(output / f"training_{stage}.csv"),
    ]


def fine_tune_backbone(model: tf.keras.Model, spec: dict) -> bool:
    if spec["architecture"] != "mobilenetv2":
        return False
    backbone = next(
        layer for layer in model.layers if layer.name.startswith("mobilenetv2")
    )
    backbone.trainable = True
    freeze_until = max(0, len(backbone.layers) - spec["fine_tune_last_layers"])
    for layer in backbone.layers[:freeze_until]:
        layer.trainable = False
    for layer in backbone.layers[freeze_until:]:
        if isinstance(layer, tf.keras.layers.BatchNormalization):
            layer.trainable = False
    return True


def evaluate_keras(model, test_ds, class_names: list[str]) -> dict:
    y_true: list[int] = []
    y_pred: list[int] = []
    latencies: list[float] = []
    for images, labels in test_ds:
        started = time.perf_counter()
        probabilities = model.predict(images, verbose=0)
        latencies.append((time.perf_counter() - started) * 1000 / len(images))
        y_true.extend(np.argmax(labels.numpy(), axis=1).tolist())
        y_pred.extend(np.argmax(probabilities, axis=1).tolist())

    report = classification_report(
        y_true, y_pred, target_names=class_names, output_dict=True, zero_division=0
    )
    return {
        "macro_f1": float(f1_score(y_true, y_pred, average="macro")),
        "recall_by_class": {
            name: float(report[name]["recall"]) for name in class_names
        },
        "median_latency_ms_desktop": float(np.median(latencies)),
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
        "classification_report": report,
    }


def export_int8(
    model: tf.keras.Model,
    train_ds,
    output: Path,
    representative_batches: int,
    camera_calibration_dir: Path | None,
    image_size: int,
    representative_camera_images: int,
) -> None:
    def representative_dataset():
        if camera_calibration_dir is not None:
            extensions = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
            paths = [
                path
                for path in sorted(camera_calibration_dir.rglob("*"))
                if path.is_file() and path.suffix.lower() in extensions
            ]
            for path in paths[:representative_camera_images]:
                image = Image.open(path).convert("RGB").resize(
                    (image_size, image_size),
                    Image.Resampling.BILINEAR,
                )
                array = np.asarray(image, dtype=np.float32)
                yield [np.expand_dims(array, axis=0)]
        for batch_index, (images, _) in enumerate(train_ds):
            if batch_index >= representative_batches:
                break
            for image in images:
                yield [tf.expand_dims(tf.cast(image, tf.float32), axis=0)]

    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = representative_dataset
    converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    converter.inference_input_type = tf.int8
    converter.inference_output_type = tf.int8
    output.write_bytes(converter.convert())


def train_candidate(
    candidate: str,
    spec: dict,
    config: dict,
    split_dir: Path,
    camera_calibration_dir: Path | None,
) -> dict:
    train_ds, val_ds, test_ds, class_names = load_datasets(
        split_dir,
        spec["image_size"],
        config["batch_size"],
        config["random_seed"],
        config["labels"],
    )
    if class_names != config["labels"]:
        raise ValueError(
            f"Orden de clases inesperado: {class_names}; esperado: {config['labels']}"
        )

    weights = class_weights(split_dir / "train", class_names)
    model = build_model(spec, len(class_names), candidate)
    compile_model(model, config["learning_rate_frozen"])
    model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=config["epochs_frozen"],
        class_weight=weights,
        callbacks=callbacks(
            candidate, "frozen", config["early_stopping_patience"]
        ),
        verbose=2,
    )

    if fine_tune_backbone(model, spec):
        compile_model(model, config["learning_rate_finetune"])
        model.fit(
            train_ds,
            validation_data=val_ds,
            epochs=config["epochs_finetune"],
            class_weight=weights,
            callbacks=callbacks(
                candidate, "finetune", config["early_stopping_patience"]
            ),
            verbose=2,
        )

    candidate_dir = MODELS_DIR / candidate
    candidate_dir.mkdir(parents=True, exist_ok=True)
    keras_path = candidate_dir / f"{candidate}.keras"
    tflite_path = candidate_dir / f"{candidate}_int8.tflite"
    model.save(keras_path)
    export_int8(
        model,
        train_ds,
        tflite_path,
        config["representative_batches"],
        camera_calibration_dir,
        spec["image_size"],
        config["representative_camera_images"],
    )

    metrics = evaluate_keras(model, test_ds, class_names)
    metrics.update(
        {
            "candidate": candidate,
            "architecture": spec["architecture"],
            "image_size": spec["image_size"],
            "keras_path": str(keras_path),
            "tflite_path": str(tflite_path),
            "tflite_size_bytes": tflite_path.stat().st_size,
            "class_weights": weights,
            "camera_calibration_dir": (
                str(camera_calibration_dir)
                if camera_calibration_dir is not None
                else None
            ),
        }
    )
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Entrenar candidatos comparables para la ESP32-S3-EYE."
    )
    parser.add_argument("--split-dir", type=Path, default=DEFAULT_SPLITS)
    parser.add_argument(
        "--camera-calibration-dir",
        type=Path,
        default=DEFAULT_CAMERA_CALIBRATION,
        help="ROI reales reservados para calibrar la cuantizacion int8.",
    )
    parser.add_argument(
        "--candidate",
        action="append",
        help="Nombre del candidato. Se puede repetir; por defecto entrena todos.",
    )
    parser.add_argument(
        "--allow-without-camera-pilot",
        action="store_true",
        help=(
            "Permite entrenar antes de reunir el piloto de camara. No se recomienda "
            "para seleccionar el modelo final."
        ),
    )
    args = parser.parse_args()

    if not args.allow_without_camera_pilot:
        capture_csv = (
            PROJECT_ROOT / "data" / "captures" / "captures.csv"
        )
        if not capture_csv.exists():
            raise RuntimeError(
                "Primero reuna y etiquete el piloto de camara. Use "
                "--allow-without-camera-pilot solo para una prueba tecnica."
            )
        with capture_csv.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        unique = {}
        for row in rows:
            label = row.get("etiqueta_real", "")
            if label not in [*load_config()["labels"], "no_hoja"]:
                continue
            key = row.get("fnv1a_rgb565") or row.get("frame_id")
            unique.setdefault(key, row)
        counts = {
            label: sum(
                row.get("etiqueta_real") == label for row in unique.values()
            )
            for label in [*load_config()["labels"], "no_hoja"]
        }
        missing = {label: count for label, count in counts.items() if count < 30}
        if missing:
            raise RuntimeError(
                "Piloto de camara incompleto; se requieren 30 RGB565 unicos "
                f"por clase. Conteos insuficientes: {missing}"
            )
        if not args.camera_calibration_dir.exists():
            raise FileNotFoundError(
                "No existe el directorio de calibracion de camara: "
                f"{args.camera_calibration_dir}"
            )

    config = load_config()
    set_reproducible_seed(config["random_seed"])
    selected = args.candidate or list(config["candidates"])
    unknown = set(selected) - set(config["candidates"])
    if unknown:
        raise ValueError(f"Candidatos desconocidos: {sorted(unknown)}")
    if not args.split_dir.exists():
        raise FileNotFoundError(
            f"No existe {args.split_dir}. Ejecute primero "
            "create_grouped_splits.py --materialize y despues "
            "build_camera_training_splits.py."
        )

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    for candidate in selected:
        print(f"\n=== Entrenando {candidate} ===")
        result = train_candidate(
            candidate,
            config["candidates"][candidate],
            config,
            args.split_dir,
            (
                args.camera_calibration_dir
                if args.camera_calibration_dir.exists()
                else None
            ),
        )
        results.append(result)
        (REPORTS_DIR / f"{candidate}.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    summary_path = REPORTS_DIR / "candidate_training_summary.json"
    summary_path.write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nResultados guardados en {summary_path}")
    print(
        "La seleccion final debe hacerse con compare_camera_models.py sobre "
        "capturas reales independientes."
    )


if __name__ == "__main__":
    main()

