from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests

from .core import DEFAULT_ROI, MODEL_INPUT_BYTES, RGB565_FRAME_BYTES


@dataclass(frozen=True)
class Esp32Connection:
    host: str = "192.168.4.1"
    control_port: int = 80
    stream_port: int = 81

    @property
    def control_url(self) -> str:
        return f"http://{self.host}:{self.control_port}"

    @property
    def stream_url(self) -> str:
        return f"http://{self.host}:{self.stream_port}/api/v1/stream.mjpeg"


class Esp32Client:
    def __init__(self, connection: Esp32Connection | None = None):
        self.connection = connection or Esp32Connection()
        self.session = requests.Session()
        self.session.trust_env = False

    def _url(self, path: str) -> str:
        return f"{self.connection.control_url}{path}"

    def status(self) -> dict[str, Any]:
        response = self.session.get(self._url("/api/v1/status"), timeout=(1.0, 2.0))
        response.raise_for_status()
        return response.json()

    def prediction(self) -> dict[str, Any]:
        response = self.session.get(self._url("/api/v1/prediction"), timeout=(1.0, 2.0))
        response.raise_for_status()
        return response.json()

    def infer(self) -> dict[str, Any]:
        response = self.session.post(self._url("/api/v1/infer"), timeout=(1.0, 2.0))
        response.raise_for_status()
        return response.json()

    def set_light(self, enabled: bool, brightness: int) -> dict[str, Any]:
        response = self.session.post(
            self._url("/api/v1/light"),
            json={"enabled": bool(enabled), "brightness": int(brightness)},
            timeout=(1.0, 2.0),
        )
        response.raise_for_status()
        return response.json()

    def update_settings(
        self,
        auto_inference: bool,
        inference_interval_ms: int,
        preview_fps: int = 8,
        jpeg_quality: int = 65,
        roi_enabled: bool = True,
        roi_x: int = int(DEFAULT_ROI["x"]),
        roi_y: int = int(DEFAULT_ROI["y"]),
        roi_width: int = int(DEFAULT_ROI["width"]),
        roi_height: int = int(DEFAULT_ROI["height"]),
    ) -> dict[str, Any]:
        response = self.session.post(
            self._url("/api/v1/settings"),
            json={
                "auto_inference": bool(auto_inference),
                "inference_interval_ms": int(inference_interval_ms),
                "preview_fps": int(preview_fps),
                "jpeg_quality": int(jpeg_quality),
                "roi": {
                    "enabled": bool(roi_enabled),
                    "x": int(roi_x),
                    "y": int(roi_y),
                    "width": int(roi_width),
                    "height": int(roi_height),
                },
            },
            timeout=(1.0, 2.0),
        )
        response.raise_for_status()
        return response.json()

    def inference_frame(self, frame_id: int) -> tuple[bytes, int]:
        response = self.session.get(
            self._url("/api/v1/inference-frame.rgb565"),
            params={"id": int(frame_id)},
            timeout=(1.0, 4.0),
        )
        response.raise_for_status()
        if len(response.content) != RGB565_FRAME_BYTES:
            raise ValueError(
                f"El ESP32 envio {len(response.content)} bytes RGB565; "
                f"se esperaban {RGB565_FRAME_BYTES}."
            )
        actual_id = int(response.headers.get("X-Frame-Id", frame_id))
        return response.content, actual_id

    def inference_roi(
        self,
        frame_id: int,
    ) -> tuple[bytes, int, int, int]:
        response = self.session.get(
            self._url("/api/v1/inference-roi.rgb565"),
            params={"id": int(frame_id)},
            timeout=(1.0, 4.0),
        )
        response.raise_for_status()
        width = int(response.headers["X-Frame-Width"])
        height = int(response.headers["X-Frame-Height"])
        expected_bytes = width * height * 2
        if width < 32 or height < 32 or len(response.content) != expected_bytes:
            raise ValueError(
                f"ROI RGB565 no valido: {width}x{height}, "
                f"{len(response.content)} bytes."
            )
        actual_id = int(response.headers.get("X-Frame-Id", frame_id))
        return response.content, actual_id, width, height

    def inference_input(self, frame_id: int) -> tuple[bytes, int, str]:
        response = self.session.get(
            self._url("/api/v1/inference-input.int8"),
            params={"id": int(frame_id)},
            timeout=(1.0, 4.0),
        )
        response.raise_for_status()
        if len(response.content) != MODEL_INPUT_BYTES:
            raise ValueError(
                f"El ESP32 envio {len(response.content)} bytes de entrada int8; "
                f"se esperaban {MODEL_INPUT_BYTES}."
            )
        actual_id = int(response.headers.get("X-Frame-Id", frame_id))
        checksum = response.headers.get("X-Input-FNV1A", "").lower()
        return response.content, actual_id, checksum

    def sensor_status(self) -> dict[str, Any]:
        response = self.session.get(
            self._url("/api/v1/sensor"),
            timeout=(1.0, 3.0),
        )
        response.raise_for_status()
        return response.json()

    def set_sensor_control(self, control: str, value: int) -> dict[str, Any]:
        response = self.session.post(
            self._url("/api/v1/sensor"),
            json={"control": str(control), "value": int(value)},
            timeout=(1.0, 3.0),
        )
        response.raise_for_status()
        return response.json()

    def close(self) -> None:
        self.session.close()

