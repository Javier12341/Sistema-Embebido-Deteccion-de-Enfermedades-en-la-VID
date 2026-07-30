from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = PROJECT_ROOT / "python" / "config" / "training_config.json"
DEFAULT_MODEL = PROJECT_ROOT / "models" / "grape_leaf_mobilenetv2_int8.tflite"
CAPTURE_ROOT = PROJECT_ROOT / "data" / "captures"
CAMERA_WIDTH = 240
CAMERA_HEIGHT = 240
RGB565_FRAME_BYTES = CAMERA_WIDTH * CAMERA_HEIGHT * 2
DEFAULT_ROI = {
    "enabled": True,
    "x": 32,
    "y": 40,
    "width": 176,
    "height": 176,
}
MODEL_INPUT_WIDTH = 160
MODEL_INPUT_HEIGHT = 160
MODEL_INPUT_CHANNELS = 3
MODEL_INPUT_BYTES = MODEL_INPUT_WIDTH * MODEL_INPUT_HEIGHT * MODEL_INPUT_CHANNELS
CONFIDENCE_THRESHOLD = 0.60
MARGIN_THRESHOLD = 0.15


def load_labels() -> list[str]:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return list(config["labels"])


LABELS = load_labels()
CAMERA_MODEL_LABELS = [*LABELS, "no_hoja"]


def _resolver_options(resolver_type: Any) -> dict[str, Any]:
    without_delegates = getattr(
        resolver_type,
        "BUILTIN_WITHOUT_DEFAULT_DELEGATES",
        None,
    )
    if without_delegates is None:
        return {}
    return {"experimental_op_resolver_type": without_delegates}


def _load_interpreter_backend() -> tuple[Any, dict[str, Any], str]:
    try:
        import tensorflow as tf

        options = _resolver_options(tf.lite.experimental.OpResolverType)
        return (
            tf.lite.Interpreter,
            options,
            "tensorflow_builtin_without_default_delegates",
        )
    except ImportError:
        pass

    try:
        from ai_edge_litert.interpreter import Interpreter
        from ai_edge_litert.interpreter import OpResolverType

        return (
            Interpreter,
            _resolver_options(OpResolverType),
            "ai_edge_litert_without_default_delegates",
        )
    except ImportError:
        pass

    try:
        from tflite_runtime.interpreter import Interpreter
        from tflite_runtime.interpreter import OpResolverType

        return (
            Interpreter,
            _resolver_options(OpResolverType),
            "tflite_runtime_without_default_delegates",
        )
    except ImportError:
        pass

    try:
        from ai_edge_litert.interpreter import Interpreter

        return Interpreter, {}, "ai_edge_litert_default"
    except ImportError as exc:
        try:
            from tflite_runtime.interpreter import Interpreter

            return Interpreter, {}, "tflite_runtime_default"
        except ImportError:
            raise RuntimeError(
                "No se encontro un motor TFLite. Instala tensorflow, "
                "ai-edge-litert o tflite-runtime."
            ) from exc


@dataclass(frozen=True)
class Prediction:
    best_label: str
    confidence: float
    margin: float
    scores: dict[str, float]
    raw_scores: dict[str, int]
    inconclusive: bool

    @property
    def diagnosis(self) -> str:
        return "no_concluyente" if self.inconclusive else self.best_label

    def as_dict(self) -> dict[str, Any]:
        return asdict(self) | {"diagnosis": self.diagnosis}


def normalize_roi(
    roi: dict[str, Any] | None,
    frame_width: int = CAMERA_WIDTH,
    frame_height: int = CAMERA_HEIGHT,
) -> dict[str, int | bool]:
    requested = DEFAULT_ROI | (roi or {})
    enabled = bool(requested.get("enabled", True))
    if not enabled:
        return {
            "enabled": False,
            "x": 0,
            "y": 0,
            "width": frame_width,
            "height": frame_height,
        }

    x = max(0, min(int(requested.get("x", 0)), frame_width - 32))
    y = max(0, min(int(requested.get("y", 0)), frame_height - 32))
    width = max(32, min(int(requested.get("width", frame_width)), frame_width - x))
    height = max(
        32,
        min(int(requested.get("height", frame_height)), frame_height - y),
    )
    return {
        "enabled": True,
        "x": x,
        "y": y,
        "width": width,
        "height": height,
    }


def crop_camera_roi(
    image: np.ndarray,
    roi: dict[str, Any] | None,
) -> tuple[np.ndarray, dict[str, int | bool]]:
    normalized = normalize_roi(roi, image.shape[1], image.shape[0])
    x = int(normalized["x"])
    y = int(normalized["y"])
    width = int(normalized["width"])
    height = int(normalized["height"])
    return image[y : y + height, x : x + width].copy(), normalized


def rgb565_to_rgb888(
    data: bytes,
    width: int = CAMERA_WIDTH,
    height: int = CAMERA_HEIGHT,
) -> np.ndarray:
    expected_bytes = width * height * 2
    if len(data) != expected_bytes:
        raise ValueError(
            f"Fotograma RGB565 incompleto: {len(data)} bytes; "
            f"se esperaban {expected_bytes} para {width}x{height}."
        )

    pixels = np.frombuffer(data, dtype="<u2").reshape(height, width)
    red5 = (pixels >> 11) & 0x1F
    green6 = (pixels >> 5) & 0x3F
    blue5 = pixels & 0x1F

    red = ((red5 << 3) | (red5 >> 2)).astype(np.uint8)
    green = ((green6 << 2) | (green6 >> 4)).astype(np.uint8)
    blue = ((blue5 << 3) | (blue5 >> 2)).astype(np.uint8)
    return np.stack((red, green, blue), axis=-1)


def resize_like_firmware(image: np.ndarray, width: int, height: int) -> np.ndarray:
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("La imagen debe ser RGB.")
    source_height, source_width, _ = image.shape
    source_y = (np.arange(height, dtype=np.int64) * source_height) // height
    source_x = (np.arange(width, dtype=np.int64) * source_width) // width
    return image[source_y[:, None], source_x[None, :], :]


def fnv1a32(data: bytes | bytearray | memoryview) -> int:
    value = 0x811C9DC5
    for byte in memoryview(data).cast("B"):
        value ^= int(byte)
        value = (value * 0x01000193) & 0xFFFFFFFF
    return value


def image_quality(image: np.ndarray) -> dict[str, Any]:
    rgb = np.asarray(image, dtype=np.float32)
    gray = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))
    shadows = float(np.mean(gray < 35.0) * 100.0)
    overexposed = float(np.mean(gray > 240.0) * 100.0)

    roi = gray
    center = roi[1:-1, 1:-1]
    laplacian = (
        -4.0 * center
        + roi[:-2, 1:-1]
        + roi[2:, 1:-1]
        + roi[1:-1, :-2]
        + roi[1:-1, 2:]
    )
    sharpness = float(np.var(laplacian))

    if brightness < 60:
        light_status = "oscura"
    elif brightness > 205:
        light_status = "muy_clara"
    else:
        light_status = "adecuada"

    if sharpness < 60:
        focus_status = "baja"
    elif sharpness < 120:
        focus_status = "media"
    else:
        focus_status = "buena"

    reasons: list[str] = []
    recommendations: list[str] = []
    if brightness < 55:
        reasons.append("imagen demasiado oscura")
        recommendations.append("aumente la iluminacion o acerque la fuente de luz")
    elif brightness > 200:
        reasons.append("imagen demasiado clara")
        recommendations.append("reduzca el brillo de la LCD")
    if shadows > 22:
        reasons.append("exceso de sombras")
        recommendations.append("ilumine la hoja de manera mas uniforme")
    if overexposed > 8:
        reasons.append("reflejos o zonas quemadas")
        recommendations.append("reduzca el brillo y cambie el angulo de la placa")
    if contrast < 14:
        reasons.append("contraste insuficiente")
        recommendations.append("acerque una sola hoja al recuadro")
    if sharpness < 60:
        reasons.append("imagen desenfocada")
        recommendations.append("mantenga la placa inmovil y ajuste la distancia")

    valid = not reasons
    quality_score = 100.0
    quality_score -= min(35.0, abs(brightness - 128.0) * 0.22)
    quality_score -= min(25.0, overexposed * 1.8)
    quality_score -= min(20.0, shadows * 0.8)
    if contrast < 25:
        quality_score -= min(12.0, (25.0 - contrast) * 0.7)
    if sharpness < 120:
        quality_score -= min(20.0, (120.0 - sharpness) * 0.16)

    return {
        "brightness": brightness,
        "contrast": contrast,
        "sharpness": sharpness,
        "shadows": shadows,
        "overexposed": overexposed,
        "light_status": light_status,
        "focus_status": focus_status,
        "valid": valid,
        "quality_score": max(0.0, min(100.0, quality_score)),
        "reasons": reasons,
        "recommendations": list(dict.fromkeys(recommendations)),
    }


class TFLiteClassifier:
    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL,
        labels: list[str] | None = None,
    ):
        self.model_path = Path(model_path)
        if not self.model_path.exists():
            raise FileNotFoundError(f"No existe el modelo: {self.model_path}")

        (
            interpreter_class,
            interpreter_options,
            self.backend_name,
        ) = _load_interpreter_backend()
        model_content = self.model_path.read_bytes()
        try:
            # Loading bytes avoids native Windows path encoding problems when
            # the project path contains non-ASCII characters.
            self.interpreter = interpreter_class(
                model_content=model_content,
                **interpreter_options,
            )
        except TypeError:
            self.interpreter = interpreter_class(
                model_path=str(self.model_path),
                **interpreter_options,
            )
        self.interpreter.allocate_tensors()
        self.input_details = self.interpreter.get_input_details()[0]
        self.output_details = self.interpreter.get_output_details()[0]
        self.lock = threading.Lock()

        shape = tuple(int(value) for value in self.input_details["shape"])
        if len(shape) != 4 or shape[0] != 1 or shape[3] != 3:
            raise ValueError(f"Entrada TFLite no compatible: {shape}")
        self.input_height = shape[1]
        self.input_width = shape[2]
        output_shape = tuple(int(value) for value in self.output_details["shape"])
        output_classes = output_shape[-1]
        if labels is None:
            if output_classes == len(LABELS):
                labels = LABELS
            elif output_classes == len(CAMERA_MODEL_LABELS):
                labels = CAMERA_MODEL_LABELS
            else:
                raise ValueError(
                    "Salida TFLite no compatible: "
                    f"{output_classes} clases sin etiquetas conocidas."
                )
        if len(labels) != output_classes:
            raise ValueError(
                f"El modelo tiene {output_classes} salidas, pero se recibieron "
                f"{len(labels)} etiquetas."
            )
        self.labels = list(labels)

    def _quantize_input(self, image: np.ndarray) -> np.ndarray:
        array = np.asarray(image, dtype=np.float32)
        dtype = self.input_details["dtype"]
        scale, zero_point = self.input_details["quantization"]
        if dtype in (np.int8, np.uint8):
            if scale <= 0:
                raise ValueError("La escala de cuantizacion de entrada no es valida.")
            quantized = np.floor(array / scale + 0.5) + zero_point
            info = np.iinfo(dtype)
            array = np.clip(quantized, info.min, info.max).astype(dtype)
        else:
            array = array.astype(dtype)
        return np.expand_dims(array, axis=0)

    def _prediction_from_output(self, output: np.ndarray) -> Prediction:
        raw = np.asarray(output)
        scale, zero_point = self.output_details["quantization"]
        if self.output_details["dtype"] in (np.int8, np.uint8) and scale > 0:
            scores_array = (raw.astype(np.float32) - zero_point) * scale
        else:
            scores_array = raw.astype(np.float32)

        scores = {
            label: float(score) for label, score in zip(self.labels, scores_array)
        }
        raw_scores = {
            label: int(score) for label, score in zip(self.labels, raw)
        }
        ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        best_label, confidence = ordered[0]
        margin = confidence - ordered[1][1]
        inconclusive = confidence < CONFIDENCE_THRESHOLD or margin < MARGIN_THRESHOLD
        return Prediction(
            best_label=best_label,
            confidence=confidence,
            margin=margin,
            scores=scores,
            raw_scores=raw_scores,
            inconclusive=inconclusive,
        )

    def _invoke(self, prepared: np.ndarray) -> Prediction:
        with self.lock:
            self.interpreter.set_tensor(self.input_details["index"], prepared)
            self.interpreter.invoke()
            output = self.interpreter.get_tensor(self.output_details["index"])[0].copy()
        return self._prediction_from_output(output)

    def prepare_camera_array(self, image: np.ndarray) -> np.ndarray:
        resized = resize_like_firmware(image, self.input_width, self.input_height)
        return self._quantize_input(resized)

    def predict_prepared(self, prepared: np.ndarray) -> Prediction:
        expected_shape = (
            1,
            self.input_height,
            self.input_width,
            3,
        )
        if tuple(prepared.shape) != expected_shape:
            raise ValueError(
                f"Tensor de entrada no compatible: {prepared.shape}; "
                f"se esperaba {expected_shape}."
            )
        if prepared.dtype != self.input_details["dtype"]:
            raise ValueError(
                f"Tipo de tensor no compatible: {prepared.dtype}; "
                f"se esperaba {self.input_details['dtype']}."
            )
        return self._invoke(prepared)

    def predict_camera_array(self, image: np.ndarray) -> Prediction:
        return self.predict_prepared(self.prepare_camera_array(image))

    def predict_local_image(self, image_path: Path) -> Prediction:
        image = Image.open(image_path).convert("RGB")
        image = image.resize(
            (self.input_width, self.input_height),
            Image.Resampling.BILINEAR,
        )
        return self._invoke(self._quantize_input(np.asarray(image)))


def compare_predictions(
    esp_prediction: dict[str, Any],
    laptop_prediction: Prediction,
    esp_input: bytes | None = None,
    laptop_input: bytes | None = None,
) -> dict[str, Any]:
    esp_raw = esp_prediction.get("raw_scores_int8", {})
    raw_differences = {
        label: abs(int(esp_raw.get(label, 0)) - laptop_prediction.raw_scores[label])
        for label in LABELS
    }
    esp_class = str(esp_prediction.get("class_name", ""))
    comparison: dict[str, Any] = {
        "same_class": esp_class == laptop_prediction.best_label,
        "raw_differences": raw_differences,
        "max_raw_difference": max(raw_differences.values(), default=0),
    }
    if esp_input is not None and laptop_input is not None:
        esp_array = np.frombuffer(esp_input, dtype=np.int8)
        laptop_array = np.frombuffer(laptop_input, dtype=np.int8)
        if esp_array.shape != laptop_array.shape:
            raise ValueError(
                f"Los tensores tienen tamanos diferentes: "
                f"ESP32={esp_array.size}, laptop={laptop_array.size}."
            )
        differences = np.abs(
            esp_array.astype(np.int16) - laptop_array.astype(np.int16)
        )
        different_count = int(np.count_nonzero(differences))
        comparison.update(
            {
                "input_exact": different_count == 0,
                "input_different_values": different_count,
                "input_max_difference": int(differences.max(initial=0)),
                "input_mean_difference": float(differences.mean()),
                "esp_input_fnv1a": f"{fnv1a32(esp_input):08x}",
                "laptop_input_fnv1a": f"{fnv1a32(laptop_input):08x}",
            }
        )
    return comparison

