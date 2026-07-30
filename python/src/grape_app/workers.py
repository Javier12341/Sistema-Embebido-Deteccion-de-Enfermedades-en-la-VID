from __future__ import annotations

import hashlib
import queue
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np
import requests
from PySide6.QtCore import QThread, Signal

from .core import (
    DEFAULT_MODEL,
    TFLiteClassifier,
    compare_predictions,
    crop_camera_roi,
    image_quality,
    normalize_roi,
    rgb565_to_rgb888,
)
from .esp_client import Esp32Client, Esp32Connection
from .model_adapter import ModelAdapter
from .model_catalog import ModelCatalog


class MjpegWorker(QThread):
    frame_received = Signal(bytes)
    stream_state = Signal(bool, str)

    def __init__(self, connection: Esp32Connection | None = None):
        super().__init__()
        self.connection = connection or Esp32Connection()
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
                    if not connected:
                        self.stream_state.emit(True, "Video conectado")
                        connected = True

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
                                    del buffer[:-2]
                                break
                            end = buffer.find(b"\xff\xd9", start + 2)
                            if end < 0:
                                if start > 0:
                                    del buffer[:start]
                                break
                            jpeg = bytes(buffer[start : end + 2])
                            del buffer[: end + 2]
                            self.frame_received.emit(jpeg)
            except (requests.RequestException, OSError) as exc:
                if connected:
                    connected = False
                self.stream_state.emit(False, f"Video sin conexion: {exc}")
            finally:
                session.close()

            if not self.stop_event.is_set():
                self.stop_event.wait(1.0)


class EspAnalysisWorker(QThread):
    connection_state = Signal(bool, str)
    status_received = Signal(object)
    analysis_received = Signal(object)
    command_result = Signal(str, bool, str)
    model_state = Signal(bool, str)
    sensor_received = Signal(object)

    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL,
        connection: Esp32Connection | None = None,
    ):
        super().__init__()
        self.model_path = Path(model_path)
        self.connection = connection or Esp32Connection()
        self.stop_event = threading.Event()
        self.commands: queue.Queue[tuple[str, dict[str, Any]]] = queue.Queue()

    def stop(self) -> None:
        self.stop_event.set()

    def analyze_now(self) -> None:
        self.commands.put(("infer", {}))

    def set_light(self, enabled: bool, brightness: int) -> None:
        self.commands.put(
            ("light", {"enabled": bool(enabled), "brightness": int(brightness)})
        )

    def update_settings(
        self,
        auto_inference: bool,
        inference_interval_ms: int,
        preview_fps: int,
        jpeg_quality: int,
        roi_enabled: bool,
        roi_x: int,
        roi_y: int,
        roi_width: int,
        roi_height: int,
    ) -> None:
        self.commands.put(
            (
                "settings",
                {
                    "auto_inference": bool(auto_inference),
                    "inference_interval_ms": int(inference_interval_ms),
                    "preview_fps": int(preview_fps),
                    "jpeg_quality": int(jpeg_quality),
                    "roi_enabled": bool(roi_enabled),
                    "roi_x": int(roi_x),
                    "roi_y": int(roi_y),
                    "roi_width": int(roi_width),
                    "roi_height": int(roi_height),
                },
            )
        )

    def refresh_sensor(self) -> None:
        self.commands.put(("sensor_refresh", {}))

    def set_sensor_control(self, control: str, value: int) -> None:
        self.commands.put(
            ("sensor_set", {"control": str(control), "value": int(value)})
        )

    def _process_command(self, client: Esp32Client) -> None:
        try:
            name, arguments = self.commands.get_nowait()
        except queue.Empty:
            return

        try:
            if name == "infer":
                response = client.infer()
                message = f"Analisis solicitado #{response.get('request_id', '')}"
            elif name == "light":
                client.set_light(**arguments)
                message = "Iluminacion actualizada"
            elif name == "settings":
                client.update_settings(**arguments)
                message = "Configuracion actualizada"
            elif name == "sensor_refresh":
                self.sensor_received.emit(client.sensor_status())
                message = "Controles del sensor actualizados"
            elif name == "sensor_set":
                self.sensor_received.emit(client.set_sensor_control(**arguments))
                message = "Control del sensor actualizado"
            else:
                raise ValueError(f"Comando desconocido: {name}")
            self.command_result.emit(name, True, message)
        except Exception as exc:
            self.command_result.emit(name, False, str(exc))

    def run(self) -> None:
        try:
            classifier = TFLiteClassifier(self.model_path)
            model_sha256 = hashlib.sha256(self.model_path.read_bytes()).hexdigest()
            self.model_state.emit(True, f"Modelo cargado: {self.model_path.name}")
        except Exception as exc:
            self.model_state.emit(False, str(exc))
            return

        client = Esp32Client(self.connection)
        was_connected = False
        last_analysis_key: tuple[int, int] | None = None
        while not self.stop_event.is_set():
            self._process_command(client)
            try:
                status = client.status()
                if not was_connected:
                    self.connection_state.emit(True, "ESP32 conectado")
                    was_connected = True
                self.status_received.emit(status)

                esp_prediction = status.get("prediction", {})
                if esp_prediction.get("valid") and not esp_prediction.get("running"):
                    key = (
                        int(esp_prediction.get("request_id", 0)),
                        int(esp_prediction.get("frame_id", 0)),
                    )
                    if key != last_analysis_key and key[1] > 0:
                        raw_frame, actual_id = client.inference_frame(key[1])
                        if actual_id != key[1]:
                            raise ValueError(
                                f"Frame solicitado {key[1]}, recibido {actual_id}."
                            )
                        esp_input, input_frame_id, firmware_input_hash = (
                            client.inference_input(key[1])
                        )
                        if input_frame_id != key[1]:
                            raise ValueError(
                                f"Tensor solicitado para frame {key[1]}, "
                                f"recibido para {input_frame_id}."
                            )
                        image = rgb565_to_rgb888(raw_frame)
                        requested_roi = (
                            esp_prediction["roi"]
                            if "roi" in esp_prediction
                            else {"enabled": False}
                        )
                        roi_config = normalize_roi(requested_roi)
                        try:
                            roi_raw, roi_frame_id, roi_width, roi_height = (
                                client.inference_roi(key[1])
                            )
                            if roi_frame_id != key[1]:
                                raise ValueError(
                                    f"ROI solicitado para frame {key[1]}, "
                                    f"recibido para {roi_frame_id}."
                                )
                            roi_image = rgb565_to_rgb888(
                                roi_raw,
                                roi_width,
                                roi_height,
                            )
                            roi_config["width"] = roi_width
                            roi_config["height"] = roi_height
                        except requests.HTTPError as exc:
                            if exc.response is None or exc.response.status_code != 404:
                                raise
                            roi_image, roi_config = crop_camera_roi(
                                image,
                                roi_config,
                            )
                            x = int(roi_config["x"])
                            y = int(roi_config["y"])
                            width = int(roi_config["width"])
                            height = int(roi_config["height"])
                            pixels = np.frombuffer(raw_frame, dtype="<u2").reshape(
                                image.shape[0],
                                image.shape[1],
                            )
                            roi_raw = pixels[
                                y : y + height,
                                x : x + width,
                            ].astype("<u2", copy=False).tobytes(order="C")
                        prepared = classifier.prepare_camera_array(roi_image)
                        laptop_input = prepared.tobytes(order="C")
                        laptop = classifier.predict_prepared(prepared)
                        comparison = compare_predictions(
                            esp_prediction,
                            laptop,
                            esp_input,
                            laptop_input,
                        )
                        comparison["firmware_input_fnv1a"] = firmware_input_hash
                        comparison["firmware_hash_matches_download"] = (
                            not firmware_input_hash
                            or firmware_input_hash
                            == comparison.get("esp_input_fnv1a")
                        )
                        try:
                            sensor_status = client.sensor_status()
                        except requests.HTTPError as exc:
                            if (
                                exc.response is None
                                or exc.response.status_code != 404
                            ):
                                raise
                            sensor_status = {}
                        analysis = {
                            "esp": esp_prediction,
                            "laptop": laptop,
                            "image": image,
                            "rgb565": raw_frame,
                            "roi_image": roi_image,
                            "roi_rgb565": roi_raw,
                            "roi": roi_config,
                            "esp_input": esp_input,
                            "laptop_input": laptop_input,
                            "quality": image_quality(roi_image),
                            "comparison": comparison,
                            "device_status": {
                                "device": status.get("device", ""),
                                "firmware": status.get("firmware", ""),
                                "model_size_bytes": status.get(
                                    "model_size_bytes",
                                    0,
                                ),
                                "settings": status.get("settings", {}),
                                "sensor": sensor_status,
                            },
                            "model_sha256": model_sha256,
                            "laptop_backend": classifier.backend_name,
                        }
                        self.analysis_received.emit(analysis)
                        last_analysis_key = key
            except Exception as exc:
                if was_connected:
                    was_connected = False
                    self.connection_state.emit(False, f"ESP32 sin conexion: {exc}")

            self.stop_event.wait(0.65)
        client.close()


class LocalInferenceWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        image_path: Path,
        model_id: str = "legacy_v1",
    ):
        super().__init__()
        self.image_path = Path(image_path)
        self.model_id = model_id

    def run(self) -> None:
        try:
            started = time.perf_counter()
            entry = ModelCatalog().get(self.model_id)
            classifier = ModelAdapter(entry)
            prediction = classifier.predict_local_image(self.image_path)
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            self.completed.emit(
                {
                    "prediction": prediction,
                    "elapsed_ms": elapsed_ms,
                    "path": self.image_path,
                    "model_id": entry.model_id,
                    "model_name": entry.display_name,
                    "backend": classifier.backend_name,
                }
            )
        except Exception as exc:
            self.failed.emit(str(exc))

