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

/* Two-Tier Persistence Commit (IC01-R1-F M02 / FW02-R1E-GAP-02):
 * 1. RTC retention: ALWAYS written (<1 us, zero Flash draw; survives SW/WDT/BOD reset, NOT full power loss).
 * 2. Non-volatile dual-slot A/B Flash/NVS: written ONLY when rail >= 3050 mV or VBUS present or clearing
 *    lockout; survives complete power loss with atomic A/B rollback protection. */
halo_status_t halo_fw_app_persist_emergency_state(halo_fw_app_t *app, bool active, uint32_t trigger_mask) {
    if (!app || !app->hal) return HALO_ERR_INVALID_ARG;
    halo_persist_emerg_record_t rec;
    memset(&rec, 0, sizeof(rec));
    rec.magic = HALO_PERSIST_MAGIC;
    rec.version = HALO_PERSIST_VERSION;
    rec.seq = ++app->persist_seq;
    rec.reset_boot_count = active ? app->persist_boot_emerg_count : 0u;
    rec.last_vsys_mv = app->bat.vsys_mv;
    rec.last_healthy_cells = app->bat.active_healthy_cell_count;
    rec.last_reset_reason = (uint8_t)app->boot_reset_reason;
    rec.trigger_mask = trigger_mask;
    if (active) {
        rec.flags |= HALO_PERSIST_FLAG_EMERG_ACTIVE;
        if ((trigger_mask & HALO_RT_TRIG_WATCHDOG_FAULT) != 0u) rec.flags |= HALO_PERSIST_FLAG_WDT_PANIC;
        if (app->bat.active_tier <= HALO_TIER_1CELL_EMERGENCY) rec.flags |= HALO_PERSIST_FLAG_LOW_CELL_SD;
    } else {
        rec.flags |= HALO_PERSIST_FLAG_REC_CLEARED;
    }
    rec.crc32 = halo_persist_crc32(&rec);

    halo_status_t rtc_st = HALO_OK;
    if (app->hal->persist.write_rtc) {
        rtc_st = app->hal->persist.write_rtc(app->hal->persist.ctx, &rec);
        if (rtc_st != HALO_OK) {
            app->persist_write_error_count++;
        }
    }

    halo_status_t nv_st = HALO_OK;
    if (app->hal->persist.write_nv_slot) {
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
            }
        } else {
            /* Voltage < 3050 mV on battery: skip Flash write to avoid brownout corruption; rely on RTC + cold-boot probe */
            app->persist_nv_write_degraded = true;
            nv_st = HALO_ERR_NOT_READY;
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
    } else if (app->boot_reset_reason == HALO_RESET_POWER_LOSS) {
        /* Complete power loss with blank RTC & blank NV: do NOT claim cross-power-loss persistence;
         * mandatory pre-Wi-Fi ADC1 live probe handles cold-boot safety honestly! */
        app->persist_power_loss_unrecorded = true;
    }

    if (have_best) {
        app->persist_seq = best.seq;
    }

    bool engage_lockout = app->persist_corrupt_detected ||
                          (have_best && ((best.flags & HALO_PERSIST_FLAG_EMERG_ACTIVE) != 0u));
    if (engage_lockout) {
        app->persist_emerg_restored = true;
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

    /* Persist newly entered emergency shutdown state immediately to RTC (+ safe NV Flash if rail >=3050 mV) */
    bool now_emerg = app->pwr.emergency_shutdown_initiated ||
                     (app->bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    if (now_emerg && !was_emerg) {
        (void)halo_fw_app_persist_emergency_state(app, true, app->bat.rt_trigger_mask);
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

/* IC01-R1-C Deterministic Real-Time IRQ Entry (bypasses 100 ms periodic scheduler!).
 * Called immediately on DET_R_REM (GPIO11), DET_L_REM (GPIO12), or WET_INT (GPIO13) edge. */
void halo_fw_app_on_rt_safety_irq(halo_fw_app_t *app, bool det_r_present, bool det_l_present, bool wet_int_active) {
    if (!app || !app->initialized) return;
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    halo_bat_on_rt_gpio_irq(&app->bat, &app->board_cfg, det_r_present, det_l_present, wet_int_active);
    (void)halo_pwr_enforce_rt_safety(&app->pwr, &app->bat, app->hal, &app->board_cfg);
    halo_bat_refresh_fault_codes(&app->bat, app->board_cfg.skin_ntc_valid_mask, (int)app->pwr.thermal_state);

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
    halo_fw_app_step(app);
}

/* IC01-R1-D Deterministic HW_SHED_N (U1.40 / GPIO35) Fast-Shed Interrupt Handler.
 * Hardware (U19/Q_SHED_R/Q_SHED_L/D_SHED_OPT) already clamped audio & optical in <50 us;
 * firmware immediately aborts Wi-Fi TX/softAP, syncs VSYS_OPT_EN_MCU=0, mutes I2S DMA,
 * and locks recovery until dwell + voltage + cell hysteresis are met. */
void halo_fw_app_on_hw_shed_n_irq(halo_fw_app_t *app, bool hw_shed_n_low) {
    if (!app || !app->initialized) return;
    uint64_t now_ms = app->hal->time.now_ms(app->hal->time.ctx);
    halo_bat_on_hw_shed_n_irq(&app->bat, &app->board_cfg, hw_shed_n_low, now_ms);
    (void)halo_pwr_enforce_rt_safety(&app->pwr, &app->bat, app->hal, &app->board_cfg);
    halo_bat_refresh_fault_codes(&app->bat, app->board_cfg.skin_ntc_valid_mask, (int)app->pwr.thermal_state);
    if (hw_shed_n_low) {
        halo_proto_revoke_consent_and_media(&app->proto, app->hal, &app->pwr);
        if (app->pwr.emergency_shutdown_initiated) {
            halo_event_t ev = { HALO_EV_LOW_BATTERY, HALO_EV_PRIO_HIGH, now_ms, app->bat.vsys_mv, app->bat.active_healthy_cell_count };
            (void)halo_evq_push(&app->evq, &ev);
        }
    }
    halo_fw_app_step(app);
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
