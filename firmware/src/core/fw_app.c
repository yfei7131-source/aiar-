#include "halo/core/fw_app.h"
#include <stddef.h>
#include <string.h>

/* Minimum safe rail voltage for non-volatile Flash/NVS write commit (E03 steady 100mW = 3.1256V).
 * Below 3050 mV on battery, Flash write is intentionally skipped to prevent brownout corruption. */
#define HALO_PERSIST_NV_SAFE_MIN_MV (3050u)

uint32_t halo_persist_crc32(const halo_persist_emerg_record_t *rec) {
    if (!rec) return 0u;
    const uint8_t *bytes = (const uint8_t *)rec;
    size_t len = offsetof(halo_persist_emerg_record_t, crc32);
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < len; ++i) {
        crc ^= (uint32_t)bytes[i];
        for (int b = 0; b < 8; ++b) {
            uint32_t mask = (uint32_t)(-(int32_t)(crc & 1u));
            crc = (crc >> 1) ^ (0xEDB88320u & mask);
        }
    }
    return ~crc;
}

bool halo_persist_record_valid(const halo_persist_emerg_record_t *rec) {
    if (!rec) return false;
    if (rec->magic != HALO_PERSIST_MAGIC || rec->version != HALO_PERSIST_VERSION) return false;
    return (rec->crc32 == halo_persist_crc32(rec));
}

static void build_persist_record(halo_fw_app_t *app, bool active, uint32_t trigger_mask,
                                 bool from_isr, halo_persist_emerg_record_t *out) {
    memset(out, 0, sizeof(*out));
    out->magic = HALO_PERSIST_MAGIC;
    out->version = HALO_PERSIST_VERSION;
    out->seq = ++app->persist_seq;
    out->reset_boot_count = active ? app->persist_boot_emerg_count : 0u;
    out->last_vsys_mv = app->bat.vsys_mv;
    out->last_healthy_cells = app->bat.active_healthy_cell_count;
    out->last_reset_reason = (uint8_t)app->boot_reset_reason;
    out->trigger_mask = trigger_mask;
    if (active) {
        out->flags |= HALO_PERSIST_FLAG_EMERG_ACTIVE;
        if ((trigger_mask & HALO_RT_TRIG_WATCHDOG_FAULT) != 0u) out->flags |= HALO_PERSIST_FLAG_WDT_PANIC;
        if (app->bat.active_tier <= HALO_TIER_1CELL_EMERGENCY) out->flags |= HALO_PERSIST_FLAG_LOW_CELL_SD;
        if (from_isr) out->flags |= HALO_PERSIST_FLAG_IRQ_LATCHED;
    } else {
        out->flags |= HALO_PERSIST_FLAG_REC_CLEARED;
    }
    out->crc32 = halo_persist_crc32(out);
}

/* CE-FW-05 ISR-Safe Immediate Latch (<1 us, ZERO Flash blocking!):
 * Writes ONLY the volatile-on-power-loss RTC retention struct inside IRQ context so that if a
 * WDT/BOD/SW reset happens AFTER the IRQ runs but BEFORE the 100 ms task executes, emergency
 * lockout is ALREADY latched in RTC; schedules task-level NV dual-slot Flash flush separately! */
halo_status_t halo_fw_app_latch_rtc_emergency_isr(halo_fw_app_t *app, uint32_t trigger_mask) {
    if (!app || !app->hal) return HALO_ERR_INVALID_ARG;
    app->persist_nv_flush_pending = true;
    app->persist_pending_trigger_mask |= trigger_mask;

    halo_persist_emerg_record_t rec;
    build_persist_record(app, true, app->persist_pending_trigger_mask, true, &rec);

    halo_status_t rtc_st = HALO_OK;
    if (app->hal->persist.write_rtc) {
        rtc_st = app->hal->persist.write_rtc(app->hal->persist.ctx, &rec);
        if (rtc_st != HALO_OK) {
            app->persist_write_error_count++;
        } else {
            app->persist_emerg_committed_rtc = true;
            app->persist_irq_rtc_latch_count++;
        }
    }
    return rtc_st;
}

/* Task-Context Non-Blocking Dual-Slot NV Flash Flush (NEVER called while in_isr_context==true!). */
halo_status_t halo_fw_app_flush_pending_persistence(halo_fw_app_t *app) {
    if (!app || !app->hal) return HALO_ERR_INVALID_ARG;
    if (app->in_isr_context) {
        return HALO_ERR_BUSY; /* Strict guard: NEVER write NV Flash in ISR context! */
    }
    if (!app->persist_nv_flush_pending) {
        return HALO_OK;
    }
    uint32_t trig = app->persist_pending_trigger_mask | app->bat.rt_trigger_mask;
    app->persist_nv_flush_pending = false;
    app->persist_task_nv_flush_count++;
    return halo_fw_app_persist_emergency_state(app, true, trig);
}

/* Two-Tier Persistence Commit (IC01-R1-F / R1-H M02 / CE-FW-05..06):
 * 1. RTC retention: ALWAYS written (<1 us, zero Flash draw; survives SW/WDT/BOD reset, NOT full power loss).
 * 2. Non-volatile dual-slot A/B Flash/NVS: written ONLY in task context (!in_isr_context) and ONLY when
 *    rail >= 3050 mV or VBUS present or clearing lockout; survives complete power loss with A/B CRC-32. */
halo_status_t halo_fw_app_persist_emergency_state(halo_fw_app_t *app, bool active, uint32_t trigger_mask) {
    if (!app || !app->hal) return HALO_ERR_INVALID_ARG;
    halo_persist_emerg_record_t rec;
    build_persist_record(app, active, trigger_mask, app->in_isr_context, &rec);

    halo_status_t rtc_st = HALO_OK;
    if (app->hal->persist.write_rtc) {
        rtc_st = app->hal->persist.write_rtc(app->hal->persist.ctx, &rec);
        if (rtc_st != HALO_OK) {
            app->persist_write_error_count++;
        } else {
            app->persist_emerg_committed_rtc = active;
        }
    }

    halo_status_t nv_st = HALO_OK;
    if (app->hal->persist.write_nv_slot) {
        if (app->in_isr_context) {
            /* Strict ISR guard: defer NV Flash write to task context */
            app->persist_nv_flush_pending = true;
            app->persist_pending_trigger_mask |= trigger_mask;
            nv_st = HALO_ERR_BUSY;
        } else {
            bool safe_for_flash = app->bat.usbc_power_present || !active ||
                                  (app->bat.vsys_mv >= HALO_PERSIST_NV_SAFE_MIN_MV);
            if (safe_for_flash) {
                uint8_t slot = (uint8_t)(rec.seq & 1u);
                nv_st = app->hal->persist.write_nv_slot(app->hal->persist.ctx, slot, &rec);
                if (nv_st != HALO_OK) {
                    app->persist_write_error_count++;
                    app->persist_nv_write_degraded = true;
                } else {
                    app->persist_nv_write_degraded = false;
                    app->persist_emerg_committed_nv = active;
                }
            } else {
                /* Voltage < 3050 mV on battery: skip Flash write to avoid brownout corruption;
                 * rely on RTC + conservative power-loss cold-boot probe (CE-FW-06)! */
                app->persist_nv_write_degraded = true;
                nv_st = HALO_ERR_NOT_READY;
            }
        }
    }
    return (rtc_st == HALO_OK || nv_st == HALO_OK) ? HALO_OK : HALO_ERR_IO;
}

static void restore_persistent_emergency_state_on_boot(halo_fw_app_t *app) {
    if (!app || !app->hal) return;
    if (app->hal->persist.get_reset_reason) {
        app->boot_reset_reason = app->hal->persist.get_reset_reason(app->hal->persist.ctx);
    } else {
        app->boot_reset_reason = HALO_RESET_NORMAL;
    }

    bool rtc_present = false, rtc_valid = false;
    halo_persist_emerg_record_t rtc_rec;
    memset(&rtc_rec, 0, sizeof(rtc_rec));
    if (app->hal->persist.read_rtc &&
        app->hal->persist.read_rtc(app->hal->persist.ctx, &rtc_rec) == HALO_OK) {
        rtc_present = true;
        rtc_valid = halo_persist_record_valid(&rtc_rec);
    }

    bool nv_any_present = false, nv_valid = false;
    app->persist_nv_corrupt_slot_mask = 0u;
    halo_persist_emerg_record_t nv_best;
    memset(&nv_best, 0, sizeof(nv_best));
    if (app->hal->persist.read_nv_slot) {
        for (uint8_t s = 0u; s < 2u; ++s) {
            halo_persist_emerg_record_t tmp;
            memset(&tmp, 0, sizeof(tmp));
            if (app->hal->persist.read_nv_slot(app->hal->persist.ctx, s, &tmp) == HALO_OK) {
                nv_any_present = true;
                if (halo_persist_record_valid(&tmp)) {
                    if (!nv_valid || tmp.seq >= nv_best.seq) {
                        nv_best = tmp;
                        nv_valid = true;
                    }
                } else {
                    app->persist_nv_corrupt_slot_mask |= (uint8_t)(1u << s);
                }
            }
        }
    }

    bool have_best = false;
    halo_persist_emerg_record_t best;
    memset(&best, 0, sizeof(best));

    if (rtc_valid && (!nv_valid || rtc_rec.seq >= nv_best.seq)) {
        best = rtc_rec;
        have_best = true;
        app->persist_restored_from_rtc = true;
    } else if (nv_valid) {
        best = nv_best;
        have_best = true;
        app->persist_restored_from_nv = true;
    } else if (rtc_present || nv_any_present) {
        /* Storage returned bytes, but ALL copies failed magic/version/CRC32 -> CORRUPTED -> FAIL-SAFE LOCKOUT! */
        app->persist_corrupt_detected = true;
    }

    if (have_best) {
        app->persist_seq = best.seq;
    }

    bool explicit_emerg = have_best && ((best.flags & HALO_PERSIST_FLAG_EMERG_ACTIVE) != 0u);
    bool engage_lockout = app->persist_corrupt_detected || explicit_emerg;

    /* CE-FW-06 FIX: Whenever RTC was lost/unavailable on POWER_LOSS, UNKNOWN, BROWNOUT, or WDT
     * reset and NV does NOT hold an explicit EMERG_ACTIVE record (e.g., NV is blank OR holds an
     * older historical REC_CLEARED while a new <3050 mV crash skipped NV write!), NEVER allow
     * stale REC_CLEARED to mask the unrecorded crash! Flag persist_power_loss_unrecorded=true
     * and engage conservative RECOVERY_HOLD (Wi-Fi throttled, safe-state latched) before pre-Wi-Fi probe! */
    bool uncertain_or_power_loss =
        (app->boot_reset_reason == HALO_RESET_POWER_LOSS ||
         app->boot_reset_reason == HALO_RESET_UNKNOWN ||
         app->boot_reset_reason == HALO_RESET_BROWNOUT ||
         app->boot_reset_reason == HALO_RESET_WDT);

    if (engage_lockout) {
        app->persist_emerg_restored = true;
        app->persist_emerg_committed_rtc = app->persist_restored_from_rtc;
        app->persist_emerg_committed_nv = app->persist_restored_from_nv;
        app->persist_boot_emerg_count = have_best ? (best.reset_boot_count + 1u) : 1u;
        app->bat.shed_state = HALO_SHED_STATE_EMERGENCY_SHUTDOWN;
        app->bat.safe_state_latched = true;
        app->bat.emergency_shutdown_required = true;
        app->bat.effective_power_cap_mw = (app->board_cfg.tier1_emergency_cap_mw > 0u)
                                              ? app->board_cfg.tier1_emergency_cap_mw
                                              : 100u;
        app->pwr.emergency_shutdown_initiated = true;
        app->pwr.current_mode = HALO_PMODE_M0_A0_IDLE;
        app->pwr.derated = true;
        app->pwr.wifi_tx_throttled = true;
        app->pwr.audio_muted_for_shed = true;
    } else if (!rtc_valid && uncertain_or_power_loss) {
        app->persist_power_loss_unrecorded = true;
        app->bat.shed_state = HALO_SHED_STATE_RECOVERY_HOLD;
        app->bat.safe_state_latched = true;
        app->bat.hw_shed_released_ms = (app->hal->time.now_ms) ? app->hal->time.now_ms(app->hal->time.ctx) : 0u;
        app->bat.effective_power_cap_mw = (app->board_cfg.tier2_degraded_cap_mw > 0u)
                                              ? app->board_cfg.tier2_degraded_cap_mw
                                              : 220u;
        app->pwr.current_mode = HALO_PMODE_M0_A0_IDLE;
        app->pwr.derated = true;
        app->pwr.wifi_tx_throttled = true;
        app->pwr.audio_muted_for_shed = true;
    }
}

static void task_poll_battery_and_thermal(void *ctx, uint64_t now_ms) {
    halo_fw_app_t *app = (halo_fw_app_t *)ctx;
    bool was_emerg = app->pwr.emergency_shutdown_initiated ||
                     (app->bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);

    (void)halo_bat_poll(&app->bat, app->hal, &app->board_cfg);
    if (app->bat.ocv_resync_pending && !app->bat.usbc_power_present) {
        (void)halo_bat_sync_dual_bq27427(&app->bat, app->hal, &app->board_cfg, now_ms);
    }

    /* Evaluate safe recovery (including recovering from persisted/corrupt emergency lockout on VBUS or healthy rail) */
    if (app->bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN &&
        (app->persist_emerg_restored || app->persist_corrupt_detected)) {
        bool healthy_recovery = app->bat.usbc_power_present ||
                                (app->bat.active_healthy_cell_count >= 3u &&
                                 app->bat.vsys_mv >= app->board_cfg.sw_recovery_voltage_mv &&
                                 !app->bat.hw_shed_n_asserted &&
                                 !app->bat.wet_cutoff_left && !app->bat.wet_cutoff_right &&
                                 !app->bat.any_hw_prot_tripped);
        if (healthy_recovery) {
            uint16_t dwell = (app->board_cfg.hw_shed_recovery_dwell_ms > 0u)
                                 ? app->board_cfg.hw_shed_recovery_dwell_ms
                                 : 500u;
            if (app->bat.hw_shed_released_ms == 0u) {
                app->bat.hw_shed_released_ms = now_ms;
            }
            if (app->bat.usbc_power_present || (now_ms - app->bat.hw_shed_released_ms) >= (uint64_t)dwell) {
                app->bat.shed_state = HALO_SHED_STATE_NORMAL;
                app->bat.safe_state_latched = false;
                app->bat.emergency_shutdown_required = false;
                app->persist_emerg_restored = false;
                app->persist_corrupt_detected = false;
                app->persist_boot_emerg_count = 0u;
                (void)halo_fw_app_persist_emergency_state(app, false, 0u);
            }
        }
    } else {
        bool rec_ok = halo_bat_evaluate_safe_recovery(&app->bat, &app->board_cfg, now_ms);
        if (rec_ok && was_emerg && !app->bat.emergency_shutdown_required) {
            (void)halo_fw_app_persist_emergency_state(app, false, 0u);
        }
    }

    (void)halo_pwr_poll_thermal(&app->pwr, app->hal, &app->bat, &app->board_cfg);
    halo_bat_refresh_fault_codes(&app->bat, app->board_cfg.skin_ntc_valid_mask, (int)app->pwr.thermal_state);

    /* Persist newly entered or IRQ-deferred emergency shutdown state in task context (CE-FW-05 FIX)!
     * NEVER relies solely on (now_emerg && !was_emerg): flushes IRQ-latched dirty state AND ensures
     * RTC + rail-safe NV dual-slot Flash commit whenever emergency is active and not yet committed. */
    bool now_emerg = app->pwr.emergency_shutdown_initiated ||
                     (app->bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    if (now_emerg) {
        if (app->persist_nv_flush_pending) {
            (void)halo_fw_app_flush_pending_persistence(app);
        } else if (!was_emerg || (!app->persist_emerg_committed_rtc && !app->persist_emerg_committed_nv)) {
            (void)halo_fw_app_persist_emergency_state(app, true, app->bat.rt_trigger_mask);
        } else if (!app->persist_emerg_committed_nv &&
                   (app->bat.usbc_power_present || app->bat.vsys_mv >= HALO_PERSIST_NV_SAFE_MIN_MV)) {
            /* Rail recovered above 3050 mV while still in emergency -> complete deferred NV commit */
            (void)halo_fw_app_persist_emergency_state(app, true, app->bat.rt_trigger_mask);
        }
    } else if (was_emerg) {
        app->persist_nv_flush_pending = false;
        app->persist_pending_trigger_mask = 0u;
        app->persist_emerg_committed_rtc = false;
        app->persist_emerg_committed_nv = false;
    }

    /* Safety faults preempt normal work via HIGH-priority queue events. */
    if (app->bat.wet_cutoff_left || app->bat.wet_cutoff_right) {
        halo_event_t ev = { HALO_EV_WET_FAULT, HALO_EV_PRIO_HIGH, now_ms, 0u, 0u };
        (void)halo_evq_push(&app->evq, &ev);
        halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
    } else if ((app->fsm.fault_mask & (HALO_FAULT_WET_LEFT | HALO_FAULT_WET_RIGHT)) != 0u) {
        halo_event_t ev = { HALO_EV_FAULT_CLEARED, HALO_EV_PRIO_HIGH, now_ms,
                            HALO_FAULT_WET_LEFT | HALO_FAULT_WET_RIGHT, 0u };
        (void)halo_evq_push(&app->evq, &ev);
    }

    if (app->bat.any_hw_prot_tripped) {
        halo_event_t ev = { HALO_EV_HW_PROT_FAULT, HALO_EV_PRIO_HIGH, now_ms, 0u, 0u };
        (void)halo_evq_push(&app->evq, &ev);
        halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
    } else if ((app->fsm.fault_mask & HALO_FAULT_HW_BAT_PROT) != 0u) {
        halo_event_t ev = { HALO_EV_FAULT_CLEARED, HALO_EV_PRIO_HIGH, now_ms, HALO_FAULT_HW_BAT_PROT, 0u };
        (void)halo_evq_push(&app->evq, &ev);
    }

    if (app->pwr.thermal_state == HALO_THERM_SHUTDOWN) {
        halo_event_t ev = { HALO_EV_THERMAL_SHUTDOWN, HALO_EV_PRIO_HIGH, now_ms, 0u, 0u };
        (void)halo_evq_push(&app->evq, &ev);
        halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
    } else if ((app->fsm.fault_mask & HALO_FAULT_THERMAL_SHUTDOWN) != 0u) {
        halo_event_t ev = { HALO_EV_FAULT_CLEARED, HALO_EV_PRIO_HIGH, now_ms, HALO_FAULT_THERMAL_SHUTDOWN, 0u };
        (void)halo_evq_push(&app->evq, &ev);
    }

    if (app->bat.low_battery_latched && app->fsm.state != HALO_STATE_LOW_BATTERY && app->fsm.state != HALO_STATE_FAULT) {
        halo_event_t ev = { HALO_EV_LOW_BATTERY, HALO_EV_PRIO_HIGH, now_ms, app->bat.vsys_mv, app->bat.aggregate_soc_pct };
        (void)halo_evq_push(&app->evq, &ev);
        halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
    } else if (!app->bat.low_battery_latched && app->fsm.state == HALO_STATE_LOW_BATTERY) {
        halo_event_t ev = { HALO_EV_BATTERY_RECOVERED, HALO_EV_PRIO_NORMAL, now_ms, app->bat.vsys_mv, app->bat.aggregate_soc_pct };
        (void)halo_evq_push(&app->evq, &ev);
    }
}

static void task_protocol_housekeeping(void *ctx, uint64_t now_ms) {
    halo_fw_app_t *app = (halo_fw_app_t *)ctx;
    halo_proto_tick(&app->proto, app->hal, &app->pwr, now_ms);
}

halo_status_t halo_fw_app_init(halo_fw_app_t *app, const halo_board_config_t *cfg,
                               const halo_hal_t *hal, const char *device_id,
                               const char *shared_secret) {
    if (!app || !cfg || !hal || !hal->time.now_ms) return HALO_ERR_INVALID_ARG;
    memset(app, 0, sizeof(*app));
    app->board_cfg = *cfg;
    app->hal = hal;

    uint64_t now_ms = hal->time.now_ms(hal->time.ctx);
    halo_evq_init(&app->evq);
    halo_sched_init(&app->sched, 5000u, now_ms);
    halo_bat_init(&app->bat, &app->board_cfg);
    halo_pwr_init(&app->pwr);
    halo_fsm_init(&app->fsm, now_ms);
    halo_proto_init(&app->proto, &app->board_cfg, device_id, shared_secret);

    (void)halo_sched_register(&app->sched, "bat_therm_poll", task_poll_battery_and_thermal, app, 100u, now_ms);
    (void)halo_sched_register(&app->sched, "proto_housekeep", task_protocol_housekeeping, app, 250u, now_ms);

    /* IC01-R1-F M02: Restore cross-reset RTC / non-volatile Flash emergency latch BEFORE leaving BOOT! */
    restore_persistent_emergency_state_on_boot(app);

    /* Initial sensor sample before leaving BOOT (mandatory pre-Wi-Fi cold-boot safety probe). */
    task_poll_battery_and_thermal(app, now_ms);
    if (app->persist_emerg_restored) {
        /* Re-persist incremented reset_boot_count while still locked out */
        (void)halo_fw_app_persist_emergency_state(app, true, app->bat.rt_trigger_mask);
    }
    halo_event_t boot_done = { HALO_EV_BOOT_COMPLETE, HALO_EV_PRIO_NORMAL, now_ms, 0u, 0u };
    (void)halo_evq_push(&app->evq, &boot_done);

    app->initialized = true;
    halo_fw_app_step(app);
    return HALO_OK;
}

void halo_fw_app_step(halo_fw_app_t *app) {
    if (!app || !app->initialized) return;
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    if (!app->in_isr_context && app->persist_nv_flush_pending) {
        (void)halo_fw_app_flush_pending_persistence(app);
    }
    (void)halo_sched_tick(&app->sched, now_ms);

    halo_event_t ev;
    while (halo_evq_pop(&app->evq, &ev)) {
        if (ev.type == HALO_EV_BUTTON_HOLD_3S_PAIRING) {
            halo_proto_open_pairing_window(&app->proto, ev.timestamp_ms, 30000u);
        } else if (ev.type == HALO_EV_BUTTON_HOLD_1S_REVOKE) {
            halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
        } else if (ev.type == HALO_EV_BLE_DISCONNECTED) {
            halo_proto_on_disconnect(&app->proto, app->hal, &app->fsm, &app->pwr, ev.timestamp_ms);
        } else {
            halo_fsm_handle_event(&app->fsm, &ev);
        }
    }
}

void halo_fw_app_button_action(halo_fw_app_t *app, halo_event_type_t btn_ev) {
    if (!app || !app->initialized) return;
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    halo_event_t ev = { btn_ev, HALO_EV_PRIO_HIGH, now_ms, 0u, 0u };
    (void)halo_evq_push(&app->evq, &ev);
    halo_fw_app_step(app);
}

void halo_fw_app_on_ble_disconnect(halo_fw_app_t *app) {
    if (!app || !app->initialized) return;
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    halo_event_t ev = { HALO_EV_BLE_DISCONNECTED, HALO_EV_PRIO_HIGH, now_ms, 0u, 0u };
    (void)halo_evq_push(&app->evq, &ev);
    halo_fw_app_step(app);
}

void halo_fw_app_set_i2c_faults(halo_fw_app_t *app, bool conflict_0x55, bool bmi270_level_fault) {
    if (!app || !app->initialized) return;
    halo_bat_set_hw_bus_faults(&app->bat, conflict_0x55, bmi270_level_fault);
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    task_poll_battery_and_thermal(app, now_ms);
    halo_fw_app_step(app);
}

/* IC01-R1-C / R1-H Deterministic Real-Time IRQ Entry (bypasses 100 ms periodic scheduler!).
 * Called immediately on DET_R_REM (GPIO11), DET_L_REM (GPIO12), or WET_INT (GPIO13) edge.
 * CE-FW-05 FIX: Enters safe state immediately, performs ISR-safe <1 us RTC latch (ZERO Flash write
 * in ISR!), sets persist_nv_flush_pending=true for non-blocking task-level dual-slot NV flush. */
void halo_fw_app_on_rt_safety_irq(halo_fw_app_t *app, bool det_r_present, bool det_l_present, bool wet_int_active) {
    if (!app || !app->initialized) return;
    app->in_isr_context = true;
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    halo_bat_on_rt_gpio_irq(&app->bat, &app->board_cfg, det_r_present, det_l_present, wet_int_active);
    (void)halo_pwr_enforce_rt_safety(&app->pwr, &app->bat, app->hal, &app->board_cfg);
    halo_bat_refresh_fault_codes(&app->bat, app->board_cfg.skin_ntc_valid_mask, (int)app->pwr.thermal_state);

    if (app->pwr.emergency_shutdown_initiated ||
        app->bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN) {
        (void)halo_fw_app_latch_rtc_emergency_isr(app, app->bat.rt_trigger_mask);
    }

    if (wet_int_active) {
        halo_event_t ev = { HALO_EV_WET_FAULT, HALO_EV_PRIO_HIGH, now_ms, 0u, 0u };
        (void)halo_evq_push(&app->evq, &ev);
        halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
    } else if (app->pwr.emergency_shutdown_initiated) {
        halo_event_t ev = { HALO_EV_LOW_BATTERY, HALO_EV_PRIO_HIGH, now_ms, app->bat.vsys_mv, app->bat.active_healthy_cell_count };
        (void)halo_evq_push(&app->evq, &ev);
        halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
    } else if (app->bat.active_tier <= HALO_TIER_3CELL_DEGRADED) {
        /* Shed active Wi-Fi media / high-power modes immediately on 3-cell or 2-cell drop. */
        halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
    }
    /* Process queued FSM safety events under in_isr_context=true so NV Flash is NEVER written in ISR */
    halo_fw_app_step(app);
    app->in_isr_context = false;
}

/* IC01-R1-D / R1-H Deterministic HW_SHED_N (U1.40 / GPIO35) Fast-Shed Interrupt Handler.
 * Hardware (U19/Q_SHED_R/Q_SHED_L/D_SHED_OPT) already clamped audio & optical in <6 us;
 * firmware immediately aborts Wi-Fi TX/softAP, syncs VSYS_OPT_EN_MCU=0, mutes I2S DMA,
 * performs ISR-safe RTC latch if emergency shutdown entered, and defers NV Flash to task context. */
void halo_fw_app_on_hw_shed_n_irq(halo_fw_app_t *app, bool hw_shed_n_low) {
    if (!app || !app->initialized) return;
    app->in_isr_context = true;
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    halo_bat_on_hw_shed_n_irq(&app->bat, &app->board_cfg, hw_shed_n_low, now_ms);
    (void)halo_pwr_enforce_rt_safety(&app->pwr, &app->bat, app->hal, &app->board_cfg);
    halo_bat_refresh_fault_codes(&app->bat, app->board_cfg.skin_ntc_valid_mask, (int)app->pwr.thermal_state);
    if (app->pwr.emergency_shutdown_initiated ||
        app->bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN) {
        (void)halo_fw_app_latch_rtc_emergency_isr(app, app->bat.rt_trigger_mask);
    }
    if (hw_shed_n_low) {
        halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
        if (app->pwr.emergency_shutdown_initiated) {
            halo_event_t ev = { HALO_EV_LOW_BATTERY, HALO_EV_PRIO_HIGH, now_ms, app->bat.vsys_mv, app->bat.active_healthy_cell_count };
            (void)halo_evq_push(&app->evq, &ev);
        }
    }
    halo_fw_app_step(app);
    app->in_isr_context = false;
}

/* IC01-R1-D U2_INT_N (U1.39 / GPIO34) TCA6408A Interrupt Handler (replaces blind polling). */
void halo_fw_app_on_u2_int_n_irq(halo_fw_app_t *app) {
    if (!app || !app->initialized) return;
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    halo_bat_on_u2_int_n_irq(&app->bat);
    task_poll_battery_and_thermal(app, now_ms);
    app->bat.u2_int_n_pending = false;
    halo_fw_app_step(app);
}

void halo_fw_app_on_watchdog_or_sensor_fault(halo_fw_app_t *app, uint32_t trigger_bits) {
    if (!app || !app->initialized) return;
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    halo_bat_on_comm_or_sensor_fault(&app->bat, &app->board_cfg, trigger_bits);
    (void)halo_pwr_enforce_rt_safety(&app->pwr, &app->bat, app->hal, &app->board_cfg);
    halo_bat_refresh_fault_codes(&app->bat, app->board_cfg.skin_ntc_valid_mask, (int)app->pwr.thermal_state);
    if (app->pwr.emergency_shutdown_initiated || (trigger_bits & HALO_RT_TRIG_WATCHDOG_FAULT) != 0u) {
        (void)halo_fw_app_persist_emergency_state(app, true, trigger_bits);
        halo_event_t ev = { HALO_EV_HW_PROT_FAULT, HALO_EV_PRIO_HIGH, now_ms, trigger_bits, 0u };
        (void)halo_evq_push(&app->evq, &ev);
        halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
    }
    halo_fw_app_step(app);
}

void halo_fw_app_set_audio_backpressure(halo_fw_app_t *app, uint8_t rx_buffer_pct, bool force_pause) {
    if (!app || !app->initialized) return;
    halo_proto_set_audio_backpressure(&app->proto, rx_buffer_pct, force_pause);
}

size_t halo_fw_app_handle_protocol(halo_fw_app_t *app, const char *req_json, size_t req_len,
                                   char *resp_json, size_t resp_cap) {
    if (!app || !app->initialized) return 0u;
    /* Refresh telemetry before answering any protocol request. */
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    task_poll_battery_and_thermal(app, now_ms);
    halo_fw_app_step(app);
    return halo_proto_handle_json(&app->proto, &app->board_cfg, app->hal,
                                  &app->fsm, &app->bat, &app->pwr,
                                  req_json, req_len, resp_json, resp_cap);
}
