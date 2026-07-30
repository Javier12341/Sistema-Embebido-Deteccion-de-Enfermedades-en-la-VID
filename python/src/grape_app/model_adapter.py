from __future__ import annotations

import threading
from pathlib import Path

import numpy as np
from PIL import Image

from .core import (
    CONFIDENCE_THRESHOLD,
    MARGIN_THRESHOLD,
    Prediction,
    TFLiteClassifier,
)
from .model_catalog import ModelEntry


def _prediction(labels: tuple[str, ...], scores_array: np.ndarray) -> Prediction:
    values = np.asarray(scores_array, dtype=np.float32).reshape(-1)
    if values.size != len(labels):
        raise ValueError(
            f"El modelo produjo {values.size} salidas para {len(labels)} etiquetas."
        )
    scores = {label: float(score) for label, score in zip(labels, values)}
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    best_label, confidence = ordered[0]
    margin = confidence - ordered[1][1]
    return Prediction(
        best_label=best_label,
        confidence=confidence,
        margin=margin,
        scores=scores,
        raw_scores={},
        inconclusive=(
            confidence < CONFIDENCE_THRESHOLD or margin < MARGIN_THRESHOLD
        ),
    )


class KerasClassifier:
    def __init__(self, entry: ModelEntry):
        try:
            import tensorflow as tf
        except ImportError as exc:
            raise RuntimeError(
                "Este modelo requiere TensorFlow. Ejecuta python\\install.bat."
            ) from exc

        self.entry = entry
        self.labels = entry.labels
        self.input_height, self.input_width, channels = entry.input_shape
        if channels != 3:
            raise ValueError(f"Entrada Keras no compatible: {entry.input_shape}")
        self.model = tf.keras.models.load_model(entry.path, compile=False)
        self.lock = threading.Lock()
        output_classes = int(self.model.output_shape[-1])
        if output_classes != len(self.labels):
            raise ValueError(
                f"El modelo tiene {output_classes} salidas y el registro "
                f"declara {len(self.labels)} etiquetas."
            )

    @property
    def backend_name(self) -> str:
        return "tensorflow_keras"

    def predict_local_image(self, image_path: Path) -> Prediction:
        image = Image.open(image_path).convert("RGB")
        image = image.resize(
            (self.input_width, self.input_height),
            Image.Resampling.BILINEAR,
        )
        array = np.asarray(image, dtype=np.float32)
        if self.entry.preprocessing == "zero_one":
            array /= 255.0
        elif self.entry.preprocessing == "minus_one_one":
            array = array / 127.5 - 1.0
        elif self.entry.preprocessing != "embedded_0_255":
            raise ValueError(
                f"Preprocesamiento desconocido: {self.entry.preprocessing}"
            )
        with self.lock:
            output = self.model(np.expand_dims(array, axis=0), training=False)
        return _prediction(self.labels, np.asarray(output)[0])


class ModelAdapter:
    def __init__(self, entry: ModelEntry):
        if not entry.loadable:
            raise FileNotFoundError(
                f"El modelo {entry.model_id} no esta habilitado o no existe."
            )
        if not entry.verify_hash():
            raise ValueError(
                f"El hash de {entry.model_id} no coincide con models/registry.json."
            )
        self.entry = entry
        if entry.backend == "tflite":
            self.classifier = TFLiteClassifier(entry.path, list(entry.labels))
        elif entry.backend == "keras":
            self.classifier = KerasClassifier(entry)
        else:
            raise ValueError(f"Backend no compatible: {entry.backend}")

    @property
    def backend_name(self) -> str:
        return self.classifier.backend_name

    def predict_local_image(self, image_path: Path) -> Prediction:
        return self.classifier.predict_local_image(image_path)
