#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

#include "esp_err.h"
#include "model_profile.h"

static constexpr uint32_t GRAPE_CAMERA_WIDTH = 240;
static constexpr uint32_t GRAPE_CAMERA_HEIGHT = 240;
static constexpr size_t GRAPE_RGB565_FRAME_BYTES =
    GRAPE_CAMERA_WIDTH * GRAPE_CAMERA_HEIGHT * sizeof(uint16_t);
static constexpr size_t GRAPE_PREVIEW_JPEG_CAPACITY = 96 * 1024;
static constexpr size_t GRAPE_MODEL_INPUT_BYTES =
    GRAPE_MODEL_INPUT_WIDTH * GRAPE_MODEL_INPUT_HEIGHT * GRAPE_MODEL_INPUT_CHANNELS;
static constexpr uint16_t GRAPE_DEFAULT_ROI_X = 32;
static constexpr uint16_t GRAPE_DEFAULT_ROI_Y = 40;
static constexpr uint16_t GRAPE_DEFAULT_ROI_WIDTH = 176;
static constexpr uint16_t GRAPE_DEFAULT_ROI_HEIGHT = 176;

struct GrapeRoi {
    bool enabled = true;
    uint16_t x = GRAPE_DEFAULT_ROI_X;
    uint16_t y = GRAPE_DEFAULT_ROI_Y;
    uint16_t width = GRAPE_DEFAULT_ROI_WIDTH;
    uint16_t height = GRAPE_DEFAULT_ROI_HEIGHT;
};

struct GrapePredictionSnapshot {
    bool valid = false;
    bool running = false;
    uint32_t request_id = 0;
    uint32_t frame_id = 0;
    int best_index = -1;
    std::array<int8_t, GRAPE_CLASS_COUNT> raw_scores{};
    std::array<float, GRAPE_CLASS_COUNT> scores{};
    float confidence = 0.0f;
    float margin = 0.0f;
    uint32_t latency_ms = 0;
    uint64_t completed_at_ms = 0;
    uint32_t frame_fnv1a = 0;
    uint32_t input_fnv1a = 0;
    GrapeRoi roi{};
};

struct GrapeRuntimeSettings {
    bool auto_inference = true;
    uint32_t inference_interval_ms = 4000;
    uint32_t preview_fps = 8;
    uint8_t jpeg_quality = 65;
    bool light_enabled = true;
    uint8_t light_brightness = 45;
    GrapeRoi roi{};
};

const char *grape_label_at(size_t index);
uint32_t grape_latest_frame_id();
uint32_t grape_model_size_bytes();
uint32_t grape_tensor_arena_used_bytes();

esp_err_t grape_request_inference(uint32_t *request_id);
GrapePredictionSnapshot grape_get_prediction();
GrapeRuntimeSettings grape_get_settings();
esp_err_t grape_update_settings(const GrapeRuntimeSettings &settings);
esp_err_t grape_set_light(bool enabled, uint8_t brightness);

size_t grape_copy_preview_jpeg(
    uint8_t *destination,
    size_t capacity,
    uint32_t *frame_id,
    uint32_t *jpeg_sequence);

size_t grape_copy_inference_frame(
    uint8_t *destination,
    size_t capacity,
    uint32_t requested_frame_id,
    uint32_t *actual_frame_id);

size_t grape_copy_inference_roi(
    uint8_t *destination,
    size_t capacity,
    uint32_t requested_frame_id,
    uint32_t *actual_frame_id,
    uint16_t *width,
    uint16_t *height);

int grape_camera_file_descriptor();

size_t grape_copy_inference_input(
    int8_t *destination,
    size_t capacity,
    uint32_t requested_frame_id,
    uint32_t *actual_frame_id,
    uint32_t *input_fnv1a);
