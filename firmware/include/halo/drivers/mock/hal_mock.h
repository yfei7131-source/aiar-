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

    halo_hal_t hal;
} halo_mock_hw_t;

void halo_mock_hw_init(halo_mock_hw_t *m);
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
