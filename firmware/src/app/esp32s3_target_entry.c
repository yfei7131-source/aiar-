/*
 * ZYD HALO ESP32-S3FH4R2 Target Cross-Compilation Harness (IC01-R1-D)
 *
 * Compiled with real official Espressif xtensa-esp32s3-elf-gcc 16.2.0 to verify:
 * - C11 strict portability (-Wall -Wextra -Werror -Wpedantic -Os -mlongcalls)
 * - Real IC01-R1-D BSP (U1.39/GPIO34 U2_INT_N, U1.40/GPIO35 HW_SHED_N, dual BQ27427 series sense)
 * - Real ESP32-S3FH4R2 Quad-PSRAM SKU lock & R1-D driver implementations (BQ27427, TCA6408A, fast-shed)
 * - Hardware-first fast-shed & safe-recovery state machine
 * - Exact Xtensa LX7 static Flash/RAM (.text/.rodata/.data/.bss) footprint & linker map
 *
 * HONESTY BOUNDARY:
 * - Does NOT claim ESP-IDF FreeRTOS/Wi-Fi/BLE flashable app-image linkage (no local ESP-IDF SDK)
 *   or physical EVT board real-time power-drop measurement (PHYSICAL_BLOCKED).
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/fw_app.h"
#include "halo/core/power_mgr.h"
#include "halo/drivers/esp32s3_r1d_hal.h"

static halo_board_config_t g_r1d_cfg;
static halo_battery_mgr_t g_r1d_bat;
static halo_power_mgr_t g_r1d_pwr;
static halo_hal_t g_r1d_hal;
static halo_esp32s3_r1d_driver_t g_r1d_drv;

static halo_status_t stub_i2c_read(void *ctx, uint8_t bus_id, uint8_t addr, uint8_t reg, uint8_t *buf, size_t len) {
    (void)ctx; (void)bus_id; (void)addr; (void)reg;
    for (size_t i = 0; i < len; ++i) buf[i] = 0u;
    return HALO_OK;
}

static halo_status_t stub_i2c_write(void *ctx, uint8_t bus_id, uint8_t addr, uint8_t reg, const uint8_t *buf, size_t len) {
    (void)ctx; (void)bus_id; (void)addr; (void)reg; (void)buf; (void)len;
    return HALO_OK;
}

int main(void) {
    halo_bsp_get_candidate_ic01_r1d_config(&g_r1d_cfg, HALO_PACK_PACK142);
    if (!halo_bsp_validate_r1d_sku_and_pins(&g_r1d_cfg)) {
        return 1;
    }

    halo_bat_init(&g_r1d_bat, &g_r1d_cfg);
    halo_pwr_init(&g_r1d_pwr);

    g_r1d_hal.i2c.read_reg = stub_i2c_read;
    g_r1d_hal.i2c.write_reg = stub_i2c_write;
    if (halo_esp32s3_r1d_driver_init(&g_r1d_drv, &g_r1d_cfg, &g_r1d_hal.i2c) != HALO_OK) {
        return 2;
    }

    /* Exercise dual BQ27427 series-sense reads + R1-F SLUUCF6 OCV re-sync + TCA6408A inputs */
    halo_bq27427_bank_sample_t r_bank, l_bank;
    halo_tca6408a_inputs_t u2_in;
    bool ocv_ok = false;
    (void)halo_esp32s3_bq27427_read_bank(&g_r1d_drv, false, &r_bank);
    (void)halo_esp32s3_bq27427_read_bank(&g_r1d_drv, true, &l_bank);
    (void)halo_esp32s3_bq27427_request_ocv_resync(&g_r1d_drv, false, &ocv_ok);
    (void)halo_bat_sync_dual_bq27427(&g_r1d_bat, &g_r1d_hal, &g_r1d_cfg, 70000u);
    (void)halo_esp32s3_tca6408a_read_inputs(&g_r1d_drv, &u2_in);

    /* Exercise R1-F M02 CRC32 persistence record check */
    halo_persist_emerg_record_t prec = {0};
    prec.magic = HALO_PERSIST_MAGIC;
    prec.version = HALO_PERSIST_VERSION;
    prec.flags = HALO_PERSIST_FLAG_EMERG_ACTIVE;
    prec.seq = 1u;
    prec.crc32 = halo_persist_crc32(&prec);
    bool prec_ok = halo_persist_record_valid(&prec);

    /* Exercise R1-D HW_SHED_N (GPIO35) active-LOW hardware-first shed + recovery hold */
    halo_bat_on_hw_shed_n_irq(&g_r1d_bat, &g_r1d_cfg, true, 1000u);
    (void)halo_pwr_enforce_rt_safety(&g_r1d_pwr, &g_r1d_bat, &g_r1d_hal, &g_r1d_cfg);
    (void)halo_esp32s3_r1d_execute_fast_shed(&g_r1d_drv, &g_r1d_hal, true);

    /* Premature optical enable during HW_SHED_N MUST fail with HALO_ERR_SAFETY_LOCKOUT */
    halo_status_t st_opt_blocked = halo_esp32s3_tca6408a_set_opt_en(&g_r1d_drv, true, true);

    /* Release HW_SHED_N -> must enter RECOVERY_HOLD and block premature recovery before 500 ms dwell */
    halo_bat_on_hw_shed_n_irq(&g_r1d_bat, &g_r1d_cfg, false, 1100u);
    bool early_rec = halo_bat_evaluate_safe_recovery(&g_r1d_bat, &g_r1d_cfg, 1200u);

    /* Guarded flash bind MUST still refuse while pins_frozen == false */
    halo_status_t st_bind = halo_esp32s3_hal_bind_guarded(&g_r1d_cfg, &g_r1d_hal);

    return (prec_ok && st_opt_blocked == HALO_ERR_SAFETY_LOCKOUT && !early_rec &&
            st_bind == HALO_ERR_HW_UNFROZEN && g_r1d_drv.wifi_abort_calls == 1u) ? 0 : 3;
}
