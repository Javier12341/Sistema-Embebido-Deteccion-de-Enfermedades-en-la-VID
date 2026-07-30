from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from PIL import Image
from PySide6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    QTimer,
    QUrl,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QImage,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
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

from grape_app.capture_store import CAPTURE_LABELS, CaptureStore
from grape_app.core import (
    CONFIDENCE_THRESHOLD,
    DEFAULT_ROI,
    LABELS,
    MARGIN_THRESHOLD,
    Prediction,
    fnv1a32,
)
from grape_app.workers import EspAnalysisWorker, LocalInferenceWorker, MjpegWorker


APP_NAME = "VID | Diagnostico Embebido"
COLORS = {
    "bacteriana": "#c34e35",
    "mildiu": "#39745a",
    "oidio": "#b07a1f",
    "saludables": "#22835b",
    "no_concluyente": "#657068",
}


def ensure_application_font() -> None:
    if "Segoe UI" in QFontDatabase.families():
        return
    for font_path in (
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
    ):
        if font_path.exists() and QFontDatabase.addApplicationFont(str(font_path)) >= 0:
            break


class VideoView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        ensure_application_font()
        self.image = QImage()
        self.placeholder = "Esperando video del ESP32"
        self.roi = dict(DEFAULT_ROI)
        self.setMinimumSize(240, 240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_jpeg(self, data: bytes) -> None:
        image = QImage.fromData(data, "JPEG")
        if not image.isNull():
            self.image = image
            self.update()

    def set_placeholder(self, text: str) -> None:
        self.placeholder = text
        self.update()

    def set_roi(self, roi: dict[str, Any]) -> None:
        self.roi = dict(DEFAULT_ROI) | dict(roi)
        self.update()

    def paintEvent(self, event: Any) -> None:
        del event
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#111713"))
        if self.image.isNull():
            painter.setPen(QColor("#aab5ad"))
            painter.setFont(QFont("Segoe UI", 12))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.placeholder)
            return

        scaled = self.image.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        left = (self.width() - scaled.width()) // 2
        top = (self.height() - scaled.height()) // 2
        target = QRect(left, top, scaled.width(), scaled.height())
        painter.drawImage(target, scaled)

        if not bool(self.roi.get("enabled", True)):
            return
        source_width = max(1, self.image.width())
        source_height = max(1, self.image.height())
        guide = QRect(
            target.left()
            + int(int(self.roi.get("x", 0)) * target.width() / source_width),
            target.top()
            + int(int(self.roi.get("y", 0)) * target.height() / source_height),
            max(
                1,
                int(
                    int(self.roi.get("width", source_width))
                    * target.width()
                    / source_width
                ),
            ),
            max(
                1,
                int(
                    int(self.roi.get("height", source_height))
                    * target.height()
                    / source_height
                ),
            ),
        ).intersected(target)
        shade = QColor(5, 12, 8, 105)
        painter.fillRect(QRect(target.left(), target.top(), target.width(), guide.top() - target.top()), shade)
        painter.fillRect(QRect(target.left(), guide.bottom() + 1, target.width(), target.bottom() - guide.bottom()), shade)
        painter.fillRect(QRect(target.left(), guide.top(), guide.left() - target.left(), guide.height()), shade)
        painter.fillRect(QRect(guide.right() + 1, guide.top(), target.right() - guide.right(), guide.height()), shade)
        painter.setPen(QPen(QColor(255, 255, 255, 210), 2))
        corner = max(18, min(guide.width(), guide.height()) // 9)
        lines = [
            (guide.left(), guide.top(), guide.left() + corner, guide.top()),
            (guide.left(), guide.top(), guide.left(), guide.top() + corner),
            (guide.right(), guide.top(), guide.right() - corner, guide.top()),
            (guide.right(), guide.top(), guide.right(), guide.top() + corner),
            (guide.left(), guide.bottom(), guide.left() + corner, guide.bottom()),
            (guide.left(), guide.bottom(), guide.left(), guide.bottom() - corner),
            (guide.right(), guide.bottom(), guide.right() - corner, guide.bottom()),
            (guide.right(), guide.bottom(), guide.right(), guide.bottom() - corner),
        ]
        for line in lines:
            painter.drawLine(*line)


class ProbabilityPanel(QFrame):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("section")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        layout.addWidget(title_label)

        self.bars: dict[str, QProgressBar] = {}
        self.values: dict[str, QLabel] = {}
        self.animations: dict[str, QPropertyAnimation] = {}
        for label in LABELS:
            header = QHBoxLayout()
            name = QLabel(label.capitalize())
            name.setObjectName("probabilityName")
            value = QLabel("0.00%")
            value.setObjectName("probabilityValue")
            value.setAlignment(Qt.AlignmentFlag.AlignRight)
            value.setMinimumWidth(64)
            header.addWidget(name)
            header.addStretch()
            header.addWidget(value)
            layout.addLayout(header)

            bar = QProgressBar()
            bar.setRange(0, 10000)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
            bar.setStyleSheet(
                "QProgressBar { background: #e3e8e3; border: 0; border-radius: 4px; }"
                f"QProgressBar::chunk {{ background: {COLORS[label]}; border-radius: 4px; }}"
            )
            layout.addWidget(bar)
            self.bars[label] = bar
            self.values[label] = value

    def set_scores(self, scores: dict[str, float]) -> None:
        for label in LABELS:
            score = max(0.0, min(1.0, float(scores.get(label, 0.0))))
            target = int(round(score * 10000))
            animation = QPropertyAnimation(self.bars[label], b"value", self)
            animation.setDuration(380)
            animation.setStartValue(self.bars[label].value())
            animation.setEndValue(target)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            animation.start()
            self.animations[label] = animation
            self.values[label].setText(f"{score * 100:.2f}%")


class DiagnosisBlock(QFrame):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("section")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)
        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        self.diagnosis = QLabel("Pendiente")
        self.diagnosis.setObjectName("diagnosis")
        self.diagnosis.setWordWrap(True)
        self.details = QLabel("Confianza 0.00% | Margen 0.00%")
        self.details.setObjectName("muted")
        layout.addWidget(title_label)
        layout.addWidget(self.diagnosis)
        layout.addWidget(self.details)

        self.opacity = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity)
        self.fade = QPropertyAnimation(self.opacity, b"opacity", self)
        self.fade.setDuration(260)

    def set_result(
        self,
        label: str,
        confidence: float,
        margin: float,
        inconclusive: bool,
    ) -> None:
        display = "No concluyente" if inconclusive else label.capitalize()
        color_key = "no_concluyente" if inconclusive else label
        self.diagnosis.setText(display)
        self.diagnosis.setStyleSheet(f"color: {COLORS.get(color_key, '#33443a')};")
        self.details.setText(
            f"Confianza {confidence * 100:.2f}% | Margen {margin * 100:.2f}%"
        )
        self.fade.stop()
        self.opacity.setOpacity(0.45)
        self.fade.setStartValue(0.45)
        self.fade.setEndValue(1.0)
        self.fade.start()


class QualityPanel(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("section")
        layout = QGridLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setHorizontalSpacing(18)
        layout.setVerticalSpacing(7)
        title = QLabel("Calidad del fotograma")
        title.setObjectName("sectionTitle")
        layout.addWidget(title, 0, 0, 1, 2)
        self.verdict = QLabel("Calidad pendiente")
        self.verdict.setObjectName("qualityPending")
        self.verdict.setWordWrap(True)
        layout.addWidget(self.verdict, 1, 0, 1, 2)
        self.fields: dict[str, QLabel] = {}
        rows = [
            ("brightness", "Brillo"),
            ("contrast", "Contraste"),
            ("sharpness", "Nitidez"),
            ("shadows", "Sombras"),
            ("overexposed", "Sobreexposicion"),
        ]
        for row, (key, label) in enumerate(rows, start=2):
            layout.addWidget(QLabel(label), row, 0)
            value = QLabel("-")
            value.setObjectName("qualityValue")
            value.setAlignment(Qt.AlignmentFlag.AlignRight)
            layout.addWidget(value, row, 1)
            self.fields[key] = value
        self.status = QLabel("Sin medicion")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        layout.addWidget(self.status, len(rows) + 2, 0, 1, 2)

    def set_quality(self, quality: dict[str, Any]) -> None:
        self.fields["brightness"].setText(f"{quality['brightness']:.1f} / 255")
        self.fields["contrast"].setText(f"{quality['contrast']:.1f}")
        self.fields["sharpness"].setText(f"{quality['sharpness']:.1f}")
        self.fields["shadows"].setText(f"{quality['shadows']:.1f}%")
        self.fields["overexposed"].setText(f"{quality['overexposed']:.1f}%")
        light = str(quality["light_status"]).replace("_", " ")
        focus = str(quality["focus_status"]).replace("_", " ")
        score = float(quality.get("quality_score", 0.0))
        if quality.get("valid"):
            self.verdict.setText(f"CAPTURA APTA | Calidad {score:.0f}/100")
            self.verdict.setObjectName("qualityValid")
            self.status.setText(f"Luz {light} | Nitidez {focus}")
        else:
            reasons = ", ".join(quality.get("reasons", []))
            recommendations = ". ".join(quality.get("recommendations", []))
            self.verdict.setText(f"CAPTURA NO APTA | {reasons}")
            self.verdict.setObjectName("qualityInvalid")
            self.status.setText(recommendations)
        self.verdict.style().unpolish(self.verdict)
        self.verdict.style().polish(self.verdict)


class LiveTab(QWidget):
    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.runtime_bar = QFrame()
        self.runtime_bar.setObjectName("runtimeBar")
        runtime_layout = QHBoxLayout(self.runtime_bar)
        runtime_layout.setContentsMargins(12, 7, 12, 7)
        self.runtime_text = QLabel("ESP32 sin conexion")
        self.runtime_text.setObjectName("muted")
        self.memory_text = QLabel("Frame - | IA - | PSRAM -")
        self.memory_text.setObjectName("muted")
        runtime_layout.addWidget(self.runtime_text)
        runtime_layout.addStretch()
        runtime_layout.addWidget(self.memory_text)
        root.addWidget(self.runtime_bar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter, 1)

        camera_side = QWidget()
        camera_layout = QVBoxLayout(camera_side)
        camera_layout.setContentsMargins(0, 0, 8, 0)
        camera_layout.setSpacing(10)
        self.video = VideoView()
        camera_layout.addWidget(self.video, 1)

        self.quality_banner = QLabel(
            "Centre una sola hoja dentro de la guia antes de analizar"
        )
        self.quality_banner.setObjectName("captureGuide")
        self.quality_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.quality_banner.setWordWrap(True)
        self.quality_banner.setMinimumHeight(38)
        camera_layout.addWidget(self.quality_banner)

        action_row = QHBoxLayout()
        self.analyze_button = QPushButton("Analizar ahora")
        self.save_button = QPushButton("Guardar captura")
        self.save_button.setEnabled(False)
        action_row.addWidget(self.analyze_button)
        action_row.addWidget(self.save_button)
        action_row.addStretch()
        camera_layout.addLayout(action_row)

        capture_metadata = QFrame()
        capture_metadata.setObjectName("controls")
        metadata_layout = QGridLayout(capture_metadata)
        metadata_layout.setContentsMargins(12, 10, 12, 10)
        self.true_label = QComboBox()
        self.true_label.addItems(["sin_etiquetar", *CAPTURE_LABELS])
        self.true_label.setMinimumWidth(145)
        self.source = QComboBox()
        self.source.addItems(["impresa", "hoja_real", "pantalla", "otra"])
        self.source.setMinimumWidth(120)
        self.notes = QLineEdit()
        self.notes.setPlaceholderText("Notas de la captura")
        self.source_image_id = QLineEdit()
        self.source_image_id.setPlaceholderText("Ej. PDF_mildiu_03")
        self.specimen_id = QLineEdit()
        self.specimen_id.setPlaceholderText("Ej. hoja_real_012")
        metadata_layout.addWidget(QLabel("Etiqueta real"), 0, 0)
        metadata_layout.addWidget(self.true_label, 0, 1)
        metadata_layout.addWidget(QLabel("Origen"), 0, 2)
        metadata_layout.addWidget(self.source, 0, 3)
        metadata_layout.addWidget(QLabel("Notas"), 1, 0)
        metadata_layout.addWidget(self.notes, 1, 1, 1, 3)
        metadata_layout.addWidget(QLabel("Imagen origen"), 2, 0)
        metadata_layout.addWidget(self.source_image_id, 2, 1)
        metadata_layout.addWidget(QLabel("Especimen"), 2, 2)
        metadata_layout.addWidget(self.specimen_id, 2, 3)
        controls = QFrame()
        controls.setObjectName("controls")
        controls_layout = QGridLayout(controls)
        controls_layout.setContentsMargins(12, 10, 12, 10)
        controls_layout.setVerticalSpacing(5)
        self.auto_inference = QCheckBox("Analisis automatico")
        self.interval = QSpinBox()
        self.interval.setRange(1, 60)
        self.interval.setSuffix(" s")
        self.interval.setValue(4)
        self.light_enabled = QCheckBox("Luz LCD")
        self.light_enabled.setChecked(True)
        self.brightness = QSlider(Qt.Orientation.Horizontal)
        self.brightness.setRange(0, 100)
        self.brightness.setValue(45)
        self.brightness.setMinimumWidth(140)
        self.brightness_value = QLabel("45%")
        self.preview_fps = QSpinBox()
        self.preview_fps.setRange(1, 12)
        self.preview_fps.setValue(8)
        self.preview_fps.setSuffix(" FPS")
        self.jpeg_quality = QSlider(Qt.Orientation.Horizontal)
        self.jpeg_quality.setRange(20, 90)
        self.jpeg_quality.setValue(65)
        self.jpeg_quality.setMinimumWidth(120)
        self.jpeg_quality_value = QLabel("65")
        self.roi_enabled = QCheckBox("Usar ROI")
        self.roi_enabled.setChecked(bool(DEFAULT_ROI["enabled"]))
        self.roi_x = QSpinBox()
        self.roi_y = QSpinBox()
        self.roi_width = QSpinBox()
        self.roi_height = QSpinBox()
        self.roi_x.setRange(0, 208)
        self.roi_y.setRange(0, 208)
        self.roi_width.setRange(32, 240)
        self.roi_height.setRange(32, 240)
        self.roi_x.setValue(int(DEFAULT_ROI["x"]))
        self.roi_y.setValue(int(DEFAULT_ROI["y"]))
        self.roi_width.setValue(int(DEFAULT_ROI["width"]))
        self.roi_height.setValue(int(DEFAULT_ROI["height"]))
        self.roi_reset = QPushButton("Restablecer ROI")
        self.sensor_control = QComboBox()
        self.sensor_control.setMinimumWidth(155)
        self.sensor_value = QSpinBox()
        self.sensor_value.setRange(-10000, 10000)
        self.sensor_refresh = QPushButton("Leer sensor")
        self.sensor_apply = QPushButton("Aplicar")

        controls_layout.addWidget(self.auto_inference, 0, 0)
        controls_layout.addWidget(QLabel("Intervalo"), 0, 1)
        controls_layout.addWidget(self.interval, 0, 2)
        controls_layout.addWidget(self.light_enabled, 0, 3)
        controls_layout.addWidget(QLabel("Brillo"), 0, 4)
        controls_layout.addWidget(self.brightness, 0, 5)
        controls_layout.addWidget(self.brightness_value, 0, 6)
        controls_layout.addWidget(QLabel("Vista"), 1, 0)
        controls_layout.addWidget(self.preview_fps, 1, 1, 1, 2)
        controls_layout.addWidget(QLabel("JPEG"), 1, 3)
        controls_layout.addWidget(self.jpeg_quality, 1, 4, 1, 2)
        controls_layout.addWidget(self.jpeg_quality_value, 1, 6)
        controls_layout.addWidget(self.roi_enabled, 2, 0)
        controls_layout.addWidget(QLabel("X"), 2, 1)
        controls_layout.addWidget(self.roi_x, 2, 2)
        controls_layout.addWidget(QLabel("Y"), 2, 3)
        controls_layout.addWidget(self.roi_y, 2, 4)
        controls_layout.addWidget(self.roi_reset, 2, 5, 1, 2)
        controls_layout.addWidget(QLabel("Ancho"), 3, 0)
        controls_layout.addWidget(self.roi_width, 3, 1, 1, 2)
        controls_layout.addWidget(QLabel("Alto"), 3, 3)
        controls_layout.addWidget(self.roi_height, 3, 4, 1, 2)
        controls_layout.addWidget(QLabel("Sensor"), 4, 0)
        controls_layout.addWidget(self.sensor_control, 4, 1, 1, 2)
        controls_layout.addWidget(self.sensor_value, 4, 3)
        controls_layout.addWidget(self.sensor_refresh, 4, 4)
        controls_layout.addWidget(self.sensor_apply, 4, 5, 1, 2)
        self.camera_options = QTabWidget()
        self.camera_options.addTab(capture_metadata, "Registro")
        self.camera_options.addTab(controls, "Camara")
        self.camera_options.setMinimumHeight(190)
        self.camera_options.setMaximumHeight(220)
        camera_layout.addWidget(self.camera_options)
        splitter.addWidget(camera_side)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        result_side = QWidget()
        result_layout = QVBoxLayout(result_side)
        result_layout.setContentsMargins(8, 0, 0, 0)
        result_layout.setSpacing(10)
        self.esp_diagnosis = DiagnosisBlock("Diagnostico ESP32")
        self.laptop_diagnosis = DiagnosisBlock("Diagnostico laptop")
        result_layout.addWidget(self.esp_diagnosis)
        result_layout.addWidget(self.laptop_diagnosis)

        self.agreement = QLabel("Paridad pendiente")
        self.agreement.setObjectName("agreement")
        self.agreement.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.agreement.setWordWrap(True)
        self.agreement.setMinimumHeight(54)
        result_layout.addWidget(self.agreement)

        self.esp_probabilities = ProbabilityPanel("Probabilidades ESP32")
        self.laptop_probabilities = ProbabilityPanel("Probabilidades laptop")
        self.quality = QualityPanel()
        result_layout.addWidget(self.esp_probabilities)
        result_layout.addWidget(self.laptop_probabilities)
        result_layout.addWidget(self.quality)
        result_layout.addStretch()
        scroll.setWidget(result_side)
        splitter.addWidget(scroll)
        splitter.setSizes([850, 430])


class LocalTab(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.image_path: Path | None = None
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        left = QFrame()
        left.setObjectName("section")
        left_layout = QVBoxLayout(left)
        self.preview = QLabel("Sin imagen")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(440, 400)
        self.preview.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.open_button = QPushButton("Cargar imagen")
        left_layout.addWidget(self.preview, 1)
        left_layout.addWidget(self.open_button)
        root.addWidget(left, 2)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        self.diagnosis = DiagnosisBlock("Diagnostico local")
        self.probabilities = ProbabilityPanel("Probabilidades")
        self.status = QLabel("Modelo listo para analizar")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        right_layout.addWidget(self.diagnosis)
        right_layout.addWidget(self.probabilities)
        right_layout.addWidget(self.status)
        right_layout.addStretch()
        root.addWidget(right, 1)

    def show_image(self, path: Path) -> None:
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            self.preview.setText("No se pudo abrir la imagen")
            return
        self.image_path = path
        target = self.preview.size() - QSize(24, 24)
        self.preview.setPixmap(
            pixmap.scaled(
                target,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )


class HistoryTab(QWidget):
    def __init__(self, store: CaptureStore) -> None:
        super().__init__()
        self.store = store
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        filters = QHBoxLayout()
        self.class_filter = QComboBox()
        self.class_filter.addItems(["Todas", "sin_etiquetar", *CAPTURE_LABELS])
        self.agreement_filter = QComboBox()
        self.agreement_filter.addItems(["Todas", "si", "no"])
        self.label_editor = QComboBox()
        self.label_editor.addItems(["sin_etiquetar", *CAPTURE_LABELS])
        self.apply_label_button = QPushButton("Aplicar etiqueta")
        self.apply_label_button.setEnabled(False)
        self.refresh_button = QPushButton("Actualizar")
        filters.addWidget(QLabel("Etiqueta"))
        filters.addWidget(self.class_filter)
        filters.addWidget(QLabel("Coincidencia"))
        filters.addWidget(self.agreement_filter)
        filters.addStretch()
        filters.addWidget(QLabel("Corregir seleccion"))
        filters.addWidget(self.label_editor)
        filters.addWidget(self.apply_label_button)
        filters.addWidget(self.refresh_button)
        root.addLayout(filters)

        headers = [
            "Fecha",
            "Frame",
            "Etiqueta",
            "ESP32",
            "Laptop",
            "Clase igual",
            "Tensor igual",
            "Calidad",
            "Conf. ESP",
            "Nitidez",
            "Archivo",
        ]
        self.table = QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.table, 1)

        self.class_filter.currentTextChanged.connect(self.refresh)
        self.agreement_filter.currentTextChanged.connect(self.refresh)
        self.refresh_button.clicked.connect(self.refresh)
        self.apply_label_button.clicked.connect(self.apply_selected_label)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.cellDoubleClicked.connect(self.open_capture)
        self.refresh()

    def refresh(self) -> None:
        rows = self.store.rows()
        class_filter = self.class_filter.currentText()
        agreement_filter = self.agreement_filter.currentText()
        filtered = [
            row
            for row in rows
            if (class_filter == "Todas" or row.get("etiqueta_real") == class_filter)
            and (
                agreement_filter == "Todas"
                or row.get("coincidencia") == agreement_filter
            )
        ]
        self.table.setRowCount(len(filtered))
        for row_index, row in enumerate(reversed(filtered)):
            values = [
                row.get("fecha", ""),
                row.get("frame_id", ""),
                row.get("etiqueta_real", ""),
                row.get("prediccion_esp", ""),
                row.get("prediccion_laptop", ""),
                row.get("coincidencia", ""),
                row.get("entrada_identica", ""),
                row.get("calidad_valida", ""),
                f"{float(row.get('confianza_esp', 0.0)) * 100:.1f}%",
                f"{float(row.get('nitidez', 0.0)):.1f}",
                row.get("archivo", ""),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 10:
                    item.setData(Qt.ItemDataRole.UserRole, row.get("archivo", ""))
                self.table.setItem(row_index, column, item)
        self.table.resizeColumnsToContents()
        minimum_widths = [150, 72, 105, 95, 95, 85, 90, 78, 90, 78]
        for column, minimum in enumerate(minimum_widths):
            self.table.setColumnWidth(
                column,
                max(minimum, self.table.columnWidth(column)),
            )

    def open_capture(self, row: int, column: int) -> None:
        del column
        item = self.table.item(row, 10)
        if item is None:
            return
        relative_path = item.data(Qt.ItemDataRole.UserRole) or item.text()
        path = self.store.root / str(relative_path)
        if path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _selection_changed(self) -> None:
        selected = self.table.selectionModel().selectedRows()
        self.apply_label_button.setEnabled(len(selected) == 1)
        if len(selected) != 1:
            return
        current_label = self.table.item(selected[0].row(), 2)
        if current_label is not None:
            index = self.label_editor.findText(current_label.text())
            if index >= 0:
                self.label_editor.setCurrentIndex(index)

    def apply_selected_label(self) -> None:
        selected = self.table.selectionModel().selectedRows()
        if len(selected) != 1:
            return
        item = self.table.item(selected[0].row(), 10)
        if item is None:
            return
        relative_path = str(item.data(Qt.ItemDataRole.UserRole) or item.text())
        if self.store.update_label(relative_path, self.label_editor.currentText()):
            self.refresh()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1420, 900)
        self.setMinimumSize(1120, 720)
        self.store = CaptureStore()
        self.latest_analysis: dict[str, Any] | None = None
        self.local_workers: list[LocalInferenceWorker] = []
        self.syncing_controls = False
        self.controls_initialized = False
        self.slow_inference_guard_applied = False
        self.sensor_controls: dict[str, dict[str, Any]] = {}

        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 16)
        root.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel(APP_NAME)
        title.setObjectName("appTitle")
        self.connection_badge = QLabel("DESCONECTADO")
        self.connection_badge.setObjectName("connectionOff")
        self.connection_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.connection_badge.setMinimumWidth(120)
        self.connection_detail = QLabel("Red esperada: VID-ESP32-EYE")
        self.connection_detail.setObjectName("muted")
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
        self.live_tab = LiveTab()
        self.local_tab = LocalTab()
        self.history_tab = HistoryTab(self.store)
        self.tabs.addTab(self.live_tab, "ESP32 en vivo")
        self.tabs.addTab(self.local_tab, "Imagen local")
        self.tabs.addTab(self.history_tab, "Historial")
        root.addWidget(self.tabs, 1)

        self.footer_status = QLabel("Iniciando servicios")
        self.footer_status.setObjectName("muted")
        root.addWidget(self.footer_status)

        self._apply_style()
        self._configure_buttons()
        self._connect_ui()

        self.settings_timer = QTimer(self)
        self.settings_timer.setSingleShot(True)
        self.settings_timer.setInterval(450)
        self.settings_timer.timeout.connect(self._send_settings)
        self.light_timer = QTimer(self)
        self.light_timer.setSingleShot(True)
        self.light_timer.setInterval(250)
        self.light_timer.timeout.connect(self._send_light)

        self.analysis_worker: EspAnalysisWorker | None = None
        self.stream_worker: MjpegWorker | None = None
        QTimer.singleShot(100, self._start_workers)

    def _configure_buttons(self) -> None:
        self.live_tab.analyze_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay)
        )
        self.live_tab.save_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton)
        )
        self.local_tab.open_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton)
        )

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QWidget {
                color: #26332b;
                font-family: "Segoe UI";
                font-size: 10.5pt;
            }
            QWidget#root {
                background: #f3f5f1;
            }
            QLabel, QCheckBox {
                color: #26332b;
                background: transparent;
            }
            QLabel#appTitle {
                font-size: 18pt;
                font-weight: 650;
                color: #1d2c23;
            }
            QLabel#muted {
                color: #68736c;
            }
            QLabel#connectionOff, QLabel#connectionOn {
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 9pt;
                font-weight: 700;
            }
            QLabel#connectionOff {
                color: #8d392a;
                background: #f7dfd9;
            }
            QLabel#connectionOn {
                color: #1d6848;
                background: #d9eee3;
            }
            QTabWidget::pane {
                border: 0;
                background: transparent;
            }
            QTabBar::tab {
                background: #e4e9e3;
                color: #4e5c53;
                padding: 9px 18px;
                border: 0;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: #ffffff;
                color: #1f563c;
                font-weight: 650;
            }
            QFrame#section, QFrame#controls, QFrame#runtimeBar {
                background: #ffffff;
                border: 1px solid #dce2dc;
                border-radius: 6px;
            }
            QLabel#sectionTitle {
                color: #526058;
                font-size: 9.5pt;
                font-weight: 650;
            }
            QLabel#probabilityName {
                color: #26332b;
                font-weight: 600;
            }
            QLabel#probabilityValue, QLabel#qualityValue {
                color: #1f2b24;
                font-weight: 700;
            }
            QLabel#diagnosis {
                color: #33443a;
                font-size: 22pt;
                font-weight: 700;
            }
            QLabel#agreement {
                background: #e5e9e5;
                color: #58635c;
                border-radius: 6px;
                font-weight: 650;
            }
            QLabel#captureGuide, QLabel#qualityPending,
            QLabel#qualityValid, QLabel#qualityInvalid {
                border-radius: 5px;
                padding: 7px 10px;
                font-weight: 700;
            }
            QLabel#captureGuide, QLabel#qualityPending {
                color: #526058;
                background: #e8ede8;
            }
            QLabel#qualityValid {
                color: #1d6848;
                background: #d9eee3;
            }
            QLabel#qualityInvalid {
                color: #8d392a;
                background: #f7dfd9;
            }
            QPushButton {
                background: #ffffff;
                color: #26332b;
                border: 1px solid #cbd4cc;
                border-radius: 6px;
                padding: 7px 12px;
                min-height: 20px;
            }
            QPushButton:hover {
                background: #edf3ee;
                border-color: #8fac98;
            }
            QPushButton:pressed {
                background: #dfe8e1;
            }
            QPushButton:disabled {
                color: #9ba39d;
                background: #ecefec;
            }
            QLineEdit, QComboBox, QSpinBox {
                background: #ffffff;
                color: #1f2b24;
                border: 1px solid #cbd4cc;
                border-radius: 5px;
                padding: 6px 8px;
                min-height: 20px;
            }
            QLineEdit {
                placeholder-text-color: #7b867f;
            }
            QComboBox QAbstractItemView {
                background: #ffffff;
                color: #1f2b24;
                border: 1px solid #aeb9b0;
                selection-background-color: #dce9df;
                selection-color: #173c2a;
                outline: 0;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
            }
            QSlider::groove:horizontal {
                height: 5px;
                background: #d9dfda;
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
                color: #26332b;
                alternate-background-color: #f6f8f5;
                border: 1px solid #dce2dc;
                gridline-color: #e6eae6;
            }
            QHeaderView::section {
                background: #e5eae5;
                color: #344239;
                border: 0;
                border-right: 1px solid #d3dad4;
                padding: 7px;
                font-weight: 650;
            }
            QTableWidget::item:selected {
                background: #dce9df;
                color: #173c2a;
            }
            QToolTip {
                background: #26332b;
                color: #ffffff;
                border: 1px solid #526058;
                padding: 5px;
            }
            """
        )

    def _connect_ui(self) -> None:
        self.reconnect_button.clicked.connect(self._restart_workers)
        self.live_tab.analyze_button.clicked.connect(self._analyze_now)
        self.live_tab.save_button.clicked.connect(self._save_capture)
        self.live_tab.brightness.valueChanged.connect(
            lambda value: self.live_tab.brightness_value.setText(f"{value}%")
        )
        self.live_tab.jpeg_quality.valueChanged.connect(
            lambda value: self.live_tab.jpeg_quality_value.setText(str(value))
        )
        self.live_tab.brightness.valueChanged.connect(self._schedule_light)
        self.live_tab.light_enabled.toggled.connect(self._schedule_light)
        self.live_tab.auto_inference.toggled.connect(self._schedule_settings)
        self.live_tab.interval.valueChanged.connect(self._schedule_settings)
        self.live_tab.preview_fps.valueChanged.connect(self._schedule_settings)
        self.live_tab.jpeg_quality.valueChanged.connect(self._schedule_settings)
        self.live_tab.roi_enabled.toggled.connect(self._roi_controls_changed)
        self.live_tab.roi_x.valueChanged.connect(self._roi_controls_changed)
        self.live_tab.roi_y.valueChanged.connect(self._roi_controls_changed)
        self.live_tab.roi_width.valueChanged.connect(self._roi_controls_changed)
        self.live_tab.roi_height.valueChanged.connect(self._roi_controls_changed)
        self.live_tab.roi_reset.clicked.connect(self._reset_roi)
        self.live_tab.sensor_refresh.clicked.connect(self._refresh_sensor)
        self.live_tab.sensor_apply.clicked.connect(self._apply_sensor)
        self.live_tab.sensor_control.currentTextChanged.connect(
            self._sensor_selection_changed
        )
        self.local_tab.open_button.clicked.connect(self._select_local_image)

    def _start_workers(self) -> None:
        self.analysis_worker = EspAnalysisWorker()
        self.analysis_worker.connection_state.connect(self._on_connection)
        self.analysis_worker.status_received.connect(self._on_status)
        self.analysis_worker.analysis_received.connect(self._on_analysis)
        self.analysis_worker.command_result.connect(self._on_command_result)
        self.analysis_worker.model_state.connect(self._on_model_state)
        self.analysis_worker.sensor_received.connect(self._on_sensor_status)
        self.analysis_worker.start()

        self.stream_worker = MjpegWorker()
        self.stream_worker.frame_received.connect(self.live_tab.video.set_jpeg)
        self.stream_worker.stream_state.connect(self._on_stream_state)
        self.stream_worker.start()

    def _stop_workers(self) -> None:
        if self.analysis_worker is not None:
            self.analysis_worker.stop()
            if not self.analysis_worker.wait(12000):
                self.analysis_worker.terminate()
                self.analysis_worker.wait(2000)
            self.analysis_worker = None
        if self.stream_worker is not None:
            self.stream_worker.stop()
            if not self.stream_worker.wait(8000):
                self.stream_worker.terminate()
                self.stream_worker.wait(2000)
            self.stream_worker = None

    def _restart_workers(self) -> None:
        self.footer_status.setText("Reconectando")
        self._stop_workers()
        self._on_connection(False, "Reconectando")
        self._start_workers()

    def _on_model_state(self, ok: bool, message: str) -> None:
        self.footer_status.setText(message)
        if not ok:
            QMessageBox.critical(self, "Modelo TFLite", message)

    def _on_connection(self, connected: bool, detail: str) -> None:
        self.connection_badge.setText("CONECTADO" if connected else "DESCONECTADO")
        self.connection_badge.setObjectName(
            "connectionOn" if connected else "connectionOff"
        )
        self.connection_badge.style().unpolish(self.connection_badge)
        self.connection_badge.style().polish(self.connection_badge)
        self.connection_detail.setText(detail)
        self.live_tab.runtime_text.setText(detail)
        self.live_tab.analyze_button.setEnabled(connected)
        if not connected:
            self.controls_initialized = False

    def _on_stream_state(self, connected: bool, detail: str) -> None:
        self.live_tab.video.set_placeholder(detail)
        if connected:
            self.footer_status.setText(detail)

    def _on_status(self, status: dict[str, Any]) -> None:
        prediction = status.get("prediction", {})
        running = "analizando" if prediction.get("running") else "lista"
        frame_id = int(status.get("latest_frame_id", 0))
        free_psram = int(status.get("free_psram_bytes", 0)) / (1024 * 1024)
        latency = int(prediction.get("latency_ms", 0))
        self.live_tab.memory_text.setText(
            f"Frame {frame_id} | IA {running} {latency} ms | PSRAM {free_psram:.1f} MB"
        )

        if not self.controls_initialized and not self.syncing_controls:
            settings = status.get("settings", {})
            if settings:
                self.syncing_controls = True
                self.live_tab.auto_inference.setChecked(
                    bool(settings.get("auto_inference", True))
                )
                self.live_tab.interval.setValue(
                    max(1, int(settings.get("inference_interval_ms", 4000)) // 1000)
                )
                self.live_tab.light_enabled.setChecked(
                    bool(settings.get("light_enabled", True))
                )
                self.live_tab.brightness.setValue(
                    int(settings.get("light_brightness", 45))
                )
                self.live_tab.preview_fps.setValue(
                    int(settings.get("preview_fps", 8))
                )
                self.live_tab.jpeg_quality.setValue(
                    int(settings.get("jpeg_quality", 65))
                )
                roi = settings.get(
                    "roi",
                    {
                        "enabled": False,
                        "x": 0,
                        "y": 0,
                        "width": 240,
                        "height": 240,
                    },
                )
                self.live_tab.roi_enabled.setChecked(
                    bool(roi.get("enabled", False))
                )
                self.live_tab.roi_x.setValue(int(roi.get("x", 0)))
                self.live_tab.roi_y.setValue(int(roi.get("y", 0)))
                self.live_tab.roi_width.setValue(int(roi.get("width", 240)))
                self.live_tab.roi_height.setValue(int(roi.get("height", 240)))
                self.live_tab.video.set_roi(roi)
                self.syncing_controls = False
                self.controls_initialized = True

        if (
            self.controls_initialized
            and not self.slow_inference_guard_applied
            and latency >= 5000
            and self.live_tab.auto_inference.isChecked()
        ):
            self.slow_inference_guard_applied = True
            self.syncing_controls = True
            self.live_tab.auto_inference.setChecked(False)
            self.live_tab.interval.setValue(
                max(20, self.live_tab.interval.value())
            )
            self.live_tab.preview_fps.setValue(
                min(5, self.live_tab.preview_fps.value())
            )
            self.live_tab.jpeg_quality.setValue(
                max(45, self.live_tab.jpeg_quality.value())
            )
            self.syncing_controls = False
            self._send_settings()
            self.footer_status.setText(
                "Modo ANSI: analisis manual, video 5 FPS y JPEG 45+"
            )

    def _on_analysis(self, analysis: dict[str, Any]) -> None:
        self.latest_analysis = analysis
        esp = analysis["esp"]
        laptop: Prediction = analysis["laptop"]
        self.live_tab.video.set_roi(analysis.get("roi", DEFAULT_ROI))
        esp_confidence = float(esp.get("confidence", 0.0))
        esp_margin = float(esp.get("margin", 0.0))
        esp_inconclusive = (
            esp_confidence < CONFIDENCE_THRESHOLD or esp_margin < MARGIN_THRESHOLD
        )
        self.live_tab.esp_diagnosis.set_result(
            str(esp.get("class_name", "")),
            esp_confidence,
            esp_margin,
            esp_inconclusive,
        )
        self.live_tab.laptop_diagnosis.set_result(
            laptop.best_label,
            laptop.confidence,
            laptop.margin,
            laptop.inconclusive,
        )
        self.live_tab.esp_probabilities.set_scores(esp.get("probabilities", {}))
        self.live_tab.laptop_probabilities.set_scores(laptop.scores)
        quality = analysis["quality"]
        self.live_tab.quality.set_quality(quality)
        if quality.get("valid"):
            self.live_tab.quality_banner.setText(
                "CAPTURA APTA | El diagnostico puede registrarse"
            )
            self.live_tab.quality_banner.setObjectName("qualityValid")
        else:
            reason = ", ".join(quality.get("reasons", []))
            self.live_tab.quality_banner.setText(
                f"CAPTURA NO APTA | {reason}. Repita el analisis."
            )
            self.live_tab.quality_banner.setObjectName("qualityInvalid")
        self.live_tab.quality_banner.style().unpolish(
            self.live_tab.quality_banner
        )
        self.live_tab.quality_banner.style().polish(
            self.live_tab.quality_banner
        )

        comparison = analysis["comparison"]
        same_class = bool(comparison["same_class"])
        difference = int(comparison["max_raw_difference"])
        input_exact = bool(comparison.get("input_exact"))
        different_values = int(comparison.get("input_different_values", -1))
        input_max_difference = int(comparison.get("input_max_difference", -1))
        if input_exact:
            input_message = "Entrada IA: IDENTICA (76 800/76 800 valores)"
        else:
            input_message = (
                f"Entrada IA: {different_values} valores distintos "
                f"(diferencia maxima {input_max_difference})"
            )
        self.live_tab.agreement.setText(
            f"{input_message}\n"
            f"Salida: {'misma clase' if same_class else 'clases diferentes'} | "
            f"diferencia int8 maxima {difference}"
        )
        if input_exact and same_class and difference <= 2:
            style = "background:#d9eee3;color:#1d6848;"
        elif input_exact and same_class:
            style = "background:#f3e8c9;color:#805d16;"
        else:
            style = "background:#f7dfd9;color:#8d392a;"
        self.live_tab.agreement.setStyleSheet(
            style + "border-radius:6px;font-weight:650;"
        )
        self.live_tab.save_button.setEnabled(True)
        status = "listo para guardar"
        if not quality.get("valid"):
            status = "captura no apta; repitala o guardela como evidencia"
        self.footer_status.setText(f"Frame {esp.get('frame_id')} | {status}")

    def _on_command_result(self, name: str, ok: bool, message: str) -> None:
        del name
        self.footer_status.setText(message)
        if not ok:
            self._on_connection(False, message)

    def _refresh_sensor(self) -> None:
        if self.analysis_worker is not None:
            self.analysis_worker.refresh_sensor()

    def _apply_sensor(self) -> None:
        name = self.live_tab.sensor_control.currentText()
        if name and self.analysis_worker is not None:
            self.analysis_worker.set_sensor_control(
                name,
                self.live_tab.sensor_value.value(),
            )

    def _on_sensor_status(self, status: dict[str, Any]) -> None:
        controls = status.get("controls", {})
        self.sensor_controls = {
            str(name): data
            for name, data in controls.items()
            if data.get("supported")
        }
        previous = self.live_tab.sensor_control.currentText()
        self.live_tab.sensor_control.blockSignals(True)
        self.live_tab.sensor_control.clear()
        self.live_tab.sensor_control.addItems(sorted(self.sensor_controls))
        if previous in self.sensor_controls:
            self.live_tab.sensor_control.setCurrentText(previous)
        self.live_tab.sensor_control.blockSignals(False)
        self._sensor_selection_changed(
            self.live_tab.sensor_control.currentText()
        )

    def _sensor_selection_changed(self, name: str) -> None:
        control = self.sensor_controls.get(name)
        enabled = control is not None
        self.live_tab.sensor_value.setEnabled(enabled)
        self.live_tab.sensor_apply.setEnabled(enabled)
        if not enabled:
            return
        minimum = int(control.get("minimum", -10000))
        maximum = int(control.get("maximum", 10000))
        self.live_tab.sensor_value.setRange(minimum, maximum)
        self.live_tab.sensor_value.setSingleStep(
            max(1, int(control.get("step", 1)))
        )
        self.live_tab.sensor_value.setValue(int(control.get("value", 0)))

    def _analyze_now(self) -> None:
        if self.analysis_worker is not None:
            self.analysis_worker.analyze_now()
            self.footer_status.setText("Solicitud de analisis enviada")

    def _schedule_light(self) -> None:
        if not self.syncing_controls:
            self.light_timer.start()

    def _send_light(self) -> None:
        if self.analysis_worker is not None:
            self.analysis_worker.set_light(
                self.live_tab.light_enabled.isChecked(),
                self.live_tab.brightness.value(),
            )

    def _schedule_settings(self) -> None:
        if not self.syncing_controls:
            self.settings_timer.start()

    def _roi_controls_changed(self) -> None:
        roi = {
            "enabled": self.live_tab.roi_enabled.isChecked(),
            "x": self.live_tab.roi_x.value(),
            "y": self.live_tab.roi_y.value(),
            "width": self.live_tab.roi_width.value(),
            "height": self.live_tab.roi_height.value(),
        }
        self.live_tab.video.set_roi(roi)
        self._schedule_settings()

    def _reset_roi(self) -> None:
        self.syncing_controls = True
        self.live_tab.roi_enabled.setChecked(bool(DEFAULT_ROI["enabled"]))
        self.live_tab.roi_x.setValue(int(DEFAULT_ROI["x"]))
        self.live_tab.roi_y.setValue(int(DEFAULT_ROI["y"]))
        self.live_tab.roi_width.setValue(int(DEFAULT_ROI["width"]))
        self.live_tab.roi_height.setValue(int(DEFAULT_ROI["height"]))
        self.syncing_controls = False
        self.live_tab.video.set_roi(DEFAULT_ROI)
        self._send_settings()
        self.footer_status.setText("ROI restablecido a 32, 40, 176 x 176")

    def _send_settings(self) -> None:
        if self.analysis_worker is not None:
            self.analysis_worker.update_settings(
                self.live_tab.auto_inference.isChecked(),
                self.live_tab.interval.value() * 1000,
                self.live_tab.preview_fps.value(),
                self.live_tab.jpeg_quality.value(),
                self.live_tab.roi_enabled.isChecked(),
                self.live_tab.roi_x.value(),
                self.live_tab.roi_y.value(),
                self.live_tab.roi_width.value(),
                self.live_tab.roi_height.value(),
            )

    def _save_capture(self) -> None:
        if self.latest_analysis is None:
            return
        try:
            esp = self.latest_analysis["esp"]
            frame_id = int(esp.get("frame_id", 0))
            rgb565_hash = f"{fnv1a32(bytes(self.latest_analysis['rgb565'])):08x}"
            duplicate = self.store.find_duplicate(frame_id, rgb565_hash)
            if duplicate is not None:
                answer = QMessageBox.question(
                    self,
                    "Captura repetida",
                    (
                        "Este frame o su contenido RGB565 ya fue guardado.\n\n"
                        f"Registro existente: {duplicate.get('archivo', '')}\n\n"
                        "¿Desea guardar otra copia como evidencia?"
                    ),
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
            row = self.store.save(
                self.latest_analysis,
                self.live_tab.true_label.currentText(),
                self.live_tab.notes.text(),
                self.live_tab.brightness.value()
                if self.live_tab.light_enabled.isChecked()
                else 0,
                self.live_tab.source.currentText(),
                self.live_tab.source_image_id.text(),
                self.live_tab.specimen_id.text(),
            )
            self.history_tab.refresh()
            self.footer_status.setText(f"Captura guardada: {row['archivo']}")
            self.live_tab.notes.clear()
        except Exception as exc:
            QMessageBox.critical(self, "Guardar captura", str(exc))

    def _select_local_image(self) -> None:
        path_string, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar imagen",
            "",
            "Imagenes (*.jpg *.jpeg *.png *.bmp *.webp);;Todos (*.*)",
        )
        if not path_string:
            return
        path = Path(path_string)
        self.local_tab.show_image(path)
        self.local_tab.status.setText("Analizando imagen")
        worker = LocalInferenceWorker(path)
        worker.completed.connect(self._on_local_result)
        worker.failed.connect(self._on_local_error)
        worker.finished.connect(lambda: self._release_local_worker(worker))
        self.local_workers.append(worker)
        worker.start()

    def _on_local_result(self, result: dict[str, Any]) -> None:
        prediction: Prediction = result["prediction"]
        self.local_tab.diagnosis.set_result(
            prediction.best_label,
            prediction.confidence,
            prediction.margin,
            prediction.inconclusive,
        )
        self.local_tab.probabilities.set_scores(prediction.scores)
        self.local_tab.status.setText(
            f"{Path(result['path']).name} | {result['elapsed_ms']:.0f} ms"
        )

    def _on_local_error(self, message: str) -> None:
        self.local_tab.status.setText(message)
        QMessageBox.critical(self, "Clasificacion local", message)

    def _release_local_worker(self, worker: LocalInferenceWorker) -> None:
        if worker in self.local_workers:
            self.local_workers.remove(worker)
        worker.deleteLater()

    def closeEvent(self, event: Any) -> None:
        self._stop_workers()
        for worker in self.local_workers:
            worker.wait(3000)
        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

