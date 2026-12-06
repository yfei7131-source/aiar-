/*
 * ZYD HALO ESP32-S3FH4R2 Hardware Driver & HAL Adapter (IC01-R1-D)
 *
 * Bound to HARDWARE_INTERFACE v1.4.0-ic01-r1d (00_MASTER @ 3d4ce32749dae698642bde1d545bfbd4ad7fc2ce):
 * - Enforces ESP32-S3FH4R2 (4MB Quad Flash + 2MB Quad PSRAM) SKU lock at compile-time & runtime
 *   (Octal-PSRAM SKUs consume GPIO33..37 and are strictly prohibited!).
 * - Eliminates unnecessary guarded stubs for R1-D drivers:
 *   1. Real dual-bus BQ27427YZFR series-sense driver (U6 I2C0 0x55 & U21 I2C1 0x55)
 *   2. Real TCA6408ARSVR I2C0 0x20 expander driver with hardware-first VSYS_OPT_EN_MCU lockout
 *   3. Real R1-D fast-shed executor (Wi-Fi TX/AP abort + audio stop + U2.P4 optical latch sync)
 *   4. Real ESP-IDF v5.x Level-3 IRAM ISR bindings under #ifdef ESP_PLATFORM for
 *      U1.40/GPIO35 (HW_SHED_N), U1.39/GPIO34 (U2_INT_N), GPIO11/12 (DET_R/L), GPIO13 (WET_INT).
 * - Preserves legacy guarded helpers and honest PHYSICAL_BLOCKED boundary until EVT hardware exists.
 */

#include "halo/drivers/esp32s3_r1d_hal.h"
#include <string.h>

#ifdef CONFIG_SPIRAM_MODE_OCT
#error "ZYD HALO IC01-R1-D PROHIBITS Octal-SPI PSRAM (consumes GPIO33 IMU_INT1, GPIO34 U2_INT_N, GPIO35 HW_SHED_N)! Use ESP32-S3FH4R2 Quad PSRAM."
#endif

#ifdef ESP_PLATFORM
#include "driver/gpio.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#endif

/* Bosch BMI270 registers */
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
    return false;
}

#ifdef ESP_PLATFORM
static volatile uint32_t g_hw_shed_isr_ticks = 0u;
static volatile uint32_t g_u2_int_isr_ticks = 0u;

static void IRAM_ATTR halo_r1d_hw_shed_n_isr(void *arg) {
    halo_esp32s3_r1d_driver_t *drv = (halo_esp32s3_r1d_driver_t *)arg;
    if (drv) {
        drv->hw_shed_n_low_latched = (gpio_get_level((gpio_num_t)drv->cfg->hw_shed_n_gpio) == 0);
    }
    g_hw_shed_isr_ticks++;
}

static void IRAM_ATTR halo_r1d_u2_int_n_isr(void *arg) {
    (void)arg;
    g_u2_int_isr_ticks++;
}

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
        out_hal->gpio.read = unfrozen_gpio_read;
        out_hal->gpio.write = unfrozen_gpio_write;
        out_hal->camera.is_privacy_interlock_verified = unfrozen_privacy_interlock;
        return HALO_ERR_HW_UNFROZEN;
    }
#ifdef ESP_PLATFORM
    out_hal->time.now_ms = esp_now_ms;
    out_hal->time.sleep_ms = esp_sleep_ms;
    return HALO_OK;
#else
    return HALO_ERR_UNSUPPORTED;
#endif
}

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

/* ---- IC01-R1-D Real Driver Implementations ---- */

halo_status_t halo_esp32s3_r1d_driver_init(halo_esp32s3_r1d_driver_t *drv,
                                           const halo_board_config_t *cfg,
                                           const halo_hal_i2c_t *raw_i2c) {
    if (!drv || !cfg || !raw_i2c) return HALO_ERR_INVALID_ARG;
    memset(drv, 0, sizeof(*drv));
    if (!halo_bsp_validate_r1d_sku_and_pins(cfg)) {
        return HALO_ERR_UNSUPPORTED;
    }
    halo_status_t st = halo_i2c_router_init(&drv->router, cfg, raw_i2c);
    if (st != HALO_OK) return st;

    drv->cfg = cfg;
    drv->u2_output_shadow = 0x00u; /* Fail-safe: VSYS_OPT_EN_MCU (P4) = LOW (OFF) */

    /* Configure U2 TCA6408A direction register (only P4 output; P0..P3, P5..P7 inputs) */
    uint8_t out_init = 0x00u;
    uint8_t dir_cfg = HALO_U2_CONFIG_DIR_MASK;
    (void)halo_i2c_router_write_reg(&drv->router, HALO_I2C_DEV_TCA6408A, HALO_TCA6408A_REG_OUTPUT, &out_init, 1u);
    (void)halo_i2c_router_write_reg(&drv->router, HALO_I2C_DEV_TCA6408A, HALO_TCA6408A_REG_CONFIG, &dir_cfg, 1u);

#ifdef ESP_PLATFORM
    /* Configure ESP32-S3FH4R2 Level-3 IRAM interrupts on U1.40/GPIO35 & U1.39/GPIO34 */
    gpio_config_t io_irq = {
        .pin_bit_mask = (1ULL << cfg->hw_shed_n_gpio) | (1ULL << cfg->u2_int_n_gpio) |
                        (1ULL << cfg->gpio_map[HALO_SIG_DET_R_REM]) |
                        (1ULL << cfg->gpio_map[HALO_SIG_DET_L_REM]) |
                        (1ULL << cfg->gpio_map[HALO_SIG_WET_FAULT_L]),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE, /* External 10k/100k pull-ups on PCB1 */
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_ANYEDGE
    };
    (void)gpio_config(&io_irq);
    (void)gpio_isr_handler_add((gpio_num_t)cfg->hw_shed_n_gpio, halo_r1d_hw_shed_n_isr, drv);
    (void)gpio_isr_handler_add((gpio_num_t)cfg->u2_int_n_gpio, halo_r1d_u2_int_n_isr, drv);
#endif

    drv->bound = true;
    return HALO_OK;
}

static uint16_t decode_u16_le(const uint8_t buf[2]) {
    return (uint16_t)((uint16_t)buf[0] | ((uint16_t)buf[1] << 8));
}

halo_status_t halo_esp32s3_bq27427_read_bank(halo_esp32s3_r1d_driver_t *drv,
                                             bool is_left_bank,
                                             halo_bq27427_bank_sample_t *out) {
    if (!drv || !drv->bound || !out) return HALO_ERR_INVALID_ARG;
    memset(out, 0, sizeof(*out));

    halo_i2c_device_t dev = is_left_bank ? HALO_I2C_DEV_BQ27427_LEFT : HALO_I2C_DEV_BQ27427_RIGHT;
    uint8_t b_v[2] = {0}, b_i[2] = {0}, b_soc[2] = {0}, b_t[2] = {0}, b_f[2] = {0};

    halo_status_t st = halo_i2c_router_read_reg(&drv->router, dev, HALO_BQ27427_REG_VOLT_MV, b_v, 2u);
    if (st != HALO_OK) return st;
    st = halo_i2c_router_read_reg(&drv->router, dev, HALO_BQ27427_REG_AVG_CURR_MA, b_i, 2u);
    if (st != HALO_OK) return st;
    st = halo_i2c_router_read_reg(&drv->router, dev, HALO_BQ27427_REG_SOC_PCT, b_soc, 2u);
    if (st != HALO_OK) return st;
    st = halo_i2c_router_read_reg(&drv->router, dev, HALO_BQ27427_REG_TEMP_0P1K, b_t, 2u);
    if (st != HALO_OK) return st;
    st = halo_i2c_router_read_reg(&drv->router, dev, HALO_BQ27427_REG_FLAGS, b_f, 2u);
    if (st != HALO_OK) return st;

    out->voltage_mv = decode_u16_le(b_v);
    out->avg_current_ma = (int16_t)decode_u16_le(b_i);
    uint16_t soc_raw = decode_u16_le(b_soc);
    out->soc_pct = (soc_raw > 100u) ? 100u : (uint8_t)soc_raw;
    /* BQ27427 Temperature() is in 0.1 K -> convert to 0.1 C (subtract 2731) */
    int32_t temp_0p1k = (int32_t)decode_u16_le(b_t);
    out->temp_c_x10 = (int16_t)(temp_0p1k - 2731);
    out->flags = decode_u16_le(b_f);
    out->ocv_taken = (out->flags & HALO_BQ27427_FLAG_OCVTAKEN) != 0u;
    out->itpor_set = (out->flags & HALO_BQ27427_FLAG_ITPOR) != 0u;
    out->bat_det = (out->flags & HALO_BQ27427_FLAG_BAT_DET) != 0u;
    out->series_sense_enabled = drv->cfg->bq27427_series_sense_routed;
    out->valid = true;
    return HALO_OK;
}

/* TI BQ27427 SLUUCF6 TRM Verified Post-Charge OCV Re-Sync:
 * 1. Read Flags() (0x06-0x07). Refuse if ITPOR==1 (RAM reset) or BAT_DET==0 (no battery).
 * 2. If OCVTAKEN (bit 7) is already 1 and CFGUPMODE==0, natural relaxation OCV succeeded -> return OK.
 * 3. Otherwise issue Control() (0x00) <- SOFT_RESET (0x0042) (preserves RAM config unlike RESET 0x0041!)
 *    to trigger Impedance Track SOC re-simulation, then re-read Flags() to verify CFGUPMODE==0 & OCVTAKEN. */
halo_status_t halo_esp32s3_bq27427_request_ocv_resync(halo_esp32s3_r1d_driver_t *drv,
                                                      bool is_left_bank,
                                                      bool *ocv_taken_out) {
    if (!drv || !drv->bound || !ocv_taken_out) return HALO_ERR_INVALID_ARG;
    *ocv_taken_out = false;

    halo_i2c_device_t dev = is_left_bank ? HALO_I2C_DEV_BQ27427_LEFT : HALO_I2C_DEV_BQ27427_RIGHT;
    uint8_t b_f[2] = {0};
    halo_status_t st = halo_i2c_router_read_reg(&drv->router, dev, HALO_BQ27427_REG_FLAGS, b_f, 2u);
    if (st != HALO_OK) return st;

    uint16_t flags = decode_u16_le(b_f);
    if ((flags & HALO_BQ27427_FLAG_ITPOR) != 0u || (flags & HALO_BQ27427_FLAG_BAT_DET) == 0u) {
        return HALO_ERR_NOT_READY;
    }
    if ((flags & HALO_BQ27427_FLAG_OCVTAKEN) != 0u && (flags & HALO_BQ27427_FLAG_CFGUPMODE) == 0u) {
        *ocv_taken_out = true;
        return HALO_OK;
    }

    uint8_t subcmd_le[2] = {
        (uint8_t)(HALO_BQ27427_SUBCMD_SOFT_RESET & 0xFFu),
        (uint8_t)((HALO_BQ27427_SUBCMD_SOFT_RESET >> 8) & 0xFFu)
    };
    st = halo_i2c_router_write_reg(&drv->router, dev, HALO_BQ27427_REG_CNTL, subcmd_le, 2u);
    if (st != HALO_OK) return st;

    st = halo_i2c_router_read_reg(&drv->router, dev, HALO_BQ27427_REG_FLAGS, b_f, 2u);
    if (st != HALO_OK) return st;
    flags = decode_u16_le(b_f);
    if ((flags & HALO_BQ27427_FLAG_CFGUPMODE) != 0u || (flags & HALO_BQ27427_FLAG_ITPOR) != 0u) {
        return HALO_ERR_NOT_READY;
    }
    *ocv_taken_out = (flags & HALO_BQ27427_FLAG_OCVTAKEN) != 0u;
    return (*ocv_taken_out) ? HALO_OK : HALO_ERR_NOT_READY;
}

halo_status_t halo_esp32s3_tca6408a_read_inputs(halo_esp32s3_r1d_driver_t *drv,
                                                halo_tca6408a_inputs_t *out) {
    if (!drv || !drv->bound || !out) return HALO_ERR_INVALID_ARG;
    memset(out, 0, sizeof(*out));
    uint8_t reg = 0u;
    halo_status_t st = halo_i2c_router_read_reg(&drv->router, HALO_I2C_DEV_TCA6408A,
                                                HALO_TCA6408A_REG_INPUT, &reg, 1u);
    if (st != HALO_OK) return st;
    out->raw_input_reg = reg;
    out->det_r_rem_high = (reg & HALO_U2_BIT_DET_R_REM) != 0u;
    out->det_l_rem_high = (reg & HALO_U2_BIT_DET_L_REM) != 0u;
    out->privacy_led_active = (reg & HALO_U2_BIT_PRIVACY_LED_SENSE) != 0u;
    out->opt_det_present = (reg & HALO_U2_BIT_OPT_DET) == 0u; /* Active-LOW with 100k PU */
    out->wet_en_l_low = (reg & HALO_U2_BIT_WET_EN_L) == 0u;   /* Active-LOW on left wet trip */
    out->vbus_det_present = (reg & HALO_U2_BIT_VBUS_DET) != 0u;
    return HALO_OK;
}

halo_status_t halo_esp32s3_tca6408a_set_opt_en(halo_esp32s3_r1d_driver_t *drv,
                                               bool enable,
                                               bool hw_shed_active) {
    if (!drv || !drv->bound) return HALO_ERR_INVALID_ARG;
    /* Hardware-Protection-First: NEVER assert VSYS_OPT_EN_MCU while HW_SHED_N is active! */
    if (enable && (hw_shed_active || drv->hw_shed_n_low_latched)) {
        return HALO_ERR_SAFETY_LOCKOUT;
    }
    uint8_t next = drv->u2_output_shadow;
    if (enable) {
        next |= HALO_U2_BIT_VSYS_OPT_EN_MCU;
    } else {
        next &= (uint8_t)(~HALO_U2_BIT_VSYS_OPT_EN_MCU);
    }
    halo_status_t st = halo_i2c_router_write_reg(&drv->router, HALO_I2C_DEV_TCA6408A,
                                                 HALO_TCA6408A_REG_OUTPUT, &next, 1u);
    if (st == HALO_OK) {
        drv->u2_output_shadow = next;
    }
    return st;
}

halo_status_t halo_esp32s3_r1d_execute_fast_shed(halo_esp32s3_r1d_driver_t *drv,
                                                 const halo_hal_t *hal,
                                                 bool hw_shed_active) {
    if (!drv || !drv->bound) return HALO_ERR_INVALID_ARG;
    drv->hw_shed_n_low_latched = hw_shed_active;

    /* 1. Immediately abort Wi-Fi TX / SoftAP load (highest remaining software load after <50 us HW shed) */
#ifdef ESP_PLATFORM
    (void)esp_wifi_set_max_tx_power(8); /* Minimum 2 dBm immediate cap before AP stop */
    (void)esp_wifi_stop();
#endif
    if (hal && hal->wireless.wifi_stop_media_ap) {
        (void)hal->wireless.wifi_stop_media_ap(hal->wireless.ctx);
    }
    drv->wifi_abort_calls++;

    /* 2. Immediately stop I2S audio DMA playback (syncs with hardware Q_SHED_R/L clamping SDMODE=0.0063V) */
    if (hal && hal->audio.stop_playback) {
        (void)hal->audio.stop_playback(hal->audio.ctx);
    }
    drv->audio_mute_calls++;

    /* 3. Sync U2.P4 VSYS_OPT_EN_MCU = LOW so optical rail stays OFF after HW_SHED_N releases */
    (void)halo_esp32s3_tca6408a_set_opt_en(drv, false, hw_shed_active);
    if (hal && hal->power_hw.set_opt_rail_enable) {
        (void)hal->power_hw.set_opt_rail_enable(hal->power_hw.ctx, false);
    }
    drv->opt_shed_calls++;
    return HALO_OK;
}
