from __future__ import annotations

import os
import sys
from pathlib import Path


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from vid_capture.ui import MainWindow, ensure_application_font


def main() -> int:
    config_path = Path(__file__).resolve().parent / "config.json"
    original_config = config_path.read_bytes() if config_path.exists() else None
    app = QApplication.instance() or QApplication(sys.argv)
    ensure_application_font()
    window = MainWindow(start_workers=False)
    try:
        window.show()
        app.processEvents()
        if window.size().width() < 1180 or window.size().height() < 760:
            raise RuntimeError("La ventana no respeto su tamano minimo.")
        if window.tabs.count() != 2:
            raise RuntimeError("La interfaz debe tener Adquisicion y Registros.")
        if window.acquisition.camera.roi() != {
            "enabled": True,
            "x": 40,
            "y": 55,
            "width": 160,
            "height": 160,
        }:
            raise RuntimeError("El ROI inicial no coincide con el aprobado.")
        QTimer.singleShot(0, app.quit)
        app.exec()
        window.close()
    finally:
        if original_config is None:
            config_path.unlink(missing_ok=True)
        else:
            config_path.write_bytes(original_config)
    print("Interfaz: OK")
    print("ROI real inicial: 40,55,160x160")
    print("TensorFlow/modelo TFLite: no requeridos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
