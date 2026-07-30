"""Convert a TFLite file into the C++ array consumed by both ESP-IDF apps."""

from __future__ import annotations

import argparse
from pathlib import Path


def format_bytes(data: bytes, width: int = 12) -> str:
    rows = []
    for start in range(0, len(data), width):
        chunk = data[start : start + width]
        rows.append("    " + ", ".join(f"0x{value:02x}" for value in chunk) + ",")
    return "\n".join(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    data = args.model.read_bytes()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        '#include "grape_leaf_model_data.h"\n\n'
        "alignas(16) const unsigned char g_grape_leaf_model_data[] = {\n"
        f"{format_bytes(data)}\n"
        "};\n\n"
        "const unsigned int g_grape_leaf_model_data_len = "
        f"{len(data)};\n",
        encoding="ascii",
        newline="\n",
    )


if __name__ == "__main__":
    main()
