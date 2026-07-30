from __future__ import annotations

import argparse
import json
import random
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = PROJECT_ROOT / "results" / "dataset"
DEFAULT_MANIFEST = REPORTS_DIR / "manifest_clean_dataset.csv"
DEFAULT_OUTPUT_MANIFEST = REPORTS_DIR / "manifest_grouped_splits.csv"
DEFAULT_SPLIT_DIR = PROJECT_ROOT / "data" / "grouped_splits"
SPLITS = ("train", "val", "test")
RATIOS = {"train": 0.70, "val": 0.15, "test": 0.15}


def resolve_project_path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


class UnionFind:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))
        self.rank = [0] * size

    def find(self, item: int) -> int:
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, first: int, second: int) -> None:
        root_a = self.find(first)
        root_b = self.find(second)
        if root_a == root_b:
            return
        if self.rank[root_a] < self.rank[root_b]:
            root_a, root_b = root_b, root_a
        self.parent[root_b] = root_a
        if self.rank[root_a] == self.rank[root_b]:
            self.rank[root_a] += 1


def difference_hash(path: Path, size: int = 8) -> int:
    with Image.open(path) as image:
        gray = image.convert("L").resize(
            (size + 1, size), Image.Resampling.LANCZOS
        )
    pixels = np.asarray(gray)
    bits = pixels[:, :-1] > pixels[:, 1:]
    value = 0
    for bit in bits.reshape(-1):
        value = (value << 1) | int(bit)
    return value


def group_near_duplicates(manifest: pd.DataFrame, threshold: int) -> pd.DataFrame:
    result = manifest.copy().reset_index(drop=True)
    result["visual_hash"] = [
        f"{difference_hash(resolve_project_path(path)):016x}"
        for path in result["clean_path"]
    ]
    result["group_id"] = ""

    group_number = 0
    for label in sorted(result["label"].unique()):
        indexes = result.index[result["label"] == label].tolist()
        hashes = [int(result.at[index, "visual_hash"], 16) for index in indexes]
        union_find = UnionFind(len(indexes))

        for first in range(len(indexes)):
            for second in range(first + 1, len(indexes)):
                if (hashes[first] ^ hashes[second]).bit_count() <= threshold:
                    union_find.union(first, second)

        roots: dict[int, list[int]] = defaultdict(list)
        for local_index, dataframe_index in enumerate(indexes):
            roots[union_find.find(local_index)].append(dataframe_index)

        for members in roots.values():
            group_number += 1
            group_id = f"{label}_g{group_number:05d}"
            result.loc[members, "group_id"] = group_id

    return result


def choose_split(
    group_size: int,
    current: dict[str, int],
    targets: dict[str, float],
    rng: random.Random,
) -> str:
    candidates = list(SPLITS)
    rng.shuffle(candidates)

    def score(split: str) -> float:
        simulated = dict(current)
        simulated[split] += group_size
        return sum(
            ((simulated[name] - targets[name]) / max(targets[name], 1.0)) ** 2
            for name in SPLITS
        )

    return min(candidates, key=score)


def assign_grouped_splits(manifest: pd.DataFrame, seed: int) -> pd.DataFrame:
    result = manifest.copy()
    result["original_split"] = result["split"]
    result["split"] = ""
    rng = random.Random(seed)

    for label in sorted(result["label"].unique()):
        class_rows = result[result["label"] == label]
        groups = [
            (group_id, len(rows))
            for group_id, rows in class_rows.groupby("group_id")
        ]
        rng.shuffle(groups)
        groups.sort(key=lambda item: item[1], reverse=True)

        total = len(class_rows)
        targets = {split: total * ratio for split, ratio in RATIOS.items()}
        current = {split: 0 for split in SPLITS}

        # Seed every split with a complete visual group when possible.
        for split, (group_id, size) in zip(SPLITS, groups[: len(SPLITS)]):
            result.loc[result["group_id"] == group_id, "split"] = split
            current[split] += size

        for group_id, size in groups[len(SPLITS) :]:
            split = choose_split(size, current, targets, rng)
            result.loc[result["group_id"] == group_id, "split"] = split
            current[split] += size

    return result


def materialize_splits(
    manifest: pd.DataFrame,
    output_dir: Path,
    replace: bool = False,
) -> None:
    resolved = output_dir.resolve()
    project_data = (PROJECT_ROOT / "data").resolve()
    if project_data not in resolved.parents:
        raise ValueError(f"El destino debe estar dentro de {project_data}")

    if output_dir.exists():
        if not replace:
            raise FileExistsError(
                f"El destino ya existe: {output_dir}. Use --replace solo si "
                "desea reconstruir esta particion experimental."
            )
        shutil.rmtree(output_dir)

    for row in manifest.itertuples(index=False):
        source = resolve_project_path(row.clean_path)
        if not source.exists():
            raise FileNotFoundError(f"No existe la imagen del manifiesto: {source}")
        target = output_dir / row.split / row.label / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def validate_no_group_leakage(manifest: pd.DataFrame) -> None:
    leakage = manifest.groupby("group_id")["split"].nunique()
    offending = leakage[leakage > 1]
    if not offending.empty:
        raise RuntimeError(
            f"Se detectaron {len(offending)} grupos presentes en varios splits."
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Agrupa imagenes visualmente cercanas y crea splits sin fuga entre "
            "entrenamiento, validacion y prueba."
        )
    )
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output-manifest", type=Path, default=DEFAULT_OUTPUT_MANIFEST)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_SPLIT_DIR)
    parser.add_argument("--threshold", type=int, default=2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--materialize",
        action="store_true",
        help="Copia las imagenes a data/grouped_splits.",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Reemplaza exclusivamente el directorio experimental de salida.",
    )
    args = parser.parse_args()

    manifest = pd.read_csv(args.manifest)
    required = {"split", "label", "clean_path"}
    missing = required - set(manifest.columns)
    if missing:
        raise ValueError(f"Faltan columnas en el manifiesto: {sorted(missing)}")

    grouped = group_near_duplicates(manifest, args.threshold)
    grouped = assign_grouped_splits(grouped, args.seed)
    validate_no_group_leakage(grouped)

    args.output_manifest.parent.mkdir(parents=True, exist_ok=True)
    grouped.to_csv(args.output_manifest, index=False, encoding="utf-8-sig")
    if args.materialize:
        materialize_splits(grouped, args.output_dir, args.replace)

    counts = {
        split: {
            label: int(count)
            for label, count in grouped[grouped["split"] == split]["label"]
            .value_counts()
            .sort_index()
            .items()
        }
        for split in SPLITS
    }
    group_sizes = grouped.groupby("group_id").size()
    summary = {
        "method": "difference hash 64-bit + union-find",
        "hamming_threshold": args.threshold,
        "seed": args.seed,
        "images": int(len(grouped)),
        "visual_groups": int(grouped["group_id"].nunique()),
        "groups_with_multiple_images": int((group_sizes > 1).sum()),
        "largest_group": int(group_sizes.max()),
        "split_counts": counts,
        "group_leakage": 0,
        "materialized": bool(args.materialize),
        "output_dir": str(args.output_dir) if args.materialize else None,
    }
    summary_path = args.output_manifest.with_suffix(".summary.json")
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

