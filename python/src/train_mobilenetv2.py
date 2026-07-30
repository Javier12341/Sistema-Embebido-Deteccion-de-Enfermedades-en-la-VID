from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import tensorflow as tf
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.utils.class_weight import compute_class_weight


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "python" / "config" / "training_config.json"
SPLIT_DIR = PROJECT_ROOT / "data" / "splits"
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "results" / "training"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def load_datasets(config: dict):
    image_size = (config["image_size"], config["image_size"])
    batch_size = config["batch_size"]
    seed = config["random_seed"]

    train_ds = tf.keras.utils.image_dataset_from_directory(
        SPLIT_DIR / "train",
        image_size=image_size,
        batch_size=batch_size,
        label_mode="categorical",
        shuffle=True,
        seed=seed,
    )
    val_ds = tf.keras.utils.image_dataset_from_directory(
        SPLIT_DIR / "val",
        image_size=image_size,
        batch_size=batch_size,
        label_mode="categorical",
        shuffle=False,
    )
    test_ds = tf.keras.utils.image_dataset_from_directory(
        SPLIT_DIR / "test",
        image_size=image_size,
        batch_size=batch_size,
        label_mode="categorical",
        shuffle=False,
    )

    autotune = tf.data.AUTOTUNE
    return (
        train_ds.prefetch(autotune),
        val_ds.prefetch(autotune),
        test_ds.prefetch(autotune),
        train_ds.class_names,
    )


def calculate_class_weights(train_dir: Path, class_names: list[str]) -> dict[int, float]:
    labels = []
    for index, class_name in enumerate(class_names):
        count = len(list((train_dir / class_name).glob("*")))
        labels.extend([index] * count)

    weights = compute_class_weight(
        class_weight="balanced",
        classes=np.arange(len(class_names)),
        y=np.array(labels),
    )
    return {index: float(weight) for index, weight in enumerate(weights)}


def build_model(config: dict, num_classes: int) -> tf.keras.Model:
    image_size = config["image_size"]
    dropout = config["dropout"]

    data_augmentation = tf.keras.Sequential(
        [
            tf.keras.layers.RandomFlip("horizontal_and_vertical"),
            tf.keras.layers.RandomRotation(0.08),
            tf.keras.layers.RandomZoom(0.10),
            tf.keras.layers.RandomContrast(0.10),
        ],
        name="data_augmentation",
    )

    inputs = tf.keras.Input(shape=(image_size, image_size, 3), name="image")
    x = data_augmentation(inputs)
    x = tf.keras.applications.mobilenet_v2.preprocess_input(x)

    base_model = tf.keras.applications.MobileNetV2(
        input_shape=(image_size, image_size, 3),
        include_top=False,
        weights="imagenet",
    )
    base_model.trainable = False

    x = base_model(x, training=False)
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(dropout)(x)
    outputs = tf.keras.layers.Dense(num_classes, activation="softmax", name="class_probabilities")(x)

    model = tf.keras.Model(inputs, outputs, name=config["model_name"])
    model.compile(
        optimizer=tf.keras.optimizers.Adam(config["learning_rate_initial"]),
        loss="categorical_crossentropy",
        metrics=["accuracy"],
    )
    return model


def fine_tune_model(model: tf.keras.Model, config: dict) -> tf.keras.Model:
    base_model = next(layer for layer in model.layers if layer.name.startswith("mobilenetv2"))
    base_model.trainable = True

    fine_tune_from = config["fine_tune_from_layer"]
    for layer in base_model.layers[:fine_tune_from]:
        layer.trainable = False

    model.compile(
        optimizer=tf.keras.optimizers.Adam(config["learning_rate_fine_tune"]),
        loss="categorical_crossentropy",
        metrics=["accuracy"],
    )
    return model


def plot_history(history_parts: list[tf.keras.callbacks.History], output_path: Path) -> None:
    accuracy = []
    val_accuracy = []
    loss = []
    val_loss = []

    for history in history_parts:
        accuracy.extend(history.history.get("accuracy", []))
        val_accuracy.extend(history.history.get("val_accuracy", []))
        loss.extend(history.history.get("loss", []))
        val_loss.extend(history.history.get("val_loss", []))

    epochs = range(1, len(accuracy) + 1)
    plt.figure(figsize=(12, 5))

    plt.subplot(1, 2, 1)
    plt.plot(epochs, accuracy, label="train")
    plt.plot(epochs, val_accuracy, label="val")
    plt.title("Accuracy")
    plt.xlabel("Epoch")
    plt.ylabel("Accuracy")
    plt.legend()

    plt.subplot(1, 2, 2)
    plt.plot(epochs, loss, label="train")
    plt.plot(epochs, val_loss, label="val")
    plt.title("Loss")
    plt.xlabel("Epoch")
    plt.ylabel("Loss")
    plt.legend()

    plt.tight_layout()
    plt.savefig(output_path, dpi=160)
    plt.close()


def save_history(history_parts: list[tf.keras.callbacks.History], output_path: Path) -> None:
    merged = {"accuracy": [], "val_accuracy": [], "loss": [], "val_loss": []}
    for history in history_parts:
        for key in merged:
            merged[key].extend([float(value) for value in history.history.get(key, [])])

    output_path.write_text(json.dumps(merged, indent=2), encoding="utf-8")


def evaluate_model(model: tf.keras.Model, test_ds, class_names: list[str]) -> None:
    y_true = []
    y_pred = []

    for images, labels in test_ds:
        predictions = model.predict(images, verbose=0)
        y_true.extend(np.argmax(labels.numpy(), axis=1))
        y_pred.extend(np.argmax(predictions, axis=1))

    report = classification_report(y_true, y_pred, target_names=class_names, digits=4)
    (REPORTS_DIR / "classification_report.txt").write_text(report, encoding="utf-8")

    matrix = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(8, 6))
    sns.heatmap(
        matrix,
        annot=True,
        fmt="d",
        cmap="Greens",
        xticklabels=class_names,
        yticklabels=class_names,
    )
    plt.title("Matriz de confusion - test")
    plt.xlabel("Prediccion")
    plt.ylabel("Clase real")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "confusion_matrix.png", dpi=160)
    plt.close()


def make_callbacks(stage: str) -> list[tf.keras.callbacks.Callback]:
    return [
        tf.keras.callbacks.CSVLogger(
            filename=REPORTS_DIR / f"training_log_{stage}.csv",
            append=False,
        ),
        tf.keras.callbacks.ModelCheckpoint(
            filepath=MODELS_DIR / f"best_{stage}_model.keras",
            monitor="val_accuracy",
            save_best_only=True,
        ),
        tf.keras.callbacks.EarlyStopping(
            monitor="val_loss",
            patience=6,
            restore_best_weights=True,
        ),
        tf.keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.4,
            patience=3,
            min_lr=1e-6,
        ),
    ]


def main() -> None:
    config = load_config()
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    train_ds, val_ds, test_ds, class_names = load_datasets(config)
    if class_names != config["labels"]:
        print("Aviso: el orden detectado de clases difiere del config.")
        print(f"Detectado: {class_names}")
        print(f"Config:    {config['labels']}")

    class_weights = calculate_class_weights(SPLIT_DIR / "train", class_names)
    (REPORTS_DIR / "class_weights.json").write_text(
        json.dumps(class_weights, indent=2),
        encoding="utf-8",
    )

    model = build_model(config, num_classes=len(class_names))

    initial_history = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=config["initial_epochs"],
        class_weight=class_weights,
        callbacks=make_callbacks("initial"),
        verbose=2,
    )

    model = fine_tune_model(model, config)
    fine_history = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=config["fine_tune_epochs"],
        class_weight=class_weights,
        callbacks=make_callbacks("finetuned"),
        verbose=2,
    )

    model.save(MODELS_DIR / "final_model.keras")
    save_history([initial_history, fine_history], REPORTS_DIR / "training_history.json")
    plot_history([initial_history, fine_history], REPORTS_DIR / "training_curves.png")
    evaluate_model(model, test_ds, class_names)

    print("Entrenamiento terminado.")
    print(f"Modelo final: {MODELS_DIR / 'final_model.keras'}")
    print(f"Reportes: {REPORTS_DIR}")


if __name__ == "__main__":
    main()

