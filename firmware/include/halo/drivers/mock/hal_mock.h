#ifndef ZYD_HALO_HAL_MOCK_H
#define ZYD_HALO_HAL_MOCK_H

#include "halo/hal/hal_interfaces.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    uint64_t now_ms;
    bool gpio_levels[HALO_SIG_COUNT];
    uint16_t adc_mv[HALO_ADC_CH_COUNT];
    int16_t ntc_c_x10[HALO_ADC_CH_COUNT];

    halo_cell_sample_t cells[HALO_CELL_COUNT];
    bool cell_charge_enabled[HALO_CELL_COUNT];
    bool wet_left;
    bool wet_right;
    bool opt_det_present;
    bool opt_rail_enabled;
    halo_ext_accessory_t ext_acc;

    /* I2C mock telemetry + BMI270 register emulation for router & guarded init tests */
    bool i2c_fail_next;
    uint8_t i2c_last_bus_id;
    uint8_t i2c_last_addr;
    uint8_t i2c_last_reg;
    uint8_t i2c_mux_state;
    uint8_t i2c_bmi270_chip_id;
    uint8_t i2c_bmi270_internal_status;
    uint32_t i2c_tx_count;

    bool mic_active;
    uint32_t audio_play_count;

    bool privacy_hw_verified_mock_fixture; /* Defaults to false (honest unfrozen HW) */
    bool camera_fail;
    uint32_t next_frame_id;
    uint32_t released_frames;

    bool ble_connected;
    bool ble_encrypted;
    bool wifi_active;
    bool wifi_fail;
    uint32_t ble_tx_count;

    halo_usbc_status_t usbc;
    bool ota_active;
    char ota_active_slot[16];
    char ota_target_slot[16];
    char ota_expected_sha256[65];
    uint32_t ota_written_bytes;

    /* IC01-R1-F / R1-H M01 Mock Dual BQ27427 Realistic Async Register Emulation (bus 0=Right U6, bus 1=Left U21) */
    bool bq27427_emul_enabled;
    bool bq27427_fail_bus[2];
    bool bq27427_sealed[2];
    uint32_t bq27427_settle_delay_ms[2];
    bool bq27427_reset_pending[2];
    uint64_t bq27427_reset_start_ms[2];
    uint16_t bq27427_last_cntl_subcmd[2];
    uint16_t bq27427_ctrl_status[2];
    uint16_t bq27427_volt_mv[2];
    int16_t bq27427_curr_ma[2];
    uint16_t bq27427_flags[2];
    uint8_t bq27427_soc_pct[2];
    uint8_t bq27427_post_reset_soc_pct[2];
    bool bq27427_use_post_reset_soc[2];
    uint16_t bq27427_temp_0p1k[2];
    uint32_t bq27427_soft_reset_count[2];
    uint32_t bq27427_completed_resets[2];

    /* IC01-R1-F / R1-H M02 Two-Tier Persistence Mock (RTC volatile on power loss vs Dual-Slot A/B NV Flash) */
    halo_reset_reason_t mock_reset_reason;
    bool mock_rtc_present;
    halo_persist_emerg_record_t mock_rtc_rec;
    bool mock_nv_present[2];
    halo_persist_emerg_record_t mock_nv_slot[2];
    bool mock_rtc_write_fail;
    bool mock_nv_write_fail;
    uint32_t mock_rtc_write_count;
    uint32_t mock_nv_write_count;

    halo_hal_t hal;
} halo_mock_hw_t;

void halo_mock_hw_init(halo_mock_hw_t *m);
void halo_mock_hw_simulate_reset(halo_mock_hw_t *m, halo_reset_reason_t reason);
void halo_mock_hw_advance_ms(halo_mock_hw_t *m, uint32_t delta_ms);

/* Fault injection & simulation hooks */
void halo_mock_inject_cell(halo_mock_hw_t *m, halo_cell_slot_t slot, bool present,
                           uint16_t voltage_mv, uint8_t soc_pct, int16_t temp_c_x10,
                           uint16_t hw_prot_flags);
void halo_mock_inject_cell_observability(halo_mock_hw_t *m, halo_cell_slot_t slot,
                                         halo_meas_state_t meas_state, uint8_t valid_mask,
                                         bool hw_prot_observable, halo_charger_state_t chg_state);
void halo_mock_inject_skin_temp(halo_mock_hw_t *m, int16_t left_c_x10, int16_t right_c_x10);
void halo_mock_inject_wet_cutoff(halo_mock_hw_t *m, bool wet_left, bool wet_right);
void halo_mock_inject_accessory(halo_mock_hw_t *m, bool opt_det, halo_ext_accessory_t ext_acc);
void halo_mock_inject_usbc(halo_mock_hw_t *m, bool attached, uint16_t max_ma);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_HAL_MOCK_H */
