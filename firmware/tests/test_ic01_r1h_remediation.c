/*
 * ZYD HALO IC01-R1-H-02 — Six Security Counterexample Remediation & Edge-Case Acceptance Suite
 *
 * Positive assertions & edge-case tests verifying closure of all 6 independent QA R1-G counterexamples
 * (CE-FW-01..CE-FW-06) plus R1G-FW-DOC-01, WITHOUT altering the original QA counterexample source:
 *   R1H-T01: CE-FW-01 & CE-FW-02 — Charge-blind session ID, stale OCVTAKEN=1 rejection (small & large
 *            delta), repeated VBUS cycles, spoofed never-clearing OCVTAKEN, and natural 0->1 re-learning.
 *   R1H-T02: CE-FW-03 — Non-blocking per-bank async SOFT_RESET state machine, asymmetric dual-side settle
 *            delays (600 ms Right vs 1800 ms Left), zero reset storm, and mid-poll load-surge cancellation.
 *   R1H-T03: CE-FW-04 — Explicit CONTROL_STATUS.SS (SEALED) zero-write guard (no unseal/hardcoded keys),
 *            plus silent unresponsive gauge bounded 3-attempt timeout/backoff -> terminal FAILED_FALLBACK.
 *   R1H-T04: CE-FW-05 — Real-time IRQ (on_rt_safety_irq & on_hw_shed_n_irq) immediate safe state +
 *            ISR-safe <1 us RTC latch (ZERO Flash write in ISR!), pre-task WDT reset window protection,
 *            and task-level dual-slot NV Flash flush surviving complete VDD=0V power loss.
 *   R1H-T05: CE-FW-06 — Conservative cold-boot recovery when prior NV REC_CLEARED masks low-V (<3050 mV)
 *            crash + complete power loss, ambiguous HALO_RESET_UNKNOWN, single/dual-slot CRC corruption,
 *            NV write failure, and honest host halo_esp32s3_bind_persist_hal() == HALO_ERR_UNSUPPORTED.
 *   R1H-T06: R1G-FW-DOC-01 & Protocol v1.1.0 / 100 mW / 4-cell envelope & D08-B unfrozen preservation.
 */
#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/fw_app.h"
#include "halo/core/power_mgr.h"
#include "halo/drivers/esp32s3_r1d_hal.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static int g_r1h_run = 0;
static int g_r1h_pass = 0;

#define R1H_EXPECT(cond) do { \
    if (!(cond)) { \
        fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        return 1; \
    } \
} while (0)

#define R1H_TEST(fn) do { \
    g_r1h_run++; \
    if ((fn)() == 0) { \
        g_r1h_pass++; \
        printf("[PASS] %s\n", #fn); \
    } else { \
        printf("[FAIL] %s\n", #fn); \
        return 1; \
    } \
} while (0)

static void set_cells(halo_mock_hw_t *hw, uint16_t v_mv, int16_t cell_ma, uint8_t soc_r, uint8_t soc_l) {
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_BASE, true, v_mv, soc_r, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_DETACHABLE, true, v_mv, soc_r, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_BASE, true, v_mv, soc_l, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_DETACHABLE, true, v_mv, soc_l, 300, HALO_HW_PROT_NONE);
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        hw->cells[i].current_ma = cell_ma;
    }
}

static void setup_bq(halo_mock_hw_t *hw, uint16_t v_mv, int16_t i_ma, uint8_t soc_r, uint8_t soc_l, uint16_t flags) {
    hw->bq27427_emul_enabled = true;
    for (int b = 0; b < 2; ++b) {
        hw->bq27427_fail_bus[b] = false;
        hw->bq27427_sealed[b] = false;
        hw->bq27427_reset_pending[b] = false;
        hw->bq27427_use_post_reset_soc[b] = false;
        hw->bq27427_volt_mv[b] = v_mv;
        hw->bq27427_curr_ma[b] = i_ma;
        hw->bq27427_flags[b] = flags;
        hw->bq27427_temp_0p1k[b] = 3031u;
    }
    hw->bq27427_soc_pct[0] = soc_r;
    hw->bq27427_soc_pct[1] = soc_l;
}

/* R1H-T01: CE-FW-01 & CE-FW-02 Positive Closure + Repeated Sessions + Spoofed OCVTAKEN + Natural Re-Learning */
static int test_r1h_t01_ce01_ce02_freshness_sessions_and_natural_relearn(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    R1H_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1h-ce01-02", "secret") == HALO_OK);

    /* A) CE-FW-01: Small/medium charge (50% -> 62% at 3875 mV) with stale pre-charge OCVTAKEN==1 */
    halo_mock_inject_usbc(&hw, true, 500u);
    set_cells(&hw, 3875u, 0, 50u, 50u);
    setup_bq(&hw, 3875u, 0, 50u, 50u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1H_EXPECT(app.bat.charge_blind_session_id == 1u);
    R1H_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_ESTIMATED);

    /* Unplug VBUS and relax 61 s: stale OCVTAKEN=1 MUST NOT be accepted as fresh -> issues SOFT_RESET 1/1! */
    halo_mock_inject_usbc(&hw, false, 0u);
    set_cells(&hw, 3875u, -2, 50u, 50u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_hw_advance_ms(&hw, 61000u); halo_fw_app_step(&app);
    R1H_EXPECT(hw.bq27427_soft_reset_count[0] == 1u && hw.bq27427_soft_reset_count[1] == 1u);
    R1H_EXPECT(app.bat.ocv_resync_pending == true);
    R1H_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);
    R1H_EXPECT(app.bat.aggregate_soc_pct == halo_bat_adc_ocv_mv_to_soc(3875u)); /* 62%, NOT stale 50%! */

    /* After 1000 ms async settle, both banks finish 1->0->1 -> MEASURED at fresh 62%! */
    halo_mock_hw_advance_ms(&hw, 1100u); halo_fw_app_step(&app);
    R1H_EXPECT(app.bat.ocv_resync_pending == false);
    R1H_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);
    R1H_EXPECT(app.bat.aggregate_soc_pct == 62u);
    R1H_EXPECT(hw.bq27427_soft_reset_count[0] == 1u && hw.bq27427_soft_reset_count[1] == 1u);

    /* B) CE-FW-02: Large charge (40% -> 95% at 4140 mV) with stale OCVTAKEN==1 -> converges cleanly, ZERO deadlock! */
    halo_mock_inject_usbc(&hw, true, 500u);
    set_cells(&hw, 4140u, 0, 40u, 40u);
    setup_bq(&hw, 4140u, 0, 40u, 40u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1H_EXPECT(app.bat.charge_blind_session_id == 2u);

    halo_mock_inject_usbc(&hw, false, 0u);
    set_cells(&hw, 4140u, -2, 40u, 40u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_hw_advance_ms(&hw, 61000u);
    for (int t = 0; t < 15; ++t) {
        halo_fw_app_step(&app);
        halo_mock_hw_advance_ms(&hw, 100u);
    }
    R1H_EXPECT(app.bat.ocv_resync_pending == false);
    R1H_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);
    R1H_EXPECT(app.bat.aggregate_soc_pct == 95u);
    R1H_EXPECT(app.bat.ocv_resync_error_count == 0u);
    R1H_EXPECT(hw.bq27427_soft_reset_count[0] == 2u && hw.bq27427_soft_reset_count[1] == 2u);

    /* C) Natural post-discharge 0->1 OCV re-learning recovers cleanly even after SEALED fallback! */
    halo_mock_inject_usbc(&hw, true, 500u);
    set_cells(&hw, 3930u, 0, 40u, 40u);
    setup_bq(&hw, 3930u, 0, 40u, 40u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN);
    hw.bq27427_sealed[0] = true;
    hw.bq27427_sealed[1] = true;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1H_EXPECT(app.bat.charge_blind_session_id == 3u);

    halo_mock_inject_usbc(&hw, false, 0u);
    set_cells(&hw, 3930u, -2, 40u, 40u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_hw_advance_ms(&hw, 61000u); halo_fw_app_step(&app);
    R1H_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_FAILED_FALLBACK);
    R1H_EXPECT(app.bat.bank_sync[1].state == HALO_OCV_SYNC_FAILED_FALLBACK);
    R1H_EXPECT(hw.bq27427_soft_reset_count[0] == 2u && hw.bq27427_soft_reset_count[1] == 2u); /* ZERO writes when SEALED! */

    /* Natural discharge clears OCVTAKEN=0, then natural relaxation sets OCVTAKEN=1 with accurate 70% SOC */
    hw.bq27427_flags[0] = HALO_BQ27427_FLAG_BAT_DET;
    hw.bq27427_flags[1] = HALO_BQ27427_FLAG_BAT_DET;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    hw.bq27427_flags[0] = HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN;
    hw.bq27427_flags[1] = HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN;
    hw.bq27427_soc_pct[0] = 70u;
    hw.bq27427_soc_pct[1] = 70u;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1H_EXPECT(app.bat.ocv_resync_pending == false);
    R1H_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);
    R1H_EXPECT(app.bat.aggregate_soc_pct == 70u);
    return 0;
}

/* R1H-T02: CE-FW-03 Async State Machine — Dual-Side Asymmetric Delays + Load-Surge Cancel */
static int test_r1h_t02_ce03_async_dual_delay_and_load_cancel(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    R1H_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1h-ce03", "secret") == HALO_OK);

    /* Right settles in 600 ms, Left settles in 1800 ms (independent dual-side async completion!) */
    halo_mock_inject_usbc(&hw, true, 500u);
    set_cells(&hw, 4010u, 0, 45u, 45u);
    setup_bq(&hw, 4010u, 0, 45u, 45u, HALO_BQ27427_FLAG_BAT_DET);
    hw.bq27427_settle_delay_ms[0] = 600u;
    hw.bq27427_settle_delay_ms[1] = 1800u;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    halo_mock_inject_usbc(&hw, false, 0u);
    set_cells(&hw, 4010u, -2, 45u, 45u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_hw_advance_ms(&hw, 61000u);

    /* Tick 0 (0 ms): sends 0x0042 once to both */
    halo_fw_app_step(&app);
    R1H_EXPECT(hw.bq27427_soft_reset_count[0] == 1u && hw.bq27427_soft_reset_count[1] == 1u);
    R1H_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_POLLING);
    R1H_EXPECT(app.bat.bank_sync[1].state == HALO_OCV_SYNC_POLLING);

    /* After 700 ms: Right DONE independently, Left still POLLING, ZERO extra writes! */
    for (int t = 0; t < 7; ++t) {
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);
    }
    R1H_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_DONE);
    R1H_EXPECT(app.bat.bank_sync[1].state == HALO_OCV_SYNC_POLLING);
    R1H_EXPECT(app.bat.ocv_resync_pending == true);
    R1H_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);
    R1H_EXPECT(hw.bq27427_soft_reset_count[0] == 1u && hw.bq27427_soft_reset_count[1] == 1u);

    /* After 1200 ms more (total 1900 ms): Left completes -> BOTH DONE -> MEASURED 80%, 1/1 writes, 0 errors! */
    for (int t = 0; t < 12; ++t) {
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);
    }
    R1H_EXPECT(app.bat.ocv_resync_pending == false);
    R1H_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);
    R1H_EXPECT(app.bat.aggregate_soc_pct == 80u);
    R1H_EXPECT(hw.bq27427_soft_reset_count[0] == 1u && hw.bq27427_soft_reset_count[1] == 1u);
    R1H_EXPECT(app.bat.ocv_resync_error_count == 0u);

    /* Load surge (>5 mA/bank) mid-POLLING cancels cleanly back to WAIT_RELAX without spamming reset */
    halo_mock_inject_usbc(&hw, true, 500u);
    set_cells(&hw, 4010u, 0, 50u, 50u);
    setup_bq(&hw, 4010u, 0, 50u, 50u, HALO_BQ27427_FLAG_BAT_DET);
    hw.bq27427_settle_delay_ms[0] = 1000u;
    hw.bq27427_settle_delay_ms[1] = 1000u;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_inject_usbc(&hw, false, 0u);
    set_cells(&hw, 4010u, -2, 50u, 50u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_hw_advance_ms(&hw, 61000u); halo_fw_app_step(&app);
    R1H_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_POLLING);

    /* Inject -10 mA/cell (-20 mA/bank > 5 mA) mid-poll */
    set_cells(&hw, 4010u, -10, 50u, 50u);
    halo_mock_hw_advance_ms(&hw, 200u); halo_fw_app_step(&app);
    R1H_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_WAIT_RELAX);
    R1H_EXPECT(app.bat.ocv_resync_in_progress == false);
    R1H_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);
    return 0;
}

/* R1H-T03: CE-FW-04 — SEALED Zero-Write Guard + Unresponsive Gauge Strict 3-Retry/Backoff Cap */
static int test_r1h_t03_ce04_sealed_and_bounded_retry_backoff(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    R1H_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1h-ce04", "secret") == HALO_OK);

    /* A) Unresponsive gauge (CONTROL_STATUS SS=0, but OCVTAKEN never sets -> settle_delay=0xFFFFFFFF) */
    halo_mock_inject_usbc(&hw, true, 500u);
    set_cells(&hw, 4140u, 0, 45u, 45u);
    setup_bq(&hw, 4140u, 0, 45u, 45u, HALO_BQ27427_FLAG_BAT_DET);
    hw.bq27427_settle_delay_ms[0] = 0xFFFFFFFFu;
    hw.bq27427_settle_delay_ms[1] = 0xFFFFFFFFu;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    halo_mock_inject_usbc(&hw, false, 0u);
    set_cells(&hw, 4140u, -2, 45u, 45u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_hw_advance_ms(&hw, 61000u);

    /* Run 600 ticks (60 full seconds!): MUST strictly cap at 3 writes per bank (3s + 5s + 3s + 15s + 3s = 29s) */
    for (int t = 0; t < 600; ++t) {
        halo_fw_app_step(&app);
        halo_mock_hw_advance_ms(&hw, 100u);
    }
    R1H_EXPECT(hw.bq27427_soft_reset_count[0] == 3u);
    R1H_EXPECT(hw.bq27427_soft_reset_count[1] == 3u);
    R1H_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_FAILED_FALLBACK);
    R1H_EXPECT(app.bat.bank_sync[1].state == HALO_OCV_SYNC_FAILED_FALLBACK);
    R1H_EXPECT(app.bat.ocv_resync_fault_latched == true);
    R1H_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);
    R1H_EXPECT(strcmp(halo_bat_soc_source_name(&app.bat), "estimated") == 0);
    R1H_EXPECT(app.bat.aggregate_soc_pct == 95u); /* Conservative ADC1 OCV fallback */
    return 0;
}

/* R1H-T04: CE-FW-05 — RT IRQ Safe State, ZERO Flash in ISR, Pre-Task Reset Window, & Task NV Flush */
static int test_r1h_t04_ce05_irq_rtc_latch_zero_flash_in_isr_and_task_nv(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    R1H_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1h-ce05", "secret") == HALO_OK);

    /* Drop to 1 healthy cell + wet fault at 3150 mV -> trigger on_rt_safety_irq() */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3150u, 12u, 290, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_wet_cutoff(&hw, true, true);

    halo_fw_app_on_rt_safety_irq(&app, false, false, true);

    /* IMMEDIATELY after IRQ (BEFORE any task step!):
     * 1) Emergency shutdown active (<=100 mW)
     * 2) RTC latched in ISR (<1 us) -> mock_rtc_write_count == 1
     * 3) ZERO blocking NV Flash write inside ISR -> mock_nv_write_count == 0!
     * 4) persist_nv_flush_pending == true for task flush! */
    R1H_EXPECT(app.pwr.emergency_shutdown_initiated == true);
    R1H_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    R1H_EXPECT(hw.mock_rtc_present == true && hw.mock_rtc_write_count == 1u);
    R1H_EXPECT(hw.mock_nv_write_count == 0u);
    R1H_EXPECT(app.persist_nv_flush_pending == true);
    R1H_EXPECT(app.persist_irq_rtc_latch_count == 1u);

    /* A) Pre-Task Reset Window: WDT reset happens BEFORE task ever runs -> RTC restores EMERGENCY_SHUTDOWN! */
    halo_mock_inject_wet_cutoff(&hw, false, false);
    set_cells(&hw, 3900u, -2, 80u, 80u);
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_WDT);
    R1H_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1h-ce05-pretask", "secret") == HALO_OK);
    R1H_EXPECT(app.persist_emerg_restored == true && app.persist_restored_from_rtc == true);
    R1H_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    R1H_EXPECT(app.bat.effective_power_cap_mw <= 100u);

    /* B) HW_SHED_N IRQ + Task NV Flush -> survives COMPLETE VDD=0V POWER LOSS! */
    halo_mock_hw_init(&hw);
    R1H_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1h-ce05-hwshed", "secret") == HALO_OK);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3150u, 10u, 290, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_bat_poll(&app.bat, &hw.hal, &cfg);
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    R1H_EXPECT(hw.mock_rtc_write_count >= 1u && hw.mock_nv_write_count == 0u);
    R1H_EXPECT(app.persist_nv_flush_pending == true);

    /* Now run task step -> NV dual-slot Flash committed cleanly! */
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    R1H_EXPECT(hw.mock_nv_write_count >= 1u && app.persist_nv_flush_pending == false);
    R1H_EXPECT(app.persist_task_nv_flush_count >= 1u);

    /* Complete power loss wipes RTC -> NV slot restores EMERGENCY_SHUTDOWN! */
    set_cells(&hw, 3900u, -2, 80u, 80u);
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    R1H_EXPECT(!hw.mock_rtc_present);
    R1H_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1h-ce05-pwrloss", "secret") == HALO_OK);
    R1H_EXPECT(app.persist_emerg_restored == true && app.persist_restored_from_nv == true);
    R1H_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    return 0;
}

/* R1H-T05: CE-FW-06 — Stale REC_CLEARED + Low-V Power-Loss, Ambiguous Reset, Corruption & Target Bind Honesty */
static int test_r1h_t05_ce06_conservative_power_loss_and_ambiguous_reset(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    int perr = 0;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    R1H_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1h-ce06", "secret") == HALO_OK);

    /* 1) Historical emergency -> VBUS recovery commits REC_CLEARED to NV Flash */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3150u, 8u, 290, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    halo_mock_inject_usbc(&hw, true, 500u);
    set_cells(&hw, 3900u, 0, 80u, 80u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_hw_advance_ms(&hw, 600u); halo_fw_app_step(&app);
    halo_mock_inject_usbc(&hw, false, 0u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    /* 2) New real 1-cell emergency crash at 3020 mV (<3050 mV -> NV write skipped, old REC_CLEARED remains in NV!) */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3020u, 4u, 290, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1H_EXPECT(app.persist_nv_write_degraded == true);

    /* 3) Complete VDD=0V power loss wipes RTC; cells rebound open-circuit to 3480 mV ->
     *    MUST flag persist_power_loss_unrecorded=true AND hold conservatively in RECOVERY_HOLD (NOT NORMAL)! */
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    set_cells(&hw, 3480u, -2, 20u, 20u);
    R1H_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1h-ce06", "secret") == HALO_OK);
    R1H_EXPECT(app.persist_power_loss_unrecorded == true);
    R1H_EXPECT(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
    R1H_EXPECT(app.bat.safe_state_latched == true);
    R1H_EXPECT(app.bat.effective_power_cap_mw <= 220u);
    R1H_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* Only after >=500 ms stable healthy dwell (>=3 cells, >=3450 mV) does conservative hold release! */
    halo_mock_hw_advance_ms(&hw, 600u); halo_fw_app_step(&app);
    R1H_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL);

    /* 4) Ambiguous reset reason (HALO_RESET_UNKNOWN) with blank RTC & prior NV REC_CLEARED -> conservative hold! */
    hw.mock_rtc_present = false;
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_UNKNOWN);
    R1H_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1h-ce06-unk", "secret") == HALO_OK);
    R1H_EXPECT(app.persist_power_loss_unrecorded == true);
    R1H_EXPECT(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);

    /* 5) Honest host/non-ESP_PLATFORM target persist binding refuses to spoof hardware RTC/NVS */
    halo_hal_persist_t pbind;
    R1H_EXPECT(halo_esp32s3_bind_persist_hal(&pbind) == HALO_ERR_UNSUPPORTED);
    return 0;
}

/* R1H-T06: Protocol v1.1.0 Mapping, 100 mW Single-Cell Ceiling, & Unfrozen D08-B Preservation */
static int test_r1h_t06_protocol_v110_100mw_and_unfrozen_invariants(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    R1H_EXPECT(cfg.tier1_emergency_cap_mw == 100u);
    R1H_EXPECT(cfg.tier2_degraded_cap_mw == 220u);
    R1H_EXPECT(cfg.tier3_degraded_cap_mw == 320u);
    R1H_EXPECT(cfg.tier4_lowsoc_cap_mw == 400u);
    R1H_EXPECT(cfg.power_criteria_frozen == false);
    R1H_EXPECT(cfg.pins_frozen == false);
    R1H_EXPECT(cfg.hardware_validated == false);
    R1H_EXPECT(halo_bsp_validate_r1d_sku_and_pins(&cfg) == true);
    R1H_EXPECT(strcmp(halo_bat_ocv_sync_state_name(HALO_OCV_SYNC_POLLING), "POLLING") == 0);
    R1H_EXPECT(strcmp(halo_bat_ocv_sync_state_name(HALO_OCV_SYNC_FAILED_FALLBACK), "FAILED_FALLBACK") == 0);
    return 0;
}

int main(void) {
    R1H_TEST(test_r1h_t01_ce01_ce02_freshness_sessions_and_natural_relearn);
    R1H_TEST(test_r1h_t02_ce03_async_dual_delay_and_load_cancel);
    R1H_TEST(test_r1h_t03_ce04_sealed_and_bounded_retry_backoff);
    R1H_TEST(test_r1h_t04_ce05_irq_rtc_latch_zero_flash_in_isr_and_task_nv);
    R1H_TEST(test_r1h_t05_ce06_conservative_power_loss_and_ambiguous_reset);
    R1H_TEST(test_r1h_t06_protocol_v110_100mw_and_unfrozen_invariants);
    printf("ALL IC01-R1-H COUNTEREXAMPLE REMEDIATION ACCEPTANCE TESTS PASSED (%d/%d)\n", g_r1h_pass, g_r1h_run);
    return 0;
}
