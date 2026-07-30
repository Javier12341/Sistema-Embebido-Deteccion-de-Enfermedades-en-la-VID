#include "network_api.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "cJSON.h"
#include "esp_check.h"
#include "esp_heap_caps.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "app_video.h"
#include "grape_runtime.h"
#include "nvs_flash.h"

namespace {

constexpr const char *TAG = "grape_network";
constexpr const char *STREAM_BOUNDARY = "grape-frame";
constexpr size_t POST_BODY_CAPACITY = 1024;
httpd_handle_t control_server = nullptr;
httpd_handle_t stream_server = nullptr;

struct SensorControlDescriptor {
    const char *name;
    uint32_t id;
};

constexpr SensorControlDescriptor SENSOR_CONTROLS[] = {
    {"brightness", V4L2_CID_BRIGHTNESS},
    {"contrast", V4L2_CID_CONTRAST},
    {"saturation", V4L2_CID_SATURATION},
    {"auto_white_balance", V4L2_CID_AUTO_WHITE_BALANCE},
    {"autogain", V4L2_CID_AUTOGAIN},
    {"gain", V4L2_CID_GAIN},
    {"exposure_auto", V4L2_CID_EXPOSURE_AUTO},
    {"exposure_absolute", V4L2_CID_EXPOSURE_ABSOLUTE},
};

void add_roi_json(cJSON *parent, const GrapeRoi &roi)
{
    cJSON_AddBoolToObject(parent, "enabled", roi.enabled);
    cJSON_AddNumberToObject(parent, "x", roi.x);
    cJSON_AddNumberToObject(parent, "y", roi.y);
    cJSON_AddNumberToObject(parent, "width", roi.width);
    cJSON_AddNumberToObject(parent, "height", roi.height);
}

void add_model_metadata(cJSON *parent)
{
    cJSON_AddStringToObject(parent, "model_id", GRAPE_MODEL_ID);
    cJSON_AddStringToObject(parent, "model_sha256", GRAPE_MODEL_SHA256);
    cJSON *shape = cJSON_AddArrayToObject(parent, "input_shape");
    cJSON_AddItemToArray(shape, cJSON_CreateNumber(1));
    cJSON_AddItemToArray(shape, cJSON_CreateNumber(GRAPE_MODEL_INPUT_HEIGHT));
    cJSON_AddItemToArray(shape, cJSON_CreateNumber(GRAPE_MODEL_INPUT_WIDTH));
    cJSON_AddItemToArray(shape, cJSON_CreateNumber(3));
    cJSON *labels = cJSON_AddArrayToObject(parent, "labels");
    for (size_t index = 0; index < GRAPE_CLASS_COUNT; ++index) {
        cJSON_AddItemToArray(
            labels,
            cJSON_CreateString(grape_label_at(index)));
    }
    cJSON *quantization = cJSON_AddObjectToObject(parent, "quantization");
    cJSON_AddStringToObject(quantization, "input_dtype", "int8");
    cJSON_AddStringToObject(quantization, "output_dtype", "int8");
    cJSON_AddStringToObject(quantization, "scheme", "full_integer");
}

void set_common_headers(httpd_req_t *request)
{
    httpd_resp_set_hdr(request, "Access-Control-Allow-Origin", "*");
    httpd_resp_set_hdr(request, "Cache-Control", "no-store, no-cache, must-revalidate");
}

esp_err_t send_json(httpd_req_t *request, cJSON *root, const char *status = nullptr)
{
    if (root == nullptr) {
        return httpd_resp_send_err(request, HTTPD_500_INTERNAL_SERVER_ERROR, "JSON allocation failed");
    }

    char *payload = cJSON_PrintUnformatted(root);
    cJSON_Delete(root);
    if (payload == nullptr) {
        return httpd_resp_send_err(request, HTTPD_500_INTERNAL_SERVER_ERROR, "JSON serialization failed");
    }

    if (status != nullptr) {
        httpd_resp_set_status(request, status);
    }
    httpd_resp_set_type(request, "application/json");
    set_common_headers(request);
    const esp_err_t result = httpd_resp_sendstr(request, payload);
    std::free(payload);
    return result;
}

bool read_json_body(httpd_req_t *request, cJSON **root)
{
    if (request->content_len <= 0 || request->content_len >= POST_BODY_CAPACITY) {
        return false;
    }

    char body[POST_BODY_CAPACITY] = {};
    size_t received = 0;
    while (received < static_cast<size_t>(request->content_len)) {
        const int result = httpd_req_recv(
            request,
            body + received,
            static_cast<size_t>(request->content_len) - received);
        if (result <= 0) {
            return false;
        }
        received += static_cast<size_t>(result);
    }
    body[received] = '\0';
    *root = cJSON_Parse(body);
    return *root != nullptr;
}

void add_settings_json(cJSON *parent, const GrapeRuntimeSettings &settings)
{
    cJSON *node = cJSON_AddObjectToObject(parent, "settings");
    cJSON_AddBoolToObject(node, "auto_inference", settings.auto_inference);
    cJSON_AddNumberToObject(node, "inference_interval_ms", settings.inference_interval_ms);
    cJSON_AddNumberToObject(node, "preview_fps", settings.preview_fps);
    cJSON_AddNumberToObject(node, "jpeg_quality", settings.jpeg_quality);
    cJSON_AddBoolToObject(node, "light_enabled", settings.light_enabled);
    cJSON_AddNumberToObject(node, "light_brightness", settings.light_brightness);
    cJSON *roi = cJSON_AddObjectToObject(node, "roi");
    add_roi_json(roi, settings.roi);
}

void add_prediction_json(cJSON *parent, const GrapePredictionSnapshot &prediction)
{
    cJSON_AddBoolToObject(parent, "valid", prediction.valid);
    cJSON_AddBoolToObject(parent, "running", prediction.running);
    cJSON_AddNumberToObject(parent, "request_id", prediction.request_id);
    cJSON_AddNumberToObject(parent, "frame_id", prediction.frame_id);
    cJSON_AddNumberToObject(parent, "best_index", prediction.best_index);
    cJSON_AddStringToObject(
        parent,
        "class_name",
        prediction.best_index >= 0 ? grape_label_at(static_cast<size_t>(prediction.best_index)) : "");
    cJSON_AddNumberToObject(parent, "confidence", prediction.confidence);
    cJSON_AddNumberToObject(parent, "margin", prediction.margin);
    cJSON_AddNumberToObject(parent, "latency_ms", prediction.latency_ms);
    cJSON_AddNumberToObject(parent, "completed_at_ms", static_cast<double>(prediction.completed_at_ms));
    char frame_hash[9] = {};
    char input_hash[9] = {};
    std::snprintf(frame_hash, sizeof(frame_hash), "%08lx", static_cast<unsigned long>(prediction.frame_fnv1a));
    std::snprintf(input_hash, sizeof(input_hash), "%08lx", static_cast<unsigned long>(prediction.input_fnv1a));
    cJSON_AddStringToObject(parent, "frame_fnv1a", frame_hash);
    cJSON_AddStringToObject(parent, "input_fnv1a", input_hash);
    cJSON *roi = cJSON_AddObjectToObject(parent, "roi");
    add_roi_json(roi, prediction.roi);

    cJSON *probabilities = cJSON_AddObjectToObject(parent, "probabilities");
    cJSON *raw_scores = cJSON_AddObjectToObject(parent, "raw_scores_int8");
    for (size_t index = 0; index < GRAPE_CLASS_COUNT; ++index) {
        cJSON_AddNumberToObject(probabilities, grape_label_at(index), prediction.scores[index]);
        cJSON_AddNumberToObject(raw_scores, grape_label_at(index), prediction.raw_scores[index]);
    }
}

esp_err_t status_handler(httpd_req_t *request)
{
    cJSON *root = cJSON_CreateObject();
    cJSON_AddStringToObject(root, "device", "ESP32-S3-EYE");
    cJSON_AddStringToObject(root, "firmware", "grape-ai-wifi-1.2.1-roi");
    cJSON_AddStringToObject(root, "ssid", GRAPE_AP_SSID);
    cJSON_AddStringToObject(root, "ip", GRAPE_AP_IP);
    cJSON_AddStringToObject(root, "stream_url", "http://192.168.4.1:81/api/v1/stream.mjpeg");
    cJSON_AddNumberToObject(root, "latest_frame_id", grape_latest_frame_id());
    cJSON_AddNumberToObject(root, "model_size_bytes", grape_model_size_bytes());
    add_model_metadata(root);
    cJSON_AddNumberToObject(root, "tensor_arena_used_bytes", grape_tensor_arena_used_bytes());
    cJSON_AddNumberToObject(root, "free_heap_bytes", esp_get_free_heap_size());
    cJSON_AddNumberToObject(
        root,
        "free_internal_heap_bytes",
        heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
    cJSON_AddNumberToObject(
        root,
        "free_psram_bytes",
        heap_caps_get_free_size(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));

    wifi_sta_list_t stations = {};
    if (esp_wifi_ap_get_sta_list(&stations) == ESP_OK) {
        cJSON_AddNumberToObject(root, "connected_clients", stations.num);
    }

    add_settings_json(root, grape_get_settings());
    cJSON *prediction = cJSON_AddObjectToObject(root, "prediction");
    add_prediction_json(prediction, grape_get_prediction());
    return send_json(request, root);
}

esp_err_t prediction_handler(httpd_req_t *request)
{
    cJSON *root = cJSON_CreateObject();
    add_prediction_json(root, grape_get_prediction());
    return send_json(request, root);
}

esp_err_t sensor_status_handler(httpd_req_t *request)
{
    cJSON *root = cJSON_CreateObject();
    cJSON_AddStringToObject(root, "camera_format", "RGB565-LE");
    cJSON_AddNumberToObject(root, "width", GRAPE_CAMERA_WIDTH);
    cJSON_AddNumberToObject(root, "height", GRAPE_CAMERA_HEIGHT);
    cJSON_AddNumberToObject(root, "xclk_hz", 20000000);
    cJSON *controls = cJSON_AddObjectToObject(root, "controls");
    int available = 0;
    const int video_fd = grape_camera_file_descriptor();
    for (const auto &descriptor : SENSOR_CONTROLS) {
        cJSON *node = cJSON_AddObjectToObject(controls, descriptor.name);
        app_video_control_info_t info = {};
        const bool supported =
            app_video_query_control(video_fd, descriptor.id, &info) == ESP_OK;
        cJSON_AddBoolToObject(node, "supported", supported);
        if (!supported) {
            continue;
        }
        ++available;
        cJSON_AddNumberToObject(node, "minimum", info.minimum);
        cJSON_AddNumberToObject(node, "maximum", info.maximum);
        cJSON_AddNumberToObject(node, "step", info.step);
        cJSON_AddNumberToObject(node, "default", info.default_value);
        cJSON_AddNumberToObject(node, "value", info.current_value);
    }
    cJSON_AddNumberToObject(root, "available_controls", available);
    return send_json(request, root);
}

esp_err_t sensor_update_handler(httpd_req_t *request)
{
    cJSON *root = nullptr;
    if (!read_json_body(request, &root)) {
        return httpd_resp_send_err(request, HTTPD_400_BAD_REQUEST, "Invalid JSON body");
    }
    cJSON *name = cJSON_GetObjectItemCaseSensitive(root, "control");
    cJSON *value = cJSON_GetObjectItemCaseSensitive(root, "value");
    if (!cJSON_IsString(name) || !cJSON_IsNumber(value)) {
        cJSON_Delete(root);
        return httpd_resp_send_err(
            request,
            HTTPD_400_BAD_REQUEST,
            "Expected control and value");
    }

    const SensorControlDescriptor *selected = nullptr;
    for (const auto &descriptor : SENSOR_CONTROLS) {
        if (std::strcmp(name->valuestring, descriptor.name) == 0) {
            selected = &descriptor;
            break;
        }
    }
    if (selected == nullptr) {
        cJSON_Delete(root);
        return httpd_resp_send_err(request, HTTPD_404_NOT_FOUND, "Unknown sensor control");
    }

    const int requested_value = value->valueint;
    cJSON_Delete(root);
    const esp_err_t result = app_video_set_control(
        grape_camera_file_descriptor(),
        selected->id,
        requested_value);
    if (result == ESP_ERR_NOT_SUPPORTED) {
        return httpd_resp_send_err(
            request,
            HTTPD_404_NOT_FOUND,
            "Sensor control not supported");
    }
    if (result == ESP_ERR_INVALID_ARG) {
        return httpd_resp_send_err(
            request,
            HTTPD_400_BAD_REQUEST,
            "Sensor control value out of range");
    }
    if (result != ESP_OK) {
        return httpd_resp_send_err(
            request,
            HTTPD_500_INTERNAL_SERVER_ERROR,
            "Could not update sensor control");
    }
    return sensor_status_handler(request);
}

esp_err_t infer_handler(httpd_req_t *request)
{
    uint32_t request_id = 0;
    const esp_err_t result = grape_request_inference(&request_id);
    if (result != ESP_OK) {
        httpd_resp_set_status(request, "503 Service Unavailable");
        return httpd_resp_sendstr(request, "Inference queue is busy");
    }

    cJSON *root = cJSON_CreateObject();
    cJSON_AddBoolToObject(root, "accepted", true);
    cJSON_AddNumberToObject(root, "request_id", request_id);
    return send_json(request, root, "202 Accepted");
}

esp_err_t light_handler(httpd_req_t *request)
{
    cJSON *root = nullptr;
    if (!read_json_body(request, &root)) {
        return httpd_resp_send_err(request, HTTPD_400_BAD_REQUEST, "Invalid JSON body");
    }

    GrapeRuntimeSettings settings = grape_get_settings();
    cJSON *enabled = cJSON_GetObjectItemCaseSensitive(root, "enabled");
    cJSON *brightness = cJSON_GetObjectItemCaseSensitive(root, "brightness");
    if (cJSON_IsBool(enabled)) {
        settings.light_enabled = cJSON_IsTrue(enabled);
    }
    if (cJSON_IsNumber(brightness)) {
        settings.light_brightness = static_cast<uint8_t>(
            std::clamp(brightness->valueint, 0, 100));
    }
    cJSON_Delete(root);

    const esp_err_t result = grape_set_light(settings.light_enabled, settings.light_brightness);
    if (result != ESP_OK) {
        return httpd_resp_send_err(request, HTTPD_500_INTERNAL_SERVER_ERROR, "Could not update LCD light");
    }

    root = cJSON_CreateObject();
    add_settings_json(root, grape_get_settings());
    return send_json(request, root);
}

esp_err_t settings_handler(httpd_req_t *request)
{
    cJSON *root = nullptr;
    if (!read_json_body(request, &root)) {
        return httpd_resp_send_err(request, HTTPD_400_BAD_REQUEST, "Invalid JSON body");
    }

    GrapeRuntimeSettings settings = grape_get_settings();
    cJSON *auto_inference = cJSON_GetObjectItemCaseSensitive(root, "auto_inference");
    cJSON *interval_ms = cJSON_GetObjectItemCaseSensitive(root, "inference_interval_ms");
    cJSON *preview_fps = cJSON_GetObjectItemCaseSensitive(root, "preview_fps");
    cJSON *jpeg_quality = cJSON_GetObjectItemCaseSensitive(root, "jpeg_quality");
    cJSON *roi = cJSON_GetObjectItemCaseSensitive(root, "roi");

    if (cJSON_IsBool(auto_inference)) {
        settings.auto_inference = cJSON_IsTrue(auto_inference);
    }
    if (cJSON_IsNumber(interval_ms)) {
        settings.inference_interval_ms = static_cast<uint32_t>(
            std::clamp(interval_ms->valueint, 1000, 60000));
    }
    if (cJSON_IsNumber(preview_fps)) {
        settings.preview_fps = static_cast<uint32_t>(
            std::clamp(preview_fps->valueint, 1, 12));
    }
    if (cJSON_IsNumber(jpeg_quality)) {
        settings.jpeg_quality = static_cast<uint8_t>(
            std::clamp(jpeg_quality->valueint, 20, 90));
    }
    if (cJSON_IsObject(roi)) {
        cJSON *enabled = cJSON_GetObjectItemCaseSensitive(roi, "enabled");
        cJSON *x = cJSON_GetObjectItemCaseSensitive(roi, "x");
        cJSON *y = cJSON_GetObjectItemCaseSensitive(roi, "y");
        cJSON *width = cJSON_GetObjectItemCaseSensitive(roi, "width");
        cJSON *height = cJSON_GetObjectItemCaseSensitive(roi, "height");
        if (cJSON_IsBool(enabled)) {
            settings.roi.enabled = cJSON_IsTrue(enabled);
        }
        if (cJSON_IsNumber(x)) {
            settings.roi.x = static_cast<uint16_t>(std::max(0, x->valueint));
        }
        if (cJSON_IsNumber(y)) {
            settings.roi.y = static_cast<uint16_t>(std::max(0, y->valueint));
        }
        if (cJSON_IsNumber(width)) {
            settings.roi.width = static_cast<uint16_t>(std::max(32, width->valueint));
        }
        if (cJSON_IsNumber(height)) {
            settings.roi.height = static_cast<uint16_t>(std::max(32, height->valueint));
        }
    }
    cJSON_Delete(root);

    const esp_err_t result = grape_update_settings(settings);
    if (result != ESP_OK) {
        return httpd_resp_send_err(request, HTTPD_500_INTERNAL_SERVER_ERROR, "Could not update settings");
    }

    root = cJSON_CreateObject();
    add_settings_json(root, grape_get_settings());
    return send_json(request, root);
}

esp_err_t inference_frame_handler(httpd_req_t *request)
{
    uint32_t requested_frame_id = 0;
    const size_t query_length = httpd_req_get_url_query_len(request);
    if (query_length > 0 && query_length < 128) {
        char query[128] = {};
        char id_value[24] = {};
        if (httpd_req_get_url_query_str(request, query, sizeof(query)) == ESP_OK &&
            httpd_query_key_value(query, "id", id_value, sizeof(id_value)) == ESP_OK) {
            requested_frame_id = static_cast<uint32_t>(std::strtoul(id_value, nullptr, 10));
        }
    }

    auto *frame = static_cast<uint8_t *>(
        heap_caps_malloc(GRAPE_RGB565_FRAME_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (frame == nullptr) {
        return httpd_resp_send_err(request, HTTPD_500_INTERNAL_SERVER_ERROR, "No memory for frame");
    }

    uint32_t actual_frame_id = 0;
    const size_t copied = grape_copy_inference_frame(
        frame,
        GRAPE_RGB565_FRAME_BYTES,
        requested_frame_id,
        &actual_frame_id);
    if (copied != GRAPE_RGB565_FRAME_BYTES) {
        heap_caps_free(frame);
        return httpd_resp_send_err(request, HTTPD_404_NOT_FOUND, "Inference frame not available");
    }

    char frame_id_header[24] = {};
    std::snprintf(frame_id_header, sizeof(frame_id_header), "%lu", static_cast<unsigned long>(actual_frame_id));
    httpd_resp_set_type(request, "application/octet-stream");
    set_common_headers(request);
    httpd_resp_set_hdr(request, "X-Frame-Id", frame_id_header);
    httpd_resp_set_hdr(request, "X-Frame-Width", "240");
    httpd_resp_set_hdr(request, "X-Frame-Height", "240");
    httpd_resp_set_hdr(request, "X-Frame-Format", "RGB565-LE");
    const esp_err_t result = httpd_resp_send(
        request,
        reinterpret_cast<const char *>(frame),
        copied);
    heap_caps_free(frame);
    return result;
}

esp_err_t inference_input_handler(httpd_req_t *request)
{
    uint32_t requested_frame_id = 0;
    const size_t query_length = httpd_req_get_url_query_len(request);
    if (query_length > 0 && query_length < 128) {
        char query[128] = {};
        char id_value[24] = {};
        if (httpd_req_get_url_query_str(request, query, sizeof(query)) == ESP_OK &&
            httpd_query_key_value(query, "id", id_value, sizeof(id_value)) == ESP_OK) {
            requested_frame_id = static_cast<uint32_t>(std::strtoul(id_value, nullptr, 10));
        }
    }

    auto *input = static_cast<int8_t *>(
        heap_caps_malloc(GRAPE_MODEL_INPUT_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (input == nullptr) {
        return httpd_resp_send_err(request, HTTPD_500_INTERNAL_SERVER_ERROR, "No memory for input tensor");
    }

    uint32_t actual_frame_id = 0;
    uint32_t input_fnv1a = 0;
    const size_t copied = grape_copy_inference_input(
        input,
        GRAPE_MODEL_INPUT_BYTES,
        requested_frame_id,
        &actual_frame_id,
        &input_fnv1a);
    if (copied != GRAPE_MODEL_INPUT_BYTES) {
        heap_caps_free(input);
        return httpd_resp_send_err(request, HTTPD_404_NOT_FOUND, "Inference input not available");
    }

    char frame_id_header[24] = {};
    char checksum_header[9] = {};
    std::snprintf(frame_id_header, sizeof(frame_id_header), "%lu", static_cast<unsigned long>(actual_frame_id));
    std::snprintf(checksum_header, sizeof(checksum_header), "%08lx", static_cast<unsigned long>(input_fnv1a));
    httpd_resp_set_type(request, "application/octet-stream");
    set_common_headers(request);
    httpd_resp_set_hdr(request, "X-Frame-Id", frame_id_header);
    httpd_resp_set_hdr(request, "X-Input-Format", "INT8-NHWC");
    httpd_resp_set_hdr(request, "X-Input-Shape", "1x160x160x3");
    httpd_resp_set_hdr(request, "X-Input-FNV1A", checksum_header);
    const esp_err_t result = httpd_resp_send(
        request,
        reinterpret_cast<const char *>(input),
        copied);
    heap_caps_free(input);
    return result;
}

esp_err_t inference_roi_handler(httpd_req_t *request)
{
    uint32_t requested_frame_id = 0;
    const size_t query_length = httpd_req_get_url_query_len(request);
    if (query_length > 0 && query_length < 128) {
        char query[128] = {};
        char id_value[24] = {};
        if (httpd_req_get_url_query_str(request, query, sizeof(query)) == ESP_OK &&
            httpd_query_key_value(query, "id", id_value, sizeof(id_value)) == ESP_OK) {
            requested_frame_id = static_cast<uint32_t>(std::strtoul(id_value, nullptr, 10));
        }
    }

    auto *roi = static_cast<uint8_t *>(
        heap_caps_malloc(GRAPE_RGB565_FRAME_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (roi == nullptr) {
        return httpd_resp_send_err(request, HTTPD_500_INTERNAL_SERVER_ERROR, "No memory for ROI");
    }

    uint32_t actual_frame_id = 0;
    uint16_t width = 0;
    uint16_t height = 0;
    const size_t copied = grape_copy_inference_roi(
        roi,
        GRAPE_RGB565_FRAME_BYTES,
        requested_frame_id,
        &actual_frame_id,
        &width,
        &height);
    if (copied == 0) {
        heap_caps_free(roi);
        return httpd_resp_send_err(request, HTTPD_404_NOT_FOUND, "Inference ROI not available");
    }

    char frame_id_header[24] = {};
    char width_header[12] = {};
    char height_header[12] = {};
    std::snprintf(frame_id_header, sizeof(frame_id_header), "%lu", static_cast<unsigned long>(actual_frame_id));
    std::snprintf(width_header, sizeof(width_header), "%u", width);
    std::snprintf(height_header, sizeof(height_header), "%u", height);
    httpd_resp_set_type(request, "application/octet-stream");
    set_common_headers(request);
    httpd_resp_set_hdr(request, "X-Frame-Id", frame_id_header);
    httpd_resp_set_hdr(request, "X-Frame-Width", width_header);
    httpd_resp_set_hdr(request, "X-Frame-Height", height_header);
    httpd_resp_set_hdr(request, "X-Frame-Format", "RGB565-LE");
    const esp_err_t result = httpd_resp_send(
        request,
        reinterpret_cast<const char *>(roi),
        copied);
    heap_caps_free(roi);
    return result;
}

esp_err_t stream_handler(httpd_req_t *request)
{
    auto *jpeg_copy = static_cast<uint8_t *>(
        heap_caps_malloc(GRAPE_PREVIEW_JPEG_CAPACITY, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (jpeg_copy == nullptr) {
        return httpd_resp_send_err(request, HTTPD_500_INTERNAL_SERVER_ERROR, "No memory for JPEG stream");
    }

    httpd_resp_set_type(request, "multipart/x-mixed-replace;boundary=grape-frame");
    set_common_headers(request);

    uint32_t last_sequence = 0;
    esp_err_t result = ESP_OK;
    while (result == ESP_OK) {
        uint32_t frame_id = 0;
        uint32_t sequence = 0;
        const size_t jpeg_size = grape_copy_preview_jpeg(
            jpeg_copy,
            GRAPE_PREVIEW_JPEG_CAPACITY,
            &frame_id,
            &sequence);
        if (jpeg_size == 0 || sequence == last_sequence) {
            vTaskDelay(pdMS_TO_TICKS(20));
            continue;
        }

        char header[192] = {};
        const int header_length = std::snprintf(
            header,
            sizeof(header),
            "\r\n--%s\r\n"
            "Content-Type: image/jpeg\r\n"
            "Content-Length: %u\r\n"
            "X-Frame-Id: %lu\r\n\r\n",
            STREAM_BOUNDARY,
            static_cast<unsigned>(jpeg_size),
            static_cast<unsigned long>(frame_id));
        result = httpd_resp_send_chunk(request, header, header_length);
        if (result == ESP_OK) {
            result = httpd_resp_send_chunk(
                request,
                reinterpret_cast<const char *>(jpeg_copy),
                jpeg_size);
        }
        last_sequence = sequence;
    }

    heap_caps_free(jpeg_copy);
    return result;
}

esp_err_t start_http_servers()
{
    httpd_config_t control_config = HTTPD_DEFAULT_CONFIG();
    control_config.server_port = GRAPE_CONTROL_PORT;
    control_config.ctrl_port = 32768;
    control_config.max_uri_handlers = 14;
    control_config.stack_size = 8192;
    control_config.lru_purge_enable = true;
    ESP_RETURN_ON_ERROR(httpd_start(&control_server, &control_config), TAG, "Control server start failed");

    const httpd_uri_t status_uri = {
        .uri = "/api/v1/status",
        .method = HTTP_GET,
        .handler = status_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t prediction_uri = {
        .uri = "/api/v1/prediction",
        .method = HTTP_GET,
        .handler = prediction_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t infer_uri = {
        .uri = "/api/v1/infer",
        .method = HTTP_POST,
        .handler = infer_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t frame_uri = {
        .uri = "/api/v1/inference-frame.rgb565",
        .method = HTTP_GET,
        .handler = inference_frame_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t input_uri = {
        .uri = "/api/v1/inference-input.int8",
        .method = HTTP_GET,
        .handler = inference_input_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t roi_uri = {
        .uri = "/api/v1/inference-roi.rgb565",
        .method = HTTP_GET,
        .handler = inference_roi_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t light_uri = {
        .uri = "/api/v1/light",
        .method = HTTP_POST,
        .handler = light_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t settings_uri = {
        .uri = "/api/v1/settings",
        .method = HTTP_POST,
        .handler = settings_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t sensor_get_uri = {
        .uri = "/api/v1/sensor",
        .method = HTTP_GET,
        .handler = sensor_status_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t sensor_post_uri = {
        .uri = "/api/v1/sensor",
        .method = HTTP_POST,
        .handler = sensor_update_handler,
        .user_ctx = nullptr,
    };

    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(control_server, &status_uri), TAG, "status URI failed");
    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(control_server, &prediction_uri), TAG, "prediction URI failed");
    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(control_server, &infer_uri), TAG, "infer URI failed");
    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(control_server, &frame_uri), TAG, "frame URI failed");
    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(control_server, &input_uri), TAG, "input URI failed");
    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(control_server, &roi_uri), TAG, "ROI URI failed");
    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(control_server, &light_uri), TAG, "light URI failed");
    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(control_server, &settings_uri), TAG, "settings URI failed");
    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(control_server, &sensor_get_uri), TAG, "sensor GET URI failed");
    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(control_server, &sensor_post_uri), TAG, "sensor POST URI failed");

    httpd_config_t stream_config = HTTPD_DEFAULT_CONFIG();
    stream_config.server_port = GRAPE_STREAM_PORT;
    stream_config.ctrl_port = 32769;
    stream_config.max_uri_handlers = 4;
    stream_config.stack_size = 8192;
    // Camera, inference and the control server already use internal RAM.
    // ESP-IDF 6 permits this independent HTTP task to keep its stack in PSRAM.
    stream_config.task_caps = MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT;
    stream_config.lru_purge_enable = true;
    ESP_RETURN_ON_ERROR(httpd_start(&stream_server, &stream_config), TAG, "Stream server start failed");

    const httpd_uri_t stream_uri = {
        .uri = "/api/v1/stream.mjpeg",
        .method = HTTP_GET,
        .handler = stream_handler,
        .user_ctx = nullptr,
    };
    ESP_RETURN_ON_ERROR(httpd_register_uri_handler(stream_server, &stream_uri), TAG, "stream URI failed");
    return ESP_OK;
}

}  // namespace

esp_err_t grape_network_start()
{
    esp_err_t result = nvs_flash_init();
    if (result == ESP_ERR_NVS_NO_FREE_PAGES || result == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_RETURN_ON_ERROR(nvs_flash_erase(), TAG, "NVS erase failed");
        result = nvs_flash_init();
    }
    ESP_RETURN_ON_ERROR(result, TAG, "NVS init failed");
    ESP_RETURN_ON_ERROR(esp_netif_init(), TAG, "esp_netif init failed");

    result = esp_event_loop_create_default();
    if (result != ESP_OK && result != ESP_ERR_INVALID_STATE) {
        return result;
    }

    esp_netif_t *ap_netif = esp_netif_create_default_wifi_ap();
    if (ap_netif == nullptr) {
        return ESP_ERR_NO_MEM;
    }

    wifi_init_config_t wifi_init = WIFI_INIT_CONFIG_DEFAULT();
    ESP_RETURN_ON_ERROR(esp_wifi_init(&wifi_init), TAG, "Wi-Fi init failed");

    wifi_config_t wifi_config = {};
    std::strncpy(
        reinterpret_cast<char *>(wifi_config.ap.ssid),
        GRAPE_AP_SSID,
        sizeof(wifi_config.ap.ssid) - 1);
    std::strncpy(
        reinterpret_cast<char *>(wifi_config.ap.password),
        GRAPE_AP_PASSWORD,
        sizeof(wifi_config.ap.password) - 1);
    wifi_config.ap.ssid_len = std::strlen(GRAPE_AP_SSID);
    wifi_config.ap.channel = 1;
    wifi_config.ap.max_connection = 2;
    wifi_config.ap.authmode = WIFI_AUTH_WPA2_PSK;
    wifi_config.ap.pmf_cfg.required = false;

    ESP_RETURN_ON_ERROR(esp_wifi_set_mode(WIFI_MODE_AP), TAG, "Wi-Fi mode failed");
    ESP_RETURN_ON_ERROR(esp_wifi_set_config(WIFI_IF_AP, &wifi_config), TAG, "Wi-Fi config failed");
    ESP_RETURN_ON_ERROR(esp_wifi_start(), TAG, "Wi-Fi start failed");

    esp_netif_ip_info_t ip_info = {};
    ESP_ERROR_CHECK(esp_netif_get_ip_info(ap_netif, &ip_info));
    ESP_LOGI(
        TAG,
        "SoftAP listo: SSID=%s, clave=%s, IP=" IPSTR,
        GRAPE_AP_SSID,
        GRAPE_AP_PASSWORD,
        IP2STR(&ip_info.ip));

    ESP_RETURN_ON_ERROR(start_http_servers(), TAG, "HTTP servers failed");
    ESP_LOGI(TAG, "API: http://%s/api/v1/status", GRAPE_AP_IP);
    ESP_LOGI(TAG, "Video: http://%s:%u/api/v1/stream.mjpeg", GRAPE_AP_IP, GRAPE_STREAM_PORT);
    return ESP_OK;
}
