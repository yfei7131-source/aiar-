#ifndef ZYD_HALO_BSP_BOARD_CONFIG_H
#define ZYD_HALO_BSP_BOARD_CONFIG_H

#include "halo/hal/hal_types.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    HALO_MCU_UNFROZEN_MOCK = 0,
    HALO_MCU_CANDIDATE_ESP32S3_FH4R2 = 1,
    HALO_MCU_CANDIDATE_ESP32S3_PICO_N8R8 = 2
} halo_mcu_candidate_t;

typedef enum {
    HALO_PACK_PACK142 = 0,
    HALO_PACK_PACK149 = 1,
    HALO_PACK_PACK149_HR = 2,
    HALO_PACK_EXT = 3
} halo_pack_profile_t;

typedef struct {
    const char *profile_name;
    halo_mcu_candidate_t mcu_candidate;
    halo_pack_profile_t pack_profile;
    bool pins_frozen;
    bool hardware_validated;

    uint32_t flash_size_bytes;
    uint32_t psram_size_bytes;
    uint32_t max_ota_slot_bytes;

    /* Configurable battery / thermal parameters (unfrozen hardware candidates). */
    uint16_t base_cell_mah;
    uint16_t base_cell_max_mv;
    uint16_t detach_cell_mah;
    uint16_t detach_cell_max_mv;
    uint16_t sw_low_voltage_cutoff_mv;     /* 3200 mV per WP1 TB5 finding */
    uint16_t sw_recovery_voltage_mv;       /* 3450 mV hysteresis */
    uint16_t cont_power_budget_mw;         /* 545 mW (PACK-142) / 688 mW (PACK-149) */

    int16_t skin_warn_c_x10;               /* 390 = 39.0 C */
    int16_t skin_critical_c_x10;           /* 405 = 40.5 C */
    int16_t skin_shutdown_c_x10;           /* 420 = 42.0 C */
    int16_t cell_charge_max_c_x10;         /* 450 = 45.0 C */
    int16_t cell_discharge_max_c_x10;      /* 550 = 55.0 C */
    int16_t cell_shutdown_c_x10;           /* 600 = 60.0 C */

    /* Pin & I2C maps: MUST remain HALO_PIN_UNASSIGNED until hardware freeze! */
    int16_t gpio_map[HALO_SIG_COUNT];
    int16_t adc_map[HALO_ADC_CH_COUNT];
    uint8_t i2c_addr_tca6408a;
    uint8_t i2c_addr_bmi270;
    uint8_t i2c_addr_tusb320l;
    uint8_t i2c_addr_bq27427_right;
    uint8_t i2c_addr_bq27427_left;
} halo_board_config_t;

void halo_bsp_get_host_mock_config(halo_board_config_t *out);
void halo_bsp_get_candidate_s3fh4r2_pack142_config(halo_board_config_t *out);
void halo_bsp_get_candidate_s3pico_pack149_config(halo_board_config_t *out);
const char *halo_bsp_pack_name(halo_pack_profile_t pack);
bool halo_bsp_is_ready_for_real_hw_flash(const halo_board_config_t *cfg);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_BSP_BOARD_CONFIG_H */
