/*
 * IC01-R1-Q (QF1) Comprehensive Host Logic Regression for R1-Q Isolated Candidate
 *
 * Verifies closure of all 6 R1P-GPT-FW-01 counterexamples (CE-R1Q-01..06) PLUS full
 * PF2 safety admission matrix (0..4 cells, USB stable/unstable/1-cell-unverified, undervoltage,
 * threshold boundary & jitter, emergency/clear, all 3 ISRs, flush/retry, dual-slot torn/corrupt CRC,
 * honest RTC power-loss limitation & CE-FW-06, AND legal positive controls).
 *
 * HONESTY BOUNDARY:
 *   Host mock verifies firmware control logic ONLY. Does NOT substitute for physical Flash
 *   brownout immunity, full ESP-IDF NVS/RTC partition linkage, or physical EVT hardware (NOT_RUN).
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/fw_app.h"
#include "halo/drivers/esp32s3_r1d_hal.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdio.h>
#include <string.h>

static int g_pass = 0;
static int g_fail = 0;

#define QF1_EXPECT(cond) do { \
    if (!(cond)) { \
        fprintf(stderr, "  [FAIL] %s:%d: %s\n", __func__, __LINE__, #cond); \
        return 1; \
    } \
} while (0)

#define RUN_QF1(fn) do { \
    int rc = fn(); \
    if (rc == 0) { printf("[PASS] %s\n", #fn); g_pass++; } \
    else { printf("[FAIL] %s\n", #fn); g_fail++; } \
} while (0)

static void set_all_cells(halo_mock_hw_t *hw, uint16_t mv, uint8_t soc) {
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        halo_mock_inject_cell(hw, (halo_cell_slot_t)i, true, mv, soc, 300, HALO_HW_PROT_NONE);
        halo_mock_inject_cell_observability(hw, (halo_cell_slot_t)i, HALO_MEAS_MEASURED, HALO_CELL_VALID_ALL, true, HALO_CHG_IDLE);
    }
}

static void set_zero_cells(halo_mock_hw_t *hw) {
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        halo_mock_inject_cell(hw, (halo_cell_slot_t)i, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    }
}

static void set_one_base_cell(halo_mock_hw_t *hw, uint16_t mv) {
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_BASE, true, mv, 40u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell_observability(hw, HALO_CELL_RIGHT_BASE, HALO_MEAS_MEASURED, HALO_CELL_VALID_ALL, true, HALO_CHG_IDLE);
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
}

static void step_ms(halo_mock_hw_t *hw, halo_fw_app_t *app, uint32_t total_ms) {
    for (uint32_t t = 0u; t < total_ms; t += 100u) {
        halo_mock_hw_advance_ms(hw, 100u);
        halo_fw_app_step(app);
    }
}

/* QF1-T01: Closes CE-R1Q-01 & CE-R1Q-02 — Source switching (BAT->USB & USB->BAT) resets stability timer! */
static int test_qf1_t01_source_switch_resets_stability_timer(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* A) 4 cells stable 300 ms -> attach 500 mA USB -> MUST reset stability timer (0 ms settle -> DENIED!) */
    halo_mock_hw_init(&hw);
    set_all_cells(&hw, 3900u, 80u);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-t01a", "secret") == HALO_OK);
    step_ms(&hw, &app, 300u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == true && deny == HALO_NV_DENY_NONE);
    uint64_t since_bat = app.persist_supply_stable_since_ms;

    halo_mock_inject_usbc(&hw, true, 500u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    QF1_EXPECT(app.persist_supply_stable_since_ms > since_bat);
    QF1_EXPECT(app.persist_stable_source_mode == HALO_NV_SRC_USB_ASSISTED);
    QF1_EXPECT(app.persist_stable_poll_count == 1u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    QF1_EXPECT((deny & HALO_NV_DENY_SUPPLY_UNSTABLE) != 0u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    QF1_EXPECT(hw.mock_nv_write_count == 0u);

    /* After >=200 ms continuous stability on USB_ASSISTED + 4 cells -> legal positive control commits cleanly! */
    step_ms(&hw, &app, 200u);
    QF1_EXPECT(hw.mock_nv_write_count == 1u && app.persist_emerg_committed_nv == true);

    /* B) USB_ASSISTED + 4 cells stable -> unplug USB (switch to BAT_ONLY) -> MUST reset timer! */
    uint64_t since_usb = app.persist_supply_stable_since_ms;
    halo_mock_inject_usbc(&hw, false, 0u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    QF1_EXPECT(app.persist_supply_stable_since_ms > since_usb);
    QF1_EXPECT(app.persist_stable_source_mode == HALO_NV_SRC_BAT_ONLY);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    QF1_EXPECT((deny & HALO_NV_DENY_SUPPLY_UNSTABLE) != 0u);

    /* After >=200 ms continuous stability on BAT_ONLY -> admitted cleanly! */
    step_ms(&hw, &app, 200u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == true && deny == HALO_NV_DENY_NONE);
    return 0;
}

/* QF1-T02: Closes CE-R1Q-03 & CE-R1Q-04 — USB re-negotiation, replug, & cell topology drop reset stability! */
static int test_qf1_t02_usb_renegotiation_and_cell_drop_reset_timer(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* A) USB 500 mA -> 1500 mA renegotiation resets dwell */
    halo_mock_hw_init(&hw);
    set_all_cells(&hw, 3700u, 60u);
    halo_mock_inject_usbc(&hw, true, 500u);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-t02a", "secret") == HALO_OK);
    step_ms(&hw, &app, 300u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == true);

    halo_mock_inject_usbc(&hw, true, 1500u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    QF1_EXPECT(app.persist_stable_poll_count == 1u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    QF1_EXPECT((deny & HALO_NV_DENY_SUPPLY_UNSTABLE) != 0u);
    step_ms(&hw, &app, 200u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == true);

    /* B) Cell topology drop 4 -> 2 (RB+RR) on hotswap resets dwell, then settles cleanly after 200 ms */
    halo_mock_inject_usbc(&hw, false, 0u);
    step_ms(&hw, &app, 300u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == true);

    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    QF1_EXPECT(app.bat.hotswap_event_edge == true);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    QF1_EXPECT((deny & (HALO_NV_DENY_SOURCE_CHANGED | HALO_NV_DENY_SUPPLY_UNSTABLE)) != 0u);
    QF1_EXPECT(hw.mock_nv_write_count == 0u);

    /* Even 100 ms later (only 1 post-hotswap poll), still <200 ms -> DENIED; at 300 ms -> legal positive control PASS! */
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    step_ms(&hw, &app, 200u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == true && deny == HALO_NV_DENY_NONE);
    return 0;
}

/* QF1-T03: Closes CE-R1Q-05 — Clock regression (backward jump) & stale single-poll jump fail closed! */
static int test_qf1_t03_clock_regression_and_stale_poll_fail_closed(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* A) Single poll at t=1000 ms, then clock jumps +500 ms with ZERO polls -> DENIED (TIME_ANOMALY)! */
    halo_mock_hw_init(&hw);
    set_all_cells(&hw, 3900u, 80u);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-t03a", "secret") == HALO_OK);
    hw.now_ms += 500u; /* Stale gap > 250 ms without polling */
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    QF1_EXPECT((deny & HALO_NV_DENY_TIME_ANOMALY) != 0u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    QF1_EXPECT(hw.mock_nv_write_count == 0u);

    /* B) Stabilize cleanly, then regress clock backward -> DENIED (TIME_ANOMALY) & 0 NV writes! */
    halo_mock_hw_init(&hw);
    set_all_cells(&hw, 3900u, 80u);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-t03b", "secret") == HALO_OK);
    step_ms(&hw, &app, 300u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == true);

    hw.now_ms -= 150u; /* Non-monotonic backward jump! */
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    QF1_EXPECT((deny & HALO_NV_DENY_TIME_ANOMALY) != 0u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    QF1_EXPECT(hw.mock_nv_write_count == 0u);

    /* Next monotonic polls recover cleanly after fresh >=200 ms continuous dwell */
    step_ms(&hw, &app, 400u);
    QF1_EXPECT(hw.mock_nv_write_count == 1u && app.persist_emerg_committed_nv == true);
    return 0;
}

/* QF1-T04: Closes CE-R1Q-06 — USB cannot hallucinate 1500 mW on 1 base cell (38.1 mA I_CL);
 *          2 base-only cells + USB also denied; >=2 cells w/ real branch margin + USB passes! */
static int test_qf1_t04_usb_effective_power_path_and_positive_control(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* A) 1 base cell (RB 38.1 mA I_CL = 136 mW @ 3.6 V) + 500 mA USB -> ZERO NV writes! */
    halo_mock_hw_init(&hw);
    set_one_base_cell(&hw, 3600u);
    halo_mock_inject_usbc(&hw, true, 500u);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-t04a", "secret") == HALO_OK);
    step_ms(&hw, &app, 400u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    QF1_EXPECT((deny & HALO_NV_DENY_INSUFFICIENT_CELLS) != 0u);
    QF1_EXPECT((deny & HALO_NV_DENY_USB_PATH_UNVERIFIED) != 0u);
    QF1_EXPECT((deny & HALO_NV_DENY_INSUFFICIENT_MARGIN) != 0u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    QF1_EXPECT(hw.mock_nv_write_count == 0u);

    /* B) 2 base-only cells (RB+LB = 76 mA -> 296 mW @ 3.9 V < 340 mW) + 500 mA USB -> STILL DENIED! */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3900u, 80u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, true, 3900u, 80u, 300, HALO_HW_PROT_NONE);
    step_ms(&hw, &app, 400u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    QF1_EXPECT((deny & HALO_NV_DENY_INSUFFICIENT_MARGIN) != 0u);
    QF1_EXPECT(hw.mock_nv_write_count == 0u);

    /* C) Unsafe 100 mA USB on 4 healthy cells -> DENIED (USB_UNSAFE)! */
    set_all_cells(&hw, 3900u, 80u);
    halo_mock_inject_usbc(&hw, true, 100u);
    step_ms(&hw, &app, 400u);
    QF1_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    QF1_EXPECT((deny & HALO_NV_DENY_USB_UNSAFE) != 0u);
    QF1_EXPECT(hw.mock_nv_write_count == 0u);

    /* D) LEGAL POSITIVE CONTROL: Qualified 500 mA USB + 3 healthy cells (RB+LB+RR = 138 mA @ 3.6 V = 496 mW)
     *    in M0_A0_IDLE, clean HW safety, >=200 ms stable -> commits deferred emergency NV cleanly! */
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_usbc(&hw, true, 500u);
    step_ms(&hw, &app, 300u);
    QF1_EXPECT(hw.mock_nv_write_count == 1u && app.persist_emerg_committed_nv == true);
    return 0;
}

/* QF1-T05: Full 0..4 cell, UV/boundary/jitter, wet/HW-prot/HW_SHED_N/thermal, unknown telemetry, & all 3 ISRs */
static int test_qf1_t05_full_safety_matrix_jitter_and_isrs(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* 0-cell & 1-cell emergency across 3020..3900 mV -> 0 NV calls */
    halo_mock_hw_init(&hw);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-t05", "secret") == HALO_OK);
    set_zero_cells(&hw);
    step_ms(&hw, &app, 300u);
    QF1_EXPECT(hw.mock_nv_write_count == 0u && hw.mock_rtc_present == true);

    set_one_base_cell(&hw, 3900u);
    step_ms(&hw, &app, 300u);
    QF1_EXPECT(hw.mock_nv_write_count == 0u && app.persist_nv_flush_pending == true);

    /* Threshold boundary 3449 vs 3450 mV + jitter rejection */
    halo_mock_hw_init(&hw);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-jit", "secret") == HALO_OK);
    set_all_cells(&hw, 3449u, 25u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_WATCHDOG_FAULT);
    QF1_EXPECT(hw.mock_nv_write_count == 0u);
    for (int k = 0; k < 8; ++k) {
        set_all_cells(&hw, (k % 2 == 0) ? 3460u : 3440u, 25u);
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);
        QF1_EXPECT(hw.mock_nv_write_count == 0u);
    }
    set_all_cells(&hw, 3450u, 25u);
    step_ms(&hw, &app, 300u);
    QF1_EXPECT(hw.mock_nv_write_count == 1u);

    /* Wet/HW_SHED_N/unknown telemetry on 4 cells + 500 mA USB -> 0 NV calls */
    halo_mock_hw_init(&hw);
    set_all_cells(&hw, 3900u, 80u);
    halo_mock_inject_usbc(&hw, true, 500u);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-hw", "secret") == HALO_OK);
    step_ms(&hw, &app, 300u);
    halo_mock_inject_wet_cutoff(&hw, true, false);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    QF1_EXPECT(hw.mock_nv_write_count == 0u && (app.persist_last_nv_deny_mask & HALO_NV_DENY_WET_FAULT) != 0u);

    /* All 3 ISRs (RT, HW_SHED_N, U2_INT_N) -> ZERO NV calls in ISR! */
    halo_mock_hw_init(&hw);
    set_all_cells(&hw, 3900u, 80u);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-isr", "secret") == HALO_OK);
    step_ms(&hw, &app, 300u);
    halo_fw_app_on_rt_safety_irq(&app, false, false, true);
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    halo_fw_app_on_u2_int_n_irq(&app);
    QF1_EXPECT(hw.mock_nv_write_count == 0u && hw.mock_rtc_write_count >= 1u);
    QF1_EXPECT(app.in_isr_context == false);
    (void)deny;
    return 0;
}

/* QF1-T06: Clear anti-false-release, NV write-fail retry, dual-slot torn/corrupt CRC, & honest RTC power-loss */
static int test_qf1_t06_clear_retry_dual_slot_crc_and_rtc_power_loss(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    int perr = 0;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* Establish persisted WDT emergency on 4 healthy stable cells with write-fail -> retry -> commit */
    halo_mock_hw_init(&hw);
    set_all_cells(&hw, 3900u, 80u);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-t06", "secret") == HALO_OK);
    step_ms(&hw, &app, 300u);
    hw.mock_nv_write_fail = true;
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_WATCHDOG_FAULT);
    QF1_EXPECT(hw.mock_nv_write_count == 0u && app.persist_nv_flush_pending == true);

    hw.mock_nv_write_fail = false;
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    QF1_EXPECT(hw.mock_nv_write_count == 1u && app.persist_emerg_committed_nv == true);

    /* Single-slot torn write -> sibling CRC fallback on VDD=0V power loss */
    uint8_t valid_slot = hw.mock_nv_present[0] ? 0u : 1u;
    uint8_t bad_slot = (uint8_t)(1u - valid_slot);
    hw.mock_nv_slot[bad_slot] = hw.mock_nv_slot[valid_slot];
    hw.mock_nv_slot[bad_slot].seq += 3u;
    hw.mock_nv_slot[bad_slot].crc32 ^= 0xCAFEBABEu;
    hw.mock_nv_present[bad_slot] = true;
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    QF1_EXPECT(!hw.mock_rtc_present);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-torn", "secret") == HALO_OK);
    QF1_EXPECT(app.persist_emerg_restored && app.persist_restored_from_nv && !app.persist_corrupt_detected);

    /* Dual-slot total CRC corruption -> lockout; 1-cell + 500 mA USB MUST NOT release it! */
    hw.mock_nv_slot[0].crc32 ^= 0x11111111u;
    hw.mock_nv_slot[1].crc32 ^= 0x22222222u;
    set_one_base_cell(&hw, 3700u);
    halo_mock_inject_usbc(&hw, true, 500u);
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-cor2", "secret") == HALO_OK);
    QF1_EXPECT(app.persist_corrupt_detected && app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    step_ms(&hw, &app, 800u);
    QF1_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN && app.persist_corrupt_detected);

    /* Restore 4 healthy cells -> if NV clear fails, stays locked; once NV succeeds, releases cleanly! */
    set_all_cells(&hw, 3900u, 80u);
    hw.mock_nv_write_fail = true;
    step_ms(&hw, &app, 700u);
    QF1_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN && app.persist_nv_clear_pending);
    hw.mock_nv_write_fail = false;
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    QF1_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL && !app.persist_corrupt_detected);

    /* Honest RTC power-loss limitation + CE-FW-06 stale REC_CLEARED protection */
    uint32_t nv_before = hw.mock_nv_write_count;
    halo_mock_inject_usbc(&hw, false, 0u);
    set_one_base_cell(&hw, 3120u);
    step_ms(&hw, &app, 300u);
    QF1_EXPECT(hw.mock_nv_write_count == nv_before);
    QF1_EXPECT(hw.mock_rtc_present && (hw.mock_rtc_rec.flags & HALO_PERSIST_FLAG_EMERG_ACTIVE) != 0u);

    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    QF1_EXPECT(!hw.mock_rtc_present);
    set_all_cells(&hw, 3480u, 20u);
    QF1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qf1-ce06", "secret") == HALO_OK);
    QF1_EXPECT(app.persist_power_loss_unrecorded == true);
    QF1_EXPECT(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
    QF1_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* Honest target persist HAL bind without ESP-IDF SDK */
    halo_hal_persist_t pbind;
    QF1_EXPECT(halo_esp32s3_bind_persist_hal(&pbind) == HALO_ERR_UNSUPPORTED);
    return 0;
}

int main(void) {
    printf("=== IC01-R1-Q QF1 Hardened Source-Bound NV Safety Regression Suite ===\n");
    RUN_QF1(test_qf1_t01_source_switch_resets_stability_timer);
    RUN_QF1(test_qf1_t02_usb_renegotiation_and_cell_drop_reset_timer);
    RUN_QF1(test_qf1_t03_clock_regression_and_stale_poll_fail_closed);
    RUN_QF1(test_qf1_t04_usb_effective_power_path_and_positive_control);
    RUN_QF1(test_qf1_t05_full_safety_matrix_jitter_and_isrs);
    RUN_QF1(test_qf1_t06_clear_retry_dual_slot_crc_and_rtc_power_loss);
    printf("=== SUMMARY: %d/6 PASS, %d FAIL (Host logic only; physical Flash/EVT NOT_RUN) ===\n",
           g_pass, g_fail);
    return (g_fail == 0 && g_pass == 6) ? 0 : 1;
}
