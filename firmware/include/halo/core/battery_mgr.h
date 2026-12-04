#ifndef ZYD_HALO_BATTERY_MGR_H
#define ZYD_HALO_BATTERY_MGR_H

#include "halo/bsp/bsp_board_config.h"
#include "halo/hal/hal_interfaces.h"

#ifdef __cplusplus
extern "C" {
#endif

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
    uint16_t vsys_mv;
    uint16_t sw_cutoff_mv;
    uint16_t sw_recovery_mv;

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
} halo_battery_mgr_t;

void halo_bat_init(halo_battery_mgr_t *bm, const halo_board_config_t *cfg);
halo_status_t halo_bat_poll(halo_battery_mgr_t *bm, const halo_hal_t *hal, const halo_board_config_t *cfg);
const char *halo_bat_priority_name(halo_discharge_priority_t p);
const char *halo_bat_slot_name(halo_cell_slot_t slot);
bool halo_bat_is_safe_for_high_power(const halo_battery_mgr_t *bm);
bool halo_bat_is_safe_for_ota(const halo_battery_mgr_t *bm);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_BATTERY_MGR_H */
