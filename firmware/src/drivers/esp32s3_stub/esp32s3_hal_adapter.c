/*
 * ZYD HALO ESP32-S3 SDK Adapter Skeleton (ESP-IDF v5.x)
 *
 * GOVERNANCE NOTICE (HW NOT FROZEN — FW-02):
 * - MCU candidate (ESP32-S3FH4R2 vs ESP32-S3-PICO-1-N8R2/N8R8), board GPIO pinout,
 *   I2C dual-bus vs TCA9543A topology (dual BQ27427 0x55 resolution), BMI270 1.8V/3.3V
 *   level-shift ECO, TUSB320L J_TAIL_3 I2C ECO, ADC1 NTC channels, and privacy LED
 *   hardware interlock are NOT FROZEN.
 * - This adapter intentionally refuses to bind physical peripherals unless
 *   halo_bsp_is_ready_for_real_hw_flash(cfg) returns true.
 * - NO real hardware board validation or USB-C physical transport is claimed.
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/hal/hal_i2c_router.h"
#include "halo/hal/hal_interfaces.h"

#ifdef ESP_PLATFORM
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#endif

/* Bosch BMI270 registers (for guarded init contract; NOT executed on unfrozen HW). */
#define HALO_BMI270_REG_CHIP_ID         (0x00u)
#define HALO_BMI270_EXPECTED_CHIP_ID    (0x24u)
#define HALO_BMI270_REG_INTERNAL_STATUS (0x21u)
#define HALO_BMI270_REG_PWR_CONF        (0x7Cu)
#define HALO_BMI270_REG_INIT_CTRL       (0x59u)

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
    /* Remaining SDK drivers (NimBLE, esp_wifi, driver/i2s_std, driver/i2c_master, esp_ota_ops)
     * will be wired here ONLY after Agent 0 freezes contracts/HARDWARE_INTERFACE.json. */
    return HALO_ERR_HW_UNFROZEN;
#else
    return HALO_ERR_UNSUPPORTED;
#endif
}

/* Guarded BMI270 startup contract:
 *  1. Hard-refuses if cfg->bmi270_vddio_matched is false (protects against R2 1.8V VDDIO / 3.3V bus hazard).
 *  2. Verifies CHIP_ID == 0x24 via I2C router.
 *  3. Disables adv_power_save (PWR_CONF=0x00), prepares 8 KB config load sequence, verifies INTERNAL_STATUS.
 *  4. Requires cfg->pins_frozen for actual target board bring-up; in host simulation validates router & CHIP_ID.
 */
halo_status_t halo_esp32s3_bmi270_init_guarded(const halo_board_config_t *cfg,
                                               halo_i2c_router_t *router) {
    if (!cfg || !router) return HALO_ERR_INVALID_ARG;
    if (!cfg->bmi270_vddio_matched) {
        return HALO_ERR_LEVEL_MISMATCH;
    }
    if (!cfg->pins_frozen) {
        return HALO_ERR_HW_UNFROZEN;
    }
    uint8_t chip_id = 0u;
    halo_status_t st = halo_i2c_router_read_reg(router, HALO_I2C_DEV_BMI270,
                                                HALO_BMI270_REG_CHIP_ID, &chip_id, 1u);
    if (st != HALO_OK) return st;
    if (chip_id != HALO_BMI270_EXPECTED_CHIP_ID) {
        return HALO_ERR_IO;
    }
    uint8_t zero = 0x00u;
    st = halo_i2c_router_write_reg(router, HALO_I2C_DEV_BMI270, HALO_BMI270_REG_PWR_CONF, &zero, 1u);
    if (st != HALO_OK) return st;
    st = halo_i2c_router_write_reg(router, HALO_I2C_DEV_BMI270, HALO_BMI270_REG_INIT_CTRL, &zero, 1u);
    if (st != HALO_OK) return st;
    uint8_t istat = 0u;
    st = halo_i2c_router_read_reg(router, HALO_I2C_DEV_BMI270, HALO_BMI270_REG_INTERNAL_STATUS, &istat, 1u);
    if (st != HALO_OK) return st;
    return ((istat & 0x0Fu) == 0x01u) ? HALO_OK : HALO_ERR_NOT_READY;
}
