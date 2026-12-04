/*
 * ZYD HALO ESP32-S3 SDK Adapter Skeleton (ESP-IDF v5.x)
 *
 * GOVERNANCE NOTICE (HW NOT FROZEN):
 * - MCU candidate (ESP32-S3FH4R2 vs ESP32-S3-PICO-1-N8R8), board GPIO pinout,
 *   I2C addresses (including dual BQ27427 0x55 resolution), ADC1 NTC channels,
 *   and privacy LED hardware interlock are NOT FROZEN.
 * - This adapter intentionally refuses to bind physical peripherals unless
 *   halo_bsp_is_ready_for_real_hw_flash(cfg) returns true.
 * - NO real hardware board validation is claimed by this file.
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/hal/hal_interfaces.h"

#ifdef ESP_PLATFORM
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#endif

static halo_status_t unfrozen_gpio_read(void *ctx, halo_gpio_signal_t sig, bool *level_out) {
    (void)ctx; (void)sig; (void)level_out;
    return HALO_ERR_HW_UNFROZEN;
}

static halo_status_t unfrozen_gpio_write(void *ctx, halo_gpio_signal_t sig, bool level) {
    (void)ctx; (void)sig; (void)level;
    return HALO_ERR_HW_UNFROZEN;
}

static bool unfrozen_privacy_interlock(void *ctx) {
    (void)ctx;
    /* MUST ALWAYS return false until real hardware privacy LED interlock is verified. */
    return false;
}

#ifdef ESP_PLATFORM
static uint64_t esp_now_ms(void *ctx) {
    (void)ctx;
    return (uint64_t)(esp_timer_get_time() / 1000LL);
}

static void esp_sleep_ms(void *ctx, uint32_t ms) {
    (void)ctx;
    vTaskDelay(pdMS_TO_TICKS(ms));
}
#endif

halo_status_t halo_esp32s3_hal_bind_guarded(const halo_board_config_t *cfg, halo_hal_t *out_hal) {
    if (!cfg || !out_hal) return HALO_ERR_INVALID_ARG;
    if (!halo_bsp_is_ready_for_real_hw_flash(cfg)) {
        /* Refuse to fabricate pins/registers while hardware is unfrozen. */
        out_hal->gpio.read = unfrozen_gpio_read;
        out_hal->gpio.write = unfrozen_gpio_write;
        out_hal->camera.is_privacy_interlock_verified = unfrozen_privacy_interlock;
        return HALO_ERR_HW_UNFROZEN;
    }
#ifdef ESP_PLATFORM
    out_hal->time.now_ms = esp_now_ms;
    out_hal->time.sleep_ms = esp_sleep_ms;
    /* Remaining SDK drivers (NimBLE, esp_wifi, driver/i2s_std, esp_ota_ops)
     * will be wired here ONLY after Agent 0 freezes HW-DEP-01..HW-DEP-10. */
    return HALO_ERR_HW_UNFROZEN;
#else
    return HALO_ERR_UNSUPPORTED;
#endif
}
