from __future__ import annotations

import json
from pathlib import Path

import tensorflow as tf


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "python" / "config" / "training_config.json"
SPLIT_DIR = PROJECT_ROOT / "data" / "splits"
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "results" / "training"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def build_inference_model(trained_model: tf.keras.Model, image_size: int) -> tf.keras.Model:
    base_model = next(layer for layer in trained_model.layers if layer.name.startswith("mobilenetv2"))
    classifier = trained_model.get_layer("class_probabilities")

    inputs = tf.keras.Input(shape=(image_size, image_size, 3), name="image")
    x = tf.keras.applications.mobilenet_v2.preprocess_input(inputs)
    x = base_model(x, training=False)
    x = tf.keras.layers.GlobalAveragePooling2D(name="avg_pool")(x)
    outputs = classifier(x)
    return tf.keras.Model(inputs, outputs, name="mobilenetv2_vid_inference")


def representative_dataset(config: dict):
    dataset = tf.keras.utils.image_dataset_from_directory(
        SPLIT_DIR / "train",
        image_size=(config["image_size"], config["image_size"]),
        batch_size=1,
        label_mode=None,
        shuffle=True,
        seed=config["random_seed"],
    ).take(200)

    for image in dataset:
        yield [tf.cast(image, tf.float32)]


def export_float32(model: tf.keras.Model, output_path: Path) -> None:
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    tflite_model = converter.convert()
    output_path.write_bytes(tflite_model)


def export_int8(model: tf.keras.Model, config: dict, output_path: Path) -> None:
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = lambda: representative_dataset(config)
    converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    converter.inference_input_type = tf.int8
    converter.inference_output_type = tf.int8
    tflite_model = converter.convert()
    output_path.write_bytes(tflite_model)


def inspect_tflite(path: Path) -> dict:
    interpreter = tf.lite.Interpreter(model_path=str(path))
    interpreter.allocate_tensors()
    return {
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "input_details": interpreter.get_input_details(),
        "output_details": interpreter.get_output_details(),
    }


def to_jsonable(value):
    if isinstance(value, dict):
        return {key: to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [to_jsonable(item) for item in value]
    if isinstance(value, type):
        return value.__name__
    if hasattr(value, "tolist"):
        return to_jsonable(value.tolist())
    if hasattr(value, "__name__"):
        return value.__name__
    return value


def main() -> None:
    config = load_config()
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    trained_path = MODELS_DIR / "final_model.keras"
    if not trained_path.exists():
        raise FileNotFoundError(f"No se encontro el modelo entrenado: {trained_path}")

    trained_model = tf.keras.models.load_model(trained_path)
    inference_model = build_inference_model(trained_model, config["image_size"])
    inference_model.save(MODELS_DIR / "inference_model.keras")

    float_path = MODELS_DIR / "grape_leaf_mobilenetv2_float32.tflite"
    int8_path = MODELS_DIR / "grape_leaf_mobilenetv2_int8.tflite"

    export_float32(inference_model, float_path)
    export_int8(inference_model, config, int8_path)

    metadata = {
        "labels": config["labels"],
        "source_model": str(trained_path),
        "inference_model": str(MODELS_DIR / "inference_model.keras"),
        "float32": inspect_tflite(float_path),
        "int8": inspect_tflite(int8_path),
    }
    (REPORTS_DIR / "tflite_export_report.json").write_text(
        json.dumps(to_jsonable(metadata), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("Exportacion TFLite terminada.")
    print(f"Float32: {float_path} ({float_path.stat().st_size / 1024:.1f} KB)")
    print(f"Int8:    {int8_path} ({int8_path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()

