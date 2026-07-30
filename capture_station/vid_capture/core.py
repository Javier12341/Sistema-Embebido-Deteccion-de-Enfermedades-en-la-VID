from __future__ import annotations

from typing import Any

import numpy as np


CAMERA_WIDTH = 240
CAMERA_HEIGHT = 240
RGB565_FRAME_BYTES = CAMERA_WIDTH * CAMERA_HEIGHT * 2
DEFAULT_ROI = {
    "enabled": True,
    "x": 40,
    "y": 55,
    "width": 160,
    "height": 160,
}

CAPTURE_LABELS = [
    "bacteriana",
    "mildiu",
    "oidio",
    "saludables",
    "no_hoja",
]


def normalize_roi(
    roi: dict[str, Any] | None,
    frame_width: int = CAMERA_WIDTH,
    frame_height: int = CAMERA_HEIGHT,
) -> dict[str, int | bool]:
    requested = DEFAULT_ROI | (roi or {})
    if not bool(requested.get("enabled", True)):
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


def crop_rgb565(
    data: bytes,
    roi: dict[str, Any] | None,
    frame_width: int = CAMERA_WIDTH,
    frame_height: int = CAMERA_HEIGHT,
) -> tuple[bytes, dict[str, int | bool]]:
    expected = frame_width * frame_height * 2
    if len(data) != expected:
        raise ValueError(
            f"RGB565 incompleto: {len(data)} bytes; se esperaban {expected}."
        )
    normalized = normalize_roi(roi, frame_width, frame_height)
    x = int(normalized["x"])
    y = int(normalized["y"])
    width = int(normalized["width"])
    height = int(normalized["height"])
    pixels = np.frombuffer(data, dtype="<u2").reshape(frame_height, frame_width)
    cropped = pixels[y : y + height, x : x + width]
    return cropped.astype("<u2", copy=False).tobytes(order="C"), normalized


def rgb565_to_rgb888(
    data: bytes,
    width: int = CAMERA_WIDTH,
    height: int = CAMERA_HEIGHT,
) -> np.ndarray:
    expected = width * height * 2
    if len(data) != expected:
        raise ValueError(
            f"RGB565 incompleto: {len(data)} bytes; se esperaban {expected}."
        )
    pixels = np.frombuffer(data, dtype="<u2").reshape(height, width)
    red5 = (pixels >> 11) & 0x1F
    green6 = (pixels >> 5) & 0x3F
    blue5 = pixels & 0x1F
    red = ((red5 << 3) | (red5 >> 2)).astype(np.uint8)
    green = ((green6 << 2) | (green6 >> 4)).astype(np.uint8)
    blue = ((blue5 << 3) | (blue5 >> 2)).astype(np.uint8)
    return np.stack((red, green, blue), axis=-1)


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

    center = gray[1:-1, 1:-1]
    laplacian = (
        -4.0 * center
        + gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
    )
    sharpness = float(np.var(laplacian))

    reasons: list[str] = []
    recommendations: list[str] = []
    if brightness < 55:
        reasons.append("imagen oscura")
        recommendations.append("Aumente o difumine mejor la iluminacion")
    elif brightness > 210:
        reasons.append("imagen muy clara")
        recommendations.append("Reduzca brillo o exposicion")
    if contrast < 18:
        reasons.append("contraste bajo")
        recommendations.append("Separe la hoja del fondo y revise la luz")
    if sharpness < 45:
        reasons.append("imagen desenfocada")
        recommendations.append("Ajuste distancia o enfoque")
    if shadows > 25:
        reasons.append("sombras excesivas")
        recommendations.append("Use luz uniforme desde varios lados")
    if overexposed > 12:
        reasons.append("sobreexposicion")
        recommendations.append("Evite reflejos y luz directa")

    penalties = (
        max(0.0, 55.0 - brightness) * 0.7
        + max(0.0, brightness - 210.0) * 0.7
        + max(0.0, 18.0 - contrast) * 1.2
        + max(0.0, 45.0 - sharpness) * 0.35
        + max(0.0, shadows - 25.0) * 0.8
        + max(0.0, overexposed - 12.0) * 1.0
    )
    return {
        "brightness": brightness,
        "contrast": contrast,
        "sharpness": sharpness,
        "shadows": shadows,
        "overexposed": overexposed,
        "valid": not reasons,
        "quality_score": max(0.0, min(100.0, 100.0 - penalties)),
        "reasons": reasons,
        "recommendations": recommendations,
    }
