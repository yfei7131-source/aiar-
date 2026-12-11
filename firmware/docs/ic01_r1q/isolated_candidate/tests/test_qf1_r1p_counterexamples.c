/*
 * IC01-R1-Q (QF1 / R1P-GPT-FW-01) Counterexample Reproduction Against UNMODIFIED R1-P (be07d18d)
 *
 * Reproduces 6 real, source-reachable supply-switching, stability-timer-inheritance, clock-anomaly,
 * and USB-effective-power-path defects in fixed R1-P isolated candidate (patch Blob 1481744f...):
 *   CE-R1Q-01: Multi-cell -> newly plugged USB inherits stale stability timer (0 ms settle -> NV write!)
 *   CE-R1Q-02: USB -> battery source switch inherits stale stability timer (0 ms settle -> NV write!)
 *   CE-R1Q-03: USB current re-negotiation / replug session change inherits stability timer!
 *   CE-R1Q-04: Healthy cell count / topology drop (4 -> 2 cells, hotswap edge) inherits stability timer!
 *   CE-R1Q-05: Clock regression (now_ms < last_poll_ms) & stale single-poll jump still pass NV admission!
 *   CE-R1Q-06: 1 base cell (RB 38.1 mA I_CL) + 500 mA USB hallucinates 1500 mW direct VSYS power path
 *              (even with Wi-Fi 480 mW active!) despite 4x BQ25170 sitting upstream of branch I_CL!
 *
 * NOTE: Host mock verifies logic ONLY; does NOT claim physical Flash or EVT board testing.
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/fw_app.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdio.h>

static int g_repro = 0;
static int g_miss = 0;

#define CE_ASSERT(cond, msg) do { \
    if (!(cond)) { \
        fprintf(stderr, "  [UNEXPECTED] %s:%d: %s\n", __func__, __LINE__, (msg)); \
        return 1; \
    } \
} while (0)

#define RUN_CE(fn) do { \
    int rc = fn(); \
    if (rc == 0) { printf("[REPRODUCED] %s\n", #fn); g_repro++; } \
    else { printf("[NOT_REPRODUCED] %s\n", #fn); g_miss++; } \
} while (0)

static void set_all_cells(halo_mock_hw_t *hw, uint16_t mv, uint8_t soc) {
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        halo_mock_inject_cell(hw, (halo_cell_slot_t)i, true, mv, soc, 300, HALO_HW_PROT_NONE);
        halo_mock_inject_cell_observability(hw, (halo_cell_slot_t)i, HALO_MEAS_MEASURED, HALO_CELL_VALID_ALL, true, HALO_CHG_IDLE);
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

/* CE-R1Q-01: 4 healthy cells stable 300 ms -> switch to 1 cell + brand-new 500 mA USB -> 0 ms settle NV write! */
static int ce_r1q_01_multicell_to_new_usb_inherits_timer(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-q01", "secret") == HALO_OK, "init");

    set_all_cells(&hw, 3900u, 80u);
    step_ms(&hw, &app, 300u);
    uint64_t since_before = app.persist_supply_stable_since_ms;

    /* Suddenly drop 3 cells AND attach brand-new USB (0 ms settled on USB!) */
    set_one_base_cell(&hw, 3600u);
    halo_mock_inject_usbc(&hw, true, 500u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);

    bool admitted = halo_fw_app_eval_nv_write_safety(&app, &deny);
    printf("    R1-P observed: since_before=%llu since_after=%llu admitted=%d deny=0x%x\n",
           (unsigned long long)since_before, (unsigned long long)app.persist_supply_stable_since_ms,
           (int)admitted, (unsigned)deny);
    CE_ASSERT(app.persist_supply_stable_since_ms == since_before, "expected R1-P bug: timer inherited!");
    CE_ASSERT(admitted == true, "expected R1-P bug: 0ms new USB admitted immediately!");
    return 0;
}

/* CE-R1Q-02: Stable USB + 1 cell -> USB unplug & switch to 3 cells -> inherits timer (0 ms settle)! */
static int ce_r1q_02_usb_to_battery_inherits_timer(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    set_one_base_cell(&hw, 3600u);
    halo_mock_inject_usbc(&hw, true, 500u);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-q02", "secret") == HALO_OK, "init");
    step_ms(&hw, &app, 300u);
    uint64_t since_before = app.persist_supply_stable_since_ms;

    /* Unplug USB and switch to 3 cells */
    halo_mock_inject_usbc(&hw, false, 0u);
    set_all_cells(&hw, 3600u, 50u);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);

    bool admitted = halo_fw_app_eval_nv_write_safety(&app, &deny);
    printf("    R1-P observed: since_before=%llu since_after=%llu admitted=%d\n",
           (unsigned long long)since_before, (unsigned long long)app.persist_supply_stable_since_ms, (int)admitted);
    CE_ASSERT(app.persist_supply_stable_since_ms == since_before && admitted, "expected R1-P bug: USB->BAT timer inherited!");
    return 0;
}

/* CE-R1Q-03: USB current re-negotiation (500 mA -> 1500 mA) inherits stability timer without re-settling! */
static int ce_r1q_03_usb_renegotiation_inherits_timer(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    set_all_cells(&hw, 3600u, 50u);
    halo_mock_inject_usbc(&hw, true, 500u);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-q03", "secret") == HALO_OK, "init");
    step_ms(&hw, &app, 300u);
    uint64_t since_before = app.persist_supply_stable_since_ms;

    /* Change USB current advertisement 500 mA -> 1500 mA (port switch / PD renegotiation) */
    halo_mock_inject_usbc(&hw, true, 1500u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);

    bool admitted = halo_fw_app_eval_nv_write_safety(&app, &deny);
    printf("    R1-P observed: usb_ma=%u since_before=%llu since_after=%llu admitted=%d\n",
           (unsigned)hw.usbc.max_current_ma, (unsigned long long)since_before,
           (unsigned long long)app.persist_supply_stable_since_ms, (int)admitted);
    CE_ASSERT(app.persist_supply_stable_since_ms == since_before && admitted, "expected R1-P bug: USB renegotiation inherited timer!");
    return 0;
}

/* CE-R1Q-04: Healthy cell count drops 4 -> 2 (hotswap_event_edge=true) inherits stability timer! */
static int ce_r1q_04_cell_count_drop_hotswap_inherits_timer(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    set_all_cells(&hw, 3600u, 50u);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-q04", "secret") == HALO_OK, "init");
    step_ms(&hw, &app, 300u);
    uint64_t since_before = app.persist_supply_stable_since_ms;

    /* Detach LB + LR -> 4 cells drop to 2 cells (RB+RR) right on hotswap edge */
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);

    bool admitted = halo_fw_app_eval_nv_write_safety(&app, &deny);
    printf("    R1-P observed: cells=%u hotswap_edge=%d since_before=%llu since_after=%llu admitted=%d\n",
           (unsigned)app.bat.active_healthy_cell_count, (int)app.bat.hotswap_event_edge,
           (unsigned long long)since_before, (unsigned long long)app.persist_supply_stable_since_ms, (int)admitted);
    CE_ASSERT(app.bat.hotswap_event_edge == true, "hotswap edge expected");
    CE_ASSERT(app.persist_supply_stable_since_ms == since_before && admitted, "expected R1-P bug: 4->2 hotswap inherited timer!");
    return 0;
}

/* CE-R1Q-05: Clock regression (backward jump) & stale single-poll 500 ms jump both pass R1-P admission! */
static int ce_r1q_05_clock_regression_and_stale_poll_pass(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* Part A: Stale single poll at t=1000 ms, then clock jumps +500 ms with ZERO intermediate polls! */
    halo_mock_hw_init(&hw);
    set_all_cells(&hw, 3900u, 80u);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-q05a", "secret") == HALO_OK, "initA");
    hw.now_ms += 500u; /* NO halo_fw_app_step / NO poll! */
    bool stale_admitted = halo_fw_app_eval_nv_write_safety(&app, &deny);

    /* Part B: Clock runs to 1400 ms then regresses backward to 1250 ms (> since_ms=1000, < last_poll=1400)! */
    step_ms(&hw, &app, 400u);
    hw.now_ms -= 150u; /* Backward clock jump! */
    bool regressed_admitted = halo_fw_app_eval_nv_write_safety(&app, &deny);

    printf("    R1-P observed: stale_single_poll_admitted=%d clock_regressed_admitted=%d\n",
           (int)stale_admitted, (int)regressed_admitted);
    CE_ASSERT(stale_admitted == true, "expected R1-P bug: single stale poll accepted!");
    CE_ASSERT(regressed_admitted == true, "expected R1-P bug: backward clock jump accepted!");
    return 0;
}

/* CE-R1Q-06: 1 base cell (RB 38.1 mA I_CL = 136 mW @ 3.6 V) + 500 mA USB hallucinates 1500 mW ->
 *            even with Wi-Fi (480 mW) active, R1-P admits NV write on a single 38.1 mA branch! */
static int ce_r1q_06_usb_1500mw_overestimation_on_single_base_cell(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    uint32_t deny = 0u;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    set_one_base_cell(&hw, 3600u);
    halo_mock_inject_usbc(&hw, true, 500u);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-q06", "secret") == HALO_OK, "init");
    step_ms(&hw, &app, 300u);

    hw.wifi_active = true; /* 480 mW Wi-Fi + 25 mW tree + 215 mW Flash = 720 mW on 1x 38.1 mA RB branch! */
    bool admitted = halo_fw_app_eval_nv_write_safety(&app, &deny);
    uint32_t before = hw.mock_nv_write_count;
    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WATCHDOG_FAULT);
    printf("    R1-P observed: 1-base-cell(38.1mA)+USB500mA+WiFi(480mW) admitted=%d nv_delta=%u\n",
           (int)admitted, (unsigned)(hw.mock_nv_write_count - before));
    CE_ASSERT(admitted == true && hw.mock_nv_write_count > before,
              "expected R1-P bug: 1500 mW USB overestimation allowed NV write on 1 base cell + Wi-Fi!");
    return 0;
}

int main(void) {
    printf("=== IC01-R1-Q QF1 Counterexample Suite on UNMODIFIED R1-P (be07d18d) ===\n");
    RUN_CE(ce_r1q_01_multicell_to_new_usb_inherits_timer);
    RUN_CE(ce_r1q_02_usb_to_battery_inherits_timer);
    RUN_CE(ce_r1q_03_usb_renegotiation_inherits_timer);
    RUN_CE(ce_r1q_04_cell_count_drop_hotswap_inherits_timer);
    RUN_CE(ce_r1q_05_clock_regression_and_stale_poll_pass);
    RUN_CE(ce_r1q_06_usb_1500mw_overestimation_on_single_base_cell);
    printf("=== SUMMARY: %d/6 real R1P-GPT-FW-01 counterexamples reproduced, %d unexpected ===\n",
           g_repro, g_miss);
    return (g_miss == 0 && g_repro == 6) ? 0 : 1;
}
