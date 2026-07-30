from __future__ import annotations

import queue
import threading
import time
from pathlib import Path
from typing import Any

import requests
from PySide6.QtCore import QThread, Signal

from .core import (
    DEFAULT_MODEL,
    TFLiteClassifier,
    compare_predictions,
    image_quality,
    rgb565_to_rgb888,
)
from .esp_client import Esp32Client, Esp32Connection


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
                    timeout=(2.0, 5.0),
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
                self.stream_state.emit(False, f"Video sin conexiÃ³n: {exc}")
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
    ) -> None:
        self.commands.put(
            (
                "settings",
                {
                    "auto_inference": bool(auto_inference),
                    "inference_interval_ms": int(inference_interval_ms),
                    "preview_fps": int(preview_fps),
                    "jpeg_quality": int(jpeg_quality),
                },
            )
        )

    def _process_command(self, client: Esp32Client) -> None:
        try:
            name, arguments = self.commands.get_nowait()
        except queue.Empty:
            return

        try:
            if name == "infer":
                response = client.infer()
                message = f"AnÃ¡lisis solicitado #{response.get('request_id', '')}"
            elif name == "light":
                client.set_light(**arguments)
                message = "IluminaciÃ³n actualizada"
            elif name == "settings":
                client.update_settings(**arguments)
                message = "ConfiguraciÃ³n actualizada"
            else:
                raise ValueError(f"Comando desconocido: {name}")
            self.command_result.emit(name, True, message)
        except Exception as exc:
            self.command_result.emit(name, False, str(exc))

    def run(self) -> None:
        try:
            classifier = TFLiteClassifier(self.model_path)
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
                        prepared = classifier.prepare_camera_array(image)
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
                        analysis = {
                            "esp": esp_prediction,
                            "laptop": laptop,
                            "image": image,
                            "rgb565": raw_frame,
                            "esp_input": esp_input,
                            "laptop_input": laptop_input,
                            "quality": image_quality(image),
                            "comparison": comparison,
                        }
                        self.analysis_received.emit(analysis)
                        last_analysis_key = key
            except (requests.RequestException, OSError, ValueError) as exc:
                if was_connected:
                    was_connected = False
                    self.connection_state.emit(False, f"ESP32 sin conexiÃ³n: {exc}")

            self.stop_event.wait(0.65)
        client.close()


class LocalInferenceWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, image_path: Path, model_path: Path = DEFAULT_MODEL):
        super().__init__()
        self.image_path = Path(image_path)
        self.model_path = Path(model_path)

    def run(self) -> None:
        try:
            started = time.perf_counter()
            classifier = TFLiteClassifier(self.model_path)
            prediction = classifier.predict_local_image(self.image_path)
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            self.completed.emit(
                {
                    "prediction": prediction,
                    "elapsed_ms": elapsed_ms,
                    "path": self.image_path,
                }
            )
        except Exception as exc:
            self.failed.emit(str(exc))

