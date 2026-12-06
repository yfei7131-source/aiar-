#include "halo/core/battery_mgr.h"
#include "halo/drivers/esp32s3_r1d_hal.h"
#include <string.h>

/* TI BQ27427 SLUUCD5B TRM & 71 mAh Bank Physics Constants (IC01-R1-H CE-FW-01..04).
 * NOTE: Async timeout (3000 ms), retry cap (3), and backoff (5 s / 15 s) are engineering
 * candidates based on typical 0.5..2.0 s BQ27427 SOFT_RESET + OCV settle time; physical EVT
 * validation on real BQ27427YZFR silicon remains required. */
#define HALO_BQ27427_OCV_RELAX_MS          (60000u) /* >= 60 s TI BQ27427 OCV Wait Time */
#define HALO_BQ27427_QUIT_CURR_BANK_MA     (5)      /* <= 5 mA per 71 mAh bank (~C/14 Quit Current) */
#define HALO_BQ27427_DV_STABLE_MV          (4u)     /* <= 4 mV voltage drift across relaxation window */
#define HALO_BQ27427_RESYNC_TIMEOUT_MS     (3000u)  /* Candidate 3.0 s async completion timeout */
#define HALO_BQ27427_RESYNC_MAX_RETRIES    (3u)     /* Strict bounded retry cap (zero reset storms) */
#define HALO_BQ27427_RESYNC_BACKOFF_1_MS   (5000u)  /* Candidate 5.0 s backoff after 1st timeout/err */
#define HALO_BQ27427_RESYNC_BACKOFF_2_MS   (15000u) /* Candidate 15.0 s backoff after 2nd timeout/err */
#define HALO_CELL_VOLT_MIN_VALID_MV        (2500u)  /* Below 2.50 V = abnormal/short ADC fault */
#define HALO_CELL_VOLT_MAX_VALID_MV        (4450u)  /* Above 4.45 V = abnormal/open-rail fault */
#define HALO_DUAL_FG_DESYNC_MAX_PCT        (20u)    /* > 20% Right vs Left bank divergence = desync */
#define HALO_OCV_VS_FG_MAX_ERR_PCT         (15u)    /* > 15% FG vs relaxed ADC1 OCV -> untrusted */

uint8_t halo_bat_adc_ocv_mv_to_soc(uint16_t ocv_mv) {
    static const uint16_t k_mv[11] = {
        3200u, 3450u, 3620u, 3700u, 3750u, 3800u, 3860u, 3930u, 4010u, 4100u, 4180u
    };
    static const uint8_t k_soc[11] = {
        0u, 10u, 20u, 30u, 40u, 50u, 60u, 70u, 80u, 90u, 100u
    };
    if (ocv_mv <= k_mv[0]) return 0u;
    if (ocv_mv >= k_mv[10]) return 100u;
    for (size_t i = 0; i < 10u; ++i) {
        if (ocv_mv >= k_mv[i] && ocv_mv <= k_mv[i + 1u]) {
            uint32_t num = (uint32_t)(ocv_mv - k_mv[i]) * (uint32_t)(k_soc[i + 1u] - k_soc[i]);
            uint32_t den = (uint32_t)(k_mv[i + 1u] - k_mv[i]);
            return (uint8_t)(k_soc[i] + (num + (den / 2u)) / den);
        }
    }
    return 100u;
}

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
    bm->hw_shed_n_asserted = false;
    bm->u2_int_n_pending = false;
    bm->bq27427_series_current_valid = false;
    bm->right_bank_ma = 0;
    bm->left_bank_ma = 0;
    bm->shed_state = HALO_SHED_STATE_NORMAL;
    bm->hw_shed_released_ms = 0u;
    bm->hw_shed_irq_count = 0u;
    bm->u2_int_irq_count = 0u;
    bm->soc_provenance = HALO_SOC_PROV_INVALID;
    bm->prev_usbc_power_present = false;
    bm->ocv_resync_pending = false;
    bm->ocv_resync_in_progress = false;
    bm->dual_fg_desync = false;
    bm->abnormal_cell_voltage = false;
    bm->vbus_unplug_ms = 0u;
    bm->relax_anchor_mv = 0u;
    bm->right_bank_soc_pct = 0u;
    bm->left_bank_soc_pct = 0u;
    bm->right_bank_synced = true;
    bm->left_bank_synced = true;
    bm->ocv_resync_count = 0u;
    bm->ocv_resync_error_count = 0u;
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
        bm->shed_state = HALO_SHED_STATE_EMERGENCY_SHUTDOWN;
        return;
    }

    if (bm->hw_shed_n_asserted) {
        /* R1-D Hardware-Protection-First invariant: while HW_SHED_N (GPIO35) is LOW,
         * never raise cap above 2-cell (<=220 mW) or 1-cell emergency (<=100 mW), and lock HW_ACTIVE. */
        bm->shed_state = (healthy <= 1u && !bm->usbc_power_present)
                             ? HALO_SHED_STATE_EMERGENCY_SHUTDOWN
                             : HALO_SHED_STATE_HW_ACTIVE;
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
        bm->active_shed_budget_us = cfg->hw_fast_shed_assist_present
                                        ? (cfg->tier2_hw_assisted_shed_budget_us > 0u ? cfg->tier2_hw_assisted_shed_budget_us : 3000u)
                                        : (cfg->tier2_shed_budget_us > 0u ? cfg->tier2_shed_budget_us : 500u);
        bm->emergency_shutdown_required = false;
        bm->rt_trigger_mask |= HALO_RT_TRIG_CELL_LOSS;
    } else if (healthy == 1u) {
        bm->active_tier = HALO_TIER_1CELL_EMERGENCY;
        bm->effective_power_cap_mw = cfg->tier1_emergency_cap_mw > 0u ? cfg->tier1_emergency_cap_mw : 100u;
        bm->active_shed_budget_us = 0u;
        bm->emergency_shutdown_required = true;
        bm->safe_state_latched = true;
        bm->shed_state = HALO_SHED_STATE_EMERGENCY_SHUTDOWN;
        bm->rt_trigger_mask |= HALO_RT_TRIG_CELL_LOSS;
    } else {
        bm->active_tier = HALO_TIER_0CELL_LOCKOUT;
        bm->effective_power_cap_mw = 0u;
        bm->active_shed_budget_us = 0u;
        bm->emergency_shutdown_required = true;
        bm->safe_state_latched = true;
        bm->shed_state = HALO_SHED_STATE_EMERGENCY_SHUTDOWN;
        bm->rt_trigger_mask |= HALO_RT_TRIG_CELL_LOSS;
    }

    /* Hardware-protection-first clamps:
     * - While EMERGENCY_SHUTDOWN is latched, NEVER raise cap above <= 100 mW until safe recovery clears it!
     * - While HW_SHED_N active or in RECOVERY_HOLD, NEVER raise cap above <= 220 mW! */
    if (bm->shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN) {
        uint16_t emerg_cap = cfg->tier1_emergency_cap_mw > 0u ? cfg->tier1_emergency_cap_mw : 100u;
        if (bm->effective_power_cap_mw > emerg_cap) {
            bm->effective_power_cap_mw = emerg_cap;
        }
        bm->emergency_shutdown_required = true;
        bm->safe_state_latched = true;
    } else if ((bm->hw_shed_n_asserted || bm->shed_state == HALO_SHED_STATE_RECOVERY_HOLD) &&
        bm->effective_power_cap_mw > (cfg->tier2_degraded_cap_mw > 0u ? cfg->tier2_degraded_cap_mw : 220u)) {
        bm->effective_power_cap_mw = cfg->tier2_degraded_cap_mw > 0u ? cfg->tier2_degraded_cap_mw : 220u;
    }
}

/* Deterministic O(1) HW_SHED_N (U1.40 / GPIO35) Edge ISR Entry.
 * Active-LOW open-drain interrupt from PCB1 U19 (TI TLV9022DSGR + REF3312AIDBZR per fixed R1-F
 * HARDWARE_INTERFACE v1.6.0-ic01-r1f @ 32aa4c89; upstream R1F-HW-CMRR-01 under parallel MASTER ECO)
 * OR wired-OR Q_SHED_DET (DET_L_REM / DET_R_REM). */
void halo_bat_on_hw_shed_n_irq(halo_battery_mgr_t *bm, const halo_board_config_t *cfg,
                               bool hw_shed_n_low, uint64_t now_ms) {
    if (!bm || !cfg) return;
    bm->hw_shed_irq_count++;
    if (hw_shed_n_low) {
        bm->hw_shed_n_asserted = true;
        bm->shed_state = HALO_SHED_STATE_HW_ACTIVE;
        bm->rt_trigger_mask |= HALO_RT_TRIG_HW_SHED_N_IRQ;
    } else {
        /* HW_SHED_N released HIGH -> MUST NOT immediately re-enable loads; enter RECOVERY_HOLD! */
        bm->hw_shed_n_asserted = false;
        if (bm->shed_state == HALO_SHED_STATE_HW_ACTIVE) {
            bm->shed_state = HALO_SHED_STATE_RECOVERY_HOLD;
            bm->hw_shed_released_ms = now_ms;
        }
    }
    recompute_rt_cell_tier(bm, cfg);
}

void halo_bat_on_u2_int_n_irq(halo_battery_mgr_t *bm) {
    if (!bm) return;
    bm->u2_int_n_pending = true;
    bm->u2_int_irq_count++;
    bm->rt_trigger_mask |= HALO_RT_TRIG_U2_INT_N_IRQ;
}

/* Deterministic Safe Recovery Gate: prevents premature re-enable of Wi-Fi/audio/optical loads. */
bool halo_bat_evaluate_safe_recovery(halo_battery_mgr_t *bm, const halo_board_config_t *cfg, uint64_t now_ms) {
    if (!bm || !cfg) return false;
    if (bm->shed_state == HALO_SHED_STATE_NORMAL) return true;
    if (bm->hw_shed_n_asserted || bm->shed_state == HALO_SHED_STATE_HW_ACTIVE) return false;
    if (bm->shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN && !bm->usbc_power_present) return false;
    if (bm->wet_cutoff_left || bm->wet_cutoff_right || bm->any_hw_prot_tripped) return false;
    if ((bm->rt_trigger_mask & HALO_RT_TRIG_WATCHDOG_FAULT) != 0u) return false;

    uint16_t dwell = cfg->hw_shed_recovery_dwell_ms > 0u ? cfg->hw_shed_recovery_dwell_ms : 500u;
    if (now_ms < bm->hw_shed_released_ms || (now_ms - bm->hw_shed_released_ms) < (uint64_t)dwell) {
        return false;
    }
    bool rail_stable = bm->usbc_power_present ||
                       (bm->vsys_mv >= cfg->sw_recovery_voltage_mv && bm->active_healthy_cell_count >= 3u);
    if (!rail_stable) {
        return false;
    }
    bm->shed_state = HALO_SHED_STATE_NORMAL;
    bm->safe_state_latched = false;
    bm->rt_trigger_mask &= ~HALO_RT_TRIG_HW_SHED_N_IRQ;
    recompute_rt_cell_tier(bm, cfg);
    return true;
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

    /* IC01-R1-F M01 (FW02-R1E-GAP-01):
     * 1. Detect abnormal cell voltage (<2500 mV or >4450 mV) on any present cell.
     * 2. Compute per-bank SOC & ADC1 voltage averages for charge-blind estimation and dual-FG desync check.
     * 3. Never mark charge-blind / post-charge unrelaxed / desynced / abnormal SOC as MEASURED! */
    bm->abnormal_cell_voltage = false;
    uint32_t valid_v_sum = 0u, valid_v_cnt = 0u;
    uint32_t r_soc_sum = 0u, r_soc_cnt = 0u, l_soc_sum = 0u, l_soc_cnt = 0u;
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        const halo_cell_sample_t *c = &bm->cells[i];
        if (!c->present) continue;
        bool v_valid = (c->meas_state != HALO_MEAS_UNAVAILABLE) && ((c->valid_mask & HALO_CELL_VALID_VOLTAGE) != 0u);
        bool s_valid = (c->meas_state != HALO_MEAS_UNAVAILABLE) && ((c->valid_mask & HALO_CELL_VALID_SOC) != 0u);
        if (v_valid) {
            if (c->voltage_mv < HALO_CELL_VOLT_MIN_VALID_MV || c->voltage_mv > HALO_CELL_VOLT_MAX_VALID_MV) {
                bm->abnormal_cell_voltage = true;
            } else {
                valid_v_sum += c->voltage_mv;
                valid_v_cnt++;
            }
        }
        if (s_valid) {
            if (i == HALO_CELL_RIGHT_BASE || i == HALO_CELL_RIGHT_DETACHABLE) {
                r_soc_sum += c->soc_pct;
                r_soc_cnt++;
            } else {
                l_soc_sum += c->soc_pct;
                l_soc_cnt++;
            }
        }
    }
    uint16_t avg_valid_v = (valid_v_cnt > 0u) ? (uint16_t)((valid_v_sum + (valid_v_cnt / 2u)) / valid_v_cnt) : 0u;
    bm->right_bank_soc_pct = (r_soc_cnt > 0u) ? (uint8_t)((r_soc_sum + (r_soc_cnt / 2u)) / r_soc_cnt) : 0u;
    bm->left_bank_soc_pct = (l_soc_cnt > 0u) ? (uint8_t)((l_soc_sum + (l_soc_cnt / 2u)) / l_soc_cnt) : 0u;

    bm->dual_fg_desync = false;
    if (cfg->bq27427_series_sense_routed && r_soc_cnt > 0u && l_soc_cnt > 0u) {
        uint8_t diff = (bm->right_bank_soc_pct > bm->left_bank_soc_pct)
                           ? (uint8_t)(bm->right_bank_soc_pct - bm->left_bank_soc_pct)
                           : (uint8_t)(bm->left_bank_soc_pct - bm->right_bank_soc_pct);
        if (diff > HALO_DUAL_FG_DESYNC_MAX_PCT) {
            bm->dual_fg_desync = true;
        }
    }

    uint64_t now_ms = (hal->time.now_ms) ? hal->time.now_ms(hal->time.ctx) : 0u;
    if (cfg->bq27427_series_sense_routed) {
        if (bm->usbc_power_present) {
            /* BQ25170 chargers inject current UPSTREAM of BQ27427 -> FG is blind to charge current!
             * Start a new charge-blind session on rising VBUS edge and invalidate both banks' OCV freshness. */
            if (!bm->prev_usbc_power_present) {
                bm->charge_blind_session_id++;
            }
            bm->ocv_resync_pending = true;
            bm->ocv_resync_in_progress = false;
            bm->ocv_resync_fault_latched = false;
            bm->right_bank_synced = false;
            bm->left_bank_synced = false;
            bm->vbus_unplug_ms = now_ms;
            bm->relax_anchor_mv = avg_valid_v;
            for (int b = 0; b < 2; ++b) {
                memset(&bm->bank_sync[b], 0, sizeof(bm->bank_sync[b]));
                bm->bank_sync[b].state = HALO_OCV_SYNC_WAIT_RELAX;
                bm->bank_sync[b].session_id = bm->charge_blind_session_id;
            }
        } else if (bm->prev_usbc_power_present && !bm->usbc_power_present) {
            /* VBUS unplugged (complete or interrupted charge) -> begin >=60s TI OCV relaxation window */
            bm->ocv_resync_pending = true;
            bm->ocv_resync_in_progress = false;
            bm->ocv_resync_fault_latched = false;
            bm->vbus_unplug_ms = now_ms;
            bm->relax_anchor_mv = avg_valid_v;
            for (int b = 0; b < 2; ++b) {
                memset(&bm->bank_sync[b], 0, sizeof(bm->bank_sync[b]));
                bm->bank_sync[b].state = HALO_OCV_SYNC_WAIT_RELAX;
                bm->bank_sync[b].session_id = bm->charge_blind_session_id;
            }
        }
    }
    bm->prev_usbc_power_present = bm->usbc_power_present;

    if (bm->abnormal_cell_voltage || bm->i2c_conflict_0x55) {
        bm->aggregate_soc_pct = 0u;
        bm->aggregate_soc_state = HALO_MEAS_UNAVAILABLE;
        bm->soc_provenance = HALO_SOC_PROV_INVALID;
    } else if (cfg->bq27427_series_sense_routed && bm->usbc_power_present) {
        /* Charge-blind VBUS charging: estimate SOC from 4-ch ADC1 voltage OCV LUT (NEVER MEASURED!) */
        if (valid_v_cnt > 0u) {
            bm->aggregate_soc_pct = halo_bat_adc_ocv_mv_to_soc(avg_valid_v);
            bm->aggregate_soc_state = HALO_MEAS_ESTIMATED;
            bm->soc_provenance = HALO_SOC_PROV_ESTIMATED;
        } else {
            bm->aggregate_soc_pct = 0u;
            bm->aggregate_soc_state = HALO_MEAS_UNAVAILABLE;
            bm->soc_provenance = HALO_SOC_PROV_INVALID;
        }
    } else if (cfg->bq27427_series_sense_routed && (bm->ocv_resync_pending || bm->dual_fg_desync)) {
        /* Post-charge awaiting >=60s/<=5mA OCV re-sync OR dual-FG desync -> STALE (never MEASURED!) */
        if (valid_v_cnt > 0u) {
            bm->aggregate_soc_pct = halo_bat_adc_ocv_mv_to_soc(avg_valid_v);
            bm->aggregate_soc_state = HALO_MEAS_ESTIMATED;
            bm->soc_provenance = HALO_SOC_PROV_STALE;
        } else {
            bm->aggregate_soc_pct = 0u;
            bm->aggregate_soc_state = HALO_MEAS_UNAVAILABLE;
            bm->soc_provenance = HALO_SOC_PROV_INVALID;
        }
    } else if (usable_soc_count > 0u) {
        bm->aggregate_soc_pct = (uint8_t)((soc_sum + (usable_soc_count / 2u)) / usable_soc_count);
        if (present_count > 0u && measured_soc_count == present_count && bm->unknown_channel_mask == 0u) {
            bm->aggregate_soc_state = HALO_MEAS_MEASURED;
            bm->soc_provenance = HALO_SOC_PROV_MEASURED;
        } else {
            bm->aggregate_soc_state = HALO_MEAS_ESTIMATED;
            bm->soc_provenance = HALO_SOC_PROV_ESTIMATED;
        }
    } else {
        bm->aggregate_soc_pct = 0u;
        bm->aggregate_soc_state = HALO_MEAS_UNAVAILABLE;
        bm->soc_provenance = HALO_SOC_PROV_INVALID;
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
        bool v_ok = (!v_valid) || (c->voltage_mv > 3000u && c->voltage_mv <= HALO_CELL_VOLT_MAX_VALID_MV);
        if (c->present && c->hw_prot_flags == HALO_HW_PROT_NONE && !side_wet && v_ok) {
            healthy_cells++;
        }
    }
    bm->active_healthy_cell_count = healthy_cells;
    /* R1-D Dual BQ27427 series current aggregation (Right I2C0 0x55 + Left I2C1 0x55) */
    if (cfg->bq27427_series_sense_routed && !bm->i2c_conflict_0x55) {
        int32_t r_ma = 0, l_ma = 0;
        bool any_i = false;
        for (int i = 0; i < HALO_CELL_COUNT; ++i) {
            if (bm->cells[i].present && ((bm->cells[i].valid_mask & HALO_CELL_VALID_CURRENT) != 0u)) {
                any_i = true;
                if (i == HALO_CELL_RIGHT_BASE || i == HALO_CELL_RIGHT_DETACHABLE) {
                    r_ma += bm->cells[i].current_ma;
                } else {
                    l_ma += bm->cells[i].current_ma;
                }
            }
        }
        bm->right_bank_ma = r_ma;
        bm->left_bank_ma = l_ma;
        bm->bq27427_series_current_valid = any_i;
    } else {
        bm->right_bank_ma = 0;
        bm->left_bank_ma = 0;
        bm->bq27427_series_current_valid = false;
    }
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

static void schedule_bank_retry_or_fallback(halo_battery_mgr_t *bm, halo_bq27427_bank_sync_t *bs,
                                            uint64_t now_ms) {
    bm->ocv_resync_error_count++;
    if (bs->attempts < HALO_BQ27427_RESYNC_MAX_RETRIES) {
        uint64_t backoff = (bs->attempts <= 1u) ? (uint64_t)HALO_BQ27427_RESYNC_BACKOFF_1_MS
                                                : (uint64_t)HALO_BQ27427_RESYNC_BACKOFF_2_MS;
        bs->next_retry_ms = now_ms + backoff;
        bs->state = HALO_OCV_SYNC_BACKOFF;
    } else {
        bs->state = HALO_OCV_SYNC_FAILED_FALLBACK;
        bm->ocv_resync_fault_latched = true;
    }
}

static void step_single_bq27427_bank_async(halo_battery_mgr_t *bm, halo_esp32s3_r1d_driver_t *drv,
                                           int bank_idx, uint8_t adc_ocv_soc, uint64_t now_ms) {
    bool is_left = (bank_idx == 1);
    halo_bq27427_bank_sync_t *bs = &bm->bank_sync[bank_idx];

    if (bs->state == HALO_OCV_SYNC_IDLE) {
        bs->state = HALO_OCV_SYNC_WAIT_RELAX;
        bs->session_id = bm->charge_blind_session_id;
    }
    if (bs->state == HALO_OCV_SYNC_DONE) {
        return;
    }

    /* Terminal fallback: ZERO SOFT_RESET commands issued; passively watch for natural OCV 0->1 re-learning! */
    if (bs->state == HALO_OCV_SYNC_FAILED_FALLBACK) {
        uint16_t flags = 0u;
        if (halo_esp32s3_bq27427_read_flags(drv, is_left, &flags) == HALO_OK) {
            bs->last_flags = flags;
            bool healthy = ((flags & HALO_BQ27427_FLAG_BAT_DET) != 0u) &&
                           ((flags & HALO_BQ27427_FLAG_ITPOR) == 0u) &&
                           ((flags & HALO_BQ27427_FLAG_CFGUPMODE) == 0u);
            if ((flags & HALO_BQ27427_FLAG_OCVTAKEN) == 0u) {
                bs->ocv_cleared_seen = true;
            } else if (healthy && bs->ocv_cleared_seen) {
                halo_bq27427_bank_sample_t samp = {0};
                if (halo_esp32s3_bq27427_read_bank(drv, is_left, &samp) == HALO_OK && samp.valid) {
                    uint8_t d = (samp.soc_pct > adc_ocv_soc) ? (uint8_t)(samp.soc_pct - adc_ocv_soc)
                                                             : (uint8_t)(adc_ocv_soc - samp.soc_pct);
                    if (d <= HALO_OCV_VS_FG_MAX_ERR_PCT) {
                        bs->last_soc_pct = samp.soc_pct;
                        if (is_left) bm->left_bank_soc_pct = samp.soc_pct;
                        else bm->right_bank_soc_pct = samp.soc_pct;
                        bs->fresh_ocv_observed = true;
                        bs->state = HALO_OCV_SYNC_DONE;
                    }
                }
            }
        }
        return;
    }

    if (bs->state == HALO_OCV_SYNC_BACKOFF) {
        if (now_ms < bs->next_retry_ms) {
            return;
        }
        bs->state = HALO_OCV_SYNC_WAIT_RELAX;
    }

    if (bs->state == HALO_OCV_SYNC_WAIT_RELAX) {
        if (now_ms < bm->vbus_unplug_ms || (now_ms - bm->vbus_unplug_ms) < (uint64_t)HALO_BQ27427_OCV_RELAX_MS) {
            return;
        }
        uint16_t flags = 0u;
        halo_status_t st = halo_esp32s3_bq27427_read_flags(drv, is_left, &flags);
        if (st != HALO_OK) {
            bs->attempts++;
            schedule_bank_retry_or_fallback(bm, bs, now_ms);
            return;
        }
        bs->last_flags = flags;
        if ((flags & HALO_BQ27427_FLAG_OCVTAKEN) == 0u) {
            bs->ocv_cleared_seen = true;
        }
        if ((flags & HALO_BQ27427_FLAG_ITPOR) != 0u || (flags & HALO_BQ27427_FLAG_BAT_DET) == 0u) {
            bs->attempts++;
            schedule_bank_retry_or_fallback(bm, bs, now_ms);
            return;
        }
        /* Natural 0->1 OCVTAKEN transition already observed during post-charge relaxation:
         * verify fresh bank sample matches ADC1 OCV before skipping SOFT_RESET! */
        if (bs->ocv_cleared_seen &&
            (flags & HALO_BQ27427_FLAG_OCVTAKEN) != 0u &&
            (flags & HALO_BQ27427_FLAG_CFGUPMODE) == 0u) {
            halo_bq27427_bank_sample_t samp = {0};
            if (halo_esp32s3_bq27427_read_bank(drv, is_left, &samp) == HALO_OK && samp.valid) {
                uint8_t d = (samp.soc_pct > adc_ocv_soc) ? (uint8_t)(samp.soc_pct - adc_ocv_soc)
                                                         : (uint8_t)(adc_ocv_soc - samp.soc_pct);
                if (d <= HALO_OCV_VS_FG_MAX_ERR_PCT) {
                    bs->last_soc_pct = samp.soc_pct;
                    if (is_left) bm->left_bank_soc_pct = samp.soc_pct;
                    else bm->right_bank_soc_pct = samp.soc_pct;
                    bs->fresh_ocv_observed = true;
                    bs->state = HALO_OCV_SYNC_DONE;
                    return;
                }
            }
        }

        /* CE-FW-01/02 FIX: NEVER trust stale pre-charge OCVTAKEN==1 without proving freshness!
         * Check CONTROL_STATUS.SS (SEALED) before issuing SOFT_RESET (0x0042) once. */
        uint16_t ctrl_st = 0u;
        st = halo_esp32s3_bq27427_read_control_status(drv, is_left, &ctrl_st);
        if (st != HALO_OK) {
            bs->attempts++;
            schedule_bank_retry_or_fallback(bm, bs, now_ms);
            return;
        }
        bs->last_ctrl_status = ctrl_st;
        if ((ctrl_st & HALO_BQ27427_CTRL_SS) != 0u) {
            /* SEALED gauge per TI SLUUCD5B: do NOT spam 0x0042, do NOT hardcode unseal keys! */
            bs->sealed_detected = true;
            bs->state = HALO_OCV_SYNC_FAILED_FALLBACK;
            bm->ocv_resync_fault_latched = true;
            bm->ocv_resync_error_count++;
            return;
        }

        bs->pre_cmd_ocv_taken = ((flags & HALO_BQ27427_FLAG_OCVTAKEN) != 0u);
        bs->ocv_cleared_seen = false;
        bs->attempts++;
        st = halo_esp32s3_bq27427_issue_soft_reset(drv, is_left);
        if (st == HALO_ERR_AUTH) {
            bs->sealed_detected = true;
            bs->state = HALO_OCV_SYNC_FAILED_FALLBACK;
            bm->ocv_resync_fault_latched = true;
            bm->ocv_resync_error_count++;
            return;
        }
        if (st != HALO_OK) {
            schedule_bank_retry_or_fallback(bm, bs, now_ms);
            return;
        }
        bs->cmd_sent_ms = now_ms;
        bs->state = HALO_OCV_SYNC_POLLING;

        /* Observe immediate OCVTAKEN clear (1->0) without expecting synchronous completion */
        uint16_t post_flags = 0u;
        if (halo_esp32s3_bq27427_read_flags(drv, is_left, &post_flags) == HALO_OK) {
            bs->last_flags = post_flags;
            if ((post_flags & HALO_BQ27427_FLAG_OCVTAKEN) == 0u) {
                bs->ocv_cleared_seen = true;
            }
        }
        return;
    }

    if (bs->state == HALO_OCV_SYNC_POLLING) {
        uint16_t flags = 0u;
        halo_status_t st = halo_esp32s3_bq27427_read_flags(drv, is_left, &flags);
        if (st != HALO_OK) {
            schedule_bank_retry_or_fallback(bm, bs, now_ms);
            return;
        }
        bs->last_flags = flags;
        if ((flags & HALO_BQ27427_FLAG_OCVTAKEN) == 0u) {
            bs->ocv_cleared_seen = true;
        }
        bool healthy = ((flags & HALO_BQ27427_FLAG_BAT_DET) != 0u) &&
                       ((flags & HALO_BQ27427_FLAG_ITPOR) == 0u) &&
                       ((flags & HALO_BQ27427_FLAG_CFGUPMODE) == 0u);
        bool ocv_now = ((flags & HALO_BQ27427_FLAG_OCVTAKEN) != 0u);
        /* Require proven 1->0->1 edge if OCVTAKEN was already 1 pre-command (prevents spoofed completion!) */
        bool fresh_edge = ocv_now && (!bs->pre_cmd_ocv_taken || bs->ocv_cleared_seen);

        if (healthy && fresh_edge) {
            halo_bq27427_bank_sample_t samp = {0};
            if (halo_esp32s3_bq27427_read_bank(drv, is_left, &samp) == HALO_OK &&
                samp.valid && !samp.itpor_set && samp.bat_det && samp.ocv_taken) {
                bs->last_soc_pct = samp.soc_pct;
                if (is_left) bm->left_bank_soc_pct = samp.soc_pct;
                else bm->right_bank_soc_pct = samp.soc_pct;
                bs->fresh_ocv_observed = true;
                bs->state = HALO_OCV_SYNC_DONE;
                return;
            }
            schedule_bank_retry_or_fallback(bm, bs, now_ms);
            return;
        }

        if (now_ms >= bs->cmd_sent_ms && (now_ms - bs->cmd_sent_ms) >= (uint64_t)HALO_BQ27427_RESYNC_TIMEOUT_MS) {
            schedule_bank_retry_or_fallback(bm, bs, now_ms);
        }
    }
}

/* TI BQ27427 SLUUCD5B TRM Non-Blocking Per-Bank Async Post-Charge OCV Re-Sync Engine (IC01-R1-H).
 * Remediates CE-FW-01, CE-FW-02, CE-FW-03, and CE-FW-04:
 *  - Tracks explicit charge_blind_session_id & per-bank freshness (stale OCVTAKEN==1 NEVER trusted!)
 *  - Separates SOFT_RESET (0x0042) command issue from async OCVTAKEN polling (zero 100 ms reset storms!)
 *  - Checks CONTROL_STATUS (0x0000) SS bit 13 (SEALED) before write; never hardcodes unseal keys
 *  - Enforces candidate 3000 ms timeout, max 3 retries, 5 s / 15 s backoff, and terminal STALE/ADC1 fallback
 *  - Supports independent dual-bank completion delays, load interruption cancel/restart, & natural 0->1 re-learning */
halo_status_t halo_bat_sync_dual_bq27427(halo_battery_mgr_t *bm, const halo_hal_t *hal,
                                         const halo_board_config_t *cfg, uint64_t now_ms) {
    if (!bm || !hal || !cfg) return HALO_ERR_INVALID_ARG;
    if (!cfg->bq27427_series_sense_routed || !bm->ocv_resync_pending) return HALO_OK;
    if (bm->usbc_power_present || bm->i2c_conflict_0x55 || bm->abnormal_cell_voltage) {
        bm->ocv_resync_in_progress = false;
        return HALO_ERR_NOT_READY;
    }

    bool r_present = bm->cells[HALO_CELL_RIGHT_BASE].present || bm->cells[HALO_CELL_RIGHT_DETACHABLE].present;
    bool l_present = bm->cells[HALO_CELL_LEFT_BASE].present || bm->cells[HALO_CELL_LEFT_DETACHABLE].present;
    if (!r_present && !l_present) return HALO_ERR_NOT_READY;

    /* Check cell-scaled Quit Current (<= 5 mA per 71 mAh bank) */
    int32_t abs_r = (bm->right_bank_ma < 0) ? -bm->right_bank_ma : bm->right_bank_ma;
    int32_t abs_l = (bm->left_bank_ma < 0) ? -bm->left_bank_ma : bm->left_bank_ma;
    if ((r_present && abs_r > HALO_BQ27427_QUIT_CURR_BANK_MA) ||
        (l_present && abs_l > HALO_BQ27427_QUIT_CURR_BANK_MA)) {
        /* Active discharge load disturbs OCV -> restart 60 s relaxation timer & cancel active poll cleanly */
        bm->vbus_unplug_ms = now_ms;
        bm->relax_anchor_mv = bm->vsys_mv;
        bm->ocv_resync_in_progress = false;
        for (int b = 0; b < 2; ++b) {
            if (bm->bank_sync[b].state == HALO_OCV_SYNC_POLLING) {
                bm->bank_sync[b].state = HALO_OCV_SYNC_WAIT_RELAX;
            }
        }
        return HALO_ERR_BUSY;
    }

    /* Check voltage range & stability (|dV| <= 4 mV) */
    uint32_t v_sum = 0u, v_cnt = 0u;
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        if (bm->cells[i].present && ((bm->cells[i].valid_mask & HALO_CELL_VALID_VOLTAGE) != 0u)) {
            uint16_t v = bm->cells[i].voltage_mv;
            if (v < 2800u || v > 4400u) {
                bm->abnormal_cell_voltage = true;
                bm->ocv_resync_in_progress = false;
                bm->soc_provenance = HALO_SOC_PROV_INVALID;
                bm->aggregate_soc_state = HALO_MEAS_UNAVAILABLE;
                return HALO_ERR_IO;
            }
            v_sum += v;
            v_cnt++;
        }
    }
    if (v_cnt == 0u) return HALO_ERR_NOT_READY;
    uint16_t avg_v = (uint16_t)((v_sum + (v_cnt / 2u)) / v_cnt);
    uint16_t dv = (avg_v > bm->relax_anchor_mv) ? (uint16_t)(avg_v - bm->relax_anchor_mv)
                                                : (uint16_t)(bm->relax_anchor_mv - avg_v);
    if (bm->relax_anchor_mv == 0u || dv > HALO_BQ27427_DV_STABLE_MV) {
        bm->relax_anchor_mv = avg_v;
        bm->vbus_unplug_ms = now_ms;
        bm->ocv_resync_in_progress = false;
        for (int b = 0; b < 2; ++b) {
            if (bm->bank_sync[b].state == HALO_OCV_SYNC_POLLING) {
                bm->bank_sync[b].state = HALO_OCV_SYNC_WAIT_RELAX;
            }
        }
        return HALO_ERR_BUSY;
    }

    /* Enforce >= 60,000 ms TI BQ27427 OCV Wait Time (when waiting to start) */
    bool any_active_poll_or_fallback =
        (r_present && (bm->bank_sync[0].state == HALO_OCV_SYNC_POLLING ||
                       bm->bank_sync[0].state == HALO_OCV_SYNC_BACKOFF ||
                       bm->bank_sync[0].state == HALO_OCV_SYNC_FAILED_FALLBACK)) ||
        (l_present && (bm->bank_sync[1].state == HALO_OCV_SYNC_POLLING ||
                       bm->bank_sync[1].state == HALO_OCV_SYNC_BACKOFF ||
                       bm->bank_sync[1].state == HALO_OCV_SYNC_FAILED_FALLBACK));
    if (!any_active_poll_or_fallback &&
        (now_ms < bm->vbus_unplug_ms || (now_ms - bm->vbus_unplug_ms) < (uint64_t)HALO_BQ27427_OCV_RELAX_MS)) {
        return HALO_ERR_NOT_READY;
    }

    if (!hal->i2c.read_reg || !hal->i2c.write_reg) {
        bm->ocv_resync_error_count++;
        bm->ocv_resync_fault_latched = true;
        return HALO_ERR_UNSUPPORTED;
    }

    halo_esp32s3_r1d_driver_t drv;
    halo_status_t st = halo_esp32s3_r1d_driver_init(&drv, cfg, &hal->i2c);
    if (st != HALO_OK) {
        bm->ocv_resync_error_count++;
        return st;
    }

    uint8_t adc_ocv_soc = halo_bat_adc_ocv_mv_to_soc(avg_v);

    if (r_present) {
        step_single_bq27427_bank_async(bm, &drv, 0, adc_ocv_soc, now_ms);
    }
    if (l_present) {
        step_single_bq27427_bank_async(bm, &drv, 1, adc_ocv_soc, now_ms);
    }

    bool r_done = !r_present || (bm->bank_sync[0].state == HALO_OCV_SYNC_DONE);
    bool l_done = !l_present || (bm->bank_sync[1].state == HALO_OCV_SYNC_DONE);
    bool r_fail = r_present && (bm->bank_sync[0].state == HALO_OCV_SYNC_FAILED_FALLBACK);
    bool l_fail = l_present && (bm->bank_sync[1].state == HALO_OCV_SYNC_FAILED_FALLBACK);

    bm->right_bank_synced = r_done;
    bm->left_bank_synced = l_done;
    bm->ocv_resync_in_progress =
        (r_present && bm->bank_sync[0].state == HALO_OCV_SYNC_POLLING) ||
        (l_present && bm->bank_sync[1].state == HALO_OCV_SYNC_POLLING);

    if (r_done && l_done) {
        /* Verify dual fuel gauge agreement (<= 20% delta) */
        if (r_present && l_present) {
            uint8_t diff = (bm->right_bank_soc_pct > bm->left_bank_soc_pct)
                               ? (uint8_t)(bm->right_bank_soc_pct - bm->left_bank_soc_pct)
                               : (uint8_t)(bm->left_bank_soc_pct - bm->right_bank_soc_pct);
            if (diff > HALO_DUAL_FG_DESYNC_MAX_PCT) {
                bm->dual_fg_desync = true;
                bm->ocv_resync_error_count++;
                bm->ocv_resync_fault_latched = true;
                bm->bank_sync[0].state = HALO_OCV_SYNC_FAILED_FALLBACK;
                bm->bank_sync[1].state = HALO_OCV_SYNC_FAILED_FALLBACK;
                bm->aggregate_soc_pct = adc_ocv_soc;
                bm->soc_provenance = HALO_SOC_PROV_STALE;
                bm->aggregate_soc_state = HALO_MEAS_ESTIMATED;
                return HALO_ERR_NOT_READY;
            }
        }

        uint8_t fg_avg = (r_present && l_present)
                             ? (uint8_t)(((uint32_t)bm->right_bank_soc_pct + bm->left_bank_soc_pct + 1u) / 2u)
                             : (r_present ? bm->right_bank_soc_pct : bm->left_bank_soc_pct);
        uint8_t ocv_err = (fg_avg > adc_ocv_soc) ? (uint8_t)(fg_avg - adc_ocv_soc) : (uint8_t)(adc_ocv_soc - fg_avg);
        if (ocv_err > HALO_OCV_VS_FG_MAX_ERR_PCT) {
            /* Fresh gauge reading still disagrees excessively with relaxed ADC1 OCV -> bounded fallback! */
            bm->ocv_resync_error_count++;
            bm->ocv_resync_fault_latched = true;
            if (r_present) bm->bank_sync[0].state = HALO_OCV_SYNC_FAILED_FALLBACK;
            if (l_present) bm->bank_sync[1].state = HALO_OCV_SYNC_FAILED_FALLBACK;
            bm->aggregate_soc_pct = adc_ocv_soc;
            bm->soc_provenance = HALO_SOC_PROV_STALE;
            bm->aggregate_soc_state = HALO_MEAS_ESTIMATED;
            return HALO_ERR_NOT_READY;
        }

        bm->dual_fg_desync = false;
        bm->ocv_resync_pending = false;
        bm->ocv_resync_in_progress = false;
        bm->ocv_resync_fault_latched = false;
        bm->ocv_resync_count++;
        bm->aggregate_soc_pct = fg_avg;
        bm->aggregate_soc_state = HALO_MEAS_MEASURED;
        bm->soc_provenance = HALO_SOC_PROV_MEASURED;
        bm->bank_sync[0].state = HALO_OCV_SYNC_IDLE;
        bm->bank_sync[1].state = HALO_OCV_SYNC_IDLE;
        return HALO_OK;
    }

    /* Still in progress, backing off, or in bounded fallback: remain STALE with ADC1 OCV estimate */
    bm->dual_fg_desync = (r_present && l_present && (r_fail != l_fail) && (r_done || l_done));
    bm->aggregate_soc_pct = adc_ocv_soc;
    bm->aggregate_soc_state = HALO_MEAS_ESTIMATED;
    bm->soc_provenance = HALO_SOC_PROV_STALE;
    return (r_fail || l_fail) ? HALO_ERR_IO : HALO_ERR_BUSY;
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
        case HALO_TIER_1CELL_EMERGENCY: return "TIER_1CELL_EMERGENCY_100MW_SHUTDOWN";
        case HALO_TIER_0CELL_LOCKOUT:
        default: return "TIER_0CELL_LOCKOUT";
    }
}

const char *halo_bat_shed_state_name(halo_shed_state_t st) {
    switch (st) {
        case HALO_SHED_STATE_NORMAL: return "NORMAL";
        case HALO_SHED_STATE_HW_ACTIVE: return "HW_SHED_ACTIVE";
        case HALO_SHED_STATE_RECOVERY_HOLD: return "RECOVERY_HOLD";
        case HALO_SHED_STATE_EMERGENCY_SHUTDOWN: return "EMERGENCY_SHUTDOWN";
        default: return "HW_SHED_ACTIVE";
    }
}

const char *halo_bat_soc_provenance_name(halo_soc_provenance_t prov) {
    switch (prov) {
        case HALO_SOC_PROV_MEASURED: return "measured";
        case HALO_SOC_PROV_ESTIMATED: return "estimated";
        case HALO_SOC_PROV_STALE: return "stale";
        case HALO_SOC_PROV_INVALID:
        default: return "invalid";
    }
}

const char *halo_bat_ocv_sync_state_name(halo_ocv_sync_state_t st) {
    switch (st) {
        case HALO_OCV_SYNC_IDLE: return "IDLE";
        case HALO_OCV_SYNC_WAIT_RELAX: return "WAIT_RELAX";
        case HALO_OCV_SYNC_POLLING: return "POLLING";
        case HALO_OCV_SYNC_BACKOFF: return "BACKOFF";
        case HALO_OCV_SYNC_DONE: return "DONE";
        case HALO_OCV_SYNC_FAILED_FALLBACK:
        default: return "FAILED_FALLBACK";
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
    /* Preserve DEVICE_PROTOCOL.json v1.1.0 enum ("measured" | "estimated" | "unknown")
     * while enforcing R1-F M01 provenance honesty (STALE/ESTIMATED -> "estimated", INVALID -> "unknown"). */
    if (bm->soc_provenance == HALO_SOC_PROV_INVALID) return "unknown";
    if (bm->soc_provenance == HALO_SOC_PROV_STALE) {
        return (bm->aggregate_soc_state == HALO_MEAS_UNAVAILABLE) ? "unknown" : "estimated";
    }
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
