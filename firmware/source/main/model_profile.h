#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

inline constexpr char GRAPE_MODEL_ID[] = "legacy_v1";
inline constexpr char GRAPE_MODEL_SHA256[] =
    "A442E16BAFCE5F98EB3909DC82455508E5821474B92633D75501591B0B6BD77C";
inline constexpr uint32_t GRAPE_MODEL_INPUT_WIDTH = 160;
inline constexpr uint32_t GRAPE_MODEL_INPUT_HEIGHT = 160;
inline constexpr uint32_t GRAPE_MODEL_INPUT_CHANNELS = 3;
inline constexpr size_t GRAPE_CLASS_COUNT = 4;
inline constexpr size_t GRAPE_TENSOR_ARENA_BYTES = 1536 * 1024;
inline constexpr std::array<const char *, GRAPE_CLASS_COUNT> GRAPE_MODEL_LABELS = {
    "bacteriana",
    "mildiu",
    "oidio",
    "saludables",
};
