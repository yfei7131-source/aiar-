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

    /* IC01-R1-C Candidate Tiered Safety Limits (UNAPPROVED CANDIDATES — NOT FROZEN!) */
    cfg->power_criteria_frozen = false;
    cfg->enforce_pack142_400mw_always = false;
    cfg->tier4_lowsoc_cap_mw = 400u;     /* Conservative PACK-142 default (rejects 450 mW fail!) */
    cfg->tier3_degraded_cap_mw = 320u;   /* 3-cell candidate ceiling */
    cfg->tier3_shed_budget_us = 2000u;   /* 2.0 ms candidate */
    cfg->tier2_degraded_cap_mw = 220u;   /* 2-cell candidate ceiling */
    cfg->tier2_shed_budget_us = 500u;    /* 0.5 ms candidate (requires HW fast-shed assist!) */
    cfg->tier1_emergency_cap_mw = 120u;  /* 1-cell emergency controlled safe shutdown */

    cfg->boot0_gpio = HALO_PIN_UNASSIGNED;
    cfg->uart0_tx_gpio = HALO_PIN_UNASSIGNED;
    cfg->uart0_rx_gpio = HALO_PIN_UNASSIGNED;
    cfg->i2c0_sda_gpio = HALO_PIN_UNASSIGNED;
    cfg->i2c0_scl_gpio = HALO_PIN_UNASSIGNED;
    cfg->i2c1_sda_gpio = HALO_PIN_UNASSIGNED;
    cfg->i2c1_scl_gpio = HALO_PIN_UNASSIGNED;
    cfg->spi_opt_clk_gpio = HALO_PIN_UNASSIGNED;
    cfg->spi_opt_mosi_gpio = HALO_PIN_UNASSIGNED;
    cfg->spi_opt_cs_l_gpio = HALO_PIN_UNASSIGNED;
    cfg->spi_opt_cs_r_gpio = HALO_PIN_UNASSIGNED;
    cfg->hw_fast_shed_assist_present = false;
    cfg->u2_int_routed_to_mcu = false;
    cfg->tusb320l_gnd_pin10_verified = false;
    cfg->contract_netlist_pin_parity_verified = false;
    cfg->u2_int_n_gpio = HALO_PIN_UNASSIGNED;
    cfg->hw_shed_n_gpio = HALO_PIN_UNASSIGNED;
    cfg->bq27427_series_sense_routed = false;
    cfg->octal_psram_prohibited = false;
    cfg->hw_shed_recovery_dwell_ms = 500u;
    cfg->tier2_hw_assisted_shed_budget_us = 3000u;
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
    out->tier4_lowsoc_cap_mw = 545u; /* PACK-149 4-cell low-SOC candidate (3V3_min=3.028V @ 3.20V) */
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
    out->tier4_lowsoc_cap_mw = 545u; /* PACK-149 4-cell low-SOC candidate (3V3_min=3.028V @ 3.20V) */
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

/* Models 00_MASTER IC01-R1-C candidate (8e0a2cee97a2b8948fa9090ac93d2801814a4d3d, NOT FROZEN / REWORK):
 * - Real QFN-56 physical pins extracted directly from 8e0a2cee PCB1/PCB2/PCB3 native netlists:
 *   GPIO0(Pin5)=BOOT0, ADC1 GPIO1/2/4/7(Pins 6,7,9,12)=4x VBAT 1M/1M+10nF, GPIO5/6(Pins 10,11)=Skin NTC,
 *   GPIO8(Pin13)=SPI_OPT_CS_L, GPIO9/10(Pins 14,15)=I2C0(2.2k PU), GPIO11/12/13(Pins 16,17,18)=DET_R/L+WET_INT,
 *   GPIO17/18(Pins 23,24)=I2C1(4.7k PU), GPIO19/20(Pins 25,26)=USB_DM/DP, GPIO21(Pin27)=BTN_MAIN,
 *   GPIO48/47/33(Pins 36,37,38)=SPI_OPT_CS_R/MOSI/IMU_INT1, GPIO38(Pin43)=SPI_OPT_CLK,
 *   GPIO39..42(Pins 44,45,47,48)=I2S, GPIO43/44(Pins 49,50)=UART0.
 * - PACK-142 400 vs 450 mW audit: REJECTS 450 mW (ngspice 3V3_min=2.900V FAIL); locks conservative
 *   400 mW candidate cap (3V3_min=3.023V nom / 3.057V +30% ESR). ALL thresholds are UNAPPROVED CANDIDATES!
 * - REWORK blockers open on 8e0a2cee:
 *   * FW02-R1C-D01 (CRITICAL): PCB3 U35 TUSB320LAIRWBR Pin 6 (OUT3/INT_N) shorted to GND & Pin 10 (GND) NC!
 *   * FW02-R1C-D02 (CRITICAL): contracts/HARDWARE_INTERFACE.json pin numbers contradict PCB1.net + Pin 38=GPIO33 Octal-PSRAM hazard!
 *   * FW02-R1C-D03 (HIGH): U2_INT_N unconnected to U1 + no hardware fast-shed assist for 0.5 ms 2-cell budget!
 *   Therefore pins_frozen, hardware_validated, tusb320l_gnd_pin10_verified, contract_netlist_pin_parity_verified
 *   ALL remain FALSE so halo_bsp_is_ready_for_real_hw_flash() strictly blocks flashing! */
void halo_bsp_get_candidate_ic01_r1c_unfrozen_config(halo_board_config_t *out, halo_pack_profile_t pack) {
    if (!out) return;
    halo_bsp_get_candidate_ic01_r1_unfrozen_config(out);
    out->pack_profile = pack;
    if (pack == HALO_PACK_PACK149 || pack == HALO_PACK_PACK149_HR) {
        out->profile_name = "A0_CANDIDATE_IC01_R1C_8E0A2CEE_PACK149_UNFROZEN";
        out->detach_cell_mah = 47u;
        out->cont_power_budget_mw = 545u;
        out->tier4_lowsoc_cap_mw = 545u;
        out->enforce_pack142_400mw_always = false;
    } else {
        out->profile_name = "A0_CANDIDATE_IC01_R1C_8E0A2CEE_PACK142_UNFROZEN";
        out->detach_cell_mah = 31u;
        out->cont_power_budget_mw = 400u;     /* Conservative 400 mW candidate (450 mW REJECTED!) */
        out->tier4_lowsoc_cap_mw = 400u;
        out->enforce_pack142_400mw_always = true;
    }
    out->power_criteria_frozen = false;
    out->tier3_degraded_cap_mw = 320u;
    out->tier3_shed_budget_us = 2000u;
    out->tier2_degraded_cap_mw = 220u;
    out->tier2_shed_budget_us = 500u;
    out->tier1_emergency_cap_mw = 120u;

    /* Real verified U1 ESP32-S3FH4R2 QFN-56 GPIOs from 8e0a2cee:PCB1.net */
    out->boot0_gpio = 0;         /* Pin 5  */
    out->uart0_tx_gpio = 43;     /* Pin 49 */
    out->uart0_rx_gpio = 44;     /* Pin 50 */
    out->i2c0_sda_gpio = 9;      /* Pin 14 (PCB1 2.2k PU: U6 0x55, U2 0x20, U3 0x68) */
    out->i2c0_scl_gpio = 10;     /* Pin 15 */
    out->i2c1_sda_gpio = 17;     /* Pin 23 (PCB2 4.7k PU: U21 0x55) */
    out->i2c1_scl_gpio = 18;     /* Pin 24 */
    out->spi_opt_cs_l_gpio = 8;  /* Pin 13 */
    out->spi_opt_cs_r_gpio = 48; /* Pin 36 (GPIO48 / SPICLK_N; 3.3V on FH4R2) */
    out->spi_opt_mosi_gpio = 47; /* Pin 37 (GPIO47 / SPICLK_P; 3.3V on FH4R2) */
    out->spi_opt_clk_gpio = 38;  /* Pin 43 */

    /* Direct MCU GPIO signals from 8e0a2cee:PCB1.net (TCA6408A expanded pins stay UNASSIGNED on MCU) */
    out->gpio_map[HALO_SIG_BTN_MAIN] = 21;     /* Pin 27 (PCB1.net: BTN_MAIN; NOT IMU_INT1!) */
    out->gpio_map[HALO_SIG_DET_R_REM] = 11;    /* Pin 16 (Direct IRQ + U2.P0) */
    out->gpio_map[HALO_SIG_DET_L_REM] = 12;    /* Pin 17 (Direct IRQ + U2.P1) */
    out->gpio_map[HALO_SIG_WET_FAULT_L] = 13;  /* Pin 18 (Shared active-low WET_INT wired-OR; L isolated via U2.P5) */
    out->gpio_map[HALO_SIG_WET_FAULT_R] = 13;  /* Pin 18 (Shared active-low WET_INT wired-OR; R = WET_INT && !WET_EN_L_low) */
    out->gpio_map[HALO_SIG_IMU_INT1] = 33;     /* Pin 38 (GPIO33: OK on FH4R2 Quad-PSRAM, BLOCKED on Octal R8!) */
    /* U2 TCA6408A (0x20) pins: P2=PRIVACY_LED_SENSE, P3=OPT_DET, P4=VSYS_OPT_EN, P5=WET_EN_L, P6=VBUS_DET
     * U2.11 INT# is NOT routed to U1; 4x BQ25170 STAT/CE & MAX98357A SD_MODE are NOT MCU-routed. */

    /* Real ADC1 channels (GPIO1..GPIO7 -> ADC1_CH0..CH6; avoids ADC2 Wi-Fi conflict) */
    out->adc_map[HALO_ADC_NTC_CELL_RB] = 1;    /* Pin 6  GPIO1 -> ADC1_CH0 (VBAT_RB 1M/1M + 10nF) */
    out->adc_map[HALO_ADC_NTC_CELL_RR] = 2;    /* Pin 7  GPIO2 -> ADC1_CH1 (VBAT_RR 1M/1M + 100nF) */
    out->adc_map[HALO_ADC_NTC_CELL_LR] = 4;    /* Pin 9  GPIO4 -> ADC1_CH3 (VBAT_LR 1M/1M + 100nF) */
    out->adc_map[HALO_ADC_NTC_SKIN_R] = 5;     /* Pin 10 GPIO5 -> ADC1_CH4 (TH_SKIN_R 10k + 100nF) */
    out->adc_map[HALO_ADC_NTC_SKIN_L] = 6;     /* Pin 11 GPIO6 -> ADC1_CH5 (TH_SKIN_L 10k + 100nF) */
    out->adc_map[HALO_ADC_NTC_CELL_LB] = 7;    /* Pin 12 GPIO7 -> ADC1_CH6 (VBAT_LB 1M/1M + 10nF) */

    out->skin_ntc_valid_mask = 0x03u; /* M07 filter caps closed in 8e0a2cee, but still uncalibrated until EVT */
    out->hw_fast_shed_assist_present = false;
    out->u2_int_routed_to_mcu = false;
    out->tusb320l_gnd_pin10_verified = false;
    out->contract_netlist_pin_parity_verified = false;
    out->pins_frozen = false;
    out->hardware_validated = false;
    out->usbc_physical_transport_verified = false;
}

/* Models 00_MASTER candidate synchronized with fixed R1-F HARDWARE_INTERFACE v1.6.0-ic01-r1f
 * (00_MASTER @ 32aa4c89694ee1cde41ece02cd264523a6ecfe06; zero GPIO/I2C pin delta vs v1.4.0/v1.5.0):
 * - MCU SKU LOCK: ESP32-S3FH4R2 (4MB Quad Flash + 2MB Quad PSRAM); Octal PSRAM R8 SKUs PROHIBITED
 *   because U1.38/GPIO33 (IMU_INT1), U1.39/GPIO34 (U2_INT_N), and U1.40/GPIO35 (HW_SHED_N) are used!
 * - Autonomous <6 us hardware fast-shed engine (U19 TI TLV9022DSGR + REF3312AIDBZR 1.250V +
 *   20.0k/13.7k 0.1% divider + 10M hys + 10k PU to 3V3 per fixed R1-F v1.6.0; upstream R1F-HW-CMRR-01
 *   under parallel 00_MASTER H-00 remediation; Q_SHED_DET wired-OR DET_L/R + Q_SHED_R/L + D_SHED_OPT).
 * - U2_INT_N active-LOW TCA6408A IRQ routed to GPIO34 (10k PU to 3V3).
 * - Dual BQ27427YZFR true series sense (U6 I2C0 0x55 & U21 I2C1 0x55: C3=VSYS_SRC -> 7mOhm -> C2=VSYS, 4.7uF VDD).
 * - PCB3:U35 TUSB320LAIRWBR Pin 6/10 closed in netlist; HARDWARE_INTERFACE v1.6.0 auto-extracted (0 U1 drift).
 * - Unified UNAPPROVED CANDIDATE power caps (D08-B NOT FROZEN):
 *   4-cell: PACK-142 <= 400 mW (450 mW=2.900V FAIL rejected) / PACK-149 <= 545 mW;
 *   3-cell N-1: <= 320 mW; 2-cell: <= 220 mW (<=3.0/3.5 ms E03 HW-assisted FW Wi-Fi TX abort candidate);
 *   1-cell emergency controlled shutdown: unified conservatively to <= 100 mW (120 mW FAIL counterexample preserved).
 * - pins_frozen & hardware_validated remain FALSE (NOT FROZEN / NOT FOR FAB / PHYSICAL_BLOCKED). */
void halo_bsp_get_candidate_ic01_r1d_config(halo_board_config_t *out, halo_pack_profile_t pack) {
    if (!out) return;
    halo_bsp_get_candidate_ic01_r1c_unfrozen_config(out, pack);
    if (pack == HALO_PACK_PACK149 || pack == HALO_PACK_PACK149_HR) {
        out->profile_name = "A0_CANDIDATE_IC01_R1D_3D4CE327_PACK149_UNFROZEN";
    } else {
        out->profile_name = "A0_CANDIDATE_IC01_R1D_3D4CE327_PACK142_UNFROZEN";
    }
    out->mcu_candidate = HALO_MCU_CANDIDATE_ESP32S3_FH4R2;
    out->flash_size_bytes = 4u * 1024u * 1024u;
    out->psram_size_bytes = 2u * 1024u * 1024u;
    out->octal_psram_prohibited = true;

    /* R1-D new direct IRQ pins (both 3V3 pull-up domain, safe on ESP32-S3FH4R2 Quad PSRAM) */
    out->u2_int_n_gpio = 34;   /* U1.39 / GPIO34 (10k PU to 3V3) */
    out->hw_shed_n_gpio = 35;  /* U1.40 / GPIO35 (100k PU to 3V3, open-drain active-LOW) */
    out->u2_int_routed_to_mcu = true;
    out->hw_fast_shed_assist_present = true;
    out->bq27427_series_sense_routed = true;
    out->tusb320l_gnd_pin10_verified = true;
    out->contract_netlist_pin_parity_verified = true;

    /* R1-D unified conservative unapproved candidates (D08-B NOT FROZEN) */
    out->power_criteria_frozen = false;
    out->tier2_hw_assisted_shed_budget_us = 3000u; /* 3.0 ms model target (3.5 ms has no direct proof) */
    out->tier1_emergency_cap_mw = 100u;            /* Unified <= 100 mW steady proof (3.142 V) */
    out->hw_shed_recovery_dwell_ms = 500u;         /* Mandatory stability hold before load re-enable */

    out->pins_frozen = false;
    out->hardware_validated = false;
    out->usbc_physical_transport_verified = false;
}

bool halo_bsp_validate_r1d_sku_and_pins(const halo_board_config_t *cfg) {
    if (!cfg) return false;
    /* Strict ESP32-S3FH4R2 Quad-SPI PSRAM lock: Octal PSRAM (8MB N8R8) collides with GPIO33-37! */
    if (cfg->mcu_candidate != HALO_MCU_CANDIDATE_ESP32S3_FH4R2) return false;
    if (cfg->psram_size_bytes > (2u * 1024u * 1024u)) return false;
    if (!cfg->octal_psram_prohibited) return false;
    /* Verify critical IRQ & dual-I2C assignments against fixed R1-F HARDWARE_INTERFACE v1.6.0 */
    if (cfg->u2_int_n_gpio != 34 || cfg->hw_shed_n_gpio != 35) return false;
    if (cfg->gpio_map[HALO_SIG_IMU_INT1] != 33) return false;
    if (cfg->gpio_map[HALO_SIG_DET_R_REM] != 11 || cfg->gpio_map[HALO_SIG_DET_L_REM] != 12) return false;
    if (cfg->gpio_map[HALO_SIG_WET_FAULT_L] != 13 || cfg->gpio_map[HALO_SIG_WET_FAULT_R] != 13) return false;
    if (cfg->boot0_gpio != 0 || cfg->uart0_tx_gpio != 43 || cfg->uart0_rx_gpio != 44) return false;
    if (cfg->i2c_topology != HALO_I2C_TOPO_DUAL_BUS || cfg->i2c_bus_pcb1 == cfg->i2c_bus_pcb2) return false;
    if (cfg->i2c0_sda_gpio != 9 || cfg->i2c0_scl_gpio != 10) return false;
    if (cfg->i2c1_sda_gpio != 17 || cfg->i2c1_scl_gpio != 18) return false;
    if (!cfg->bmi270_vddio_matched || !cfg->bq27427_series_sense_routed) return false;
    if (!cfg->tusb320l_gnd_pin10_verified || !cfg->contract_netlist_pin_parity_verified) return false;
    return true;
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
    if (!cfg->tusb320l_gnd_pin10_verified || !cfg->contract_netlist_pin_parity_verified) {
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
