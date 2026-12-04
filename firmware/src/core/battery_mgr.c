#include "halo/core/battery_mgr.h"
#include <string.h>

void halo_bat_init(halo_battery_mgr_t *bm, const halo_board_config_t *cfg) {
    if (!bm || !cfg) return;
    memset(bm, 0, sizeof(*bm));
    /* D04 hard safety invariant: hardware protection is primary, software never sole protection. */
    bm->hw_protection_primary = true;
    bm->pack_profile = cfg->pack_profile;
    bm->sw_cutoff_mv = cfg->sw_low_voltage_cutoff_mv;
    bm->sw_recovery_mv = cfg->sw_recovery_voltage_mv;
    bm->priority = HALO_DISCHARGE_DETACHABLE_PRIMARY;
    bm->max_cell_temp_c_x10 = 250;
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        bm->prev_present[i] = true;
    }
}

halo_status_t halo_bat_poll(halo_battery_mgr_t *bm, const halo_hal_t *hal, const halo_board_config_t *cfg) {
    if (!bm || !hal || !cfg || !hal->power_hw.sample_cell) return HALO_ERR_INVALID_ARG;

    bm->hw_protection_primary = true;
    bm->hotswap_event_edge = false;
    bm->any_hw_prot_tripped = false;

    bool wet_l = false, wet_r = false;
    if (hal->power_hw.read_wet_cutoff) {
        (void)hal->power_hw.read_wet_cutoff(hal->power_hw.ctx, &wet_l, &wet_r);
    }
    bm->wet_cutoff_left = wet_l;
    bm->wet_cutoff_right = wet_r;

    halo_usbc_status_t usbc = {0};
    if (hal->usbc.get_status && hal->usbc.get_status(hal->usbc.ctx, &usbc) == HALO_OK) {
        bm->usbc_power_present = usbc.attached && usbc.pd_or_5v_present;
    } else {
        bm->usbc_power_present = false;
    }

    uint32_t present_count = 0u;
    uint32_t det_present_count = 0u;
    uint32_t base_present_count = 0u;
    bool det_above_cutoff = false;
    uint32_t soc_sum = 0u;
    uint16_t max_v = 0u;
    int16_t max_t = -400;

    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        halo_cell_sample_t s;
        memset(&s, 0, sizeof(s));
        halo_status_t st = hal->power_hw.sample_cell(hal->power_hw.ctx, (halo_cell_slot_t)i, &s);
        if (st != HALO_OK) {
            bm->sample_error_count++;
            continue;
        }
        if (s.present != bm->prev_present[i]) {
            bm->hotswap_event_edge = true;
            bm->prev_present[i] = s.present;
        }
        bm->cells[i] = s;
        if (s.hw_prot_flags != HALO_HW_PROT_NONE) {
            bm->any_hw_prot_tripped = true;
        }
        if (s.present) {
            present_count++;
            soc_sum += s.soc_pct;
            if (s.voltage_mv > max_v) max_v = s.voltage_mv;
            if (s.temp_c_x10 > max_t) max_t = s.temp_c_x10;
            if (s.role == HALO_CELL_ROLE_DETACHABLE) {
                det_present_count++;
                if (s.voltage_mv > bm->sw_cutoff_mv) det_above_cutoff = true;
            } else {
                base_present_count++;
            }
        }

        /* Dynamic per-cell BQ25170 charge gating: stop charging on wet fault, HW prot, or >45C JEITA. */
        if (hal->power_hw.set_charge_enable) {
            bool allow_chg = bm->usbc_power_present && s.present &&
                             !wet_l && !wet_r &&
                             (s.hw_prot_flags == HALO_HW_PROT_NONE) &&
                             (s.temp_c_x10 < cfg->cell_charge_max_c_x10) &&
                             (s.temp_c_x10 > 0) &&
                             (s.soc_pct < 100u);
            (void)hal->power_hw.set_charge_enable(hal->power_hw.ctx, (halo_cell_slot_t)i, allow_chg);
        }
    }

    bm->vsys_mv = max_v;
    bm->aggregate_soc_pct = (present_count > 0u) ? (uint8_t)((soc_sum + (present_count / 2u)) / present_count) : 0u;
    bm->max_cell_temp_c_x10 = (present_count > 0u) ? max_t : 250;
    bm->hotswap_in_progress = (det_present_count < 2u);

    if (bm->usbc_power_present) {
        bm->priority = HALO_DISCHARGE_EXTERNAL_USB;
    } else if (det_present_count > 0u && det_above_cutoff) {
        bm->priority = HALO_DISCHARGE_DETACHABLE_PRIMARY;
    } else if (base_present_count > 0u && det_present_count == 0u) {
        bm->priority = HALO_DISCHARGE_BASE_ONLY_DERATED;
    } else {
        bm->priority = HALO_DISCHARGE_BASE_BACKUP;
    }

    /* Low-battery hysteresis latch (3200 mV cutoff -> 3450 mV recovery) */
    if (bm->usbc_power_present) {
        bm->low_battery_latched = false;
    } else if (!bm->low_battery_latched) {
        if (bm->vsys_mv <= bm->sw_cutoff_mv || bm->aggregate_soc_pct <= 10u) {
            bm->low_battery_latched = true;
        }
    } else {
        if (bm->vsys_mv >= bm->sw_recovery_mv && bm->aggregate_soc_pct >= 15u) {
            bm->low_battery_latched = false;
        }
    }

    return HALO_OK;
}

const char *halo_bat_priority_name(halo_discharge_priority_t p) {
    switch (p) {
        case HALO_DISCHARGE_DETACHABLE_PRIMARY: return "DETACHABLE_PRIMARY";
        case HALO_DISCHARGE_BASE_BACKUP: return "BASE_BACKUP";
        case HALO_DISCHARGE_BASE_ONLY_DERATED: return "BASE_ONLY_DERATED";
        case HALO_DISCHARGE_EXTERNAL_USB: return "EXTERNAL_USB";
        default: return "BASE_BACKUP";
    }
}

const char *halo_bat_slot_name(halo_cell_slot_t slot) {
    switch (slot) {
        case HALO_CELL_RIGHT_BASE: return "right_base";
        case HALO_CELL_RIGHT_DETACHABLE: return "right_detachable";
        case HALO_CELL_LEFT_BASE: return "left_base";
        case HALO_CELL_LEFT_DETACHABLE: return "left_detachable";
        default: return "unknown";
    }
}

bool halo_bat_is_safe_for_high_power(const halo_battery_mgr_t *bm) {
    if (!bm) return false;
    if (bm->wet_cutoff_left || bm->wet_cutoff_right || bm->any_hw_prot_tripped) return false;
    if (bm->low_battery_latched) return false;
    return true;
}

bool halo_bat_is_safe_for_ota(const halo_battery_mgr_t *bm) {
    if (!bm) return false;
    if (bm->wet_cutoff_left || bm->wet_cutoff_right || bm->any_hw_prot_tripped) return false;
    if (bm->usbc_power_present) return true;
    return (!bm->low_battery_latched && bm->aggregate_soc_pct >= 30u);
}
