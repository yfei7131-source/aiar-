#include "halo/core/fw_app.h"
#include <string.h>

static void task_poll_battery_and_thermal(void *ctx, uint64_t now_ms) {
    halo_fw_app_t *app = (halo_fw_app_t *)ctx;
    (void)halo_bat_poll(&app->bat, app->hal, &app->board_cfg);
    (void)halo_bat_evaluate_safe_recovery(&app->bat, &app->board_cfg, now_ms);
    (void)halo_pwr_poll_thermal(&app->pwr, app->hal, &app->bat, &app->board_cfg);
    halo_bat_refresh_fault_codes(&app->bat, app->board_cfg.skin_ntc_valid_mask, (int)app->pwr.thermal_state);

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

    /* Initial sensor sample before leaving BOOT. */
    task_poll_battery_and_thermal(app, now_ms);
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
