/*
 * ZYD HALO ESP32-S3 Bare-Core Target Cross-Compilation Harness (IC01-R1-C)
 *
 * GOVERNANCE HONESTY NOTICE:
 * - Compiled with real Espressif xtensa-esp32s3-elf-gcc to verify C11 portability,
 *   ABI/instruction generation, strict -Werror cleanliness, and static RAM/Flash footprint
 *   of the ZYD HALO firmware core + BSP + 4-battery real-time safety engine on Xtensa LX7.
 * - Does NOT claim ESP-IDF FreeRTOS/Wi-Fi/BLE app-image linkage or physical EVT board execution
 *   (both remain explicitly marked BLOCKED until SNAP-1 hardware freeze & physical board arrival).
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/fw_app.h"
#include "halo/core/power_mgr.h"
#include "halo/hal/hal_i2c_router.h"

extern halo_status_t halo_esp32s3_hal_bind_guarded(const halo_board_config_t *cfg, halo_hal_t *out_hal);
extern halo_status_t halo_esp32s3_bmi270_init_guarded(const halo_board_config_t *cfg,
                                                      halo_i2c_router_t *router);

static halo_board_config_t g_target_cfg;
static halo_battery_mgr_t g_target_bat;
static halo_power_mgr_t g_target_pwr;
static halo_hal_t g_target_hal;
static halo_i2c_router_t g_target_router;

int main(void) {
    halo_bsp_get_candidate_ic01_r1c_unfrozen_config(&g_target_cfg, HALO_PACK_PACK142);
    halo_bat_init(&g_target_bat, &g_target_cfg);
    halo_pwr_init(&g_target_pwr);

    /* Exercise deterministic O(1) IRQ shedding paths (3-cell, 2-cell, 1-cell, wet). */
    halo_bat_on_rt_gpio_irq(&g_target_bat, &g_target_cfg, false, true, false);
    (void)halo_pwr_enforce_rt_safety(&g_target_pwr, &g_target_bat, &g_target_hal, &g_target_cfg);

    halo_bat_on_rt_gpio_irq(&g_target_bat, &g_target_cfg, false, false, false);
    (void)halo_pwr_enforce_rt_safety(&g_target_pwr, &g_target_bat, &g_target_hal, &g_target_cfg);

    halo_bat_on_comm_or_sensor_fault(&g_target_bat, &g_target_cfg, HALO_RT_TRIG_ADC_SENSOR_FAULT);
    (void)halo_pwr_enforce_rt_safety(&g_target_pwr, &g_target_bat, &g_target_hal, &g_target_cfg);

    /* Guarded hardware bind MUST refuse while pins_frozen == false / D01..D02 open. */
    halo_status_t st_bind = halo_esp32s3_hal_bind_guarded(&g_target_cfg, &g_target_hal);
    halo_status_t st_imu = halo_esp32s3_bmi270_init_guarded(&g_target_cfg, &g_target_router);

    return (st_bind == HALO_ERR_HW_UNFROZEN && st_imu == HALO_ERR_HW_UNFROZEN &&
            g_target_pwr.emergency_shutdown_initiated) ? 0 : 1;
}
