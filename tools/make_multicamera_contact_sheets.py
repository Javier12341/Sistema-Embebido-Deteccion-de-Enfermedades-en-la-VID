from __future__ import annotations

import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


SOURCE = Path(r"C:\VID_AI\data\incoming\iphone\incoming")
ESP_SOURCE = Path(
    r"C:\VID_AI\data\incoming\esp32_eye\work"
    r"\ESP32_EQ02_S_20260728\captures"
)
OUTPUT = Path(__file__).resolve().parent / "contact_sheets"
CLASSES = ("bacteriana", "mildiu", "oidio", "saludables", "no_hoja")
COLS = 6
THUMB = 180
LABEL_HEIGHT = 44
MARGIN = 12


def contact_sheet(label: str) -> Path:
    files = sorted((SOURCE / label).glob("*.jpg"))
    rows = (len(files) + COLS - 1) // COLS
    width = MARGIN + COLS * (THUMB + MARGIN)
    height = MARGIN + rows * (THUMB + LABEL_HEIGHT + MARGIN)
    sheet = Image.new("RGB", (width, height), "#f3f6f2")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for index, path in enumerate(files):
        row, col = divmod(index, COLS)
        x = MARGIN + col * (THUMB + MARGIN)
        y = MARGIN + row * (THUMB + LABEL_HEIGHT + MARGIN)
        with Image.open(path) as image:
            tile = ImageOps.fit(image.convert("RGB"), (THUMB, THUMB))
        sheet.paste(tile, (x, y))
        timestamp = path.stem.removeprefix("photo_2026-07-29_")
        draw.text(
            (x, y + THUMB + 4),
            f"{index + 1:03d}  {timestamp[:8]}",
            fill="#17251e",
            font=font,
        )
        draw.text(
            (x, y + THUMB + 20),
            path.name[-24:],
            fill="#66746c",
            font=font,
        )

    output = OUTPUT / f"iphone_{label}.jpg"
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, quality=92)
    return output


def esp_contact_sheet(label: str) -> Path:
    with (ESP_SOURCE / "captures.csv").open(
        "r", encoding="utf-8-sig", newline=""
    ) as handle:
        rows = [
            row
            for row in csv.DictReader(handle)
            if row["etiqueta_real"] == label
        ]
    rows.sort(key=lambda row: row["fecha"])
    sheet_rows = (len(rows) + COLS - 1) // COLS
    width = MARGIN + COLS * (THUMB + MARGIN)
    height = MARGIN + sheet_rows * (THUMB + LABEL_HEIGHT + MARGIN)
    sheet = Image.new("RGB", (width, height), "#f3f6f2")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for index, row in enumerate(rows):
        path = ESP_SOURCE / row["archivo_roi"]
        sheet_row, col = divmod(index, COLS)
        x = MARGIN + col * (THUMB + MARGIN)
        y = MARGIN + sheet_row * (THUMB + LABEL_HEIGHT + MARGIN)
        with Image.open(path) as image:
            tile = ImageOps.fit(image.convert("RGB"), (THUMB, THUMB))
        sheet.paste(tile, (x, y))
        draw.text(
            (x, y + THUMB + 4),
            f"{index + 1:03d} {row['specimen_id']}",
            fill="#17251e",
            font=font,
        )
        draw.text(
            (x, y + THUMB + 20),
            f"{row['cara_hoja']} {row['orientacion']} {row['fecha'][11:19]}",
            fill="#66746c",
            font=font,
        )

    output = OUTPUT / f"esp32_{label}.jpg"
    sheet.save(output, quality=92)
    return output


if __name__ == "__main__":
    for class_name in CLASSES:
        print(contact_sheet(class_name))
        print(esp_contact_sheet(class_name))
