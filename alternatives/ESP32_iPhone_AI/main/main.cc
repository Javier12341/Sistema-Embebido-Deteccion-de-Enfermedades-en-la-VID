#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>

#include "esp_check.h"
#include "esp_err.h"
#include "esp_heap_caps.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "grape_leaf_model_data.h"
#include "model_profile.h"
#include "nvs_flash.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/schema/schema_generated.h"
#include "web_page.h"

namespace {

constexpr char kTag[] = "vid_iphone_ai";
constexpr char kApSsid[] = "VID-IPHONE-AI";
constexpr char kApPassword[] = "vid-uva-2026";
constexpr int kInputWidth = GRAPE_MODEL_INPUT_WIDTH;
constexpr int kInputHeight = GRAPE_MODEL_INPUT_HEIGHT;
constexpr int kInputChannels = GRAPE_MODEL_INPUT_CHANNELS;
constexpr size_t kInputBytes = kInputWidth * kInputHeight * kInputChannels;
constexpr size_t kTensorArenaBytes = GRAPE_TENSOR_ARENA_BYTES;
constexpr float kConfidenceThreshold = 0.60f;
constexpr float kMarginThreshold = 0.15f;
constexpr auto &kLabels = GRAPE_MODEL_LABELS;

tflite::MicroInterpreter *g_interpreter = nullptr;
uint8_t *g_tensor_arena = nullptr;
SemaphoreHandle_t g_inference_mutex = nullptr;
uint32_t g_arena_used = 0;
bool g_model_ready = false;

esp_err_t initialize_model()
{
    const tflite::Model *model = tflite::GetModel(g_grape_leaf_model_data);
    if (model->version() != TFLITE_SCHEMA_VERSION) {
        ESP_LOGE(kTag, "Schema incompatible: modelo=%ld runtime=%d",
                 static_cast<long>(model->version()), TFLITE_SCHEMA_VERSION);
        return ESP_FAIL;
    }

    g_tensor_arena = static_cast<uint8_t *>(
        heap_caps_malloc(kTensorArenaBytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (g_tensor_arena == nullptr) {
        ESP_LOGE(kTag, "No se pudo reservar la arena TFLite en PSRAM");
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

    static tflite::MicroInterpreter interpreter(
        model, resolver, g_tensor_arena, kTensorArenaBytes);
    g_interpreter = &interpreter;
    if (g_interpreter->AllocateTensors() != kTfLiteOk) {
        ESP_LOGE(kTag, "AllocateTensors fallo");
        return ESP_FAIL;
    }

    TfLiteTensor *input = g_interpreter->input(0);
    TfLiteTensor *output = g_interpreter->output(0);
    const bool valid_input =
        input->type == kTfLiteInt8 &&
        input->dims->size == 4 &&
        input->dims->data[1] == kInputHeight &&
        input->dims->data[2] == kInputWidth &&
        input->dims->data[3] == kInputChannels;
    const bool valid_output =
        output->type == kTfLiteInt8 &&
        output->dims->data[output->dims->size - 1] == static_cast<int>(kLabels.size());
    if (!valid_input || !valid_output) {
        ESP_LOGE(kTag, "Forma o tipo de tensor incompatible");
        return ESP_FAIL;
    }

    g_arena_used = static_cast<uint32_t>(g_interpreter->arena_used_bytes());
    std::memset(input->data.int8, 0, kInputBytes);
    const int64_t start_us = esp_timer_get_time();
    if (g_interpreter->Invoke() != kTfLiteOk) {
        ESP_LOGE(kTag, "Fallo en el calentamiento del modelo");
        return ESP_FAIL;
    }

    ESP_LOGI(kTag, "Modelo int8: %u bytes", g_grape_leaf_model_data_len);
    ESP_LOGI(kTag, "Arena usada: %lu / %u bytes",
             static_cast<unsigned long>(g_arena_used),
             static_cast<unsigned>(kTensorArenaBytes));
    ESP_LOGI(kTag, "Entrada: scale=%.9f zero=%ld",
             static_cast<double>(input->params.scale),
             static_cast<long>(input->params.zero_point));
    ESP_LOGI(kTag, "Modelo listo en %lld ms",
             static_cast<long long>((esp_timer_get_time() - start_us) / 1000));
    return ESP_OK;
}

esp_err_t initialize_soft_ap()
{
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_ap();

    wifi_init_config_t init_config = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&init_config));

    wifi_config_t config = {};
    std::memcpy(config.ap.ssid, kApSsid, sizeof(kApSsid) - 1);
    std::memcpy(config.ap.password, kApPassword, sizeof(kApPassword) - 1);
    config.ap.ssid_len = sizeof(kApSsid) - 1;
    config.ap.channel = 6;
    config.ap.max_connection = 4;
    config.ap.authmode = WIFI_AUTH_WPA2_PSK;
    config.ap.pmf_cfg.required = false;

    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_AP));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_AP, &config));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));

    ESP_LOGI(kTag, "Wi-Fi: %s", kApSsid);
    ESP_LOGI(kTag, "Clave: %s", kApPassword);
    ESP_LOGI(kTag, "Abra http://192.168.4.1");
    return ESP_OK;
}

esp_err_t root_handler(httpd_req_t *request)
{
    httpd_resp_set_type(request, "text/html; charset=utf-8");
    httpd_resp_set_hdr(request, "Cache-Control", "no-store");
    return httpd_resp_send(request, kWebPage, HTTPD_RESP_USE_STRLEN);
}

esp_err_t status_handler(httpd_req_t *request)
{
    char response[1024];
    const size_t free_psram = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    size_t used = static_cast<size_t>(std::snprintf(
        response,
        sizeof(response),
        "{\"ready\":%s,\"model_bytes\":%u,\"arena_used\":%lu,"
        "\"free_psram\":%u,\"model_id\":\"%s\",\"model_sha256\":\"%s\","
        "\"input_shape\":[1,%d,%d,%d],\"labels\":[",
        g_model_ready ? "true" : "false",
        g_grape_leaf_model_data_len,
        static_cast<unsigned long>(g_arena_used),
        static_cast<unsigned>(free_psram),
        GRAPE_MODEL_ID,
        GRAPE_MODEL_SHA256,
        kInputHeight,
        kInputWidth,
        kInputChannels));
    for (size_t index = 0; index < kLabels.size() && used < sizeof(response); ++index) {
        used += static_cast<size_t>(std::snprintf(
            response + used,
            sizeof(response) - used,
            "%s\"%s\"",
            index == 0 ? "" : ",",
            kLabels[index]));
    }
    std::snprintf(
        response + std::min(used, sizeof(response) - 1),
        used < sizeof(response) ? sizeof(response) - used : 1,
        "],"
        "\"quantization\":{\"input_dtype\":\"int8\",\"output_dtype\":\"int8\","
        "\"scheme\":\"full_integer\"},\"format\":\"rgb888-int8\"}");
    httpd_resp_set_type(request, "application/json");
    httpd_resp_set_hdr(request, "Cache-Control", "no-store");
    return httpd_resp_sendstr(request, response);
}

esp_err_t send_json_error(httpd_req_t *request, const char *status, const char *message)
{
    char response[192];
    std::snprintf(response, sizeof(response), "{\"error\":\"%s\"}", message);
    httpd_resp_set_status(request, status);
    httpd_resp_set_type(request, "application/json");
    return httpd_resp_sendstr(request, response);
}

esp_err_t infer_handler(httpd_req_t *request)
{
    if (!g_model_ready || g_interpreter == nullptr) {
        return send_json_error(request, "503 Service Unavailable", "Modelo no disponible");
    }
    if (request->content_len != static_cast<int>(kInputBytes)) {
        return send_json_error(request, "400 Bad Request", "Se requieren 76800 bytes RGB");
    }
    if (xSemaphoreTake(g_inference_mutex, pdMS_TO_TICKS(10000)) != pdTRUE) {
        return send_json_error(request, "503 Service Unavailable", "Inferencia ocupada");
    }

    TfLiteTensor *input = g_interpreter->input(0);
    std::array<uint8_t, 1024> chunk = {};
    size_t received_total = 0;
    while (received_total < kInputBytes) {
        const size_t remaining = kInputBytes - received_total;
        const size_t requested = std::min(remaining, chunk.size());
        const int received = httpd_req_recv(
            request, reinterpret_cast<char *>(chunk.data()), requested);
        if (received == HTTPD_SOCK_ERR_TIMEOUT) {
            continue;
        }
        if (received <= 0) {
            xSemaphoreGive(g_inference_mutex);
            return send_json_error(request, "400 Bad Request", "Carga RGB incompleta");
        }

        for (int index = 0; index < received; ++index) {
            input->data.int8[received_total + static_cast<size_t>(index)] =
                static_cast<int8_t>(static_cast<int>(chunk[static_cast<size_t>(index)]) - 128);
        }
        received_total += static_cast<size_t>(received);
    }

    const int64_t start_us = esp_timer_get_time();
    const TfLiteStatus status = g_interpreter->Invoke();
    const uint32_t latency_ms =
        static_cast<uint32_t>((esp_timer_get_time() - start_us) / 1000);
    if (status != kTfLiteOk) {
        xSemaphoreGive(g_inference_mutex);
        return send_json_error(request, "500 Internal Server Error", "Invoke fallo");
    }

    TfLiteTensor *output = g_interpreter->output(0);
    std::array<float, GRAPE_CLASS_COUNT> probabilities = {};
    for (size_t index = 0; index < probabilities.size(); ++index) {
        probabilities[index] =
            (static_cast<int>(output->data.int8[index]) - output->params.zero_point) *
            output->params.scale;
        probabilities[index] = std::clamp(probabilities[index], 0.0f, 1.0f);
    }

    size_t best = 0;
    size_t second = 1;
    if (probabilities[second] > probabilities[best]) {
        std::swap(best, second);
    }
    for (size_t index = 2; index < probabilities.size(); ++index) {
        if (probabilities[index] > probabilities[best]) {
            second = best;
            best = index;
        } else if (probabilities[index] > probabilities[second]) {
            second = index;
        }
    }

    const float confidence = probabilities[best];
    const float margin = confidence - probabilities[second];
    const bool conclusive =
        confidence >= kConfidenceThreshold && margin >= kMarginThreshold;
    std::array<int, GRAPE_CLASS_COUNT> raw = {};
    for (size_t index = 0; index < raw.size(); ++index) {
        raw[index] = output->data.int8[index];
    }
    xSemaphoreGive(g_inference_mutex);

    char response[1024];
    size_t used = static_cast<size_t>(std::snprintf(
        response,
        sizeof(response),
        "{\"class_index\":%u,\"class_name\":\"%s\",\"conclusive\":%s,"
        "\"confidence\":%.8f,\"margin\":%.8f,\"latency_ms\":%lu,"
        "\"probabilities\":[",
        static_cast<unsigned>(best),
        kLabels[best],
        conclusive ? "true" : "false",
        static_cast<double>(confidence),
        static_cast<double>(margin),
        static_cast<unsigned long>(latency_ms)));
    for (size_t index = 0; index < probabilities.size() && used < sizeof(response); ++index) {
        used += static_cast<size_t>(std::snprintf(
            response + used,
            sizeof(response) - used,
            "%s%.8f",
            index == 0 ? "" : ",",
            static_cast<double>(probabilities[index])));
    }
    used += static_cast<size_t>(std::snprintf(
        response + std::min(used, sizeof(response) - 1),
        used < sizeof(response) ? sizeof(response) - used : 1,
        "],\"raw_int8\":["));
    for (size_t index = 0; index < raw.size() && used < sizeof(response); ++index) {
        used += static_cast<size_t>(std::snprintf(
            response + used,
            sizeof(response) - used,
            "%s%d",
            index == 0 ? "" : ",",
            raw[index]));
    }
    std::snprintf(
        response + std::min(used, sizeof(response) - 1),
        used < sizeof(response) ? sizeof(response) - used : 1,
        "],\"model_bytes\":%u}",
        g_grape_leaf_model_data_len);
    httpd_resp_set_type(request, "application/json");
    httpd_resp_set_hdr(request, "Cache-Control", "no-store");
    return httpd_resp_sendstr(request, response);
}

esp_err_t favicon_handler(httpd_req_t *request)
{
    httpd_resp_set_status(request, "204 No Content");
    return httpd_resp_send(request, nullptr, 0);
}

esp_err_t start_web_server()
{
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.stack_size = 12288;
    config.max_uri_handlers = 8;
    config.recv_wait_timeout = 10;
    config.send_wait_timeout = 10;

    httpd_handle_t server = nullptr;
    ESP_RETURN_ON_ERROR(httpd_start(&server, &config), kTag, "No se pudo iniciar HTTP");

    const httpd_uri_t root = {
        .uri = "/",
        .method = HTTP_GET,
        .handler = root_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t status = {
        .uri = "/api/v1/status",
        .method = HTTP_GET,
        .handler = status_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t infer = {
        .uri = "/api/v1/infer",
        .method = HTTP_POST,
        .handler = infer_handler,
        .user_ctx = nullptr,
    };
    const httpd_uri_t favicon = {
        .uri = "/favicon.ico",
        .method = HTTP_GET,
        .handler = favicon_handler,
        .user_ctx = nullptr,
    };

    ESP_ERROR_CHECK(httpd_register_uri_handler(server, &root));
    ESP_ERROR_CHECK(httpd_register_uri_handler(server, &status));
    ESP_ERROR_CHECK(httpd_register_uri_handler(server, &infer));
    ESP_ERROR_CHECK(httpd_register_uri_handler(server, &favicon));
    ESP_LOGI(kTag, "Servidor HTTP iniciado");
    return ESP_OK;
}

}  // namespace

extern "C" void app_main()
{
    esp_err_t nvs_result = nvs_flash_init();
    if (nvs_result == ESP_ERR_NVS_NO_FREE_PAGES ||
        nvs_result == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        nvs_result = nvs_flash_init();
    }
    ESP_ERROR_CHECK(nvs_result);

    g_inference_mutex = xSemaphoreCreateMutex();
    ESP_ERROR_CHECK(g_inference_mutex == nullptr ? ESP_ERR_NO_MEM : ESP_OK);

    g_model_ready = initialize_model() == ESP_OK;
    ESP_ERROR_CHECK(initialize_soft_ap());
    ESP_ERROR_CHECK(start_web_server());

    ESP_LOGI(kTag, "Sistema listo: http://192.168.4.1");
}
