from __future__ import annotations

import csv
import hashlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "MANIFEST_SHA256.csv"
EXCLUDED_PARTS = {".venv", "build", "managed_components", "__pycache__"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


files = [
    path
    for path in ROOT.rglob("*")
    if path.is_file()
    and path != OUTPUT
    and not EXCLUDED_PARTS.intersection(path.relative_to(ROOT).parts)
]

with OUTPUT.open("w", encoding="utf-8-sig", newline="") as destination:
    writer = csv.DictWriter(
        destination, fieldnames=["path", "bytes", "sha256"]
    )
    writer.writeheader()
    for path in sorted(files):
        writer.writerow(
            {
                "path": path.relative_to(ROOT).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
        )

print(f"Manifest: {OUTPUT}")
print(f"Archivos: {len(files)}")

