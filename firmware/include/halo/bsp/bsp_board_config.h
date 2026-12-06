#ifndef ZYD_HALO_BSP_BOARD_CONFIG_H
#define ZYD_HALO_BSP_BOARD_CONFIG_H

#include "halo/hal/hal_types.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    HALO_MCU_UNFROZEN_MOCK = 0,
    HALO_MCU_CANDIDATE_ESP32S3_FH4R2 = 1,
    HALO_MCU_CANDIDATE_ESP32S3_PICO_N8R2 = 2,
    HALO_MCU_CANDIDATE_ESP32S3_PICO_N8R8 = 3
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

    /* FW-02 I2C dual-bus / TCA9543A mux topology & safety verification flags */
    halo_i2c_topo_t i2c_topology;
    uint8_t i2c_bus_pcb1;                  /* Logical bus index for PCB1 (Right) */
    uint8_t i2c_bus_pcb2;                  /* Logical bus index for PCB2 (Left) */
    uint8_t i2c_mux_addr;                  /* 0x70 if HALO_I2C_TOPO_MUX_TCA9543A */
    uint8_t i2c_addr_tca6408a;
    uint8_t i2c_addr_bmi270;
    uint8_t i2c_addr_tusb320l;
    uint8_t i2c_addr_bq27427_right;
    uint8_t i2c_addr_bq27427_left;

    /* Explicit hardware readiness / ECO verification guards (MUST stay false until EVT freeze). */
    bool bmi270_vddio_matched;             /* R2 audit: U3 VDDIO=1.8V on 3.3V bus -> ECO required */
    bool usbc_tusb320l_i2c_routed;         /* R2 audit: J_TAIL_3 lacks I2C lines -> ECO required */
    bool usbc_physical_transport_verified; /* MUST stay false until real EVT USB-C verification */
    uint8_t skin_ntc_valid_mask;           /* Bit0=skin_left, Bit1=skin_right */

    /* IC01-R1 ECO-R1-05 & D09 analog sensing / charger-control hardware parameters */
    uint16_t adc_vbat_div_top_kohm;        /* 1000 kOhm (R_ADC*1) */
    uint16_t adc_vbat_div_bot_kohm;        /* 1000 kOhm (R_ADC*2) -> 0.50 ratio */
    uint16_t skin_ntc_pullup_ohm;          /* 10000 Ohm (R_SKIN_R/L) */
    uint16_t skin_ntc_r25_ohm;             /* 10000 Ohm (NCP15XH103F03RC @ 25C) */
    uint16_t skin_ntc_beta_k;              /* 3380 K (B25/50) */
    bool cell_adc_vbat_routed;             /* true in IC01-R1/R1-C netlists */
    bool skin_ntc_routed;                  /* true in IC01-R1/R1-C netlists */
    bool charger_stat_ce_routed;           /* false: 4x BQ25170 STAT/CE unwired (D09 gap) */

    /* IC01-R1-C Candidate Real-Time Safety Ceilings (UNAPPROVED CANDIDATES — NOT FROZEN!) */
    bool power_criteria_frozen;            /* MUST stay false until Central Owner ruling */
    bool enforce_pack142_400mw_always;     /* true on IC01-R1-C PACK-142 conservative profile */
    uint16_t tier4_lowsoc_cap_mw;          /* 400 mW (PACK-142 conservative; 450 mW REJECTED) / 545 mW (PACK-149) */
    uint16_t tier3_degraded_cap_mw;        /* 320 mW candidate */
    uint16_t tier3_shed_budget_us;         /* 2000 us (2.0 ms) candidate */
    uint16_t tier2_degraded_cap_mw;        /* 220 mW candidate */
    uint16_t tier2_shed_budget_us;         /* 500 us (0.5 ms) candidate (SW-only unachievable -> HW ECO needed) */
    uint16_t tier1_emergency_cap_mw;       /* 120 mW candidate controlled safe shutdown */

    /* IC01-R1-C 8e0a2cee Verified Real Bus/Control GPIO Map & Hardware Audit Guards */
    int16_t boot0_gpio;
    int16_t uart0_tx_gpio;
    int16_t uart0_rx_gpio;
    int16_t i2c0_sda_gpio;
    int16_t i2c0_scl_gpio;
    int16_t i2c1_sda_gpio;
    int16_t i2c1_scl_gpio;
    int16_t spi_opt_clk_gpio;
    int16_t spi_opt_mosi_gpio;
    int16_t spi_opt_cs_l_gpio;
    int16_t spi_opt_cs_r_gpio;
    bool hw_fast_shed_assist_present;          /* false in 8e0a2cee -> ECO proposed for 0.5ms 2-cell shed */
    bool u2_int_routed_to_mcu;                 /* false in 8e0a2cee -> U2.11 INT# unconnected to U1 */
    bool tusb320l_gnd_pin10_verified;          /* true in R1-D 3d4ce327 PCB3.net */
    bool contract_netlist_pin_parity_verified; /* true in fixed R1-F 32aa4c89 HARDWARE_INTERFACE v1.6.0 */

    /* IC01-R1-D Hardware Fast-Shed, U2_INT_N, Dual BQ27427 Series Sense & SKU Lock */
    int16_t u2_int_n_gpio;                     /* U1.39 / GPIO34: TCA6408A active-LOW IRQ (10k PU to 3V3) */
    int16_t hw_shed_n_gpio;                    /* U1.40 / GPIO35: HW fast-shed open-drain active-LOW IRQ (100k PU to 3V3) */
    bool bq27427_series_sense_routed;          /* true in R1-D: C3=VSYS_SRC_R/L -> 7mOhm -> C2=VSYS */
    bool octal_psram_prohibited;               /* true in R1-D: ESP32-S3FH4R2 Quad PSRAM only (GPIO33-35 used!) */
    uint16_t hw_shed_recovery_dwell_ms;        /* Minimum stability dwell (500 ms) before load recovery */
    uint16_t tier2_hw_assisted_shed_budget_us; /* 3000 us (3.0 ms) candidate target with R1-D <50 us HW fast-shed */
} halo_board_config_t;

void halo_bsp_get_host_mock_config(halo_board_config_t *out);
void halo_bsp_get_candidate_s3fh4r2_pack142_config(halo_board_config_t *out);
void halo_bsp_get_candidate_s3pico_n8r2_pack149_config(halo_board_config_t *out);
void halo_bsp_get_candidate_s3pico_pack149_config(halo_board_config_t *out);
void halo_bsp_get_candidate_r6r3_eco_unfrozen_config(halo_board_config_t *out);
void halo_bsp_get_candidate_ic01_r1_unfrozen_config(halo_board_config_t *out);
void halo_bsp_get_candidate_ic01_r1c_unfrozen_config(halo_board_config_t *out, halo_pack_profile_t pack);
void halo_bsp_get_candidate_ic01_r1d_config(halo_board_config_t *out, halo_pack_profile_t pack);
bool halo_bsp_validate_r1d_sku_and_pins(const halo_board_config_t *cfg);
uint16_t halo_bsp_adc_mv_to_vbat_mv(uint16_t adc_mv, const halo_board_config_t *cfg);
bool halo_bsp_skin_ntc_mv_to_c_x10(uint16_t adc_mv, uint16_t vdd_mv, const halo_board_config_t *cfg,
                                   int16_t *temp_c_x10_out);
const char *halo_bsp_pack_name(halo_pack_profile_t pack);
const char *halo_bsp_i2c_topo_name(halo_i2c_topo_t topo);
bool halo_bsp_is_ready_for_real_hw_flash(const halo_board_config_t *cfg);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_BSP_BOARD_CONFIG_H */
