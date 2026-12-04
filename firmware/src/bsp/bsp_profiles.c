#include "halo/bsp/bsp_board_config.h"
#include <string.h>

static void init_common_unfrozen_defaults(halo_board_config_t *cfg) {
    memset(cfg, 0, sizeof(*cfg));
    cfg->pins_frozen = false;
    cfg->hardware_validated = false;
    cfg->sw_low_voltage_cutoff_mv = 3200u; /* WP1 TB5 finding: keeps ESP32-S3 >= 3.095V > 3.00V */
    cfg->sw_recovery_voltage_mv = 3450u;
    cfg->skin_warn_c_x10 = 390;            /* 39.0 C warning / derate */
    cfg->skin_critical_c_x10 = 405;        /* 40.5 C critical throttle (41 C D05 target) */
    cfg->skin_shutdown_c_x10 = 420;        /* 42.0 C protective fault shutdown */
    cfg->cell_charge_max_c_x10 = 450;      /* 45.0 C JEITA charge limit */
    cfg->cell_discharge_max_c_x10 = 550;   /* 55.0 C discharge throttle */
    cfg->cell_shutdown_c_x10 = 600;        /* 60.0 C cell thermal fault */

    for (size_t i = 0; i < HALO_SIG_COUNT; ++i) {
        cfg->gpio_map[i] = HALO_PIN_UNASSIGNED;
    }
    for (size_t i = 0; i < HALO_ADC_CH_COUNT; ++i) {
        cfg->adc_map[i] = HALO_PIN_UNASSIGNED;
    }
    /* All I2C addresses remain unconfirmed until hardware schematic freeze. */
    cfg->i2c_addr_tca6408a = HALO_I2C_ADDR_UNCONFIRMED;
    cfg->i2c_addr_bmi270 = HALO_I2C_ADDR_UNCONFIRMED;
    cfg->i2c_addr_tusb320l = HALO_I2C_ADDR_UNCONFIRMED;
    cfg->i2c_addr_bq27427_right = HALO_I2C_ADDR_UNCONFIRMED;
    cfg->i2c_addr_bq27427_left = HALO_I2C_ADDR_UNCONFIRMED;
}

void halo_bsp_get_host_mock_config(halo_board_config_t *out) {
    if (!out) return;
    init_common_unfrozen_defaults(out);
    out->profile_name = "A0_UNFROZEN_MOCK_CANDIDATE";
    out->mcu_candidate = HALO_MCU_UNFROZEN_MOCK;
    out->pack_profile = HALO_PACK_PACK142;
    out->flash_size_bytes = 4u * 1024u * 1024u;
    out->psram_size_bytes = 2u * 1024u * 1024u;
    out->max_ota_slot_bytes = 1572864u; /* Conservative 1.5 MiB for 4MB dual-OTA */
    out->base_cell_mah = 40u;
    out->base_cell_max_mv = 4200u;
    out->detach_cell_mah = 31u;
    out->detach_cell_max_mv = 4350u;
    out->cont_power_budget_mw = 545u;
}

void halo_bsp_get_candidate_s3fh4r2_pack142_config(halo_board_config_t *out) {
    if (!out) return;
    halo_bsp_get_host_mock_config(out);
    out->profile_name = "A0_CANDIDATE_ESP32S3FH4R2_PACK142_UNFROZEN";
    out->mcu_candidate = HALO_MCU_CANDIDATE_ESP32S3_FH4R2;
    out->pack_profile = HALO_PACK_PACK142;
    out->pins_frozen = false;
    out->hardware_validated = false;
}

void halo_bsp_get_candidate_s3pico_pack149_config(halo_board_config_t *out) {
    if (!out) return;
    init_common_unfrozen_defaults(out);
    out->profile_name = "A0_CANDIDATE_ESP32S3PICO_N8R8_PACK149_UNFROZEN";
    out->mcu_candidate = HALO_MCU_CANDIDATE_ESP32S3_PICO_N8R8;
    out->pack_profile = HALO_PACK_PACK149;
    out->flash_size_bytes = 8u * 1024u * 1024u;
    out->psram_size_bytes = 8u * 1024u * 1024u;
    out->max_ota_slot_bytes = 3145728u; /* 3 MiB per slot on 8MB Flash */
    out->base_cell_mah = 40u;
    out->base_cell_max_mv = 4200u;
    out->detach_cell_mah = 47u;
    out->detach_cell_max_mv = 4350u;
    out->cont_power_budget_mw = 688u;
    out->pins_frozen = false;
    out->hardware_validated = false;
}

const char *halo_bsp_pack_name(halo_pack_profile_t pack) {
    switch (pack) {
        case HALO_PACK_PACK142: return "PACK-142";
        case HALO_PACK_PACK149: return "PACK-149";
        case HALO_PACK_PACK149_HR: return "PACK-149-HR";
        case HALO_PACK_EXT: return "PACK-EXT";
        default: return "PACK-UNKNOWN";
    }
}

bool halo_bsp_is_ready_for_real_hw_flash(const halo_board_config_t *cfg) {
    if (!cfg || !cfg->pins_frozen || !cfg->hardware_validated) {
        return false;
    }
    if (cfg->mcu_candidate == HALO_MCU_UNFROZEN_MOCK) {
        return false;
    }
    for (size_t i = 0; i < HALO_SIG_COUNT; ++i) {
        if (cfg->gpio_map[i] == HALO_PIN_UNASSIGNED) {
            return false;
        }
    }
    return true;
}
