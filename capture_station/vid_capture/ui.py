from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import QRect, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QImage,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QStyle,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .client import Connection
from .config import CAPTURE_ROOT, load_config, save_config
from .core import CAPTURE_LABELS, DEFAULT_ROI, fnv1a32, normalize_roi
from .store import CaptureStore
from .workers import DeviceWorker, MjpegWorker


APP_NAME = "VID | Estacion de adquisicion"
LABEL_DISPLAY = {
    "bacteriana": "Bacteriana",
    "mildiu": "Mildiu",
    "oidio": "Oidio",
    "saludables": "Saludables",
    "no_hoja": "No hoja",
}


def ensure_application_font() -> None:
    for font_path in (
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
    ):
        if font_path.exists():
            QFontDatabase.addApplicationFont(str(font_path))
    QApplication.setFont(QFont("Segoe UI", 10))


class VideoView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.image = QImage()
        self.roi = dict(DEFAULT_ROI)
        self.display_mode = "roi"
        self.frame_id = 0
        self.placeholder = "Esperando video del ESP32-S3-EYE"
        self.setMinimumSize(520, 520)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def sizeHint(self) -> QSize:
        return QSize(680, 680)

    def set_jpeg(self, data: bytes, frame_id: int = 0) -> None:
        image = QImage.fromData(data, "JPEG")
        if image.isNull():
            return
        self.image = image
        self.frame_id = frame_id
        self.update()

    def set_roi(self, roi: dict[str, Any]) -> None:
        self.roi = normalize_roi(roi)
        self.update()

    def set_display_mode(self, mode: str) -> None:
        self.display_mode = mode
        self.update()

    def set_placeholder(self, text: str) -> None:
        self.placeholder = text
        self.update()

    def _source_image(self) -> QImage:
        if self.image.isNull() or self.display_mode != "roi":
            return self.image
        roi = normalize_roi(self.roi, self.image.width(), self.image.height())
        return self.image.copy(
            int(roi["x"]),
            int(roi["y"]),
            int(roi["width"]),
            int(roi["height"]),
        )

    def paintEvent(self, event: Any) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.fillRect(self.rect(), QColor("#f4f6f3"))
        source = self._source_image()
        if source.isNull():
            painter.setPen(QColor("#6c776f"))
            painter.setFont(QFont("Segoe UI", 13))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                self.placeholder,
            )
            return

        side = min(self.width(), self.height())
        square = QRect(
            (self.width() - side) // 2,
            (self.height() - side) // 2,
            side,
            side,
        )
        scaled = source.scaled(
            square.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        target = QRect(
            square.left() + (square.width() - scaled.width()) // 2,
            square.top() + (square.height() - scaled.height()) // 2,
            scaled.width(),
            scaled.height(),
        )
        painter.drawImage(target, scaled)
        painter.setPen(QPen(QColor("#cbd4cc"), 1))
        painter.drawRect(target.adjusted(0, 0, -1, -1))

        if self.display_mode == "full" and bool(self.roi.get("enabled", True)):
            roi = normalize_roi(self.roi, source.width(), source.height())
            guide = QRect(
                target.left() + int(int(roi["x"]) * target.width() / source.width()),
                target.top() + int(int(roi["y"]) * target.height() / source.height()),
                int(int(roi["width"]) * target.width() / source.width()),
                int(int(roi["height"]) * target.height() / source.height()),
            ).intersected(target)
            shade = QColor(21, 35, 27, 95)
            painter.fillRect(
                QRect(
                    target.left(),
                    target.top(),
                    target.width(),
                    max(0, guide.top() - target.top()),
                ),
                shade,
            )
            painter.fillRect(
                QRect(
                    target.left(),
                    guide.bottom() + 1,
                    target.width(),
                    max(0, target.bottom() - guide.bottom()),
                ),
                shade,
            )
            painter.fillRect(
                QRect(
                    target.left(),
                    guide.top(),
                    max(0, guide.left() - target.left()),
                    guide.height(),
                ),
                shade,
            )
            painter.fillRect(
                QRect(
                    guide.right() + 1,
                    guide.top(),
                    max(0, target.right() - guide.right()),
                    guide.height(),
                ),
                shade,
            )
            painter.setPen(QPen(QColor("#ffffff"), 2))
            painter.drawRect(guide.adjusted(0, 0, -1, -1))

        badge = QRect(target.left() + 12, target.top() + 12, 150, 30)
        painter.fillRect(badge, QColor(20, 34, 26, 190))
        painter.setPen(QColor("#ffffff"))
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        mode_text = "ROI ampliado" if self.display_mode == "roi" else "Fotograma completo"
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, mode_text)


class QualityPanel(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("panel")
        layout = QGridLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(7)
        title = QLabel("Calidad del ROI capturado")
        title.setObjectName("sectionTitle")
        layout.addWidget(title, 0, 0, 1, 2)
        self.verdict = QLabel("Pendiente")
        self.verdict.setObjectName("qualityPending")
        self.verdict.setWordWrap(True)
        layout.addWidget(self.verdict, 1, 0, 1, 2)
        self.values: dict[str, QLabel] = {}
        for row, (key, title_text) in enumerate(
            [
                ("brightness", "Brillo"),
                ("contrast", "Contraste"),
                ("sharpness", "Nitidez"),
                ("shadows", "Sombras"),
                ("overexposed", "Sobreexposicion"),
            ],
            start=2,
        ):
            layout.addWidget(QLabel(title_text), row, 0)
            value = QLabel("-")
            value.setAlignment(Qt.AlignmentFlag.AlignRight)
            value.setObjectName("value")
            layout.addWidget(value, row, 1)
            self.values[key] = value
        self.details = QLabel("Capture un fotograma para medir el ROI real.")
        self.details.setWordWrap(True)
        self.details.setObjectName("muted")
        layout.addWidget(self.details, 7, 0, 1, 2)

    def update_quality(self, quality: dict[str, Any]) -> None:
        self.values["brightness"].setText(f"{quality['brightness']:.1f} / 255")
        self.values["contrast"].setText(f"{quality['contrast']:.1f}")
        self.values["sharpness"].setText(f"{quality['sharpness']:.1f}")
        self.values["shadows"].setText(f"{quality['shadows']:.1f}%")
        self.values["overexposed"].setText(f"{quality['overexposed']:.1f}%")
        score = float(quality.get("quality_score", 0))
        if quality.get("valid"):
            self.verdict.setText(f"CAPTURA APTA | Calidad {score:.0f}/100")
            self.verdict.setObjectName("qualityValid")
            self.details.setText("El ROI puede guardarse en el conjunto de datos.")
        else:
            reasons = ", ".join(quality.get("reasons", []))
            recommendations = ". ".join(quality.get("recommendations", []))
            self.verdict.setText(f"REVISAR CAPTURA | {reasons}")
            self.verdict.setObjectName("qualityInvalid")
            self.details.setText(recommendations)
        self.verdict.style().unpolish(self.verdict)
        self.verdict.style().polish(self.verdict)


class RegistrationPanel(QWidget):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        primary = QFrame()
        primary.setObjectName("panel")
        form = QFormLayout(primary)
        form.setContentsMargins(14, 12, 14, 12)
        form.setSpacing(9)
        title = QLabel("Registro de la muestra")
        title.setObjectName("sectionTitle")
        form.addRow(title)
        self.label = QComboBox()
        self.label.addItem("Seleccione una etiqueta", "")
        for value in CAPTURE_LABELS:
            self.label.addItem(LABEL_DISPLAY[value], value)
        self.source = QComboBox()
        self.source.addItems(["hoja_real", "impresa", "pantalla", "otra"])
        self.plant_id = QLineEdit()
        self.plant_id.setPlaceholderText("Ej. P-SAL-001")
        self.specimen_id = QLineEdit()
        self.specimen_id.setPlaceholderText("Ej. P-SAL-001-H02")
        self.source_image_id = QLineEdit()
        self.source_image_id.setPlaceholderText("ID previo, si existe")
        self.face = QComboBox()
        self.face.addItems(["haz", "enves", "no_aplica"])
        self.orientation = QComboBox()
        self.orientation.addItems(["0", "90", "180", "270", "otro"])
        self.leaf_size = QComboBox()
        self.leaf_size.addItems(["grande", "mediana", "pequena", "no_aplica"])
        form.addRow("Etiqueta real", self.label)
        form.addRow("Origen", self.source)
        form.addRow("Planta ID", self.plant_id)
        form.addRow("Especimen ID", self.specimen_id)
        form.addRow("Imagen origen", self.source_image_id)
        form.addRow("Cara de hoja", self.face)
        form.addRow("Orientacion", self.orientation)
        form.addRow("Tamano", self.leaf_size)
        root.addWidget(primary)

        session = QFrame()
        session.setObjectName("panel")
        session_form = QFormLayout(session)
        session_form.setContentsMargins(14, 12, 14, 12)
        session_form.setSpacing(9)
        session_title = QLabel("Sesion de captura")
        session_title.setObjectName("sectionTitle")
        session_form.addRow(session_title)
        self.operator = QLineEdit()
        self.operator.setPlaceholderText("Nombre o iniciales")
        self.session_id = QLineEdit()
        self.session_id.setPlaceholderText("Ej. CAM_REAL_20260728_A")
        self.environment_id = QLineEdit()
        self.environment_id.setPlaceholderText("Ej. CAJA_LED_NEUTRA_V1")
        self.notes = QLineEdit()
        self.notes.setPlaceholderText("Observaciones de esta captura")
        session_form.addRow("Operador", self.operator)
        session_form.addRow("Sesion ID", self.session_id)
        session_form.addRow("Ambiente ID", self.environment_id)
        session_form.addRow("Notas", self.notes)
        root.addWidget(session)

        registration = config.get("registration", {})
        self.operator.setText(str(registration.get("operator", "")))
        self.session_id.setText(str(registration.get("session_id", "")))
        self.environment_id.setText(str(registration.get("environment_id", "")))
        self.source.setCurrentText(str(registration.get("source", "hoja_real")))
        root.addStretch()

    def values(self) -> dict[str, str]:
        return {
            "etiqueta_real": str(self.label.currentData()),
            "fuente": self.source.currentText(),
            "plant_id": self.plant_id.text(),
            "specimen_id": self.specimen_id.text(),
            "source_image_id": self.source_image_id.text(),
            "cara_hoja": self.face.currentText(),
            "orientacion": self.orientation.currentText(),
            "tamano_hoja": self.leaf_size.currentText(),
            "operador": self.operator.text(),
            "session_id": self.session_id.text(),
            "environment_id": self.environment_id.text(),
            "notas": self.notes.text(),
        }

    def validate(self) -> list[str]:
        values = self.values()
        missing = []
        if not values["etiqueta_real"]:
            missing.append("Etiqueta real")
        for key, title in [
            ("operador", "Operador"),
            ("session_id", "Sesion ID"),
            ("environment_id", "Ambiente ID"),
        ]:
            if not values[key].strip():
                missing.append(title)
        if values["etiqueta_real"] != "no_hoja":
            if not values["plant_id"].strip():
                missing.append("Planta ID")
            if not values["specimen_id"].strip():
                missing.append("Especimen ID")
        return missing

    def clear_after_save(self) -> None:
        self.notes.clear()


class CameraPanel(QWidget):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__()
        camera = config.get("camera", {})
        roi = normalize_roi(camera.get("roi", DEFAULT_ROI))
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        visual = QFrame()
        visual.setObjectName("panel")
        form = QFormLayout(visual)
        form.setContentsMargins(14, 12, 14, 12)
        title = QLabel("Vista y adquisicion")
        title.setObjectName("sectionTitle")
        form.addRow(title)
        self.display_mode = QComboBox()
        self.display_mode.addItem("ROI ampliado", "roi")
        self.display_mode.addItem("Fotograma completo", "full")
        index = self.display_mode.findData(camera.get("display_mode", "roi"))
        self.display_mode.setCurrentIndex(max(0, index))
        self.preview_fps = QSpinBox()
        self.preview_fps.setRange(1, 12)
        self.preview_fps.setValue(int(camera.get("preview_fps", 8)))
        self.preview_fps.setSuffix(" FPS")
        self.jpeg_quality = QSpinBox()
        self.jpeg_quality.setRange(20, 90)
        self.jpeg_quality.setValue(int(camera.get("jpeg_quality", 75)))
        form.addRow("Visualizacion", self.display_mode)
        form.addRow("Video", self.preview_fps)
        form.addRow("Calidad JPEG", self.jpeg_quality)
        root.addWidget(visual)

        roi_panel = QFrame()
        roi_panel.setObjectName("panel")
        roi_layout = QGridLayout(roi_panel)
        roi_layout.setContentsMargins(14, 12, 14, 12)
        roi_title = QLabel("ROI real de captura")
        roi_title.setObjectName("sectionTitle")
        roi_layout.addWidget(roi_title, 0, 0, 1, 4)
        self.roi_enabled = QCheckBox("Activar ROI")
        self.roi_enabled.setChecked(bool(roi["enabled"]))
        self.roi_x = QSpinBox()
        self.roi_y = QSpinBox()
        self.roi_width = QSpinBox()
        self.roi_height = QSpinBox()
        for field in (self.roi_x, self.roi_y):
            field.setRange(0, 208)
        for field in (self.roi_width, self.roi_height):
            field.setRange(32, 240)
        self.roi_x.setValue(int(roi["x"]))
        self.roi_y.setValue(int(roi["y"]))
        self.roi_width.setValue(int(roi["width"]))
        self.roi_height.setValue(int(roi["height"]))
        self.roi_reset = QPushButton("Restablecer 40, 55, 160 x 160")
        roi_layout.addWidget(self.roi_enabled, 1, 0, 1, 4)
        roi_layout.addWidget(QLabel("X"), 2, 0)
        roi_layout.addWidget(self.roi_x, 2, 1)
        roi_layout.addWidget(QLabel("Y"), 2, 2)
        roi_layout.addWidget(self.roi_y, 2, 3)
        roi_layout.addWidget(QLabel("Ancho"), 3, 0)
        roi_layout.addWidget(self.roi_width, 3, 1)
        roi_layout.addWidget(QLabel("Alto"), 3, 2)
        roi_layout.addWidget(self.roi_height, 3, 3)
        roi_layout.addWidget(self.roi_reset, 4, 0, 1, 4)
        root.addWidget(roi_panel)

        light = QFrame()
        light.setObjectName("panel")
        light_layout = QGridLayout(light)
        light_layout.setContentsMargins(14, 12, 14, 12)
        light_title = QLabel("Iluminacion de la pantalla")
        light_title.setObjectName("sectionTitle")
        self.light_enabled = QCheckBox("Encendida")
        self.light_enabled.setChecked(bool(camera.get("light_enabled", True)))
        self.light_brightness = QSlider(Qt.Orientation.Horizontal)
        self.light_brightness.setRange(0, 100)
        self.light_brightness.setValue(int(camera.get("light_brightness", 45)))
        self.light_value = QLabel(f"{self.light_brightness.value()}%")
        light_layout.addWidget(light_title, 0, 0, 1, 3)
        light_layout.addWidget(self.light_enabled, 1, 0)
        light_layout.addWidget(self.light_brightness, 1, 1)
        light_layout.addWidget(self.light_value, 1, 2)
        root.addWidget(light)

        sensor = QFrame()
        sensor.setObjectName("panel")
        sensor_layout = QGridLayout(sensor)
        sensor_layout.setContentsMargins(14, 12, 14, 12)
        sensor_title = QLabel("Controles del sensor")
        sensor_title.setObjectName("sectionTitle")
        self.sensor_control = QComboBox()
        self.sensor_value = QSpinBox()
        self.sensor_value.setRange(-10000, 10000)
        self.sensor_refresh = QPushButton("Leer")
        self.sensor_apply = QPushButton("Aplicar")
        sensor_layout.addWidget(sensor_title, 0, 0, 1, 2)
        sensor_layout.addWidget(self.sensor_control, 1, 0, 1, 2)
        sensor_layout.addWidget(self.sensor_value, 2, 0, 1, 2)
        sensor_layout.addWidget(self.sensor_refresh, 3, 0)
        sensor_layout.addWidget(self.sensor_apply, 3, 1)
        root.addWidget(sensor)
        root.addStretch()

    def roi(self) -> dict[str, int | bool]:
        return normalize_roi(
            {
                "enabled": self.roi_enabled.isChecked(),
                "x": self.roi_x.value(),
                "y": self.roi_y.value(),
                "width": self.roi_width.value(),
                "height": self.roi_height.value(),
            }
        )

    def reset_roi(self) -> None:
        self.roi_enabled.setChecked(True)
        self.roi_x.setValue(40)
        self.roi_y.setValue(55)
        self.roi_width.setValue(160)
        self.roi_height.setValue(160)


class AcquisitionTab(QWidget):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.runtime = QFrame()
        self.runtime.setObjectName("runtime")
        runtime_layout = QHBoxLayout(self.runtime)
        runtime_layout.setContentsMargins(12, 7, 12, 7)
        self.runtime_text = QLabel("Esperando al ESP32-S3-EYE")
        self.frame_text = QLabel("Frame - | ROI 40,55,160x160")
        self.frame_text.setObjectName("muted")
        runtime_layout.addWidget(self.runtime_text)
        runtime_layout.addStretch()
        runtime_layout.addWidget(self.frame_text)
        root.addWidget(self.runtime)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter, 1)

        camera_side = QWidget()
        camera_layout = QVBoxLayout(camera_side)
        camera_layout.setContentsMargins(0, 0, 8, 0)
        camera_layout.setSpacing(10)
        self.video = VideoView()
        camera_layout.addWidget(self.video, 1)
        self.capture_banner = QLabel(
            "Centre una hoja dentro del ROI ampliado y capture el fotograma."
        )
        self.capture_banner.setObjectName("captureGuide")
        self.capture_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.capture_banner.setWordWrap(True)
        camera_layout.addWidget(self.capture_banner)
        buttons = QHBoxLayout()
        self.capture_button = QPushButton("Capturar frame")
        self.save_button = QPushButton("Guardar registro")
        self.save_button.setEnabled(False)
        self.open_folder = QPushButton("Abrir carpeta ROI")
        buttons.addWidget(self.capture_button)
        buttons.addWidget(self.save_button)
        buttons.addStretch()
        buttons.addWidget(self.open_folder)
        camera_layout.addLayout(buttons)
        splitter.addWidget(camera_side)

        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)
        right_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        right_scroll.setMinimumWidth(410)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)
        self.panel_tabs = QTabWidget()
        self.registration = RegistrationPanel(config)
        self.camera = CameraPanel(config)
        self.panel_tabs.addTab(self.registration, "Registro")
        self.panel_tabs.addTab(self.camera, "Camara")
        right_layout.addWidget(self.panel_tabs)
        self.quality = QualityPanel()
        right_layout.addWidget(self.quality)
        right_layout.addStretch()
        right_scroll.setWidget(right)
        splitter.addWidget(right_scroll)
        splitter.setSizes([920, 430])


class RecordsTab(QWidget):
    def __init__(self, store: CaptureStore) -> None:
        super().__init__()
        self.store = store
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        controls = QHBoxLayout()
        self.filter = QComboBox()
        self.filter.addItem("Todas", "")
        for value in CAPTURE_LABELS:
            self.filter.addItem(LABEL_DISPLAY[value], value)
        self.summary = QLabel("")
        self.summary.setObjectName("muted")
        self.refresh_button = QPushButton("Actualizar")
        self.open_root = QPushButton("Abrir datos")
        controls.addWidget(QLabel("Etiqueta"))
        controls.addWidget(self.filter)
        controls.addWidget(self.summary)
        controls.addStretch()
        controls.addWidget(self.open_root)
        controls.addWidget(self.refresh_button)
        root.addLayout(controls)

        headers = [
            "Fecha",
            "Frame",
            "Etiqueta",
            "Planta",
            "Especimen",
            "Cara",
            "Orientacion",
            "Calidad",
            "ROI",
            "Archivo ROI",
        ]
        self.table = QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.table, 1)
        self.filter.currentIndexChanged.connect(self.refresh)
        self.refresh_button.clicked.connect(self.refresh)
        self.open_root.clicked.connect(self._open_root)
        self.table.cellDoubleClicked.connect(self._open_capture)
        self.refresh()

    def refresh(self) -> None:
        rows = self.store.rows()
        selected = str(self.filter.currentData() or "")
        if selected:
            rows = [row for row in rows if row.get("etiqueta_real") == selected]
        self.table.setRowCount(len(rows))
        for row_index, row in enumerate(reversed(rows)):
            values = [
                row.get("fecha", ""),
                row.get("frame_id", ""),
                LABEL_DISPLAY.get(
                    row.get("etiqueta_real", ""),
                    row.get("etiqueta_real", ""),
                ),
                row.get("plant_id", ""),
                row.get("specimen_id", ""),
                row.get("cara_hoja", ""),
                row.get("orientacion", ""),
                row.get("puntaje_calidad", ""),
                (
                    f"{row.get('roi_x','')},{row.get('roi_y','')},"
                    f"{row.get('roi_width','')}x{row.get('roi_height','')}"
                ),
                row.get("archivo_roi", ""),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 9:
                    item.setData(Qt.ItemDataRole.UserRole, row.get("archivo_roi", ""))
                self.table.setItem(row_index, column, item)
        all_rows = self.store.rows()
        counts = {
            label: sum(row.get("etiqueta_real") == label for row in all_rows)
            for label in CAPTURE_LABELS
        }
        self.summary.setText(
            f"Total {len(all_rows)} | "
            + " | ".join(
                f"{LABEL_DISPLAY[label]} {counts[label]}" for label in CAPTURE_LABELS
            )
        )

    def _open_root(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.store.root)))

    def _open_capture(self, row: int, column: int) -> None:
        del column
        item = self.table.item(row, 9)
        if item is None:
            return
        relative = str(item.data(Qt.ItemDataRole.UserRole) or item.text())
        path = self.store.root / relative
        if path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class MainWindow(QMainWindow):
    def __init__(self, start_workers: bool = True) -> None:
        super().__init__()
        self.config = load_config()
        connection_config = self.config["connection"]
        self.connection = Connection(
            host=str(connection_config["host"]),
            control_port=int(connection_config["control_port"]),
            stream_port=int(connection_config["stream_port"]),
        )
        self.store = CaptureStore()
        self.latest_capture: dict[str, Any] | None = None
        self.device_worker: DeviceWorker | None = None
        self.stream_worker: MjpegWorker | None = None
        self.syncing = False
        self.connected = False
        self.sensor_controls: dict[str, dict[str, Any]] = {}

        self.setWindowTitle(APP_NAME)
        self.resize(1500, 940)
        self.setMinimumSize(1180, 760)
        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel(APP_NAME)
        title.setObjectName("appTitle")
        self.connection_detail = QLabel("Red esperada: VID-ESP32-EYE")
        self.connection_detail.setObjectName("muted")
        self.connection_badge = QLabel("DESCONECTADO")
        self.connection_badge.setObjectName("connectionOff")
        self.connection_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.connection_badge.setMinimumWidth(120)
        self.reconnect_button = QPushButton("Reconectar")
        self.reconnect_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_BrowserReload)
        )
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.connection_detail)
        header.addWidget(self.connection_badge)
        header.addWidget(self.reconnect_button)
        root.addLayout(header)

        self.tabs = QTabWidget()
        self.acquisition = AcquisitionTab(self.config)
        self.records = RecordsTab(self.store)
        self.tabs.addTab(self.acquisition, "Adquisicion")
        self.tabs.addTab(self.records, "Registros")
        root.addWidget(self.tabs, 1)
        self.footer = QLabel("Aplicacion lista")
        self.footer.setObjectName("muted")
        root.addWidget(self.footer)

        self._apply_style()
        self._configure_icons()
        self._connect_ui()
        self._sync_view_from_controls()

        self.settings_timer = QTimer(self)
        self.settings_timer.setSingleShot(True)
        self.settings_timer.setInterval(450)
        self.settings_timer.timeout.connect(self._send_settings)
        self.light_timer = QTimer(self)
        self.light_timer.setSingleShot(True)
        self.light_timer.setInterval(250)
        self.light_timer.timeout.connect(self._send_light)
        if start_workers:
            QTimer.singleShot(100, self._start_workers)

    def _configure_icons(self) -> None:
        self.acquisition.capture_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton)
        )
        self.acquisition.save_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton)
        )
        self.acquisition.open_folder.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DirOpenIcon)
        )

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QWidget {
                color: #25332b;
                font-family: "Segoe UI";
                font-size: 10.5pt;
            }
            QWidget#root { background: #f2f5f1; }
            QLabel, QCheckBox { background: transparent; }
            QLabel#appTitle {
                font-size: 19pt;
                font-weight: 650;
                color: #17271e;
            }
            QLabel#muted { color: #68756d; }
            QLabel#sectionTitle {
                color: #3e5146;
                font-weight: 700;
                font-size: 10pt;
            }
            QLabel#value { font-weight: 700; }
            QLabel#connectionOff, QLabel#connectionOn {
                border-radius: 6px;
                padding: 7px 11px;
                font-size: 9pt;
                font-weight: 700;
            }
            QLabel#connectionOff { color: #8d392a; background: #f7dfd9; }
            QLabel#connectionOn { color: #176344; background: #d9eee3; }
            QFrame#panel, QFrame#runtime {
                background: #ffffff;
                border: 1px solid #d9e0da;
                border-radius: 6px;
            }
            QLabel#captureGuide, QLabel#qualityPending,
            QLabel#qualityValid, QLabel#qualityInvalid {
                border-radius: 5px;
                padding: 8px 11px;
                font-weight: 700;
            }
            QLabel#captureGuide, QLabel#qualityPending {
                color: #4f5f56;
                background: #e7ece7;
            }
            QLabel#qualityValid { color: #176344; background: #d9eee3; }
            QLabel#qualityInvalid { color: #8d392a; background: #f7dfd9; }
            QTabWidget::pane { border: 0; background: transparent; }
            QTabBar::tab {
                background: #e2e8e2;
                color: #4d5c53;
                border: 0;
                padding: 9px 18px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: #ffffff;
                color: #1c5a3d;
                font-weight: 700;
            }
            QPushButton {
                background: #ffffff;
                border: 1px solid #c6d0c8;
                border-radius: 6px;
                padding: 8px 13px;
                min-height: 21px;
            }
            QPushButton:hover { background: #ebf2ed; border-color: #86a28f; }
            QPushButton:pressed { background: #dce8df; }
            QPushButton:disabled { color: #98a29b; background: #e9ede9; }
            QLineEdit, QComboBox, QSpinBox {
                background: #ffffff;
                border: 1px solid #c6d0c8;
                border-radius: 5px;
                padding: 6px 8px;
                min-height: 20px;
            }
            QComboBox QAbstractItemView {
                background: #ffffff;
                selection-background-color: #dce9df;
                selection-color: #173c2a;
            }
            QSlider::groove:horizontal {
                height: 5px;
                background: #d7ded8;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                width: 15px;
                margin: -5px 0;
                background: #347658;
                border-radius: 7px;
            }
            QTableWidget {
                background: #ffffff;
                alternate-background-color: #f5f8f5;
                border: 1px solid #d9e0da;
                gridline-color: #e5eae6;
            }
            QHeaderView::section {
                background: #e4e9e4;
                border: 0;
                border-right: 1px solid #d2d9d3;
                padding: 7px;
                font-weight: 700;
            }
            QTableWidget::item:selected {
                background: #dce9df;
                color: #173c2a;
            }
            """
        )

    def _connect_ui(self) -> None:
        acq = self.acquisition
        cam = acq.camera
        self.reconnect_button.clicked.connect(self._restart_workers)
        acq.capture_button.clicked.connect(self._request_capture)
        acq.save_button.clicked.connect(self._save_capture)
        acq.open_folder.clicked.connect(self._open_roi_folder)
        cam.display_mode.currentIndexChanged.connect(self._sync_view_from_controls)
        for field in (
            cam.roi_enabled,
            cam.roi_x,
            cam.roi_y,
            cam.roi_width,
            cam.roi_height,
        ):
            if isinstance(field, QCheckBox):
                field.toggled.connect(self._roi_changed)
            else:
                field.valueChanged.connect(self._roi_changed)
        cam.roi_reset.clicked.connect(self._reset_roi)
        cam.preview_fps.valueChanged.connect(self._schedule_settings)
        cam.jpeg_quality.valueChanged.connect(self._schedule_settings)
        cam.light_brightness.valueChanged.connect(self._light_value_changed)
        cam.light_enabled.toggled.connect(self._schedule_light)
        cam.sensor_refresh.clicked.connect(self._refresh_sensor)
        cam.sensor_apply.clicked.connect(self._apply_sensor)
        cam.sensor_control.currentTextChanged.connect(self._sensor_selected)

    def _start_workers(self) -> None:
        self.device_worker = DeviceWorker(self.connection)
        self.device_worker.connection_state.connect(self._on_connection)
        self.device_worker.status_received.connect(self._on_status)
        self.device_worker.capture_received.connect(self._on_capture)
        self.device_worker.capture_failed.connect(self._on_capture_failed)
        self.device_worker.command_result.connect(self._on_command_result)
        self.device_worker.sensor_received.connect(self._on_sensor)
        self.device_worker.start()

        self.stream_worker = MjpegWorker(self.connection)
        self.stream_worker.frame_received.connect(self.acquisition.video.set_jpeg)
        self.stream_worker.stream_state.connect(self._on_stream)
        self.stream_worker.start()

    def _stop_workers(self) -> None:
        if self.device_worker is not None:
            self.device_worker.stop()
            if not self.device_worker.wait(4000):
                self.device_worker.terminate()
                self.device_worker.wait(1000)
            self.device_worker = None
        if self.stream_worker is not None:
            self.stream_worker.stop()
            if not self.stream_worker.wait(4000):
                self.stream_worker.terminate()
                self.stream_worker.wait(1000)
            self.stream_worker = None

    def _restart_workers(self) -> None:
        self.footer.setText("Reconectando")
        self._stop_workers()
        self._on_connection(False, "Reconectando")
        self._start_workers()

    def _on_connection(self, connected: bool, detail: str) -> None:
        self.connected = connected
        self.connection_badge.setText("CONECTADO" if connected else "DESCONECTADO")
        self.connection_badge.setObjectName(
            "connectionOn" if connected else "connectionOff"
        )
        self.connection_badge.style().unpolish(self.connection_badge)
        self.connection_badge.style().polish(self.connection_badge)
        self.connection_detail.setText(detail)
        self.acquisition.runtime_text.setText(detail)
        self.acquisition.capture_button.setEnabled(connected)

    def _on_stream(self, connected: bool, detail: str) -> None:
        self.acquisition.video.set_placeholder(detail)
        if connected:
            self.footer.setText("Video listo")

    def _on_status(self, status: dict[str, Any]) -> None:
        frame_id = int(status.get("latest_frame_id", 0))
        roi = status.get("settings", {}).get("roi", self.acquisition.camera.roi())
        roi = normalize_roi(roi)
        self.acquisition.frame_text.setText(
            f"Frame {frame_id} | ROI {roi['x']},{roi['y']},"
            f"{roi['width']}x{roi['height']}"
        )

    def _request_capture(self) -> None:
        if self.device_worker is None:
            return
        self.latest_capture = None
        self.acquisition.save_button.setEnabled(False)
        self.acquisition.capture_button.setEnabled(False)
        self.acquisition.capture_banner.setText("Congelando el RGB565 y su ROI...")
        self.device_worker.request_capture()

    def _on_capture(self, capture: dict[str, Any]) -> None:
        self.latest_capture = capture
        self.acquisition.save_button.setEnabled(True)
        self.acquisition.capture_button.setEnabled(self.connected)
        self.acquisition.quality.update_quality(capture["quality"])
        roi = capture["roi"]
        self.acquisition.frame_text.setText(
            f"Frame {capture['frame_id']} congelado | ROI "
            f"{roi['x']},{roi['y']},{roi['width']}x{roi['height']}"
        )
        if capture["quality"].get("valid"):
            self.acquisition.capture_banner.setText(
                "CAPTURA APTA | Complete el registro y guarde."
            )
            self.acquisition.capture_banner.setObjectName("qualityValid")
        else:
            reasons = ", ".join(capture["quality"].get("reasons", []))
            self.acquisition.capture_banner.setText(
                f"REVISAR CAPTURA | {reasons}. Puede repetirla o conservar evidencia."
            )
            self.acquisition.capture_banner.setObjectName("qualityInvalid")
        self.acquisition.capture_banner.style().unpolish(
            self.acquisition.capture_banner
        )
        self.acquisition.capture_banner.style().polish(
            self.acquisition.capture_banner
        )
        self.footer.setText(
            f"Frame {capture['frame_id']} listo | "
            f"metodo {capture.get('capture_method','')}"
        )

    def _on_capture_failed(self, message: str) -> None:
        self.acquisition.capture_button.setEnabled(self.connected)
        self.acquisition.capture_banner.setText("No se pudo capturar el fotograma.")
        QMessageBox.critical(self, "Captura ESP32", message)

    def _save_capture(self) -> None:
        if self.latest_capture is None:
            return
        missing = self.acquisition.registration.validate()
        if missing:
            QMessageBox.warning(
                self,
                "Registro incompleto",
                "Complete estos campos antes de guardar:\n\n- "
                + "\n- ".join(missing),
            )
            self.acquisition.panel_tabs.setCurrentIndex(0)
            return
        frame_id = int(self.latest_capture["frame_id"])
        raw_hash = f"{fnv1a32(bytes(self.latest_capture['rgb565'])):08x}"
        duplicate = self.store.find_duplicate(frame_id, raw_hash)
        if duplicate is not None:
            answer = QMessageBox.question(
                self,
                "Captura repetida",
                (
                    "Este frame o su contenido ya fue guardado.\n\n"
                    f"{duplicate.get('archivo_roi','')}\n\n"
                    "Desea guardar otra copia?"
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        try:
            row = self.store.save(
                self.latest_capture,
                self.acquisition.registration.values(),
            )
            self.records.refresh()
            self.acquisition.registration.clear_after_save()
            self.latest_capture = None
            self.acquisition.save_button.setEnabled(False)
            self.acquisition.capture_banner.setText(
                "REGISTRO GUARDADO | Coloque la siguiente hoja."
            )
            self.acquisition.capture_banner.setObjectName("qualityValid")
            self.acquisition.capture_banner.style().unpolish(
                self.acquisition.capture_banner
            )
            self.acquisition.capture_banner.style().polish(
                self.acquisition.capture_banner
            )
            self.footer.setText(f"ROI guardado: {row['archivo_roi']}")
            self._persist_config()
        except Exception as exc:
            QMessageBox.critical(self, "Guardar registro", str(exc))

    def _on_command_result(self, name: str, ok: bool, message: str) -> None:
        if name != "capture":
            self.footer.setText(message)
        if not ok and name != "capture":
            self.footer.setText(f"No se pudo aplicar {name}: {message}")

    def _roi_changed(self) -> None:
        if self.syncing:
            return
        self._sync_view_from_controls()
        self._schedule_settings()

    def _sync_view_from_controls(self) -> None:
        camera = self.acquisition.camera
        roi = camera.roi()
        self.acquisition.video.set_roi(roi)
        self.acquisition.video.set_display_mode(
            str(camera.display_mode.currentData())
        )

    def _reset_roi(self) -> None:
        self.syncing = True
        self.acquisition.camera.reset_roi()
        self.syncing = False
        self._sync_view_from_controls()
        self._send_settings()

    def _schedule_settings(self) -> None:
        if not self.syncing and hasattr(self, "settings_timer"):
            self.settings_timer.start()

    def _send_settings(self) -> None:
        if self.device_worker is None:
            return
        camera = self.acquisition.camera
        self.device_worker.update_settings(
            camera.preview_fps.value(),
            camera.jpeg_quality.value(),
            camera.roi(),
        )
        self._persist_config()

    def _light_value_changed(self, value: int) -> None:
        self.acquisition.camera.light_value.setText(f"{value}%")
        self._schedule_light()

    def _schedule_light(self) -> None:
        if not self.syncing and hasattr(self, "light_timer"):
            self.light_timer.start()

    def _send_light(self) -> None:
        if self.device_worker is None:
            return
        camera = self.acquisition.camera
        self.device_worker.set_light(
            camera.light_enabled.isChecked(),
            camera.light_brightness.value(),
        )
        self._persist_config()

    def _refresh_sensor(self) -> None:
        if self.device_worker is not None:
            self.device_worker.refresh_sensor()

    def _on_sensor(self, status: dict[str, Any]) -> None:
        controls = status.get("controls", {})
        self.sensor_controls = {
            str(name): data
            for name, data in controls.items()
            if data.get("supported")
        }
        combo = self.acquisition.camera.sensor_control
        previous = combo.currentText()
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(sorted(self.sensor_controls))
        if previous in self.sensor_controls:
            combo.setCurrentText(previous)
        combo.blockSignals(False)
        self._sensor_selected(combo.currentText())

    def _sensor_selected(self, name: str) -> None:
        control = self.sensor_controls.get(name)
        field = self.acquisition.camera.sensor_value
        button = self.acquisition.camera.sensor_apply
        field.setEnabled(control is not None)
        button.setEnabled(control is not None)
        if control is None:
            return
        field.setRange(
            int(control.get("minimum", -10000)),
            int(control.get("maximum", 10000)),
        )
        field.setSingleStep(max(1, int(control.get("step", 1))))
        field.setValue(int(control.get("value", 0)))

    def _apply_sensor(self) -> None:
        if self.device_worker is None:
            return
        camera = self.acquisition.camera
        name = camera.sensor_control.currentText()
        if name:
            self.device_worker.set_sensor(name, camera.sensor_value.value())

    def _open_roi_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.store.roi_images)))

    def _persist_config(self) -> None:
        camera = self.acquisition.camera
        registration = self.acquisition.registration.values()
        self.config["camera"] = {
            "preview_fps": camera.preview_fps.value(),
            "jpeg_quality": camera.jpeg_quality.value(),
            "light_enabled": camera.light_enabled.isChecked(),
            "light_brightness": camera.light_brightness.value(),
            "roi": camera.roi(),
            "display_mode": str(camera.display_mode.currentData()),
        }
        self.config["registration"] = {
            "operator": registration["operador"],
            "session_id": registration["session_id"],
            "environment_id": registration["environment_id"],
            "source": registration["fuente"],
        }
        save_config(self.config)

    def closeEvent(self, event: Any) -> None:
        self._persist_config()
        self._stop_workers()
        event.accept()


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    ensure_application_font()
    window = MainWindow()
    window.show()
    return app.exec()
