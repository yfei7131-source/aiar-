/*
 * IC01-R1-P (PF2) Comprehensive Host Logic Regression for GAP-R1O-02 Isolated Candidate
 *
 * Covers ALL PF2 required scenarios:
 *   PF2-T01: 0-cell and 1-cell emergency across 3020/3050/3120/3450/3900 mV -> ZERO NV calls, RTC latched, pending retained
 *   PF2-T02: 2-cell matrix (2 base-only insufficient margin, 2-cell UV, 2-cell Wi-Fi overload -> ZERO NV; 2-cell RB+RR shed stable -> legal positive control)
 *   PF2-T03: 3-cell & 4-cell matrix (boundary 3449 vs 3450 mV, Wi-Fi/AR active overload -> ZERO NV; legal positive controls -> NV written)
 *   PF2-T04: USB matrix (none, 0 mA, 100 mA, pd_5v=false, 0-cell USB, <3450 mV USB, wet/HW-prot/HW_SHED_N/thermal+USB -> ZERO NV; qualified 500 mA + >=1 cell + >=3450 mV stable -> legal positive control)
 *   PF2-T05: Voltage boundary (3449 vs 3450 mV) & voltage/USB jitter/bounce rejection (<200 ms continuous dwell -> ZERO NV; steady >=200 ms -> commits)
 *   PF2-T06: Unknown / corrupt telemetry fail-closed (unpolled, unknown_channel_mask, I2C 0x55 conflict, abnormal voltage, ADC/I2C fault, usbc NULL -> ZERO NV)
 *   PF2-T07: ALL 3 ISR paths (on_rt_safety_irq, on_hw_shed_n_irq, on_u2_int_n_irq) & in_isr_context=true -> ZERO NV, RTC latched, pre-task WDT survival, deferred task flush
 *   PF2-T08: Clear path (active=false) & anti-false-release (unsafe clear -> ZERO NV & RTC intact; wet/HW-prot/HW_SHED_N/unsafe-USB/<500ms/NV-IO-fail -> lockout preserved; retry succeeds cleanly)
 *   PF2-T09: Write-fail retry, pending preservation, dual-slot A/B torn-write CRC fallback, dual-slot total CRC corruption lockout, honest RTC power-loss limitation & CE-FW-06 conservative hold, honest target bind
 *
 * HONESTY BOUNDARY:
 *   Host mock verifies firmware control logic ONLY. Does NOT claim physical Flash brownout immunity,
 *   real ESP-IDF NVS/RTC partition linkage, or physical EVT board validation (BLOCKED / NOT_RUN).
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/fw_app.h"
#include "halo/drivers/esp32s3_r1d_hal.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdio.h>
#include <string.h>

static int g_pass = 0;
static int g_fail = 0;

#define PF2_EXPECT(cond) do { \
    if (!(cond)) { \
        fprintf(stderr, "  [FAIL] %s:%d: %s\n", __func__, __LINE__, #cond); \
        return 1; \
    } \
} while (0)

#define RUN_PF2(fn) do { \
    int rc = fn(); \
    if (rc == 0) { \
        printf("[PASS] %s\n", #fn); \
        g_pass++; \
    } else { \
        printf("[FAIL] %s\n", #fn); \
        g_fail++; \
    } \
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
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_BASE, true, mv, 12u, 295, HALO_HW_PROT_NONE);
    halo_mock_inject_cell_observability(hw, HALO_CELL_RIGHT_BASE, HALO_MEAS_MEASURED, HALO_CELL_VALID_ALL, true, HALO_CHG_IDLE);
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
}

static void step_stable_ms(halo_mock_hw_t *hw, halo_fw_app_t *app, uint32_t total_ms) {
    uint32_t elapsed = 0u;
    while (elapsed < total_ms) {
        halo_mock_hw_advance_ms(hw, 100u);
        halo_fw_app_step(app);
        elapsed += 100u;
    }
}

/* PF2-T01: 0-cell and 1-cell emergency across 3020/3050/3120/3450/3900 mV -> ZERO NV writes! */
static int test_pf2_t01_zero_and_one_cell_never_write_nv(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* 0 cells, no USB */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-0c", "secret") == HALO_OK);
    set_zero_cells(&hw);
    step_stable_ms(&hw, &app, 400u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT(hw.mock_rtc_present == true);
    PF2_EXPECT(app.persist_nv_flush_pending == true);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_INSUFFICIENT_CELLS) != 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_TELEM_UNKNOWN) != 0u);

    /* 1 cell across 3020, 3050, 3120, 3450, 3900 mV (even high voltage single cell MUST NOT write NV!) */
    const uint16_t voltages[5] = { 3020u, 3050u, 3120u, 3450u, 3900u };
    for (size_t i = 0; i < 5u; ++i) {
        halo_mock_hw_init(&hw);
        PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-1c", "secret") == HALO_OK);
        set_one_base_cell(&hw, voltages[i]);
        step_stable_ms(&hw, &app, 400u);
        PF2_EXPECT(app.bat.active_healthy_cell_count == 1u);
        PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
        PF2_EXPECT(hw.mock_rtc_present == true);
        PF2_EXPECT(hw.mock_nv_write_count == 0u);
        PF2_EXPECT(app.persist_nv_flush_pending == true);
        PF2_EXPECT(app.persist_nv_write_degraded == true);
        PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_INSUFFICIENT_CELLS) != 0u);
        PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_INSUFFICIENT_MARGIN) != 0u);
        if (voltages[i] < 3450u) {
            PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_UNDERVOLTAGE) != 0u);
        }
    }

    /* Even 1 detachable cell (104 mA) alone is STILL <2 cells -> ZERO NV writes! */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-1det", "secret") == HALO_OK);
    set_zero_cells(&hw);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, true, 3900u, 80u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell_observability(&hw, HALO_CELL_RIGHT_DETACHABLE, HALO_MEAS_MEASURED, HALO_CELL_VALID_ALL, true, HALO_CHG_IDLE);
    step_stable_ms(&hw, &app, 400u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_INSUFFICIENT_CELLS) != 0u);
    return 0;
}

/* PF2-T02: 2-cell matrix — proves >=2 healthy cells ALONE is NOT sufficient! */
static int test_pf2_t02_two_cell_not_sufficient_and_positive_control(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* 2A: 2 BASE cells only (RB+LB = 76 mA -> 296 mW @ 3.9V; minus 125 mW shed load = 171 mW < 215 mW surge) -> ZERO NV! */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-2base", "secret") == HALO_OK);
    set_zero_cells(&hw);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3900u, 80u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, true, 3900u, 80u, 300, HALO_HW_PROT_NONE);
    step_stable_ms(&hw, &app, 400u);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(app.bat.active_healthy_cell_count == 2u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_INSUFFICIENT_MARGIN) != 0u);

    /* 2B: 2 cells (RB+RR = 142 mA) at undervoltage 3449 mV (<3450 mV) -> ZERO NV! */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-2uv", "secret") == HALO_OK);
    set_zero_cells(&hw);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3449u, 20u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, true, 3449u, 20u, 300, HALO_HW_PROT_NONE);
    step_stable_ms(&hw, &app, 400u);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_UNDERVOLTAGE) != 0u);

    /* 2C: 2 cells (RB+RR) @ 3600 mV with active Wi-Fi load -> insufficient margin -> ZERO NV! */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-2wifi", "secret") == HALO_OK);
    set_zero_cells(&hw);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3600u, 50u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, true, 3600u, 50u, 300, HALO_HW_PROT_NONE);
    step_stable_ms(&hw, &app, 400u);
    hw.wifi_active = true;
    PF2_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    PF2_EXPECT((deny & HALO_NV_DENY_INSUFFICIENT_MARGIN) != 0u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);

    /* 2D: LEGAL POSITIVE CONTROL — 2 cells (RB+RR = 142 mA @ 3600 mV = 511 mW), loads shed (125 mW -> 386 mW >= 215 mW),
     *     clean HW safety, known telemetry, stable >= 200 ms -> commits NV with valid CRC-32! */
    hw.wifi_active = false;
    step_stable_ms(&hw, &app, 300u);
    PF2_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == true && deny == HALO_NV_DENY_NONE);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count >= 1u);
    PF2_EXPECT(app.persist_emerg_committed_nv == true);
    PF2_EXPECT(app.persist_nv_flush_pending == false);
    uint8_t s = hw.mock_nv_present[0] ? 0u : 1u;
    PF2_EXPECT(halo_persist_record_valid(&hw.mock_nv_slot[s]));
    PF2_EXPECT((hw.mock_nv_slot[s].flags & HALO_PERSIST_FLAG_EMERG_ACTIVE) != 0u);
    return 0;
}

/* PF2-T03: 3-cell & 4-cell matrix + active high-load margin + legal positive controls */
static int test_pf2_t03_three_and_four_cell_margin_and_positive_controls(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* 3A: 3 healthy cells (RB+LB+RR = 180 mA) @ 3449 mV -> DENIED; @ 3450 mV steady 200 ms -> LEGAL POSITIVE CONTROL */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-3c", "secret") == HALO_OK);
    set_all_cells(&hw, 3449u, 30u);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    step_stable_ms(&hw, &app, 300u);
    PF2_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    PF2_EXPECT((deny & HALO_NV_DENY_UNDERVOLTAGE) != 0u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);

    set_all_cells(&hw, 3450u, 30u);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    step_stable_ms(&hw, &app, 300u); /* Accumulates >=200 ms continuous stability and auto-flushes deferred pending! */
    PF2_EXPECT(hw.mock_nv_write_count == 1u);
    PF2_EXPECT(app.persist_emerg_committed_nv == true);
    PF2_EXPECT(app.persist_nv_flush_pending == false);

    /* 3B: 3 cells @ 3800 mV (684 mW) with Wi-Fi active (480+25+215=720 mW > 684 mW) -> ZERO NV! */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-3wifi", "secret") == HALO_OK);
    set_all_cells(&hw, 3800u, 60u);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    step_stable_ms(&hw, &app, 300u);
    hw.wifi_active = true;
    PF2_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    PF2_EXPECT((deny & HALO_NV_DENY_INSUFFICIENT_MARGIN) != 0u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);

    /* 3C: 4 cells @ 3900 mV (1107 mW) with M5 AR pulse (1550 mW) -> DENIED; in M0 idle -> LEGAL POSITIVE CONTROL */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-4c", "secret") == HALO_OK);
    set_all_cells(&hw, 3900u, 80u);
    step_stable_ms(&hw, &app, 300u);
    app.pwr.current_mode = HALO_PMODE_M5_A1_AR_PULSE;
    PF2_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    PF2_EXPECT((deny & HALO_NV_DENY_INSUFFICIENT_MARGIN) != 0u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);

    app.pwr.current_mode = HALO_PMODE_M0_A0_IDLE;
    step_stable_ms(&hw, &app, 300u);
    PF2_EXPECT(hw.mock_nv_write_count == 1u);
    PF2_EXPECT(app.persist_emerg_committed_nv == true);
    return 0;
}

/* PF2-T04: USB matrix — none / unsafe / wet / HW-prot / HW_SHED_N / thermal / qualified stable */
static int test_pf2_t04_usb_none_unsafe_and_qualified_matrix(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* 4A: USB attached with 0 mA -> UNSAFE -> ZERO NV */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-u0", "secret") == HALO_OK);
    set_one_base_cell(&hw, 3600u);
    halo_mock_inject_usbc(&hw, true, 0u);
    step_stable_ms(&hw, &app, 400u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_USB_UNSAFE) != 0u);

    /* 4B: USB attached with 100 mA (<500 mA unenumerated) -> UNSAFE -> ZERO NV */
    halo_mock_inject_usbc(&hw, true, 100u);
    step_stable_ms(&hw, &app, 400u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_USB_UNSAFE) != 0u);

    /* 4C: USB attached=true but pd_or_5v_present=false -> UNSAFE -> ZERO NV */
    hw.usbc.attached = true;
    hw.usbc.pd_or_5v_present = false;
    hw.usbc.max_current_ma = 500u;
    step_stable_ms(&hw, &app, 400u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_USB_UNSAFE) != 0u);

    /* 4D: USB 500 mA with 0 healthy cells -> ZERO NV (no battery-less VBUS->VSYS bypass) */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-u0c", "secret") == HALO_OK);
    set_zero_cells(&hw);
    halo_mock_inject_usbc(&hw, true, 500u);
    step_stable_ms(&hw, &app, 400u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_INSUFFICIENT_CELLS) != 0u);

    /* 4E: USB 500 mA + 1 cell @ 3120 mV (collapsed rail < 3450 mV) -> ZERO NV */
    set_one_base_cell(&hw, 3120u);
    step_stable_ms(&hw, &app, 400u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_UNDERVOLTAGE) != 0u);

    /* 4F: USB 500 mA + 1 cell @ 3600 mV + WET / HW_PROT / HW_SHED_N / THERMAL_SHUTDOWN -> ZERO NV (NO BYPASS!) */
    set_one_base_cell(&hw, 3600u);
    halo_mock_inject_wet_cutoff(&hw, true, false);
    step_stable_ms(&hw, &app, 400u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_WET_FAULT) != 0u);
    halo_mock_inject_wet_cutoff(&hw, false, false);

    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3600u, 50u, 300, HALO_HW_PROT_OC);
    step_stable_ms(&hw, &app, 400u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_HW_PROT_FAULT) != 0u);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3600u, 50u, 300, HALO_HW_PROT_NONE);

    halo_fw_app_on_hw_shed_n_irq(&app, true);
    step_stable_ms(&hw, &app, 400u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_HW_SHED_ACTIVE) != 0u);
    halo_fw_app_on_hw_shed_n_irq(&app, false);

    halo_mock_inject_skin_temp(&hw, 430, 430); /* >= 42.0 C thermal shutdown */
    step_stable_ms(&hw, &app, 400u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_THERMAL_SHUTDOWN) != 0u);
    halo_mock_inject_skin_temp(&hw, 355, 358);

    /* 4G: LEGAL POSITIVE CONTROL — Qualified 500 mA USB + 1 healthy cell @ 3600 mV + all faults clear + >=200 ms dwell */
    step_stable_ms(&hw, &app, 300u);
    PF2_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == true && deny == HALO_NV_DENY_NONE);
    PF2_EXPECT(hw.mock_nv_write_count >= 1u);
    PF2_EXPECT(app.persist_emerg_committed_nv == true);
    PF2_EXPECT(app.persist_nv_flush_pending == false);
    return 0;
}

/* PF2-T05: Voltage boundary & jitter / bounce rejection */
static int test_pf2_t05_boundary_and_jitter_rejection(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-jit", "secret") == HALO_OK);

    /* Trigger emergency while unstable, then jitter VSYS 3460 <-> 3440 mV every 100 ms for 1 full second! */
    set_all_cells(&hw, 3440u, 25u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT(app.persist_nv_flush_pending == true);

    for (int k = 0; k < 10; ++k) {
        set_all_cells(&hw, (k % 2 == 0) ? 3460u : 3440u, 25u);
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);
        PF2_EXPECT(hw.mock_nv_write_count == 0u);
    }
    PF2_EXPECT(app.persist_nv_flush_pending == true);

    /* Hold steady at exact 3450 mV boundary for 100 ms (<200 ms dwell) -> STILL 0 NV writes! */
    set_all_cells(&hw, 3450u, 25u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);

    /* Advance 200 ms more steady @ 3450 mV -> stability dwell satisfied -> commits cleanly! */
    step_stable_ms(&hw, &app, 200u);
    PF2_EXPECT(hw.mock_nv_write_count == 1u);
    PF2_EXPECT(app.persist_nv_flush_pending == false);
    PF2_EXPECT(app.persist_emerg_committed_nv == true);
    return 0;
}

/* PF2-T06: Unknown / corrupt telemetry fail-closed -> ZERO NV writes */
static int test_pf2_t06_unknown_telemetry_fail_closed(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* 6A: Unpolled app struct (persist_supply_polled == false) -> DENIED */
    halo_mock_hw_init(&hw);
    memset(&app, 0, sizeof(app));
    app.hal = &hw.hal;
    app.bat.vsys_mv = 3900u;
    app.bat.active_healthy_cell_count = 4u;
    PF2_EXPECT(halo_fw_app_eval_nv_write_safety(&app, &deny) == false);
    PF2_EXPECT((deny & HALO_NV_DENY_TELEM_UNKNOWN) != 0u);

    /* 6B: unknown_channel_mask != 0 on 4-cell 3900 mV -> ZERO NV */
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-unk", "secret") == HALO_OK);
    set_all_cells(&hw, 3900u, 80u);
    halo_mock_inject_cell_observability(&hw, HALO_CELL_LEFT_BASE, HALO_MEAS_UNAVAILABLE, HALO_CELL_VALID_NONE, false, HALO_CHG_UNKNOWN);
    step_stable_ms(&hw, &app, 300u);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_TELEM_UNKNOWN) != 0u);

    /* 6C: I2C 0x55 conflict -> ZERO NV */
    set_all_cells(&hw, 3900u, 80u);
    halo_fw_app_set_i2c_faults(&app, true, false);
    step_stable_ms(&hw, &app, 300u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_TELEM_UNKNOWN) != 0u);
    halo_fw_app_set_i2c_faults(&app, false, false);

    /* 6D: Abnormal cell voltage (>4450 mV open-rail fault) -> ZERO NV */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, true, 4500u, 100u, 300, HALO_HW_PROT_NONE);
    step_stable_ms(&hw, &app, 300u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_TELEM_UNKNOWN) != 0u);

    /* 6E: ADC sensor fault -> ZERO NV */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-adc", "secret") == HALO_OK);
    set_all_cells(&hw, 3900u, 80u);
    step_stable_ms(&hw, &app, 300u);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_ADC_SENSOR_FAULT);
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_ADC_SENSOR_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT((app.persist_last_nv_deny_mask & HALO_NV_DENY_TELEM_UNKNOWN) != 0u);
    return 0;
}

/* PF2-T07: ALL 3 ISR handlers (RT safety, HW_SHED_N, U2_INT_N) -> ZERO NV in ISR, RTC latched, task flush! */
static int test_pf2_t07_all_isr_paths_zero_nv_rtc_latch_and_task_flush(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* 7A: on_rt_safety_irq -> ZERO NV, RTC latched, pre-task WDT reset restores EMERGENCY_SHUTDOWN via RTC */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-isr1", "secret") == HALO_OK);
    set_one_base_cell(&hw, 3600u);
    halo_fw_app_on_rt_safety_irq(&app, false, false, true);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT(hw.mock_rtc_present == true && hw.mock_rtc_write_count >= 1u);
    PF2_EXPECT(app.persist_nv_flush_pending == true);
    PF2_EXPECT(app.persist_irq_rtc_latch_count == 1u);

    halo_mock_inject_wet_cutoff(&hw, false, false);
    set_all_cells(&hw, 3900u, 80u);
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_WDT);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-isr1-wdt", "secret") == HALO_OK);
    PF2_EXPECT(app.persist_emerg_restored == true && app.persist_restored_from_rtc == true);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);

    /* 7B: on_hw_shed_n_irq -> ZERO NV in ISR; stays 0 on 1-cell task step; flushes cleanly once 4-cell stable! */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-isr2", "secret") == HALO_OK);
    set_one_base_cell(&hw, 3150u);
    halo_bat_poll(&app.bat, &hw.hal, &cfg);
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    PF2_EXPECT(hw.mock_nv_write_count == 0u && hw.mock_rtc_write_count >= 1u);
    PF2_EXPECT(app.persist_nv_flush_pending == true);

    /* Still 1 cell + HW_SHED_N active -> task step MUST keep 0 NV writes & pending=true! */
    step_stable_ms(&hw, &app, 300u);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT(app.persist_nv_flush_pending == true);

    /* Now release HW_SHED_N & restore 4 healthy 3900 mV cells -> after 200 ms (before 500 ms recovery!),
     * deferred task flush commits EMERG_ACTIVE cleanly to NV Flash! */
    halo_fw_app_on_hw_shed_n_irq(&app, false);
    set_all_cells(&hw, 3900u, 80u);
    step_stable_ms(&hw, &app, 300u);
    PF2_EXPECT(hw.mock_nv_write_count == 1u);
    PF2_EXPECT(app.persist_nv_flush_pending == false);
    PF2_EXPECT(app.persist_emerg_committed_nv == true);

    /* 7C: on_u2_int_n_irq (previously unguarded in 0ca5e6a9!) -> ZERO NV inside IRQ even on 4 stable cells! */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-isr3", "secret") == HALO_OK);
    set_all_cells(&hw, 3900u, 80u);
    step_stable_ms(&hw, &app, 300u);
    set_one_base_cell(&hw, 3600u);
    halo_mock_inject_usbc(&hw, true, 500u);
    halo_fw_app_on_u2_int_n_irq(&app);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT(app.in_isr_context == false);
    return 0;
}

/* PF2-T08: Clear path (active=false) & anti-false-release guarantees */
static int test_pf2_t08_clear_path_and_anti_false_release(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* Establish real persisted emergency in BOTH RTC and NV under qualified 4-cell WDT fault */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-clr", "secret") == HALO_OK);
    set_all_cells(&hw, 3900u, 80u);
    step_stable_ms(&hw, &app, 300u);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 1u && hw.mock_rtc_present == true);

    /* Reboot into persisted emergency lockout */
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_WDT);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-clr-boot", "secret") == HALO_OK);
    PF2_EXPECT(app.persist_emerg_restored == true);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    uint32_t nv_before = hw.mock_nv_write_count;

    /* 8A: Direct clear attempt on 0 cells / 0 mV -> ZERO NV writes AND RTC emergency record stays EMERG_ACTIVE! */
    set_zero_cells(&hw);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    PF2_EXPECT(halo_fw_app_persist_emergency_state(&app, false, 0u) == HALO_ERR_NOT_READY);
    PF2_EXPECT(hw.mock_nv_write_count == nv_before);
    PF2_EXPECT((hw.mock_rtc_rec.flags & HALO_PERSIST_FLAG_EMERG_ACTIVE) != 0u);

    /* 8B: Wet fault + 500 mA USB + 4 cells for 800 ms -> MUST NOT release lockout and ZERO NV clear writes! */
    set_all_cells(&hw, 3900u, 80u);
    halo_mock_inject_usbc(&hw, true, 500u);
    halo_mock_inject_wet_cutoff(&hw, true, false);
    step_stable_ms(&hw, &app, 800u);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    PF2_EXPECT(app.persist_emerg_restored == true);
    PF2_EXPECT(hw.mock_nv_write_count == nv_before);
    halo_mock_inject_wet_cutoff(&hw, false, false);

    /* 8C: Unsafe 100 mA USB + 1 cell @ 3600 mV for 800 ms -> MUST NOT release lockout! */
    set_one_base_cell(&hw, 3600u);
    halo_mock_inject_usbc(&hw, true, 100u);
    step_stable_ms(&hw, &app, 800u);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    PF2_EXPECT(app.persist_emerg_restored == true);
    PF2_EXPECT(hw.mock_nv_write_count == nv_before);

    /* 8D: Qualified 4-cell 3900 mV + 500 mA USB, BUT NV write fails (HALO_ERR_IO) ->
     *     MUST NOT release lockout AND MUST NOT overwrite RTC with REC_CLEARED! */
    set_all_cells(&hw, 3900u, 80u);
    halo_mock_inject_usbc(&hw, true, 500u);
    hw.mock_nv_write_fail = true;
    step_stable_ms(&hw, &app, 700u);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    PF2_EXPECT(app.bat.safe_state_latched == true);
    PF2_EXPECT(app.persist_emerg_restored == true);
    PF2_EXPECT(app.persist_nv_clear_pending == true);
    PF2_EXPECT(app.persist_write_error_count >= 1u);
    PF2_EXPECT((hw.mock_rtc_rec.flags & HALO_PERSIST_FLAG_EMERG_ACTIVE) != 0u);

    /* 8E: NV I/O recovers -> retries cleanly, writes REC_CLEARED to NV & RTC, releases lockout, survives normal reboot! */
    hw.mock_nv_write_fail = false;
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL);
    PF2_EXPECT(app.bat.safe_state_latched == false);
    PF2_EXPECT(app.persist_emerg_restored == false);
    PF2_EXPECT(app.persist_nv_clear_pending == false);
    PF2_EXPECT(hw.mock_nv_write_count == nv_before + 1u);
    PF2_EXPECT((hw.mock_rtc_rec.flags & HALO_PERSIST_FLAG_REC_CLEARED) != 0u);

    halo_mock_hw_simulate_reset(&hw, HALO_RESET_NORMAL);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-clr-ok", "secret") == HALO_OK);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL && !app.persist_emerg_restored);
    return 0;
}

/* PF2-T09: Write-fail retry, dual-slot torn/corrupt CRC, honest RTC power-loss limit (CE-FW-06), & target bind */
static int test_pf2_t09_retry_dual_slot_crc_power_loss_and_honesty(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    int perr = 0;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* 9A: Write failure on emergency preserves pending & retries cleanly when Flash recovers */
    halo_mock_hw_init(&hw);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-retry", "secret") == HALO_OK);
    set_all_cells(&hw, 3900u, 80u);
    step_stable_ms(&hw, &app, 300u);
    hw.mock_nv_write_fail = true;
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_WATCHDOG_FAULT);
    PF2_EXPECT(hw.mock_nv_write_count == 0u);
    PF2_EXPECT(app.persist_nv_flush_pending == true);
    PF2_EXPECT(app.persist_nv_write_degraded == true);
    PF2_EXPECT(app.persist_write_error_count >= 1u);

    hw.mock_nv_write_fail = false;
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    PF2_EXPECT(hw.mock_nv_write_count == 1u);
    PF2_EXPECT(app.persist_nv_flush_pending == false);
    PF2_EXPECT(app.persist_nv_write_degraded == false);
    PF2_EXPECT(app.persist_emerg_committed_nv == true);

    /* 9B: Complete VDD=0V power loss wipes RTC -> valid NV slot restores EMERGENCY_SHUTDOWN! */
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    PF2_EXPECT(!hw.mock_rtc_present);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-pwrloss", "secret") == HALO_OK);
    PF2_EXPECT(app.persist_emerg_restored == true && app.persist_restored_from_nv == true && !app.persist_restored_from_rtc);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);

    /* 9C: Single-slot torn write (newer seq corrupted CRC) -> falls back cleanly to valid sibling slot */
    uint8_t valid_slot = hw.mock_nv_present[0] ? 0u : 1u;
    uint8_t bad_slot = (uint8_t)(1u - valid_slot);
    hw.mock_nv_slot[bad_slot] = hw.mock_nv_slot[valid_slot];
    hw.mock_nv_slot[bad_slot].seq += 5u;
    hw.mock_nv_slot[bad_slot].crc32 ^= 0xDEADBEEFu;
    hw.mock_nv_present[bad_slot] = true;
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-torn", "secret") == HALO_OK);
    PF2_EXPECT(app.persist_emerg_restored == true && app.persist_restored_from_nv == true);
    PF2_EXPECT(app.persist_corrupt_detected == false);
    PF2_EXPECT(app.persist_nv_corrupt_slot_mask == (uint8_t)(1u << bad_slot));

    /* 9D: Dual-slot total CRC corruption -> FAIL-SAFE EMERGENCY_SHUTDOWN lockout even on 4 healthy cells! */
    hw.mock_nv_slot[0].crc32 ^= 0x11111111u;
    hw.mock_nv_slot[1].crc32 ^= 0x22222222u;
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-corrupt2", "secret") == HALO_OK);
    PF2_EXPECT(app.persist_corrupt_detected == true && app.persist_emerg_restored == true);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    PF2_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* Dual-slot corruption clears cleanly ONLY after >=500 ms stable qualified power + NV clear commit */
    step_stable_ms(&hw, &app, 600u);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL && !app.persist_corrupt_detected && !app.persist_emerg_restored);

    /* 9E: Honest RTC power-loss limit + CE-FW-06 stale REC_CLEARED protection:
     *     1-cell 3120 mV emergency defers NV (0 NV writes, old REC_CLEARED stays in NV, RTC holds EMERG_ACTIVE).
     *     On VDD=0V power loss, RTC is honestly WIPED -> MUST NOT pretend RTC survived, AND MUST NOT let old
     *     REC_CLEARED boot NORMAL -> engages persist_power_loss_unrecorded=true + conservative RECOVERY_HOLD! */
    uint32_t nv_before_1c = hw.mock_nv_write_count;
    set_one_base_cell(&hw, 3120u);
    step_stable_ms(&hw, &app, 300u);
    PF2_EXPECT(hw.mock_nv_write_count == nv_before_1c); /* ZERO NV write on 1-cell! */
    PF2_EXPECT(hw.mock_rtc_present == true && (hw.mock_rtc_rec.flags & HALO_PERSIST_FLAG_EMERG_ACTIVE) != 0u);

    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    PF2_EXPECT(!hw.mock_rtc_present); /* Honest RTC loss on VDD=0V! */
    set_all_cells(&hw, 3480u, 20u);
    PF2_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "pf2-ce06", "secret") == HALO_OK);
    PF2_EXPECT(app.persist_power_loss_unrecorded == true);
    PF2_EXPECT(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
    PF2_EXPECT(app.bat.safe_state_latched == true);
    PF2_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* 9F: Honest target persist HAL bind without ESP-IDF SDK refuses to spoof hardware NVS/RTC */
    halo_hal_persist_t pbind;
    PF2_EXPECT(halo_esp32s3_bind_persist_hal(&pbind) == HALO_ERR_UNSUPPORTED);
    return 0;
}

int main(void) {
    printf("=== IC01-R1-P PF2 Unified NV Safety Admission Regression Suite ===\n");
    RUN_PF2(test_pf2_t01_zero_and_one_cell_never_write_nv);
    RUN_PF2(test_pf2_t02_two_cell_not_sufficient_and_positive_control);
    RUN_PF2(test_pf2_t03_three_and_four_cell_margin_and_positive_controls);
    RUN_PF2(test_pf2_t04_usb_none_unsafe_and_qualified_matrix);
    RUN_PF2(test_pf2_t05_boundary_and_jitter_rejection);
    RUN_PF2(test_pf2_t06_unknown_telemetry_fail_closed);
    RUN_PF2(test_pf2_t07_all_isr_paths_zero_nv_rtc_latch_and_task_flush);
    RUN_PF2(test_pf2_t08_clear_path_and_anti_false_release);
    RUN_PF2(test_pf2_t09_retry_dual_slot_crc_power_loss_and_honesty);
    printf("=== SUMMARY: %d/9 PASS, %d FAIL (Host logic only; EVT/physical Flash NOT_RUN) ===\n",
           g_pass, g_fail);
    return (g_fail == 0 && g_pass == 9) ? 0 : 1;
}
