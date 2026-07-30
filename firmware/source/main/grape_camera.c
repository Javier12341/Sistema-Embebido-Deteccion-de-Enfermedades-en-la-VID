#include "grape_camera.h"

#include "bsp/esp-bsp.h"
#include "esp_cam_sensor_xclk.h"
#include "esp_check.h"
#include "esp_video_init.h"

#define GRAPE_CAMERA_XCLK_HZ (20000000U)
#define GRAPE_CAMERA_LEDC_CHANNEL CONFIG_BSP_CAMERA_XCLK_LEDC_CH

static const char *TAG = "grape_camera";
static esp_cam_sensor_xclk_handle_t camera_xclk_handle;

esp_err_t grape_camera_start(void)
{
    ESP_RETURN_ON_ERROR(bsp_i2c_init(), TAG, "Camera I2C init failed");

    esp_cam_sensor_xclk_config_t xclk_config = {
        .ledc_cfg = {
            .timer = LEDC_TIMER_1,
            .clk_cfg = LEDC_AUTO_CLK,
            .channel = GRAPE_CAMERA_LEDC_CHANNEL,
            .xclk_freq_hz = GRAPE_CAMERA_XCLK_HZ,
            .xclk_pin = BSP_CAMERA_GPIO_XCLK,
        },
    };

    ESP_RETURN_ON_ERROR(
        esp_cam_sensor_xclk_allocate(ESP_CAM_SENSOR_XCLK_LEDC, &camera_xclk_handle),
        TAG,
        "Camera XCLK allocation failed");

    esp_err_t result = esp_cam_sensor_xclk_start(camera_xclk_handle, &xclk_config);
    if (result != ESP_OK) {
        esp_cam_sensor_xclk_free(camera_xclk_handle);
        camera_xclk_handle = NULL;
        return result;
    }

    const esp_video_init_dvp_config_t dvp_config = {
        .sccb_config = {
            .init_sccb = false,
            .i2c_handle = bsp_i2c_get_handle(),
            .freq = 400000,
        },
        .reset_pin = BSP_CAMERA_RST,
        .pwdn_pin = -1,
        .dvp_pin = {
            .data_width = 8,
            .data_io = {
                BSP_CAMERA_D0,
                BSP_CAMERA_D1,
                BSP_CAMERA_D2,
                BSP_CAMERA_D3,
                BSP_CAMERA_D4,
                BSP_CAMERA_D5,
                BSP_CAMERA_D6,
                BSP_CAMERA_D7,
            },
            .vsync_io = BSP_CAMERA_VSYNC,
            .de_io = BSP_CAMERA_HSYNC,
            .pclk_io = BSP_CAMERA_PCLK,
            .xclk_io = BSP_CAMERA_GPIO_XCLK,
        },
        .xclk_freq = GRAPE_CAMERA_XCLK_HZ,
    };
    const esp_video_init_config_t camera_config = {
        .dvp = &dvp_config,
    };

    result = esp_video_init(&camera_config);
    if (result != ESP_OK) {
        esp_cam_sensor_xclk_stop(camera_xclk_handle);
        esp_cam_sensor_xclk_free(camera_xclk_handle);
        camera_xclk_handle = NULL;
        return result;
    }

    ESP_LOGI(TAG, "OV2640 XCLK configured at %u Hz", GRAPE_CAMERA_XCLK_HZ);
    return ESP_OK;
}
