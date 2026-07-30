#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>

#include <fcntl.h>

#include "app_video.h"
#include "bsp/esp-bsp.h"
#include "esp_check.h"
#include "esp_err.h"
#include "esp_heap_caps.h"
#include "esp_jpeg_enc.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "grape_camera.h"
#include "grape_leaf_model_data.h"
#include "grape_runtime.h"
#include "network_api.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/schema/schema_generated.h"

namespace {

constexpr const char *TAG = "grape_ai";
constexpr int CAMERA_BUFFER_COUNT = 2;
constexpr int MODEL_INPUT_WIDTH = GRAPE_MODEL_INPUT_WIDTH;
constexpr int MODEL_INPUT_HEIGHT = GRAPE_MODEL_INPUT_HEIGHT;
constexpr int MODEL_INPUT_CHANNELS = GRAPE_MODEL_INPUT_CHANNELS;
constexpr size_t TENSOR_ARENA_SIZE = 1536 * 1024;
constexpr size_t PREVIEW_RGB888_BYTES =
    GRAPE_CAMERA_WIDTH * GRAPE_CAMERA_HEIGHT * MODEL_INPUT_CHANNELS;
constexpr uint32_t INFERENCE_TASK_STACK = 8192;
constexpr uint32_t PREVIEW_TASK_STACK = 8192;

constexpr std::array<const char *, GRAPE_CLASS_COUNT> LABELS = {
    "bacteriana",
    "mildiu",
    "oidio",
    "saludables",
};

uint8_t *latest_frame_buffer = nullptr;
uint8_t *inference_frame_buffer = nullptr;
uint8_t *preview_rgb565_work = nullptr;
uint8_t *preview_rgb888_work = nullptr;
uint8_t *preview_jpeg_buffer = nullptr;
uint8_t *preview_jpeg_work = nullptr;
int8_t *inference_input_buffer = nullptr;
uint8_t *tensor_arena = nullptr;

SemaphoreHandle_t latest_frame_mutex = nullptr;
SemaphoreHandle_t inference_frame_mutex = nullptr;
SemaphoreHandle_t preview_jpeg_mutex = nullptr;
SemaphoreHandle_t prediction_mutex = nullptr;
SemaphoreHandle_t settings_mutex = nullptr;
QueueHandle_t inference_queue = nullptr;

tflite::MicroInterpreter *interpreter = nullptr;
std::atomic<uint32_t> latest_frame_id{0};
std::atomic<uint32_t> request_counter{0};
std::atomic<uint32_t> preview_sequence{0};
uint32_t inference_frame_id = 0;
uint32_t inference_input_frame_id = 0;
uint32_t inference_input_fnv1a = 0;
GrapeRoi inference_roi_snapshot;
int camera_file_descriptor = -1;
uint32_t preview_frame_id = 0;
size_t preview_jpeg_size = 0;
uint32_t tensor_arena_used = 0;

GrapePredictionSnapshot prediction_snapshot;
GrapeRuntimeSettings runtime_settings;

uint32_t fnv1a32(const void *data, size_t size)
{
    const auto *bytes = static_cast<const uint8_t *>(data);
    uint32_t value = 0x811C9DC5U;
    for (size_t index = 0; index < size; ++index) {
        value ^= bytes[index];
        value *= 0x01000193U;
    }
    return value;
}

GrapeRoi validate_roi(const GrapeRoi &requested)
{
    GrapeRoi validated = requested;
    validated.x = std::min<uint16_t>(validated.x, GRAPE_CAMERA_WIDTH - 32);
    validated.y = std::min<uint16_t>(validated.y, GRAPE_CAMERA_HEIGHT - 32);
    validated.width = std::clamp<uint16_t>(
        validated.width,
        32,
        static_cast<uint16_t>(GRAPE_CAMERA_WIDTH - validated.x));
    validated.height = std::clamp<uint16_t>(
        validated.height,
        32,
        static_cast<uint16_t>(GRAPE_CAMERA_HEIGHT - validated.y));
    return validated;
}

GrapeRoi effective_roi(const GrapeRoi &configured)
{
    if (configured.enabled) {
        return validate_roi(configured);
    }
    GrapeRoi full_frame;
    full_frame.enabled = false;
    full_frame.x = 0;
    full_frame.y = 0;
    full_frame.width = GRAPE_CAMERA_WIDTH;
    full_frame.height = GRAPE_CAMERA_HEIGHT;
    return full_frame;
}

uint8_t expand_red_or_blue(uint16_t value)
{
    const uint8_t five_bits = static_cast<uint8_t>(value & 0x1F);
    return static_cast<uint8_t>((five_bits << 3) | (five_bits >> 2));
}

uint8_t expand_green(uint16_t value)
{
    const uint8_t six_bits = static_cast<uint8_t>(value & 0x3F);
    return static_cast<uint8_t>((six_bits << 2) | (six_bits >> 4));
}

void rgb565_pixel_to_rgb888(uint16_t pixel, uint8_t *red, uint8_t *green, uint8_t *blue)
{
    *red = expand_red_or_blue(pixel >> 11);
    *green = expand_green(pixel >> 5);
    *blue = expand_red_or_blue(pixel);
}

void fill_model_input_from_rgb565(const uint8_t *camera_buffer, const GrapeRoi &roi)
{
    TfLiteTensor *input = interpreter->input(0);
    int8_t *destination = input->data.int8;
    const auto *source = reinterpret_cast<const uint16_t *>(camera_buffer);
    const float scale = input->params.scale;
    const int zero_point = input->params.zero_point;

    for (int y = 0; y < MODEL_INPUT_HEIGHT; ++y) {
        const uint32_t source_y =
            roi.y + (static_cast<uint32_t>(y) * roi.height) / MODEL_INPUT_HEIGHT;
        for (int x = 0; x < MODEL_INPUT_WIDTH; ++x) {
            const uint32_t source_x =
                roi.x + (static_cast<uint32_t>(x) * roi.width) / MODEL_INPUT_WIDTH;
            const uint16_t pixel = source[source_y * GRAPE_CAMERA_WIDTH + source_x];

            uint8_t red = 0;
            uint8_t green = 0;
            uint8_t blue = 0;
            rgb565_pixel_to_rgb888(pixel, &red, &green, &blue);
            const uint8_t channels[] = {red, green, blue};
            for (uint8_t channel : channels) {
                const int quantized =
                    static_cast<int>(std::lround(static_cast<float>(channel) / scale)) + zero_point;
                *destination++ = static_cast<int8_t>(std::clamp(quantized, -128, 127));
            }
        }
    }
}

void convert_rgb565_to_rgb888(const uint8_t *source_bytes, uint8_t *destination)
{
    const auto *source = reinterpret_cast<const uint16_t *>(source_bytes);
    for (size_t index = 0; index < GRAPE_CAMERA_WIDTH * GRAPE_CAMERA_HEIGHT; ++index) {
        rgb565_pixel_to_rgb888(
            source[index],
            &destination[index * 3],
            &destination[index * 3 + 1],
            &destination[index * 3 + 2]);
    }
}

esp_err_t initialize_runtime_memory()
{
    latest_frame_mutex = xSemaphoreCreateMutex();
    inference_frame_mutex = xSemaphoreCreateMutex();
    preview_jpeg_mutex = xSemaphoreCreateMutex();
    prediction_mutex = xSemaphoreCreateMutex();
    settings_mutex = xSemaphoreCreateMutex();
    inference_queue = xQueueCreate(4, sizeof(uint32_t));
    if (latest_frame_mutex == nullptr ||
        inference_frame_mutex == nullptr ||
        preview_jpeg_mutex == nullptr ||
        prediction_mutex == nullptr ||
        settings_mutex == nullptr ||
        inference_queue == nullptr) {
        return ESP_ERR_NO_MEM;
    }

    latest_frame_buffer = static_cast<uint8_t *>(
        heap_caps_malloc(GRAPE_RGB565_FRAME_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    inference_frame_buffer = static_cast<uint8_t *>(
        heap_caps_malloc(GRAPE_RGB565_FRAME_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    preview_rgb565_work = static_cast<uint8_t *>(
        heap_caps_malloc(GRAPE_RGB565_FRAME_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    preview_rgb888_work = static_cast<uint8_t *>(
        heap_caps_aligned_calloc(
            16,
            1,
            PREVIEW_RGB888_BYTES,
            MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    preview_jpeg_buffer = static_cast<uint8_t *>(
        heap_caps_malloc(GRAPE_PREVIEW_JPEG_CAPACITY, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    preview_jpeg_work = static_cast<uint8_t *>(
        heap_caps_malloc(GRAPE_PREVIEW_JPEG_CAPACITY, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    inference_input_buffer = static_cast<int8_t *>(
        heap_caps_malloc(GRAPE_MODEL_INPUT_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));

    if (latest_frame_buffer == nullptr ||
        inference_frame_buffer == nullptr ||
        preview_rgb565_work == nullptr ||
        preview_rgb888_work == nullptr ||
        preview_jpeg_buffer == nullptr ||
        preview_jpeg_work == nullptr ||
        inference_input_buffer == nullptr) {
        return ESP_ERR_NO_MEM;
    }
    return ESP_OK;
}

esp_err_t initialize_tflite_micro()
{
    const tflite::Model *model = tflite::GetModel(g_grape_leaf_model_data);
    if (model->version() != TFLITE_SCHEMA_VERSION) {
        ESP_LOGE(
            TAG,
            "Schema TFLite incompatible. Modelo=%ld, runtime=%d",
            static_cast<long>(model->version()),
            TFLITE_SCHEMA_VERSION);
        return ESP_FAIL;
    }

    tensor_arena = static_cast<uint8_t *>(
        heap_caps_malloc(TENSOR_ARENA_SIZE, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (tensor_arena == nullptr) {
        ESP_LOGE(TAG, "No se pudo reservar tensor_arena de %u bytes", TENSOR_ARENA_SIZE);
        return ESP_ERR_NO_MEM;
    }

    static tflite::MicroMutableOpResolver<8> resolver;
    resolver.AddAdd();
    resolver.AddConv2D();
    resolver.AddDepthwiseConv2D();
    resolver.AddFullyConnected();
    resolver.AddMean();
    resolver.AddMul();
    resolver.AddSoftmax();
    resolver.AddSub();

    static tflite::MicroInterpreter static_interpreter(
        model,
        resolver,
        tensor_arena,
        TENSOR_ARENA_SIZE);
    interpreter = &static_interpreter;

    if (interpreter->AllocateTensors() != kTfLiteOk) {
        ESP_LOGE(TAG, "AllocateTensors fallo con arena de 1.5 MB");
        return ESP_FAIL;
    }

    TfLiteTensor *input = interpreter->input(0);
    TfLiteTensor *output = interpreter->output(0);
    if (input->dims->size != 4 ||
        input->dims->data[1] != MODEL_INPUT_HEIGHT ||
        input->dims->data[2] != MODEL_INPUT_WIDTH ||
        input->dims->data[3] != MODEL_INPUT_CHANNELS ||
        input->type != kTfLiteInt8 ||
        output->type != kTfLiteInt8 ||
        output->dims->data[output->dims->size - 1] != static_cast<int>(GRAPE_CLASS_COUNT)) {
        ESP_LOGE(TAG, "La forma o tipo de los tensores no coincide con el firmware");
        return ESP_FAIL;
    }

    tensor_arena_used = static_cast<uint32_t>(interpreter->arena_used_bytes());
    ESP_LOGI(TAG, "Modelo: %u bytes", g_grape_leaf_model_data_len);
    ESP_LOGI(TAG, "Arena: %lu de %u bytes", static_cast<unsigned long>(tensor_arena_used), TENSOR_ARENA_SIZE);
    ESP_LOGI(
        TAG,
        "Entrada int8: %dx%dx%d, scale=%.8f, zero=%d",
        MODEL_INPUT_WIDTH,
        MODEL_INPUT_HEIGHT,
        MODEL_INPUT_CHANNELS,
        static_cast<double>(input->params.scale),
        input->params.zero_point);
    ESP_LOGI(
        TAG,
        "Salida int8: %u clases, scale=%.8f, zero=%d",
        GRAPE_CLASS_COUNT,
        static_cast<double>(output->params.scale),
        output->params.zero_point);
    return ESP_OK;
}

esp_err_t warm_up_model()
{
    std::memset(interpreter->input(0)->data.int8, 0, MODEL_INPUT_WIDTH * MODEL_INPUT_HEIGHT * 3);
    const int64_t start_us = esp_timer_get_time();
    if (interpreter->Invoke() != kTfLiteOk) {
        return ESP_FAIL;
    }
    ESP_LOGI(
        TAG,
        "Calentamiento del modelo completado en %lld ms",
        static_cast<long long>((esp_timer_get_time() - start_us) / 1000));
    return ESP_OK;
}

void camera_frame_callback(
    uint8_t *camera_buffer,
    uint8_t camera_buffer_index,
    uint32_t camera_width,
    uint32_t camera_height,
    size_t camera_buffer_length)
{
    (void)camera_buffer_index;
    if (camera_width != GRAPE_CAMERA_WIDTH ||
        camera_height != GRAPE_CAMERA_HEIGHT ||
        camera_buffer_length < GRAPE_RGB565_FRAME_BYTES) {
        return;
    }

    if (xSemaphoreTake(latest_frame_mutex, 0) == pdTRUE) {
        std::memcpy(latest_frame_buffer, camera_buffer, GRAPE_RGB565_FRAME_BYTES);
        latest_frame_id.fetch_add(1, std::memory_order_release);
        xSemaphoreGive(latest_frame_mutex);
    }
}

bool copy_latest_frame(uint8_t *destination, uint32_t *frame_id)
{
    if (latest_frame_id.load(std::memory_order_acquire) == 0) {
        return false;
    }
    if (xSemaphoreTake(latest_frame_mutex, pdMS_TO_TICKS(100)) != pdTRUE) {
        return false;
    }
    std::memcpy(destination, latest_frame_buffer, GRAPE_RGB565_FRAME_BYTES);
    *frame_id = latest_frame_id.load(std::memory_order_relaxed);
    xSemaphoreGive(latest_frame_mutex);
    return true;
}

void run_inference(uint32_t request_id)
{
    uint32_t frame_id = 0;
    if (xSemaphoreTake(inference_frame_mutex, portMAX_DELAY) != pdTRUE) {
        return;
    }
    if (!copy_latest_frame(inference_frame_buffer, &frame_id)) {
        xSemaphoreGive(inference_frame_mutex);
        ESP_LOGW(TAG, "No hay un fotograma disponible para inferencia");
        return;
    }
    inference_frame_id = frame_id;
    xSemaphoreGive(inference_frame_mutex);

    if (xSemaphoreTake(prediction_mutex, portMAX_DELAY) == pdTRUE) {
        prediction_snapshot.running = true;
        prediction_snapshot.request_id = request_id;
        xSemaphoreGive(prediction_mutex);
    }

    const GrapeRoi roi = effective_roi(grape_get_settings().roi);
    fill_model_input_from_rgb565(inference_frame_buffer, roi);
    const uint32_t frame_fnv1a = fnv1a32(
        inference_frame_buffer,
        GRAPE_RGB565_FRAME_BYTES);
    const uint32_t input_fnv1a = fnv1a32(
        interpreter->input(0)->data.int8,
        GRAPE_MODEL_INPUT_BYTES);
    if (xSemaphoreTake(inference_frame_mutex, portMAX_DELAY) == pdTRUE) {
        std::memcpy(
            inference_input_buffer,
            interpreter->input(0)->data.int8,
            GRAPE_MODEL_INPUT_BYTES);
        inference_input_frame_id = frame_id;
        inference_input_fnv1a = input_fnv1a;
        inference_roi_snapshot = roi;
        xSemaphoreGive(inference_frame_mutex);
    }
    const int64_t start_us = esp_timer_get_time();
    const TfLiteStatus status = interpreter->Invoke();
    const uint32_t latency_ms = static_cast<uint32_t>((esp_timer_get_time() - start_us) / 1000);
    if (status != kTfLiteOk) {
        ESP_LOGE(TAG, "Invoke fallo para frame %lu", static_cast<unsigned long>(frame_id));
        if (xSemaphoreTake(prediction_mutex, portMAX_DELAY) == pdTRUE) {
            prediction_snapshot.running = false;
            xSemaphoreGive(prediction_mutex);
        }
        return;
    }

    TfLiteTensor *output = interpreter->output(0);
    GrapePredictionSnapshot completed;
    completed.valid = true;
    completed.running = false;
    completed.request_id = request_id;
    completed.frame_id = frame_id;
    completed.latency_ms = latency_ms;
    completed.completed_at_ms = static_cast<uint64_t>(esp_timer_get_time() / 1000);
    completed.frame_fnv1a = frame_fnv1a;
    completed.input_fnv1a = input_fnv1a;
    completed.roi = roi;

    int best_index = 0;
    float best_score = -1.0f;
    float second_score = -1.0f;
    for (size_t index = 0; index < GRAPE_CLASS_COUNT; ++index) {
        const int8_t raw = output->data.int8[index];
        const float score =
            (static_cast<int>(raw) - output->params.zero_point) * output->params.scale;
        completed.raw_scores[index] = raw;
        completed.scores[index] = score;
        if (score > best_score) {
            second_score = best_score;
            best_score = score;
            best_index = static_cast<int>(index);
        } else if (score > second_score) {
            second_score = score;
        }
    }

    completed.best_index = best_index;
    completed.confidence = best_score;
    completed.margin = std::max(0.0f, best_score - second_score);
    if (xSemaphoreTake(prediction_mutex, portMAX_DELAY) == pdTRUE) {
        prediction_snapshot = completed;
        xSemaphoreGive(prediction_mutex);
    }

    ESP_LOGI(
        TAG,
        "Frame %lu: %s %.1f%%, margen %.1f%%, %lu ms",
        static_cast<unsigned long>(frame_id),
        LABELS[best_index],
        static_cast<double>(best_score * 100.0f),
        static_cast<double>(completed.margin * 100.0f),
        static_cast<unsigned long>(latency_ms));
}

void inference_task(void *)
{
    uint64_t last_auto_inference_ms = 0;
    while (true) {
        uint32_t request_id = 0;
        const bool has_manual_request =
            xQueueReceive(inference_queue, &request_id, pdMS_TO_TICKS(100)) == pdTRUE;
        const GrapeRuntimeSettings settings = grape_get_settings();
        const uint64_t now_ms = static_cast<uint64_t>(esp_timer_get_time() / 1000);
        const bool auto_due =
            settings.auto_inference &&
            latest_frame_id.load(std::memory_order_acquire) > 0 &&
            now_ms - last_auto_inference_ms >= settings.inference_interval_ms;

        if (has_manual_request || auto_due) {
            if (!has_manual_request) {
                request_id = request_counter.fetch_add(1, std::memory_order_relaxed) + 1;
            }
            run_inference(request_id);
            last_auto_inference_ms = static_cast<uint64_t>(esp_timer_get_time() / 1000);
        }
    }
}

void preview_task(void *)
{
    jpeg_enc_config_t config = DEFAULT_JPEG_ENC_CONFIG();
    config.width = GRAPE_CAMERA_WIDTH;
    config.height = GRAPE_CAMERA_HEIGHT;
    config.src_type = JPEG_PIXEL_FORMAT_RGB888;
    config.subsampling = JPEG_SUBSAMPLE_420;
    config.quality = runtime_settings.jpeg_quality;
    config.task_enable = false;

    jpeg_enc_handle_t encoder = nullptr;
    if (jpeg_enc_open(&config, &encoder) != JPEG_ERR_OK || encoder == nullptr) {
        ESP_LOGE(TAG, "No se pudo iniciar el codificador JPEG");
        vTaskDelete(nullptr);
        return;
    }

    uint8_t active_quality = config.quality;
    while (true) {
        const GrapeRuntimeSettings settings = grape_get_settings();
        if (active_quality != settings.jpeg_quality) {
            if (jpeg_enc_set_quality(encoder, settings.jpeg_quality) == JPEG_ERR_OK) {
                active_quality = settings.jpeg_quality;
            }
        }

        uint32_t frame_id = 0;
        if (copy_latest_frame(preview_rgb565_work, &frame_id)) {
            convert_rgb565_to_rgb888(preview_rgb565_work, preview_rgb888_work);
            int encoded_size = 0;
            const jpeg_error_t result = jpeg_enc_process(
                encoder,
                preview_rgb888_work,
                PREVIEW_RGB888_BYTES,
                preview_jpeg_work,
                GRAPE_PREVIEW_JPEG_CAPACITY,
                &encoded_size);
            if (result == JPEG_ERR_OK &&
                encoded_size > 0 &&
                encoded_size <= static_cast<int>(GRAPE_PREVIEW_JPEG_CAPACITY) &&
                xSemaphoreTake(preview_jpeg_mutex, pdMS_TO_TICKS(100)) == pdTRUE) {
                std::memcpy(preview_jpeg_buffer, preview_jpeg_work, encoded_size);
                preview_jpeg_size = static_cast<size_t>(encoded_size);
                preview_frame_id = frame_id;
                preview_sequence.fetch_add(1, std::memory_order_release);
                xSemaphoreGive(preview_jpeg_mutex);
            }
        }

        const uint32_t delay_ms = std::max<uint32_t>(1, 1000 / settings.preview_fps);
        vTaskDelay(pdMS_TO_TICKS(delay_ms));
    }
}

void initialize_white_light_screen()
{
    bsp_display_start();
    bsp_display_lock(0);
    lv_obj_t *screen = lv_scr_act();
    lv_obj_clean(screen);
    lv_obj_set_style_bg_color(screen, lv_color_white(), 0);
    lv_obj_set_style_bg_opa(screen, LV_OPA_COVER, 0);
    lv_obj_invalidate(screen);
    bsp_display_unlock();
    bsp_display_brightness_set(runtime_settings.light_brightness);
}

esp_err_t start_camera()
{
    ESP_RETURN_ON_ERROR(grape_camera_start(), TAG, "Camera init failed");

    char camera_device[] = BSP_CAMERA_DEVICE;
    camera_file_descriptor = app_video_open(camera_device, APP_VIDEO_FMT_RGB565);
    if (camera_file_descriptor < 0) {
        return ESP_FAIL;
    }

    ESP_RETURN_ON_ERROR(
        app_video_set_bufs(camera_file_descriptor, CAMERA_BUFFER_COUNT, nullptr),
        TAG,
        "Camera buffers failed");
    ESP_RETURN_ON_ERROR(
        app_video_register_frame_operation_cb(camera_frame_callback),
        TAG,
        "Camera callback failed");
    ESP_RETURN_ON_ERROR(
        app_video_stream_task_start(camera_file_descriptor, 0),
        TAG,
        "Camera stream task failed");
    return ESP_OK;
}

}  // namespace

const char *grape_label_at(size_t index)
{
    return index < LABELS.size() ? LABELS[index] : "";
}

int grape_camera_file_descriptor()
{
    return camera_file_descriptor;
}

uint32_t grape_latest_frame_id()
{
    return latest_frame_id.load(std::memory_order_acquire);
}

uint32_t grape_model_size_bytes()
{
    return g_grape_leaf_model_data_len;
}

uint32_t grape_tensor_arena_used_bytes()
{
    return tensor_arena_used;
}

esp_err_t grape_request_inference(uint32_t *request_id)
{
    if (request_id == nullptr || inference_queue == nullptr) {
        return ESP_ERR_INVALID_ARG;
    }
    const uint32_t next_id = request_counter.fetch_add(1, std::memory_order_relaxed) + 1;
    if (xQueueSend(inference_queue, &next_id, 0) != pdTRUE) {
        return ESP_ERR_TIMEOUT;
    }
    *request_id = next_id;
    return ESP_OK;
}

GrapePredictionSnapshot grape_get_prediction()
{
    GrapePredictionSnapshot snapshot;
    if (prediction_mutex != nullptr &&
        xSemaphoreTake(prediction_mutex, pdMS_TO_TICKS(100)) == pdTRUE) {
        snapshot = prediction_snapshot;
        xSemaphoreGive(prediction_mutex);
    }
    return snapshot;
}

GrapeRuntimeSettings grape_get_settings()
{
    GrapeRuntimeSettings settings;
    if (settings_mutex != nullptr &&
        xSemaphoreTake(settings_mutex, pdMS_TO_TICKS(100)) == pdTRUE) {
        settings = runtime_settings;
        xSemaphoreGive(settings_mutex);
    }
    return settings;
}

esp_err_t grape_update_settings(const GrapeRuntimeSettings &settings)
{
    if (settings_mutex == nullptr) {
        return ESP_ERR_INVALID_STATE;
    }

    GrapeRuntimeSettings validated = settings;
    validated.inference_interval_ms =
        std::clamp<uint32_t>(validated.inference_interval_ms, 1000, 60000);
    validated.preview_fps = std::clamp<uint32_t>(validated.preview_fps, 1, 12);
    validated.jpeg_quality = std::clamp<uint8_t>(validated.jpeg_quality, 20, 90);
    validated.light_brightness = std::clamp<uint8_t>(validated.light_brightness, 0, 100);
    validated.roi = validate_roi(validated.roi);

    if (xSemaphoreTake(settings_mutex, portMAX_DELAY) != pdTRUE) {
        return ESP_ERR_TIMEOUT;
    }
    runtime_settings = validated;
    xSemaphoreGive(settings_mutex);
    return ESP_OK;
}

esp_err_t grape_set_light(bool enabled, uint8_t brightness)
{
    if (settings_mutex == nullptr) {
        return ESP_ERR_INVALID_STATE;
    }
    brightness = std::clamp<uint8_t>(brightness, 0, 100);
    if (xSemaphoreTake(settings_mutex, portMAX_DELAY) != pdTRUE) {
        return ESP_ERR_TIMEOUT;
    }
    runtime_settings.light_enabled = enabled;
    runtime_settings.light_brightness = brightness;
    xSemaphoreGive(settings_mutex);
    return bsp_display_brightness_set(enabled ? brightness : 0);
}

size_t grape_copy_preview_jpeg(
    uint8_t *destination,
    size_t capacity,
    uint32_t *frame_id,
    uint32_t *jpeg_sequence)
{
    if (destination == nullptr ||
        frame_id == nullptr ||
        jpeg_sequence == nullptr ||
        preview_jpeg_mutex == nullptr) {
        return 0;
    }
    if (xSemaphoreTake(preview_jpeg_mutex, pdMS_TO_TICKS(100)) != pdTRUE) {
        return 0;
    }
    const size_t bytes_to_copy = preview_jpeg_size <= capacity ? preview_jpeg_size : 0;
    if (bytes_to_copy > 0) {
        std::memcpy(destination, preview_jpeg_buffer, bytes_to_copy);
    }
    *frame_id = preview_frame_id;
    *jpeg_sequence = preview_sequence.load(std::memory_order_relaxed);
    xSemaphoreGive(preview_jpeg_mutex);
    return bytes_to_copy;
}

size_t grape_copy_inference_frame(
    uint8_t *destination,
    size_t capacity,
    uint32_t requested_frame_id,
    uint32_t *actual_frame_id)
{
    if (destination == nullptr ||
        actual_frame_id == nullptr ||
        capacity < GRAPE_RGB565_FRAME_BYTES ||
        inference_frame_mutex == nullptr) {
        return 0;
    }
    if (xSemaphoreTake(inference_frame_mutex, pdMS_TO_TICKS(100)) != pdTRUE) {
        return 0;
    }
    if (inference_frame_id == 0 ||
        (requested_frame_id != 0 && requested_frame_id != inference_frame_id)) {
        xSemaphoreGive(inference_frame_mutex);
        return 0;
    }
    std::memcpy(destination, inference_frame_buffer, GRAPE_RGB565_FRAME_BYTES);
    *actual_frame_id = inference_frame_id;
    xSemaphoreGive(inference_frame_mutex);
    return GRAPE_RGB565_FRAME_BYTES;
}

size_t grape_copy_inference_roi(
    uint8_t *destination,
    size_t capacity,
    uint32_t requested_frame_id,
    uint32_t *actual_frame_id,
    uint16_t *width,
    uint16_t *height)
{
    if (destination == nullptr ||
        actual_frame_id == nullptr ||
        width == nullptr ||
        height == nullptr ||
        inference_frame_mutex == nullptr) {
        return 0;
    }
    if (xSemaphoreTake(inference_frame_mutex, pdMS_TO_TICKS(100)) != pdTRUE) {
        return 0;
    }
    if (inference_frame_id == 0 ||
        inference_input_frame_id != inference_frame_id ||
        (requested_frame_id != 0 && requested_frame_id != inference_frame_id)) {
        xSemaphoreGive(inference_frame_mutex);
        return 0;
    }

    const GrapeRoi roi = inference_roi_snapshot;
    const size_t row_bytes = static_cast<size_t>(roi.width) * sizeof(uint16_t);
    const size_t required = row_bytes * roi.height;
    if (capacity < required) {
        xSemaphoreGive(inference_frame_mutex);
        return 0;
    }

    for (uint16_t row = 0; row < roi.height; ++row) {
        const size_t source_offset =
            (static_cast<size_t>(roi.y + row) * GRAPE_CAMERA_WIDTH + roi.x) *
            sizeof(uint16_t);
        std::memcpy(
            destination + static_cast<size_t>(row) * row_bytes,
            inference_frame_buffer + source_offset,
            row_bytes);
    }
    *actual_frame_id = inference_frame_id;
    *width = roi.width;
    *height = roi.height;
    xSemaphoreGive(inference_frame_mutex);
    return required;
}

size_t grape_copy_inference_input(
    int8_t *destination,
    size_t capacity,
    uint32_t requested_frame_id,
    uint32_t *actual_frame_id,
    uint32_t *input_fnv1a)
{
    if (destination == nullptr ||
        actual_frame_id == nullptr ||
        input_fnv1a == nullptr ||
        capacity < GRAPE_MODEL_INPUT_BYTES ||
        inference_frame_mutex == nullptr) {
        return 0;
    }
    if (xSemaphoreTake(inference_frame_mutex, pdMS_TO_TICKS(100)) != pdTRUE) {
        return 0;
    }
    if (inference_input_frame_id == 0 ||
        (requested_frame_id != 0 && requested_frame_id != inference_input_frame_id)) {
        xSemaphoreGive(inference_frame_mutex);
        return 0;
    }
    std::memcpy(destination, inference_input_buffer, GRAPE_MODEL_INPUT_BYTES);
    *actual_frame_id = inference_input_frame_id;
    *input_fnv1a = inference_input_fnv1a;
    xSemaphoreGive(inference_frame_mutex);
    return GRAPE_MODEL_INPUT_BYTES;
}

extern "C" void app_main(void)
{
    initialize_white_light_screen();
    ESP_ERROR_CHECK(initialize_runtime_memory());
    ESP_ERROR_CHECK(initialize_tflite_micro());
    ESP_ERROR_CHECK(warm_up_model());
    ESP_ERROR_CHECK(start_camera());

    BaseType_t created = xTaskCreatePinnedToCore(
        inference_task,
        "grape_inference",
        INFERENCE_TASK_STACK,
        nullptr,
        4,
        nullptr,
        1);
    ESP_ERROR_CHECK(created == pdPASS ? ESP_OK : ESP_FAIL);

    created = xTaskCreatePinnedToCore(
        preview_task,
        "grape_preview",
        PREVIEW_TASK_STACK,
        nullptr,
        3,
        nullptr,
        1);
    ESP_ERROR_CHECK(created == pdPASS ? ESP_OK : ESP_FAIL);

    ESP_ERROR_CHECK(grape_network_start());
    ESP_LOGI(TAG, "Sistema listo: camara, IA, Wi-Fi, API y luz LCD");
}
