from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    root = args.root.resolve()
    registry_path = root / "models" / "registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    failures: list[str] = []
    checked = []
    identifiers = set()
    for model in registry["models"]:
        model_id = model["model_id"]
        if model_id in identifiers:
            failures.append(f"model_id duplicado: {model_id}")
        identifiers.add(model_id)
        path = root / model["path"]
        record = {
            "model_id": model_id,
            "status": model["status"],
            "path": str(path),
            "exists": path.is_file(),
        }
        if model["status"] in {"published", "experimental"}:
            if not path.is_file():
                failures.append(
                    f"Modelo {model['status']} inexistente: {path}"
                )
            else:
                actual = sha256_file(path)
                record["sha256"] = actual
                if actual != model["sha256"].upper():
                    failures.append(f"SHA-256 incorrecto para {model_id}")
        checked.append(record)
    result = {"ok": not failures, "failures": failures, "models": checked}
    print(json.dumps(result, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
