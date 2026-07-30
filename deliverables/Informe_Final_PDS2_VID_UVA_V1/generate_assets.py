from __future__ import annotations

import json
import shutil
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle
from PIL import Image, ImageOps


ROOT = Path(r"C:\VID_AI")
HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
IMG = HERE / "images"
FIG.mkdir(parents=True, exist_ok=True)
IMG.mkdir(parents=True, exist_ok=True)

COLORS = {
    "bacteriana": "#C9563C",
    "mildiu": "#768B3E",
    "oidio": "#C28A24",
    "saludables": "#23845E",
    "no_hoja": "#68746D",
    "legacy": "#355C7D",
    "esp32_s3_eye": "#23845E",
    "iphone_13": "#C28A24",
}
LABELS = ["bacteriana", "mildiu", "oidio", "saludables", "no_hoja"]
DISPLAY = {
    "bacteriana": "Bacteriana",
    "mildiu": "Mildiu",
    "oidio": "Oidio",
    "saludables": "Saludables",
    "no_hoja": "No hoja",
}


def save_figure(fig: plt.Figure, name: str) -> None:
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{name}.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.labelsize": 10,
        "axes.edgecolor": "#D7E1DA",
        "axes.grid": True,
        "grid.color": "#E7ECE8",
        "grid.linewidth": 0.7,
        "axes.axisbelow": True,
    }
)

manifest_path = (
    ROOT / "data" / "multicamera_v1" / "manifests" / "master_manifest_v1.csv"
)
manifest = pd.read_csv(manifest_path)
cv_manifest = manifest[manifest["evaluation_role"] == "cross_validation"].copy()

# 1. Unified database composition by class and acquisition source.
source_names = {
    "dataset_original": "Fuente publica",
    "esp32_s3_eye": "ESP32-S3-EYE",
    "iphone_13": "iPhone 13",
}
pivot = (
    manifest.pivot_table(
        index="label", columns="source_device", values="sample_id", aggfunc="count", fill_value=0
    )
    .reindex(LABELS)
    .fillna(0)
)
fig, ax = plt.subplots(figsize=(8.8, 4.7))
bottom = np.zeros(len(LABELS))
source_palette = ["#355C7D", "#23845E", "#C28A24"]
for source, color in zip(["dataset_original", "esp32_s3_eye", "iphone_13"], source_palette):
    vals = pivot[source].to_numpy() if source in pivot else np.zeros(len(LABELS))
    bars = ax.bar(
        [DISPLAY[x] for x in LABELS],
        vals,
        bottom=bottom,
        label=source_names[source],
        color=color,
        width=0.68,
    )
    for bar, val, base in zip(bars, vals, bottom):
        if val >= 20:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                base + val / 2,
                f"{int(val)}",
                ha="center",
                va="center",
                color="white",
                fontsize=8,
                fontweight="bold",
            )
    bottom += vals
ax.set_ylabel("Numero de imagenes")
ax.set_title("Composicion de la base de datos unificada")
ax.legend(frameon=False, ncol=3, loc="upper right")
ax.spines[["top", "right"]].set_visible(False)
save_figure(fig, "dataset_composition")

# 2. Domain totals and independent group count.
totals = manifest.groupby("source_device").size().reindex(
    ["dataset_original", "esp32_s3_eye", "iphone_13"]
)
fig, ax = plt.subplots(figsize=(7.6, 4.2))
bars = ax.bar(
    ["Fuente publica", "ESP32-S3-EYE", "iPhone 13"],
    totals.values,
    color=source_palette,
    width=0.62,
)
for bar, val in zip(bars, totals.values):
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        val + 35,
        f"{int(val):,}".replace(",", " "),
        ha="center",
        fontweight="bold",
    )
ax.set_ylim(0, max(totals.values) * 1.13)
ax.set_ylabel("Imagenes")
ax.set_title("Distribucion por dispositivo o procedencia")
ax.spines[["top", "right"]].set_visible(False)
save_figure(fig, "dataset_domains")

# 3. Performance comparison.
s3_cv = json.loads(
    (
        ROOT
        / "results"
        / "training_multicamera_v1"
        / "s3"
        / "mnv2_160_a075"
        / "cross_validation_summary.json"
    ).read_text(encoding="utf-8")
)
eye_cv = json.loads(
    (
        ROOT
        / "results"
        / "training_multicamera_v1"
        / "eye"
        / "mnv2_128_a035"
        / "cross_validation_summary.json"
    ).read_text(encoding="utf-8")
)
laptop_run = json.loads(
    (
        ROOT
        / "results"
        / "training_multicamera_v1"
        / "laptop"
        / "efficientnetv2b0_224"
        / "fold_0"
        / "run.json"
    ).read_text(encoding="utf-8")
)
domains = ["combined", "legacy", "esp32_s3_eye", "iphone_13"]
domain_display = ["Global", "Publica", "S3-EYE", "iPhone"]
series = {
    "MobileNetV2 128 int8": [eye_cv["int8_domains"][d]["macro_f1_mean"] for d in domains],
    "MobileNetV2 160 int8": [s3_cv["int8_domains"][d]["macro_f1_mean"] for d in domains],
    "EfficientNetV2-B0": [laptop_run["evaluation"][d]["macro_f1"] for d in domains],
}
fig, ax = plt.subplots(figsize=(9.2, 4.8))
x = np.arange(len(domains))
width = 0.24
for i, (name, values) in enumerate(series.items()):
    bars = ax.bar(
        x + (i - 1) * width,
        np.array(values) * 100,
        width,
        label=name,
        color=["#768B3E", "#23845E", "#355C7D"][i],
    )
    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val * 100 + 1.0,
            f"{val * 100:.1f}",
            ha="center",
            va="bottom",
            fontsize=7.5,
            rotation=90,
        )
ax.set_xticks(x, domain_display)
ax.set_ylabel("Macro F1 (%)")
ax.set_ylim(0, 106)
ax.set_title("Desempeno por arquitectura y dominio de adquisicion")
ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.25))
ax.spines[["top", "right"]].set_visible(False)
save_figure(fig, "model_performance")

# 4. Recall per class for the selected embedded and laptop versions.
embedded_recall = s3_cv["int8_domains"]["combined"]["recall_per_class_mean"]
laptop_recall = laptop_run["evaluation"]["combined"]["recall_per_class"]
fig, ax = plt.subplots(figsize=(8.8, 4.5))
x = np.arange(len(LABELS))
bars_a = ax.bar(
    x - 0.18,
    [embedded_recall[k] * 100 for k in LABELS],
    0.36,
    label="MobileNetV2 160 int8",
    color="#23845E",
)
bars_b = ax.bar(
    x + 0.18,
    [laptop_recall[k] * 100 for k in LABELS],
    0.36,
    label="EfficientNetV2-B0",
    color="#355C7D",
)
for bars in (bars_a, bars_b):
    for bar in bars:
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1,
            f"{bar.get_height():.0f}",
            ha="center",
            fontsize=8,
        )
ax.set_xticks(x, [DISPLAY[k] for k in LABELS])
ax.set_ylim(0, 108)
ax.set_ylabel("Recall (%)")
ax.set_title("Sensibilidad por clase en la evaluacion global")
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)
save_figure(fig, "recall_by_class")

# 5. Confusion matrices.
def plot_confusion(matrix: np.ndarray, title: str, name: str) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 5.3))
    row_sum = matrix.sum(axis=1, keepdims=True)
    normalized = np.divide(matrix, row_sum, out=np.zeros_like(matrix, dtype=float), where=row_sum != 0)
    im = ax.imshow(normalized, cmap="YlGn", vmin=0, vmax=1)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            ax.text(
                j,
                i,
                f"{int(matrix[i, j])}\n{normalized[i, j] * 100:.0f}%",
                ha="center",
                va="center",
                color="white" if normalized[i, j] > 0.58 else "#17251E",
                fontsize=8,
            )
    ax.set_xticks(range(len(LABELS)), [DISPLAY[k] for k in LABELS], rotation=35, ha="right")
    ax.set_yticks(range(len(LABELS)), [DISPLAY[k] for k in LABELS])
    ax.set_xlabel("Clase predicha")
    ax.set_ylabel("Clase real")
    ax.set_title(title)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Proporcion por fila")
    save_figure(fig, name)


plot_confusion(
    np.asarray(laptop_run["evaluation"]["combined"]["confusion_matrix"]),
    "Matriz de confusion - EfficientNetV2-B0",
    "confusion_laptop",
)

s3_matrices = []
for fold in range(5):
    fold_data = json.loads(
        (
            ROOT
            / "results"
            / "training_multicamera_v1"
            / "s3"
            / "mnv2_160_a075"
            / f"fold_{fold}"
            / "int8_evaluation.json"
        ).read_text(encoding="utf-8")
    )
    s3_matrices.append(np.asarray(fold_data["evaluation"]["combined"]["confusion_matrix"]))
plot_confusion(
    np.sum(s3_matrices, axis=0),
    "Matriz de confusion acumulada - MobileNetV2 int8",
    "confusion_embedded",
)

# 6. Training curves for the laptop model.
head = pd.read_csv(
    ROOT
    / "results"
    / "training_multicamera_v1"
    / "laptop"
    / "efficientnetv2b0_224"
    / "fold_0"
    / "history_head.csv"
)
fine = pd.read_csv(
    ROOT
    / "results"
    / "training_multicamera_v1"
    / "laptop"
    / "efficientnetv2b0_224"
    / "fold_0"
    / "history_finetune.csv"
)
history = pd.concat([head, fine], ignore_index=True)
epochs = np.arange(1, len(history) + 1)
split_epoch = len(head)
fig, axes = plt.subplots(1, 2, figsize=(9.4, 4.0))
axes[0].plot(epochs, history["loss"], label="Entrenamiento", color="#23845E", linewidth=2)
axes[0].plot(epochs, history["val_loss"], label="Validacion", color="#C9563C", linewidth=2)
axes[0].axvline(split_epoch, color="#68746D", linestyle="--", linewidth=1)
axes[0].set_title("Funcion de perdida")
axes[0].set_xlabel("Epoca")
axes[0].set_ylabel("Entropia cruzada")
axes[1].plot(epochs, history["accuracy"] * 100, label="Entrenamiento", color="#23845E", linewidth=2)
axes[1].plot(epochs, history["val_accuracy"] * 100, label="Validacion", color="#C9563C", linewidth=2)
axes[1].axvline(split_epoch, color="#68746D", linestyle="--", linewidth=1)
axes[1].set_title("Exactitud")
axes[1].set_xlabel("Epoca")
axes[1].set_ylabel("Exactitud (%)")
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, frameon=False, loc="lower center", ncol=2)
fig.suptitle("Entrenamiento por transferencia y ajuste fino")
fig.tight_layout(rect=(0, 0.08, 1, 0.94))
save_figure(fig, "training_curves_laptop")

# 7. Model and firmware footprint.
labels_resources = [
    "Modelo legado\nint8",
    "Modelo embebido\nint8",
    "Firmware\nS3-EYE",
    "Firmware\nS3 N16R8",
    "Modelo laptop\nfloat32",
]
megabytes = np.array([2743600, 1772432, 3181392, 2738656, 43003646]) / (1024 * 1024)
fig, ax = plt.subplots(figsize=(8.7, 4.5))
bars = ax.bar(labels_resources, megabytes, color=["#68746D", "#23845E", "#768B3E", "#C28A24", "#355C7D"])
for bar, val in zip(bars, megabytes):
    ax.text(bar.get_x() + bar.get_width() / 2, val + 0.5, f"{val:.2f} MB", ha="center", fontsize=8)
ax.set_ylabel("Tamano (MiB)")
ax.set_title("Huella de almacenamiento de modelos y firmwares")
ax.set_ylim(0, max(megabytes) * 1.15)
ax.spines[["top", "right"]].set_visible(False)
save_figure(fig, "resource_footprint")

# 8. ROI schematic.
fig, ax = plt.subplots(figsize=(5.1, 5.1))
ax.add_patch(Rectangle((0, 0), 240, 240, facecolor="#EEF2EF", edgecolor="#123B2C", linewidth=2))
ax.add_patch(Rectangle((32, 40), 176, 176, facecolor="#DDEBE2", edgecolor="#23845E", linewidth=3))
ax.annotate("Fotograma RGB565: 240 x 240", (8, 229), color="#123B2C", fontsize=10, fontweight="bold")
ax.annotate("ROI configurable: 176 x 176", (43, 133), color="#123B2C", fontsize=11, fontweight="bold")
ax.annotate("Redimensionado a 160 x 160", (43, 116), color="#66746C", fontsize=9)
ax.annotate("x = 32", (32, 33), color="#23845E", fontsize=9)
ax.annotate("y = 40", (211, 48), color="#23845E", fontsize=9, rotation=90)
ax.set_xlim(-4, 244)
ax.set_ylim(244, -4)
ax.set_aspect("equal")
ax.axis("off")
save_figure(fig, "roi_schematic")

# 9. Representative image grid from each domain.
def load_thumb(path: str, size: int = 300) -> Image.Image:
    image = Image.open(path).convert("RGB")
    image = ImageOps.fit(image, (size, size), method=Image.Resampling.LANCZOS)
    return image


fig, axes = plt.subplots(5, 3, figsize=(8.7, 13.5))
sources = ["dataset_original", "esp32_s3_eye", "iphone_13"]
source_titles = ["Fuente publica", "ESP32-S3-EYE", "iPhone 13"]
for col, source in enumerate(sources):
    for row, label in enumerate(LABELS):
        ax = axes[row, col]
        subset = manifest[(manifest["source_device"] == source) & (manifest["label"] == label)]
        if source == "esp32_s3_eye":
            valid = subset[subset["quality_valid"].astype(str).str.lower().isin(["si", "yes"])]
            if not valid.empty:
                subset = valid
        if subset.empty:
            ax.set_facecolor("#F3F6F2")
            ax.text(0.5, 0.5, "No aplica", ha="center", va="center", color="#66746C")
        else:
            path = subset.iloc[len(subset) // 2]["path"]
            ax.imshow(load_thumb(path))
        ax.set_xticks([])
        ax.set_yticks([])
        if col == 0:
            ax.set_ylabel(DISPLAY[label], fontsize=10, fontweight="bold")
        if row == 0:
            ax.set_title(source_titles[col], fontsize=11, fontweight="bold")
        for spine in ax.spines.values():
            spine.set_color("#D7E1DA")
fig.suptitle("Muestras representativas de la base unificada", fontsize=14, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.975))
save_figure(fig, "sample_grid")

# 10. Interfaces and hardware photographs.
for src, dst in [
    (ROOT / "results" / "ui_redesign_1.1.0" / "qt_1420x900.png", IMG / "interface_laptop.png"),
    (ROOT / "results" / "ui_redesign_1.1.0" / "mobile_390x844.png", IMG / "interface_mobile.png"),
    (
        Path(
            r"C:\Users\meyke\AppData\Local\Temp\codex-clipboard-ee960004-e698-4655-8e3c-7b730cbfcbaf.png"
        ),
        IMG / "esp32_s3_n16r8.jpg",
    ),
]:
    if src.exists():
        shutil.copy2(src, dst)

print(f"Assets generated in {HERE}")
