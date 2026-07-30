from __future__ import annotations

import csv
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BASE_TEST_DIR = PROJECT_ROOT / "data" / "splits" / "test"
OUTPUT_DIR = PROJECT_ROOT / "data" / "print_tests"

LABELS = ["bacteriana", "mildiu", "oidio", "saludables"]
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
RANDOM_SEED = 42
SAMPLES_PER_CLASS = 15

# A4 vertical a 300 DPI.
PAGE_W = 2480
PAGE_H = 3508
MARGIN = 20
GAP = 20
LABEL_H = 70

CELL_W = (PAGE_W - 2 * MARGIN - GAP) // 2
CELL_H = (PAGE_H - 2 * MARGIN - GAP) // 2
IMAGE_W = CELL_W
IMAGE_H = CELL_H - LABEL_H


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


FONT_TITLE = load_font(58, bold=True)
FONT_SUBTITLE = load_font(32)
FONT_CARD = load_font(38, bold=True)
FONT_SMALL = load_font(28)


def list_images(label: str) -> list[Path]:
    folder = BASE_TEST_DIR / label
    return sorted(
        path for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def crop_leaf_region(image: Image.Image) -> Image.Image:
    """Recorta fondo claro/gris para que la hoja ocupe mas area al imprimir."""
    arr = np.asarray(image, dtype=np.int16)
    r = arr[:, :, 0]
    g = arr[:, :, 1]
    b = arr[:, :, 2]

    max_channel = arr.max(axis=2)
    min_channel = arr.min(axis=2)
    mean_channel = (r + g + b) // 3

    greenish = (g > r + 12) & (g > b + 12) & (g > 45)
    saturated = ((max_channel - min_channel) > 35) & (mean_channel < 235)
    textured_dark = (mean_channel < 210) & ((max_channel - min_channel) > 20)
    mask = greenish | saturated | textured_dark

    ys, xs = np.nonzero(mask)
    min_pixels = image.width * image.height * 0.01
    if xs.size < min_pixels:
        return image

    x0 = int(xs.min())
    x1 = int(xs.max()) + 1
    y0 = int(ys.min())
    y1 = int(ys.max()) + 1

    crop_w = x1 - x0
    crop_h = y1 - y0
    if crop_w * crop_h > image.width * image.height * 0.95:
        return image

    padding = int(max(crop_w, crop_h) * 0.12)
    x0 = max(0, x0 - padding)
    y0 = max(0, y0 - padding)
    x1 = min(image.width, x1 + padding)
    y1 = min(image.height, y1 + padding)
    return image.crop((x0, y0, x1, y1))


def fit_image_to_box(path: Path, width: int, height: int) -> Image.Image:
    """Llena todo el recuadro disponible, recortando al centro si hace falta."""
    image = Image.open(path)
    image = ImageOps.exif_transpose(image).convert("RGB")
    image = crop_leaf_region(image)
    return ImageOps.fit(
        image,
        (width, height),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    )


def draw_centered_text(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], text: str,
                       font: ImageFont.ImageFont, fill: str = "black") -> None:
    left, top, right, bottom = box
    text_box = draw.multiline_textbbox((0, 0), text, font=font, spacing=8, align="center")
    text_w = text_box[2] - text_box[0]
    text_h = text_box[3] - text_box[1]
    x = left + (right - left - text_w) // 2
    y = top + (bottom - top - text_h) // 2
    draw.multiline_text((x, y), text, font=font, fill=fill, spacing=8, align="center")


def draw_sample_cell(page: Image.Image, record: dict, x: int, y: int, show_label: bool) -> None:
    draw = ImageDraw.Draw(page)

    image_x = x
    image_y = y
    image = fit_image_to_box(Path(record["path"]), IMAGE_W, IMAGE_H)
    page.paste(image, (image_x, image_y))
    draw.rectangle(
        (image_x, image_y, image_x + IMAGE_W, image_y + IMAGE_H),
        outline="#111111",
        width=4,
    )

    if show_label:
        label_text = f'{record["id"]} | {record["label"]}'
    else:
        label_text = record["id"]

    text_top = image_y + IMAGE_H + 4
    draw_centered_text(
        draw,
        (x, text_top, x + CELL_W, y + CELL_H),
        label_text,
        FONT_CARD,
    )


def make_grid_page(records: list[dict], page_number: int, show_label: bool) -> Image.Image:
    page = Image.new("RGB", (PAGE_W, PAGE_H), "white")
    draw = ImageDraw.Draw(page)

    positions = [
        (MARGIN, MARGIN),
        (MARGIN + CELL_W + GAP, MARGIN),
        (MARGIN, MARGIN + CELL_H + GAP),
        (MARGIN + CELL_W + GAP, MARGIN + CELL_H + GAP),
    ]

    for record, (x, y) in zip(records, positions):
        draw_sample_cell(page, record, x, y, show_label=show_label)

    return page


def build_records() -> list[dict]:
    rng = random.Random(RANDOM_SEED)
    selected_by_label: dict[str, list[Path]] = {}

    for label in LABELS:
        images = list_images(label)
        if len(images) < SAMPLES_PER_CLASS:
            raise RuntimeError(f"La clase {label} solo tiene {len(images)} imagenes.")
        selected_by_label[label] = sorted(rng.sample(images, SAMPLES_PER_CLASS))

    records: list[dict] = []
    id_counter = 1
    for sample_idx in range(SAMPLES_PER_CLASS):
        page_records = []
        for label in LABELS:
            path = selected_by_label[label][sample_idx]
            page_records.append(
                {
                    "label": label,
                    "path": str(path),
                    "source_split": "test",
                }
            )

        rng.shuffle(page_records)
        for position, record in enumerate(page_records, start=1):
            record["id"] = f"VID-{id_counter:03d}"
            record["page"] = sample_idx + 1
            record["position"] = position
            records.append(record)
            id_counter += 1

    return records


def save_pdf(path: Path, records: list[dict], show_label: bool) -> None:
    pages = []
    for page_number in range(1, SAMPLES_PER_CLASS + 1):
        page_records = [record for record in records if record["page"] == page_number]
        page_records = sorted(page_records, key=lambda item: item["position"])
        pages.append(make_grid_page(page_records, page_number, show_label=show_label))

    pages[0].save(path, save_all=True, append_images=pages[1:], resolution=300.0)


def save_preview(path: Path, records: list[dict], show_label: bool) -> None:
    first_page_records = [record for record in records if record["page"] == 1]
    first_page_records = sorted(first_page_records, key=lambda item: item["position"])
    make_grid_page(first_page_records, 1, show_label=show_label).save(path)


def save_csv(path: Path, records: list[dict]) -> None:
    fieldnames = ["id", "label", "page", "position", "source_split", "path"]
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def save_register_csv(path: Path, records: list[dict]) -> None:
    fieldnames = [
        "id",
        "label_real",
        "pagina",
        "posicion",
        "prediccion_esp32",
        "confianza_esp32",
        "acierto",
        "observaciones",
    ]
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(
                {
                    "id": record["id"],
                    "label_real": record["label"],
                    "pagina": record["page"],
                    "posicion": record["position"],
                    "prediccion_esp32": "",
                    "confianza_esp32": "",
                    "acierto": "",
                    "observaciones": "",
                }
            )


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    records = build_records()

    save_pdf(OUTPUT_DIR / "with_labels.pdf", records, show_label=True)
    save_pdf(OUTPUT_DIR / "without_labels.pdf", records, show_label=False)
    save_preview(OUTPUT_DIR / "preview_with_labels.png", records, show_label=True)
    save_preview(OUTPUT_DIR / "preview_without_labels.png", records, show_label=False)
    save_csv(OUTPUT_DIR / "sample_key.csv", records)
    save_register_csv(OUTPUT_DIR / "test_log.csv", records)

    page_count = (len(records) + 3) // 4
    readme = OUTPUT_DIR / "README.md"
    readme.write_text(
        "# Pruebas impresas para ESP32-S3-EYE\n\n"
        f"Paquete generado: {len(records)} muestras balanceadas, {SAMPLES_PER_CLASS} por clase, "
        f"distribuidas en {page_count} paginas A4, con 4 imagenes grandes por pagina. "
        "Cada imagen llena casi todo su recuadro.\n\n"
        "Archivos generados:\n\n"
        "- `with_labels.pdf`: version con ID y clase visible.\n"
        "- `without_labels.pdf`: version con solo ID para prueba ciega.\n"
        "- `preview_with_labels.png`: vista previa con etiquetas.\n"
        "- `preview_without_labels.png`: vista previa sin etiquetas.\n"
        "- `sample_key.csv`: relacion ID, clase real, pagina y posicion.\n"
        "- `test_log.csv`: tabla para anotar prediccion y confianza de la placa.\n\n"
        "Recomendacion de uso:\n\n"
        "1. Imprimir a color, sin modo ahorro de tinta si es posible.\n"
        "2. Imprimir en A4 normal, a tamano real o ajustado a pagina.\n"
        "3. Usar buena iluminacion uniforme y evitar reflejos sobre el papel.\n"
        "4. Acercar la camara hasta que una sola imagen de hoja ocupe casi toda la pantalla del ESP32-S3-EYE.\n"
        "5. Evitar que entren las otras imagenes o el texto inferior al encuadre de la camara.\n"
        "6. Registrar el resultado mostrado por la ESP32-S3-EYE en `test_log.csv`.\n",
        encoding="utf-8",
    )

    print(f"PDFs generados en: {OUTPUT_DIR}")
    print(f"Total de muestras: {len(records)}")
    print(f"Total de paginas: {page_count}")


if __name__ == "__main__":
    main()
