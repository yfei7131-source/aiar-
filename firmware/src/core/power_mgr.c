#include "halo/core/power_mgr.h"
#include <string.h>

void halo_pwr_init(halo_power_mgr_t *pm) {
    if (!pm) return;
    memset(pm, 0, sizeof(*pm));
    pm->current_mode = HALO_PMODE_M0_A0_IDLE;
    pm->thermal_state = HALO_THERM_NORMAL;
    pm->skin_left_c_x10 = 355;
    pm->skin_right_c_x10 = 358;
    pm->max_cell_c_x10 = 325;
    pm->opt_det_present = false;
    pm->ext_accessory = HALO_EXT_ACC_DAILY_MINI;
    pm->derated = false;
    pm->enforced_power_cap_mw = 545u;
    pm->emergency_shutdown_initiated = false;
    pm->wifi_tx_throttled = false;
    pm->audio_muted_for_shed = false;
    pm->rt_shed_count = 0u;
    pm->last_shed_trigger_mask = HALO_RT_TRIG_NONE;
}

/* Deterministic O(1) real-time load-shed enforcement path (zero dynamic allocation).
 * Enforces candidate cell-tier power caps (4-cell 400/545mW, 3-cell 320mW, 2-cell 220mW, 1-cell 120mW shutdown)
 * and immediate wet/HW-prot/watchdog load cutoff. */
halo_status_t halo_pwr_enforce_rt_safety(halo_power_mgr_t *pm, const halo_battery_mgr_t *bm,
                                         const halo_hal_t *hal, const halo_board_config_t *cfg) {
    if (!pm || !bm || !cfg) return HALO_ERR_INVALID_ARG;

    pm->enforced_power_cap_mw = bm->effective_power_cap_mw;

    bool external_neckband = (pm->ext_accessory == HALO_EXT_ACC_PACK_EXT_NECKBAND);
    bool wet_or_hw = bm->wet_cutoff_left || bm->wet_cutoff_right || bm->any_hw_prot_tripped;
    bool hw_shed_locked = bm->hw_shed_n_asserted ||
                          bm->shed_state == HALO_SHED_STATE_HW_ACTIVE ||
                          bm->shed_state == HALO_SHED_STATE_RECOVERY_HOLD;
    bool must_emergency_shutdown = bm->emergency_shutdown_required ||
                                   bm->shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN ||
                                   (bm->active_tier <= HALO_TIER_1CELL_EMERGENCY && !bm->usbc_power_present) ||
                                   ((bm->rt_trigger_mask & HALO_RT_TRIG_WATCHDOG_FAULT) != 0u);
    bool must_shed_load = wet_or_hw || hw_shed_locked || must_emergency_shutdown ||
                          (!bm->usbc_power_present && !external_neckband &&
                           (bm->active_tier <= HALO_TIER_2CELL_DEGRADED ||
                            ((bm->active_tier == HALO_TIER_3CELL_DEGRADED || bm->strict_tier4_cap_active) &&
                             halo_pwr_mode_mw(pm->current_mode) > bm->effective_power_cap_mw)));

    if (must_shed_load) {
        pm->current_mode = HALO_PMODE_M0_A0_IDLE;
        pm->derated = true;
        pm->wifi_tx_throttled = true;
        pm->audio_muted_for_shed = (bm->active_tier <= HALO_TIER_2CELL_DEGRADED) || wet_or_hw || hw_shed_locked || must_emergency_shutdown;
        pm->rt_shed_count++;
        pm->last_shed_trigger_mask = bm->rt_trigger_mask;
        if (hal && hal->power_hw.set_opt_rail_enable) {
            (void)hal->power_hw.set_opt_rail_enable(hal->power_hw.ctx, false);
        }
        if (hal && hal->wireless.wifi_stop_media_ap) {
            (void)hal->wireless.wifi_stop_media_ap(hal->wireless.ctx);
        }
        if (pm->audio_muted_for_shed && hal && hal->audio.stop_playback) {
            (void)hal->audio.stop_playback(hal->audio.ctx);
        }
    } else if (bm->active_tier == HALO_TIER_4CELL_NORMAL && !wet_or_hw && !hw_shed_locked) {
        pm->wifi_tx_throttled = false;
        pm->audio_muted_for_shed = false;
    }

    if (must_emergency_shutdown) {
        pm->emergency_shutdown_initiated = true;
        pm->current_mode = HALO_PMODE_M0_A0_IDLE;
        pm->derated = true;
        if (hal && hal->power_hw.set_opt_rail_enable) {
            (void)hal->power_hw.set_opt_rail_enable(hal->power_hw.ctx, false);
        }
        if (hal && hal->wireless.wifi_stop_media_ap) {
            (void)hal->wireless.wifi_stop_media_ap(hal->wireless.ctx);
        }
        if (hal && hal->audio.stop_playback) {
            (void)hal->audio.stop_playback(hal->audio.ctx);
        }
    } else if (!bm->safe_state_latched && bm->active_tier >= HALO_TIER_2CELL_DEGRADED) {
        pm->emergency_shutdown_initiated = false;
    }

    return HALO_OK;
}

halo_status_t halo_pwr_poll_thermal(halo_power_mgr_t *pm, const halo_hal_t *hal,
                                    const halo_battery_mgr_t *bm, const halo_board_config_t *cfg) {
    if (!pm || !hal || !bm || !cfg) return HALO_ERR_INVALID_ARG;

    int16_t sl = pm->skin_left_c_x10;
    int16_t sr = pm->skin_right_c_x10;
    if (hal->adc.read_temp_c_x10) {
        (void)hal->adc.read_temp_c_x10(hal->adc.ctx, HALO_ADC_NTC_SKIN_L, &sl);
        (void)hal->adc.read_temp_c_x10(hal->adc.ctx, HALO_ADC_NTC_SKIN_R, &sr);
    }
    pm->skin_left_c_x10 = sl;
    pm->skin_right_c_x10 = sr;
    pm->max_cell_c_x10 = bm->max_cell_temp_c_x10;

    if (hal->power_hw.read_accessory) {
        (void)hal->power_hw.read_accessory(hal->power_hw.ctx, &pm->opt_det_present, &pm->ext_accessory);
    }

    int16_t max_skin = (sl > sr) ? sl : sr;
    if (max_skin >= cfg->skin_shutdown_c_x10 || pm->max_cell_c_x10 >= cfg->cell_shutdown_c_x10) {
        pm->thermal_state = HALO_THERM_SHUTDOWN;
        pm->current_mode = HALO_PMODE_M0_A0_IDLE;
        pm->derated = true;
    } else if (max_skin >= cfg->skin_critical_c_x10 || pm->max_cell_c_x10 >= cfg->cell_discharge_max_c_x10) {
        pm->thermal_state = HALO_THERM_CRITICAL_THROTTLE;
        pm->current_mode = HALO_PMODE_M0_A0_IDLE;
        pm->derated = true;
    } else if (max_skin >= cfg->skin_warn_c_x10 || pm->max_cell_c_x10 >= cfg->cell_charge_max_c_x10) {
        pm->thermal_state = HALO_THERM_WARN_DERATE;
        pm->derated = true;
        /* D09-FW-01 charge-while-wear safety: when BQ25170 STAT/CE is unwired (!charger_stat_ce_routed)
         * and VBUS is attached, FW cannot pause 26%-loss linear charging heat, so immediately shed active load. */
        if (bm->usbc_power_present && !cfg->charger_stat_ce_routed) {
            pm->current_mode = HALO_PMODE_M0_A0_IDLE;
        }
    } else {
        pm->thermal_state = HALO_THERM_NORMAL;
        pm->derated = (bm->priority == HALO_DISCHARGE_BASE_ONLY_DERATED) ||
                      (bm->active_tier <= HALO_TIER_3CELL_DEGRADED);
    }

    /* Enforce IC01-R1-C deterministic 4-battery tiered safety ceiling BEFORE setting A1 optical rail. */
    (void)halo_pwr_enforce_rt_safety(pm, bm, hal, cfg);

    /* Enforce A1 optical power rail gate (ICD-01 / ICD-03 / ICD-07). */
    if (hal->power_hw.set_opt_rail_enable) {
        bool allow_opt_rail = pm->opt_det_present &&
                              halo_bat_is_safe_for_high_power(bm) &&
                              !bm->hw_shed_n_asserted &&
                              bm->shed_state == HALO_SHED_STATE_NORMAL &&
                              !pm->emergency_shutdown_initiated &&
                              pm->thermal_state != HALO_THERM_SHUTDOWN &&
                              pm->current_mode >= HALO_PMODE_M2A_A1_BLE2M;
        (void)hal->power_hw.set_opt_rail_enable(hal->power_hw.ctx, allow_opt_rail);
    }

    return HALO_OK;
}

halo_status_t halo_pwr_request_mode(halo_power_mgr_t *pm, halo_power_mode_t requested,
                                    const halo_battery_mgr_t *bm, int *proto_err_out) {
    if (!pm || !bm) return HALO_ERR_INVALID_ARG;
    if (proto_err_out) *proto_err_out = 0;

    /* A1 high-power modes M4/M5 hard-locked without OPT_DET + PACK_EXT_NECKBAND (ICD-03/07). */
    if (requested == HALO_PMODE_M4_A1_AR_SHORT || requested == HALO_PMODE_M5_A1_AR_PULSE) {
        if (!pm->opt_det_present || pm->ext_accessory != HALO_EXT_ACC_PACK_EXT_NECKBAND) {
            if (proto_err_out) *proto_err_out = 1405;
            return HALO_ERR_SAFETY_LOCKOUT;
        }
    }
    if (requested == HALO_PMODE_M2A_A1_BLE2M || requested == HALO_PMODE_M2B_A1_WIFI4) {
        if (!pm->opt_det_present) {
            if (proto_err_out) *proto_err_out = 1405;
            return HALO_ERR_SAFETY_LOCKOUT;
        }
    }

    if (requested != HALO_PMODE_M0_A0_IDLE) {
        if (bm->wet_cutoff_left || bm->wet_cutoff_right) {
            if (proto_err_out) *proto_err_out = 1403;
            return HALO_ERR_SAFETY_LOCKOUT;
        }
        if (bm->any_hw_prot_tripped) {
            if (proto_err_out) *proto_err_out = 1404;
            return HALO_ERR_SAFETY_LOCKOUT;
        }
        if (bm->low_battery_latched) {
            if (proto_err_out) *proto_err_out = 1401;
            return HALO_ERR_SAFETY_LOCKOUT;
        }
        if (pm->thermal_state == HALO_THERM_CRITICAL_THROTTLE || pm->thermal_state == HALO_THERM_SHUTDOWN) {
            if (proto_err_out) *proto_err_out = 1402;
            return HALO_ERR_SAFETY_LOCKOUT;
        }
        /* R1-D Hardware-Protection-First: NEVER bypass HW_SHED_N or prematurely re-enable
         * non-essential loads during HW_ACTIVE or RECOVERY_HOLD! */
        if (bm->hw_shed_n_asserted || bm->shed_state == HALO_SHED_STATE_HW_ACTIVE ||
            bm->shed_state == HALO_SHED_STATE_RECOVERY_HOLD ||
            bm->shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN) {
            if (proto_err_out) *proto_err_out = 1401;
            return HALO_ERR_SAFETY_LOCKOUT;
        }
        /* IC01-R1-C/R1-D tiered 4-battery candidate ceiling enforcement */
        if (!bm->usbc_power_present && pm->ext_accessory != HALO_EXT_ACC_PACK_EXT_NECKBAND) {
            if (bm->emergency_shutdown_required || bm->active_tier <= HALO_TIER_1CELL_EMERGENCY) {
                if (proto_err_out) *proto_err_out = 1401;
                return HALO_ERR_SAFETY_LOCKOUT;
            }
            if ((bm->active_tier <= HALO_TIER_3CELL_DEGRADED || bm->strict_tier4_cap_active) &&
                halo_pwr_mode_mw(requested) > bm->effective_power_cap_mw) {
                if (proto_err_out) *proto_err_out = 1401;
                return HALO_ERR_SAFETY_LOCKOUT;
            }
        }
    }

    pm->current_mode = requested;
    return HALO_OK;
}

uint16_t halo_pwr_mode_mw(halo_power_mode_t mode) {
    switch (mode) {
        case HALO_PMODE_M0_A0_IDLE: return 220u;
        case HALO_PMODE_M1_A0_WIFI4: return 480u;
        case HALO_PMODE_M2A_A1_BLE2M: return 520u;
        case HALO_PMODE_M2B_A1_WIFI4: return 650u;
        case HALO_PMODE_M4_A1_AR_SHORT: return 920u;
        case HALO_PMODE_M5_A1_AR_PULSE: return 1550u;
        default: return 220u;
    }
}

const char *halo_pwr_mode_name(halo_power_mode_t mode) {
    switch (mode) {
        case HALO_PMODE_M0_A0_IDLE: return "M0_A0_IDLE";
        case HALO_PMODE_M1_A0_WIFI4: return "M1_A0_WIFI4";
        case HALO_PMODE_M2A_A1_BLE2M: return "M2A_A1_BLE2M";
        case HALO_PMODE_M2B_A1_WIFI4: return "M2B_A1_WIFI4";
        case HALO_PMODE_M4_A1_AR_SHORT: return "M4_A1_AR_SHORT";
        case HALO_PMODE_M5_A1_AR_PULSE: return "M5_A1_AR_PULSE";
        default: return "M0_A0_IDLE";
    }
}

const char *halo_pwr_thermal_name(halo_thermal_state_t st) {
    switch (st) {
        case HALO_THERM_NORMAL: return "NORMAL";
        case HALO_THERM_WARN_DERATE: return "WARN_DERATE";
        case HALO_THERM_CRITICAL_THROTTLE: return "CRITICAL_THROTTLE";
        case HALO_THERM_SHUTDOWN: return "SHUTDOWN";
        default: return "NORMAL";
    }
}

const char *halo_pwr_ext_acc_name(halo_ext_accessory_t acc) {
    switch (acc) {
        case HALO_EXT_ACC_NONE: return "NONE";
        case HALO_EXT_ACC_DAILY_MINI: return "DAILY_MINI";
        case HALO_EXT_ACC_PACK_EXT_NECKBAND: return "PACK_EXT_NECKBAND";
        default: return "NONE";
    }
}

bool halo_pwr_parse_mode(const char *name, halo_power_mode_t *out) {
    if (!name || !out) return false;
    if (strcmp(name, "M0_A0_IDLE") == 0) { *out = HALO_PMODE_M0_A0_IDLE; return true; }
    if (strcmp(name, "M1_A0_WIFI4") == 0) { *out = HALO_PMODE_M1_A0_WIFI4; return true; }
    if (strcmp(name, "M2A_A1_BLE2M") == 0) { *out = HALO_PMODE_M2A_A1_BLE2M; return true; }
    if (strcmp(name, "M2B_A1_WIFI4") == 0) { *out = HALO_PMODE_M2B_A1_WIFI4; return true; }
    if (strcmp(name, "M4_A1_AR_SHORT") == 0) { *out = HALO_PMODE_M4_A1_AR_SHORT; return true; }
    if (strcmp(name, "M5_A1_AR_PULSE") == 0) { *out = HALO_PMODE_M5_A1_AR_PULSE; return true; }
    return false;
}
