# Binarios validados

Compilados desde `firmware/source` el 19 de julio de 2026 con ESP-IDF 6.0.2.

| Archivo | Bytes | SHA-256 |
|---|---:|---|
| `bootloader.bin` | 22,496 | `74de60819e631ade35ddf31deb824d7b8bcb89017a8ea4c95c1e5f024e8a7661` |
| `partition-table.bin` | 3,072 | `fabcbebf733457e9706b46544b2a1cb9672a8e1ce626f5dc7d7e6fb4738d5b0e` |
| `esp32_s3_eye_grape_ai.bin` | 4,148,544 | `40647978798a4bfb1fbfbef0c33e7d2d73ee8a237b79b362e47683cdedf3e41f` |

Offsets de flasheo:

```text
0x0     bootloader.bin
0x8000  partition-table.bin
0x10000 esp32_s3_eye_grape_ai.bin
```

El binario principal ocupa `0x3f4d40` bytes y deja aproximadamente 34% libre
en la partición de aplicación de 6 MB.

