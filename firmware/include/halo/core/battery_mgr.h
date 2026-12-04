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

    uint16_t active_fault_codes[HALO_MAX_ACTIVE_FAULT_CODES];
    size_t active_fault_count;
} halo_battery_mgr_t;

void halo_bat_init(halo_battery_mgr_t *bm, const halo_board_config_t *cfg);
halo_status_t halo_bat_poll(halo_battery_mgr_t *bm, const halo_hal_t *hal, const halo_board_config_t *cfg);
void halo_bat_set_hw_bus_faults(halo_battery_mgr_t *bm, bool conflict_0x55, bool bmi270_level_fault);
void halo_bat_refresh_fault_codes(halo_battery_mgr_t *bm, uint8_t skin_ntc_valid_mask, int thermal_state);

const char *halo_bat_priority_name(halo_discharge_priority_t p);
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
