from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config.json"
CAPTURE_ROOT = PROJECT_ROOT / "data" / "captures"

DEFAULT_CONFIG: dict[str, Any] = {
    "connection": {
        "host": "192.168.4.1",
        "control_port": 80,
        "stream_port": 81,
    },
    "camera": {
        "preview_fps": 8,
        "jpeg_quality": 75,
        "light_enabled": True,
        "light_brightness": 45,
        "roi": {
            "enabled": True,
            "x": 40,
            "y": 55,
            "width": 160,
            "height": 160,
        },
        "display_mode": "roi",
    },
    "registration": {
        "operator": "",
        "session_id": "",
        "environment_id": "",
        "source": "hoja_real",
    },
}


def _merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)
        return deepcopy(DEFAULT_CONFIG)
    try:
        stored = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return deepcopy(DEFAULT_CONFIG)
    return _merge(DEFAULT_CONFIG, stored)


def save_config(config: dict[str, Any]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
