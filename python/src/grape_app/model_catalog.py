from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
REGISTRY_PATH = PROJECT_ROOT / "models" / "registry.json"


@dataclass(frozen=True)
class ModelEntry:
    project_root: Path
    model_id: str
    display_name: str
    backend: str
    relative_path: str
    labels: tuple[str, ...]
    input_shape: tuple[int, int, int]
    target: str
    domain: str
    preprocessing: str
    status: str
    sha256: str
    architecture: str
    version: str
    metrics: dict[str, Any]

    @property
    def path(self) -> Path:
        return self.project_root / self.relative_path

    @property
    def available(self) -> bool:
        return self.status == "published" and self.path.is_file()

    @property
    def experimental(self) -> bool:
        return self.status == "experimental"

    @property
    def loadable(self) -> bool:
        return (
            self.status in {"published", "experimental"}
            and self.path.is_file()
            and bool(self.sha256)
        )

    def verify_hash(self) -> bool:
        if not self.loadable:
            return False
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest().upper()
        return digest == self.sha256.upper()


class ModelCatalog:
    def __init__(self, registry_path: Path = REGISTRY_PATH):
        self.registry_path = Path(registry_path)
        self.project_root = self.registry_path.parent.parent
        self.entries = self._load()

    def _load(self) -> list[ModelEntry]:
        if not self.registry_path.is_file():
            raise FileNotFoundError(
                f"No existe el catalogo de modelos: {self.registry_path}"
            )
        payload = json.loads(self.registry_path.read_text(encoding="utf-8"))
        entries: list[ModelEntry] = []
        for item in payload.get("models", []):
            entries.append(
                ModelEntry(
                    project_root=self.project_root,
                    model_id=str(item["model_id"]),
                    display_name=str(item["display_name"]),
                    backend=str(item["backend"]),
                    relative_path=str(item["path"]),
                    labels=tuple(item["labels"]),
                    input_shape=tuple(int(value) for value in item["input_shape"]),
                    target=str(item["target"]),
                    domain=str(item["domain"]),
                    preprocessing=str(item.get("preprocessing", "embedded_0_255")),
                    status=str(item.get("status", "candidate")),
                    sha256=str(item.get("sha256", "")),
                    architecture=str(item.get("architecture", "")),
                    version=str(item.get("version", "")),
                    metrics=dict(item.get("metrics", {})),
                )
            )
        if not entries:
            raise ValueError("El catalogo no contiene modelos.")
        return entries

    def published(self) -> list[ModelEntry]:
        return [entry for entry in self.entries if entry.available]

    def get(self, model_id: str) -> ModelEntry:
        for entry in self.entries:
            if entry.model_id == model_id:
                return entry
        raise KeyError(f"Modelo no registrado: {model_id}")
