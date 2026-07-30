#pragma once

#include "esp_err.h"

static constexpr const char *GRAPE_AP_SSID = "VID-ESP32-EYE";
static constexpr const char *GRAPE_AP_PASSWORD = "uva-esp32";
static constexpr const char *GRAPE_AP_IP = "192.168.4.1";
static constexpr uint16_t GRAPE_CONTROL_PORT = 80;
static constexpr uint16_t GRAPE_STREAM_PORT = 81;

esp_err_t grape_network_start();

