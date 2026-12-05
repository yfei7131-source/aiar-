#ifndef ZYD_HALO_POWER_MGR_H
#define ZYD_HALO_POWER_MGR_H

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/hal/hal_interfaces.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    HALO_PMODE_M0_A0_IDLE = 0,     /* 220 mW */
    HALO_PMODE_M1_A0_WIFI4 = 1,    /* 480 mW */
    HALO_PMODE_M2A_A1_BLE2M = 2,   /* 520 mW */
    HALO_PMODE_M2B_A1_WIFI4 = 3,   /* 650 mW */
    HALO_PMODE_M4_A1_AR_SHORT = 4, /* 920 mW (PACK-EXT + OPT_DET gated) */
    HALO_PMODE_M5_A1_AR_PULSE = 5  /* 1550 mW (PACK-EXT + OPT_DET gated) */
} halo_power_mode_t;

typedef enum {
    HALO_THERM_NORMAL = 0,
    HALO_THERM_WARN_DERATE = 1,
    HALO_THERM_CRITICAL_THROTTLE = 2,
    HALO_THERM_SHUTDOWN = 3
} halo_thermal_state_t;

typedef struct {
    halo_power_mode_t current_mode;
    halo_thermal_state_t thermal_state;
    int16_t skin_left_c_x10;
    int16_t skin_right_c_x10;
    int16_t max_cell_c_x10;
    bool opt_det_present;
    halo_ext_accessory_t ext_accessory;
    bool derated;

    /* IC01-R1-C Deterministic Real-Time Load-Shed Control State */
    uint16_t enforced_power_cap_mw;
    bool emergency_shutdown_initiated;
    bool wifi_tx_throttled;
    bool audio_muted_for_shed;
    uint32_t rt_shed_count;
    uint32_t last_shed_trigger_mask;
} halo_power_mgr_t;

void halo_pwr_init(halo_power_mgr_t *pm);
halo_status_t halo_pwr_enforce_rt_safety(halo_power_mgr_t *pm, const halo_battery_mgr_t *bm,
                                         const halo_hal_t *hal, const halo_board_config_t *cfg);
halo_status_t halo_pwr_poll_thermal(halo_power_mgr_t *pm, const halo_hal_t *hal,
                                    const halo_battery_mgr_t *bm, const halo_board_config_t *cfg);
halo_status_t halo_pwr_request_mode(halo_power_mgr_t *pm, halo_power_mode_t requested,
                                    const halo_battery_mgr_t *bm, int *proto_err_out);
uint16_t halo_pwr_mode_mw(halo_power_mode_t mode);
const char *halo_pwr_mode_name(halo_power_mode_t mode);
const char *halo_pwr_thermal_name(halo_thermal_state_t st);
const char *halo_pwr_ext_acc_name(halo_ext_accessory_t acc);
bool halo_pwr_parse_mode(const char *name, halo_power_mode_t *out);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_POWER_MGR_H */
