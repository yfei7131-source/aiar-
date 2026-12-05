#include "halo/core/battery_mgr.h"
#include <string.h>

static void push_fault_code(halo_battery_mgr_t *bm, uint16_t code) {
    for (size_t i = 0; i < bm->active_fault_count; ++i) {
        if (bm->active_fault_codes[i] == code) return;
    }
    if (bm->active_fault_count < HALO_MAX_ACTIVE_FAULT_CODES) {
        bm->active_fault_codes[bm->active_fault_count++] = code;
    }
}

void halo_bat_init(halo_battery_mgr_t *bm, const halo_board_config_t *cfg) {
    if (!bm || !cfg) return;
    memset(bm, 0, sizeof(*bm));
    /* D04 hard safety invariant: hardware protection is primary, software never sole protection. */
    bm->hw_protection_primary = true;
    bm->pack_profile = cfg->pack_profile;
    bm->sw_cutoff_mv = cfg->sw_low_voltage_cutoff_mv;
    bm->sw_recovery_mv = cfg->sw_recovery_voltage_mv;
    bm->priority = HALO_DISCHARGE_DETACHABLE_PRIMARY;
    bm->aggregate_soc_state = HALO_MEAS_UNAVAILABLE;
    bm->max_cell_temp_c_x10 = 250;
    bm->present_cell_count = 4u;
    bm->active_healthy_cell_count = 4u;
    bm->active_tier = HALO_TIER_4CELL_NORMAL;
    bm->effective_power_cap_mw = cfg->tier4_lowsoc_cap_mw > 0u ? cfg->tier4_lowsoc_cap_mw : cfg->cont_power_budget_mw;
    bm->active_shed_budget_us = 0u;
    bm->strict_tier4_cap_active = cfg->enforce_pack142_400mw_always;
    bm->emergency_shutdown_required = false;
    bm->safe_state_latched = false;
    bm->rt_trigger_mask = HALO_RT_TRIG_NONE;
    bm->consecutive_comm_or_sensor_faults = 0u;
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        bm->prev_present[i] = true;
    }
}

static void recompute_rt_cell_tier(halo_battery_mgr_t *bm, const halo_board_config_t *cfg) {
    if (!bm || !cfg) return;
    bool wet_any = bm->wet_cutoff_left || bm->wet_cutoff_right;
    bool hard_lockout = wet_any || bm->any_hw_prot_tripped ||
                        ((bm->rt_trigger_mask & HALO_RT_TRIG_WATCHDOG_FAULT) != 0u);

    uint8_t healthy = bm->active_healthy_cell_count;
    if (hard_lockout) {
        bm->active_tier = HALO_TIER_0CELL_LOCKOUT;
        bm->effective_power_cap_mw = 0u;
        bm->active_shed_budget_us = 0u;
        bm->emergency_shutdown_required = (!bm->usbc_power_present) ||
                                          ((bm->rt_trigger_mask & HALO_RT_TRIG_WATCHDOG_FAULT) != 0u) ||
                                          (wet_any && healthy == 0u);
        bm->safe_state_latched = true;
        return;
    }

    if (bm->usbc_power_present) {
        /* External USB-C supplies system bus; retain safe cap visibility without forced shutdown. */
        bm->active_tier = (healthy >= 4u) ? HALO_TIER_4CELL_NORMAL :
                          (healthy == 3u) ? HALO_TIER_3CELL_DEGRADED :
                          (healthy == 2u) ? HALO_TIER_2CELL_DEGRADED :
                          (healthy == 1u) ? HALO_TIER_1CELL_EMERGENCY : HALO_TIER_0CELL_LOCKOUT;
        bm->effective_power_cap_mw = cfg->cont_power_budget_mw;
        bm->active_shed_budget_us = 0u;
        bm->emergency_shutdown_required = false;
        return;
    }

    /* Fail-safe derating on active comm/sensor anomalies (I2C/ADC failure -> never assume 4 healthy cells). */
    if (bm->consecutive_comm_or_sensor_faults >= 3u ||
        ((bm->rt_trigger_mask & HALO_RT_TRIG_ADC_SENSOR_FAULT) != 0u)) {
        if (healthy > 1u) healthy = 1u;
    } else if (bm->i2c_conflict_0x55 ||
               ((bm->rt_trigger_mask & HALO_RT_TRIG_I2C_COMM_FAULT) != 0u)) {
        if (healthy > 2u) healthy = 2u;
    }

    if (healthy >= 4u) {
        bm->active_tier = HALO_TIER_4CELL_NORMAL;
        bool low_soc_regime = (bm->vsys_mv > 0u && bm->vsys_mv <= cfg->sw_recovery_voltage_mv) ||
                              (bm->aggregate_soc_state != HALO_MEAS_UNAVAILABLE && bm->aggregate_soc_pct <= 25u);
        bm->strict_tier4_cap_active = cfg->enforce_pack142_400mw_always ||
                                      (cfg->pack_profile == HALO_PACK_PACK142 && low_soc_regime);
        bm->effective_power_cap_mw = bm->strict_tier4_cap_active
                                         ? (cfg->tier4_lowsoc_cap_mw > 0u ? cfg->tier4_lowsoc_cap_mw : 400u)
                                         : cfg->cont_power_budget_mw;
        bm->active_shed_budget_us = 0u;
        bm->emergency_shutdown_required = false;
    } else if (healthy == 3u) {
        bm->active_tier = HALO_TIER_3CELL_DEGRADED;
        bm->effective_power_cap_mw = cfg->tier3_degraded_cap_mw > 0u ? cfg->tier3_degraded_cap_mw : 320u;
        bm->active_shed_budget_us = cfg->tier3_shed_budget_us > 0u ? cfg->tier3_shed_budget_us : 2000u;
        bm->emergency_shutdown_required = false;
        bm->rt_trigger_mask |= HALO_RT_TRIG_CELL_LOSS;
    } else if (healthy == 2u) {
        bm->active_tier = HALO_TIER_2CELL_DEGRADED;
        bm->effective_power_cap_mw = cfg->tier2_degraded_cap_mw > 0u ? cfg->tier2_degraded_cap_mw : 220u;
        bm->active_shed_budget_us = cfg->tier2_shed_budget_us > 0u ? cfg->tier2_shed_budget_us : 500u;
        bm->emergency_shutdown_required = false;
        bm->rt_trigger_mask |= HALO_RT_TRIG_CELL_LOSS;
    } else if (healthy == 1u) {
        bm->active_tier = HALO_TIER_1CELL_EMERGENCY;
        bm->effective_power_cap_mw = cfg->tier1_emergency_cap_mw > 0u ? cfg->tier1_emergency_cap_mw : 120u;
        bm->active_shed_budget_us = 0u;
        bm->emergency_shutdown_required = true;
        bm->safe_state_latched = true;
        bm->rt_trigger_mask |= HALO_RT_TRIG_CELL_LOSS;
    } else {
        bm->active_tier = HALO_TIER_0CELL_LOCKOUT;
        bm->effective_power_cap_mw = 0u;
        bm->active_shed_budget_us = 0u;
        bm->emergency_shutdown_required = true;
        bm->safe_state_latched = true;
        bm->rt_trigger_mask |= HALO_RT_TRIG_CELL_LOSS;
    }
}

/* Deterministic O(1) IRQ fast-path (ZERO heap, ZERO I2C blocking).
 * Invoked directly from DET_R_REM (GPIO11), DET_L_REM (GPIO12), or WET_INT (GPIO13) edge ISR. */
void halo_bat_on_rt_gpio_irq(halo_battery_mgr_t *bm, const halo_board_config_t *cfg,
                             bool det_r_present, bool det_l_present, bool wet_int_active) {
    if (!bm || !cfg) return;
    if (!det_r_present) {
        bm->cells[HALO_CELL_RIGHT_DETACHABLE].present = false;
        bm->rt_trigger_mask |= HALO_RT_TRIG_DET_R_REM_IRQ;
        bm->hotswap_event_edge = true;
    }
    if (!det_l_present) {
        bm->cells[HALO_CELL_LEFT_DETACHABLE].present = false;
        bm->rt_trigger_mask |= HALO_RT_TRIG_DET_L_REM_IRQ;
        bm->hotswap_event_edge = true;
    }
    if (wet_int_active) {
        /* WET_INT is wired-OR across L and R; fail safe on BOTH sides until U2.P5 isolates side. */
        bm->wet_cutoff_left = true;
        bm->wet_cutoff_right = true;
        bm->rt_trigger_mask |= HALO_RT_TRIG_WET_INT_IRQ;
    }

    uint8_t healthy = 0u;
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        if (bm->cells[i].present && bm->cells[i].hw_prot_flags == HALO_HW_PROT_NONE) {
            healthy++;
        }
    }
    bm->present_cell_count = healthy;
    bm->active_healthy_cell_count = healthy;
    bm->hotswap_in_progress = (!det_r_present || !det_l_present);
    recompute_rt_cell_tier(bm, cfg);
}

void halo_bat_on_comm_or_sensor_fault(halo_battery_mgr_t *bm, const halo_board_config_t *cfg,
                                      uint32_t trigger_bits) {
    if (!bm || !cfg) return;
    bm->rt_trigger_mask |= trigger_bits;
    if ((trigger_bits & (HALO_RT_TRIG_I2C_COMM_FAULT | HALO_RT_TRIG_ADC_SENSOR_FAULT)) != 0u) {
        bm->consecutive_comm_or_sensor_faults++;
        bm->sample_error_count++;
    }
    recompute_rt_cell_tier(bm, cfg);
}

void halo_bat_set_hw_bus_faults(halo_battery_mgr_t *bm, bool conflict_0x55, bool bmi270_level_fault) {
    if (!bm) return;
    bm->i2c_conflict_0x55 = conflict_0x55;
    bm->bmi270_level_fault = bmi270_level_fault;
}

halo_status_t halo_bat_poll(halo_battery_mgr_t *bm, const halo_hal_t *hal, const halo_board_config_t *cfg) {
    if (!bm || !hal || !cfg || !hal->power_hw.sample_cell) return HALO_ERR_INVALID_ARG;

    bm->hw_protection_primary = true;
    bm->hotswap_event_edge = false;
    bm->any_hw_prot_tripped = false;
    bm->unknown_channel_mask = 0u;
    bm->charger_jeita_paused = false;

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
    uint32_t measured_soc_count = 0u;
    uint32_t usable_soc_count = 0u;
    uint32_t det_present_count = 0u;
    uint32_t base_present_count = 0u;
    bool det_above_cutoff = false;
    uint32_t soc_sum = 0u;
    uint16_t max_v = 0u;
    int16_t max_t = -400;
    bool any_temp_valid = false;

    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        halo_cell_sample_t s;
        memset(&s, 0, sizeof(s));
        halo_status_t st = hal->power_hw.sample_cell(hal->power_hw.ctx, (halo_cell_slot_t)i, &s);
        if (st != HALO_OK) {
            bm->sample_error_count++;
            bm->cells[i].meas_state = HALO_MEAS_UNAVAILABLE;
            bm->cells[i].valid_mask = HALO_CELL_VALID_NONE;
            bm->unknown_channel_mask |= (uint8_t)(1u << i);
            continue;
        }
        /* If dual-BQ27427 0x55 I2C conflict is active, fuel-gauge channels are NOT trustworthy. */
        if (bm->i2c_conflict_0x55 && s.present) {
            s.meas_state = HALO_MEAS_UNAVAILABLE;
            s.valid_mask &= (uint8_t)(~(HALO_CELL_VALID_VOLTAGE | HALO_CELL_VALID_CURRENT | HALO_CELL_VALID_SOC));
        }

        if (s.present != bm->prev_present[i]) {
            bm->hotswap_event_edge = true;
            bm->prev_present[i] = s.present;
        }

        if (s.present && (s.meas_state == HALO_MEAS_UNAVAILABLE || s.valid_mask == HALO_CELL_VALID_NONE)) {
            bm->unknown_channel_mask |= (uint8_t)(1u << i);
        }

        if (s.hw_prot_observable && s.hw_prot_flags != HALO_HW_PROT_NONE) {
            bm->any_hw_prot_tripped = true;
        }

        if (s.present) {
            present_count++;
            bool soc_valid = (s.meas_state != HALO_MEAS_UNAVAILABLE) && ((s.valid_mask & HALO_CELL_VALID_SOC) != 0u);
            bool v_valid = (s.meas_state != HALO_MEAS_UNAVAILABLE) && ((s.valid_mask & HALO_CELL_VALID_VOLTAGE) != 0u);
            bool t_valid = (s.meas_state != HALO_MEAS_UNAVAILABLE) && ((s.valid_mask & HALO_CELL_VALID_TEMP) != 0u);

            if (soc_valid) {
                soc_sum += s.soc_pct;
                usable_soc_count++;
                if (s.meas_state == HALO_MEAS_MEASURED) {
                    measured_soc_count++;
                }
            }
            if (v_valid && s.voltage_mv > max_v) {
                max_v = s.voltage_mv;
            }
            if (t_valid) {
                if (!any_temp_valid || s.temp_c_x10 > max_t) {
                    max_t = s.temp_c_x10;
                    any_temp_valid = true;
                }
            }
            if (s.role == HALO_CELL_ROLE_DETACHABLE) {
                det_present_count++;
                if (v_valid && s.voltage_mv > bm->sw_cutoff_mv) det_above_cutoff = true;
            } else {
                base_present_count++;
            }
        }

        /* Dynamic per-cell BQ25170 charge gating: stop charging on wet fault, HW prot, I2C conflict, or >45C JEITA. */
        bool temp_ok_for_chg = (s.meas_state != HALO_MEAS_UNAVAILABLE) &&
                               ((s.valid_mask & HALO_CELL_VALID_TEMP) != 0u) &&
                               (s.temp_c_x10 < cfg->cell_charge_max_c_x10) &&
                               (s.temp_c_x10 > 0);
        if (bm->usbc_power_present && s.present && !temp_ok_for_chg &&
            ((s.valid_mask & HALO_CELL_VALID_TEMP) != 0u) &&
            s.temp_c_x10 >= cfg->cell_charge_max_c_x10) {
            bm->charger_jeita_paused = true;
        }
        bool allow_chg = bm->usbc_power_present && s.present &&
                         !wet_l && !wet_r && !bm->i2c_conflict_0x55 &&
                         (s.hw_prot_flags == HALO_HW_PROT_NONE) &&
                         temp_ok_for_chg &&
                         (s.soc_pct < 100u);
        if (cfg->charger_stat_ce_routed) {
            if (hal->power_hw.set_charge_enable) {
                (void)hal->power_hw.set_charge_enable(hal->power_hw.ctx, (halo_cell_slot_t)i, allow_chg);
                s.charging = allow_chg;
            }
            /* Update charger_state only if charger observability is present (else preserve UNKNOWN). */
            if ((s.valid_mask & HALO_CELL_VALID_CHARGER) != 0u) {
                if (!s.present) {
                    s.charger_state = HALO_CHG_IDLE;
                } else if (wet_l || wet_r || s.hw_prot_flags != HALO_HW_PROT_NONE) {
                    s.charger_state = HALO_CHG_FAULT;
                } else if (bm->usbc_power_present && !temp_ok_for_chg) {
                    s.charger_state = HALO_CHG_THERMAL_PAUSED;
                } else if (allow_chg) {
                    s.charger_state = HALO_CHG_CHARGING;
                } else if (bm->usbc_power_present && s.soc_pct >= 100u) {
                    s.charger_state = HALO_CHG_DONE;
                } else {
                    s.charger_state = HALO_CHG_IDLE;
                }
            }
        } else {
            /* IC01-R1 D09 honesty: 4x BQ25170 STAT/CE are unwired; FW cannot gate or read HW charger state. */
            s.charging = false;
            s.charger_state = HALO_CHG_UNKNOWN;
            s.valid_mask &= (uint8_t)(~HALO_CELL_VALID_CHARGER);
        }
        bm->cells[i] = s;
    }

    bm->vsys_mv = max_v;
    if (usable_soc_count > 0u) {
        bm->aggregate_soc_pct = (uint8_t)((soc_sum + (usable_soc_count / 2u)) / usable_soc_count);
        if (present_count > 0u && measured_soc_count == present_count && bm->unknown_channel_mask == 0u) {
            bm->aggregate_soc_state = HALO_MEAS_MEASURED;
        } else {
            bm->aggregate_soc_state = HALO_MEAS_ESTIMATED;
        }
    } else {
        bm->aggregate_soc_pct = 0u;
        bm->aggregate_soc_state = HALO_MEAS_UNAVAILABLE;
    }

    bm->max_cell_temp_c_x10 = any_temp_valid ? max_t : 250;
    bm->hotswap_in_progress = (det_present_count < 2u);
    bm->present_cell_count = (uint8_t)present_count;

    uint8_t healthy_cells = 0u;
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        const halo_cell_sample_t *c = &bm->cells[i];
        bool side_wet = ((i == HALO_CELL_LEFT_BASE || i == HALO_CELL_LEFT_DETACHABLE) && bm->wet_cutoff_left) ||
                        ((i == HALO_CELL_RIGHT_BASE || i == HALO_CELL_RIGHT_DETACHABLE) && bm->wet_cutoff_right);
        bool v_valid = (c->meas_state != HALO_MEAS_UNAVAILABLE) && ((c->valid_mask & HALO_CELL_VALID_VOLTAGE) != 0u);
        bool v_ok = (!v_valid) || (c->voltage_mv > 3000u);
        if (c->present && c->hw_prot_flags == HALO_HW_PROT_NONE && !side_wet && v_ok) {
            healthy_cells++;
        }
    }
    bm->active_healthy_cell_count = healthy_cells;
    if (bm->any_hw_prot_tripped) {
        bm->rt_trigger_mask |= HALO_RT_TRIG_HW_PROT_FAULT;
    }
    if (bm->wet_cutoff_left || bm->wet_cutoff_right) {
        bm->rt_trigger_mask |= HALO_RT_TRIG_WET_INT_IRQ;
    } else {
        bm->rt_trigger_mask &= ~HALO_RT_TRIG_WET_INT_IRQ;
    }
    if (!bm->any_hw_prot_tripped) {
        bm->rt_trigger_mask &= ~HALO_RT_TRIG_HW_PROT_FAULT;
    }
    if (bm->unknown_channel_mask == 0u && !bm->i2c_conflict_0x55) {
        bm->consecutive_comm_or_sensor_faults = 0u;
        bm->rt_trigger_mask &= ~(HALO_RT_TRIG_I2C_COMM_FAULT | HALO_RT_TRIG_ADC_SENSOR_FAULT);
    } else if (present_count > 0u && usable_soc_count == 0u && max_v == 0u) {
        bm->consecutive_comm_or_sensor_faults++;
        bm->rt_trigger_mask |= HALO_RT_TRIG_ADC_SENSOR_FAULT;
    }
    recompute_rt_cell_tier(bm, cfg);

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
    } else if (usable_soc_count > 0u && max_v > 0u) {
        if (!bm->low_battery_latched) {
            if (bm->vsys_mv <= bm->sw_cutoff_mv || bm->aggregate_soc_pct <= 10u) {
                bm->low_battery_latched = true;
            }
        } else {
            if (bm->vsys_mv >= bm->sw_recovery_mv && bm->aggregate_soc_pct >= 15u) {
                bm->low_battery_latched = false;
            }
        }
    }

    halo_bat_refresh_fault_codes(bm, cfg->skin_ntc_valid_mask, 0);
    return HALO_OK;
}

void halo_bat_refresh_fault_codes(halo_battery_mgr_t *bm, uint8_t skin_ntc_valid_mask, int thermal_state) {
    if (!bm) return;
    bm->active_fault_count = 0u;

    if (bm->wet_cutoff_left) push_fault_code(bm, HALO_FCODE_WET_CUTOFF_LEFT);
    if (bm->wet_cutoff_right) push_fault_code(bm, HALO_FCODE_WET_CUTOFF_RIGHT);

    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        uint16_t f = bm->cells[i].hw_prot_flags;
        if (f & HALO_HW_PROT_OV) push_fault_code(bm, HALO_FCODE_HW_PROT_OV);
        if (f & HALO_HW_PROT_UV) push_fault_code(bm, HALO_FCODE_HW_PROT_UV);
        if (f & HALO_HW_PROT_OC) push_fault_code(bm, HALO_FCODE_HW_PROT_OC);
        if (f & HALO_HW_PROT_SC) push_fault_code(bm, HALO_FCODE_HW_PROT_SC);
    }

    if (bm->low_battery_latched) push_fault_code(bm, HALO_FCODE_LOW_BATTERY_3P20V);
    if (thermal_state == 1) push_fault_code(bm, HALO_FCODE_THERMAL_WARN);
    else if (thermal_state == 2) push_fault_code(bm, HALO_FCODE_THERMAL_CRITICAL);
    else if (thermal_state == 3) push_fault_code(bm, HALO_FCODE_THERMAL_SHUTDOWN);

    if (bm->i2c_conflict_0x55) push_fault_code(bm, HALO_FCODE_I2C_CONFLICT_0X55);
    if (bm->unknown_channel_mask != 0u) push_fault_code(bm, HALO_FCODE_CELL_TELEM_UNAVAIL);
    if (bm->bmi270_level_fault) push_fault_code(bm, HALO_FCODE_BMI270_LEVEL_FAULT);
    if ((skin_ntc_valid_mask & 0x03u) != 0x03u) push_fault_code(bm, HALO_FCODE_SKIN_NTC_UNAVAIL);
    if (bm->charger_jeita_paused) push_fault_code(bm, HALO_FCODE_CHARGER_JEITA_PAUSE);
    if (bm->priority == HALO_DISCHARGE_BASE_ONLY_DERATED) push_fault_code(bm, HALO_FCODE_HOTSWAP_DERATED);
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

const char *halo_bat_tier_name(halo_cell_tier_t tier) {
    switch (tier) {
        case HALO_TIER_4CELL_NORMAL: return "TIER_4CELL_NORMAL";
        case HALO_TIER_3CELL_DEGRADED: return "TIER_3CELL_DEGRADED_320MW_CAND";
        case HALO_TIER_2CELL_DEGRADED: return "TIER_2CELL_DEGRADED_220MW_CAND";
        case HALO_TIER_1CELL_EMERGENCY: return "TIER_1CELL_EMERGENCY_120MW_SHUTDOWN";
        case HALO_TIER_0CELL_LOCKOUT:
        default: return "TIER_0CELL_LOCKOUT";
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

const char *halo_bat_meas_state_name(halo_meas_state_t st) {
    switch (st) {
        case HALO_MEAS_MEASURED: return "measured";
        case HALO_MEAS_ESTIMATED: return "estimated";
        case HALO_MEAS_UNAVAILABLE:
        default: return "unavailable";
    }
}

const char *halo_bat_charger_state_name(halo_charger_state_t st) {
    switch (st) {
        case HALO_CHG_IDLE: return "idle";
        case HALO_CHG_CHARGING: return "charging";
        case HALO_CHG_DONE: return "done";
        case HALO_CHG_FAULT: return "fault";
        case HALO_CHG_THERMAL_PAUSED: return "thermal_paused";
        case HALO_CHG_UNKNOWN:
        default: return "unknown";
    }
}

const char *halo_bat_telemetry_capability_name(const halo_battery_mgr_t *bm) {
    if (!bm) return "unmeasured_estimated";
    if (bm->aggregate_soc_state == HALO_MEAS_MEASURED && bm->unknown_channel_mask == 0u && !bm->i2c_conflict_0x55) {
        return "full_measured";
    }
    if (bm->aggregate_soc_state == HALO_MEAS_UNAVAILABLE) {
        return "unmeasured_estimated";
    }
    return "degraded_partial";
}

const char *halo_bat_soc_source_name(const halo_battery_mgr_t *bm) {
    if (!bm) return "unknown";
    switch (bm->aggregate_soc_state) {
        case HALO_MEAS_MEASURED: return "measured";
        case HALO_MEAS_ESTIMATED: return "estimated";
        case HALO_MEAS_UNAVAILABLE:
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
    if (bm->wet_cutoff_left || bm->wet_cutoff_right || bm->any_hw_prot_tripped || bm->i2c_conflict_0x55) {
        return false;
    }
    if (bm->usbc_power_present) return true;
    if (bm->aggregate_soc_state == HALO_MEAS_UNAVAILABLE) return false;
    return (!bm->low_battery_latched && bm->aggregate_soc_pct >= 30u);
}
