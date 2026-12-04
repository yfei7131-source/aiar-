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
    /* All I2C topology & addresses remain unconfirmed until Agent 0 publishes HARDWARE_INTERFACE.json. */
    cfg->i2c_topology = HALO_I2C_TOPO_UNCONFIRMED;
    cfg->i2c_bus_pcb1 = 0u;
    cfg->i2c_bus_pcb2 = 0u;
    cfg->i2c_mux_addr = HALO_I2C_ADDR_UNCONFIRMED;
    cfg->i2c_addr_tca6408a = HALO_I2C_ADDR_UNCONFIRMED;
    cfg->i2c_addr_bmi270 = HALO_I2C_ADDR_UNCONFIRMED;
    cfg->i2c_addr_tusb320l = HALO_I2C_ADDR_UNCONFIRMED;
    cfg->i2c_addr_bq27427_right = HALO_I2C_ADDR_UNCONFIRMED;
    cfg->i2c_addr_bq27427_left = HALO_I2C_ADDR_UNCONFIRMED;

    cfg->bmi270_vddio_matched = false;
    cfg->usbc_tusb320l_i2c_routed = false;
    cfg->usbc_physical_transport_verified = false;
    cfg->skin_ntc_valid_mask = 0x00u;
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
    out->skin_ntc_valid_mask = 0x03u; /* Host mock exposes simulated skin NTC channels */
    out->usbc_physical_transport_verified = false; /* NEVER claim real USB-C physical verification */
}

void halo_bsp_get_candidate_s3fh4r2_pack142_config(halo_board_config_t *out) {
    if (!out) return;
    init_common_unfrozen_defaults(out);
    out->profile_name = "A0_CANDIDATE_ESP32S3FH4R2_PACK142_UNFROZEN";
    out->mcu_candidate = HALO_MCU_CANDIDATE_ESP32S3_FH4R2;
    out->pack_profile = HALO_PACK_PACK142;
    out->flash_size_bytes = 4u * 1024u * 1024u;
    out->psram_size_bytes = 2u * 1024u * 1024u;
    out->max_ota_slot_bytes = 1572864u;
    out->base_cell_mah = 40u;
    out->base_cell_max_mv = 4200u;
    out->detach_cell_mah = 31u;
    out->detach_cell_max_mv = 4350u;
    out->cont_power_budget_mw = 545u;
    out->pins_frozen = false;
    out->hardware_validated = false;
    out->usbc_physical_transport_verified = false;
}

void halo_bsp_get_candidate_s3pico_n8r2_pack149_config(halo_board_config_t *out) {
    if (!out) return;
    init_common_unfrozen_defaults(out);
    out->profile_name = "A0_CANDIDATE_ESP32S3PICO_N8R2_PACK149_UNFROZEN";
    out->mcu_candidate = HALO_MCU_CANDIDATE_ESP32S3_PICO_N8R2;
    out->pack_profile = HALO_PACK_PACK149;
    out->flash_size_bytes = 8u * 1024u * 1024u;
    out->psram_size_bytes = 2u * 1024u * 1024u;
    out->max_ota_slot_bytes = 3145728u; /* 3 MiB per slot on 8MB Flash */
    out->base_cell_mah = 40u;
    out->base_cell_max_mv = 4200u;
    out->detach_cell_mah = 47u;
    out->detach_cell_max_mv = 4350u;
    out->cont_power_budget_mw = 688u;
    out->pins_frozen = false;
    out->hardware_validated = false;
    out->usbc_physical_transport_verified = false;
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
    out->usbc_physical_transport_verified = false;
}

/* Models 00_MASTER (79af0b6) eco_staging_candidate topology (STILL UNFROZEN / WAIT_SNAP1):
 * - ECO-02: Dual hardware I2C0 (PCB1 U6=0x55, U2=0x20, U3=0x68) + I2C1 (PCB2 U21=0x55)
 * - ECO-03: U3 BMI270 VDDIO moved 1V8 -> 3V3 (bmi270_vddio_matched = true)
 * - ECO-07: U35 TUSB320L GPIO standalone UFP (usbc_tusb320l_i2c_routed = false)
 * - All physical ESP32-S3 QFN-56 pins remain HALO_PIN_UNASSIGNED until SNAP-1 / pre-fab remap. */
void halo_bsp_get_candidate_r6r3_eco_unfrozen_config(halo_board_config_t *out) {
    if (!out) return;
    halo_bsp_get_candidate_s3fh4r2_pack142_config(out);
    out->profile_name = "A0_CANDIDATE_R6R3_ECO_STAGING_UNFROZEN";
    out->i2c_topology = HALO_I2C_TOPO_DUAL_BUS;
    out->i2c_bus_pcb1 = 0u;
    out->i2c_bus_pcb2 = 1u;
    out->i2c_addr_bq27427_right = 0x55u;
    out->i2c_addr_bq27427_left = 0x55u;
    out->i2c_addr_tca6408a = 0x20u;
    out->i2c_addr_bmi270 = 0x68u;
    out->i2c_addr_tusb320l = HALO_I2C_ADDR_UNCONFIRMED;
    out->bmi270_vddio_matched = true;
    out->usbc_tusb320l_i2c_routed = false;
    out->usbc_physical_transport_verified = false;
    out->skin_ntc_valid_mask = 0x00u; /* Skin NTCs not yet routed in eco_staging_candidate */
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

const char *halo_bsp_i2c_topo_name(halo_i2c_topo_t topo) {
    switch (topo) {
        case HALO_I2C_TOPO_DUAL_BUS: return "DUAL_BUS_I2C0_I2C1";
        case HALO_I2C_TOPO_MUX_TCA9543A: return "MUX_TCA9543A";
        case HALO_I2C_TOPO_UNCONFIRMED:
        default: return "UNCONFIRMED";
    }
}

bool halo_bsp_is_ready_for_real_hw_flash(const halo_board_config_t *cfg) {
    if (!cfg || !cfg->pins_frozen || !cfg->hardware_validated) {
        return false;
    }
    if (cfg->mcu_candidate == HALO_MCU_UNFROZEN_MOCK) {
        return false;
    }
    if (cfg->i2c_topology == HALO_I2C_TOPO_UNCONFIRMED) {
        return false;
    }
    if (!cfg->bmi270_vddio_matched) {
        return false;
    }
    if (cfg->i2c_topology == HALO_I2C_TOPO_DUAL_BUS &&
        cfg->i2c_bus_pcb1 == cfg->i2c_bus_pcb2 &&
        cfg->i2c_addr_bq27427_right != HALO_I2C_ADDR_UNCONFIRMED &&
        cfg->i2c_addr_bq27427_right == cfg->i2c_addr_bq27427_left) {
        return false;
    }
    for (size_t i = 0; i < HALO_SIG_COUNT; ++i) {
        if (cfg->gpio_map[i] == HALO_PIN_UNASSIGNED) {
            return false;
        }
    }
    return true;
}
