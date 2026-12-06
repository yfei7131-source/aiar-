#ifndef ZYD_HALO_BATTERY_MGR_H
#define ZYD_HALO_BATTERY_MGR_H

#include "halo/bsp/bsp_board_config.h"
#include "halo/hal/hal_interfaces.h"

#ifdef __cplusplus
extern "C" {
#endif

#define HALO_MAX_ACTIVE_FAULT_CODES 16u

typedef enum {
    HALO_DISCHARGE_DETACHABLE_PRIMARY = 0,
    HALO_DISCHARGE_BASE_BACKUP = 1,
    HALO_DISCHARGE_BASE_ONLY_DERATED = 2,
    HALO_DISCHARGE_EXTERNAL_USB = 3
} halo_discharge_priority_t;

typedef struct {
    halo_ocv_sync_state_t state;
    uint32_t session_id;
    bool pre_cmd_ocv_taken;
    bool ocv_cleared_seen;
    bool fresh_ocv_observed;
    bool sealed_detected;
    bool prev_flags_valid;
    uint16_t prev_flags;
    uint16_t last_flags;
    uint16_t last_ctrl_status;
    uint8_t attempts;
    uint8_t last_soc_pct;
    uint64_t cmd_sent_ms;
    uint64_t next_retry_ms;
} halo_bq27427_bank_sync_t;

typedef struct {
    /* Hardware safety primary invariant (D04): ALWAYS true. */
    bool hw_protection_primary;
    halo_pack_profile_t pack_profile;
    halo_cell_sample_t cells[HALO_CELL_COUNT];
    bool prev_present[HALO_CELL_COUNT];

    uint8_t aggregate_soc_pct;
    halo_meas_state_t aggregate_soc_state;
    uint16_t vsys_mv;
    uint16_t sw_cutoff_mv;
    uint16_t sw_recovery_mv;

    /* FW-02 Observability & Fault Flags (NEVER disguise estimates/unavail as measured) */
    uint8_t unknown_channel_mask; /* Bit 0..3 correspond to HALO_CELL_RIGHT_BASE..LEFT_DETACHABLE */
    bool i2c_conflict_0x55;
    bool bmi270_level_fault;
    bool charger_jeita_paused;

    halo_discharge_priority_t priority;
    bool hotswap_in_progress;
    bool hotswap_event_edge;
    bool low_battery_latched;
    bool usbc_power_present;
    bool wet_cutoff_left;
    bool wet_cutoff_right;
    bool any_hw_prot_tripped;
    int16_t max_cell_temp_c_x10;
    uint32_t sample_error_count;

    /* IC01-R1-C Four-Battery Deterministic Real-Time Safety State (CANDIDATE / NOT FROZEN) */
    uint8_t present_cell_count;
    uint8_t active_healthy_cell_count;
    halo_cell_tier_t active_tier;
    uint16_t effective_power_cap_mw;
    uint16_t active_shed_budget_us;
    bool strict_tier4_cap_active;
    bool emergency_shutdown_required;
    bool safe_state_latched;
    uint32_t rt_trigger_mask;
    uint32_t consecutive_comm_or_sensor_faults;

    /* IC01-R1-D Hardware-First Fast-Shed (GPIO35), U2_INT_N (GPIO34), & Dual BQ27427 Series Telemetry */
    bool hw_shed_n_asserted;
    bool u2_int_n_pending;
    bool bq27427_series_current_valid;
    int32_t right_bank_ma;
    int32_t left_bank_ma;
    halo_shed_state_t shed_state;
    uint64_t hw_shed_released_ms;
    uint32_t hw_shed_irq_count;
    uint32_t u2_int_irq_count;

    /* IC01-R1-F / R1-H M01 Charge-Blind BQ27427 Provenance & Non-Blocking Async OCV Re-Sync */
    halo_soc_provenance_t soc_provenance;
    bool prev_usbc_power_present;
    bool ocv_resync_pending;
    bool ocv_resync_in_progress;
    bool ocv_resync_fault_latched;
    bool dual_fg_desync;
    bool abnormal_cell_voltage;
    uint32_t charge_blind_session_id;
    uint64_t vbus_unplug_ms;
    uint16_t relax_anchor_mv;
    uint8_t right_bank_soc_pct;
    uint8_t left_bank_soc_pct;
    bool right_bank_synced;
    bool left_bank_synced;
    halo_bq27427_bank_sync_t bank_sync[2]; /* [0]=Right U6 I2C0, [1]=Left U21 I2C1 */
    uint32_t ocv_resync_count;
    uint32_t ocv_resync_error_count;

    uint16_t active_fault_codes[HALO_MAX_ACTIVE_FAULT_CODES];
    size_t active_fault_count;
} halo_battery_mgr_t;

void halo_bat_init(halo_battery_mgr_t *bm, const halo_board_config_t *cfg);
halo_status_t halo_bat_poll(halo_battery_mgr_t *bm, const halo_hal_t *hal, const halo_board_config_t *cfg);
uint8_t halo_bat_adc_ocv_mv_to_soc(uint16_t ocv_mv);
halo_status_t halo_bat_sync_dual_bq27427(halo_battery_mgr_t *bm, const halo_hal_t *hal,
                                         const halo_board_config_t *cfg, uint64_t now_ms);
void halo_bat_set_hw_bus_faults(halo_battery_mgr_t *bm, bool conflict_0x55, bool bmi270_level_fault);
void halo_bat_on_rt_gpio_irq(halo_battery_mgr_t *bm, const halo_board_config_t *cfg,
                             bool det_r_present, bool det_l_present, bool wet_int_active);
void halo_bat_on_hw_shed_n_irq(halo_battery_mgr_t *bm, const halo_board_config_t *cfg,
                               bool hw_shed_n_low, uint64_t now_ms);
void halo_bat_on_u2_int_n_irq(halo_battery_mgr_t *bm);
bool halo_bat_evaluate_safe_recovery(halo_battery_mgr_t *bm, const halo_board_config_t *cfg, uint64_t now_ms);
void halo_bat_on_comm_or_sensor_fault(halo_battery_mgr_t *bm, const halo_board_config_t *cfg,
                                      uint32_t trigger_bits);
void halo_bat_refresh_fault_codes(halo_battery_mgr_t *bm, uint8_t skin_ntc_valid_mask, int thermal_state);

const char *halo_bat_priority_name(halo_discharge_priority_t p);
const char *halo_bat_tier_name(halo_cell_tier_t tier);
const char *halo_bat_shed_state_name(halo_shed_state_t st);
const char *halo_bat_soc_provenance_name(halo_soc_provenance_t prov);
const char *halo_bat_ocv_sync_state_name(halo_ocv_sync_state_t st);
const char *halo_bat_slot_name(halo_cell_slot_t slot);
const char *halo_bat_meas_state_name(halo_meas_state_t st);
const char *halo_bat_charger_state_name(halo_charger_state_t st);
const char *halo_bat_telemetry_capability_name(const halo_battery_mgr_t *bm);
const char *halo_bat_soc_source_name(const halo_battery_mgr_t *bm);

bool halo_bat_is_safe_for_high_power(const halo_battery_mgr_t *bm);
bool halo_bat_is_safe_for_ota(const halo_battery_mgr_t *bm);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_BATTERY_MGR_H */
