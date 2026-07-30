from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests

from .core import DEFAULT_ROI, RGB565_FRAME_BYTES


@dataclass(frozen=True)
class Connection:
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
    def __init__(self, connection: Connection):
        self.connection = connection
        self.session = requests.Session()
        self.session.trust_env = False

    def _url(self, path: str) -> str:
        return f"{self.connection.control_url}{path}"

    def status(self) -> dict[str, Any]:
        response = self.session.get(self._url("/api/v1/status"), timeout=(1.0, 2.5))
        response.raise_for_status()
        return response.json()

    def capture(self) -> dict[str, Any]:
        response = self.session.post(
            self._url("/api/v1/capture"),
            timeout=(1.0, 4.0),
        )
        response.raise_for_status()
        return response.json()

    def infer(self) -> dict[str, Any]:
        response = self.session.post(
            self._url("/api/v1/infer"),
            timeout=(1.0, 3.0),
        )
        response.raise_for_status()
        return response.json()

    def frame(self, frame_id: int) -> tuple[bytes, int]:
        response = self.session.get(
            self._url("/api/v1/inference-frame.rgb565"),
            params={"id": int(frame_id)},
            timeout=(1.0, 5.0),
        )
        response.raise_for_status()
        if len(response.content) != RGB565_FRAME_BYTES:
            raise ValueError(
                f"Frame invalido: {len(response.content)} bytes; "
                f"se esperaban {RGB565_FRAME_BYTES}."
            )
        actual_id = int(response.headers.get("X-Frame-Id", frame_id))
        return response.content, actual_id

    def roi(self, frame_id: int) -> tuple[bytes, int, int, int]:
        response = self.session.get(
            self._url("/api/v1/inference-roi.rgb565"),
            params={"id": int(frame_id)},
            timeout=(1.0, 5.0),
        )
        response.raise_for_status()
        width = int(response.headers["X-Frame-Width"])
        height = int(response.headers["X-Frame-Height"])
        if len(response.content) != width * height * 2:
            raise ValueError("El ROI RGB565 recibido esta incompleto.")
        actual_id = int(response.headers.get("X-Frame-Id", frame_id))
        return response.content, actual_id, width, height

    def update_settings(
        self,
        preview_fps: int,
        jpeg_quality: int,
        roi: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        response = self.session.post(
            self._url("/api/v1/settings"),
            json={
                "auto_inference": False,
                "inference_interval_ms": 60000,
                "preview_fps": int(preview_fps),
                "jpeg_quality": int(jpeg_quality),
                "roi": DEFAULT_ROI | (roi or {}),
            },
            timeout=(1.0, 3.0),
        )
        response.raise_for_status()
        return response.json()

    def set_light(self, enabled: bool, brightness: int) -> dict[str, Any]:
        response = self.session.post(
            self._url("/api/v1/light"),
            json={"enabled": bool(enabled), "brightness": int(brightness)},
            timeout=(1.0, 3.0),
        )
        response.raise_for_status()
        return response.json()

    def sensor_status(self) -> dict[str, Any]:
        response = self.session.get(
            self._url("/api/v1/sensor"),
            timeout=(1.0, 3.0),
        )
        response.raise_for_status()
        return response.json()

    def set_sensor(self, control: str, value: int) -> dict[str, Any]:
        response = self.session.post(
            self._url("/api/v1/sensor"),
            json={"control": str(control), "value": int(value)},
            timeout=(1.0, 3.0),
        )
        response.raise_for_status()
        return response.json()

    def close(self) -> None:
        self.session.close()
