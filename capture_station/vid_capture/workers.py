from __future__ import annotations

import queue
import re
import threading
import time
from typing import Any

import requests
from PySide6.QtCore import QThread, Signal

from .client import Connection, Esp32Client
from .core import (
    DEFAULT_ROI,
    crop_rgb565,
    image_quality,
    normalize_roi,
    rgb565_to_rgb888,
)


FRAME_ID_PATTERN = re.compile(br"X-Frame-Id:\s*(\d+)", re.IGNORECASE)


class MjpegWorker(QThread):
    frame_received = Signal(bytes, int)
    stream_state = Signal(bool, str)

    def __init__(self, connection: Connection):
        super().__init__()
        self.connection = connection
        self.stop_event = threading.Event()

    def stop(self) -> None:
        self.stop_event.set()

    def run(self) -> None:
        connected = False
        while not self.stop_event.is_set():
            session = requests.Session()
            session.trust_env = False
            try:
                with session.get(
                    self.connection.stream_url,
                    stream=True,
                    timeout=(2.0, 20.0),
                ) as response:
                    response.raise_for_status()
                    connected = True
                    self.stream_state.emit(True, "Video conectado")
                    buffer = bytearray()
                    for chunk in response.iter_content(chunk_size=4096):
                        if self.stop_event.is_set():
                            break
                        if not chunk:
                            continue
                        buffer.extend(chunk)
                        while True:
                            start = buffer.find(b"\xff\xd8")
                            if start < 0:
                                if len(buffer) > 512_000:
                                    del buffer[:-256]
                                break
                            end = buffer.find(b"\xff\xd9", start + 2)
                            if end < 0:
                                if start > 2048:
                                    del buffer[: start - 2048]
                                break
                            header_start = max(0, buffer.rfind(b"--", 0, start))
                            header = bytes(buffer[header_start:start])
                            match = FRAME_ID_PATTERN.search(header)
                            frame_id = int(match.group(1)) if match else 0
                            jpeg = bytes(buffer[start : end + 2])
                            del buffer[: end + 2]
                            self.frame_received.emit(jpeg, frame_id)
            except (requests.RequestException, OSError) as exc:
                connected = False
                self.stream_state.emit(False, f"Video sin conexion: {exc}")
            finally:
                session.close()
            if not self.stop_event.is_set():
                self.stop_event.wait(1.0 if connected else 1.5)


class DeviceWorker(QThread):
    connection_state = Signal(bool, str)
    status_received = Signal(object)
    capture_received = Signal(object)
    capture_failed = Signal(str)
    command_result = Signal(str, bool, str)
    sensor_received = Signal(object)

    def __init__(self, connection: Connection):
        super().__init__()
        self.connection = connection
        self.stop_event = threading.Event()
        self.commands: queue.Queue[tuple[str, dict[str, Any]]] = queue.Queue()

    def stop(self) -> None:
        self.stop_event.set()

    def request_capture(self) -> None:
        self.commands.put(("capture", {}))

    def update_settings(
        self,
        preview_fps: int,
        jpeg_quality: int,
        roi: dict[str, Any],
    ) -> None:
        self.commands.put(
            (
                "settings",
                {
                    "preview_fps": preview_fps,
                    "jpeg_quality": jpeg_quality,
                    "roi": roi,
                },
            )
        )

    def set_light(self, enabled: bool, brightness: int) -> None:
        self.commands.put(
            ("light", {"enabled": enabled, "brightness": brightness})
        )

    def refresh_sensor(self) -> None:
        self.commands.put(("sensor_refresh", {}))

    def set_sensor(self, control: str, value: int) -> None:
        self.commands.put(("sensor_set", {"control": control, "value": value}))

    def _legacy_capture(self, client: Esp32Client) -> dict[str, Any]:
        request = client.infer()
        request_id = int(request.get("request_id", 0))
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline and not self.stop_event.is_set():
            status = client.status()
            prediction = status.get("prediction", {})
            if (
                int(prediction.get("request_id", -1)) == request_id
                and bool(prediction.get("valid"))
                and not bool(prediction.get("running"))
            ):
                return {
                    "frame_id": int(prediction["frame_id"]),
                    "roi": prediction.get("roi", DEFAULT_ROI),
                    "capture_method": "compatibilidad_inferencia",
                    "device_status": status,
                }
            self.stop_event.wait(0.35)
        raise TimeoutError(
            "El firmware actual no termino la captura de compatibilidad en 30 s."
        )

    def _capture(self, client: Esp32Client) -> dict[str, Any]:
        try:
            snapshot = client.capture()
            snapshot["capture_method"] = "endpoint_captura"
            status = client.status()
            snapshot["device_status"] = status
        except requests.HTTPError as exc:
            if exc.response is None or exc.response.status_code != 404:
                raise
            snapshot = self._legacy_capture(client)

        frame_id = int(snapshot.get("frame_id", 0))
        if frame_id <= 0:
            raise ValueError("El ESP32 no devolvio un frame_id valido.")
        full_raw, actual_id = client.frame(frame_id)
        if actual_id != frame_id:
            raise ValueError(
                f"Se solicito el frame {frame_id}, pero se recibio {actual_id}."
            )

        requested_roi = normalize_roi(snapshot.get("roi", DEFAULT_ROI))
        try:
            roi_raw, roi_id, roi_width, roi_height = client.roi(frame_id)
            if roi_id != frame_id:
                raise ValueError(
                    f"El ROI pertenece al frame {roi_id}, no al {frame_id}."
                )
            requested_roi["width"] = roi_width
            requested_roi["height"] = roi_height
        except requests.HTTPError as exc:
            if exc.response is None or exc.response.status_code != 404:
                raise
            roi_raw, requested_roi = crop_rgb565(full_raw, requested_roi)
            roi_width = int(requested_roi["width"])
            roi_height = int(requested_roi["height"])

        image = rgb565_to_rgb888(full_raw)
        roi_image = rgb565_to_rgb888(roi_raw, roi_width, roi_height)
        try:
            sensor = client.sensor_status()
        except requests.HTTPError as exc:
            if exc.response is None or exc.response.status_code != 404:
                raise
            sensor = {}
        device_status = snapshot.get("device_status", {})
        return {
            "frame_id": frame_id,
            "image": image,
            "rgb565": full_raw,
            "roi_image": roi_image,
            "roi_rgb565": roi_raw,
            "roi": requested_roi,
            "quality": image_quality(roi_image),
            "sensor": sensor,
            "firmware": str(device_status.get("firmware", "")),
            "device_status": device_status,
            "capture_method": snapshot.get("capture_method", ""),
        }

    def _process_command(self, client: Esp32Client) -> None:
        try:
            name, arguments = self.commands.get_nowait()
        except queue.Empty:
            return
        try:
            if name == "capture":
                self.capture_received.emit(self._capture(client))
                self.command_result.emit(name, True, "Captura exacta recibida")
            elif name == "settings":
                client.update_settings(**arguments)
                self.command_result.emit(name, True, "Configuracion aplicada")
            elif name == "light":
                client.set_light(**arguments)
                self.command_result.emit(name, True, "Iluminacion actualizada")
            elif name == "sensor_refresh":
                self.sensor_received.emit(client.sensor_status())
                self.command_result.emit(name, True, "Sensor actualizado")
            elif name == "sensor_set":
                self.sensor_received.emit(client.set_sensor(**arguments))
                self.command_result.emit(name, True, "Control aplicado")
        except Exception as exc:
            if name == "capture":
                self.capture_failed.emit(str(exc))
            self.command_result.emit(name, False, str(exc))

    def run(self) -> None:
        client = Esp32Client(self.connection)
        was_connected = False
        next_status = 0.0
        while not self.stop_event.is_set():
            self._process_command(client)
            if time.monotonic() >= next_status:
                try:
                    status = client.status()
                    if not was_connected:
                        was_connected = True
                        self.connection_state.emit(True, "ESP32-S3-EYE conectado")
                    self.status_received.emit(status)
                except Exception as exc:
                    if was_connected:
                        was_connected = False
                    self.connection_state.emit(False, f"ESP32 sin conexion: {exc}")
                next_status = time.monotonic() + 1.0
            self.stop_event.wait(0.08)
        client.close()
