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

    cfg->adc_vbat_div_top_kohm = 1000u;
    cfg->adc_vbat_div_bot_kohm = 1000u;
    cfg->skin_ntc_pullup_ohm = 10000u;
    cfg->skin_ntc_r25_ohm = 10000u;
    cfg->skin_ntc_beta_k = 3380u;
    cfg->cell_adc_vbat_routed = false;
    cfg->skin_ntc_routed = false;
    cfg->charger_stat_ce_routed = false;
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
    out->cell_adc_vbat_routed = true;
    out->skin_ntc_routed = true;
    out->charger_stat_ce_routed = true; /* Host mock simulates per-cell charge gating */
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

/* Models 00_MASTER IC01-R1 candidate (ab28e60cec9fb773c69b2308f06a00530b010cae, STILL REWORK/NOT SNAP-1):
 * - ECO-R1-01..04: Dual I2C0 (2.2k PU) + I2C1 (4.7k PU), BMI270 3V3, TUSB320L standalone UFP
 * - ECO-R1-05: 4x 1M/1M+100nF ADC1 cell dividers + 2x 10k+NCP15XH103F03RC skin NTCs staged in netlist
 * - D09-FW-01: 4x BQ25170 STAT/CE remain unwired (charger_stat_ce_routed = false)
 * - REWORK blockers (M01..M08): placeholder IC pins, inverted RB521CM, open BAT_RR_N, missing GPIO0 ->
 *   pins_frozen & hardware_validated & skin_ntc_valid_mask MUST remain false / 0x00 until SNAP-1 & EVT! */
void halo_bsp_get_candidate_ic01_r1_unfrozen_config(halo_board_config_t *out) {
    if (!out) return;
    halo_bsp_get_candidate_r6r3_eco_unfrozen_config(out);
    out->profile_name = "A0_CANDIDATE_IC01_R1_AB28E60_UNFROZEN";
    out->adc_vbat_div_top_kohm = 1000u;
    out->adc_vbat_div_bot_kohm = 1000u;
    out->skin_ntc_pullup_ohm = 10000u;
    out->skin_ntc_r25_ohm = 10000u;
    out->skin_ntc_beta_k = 3380u;
    out->cell_adc_vbat_routed = true;
    out->skin_ntc_routed = true;
    out->charger_stat_ce_routed = false;
    out->skin_ntc_valid_mask = 0x00u; /* Uncalibrated & missing PCB1 filter caps (FW02-R1-M07) */
    out->pins_frozen = false;
    out->hardware_validated = false;
    out->usbc_physical_transport_verified = false;
}

uint16_t halo_bsp_adc_mv_to_vbat_mv(uint16_t adc_mv, const halo_board_config_t *cfg) {
    uint32_t top = (cfg && cfg->adc_vbat_div_bot_kohm > 0u) ? (uint32_t)cfg->adc_vbat_div_top_kohm : 1000u;
    uint32_t bot = (cfg && cfg->adc_vbat_div_bot_kohm > 0u) ? (uint32_t)cfg->adc_vbat_div_bot_kohm : 1000u;
    uint32_t vbat = ((uint32_t)adc_mv * (top + bot) + (bot / 2u)) / bot;
    return (vbat > 65535u) ? 65535u : (uint16_t)vbat;
}

/* Ratiometric NCP15XH103F03RC (R25=10k, B=3380K) with 10k pull-up to VDD:
 * ratio_x10000 = adc_mv * 10000 / vdd_mv (monotonically decreasing with rising temperature). */
bool halo_bsp_skin_ntc_mv_to_c_x10(uint16_t adc_mv, uint16_t vdd_mv, const halo_board_config_t *cfg,
                                   int16_t *temp_c_x10_out) {
    static const uint16_t k_ratio_x10000[16] = {
        8187u, 7805u, 7384u, 6932u, 6458u, 5971u, 5482u, 5000u,
        4534u, 4091u, 3675u, 3290u, 2938u, 2618u, 2331u, 2073u
    };
    static const int16_t k_temp_c_x10[16] = {
        -100, -50, 0, 50, 100, 150, 200, 250,
         300, 350, 400, 450, 500, 550, 600, 650
    };
    (void)cfg;
    if (!temp_c_x10_out || vdd_mv == 0u || adc_mv == 0u || adc_mv >= vdd_mv) {
        return false;
    }
    uint32_t r = ((uint32_t)adc_mv * 10000u + (vdd_mv / 2u)) / (uint32_t)vdd_mv;
    if (r >= k_ratio_x10000[0]) {
        *temp_c_x10_out = k_temp_c_x10[0];
        return true;
    }
    if (r <= k_ratio_x10000[15]) {
        *temp_c_x10_out = k_temp_c_x10[15];
        return true;
    }
    for (size_t i = 0; i < 15u; ++i) {
        if (r <= k_ratio_x10000[i] && r >= k_ratio_x10000[i + 1u]) {
            uint32_t span = (uint32_t)(k_ratio_x10000[i] - k_ratio_x10000[i + 1u]);
            uint32_t delta = (uint32_t)(k_ratio_x10000[i] - r);
            int32_t t = (int32_t)k_temp_c_x10[i] +
                        (int32_t)((delta * 50u + (span / 2u)) / span);
            *temp_c_x10_out = (int16_t)t;
            return true;
        }
    }
    return false;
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
