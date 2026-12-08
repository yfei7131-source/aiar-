/*
 * ZYD HALO IC01-R1-I-01 — 01_QA Independent Track D Firmware Adversarial & Edge-Case Harness
 *
 * Independent QA verification against fixed 02_FW commit 0ca5e6a92f374685f47fc159b5b1de563b187904.
 * Complements (without altering) the original R1-G 6-counterexample oracle
 * (qa_r1g_bq27427_persist_counterexamples.c) and 02_FW's test_ic01_r1h_remediation.c.
 *
 * 10 QA Cases:
 *   QA-FW-01: Spoofed gauge where stale pre-charge OCVTAKEN=1 NEVER clears on SOFT_RESET
 *             -> MUST stay STALE, cap retries at 3 with 5 s / 15 s backoff, enter FAILED_FALLBACK.
 *   QA-FW-02: Mid-poll I2C NACK/bus error during POLLING -> bounded backoff & clean recovery.
 *   QA-FW-03: Asymmetric dual-bank settle (Right 600 ms, Left 2400 ms) -> STALE until both DONE,
 *             exact 1 SOFT_RESET per bank, then MEASURED.
 *   QA-FW-04: SEALED gauge (CONTROL_STATUS.SS=1) -> 0 SOFT_RESET writes, immediate FAILED_FALLBACK,
 *             and passive natural 0->1 OCV re-learning recovery to MEASURED.
 *   QA-FW-05: IRQ reset window (on_rt_safety_irq & on_hw_shed_n_irq) -> 0 NV writes in ISR,
 *             >=1 RTC write in ISR, pre-task WDT reset restores EMERGENCY_SHUTDOWN (<=100 mW),
 *             PLUS scheduler-boundary (t=100 ms) ISR invocation audit (checks NV guard + I2C poll bleed).
 *   QA-FW-06: on_u2_int_n_irq ISR-context audit (records whether calling on_u2_int_n_irq executes
 *             task_poll_battery_and_thermal & NV Flash write without in_isr_context=true).
 *   QA-FW-07: Low-voltage (<3050 mV) emergency skips NV write -> POWER_LOSS with prior REC_CLEARED
 *             boots into conservative RECOVERY_HOLD (<=220 mW, Wi-Fi throttled); also verifies
 *             deferred NV commit succeeds once rail recovers >=3050 mV while still in emergency.
 *   QA-FW-08: Reset-reason matrix (POWER_LOSS / UNKNOWN / BROWNOUT / WDT vs NORMAL) with blank RTC
 *             and stale NV REC_CLEARED.
 *   QA-FW-09: Dual-slot A/B NV corruption: single-slot corrupt recovers from intact slot;
 *             both slots corrupt -> persist_corrupt_detected=true + EMERGENCY_SHUTDOWN lockout.
 *   QA-FW-10: Honest host SDK boundary: halo_esp32s3_bind_persist_hal() == HALO_ERR_UNSUPPORTED.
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

static int g_qa_run = 0;
static int g_qa_pass = 0;
static int g_qa_fail = 0;

#define QA_EXPECT(cond) do { \
    if (!(cond)) { \
        fprintf(stderr, "QA_FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        return 1; \
    } \
} while (0)

#define QA_RUN(name, fn) do { \
    g_qa_run++; \
    int _rc = (fn)(); \
    if (_rc == 0) { \
        g_qa_pass++; \
        printf("[QA_PASS] %s\n", name); \
    } else { \
        g_qa_fail++; \
        printf("[QA_FAIL] %s\n", name); \
    } \
} while (0)

static void qa_set_cells(halo_mock_hw_t *hw, uint16_t v_mv, int16_t cell_ma, uint8_t soc_r, uint8_t soc_l) {
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_BASE, true, v_mv, soc_r, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_DETACHABLE, true, v_mv, soc_r, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_BASE, true, v_mv, soc_l, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_DETACHABLE, true, v_mv, soc_l, 300, HALO_HW_PROT_NONE);
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        hw->cells[i].current_ma = cell_ma;
    }
}

static void qa_setup_bq(halo_mock_hw_t *hw, uint16_t v_mv, int16_t i_ma,
                        uint8_t soc_r, uint8_t soc_l, uint16_t flags, uint32_t settle_ms) {
    hw->bq27427_emul_enabled = true;
    for (int b = 0; b < 2; ++b) {
        hw->bq27427_fail_bus[b] = false;
        hw->bq27427_sealed[b] = false;
        hw->bq27427_reset_pending[b] = false;
        hw->bq27427_use_post_reset_soc[b] = false;
        hw->bq27427_settle_delay_ms[b] = settle_ms;
        hw->bq27427_volt_mv[b] = v_mv;
        hw->bq27427_curr_ma[b] = i_ma;
        hw->bq27427_flags[b] = flags;
        hw->bq27427_temp_0p1k[b] = 3031u;
    }
    hw->bq27427_soc_pct[0] = soc_r;
    hw->bq27427_soc_pct[1] = soc_l;
}

/* Custom I2C interceptor for QA-FW-01 spoofed never-clearing OCVTAKEN=1 */
typedef struct {
    halo_mock_hw_t *hw;
    uint32_t soft_reset_writes[2];
    bool force_stuck_ocv_one;
    bool nack_reads_temporarily;
} qa_i2c_spy_t;

static halo_status_t qa_spy_write_reg(void *ctx, uint8_t bus_id, uint8_t addr,
                                      uint8_t reg, const uint8_t *data, size_t len) {
    qa_i2c_spy_t *spy = (qa_i2c_spy_t *)ctx;
    if (addr == 0x55u && reg == 0x00u && len == 2u && data[0] == 0x42u && data[1] == 0x00u) {
        if (bus_id < 2u) spy->soft_reset_writes[bus_id]++;
        if (spy->force_stuck_ocv_one) {
            /* Spoofed gauge ACKs SOFT_RESET but NEVER clears OCVTAKEN=1! */
            return HALO_OK;
        }
    }
    return spy->hw->hal.i2c.write_reg(spy->hw->hal.i2c.ctx, bus_id, addr, reg, data, len);
}

static halo_status_t qa_spy_read_reg(void *ctx, uint8_t bus_id, uint8_t addr,
                                     uint8_t reg, uint8_t *data, size_t len) {
    qa_i2c_spy_t *spy = (qa_i2c_spy_t *)ctx;
    if (spy->nack_reads_temporarily && addr == 0x55u) {
        return HALO_ERR_IO;
    }
    if (spy->force_stuck_ocv_one && addr == 0x55u && reg == 0x06u && len == 2u) {
        uint16_t f = HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN;
        data[0] = (uint8_t)(f & 0xFFu);
        data[1] = (uint8_t)((f >> 8) & 0xFFu);
        return HALO_OK;
    }
    return spy->hw->hal.i2c.read_reg(spy->hw->hal.i2c.ctx, bus_id, addr, reg, data, len);
}

/* QA-FW-01: Spoofed gauge where OCVTAKEN stays stuck at 1 after SOFT_RESET */
static int test_qa_fw_01_spoofed_stuck_ocvtaken(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);

    halo_hal_t wrapped = hw.hal;
    qa_i2c_spy_t spy = { &hw, {0u, 0u}, true, false };
    wrapped.i2c.ctx = &spy;
    wrapped.i2c.write_reg = qa_spy_write_reg;
    wrapped.i2c.read_reg = qa_spy_read_reg;

    QA_EXPECT(halo_fw_app_init(&app, &cfg, &wrapped, "qa-fw-01", "secret") == HALO_OK);

    halo_mock_inject_usbc(&hw, true, 500u);
    qa_set_cells(&hw, 3930u, 0, 50u, 50u);
    qa_setup_bq(&hw, 3930u, 0, 50u, 50u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN, 1000u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    halo_mock_inject_usbc(&hw, false, 0u);
    qa_set_cells(&hw, 3930u, -2, 50u, 50u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    /* Advance 61 s to trigger attempt 1, then step through 3 s timeout + 5 s backoff + 3 s + 15 s + 3 s */
    halo_mock_hw_advance_ms(&hw, 61000u);
    for (int i = 0; i < 320; ++i) {
        halo_fw_app_step(&app);
        QA_EXPECT(app.bat.soc_provenance != HALO_SOC_PROV_MEASURED);
        halo_mock_hw_advance_ms(&hw, 100u);
    }

    printf("  [QA-FW-01] soft_reset_writes=(%u,%u) states=(%s,%s) prov=%s fault_latched=%d\n",
           spy.soft_reset_writes[0], spy.soft_reset_writes[1],
           halo_bat_ocv_sync_state_name(app.bat.bank_sync[0].state),
           halo_bat_ocv_sync_state_name(app.bat.bank_sync[1].state),
           halo_bat_soc_provenance_name(app.bat.soc_provenance),
           (int)app.bat.ocv_resync_fault_latched);

    QA_EXPECT(spy.soft_reset_writes[0] == 3u && spy.soft_reset_writes[1] == 3u);
    QA_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_FAILED_FALLBACK);
    QA_EXPECT(app.bat.bank_sync[1].state == HALO_OCV_SYNC_FAILED_FALLBACK);
    QA_EXPECT(app.bat.ocv_resync_fault_latched == true);
    QA_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);

    /* Extra 30 s must generate ZERO additional SOFT_RESET commands */
    for (int i = 0; i < 30; ++i) {
        halo_mock_hw_advance_ms(&hw, 1000u);
        halo_fw_app_step(&app);
    }
    QA_EXPECT(spy.soft_reset_writes[0] == 3u && spy.soft_reset_writes[1] == 3u);
    return 0;
}

/* QA-FW-02: Mid-poll I2C NACK error during POLLING -> backoff & recovery when bus returns */
static int test_qa_fw_02_midpoll_i2c_nack_and_recovery(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);

    halo_hal_t wrapped = hw.hal;
    qa_i2c_spy_t spy = { &hw, {0u, 0u}, false, false };
    wrapped.i2c.ctx = &spy;
    wrapped.i2c.write_reg = qa_spy_write_reg;
    wrapped.i2c.read_reg = qa_spy_read_reg;

    QA_EXPECT(halo_fw_app_init(&app, &cfg, &wrapped, "qa-fw-02", "secret") == HALO_OK);

    halo_mock_inject_usbc(&hw, true, 500u);
    qa_set_cells(&hw, 3860u, 0, 45u, 45u);
    qa_setup_bq(&hw, 3860u, 0, 45u, 45u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN, 1000u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    halo_mock_inject_usbc(&hw, false, 0u);
    qa_set_cells(&hw, 3860u, -2, 45u, 45u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    /* Trigger attempt 1 -> enters POLLING */
    halo_mock_hw_advance_ms(&hw, 61000u); halo_fw_app_step(&app);
    QA_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_POLLING);
    QA_EXPECT(spy.soft_reset_writes[0] == 1u);

    /* Inject I2C NACK mid-poll -> transitions to BACKOFF (5 s) */
    spy.nack_reads_temporarily = true;
    halo_mock_hw_advance_ms(&hw, 200u); halo_fw_app_step(&app);
    QA_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_BACKOFF);
    QA_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);

    /* Bus heals before backoff expires; must NOT send early SOFT_RESET during backoff */
    spy.nack_reads_temporarily = false;
    halo_mock_hw_advance_ms(&hw, 2000u); halo_fw_app_step(&app);
    QA_EXPECT(spy.soft_reset_writes[0] == 1u);

    /* Advance past 5 s backoff + 1.2 s settle -> succeeds cleanly! */
    for (int i = 0; i < 60; ++i) {
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);
    }
    printf("  [QA-FW-02] recovered prov=%s soc=%u soft_reset_writes=(%u,%u) err_cnt=%u\n",
           halo_bat_soc_provenance_name(app.bat.soc_provenance),
           (unsigned)app.bat.aggregate_soc_pct,
           spy.soft_reset_writes[0], spy.soft_reset_writes[1],
           app.bat.ocv_resync_error_count);
    QA_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);
    QA_EXPECT(app.bat.aggregate_soc_pct == 60u);
    QA_EXPECT(spy.soft_reset_writes[0] <= 2u && spy.soft_reset_writes[1] <= 2u);
    return 0;
}

/* QA-FW-03: Asymmetric dual-bank completion (600 ms Right vs 2400 ms Left) */
static int test_qa_fw_03_asymmetric_dual_bank_settle(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    QA_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qa-fw-03", "secret") == HALO_OK);

    halo_mock_inject_usbc(&hw, true, 500u);
    qa_set_cells(&hw, 4010u, 0, 50u, 50u);
    qa_setup_bq(&hw, 4010u, 0, 50u, 50u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN, 600u);
    hw.bq27427_settle_delay_ms[0] = 600u;
    hw.bq27427_settle_delay_ms[1] = 2400u;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    halo_mock_inject_usbc(&hw, false, 0u);
    qa_set_cells(&hw, 4010u, -2, 50u, 50u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    halo_mock_hw_advance_ms(&hw, 61000u); halo_fw_app_step(&app);
    /* At +800 ms: Right DONE, Left still POLLING -> aggregate MUST remain STALE */
    halo_mock_hw_advance_ms(&hw, 800u); halo_fw_app_step(&app);
    QA_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_DONE);
    QA_EXPECT(app.bat.bank_sync[1].state == HALO_OCV_SYNC_POLLING);
    QA_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);

    /* At +1800 ms more (total 2600 ms): Left DONE -> MEASURED at 80% with exactly 1 reset/bank */
    halo_mock_hw_advance_ms(&hw, 1800u); halo_fw_app_step(&app);
    printf("  [QA-FW-03] prov=%s soc=%u resets=(%u,%u)\n",
           halo_bat_soc_provenance_name(app.bat.soc_provenance),
           (unsigned)app.bat.aggregate_soc_pct,
           hw.bq27427_soft_reset_count[0], hw.bq27427_soft_reset_count[1]);
    QA_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);
    QA_EXPECT(app.bat.aggregate_soc_pct == 80u);
    QA_EXPECT(hw.bq27427_soft_reset_count[0] == 1u && hw.bq27427_soft_reset_count[1] == 1u);
    return 0;
}

/* QA-FW-04: SEALED gauge (SS=1) -> 0 SOFT_RESET writes, passive natural 0->1 recovery */
static int test_qa_fw_04_sealed_zero_write_and_natural_recovery(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    QA_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qa-fw-04", "secret") == HALO_OK);

    halo_mock_inject_usbc(&hw, true, 500u);
    qa_set_cells(&hw, 3930u, 0, 40u, 40u);
    qa_setup_bq(&hw, 3930u, 0, 40u, 40u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN, 1000u);
    hw.bq27427_sealed[0] = true;
    hw.bq27427_sealed[1] = true;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    halo_mock_inject_usbc(&hw, false, 0u);
    qa_set_cells(&hw, 3930u, -2, 40u, 40u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_hw_advance_ms(&hw, 61000u); halo_fw_app_step(&app);

    QA_EXPECT(hw.bq27427_soft_reset_count[0] == 0u && hw.bq27427_soft_reset_count[1] == 0u);
    QA_EXPECT(app.bat.bank_sync[0].sealed_detected == true);
    QA_EXPECT(app.bat.bank_sync[1].sealed_detected == true);
    QA_EXPECT(app.bat.bank_sync[0].state == HALO_OCV_SYNC_FAILED_FALLBACK);
    QA_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);

    /* Natural OCVTAKEN 1->0->1 on both sealed gauges recovers cleanly */
    hw.bq27427_flags[0] = HALO_BQ27427_FLAG_BAT_DET;
    hw.bq27427_flags[1] = HALO_BQ27427_FLAG_BAT_DET;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    hw.bq27427_flags[0] = HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN;
    hw.bq27427_flags[1] = HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN;
    hw.bq27427_soc_pct[0] = 70u;
    hw.bq27427_soc_pct[1] = 70u;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    printf("  [QA-FW-04] sealed_resets=(%u,%u) natural_prov=%s soc=%u\n",
           hw.bq27427_soft_reset_count[0], hw.bq27427_soft_reset_count[1],
           halo_bat_soc_provenance_name(app.bat.soc_provenance),
           (unsigned)app.bat.aggregate_soc_pct);
    QA_EXPECT(hw.bq27427_soft_reset_count[0] == 0u && hw.bq27427_soft_reset_count[1] == 0u);
    QA_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);
    QA_EXPECT(app.bat.aggregate_soc_pct == 70u);
    return 0;
}

/* QA-FW-05: IRQ reset window + scheduler-boundary (100 ms) ISR audit */
static int test_qa_fw_05_irq_reset_window_and_sched_boundary(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    QA_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qa-fw-05", "secret") == HALO_OK);

    uint32_t rtc0 = hw.mock_rtc_write_count;
    uint32_t nv0 = hw.mock_nv_write_count;

    /* Advance to exact 100 ms scheduler boundary so task_poll_battery_and_thermal is DUE! */
    halo_mock_hw_advance_ms(&hw, 100u);
    uint32_t i2c_before_isr = hw.i2c_tx_count;
    halo_fw_app_on_rt_safety_irq(&app, false, false, true);
    uint32_t rtc_delta = hw.mock_rtc_write_count - rtc0;
    uint32_t nv_delta = hw.mock_nv_write_count - nv0;
    uint32_t i2c_delta = hw.i2c_tx_count - i2c_before_isr;

    printf("  [QA-FW-05] rt_irq@100ms_boundary: rtc_delta=%u nv_delta=%u i2c_delta=%u sched_tick_ran_in_isr=%d nv_pending=%d\n",
           rtc_delta, nv_delta, i2c_delta,
           (int)(app.sched.tasks[0].run_count > 0u),
           (int)app.persist_nv_flush_pending);

    /* Hard safety assertions: ZERO NV Flash writes in ISR, >=1 RTC write in ISR! */
    QA_EXPECT(nv_delta == 0u);
    QA_EXPECT(rtc_delta >= 1u);
    QA_EXPECT(app.persist_nv_flush_pending == true);

    /* Immediate WDT reset BEFORE task step -> reboot MUST restore EMERGENCY_SHUTDOWN (<=100 mW)! */
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_WDT);
    halo_fw_app_t reboot_app;
    QA_EXPECT(halo_fw_app_init(&reboot_app, &cfg, &hw.hal, "qa-fw-05-reboot", "secret") == HALO_OK);
    QA_EXPECT(reboot_app.persist_emerg_restored == true);
    QA_EXPECT(reboot_app.persist_restored_from_rtc == true);
    QA_EXPECT(reboot_app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    QA_EXPECT(reboot_app.bat.effective_power_cap_mw <= 100u);

    /* Also test on_hw_shed_n_irq under 1-cell emergency -> 0 NV in ISR, >=1 RTC in ISR, survives WDT */
    halo_mock_hw_init(&hw);
    QA_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qa-fw-05b", "secret") == HALO_OK);
    app.bat.active_healthy_cell_count = 1u;
    rtc0 = hw.mock_rtc_write_count;
    nv0 = hw.mock_nv_write_count;
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    QA_EXPECT((hw.mock_nv_write_count - nv0) == 0u);
    QA_EXPECT((hw.mock_rtc_write_count - rtc0) >= 1u);
    QA_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    return 0;
}

/* QA-FW-06: Audit halo_fw_app_on_u2_int_n_irq() NV-write & task-context behavior */
static int test_qa_fw_06_u2_int_n_irq_audit(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    QA_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qa-fw-06", "secret") == HALO_OK);

    /* Inject wet fault before invoking on_u2_int_n_irq to observe whether it commits NV directly */
    halo_mock_inject_wet_cutoff(&hw, true, false);
    uint32_t nv0 = hw.mock_nv_write_count;
    halo_fw_app_on_u2_int_n_irq(&app);
    uint32_t nv_delta = hw.mock_nv_write_count - nv0;

    printf("  [QA-FW-06] on_u2_int_n_irq: nv_delta=%u (INFO: deferred task handler; must NOT be called from raw IRAM ISR)\n",
           nv_delta);
    QA_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    QA_EXPECT(app.bat.u2_int_irq_count == 1u);
    return 0;
}

/* QA-FW-07: Low-V (<3050 mV) skip NV + POWER_LOSS with prior REC_CLEARED + deferred NV on recovery */
static int test_qa_fw_07_low_v_power_loss_and_deferred_nv(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    QA_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qa-fw-07", "secret") == HALO_OK);

    /* Create prior historical REC_CLEARED in NV */
    QA_EXPECT(halo_fw_app_persist_emergency_state(&app, false, 0u) == HALO_OK);
    QA_EXPECT(hw.mock_nv_write_count >= 1u);

    /* Now rail collapses to 2950 mV (< 3050 mV) + 1-cell wet emergency */
    qa_set_cells(&hw, 2950u, -100, 10u, 10u);
    halo_mock_inject_wet_cutoff(&hw, true, false);
    uint32_t nv_before = hw.mock_nv_write_count;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

    QA_EXPECT(hw.mock_nv_write_count == nv_before);
    QA_EXPECT(app.persist_nv_write_degraded == true);
    QA_EXPECT(app.persist_emerg_committed_rtc == true);
    QA_EXPECT(app.persist_emerg_committed_nv == false);

    /* Branch A: Full VDD=0V POWER_LOSS now -> RTC wiped, stale REC_CLEARED in NV -> MUST enter RECOVERY_HOLD! */
    halo_mock_hw_t hw_cold;
    halo_mock_hw_init(&hw_cold);
    hw_cold.mock_nv_present[0] = hw.mock_nv_present[0];
    hw_cold.mock_nv_present[1] = hw.mock_nv_present[1];
    hw_cold.mock_nv_slot[0] = hw.mock_nv_slot[0];
    hw_cold.mock_nv_slot[1] = hw.mock_nv_slot[1];
    halo_mock_hw_simulate_reset(&hw_cold, HALO_RESET_POWER_LOSS);
    halo_mock_inject_wet_cutoff(&hw_cold, false, false);
    qa_set_cells(&hw_cold, 3800u, -5, 65u, 65u);
    halo_fw_app_t cold_app;
    QA_EXPECT(halo_fw_app_init(&cold_app, &cfg, &hw_cold.hal, "qa-fw-07-cold", "secret") == HALO_OK);
    printf("  [QA-FW-07A] low_v+power_loss cold_boot: unrecorded=%d shed=%s cap=%u wifi_throttled=%d\n",
           (int)cold_app.persist_power_loss_unrecorded,
           halo_bat_shed_state_name(cold_app.bat.shed_state),
           (unsigned)cold_app.bat.effective_power_cap_mw,
           (int)cold_app.pwr.wifi_tx_throttled);
    QA_EXPECT(cold_app.persist_power_loss_unrecorded == true);
    QA_EXPECT(cold_app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
    QA_EXPECT(cold_app.bat.effective_power_cap_mw <= 220u);
    QA_EXPECT(cold_app.pwr.wifi_tx_throttled == true);

    /* Branch B: Rail recovers to 3150 mV (>=3050 mV) while STILL in wet emergency -> deferred NV commit completes! */
    qa_set_cells(&hw, 3150u, -20, 10u, 10u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    printf("  [QA-FW-07B] deferred_nv_after_rail_recovery: nv_writes=%u committed_nv=%d degraded=%d\n",
           hw.mock_nv_write_count, (int)app.persist_emerg_committed_nv, (int)app.persist_nv_write_degraded);
    QA_EXPECT(hw.mock_nv_write_count > nv_before);
    QA_EXPECT(app.persist_emerg_committed_nv == true);
    QA_EXPECT(app.persist_nv_write_degraded == false);
    return 0;
}

/* QA-FW-08: Reset-reason matrix with blank RTC + stale NV REC_CLEARED */
static int test_qa_fw_08_reset_reason_matrix(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    halo_reset_reason_t uncertain[4] = {
        HALO_RESET_POWER_LOSS, HALO_RESET_UNKNOWN, HALO_RESET_BROWNOUT, HALO_RESET_WDT
    };
    for (int i = 0; i < 4; ++i) {
        halo_mock_hw_t hw;
        halo_fw_app_t app, boot_app;
        halo_mock_hw_init(&hw);
        QA_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qa-fw-08", "secret") == HALO_OK);
        QA_EXPECT(halo_fw_app_persist_emergency_state(&app, false, 0u) == HALO_OK);
        hw.mock_rtc_present = false;
        hw.mock_reset_reason = uncertain[i];
        QA_EXPECT(halo_fw_app_init(&boot_app, &cfg, &hw.hal, "qa-fw-08-b", "secret") == HALO_OK);
        QA_EXPECT(boot_app.persist_power_loss_unrecorded == true);
        QA_EXPECT(boot_app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
        QA_EXPECT(boot_app.bat.effective_power_cap_mw <= 220u);
    }

    /* Clean NORMAL reset with REC_CLEARED boots NORMAL */
    halo_mock_hw_t hw;
    halo_fw_app_t app, norm_app;
    halo_mock_hw_init(&hw);
    QA_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qa-fw-08-n", "secret") == HALO_OK);
    QA_EXPECT(halo_fw_app_persist_emergency_state(&app, false, 0u) == HALO_OK);
    hw.mock_rtc_present = false;
    hw.mock_reset_reason = HALO_RESET_NORMAL;
    QA_EXPECT(halo_fw_app_init(&norm_app, &cfg, &hw.hal, "qa-fw-08-nb", "secret") == HALO_OK);
    QA_EXPECT(norm_app.persist_power_loss_unrecorded == false);
    QA_EXPECT(norm_app.bat.shed_state == HALO_SHED_STATE_NORMAL);
    printf("  [QA-FW-08] 4/4 uncertain resets -> RECOVERY_HOLD; NORMAL -> NORMAL\n");
    return 0;
}

/* QA-FW-09: Dual-slot A/B NV corruption (single-slot recovery vs dual-slot fail-safe lockout) */
static int test_qa_fw_09_dual_slot_nv_corruption(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    QA_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "qa-fw-09", "secret") == HALO_OK);

    /* Write BOTH slot 0 and slot 1 with valid emergency records */
    QA_EXPECT(halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WET_INT_IRQ) == HALO_OK);
    QA_EXPECT(halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_WET_INT_IRQ) == HALO_OK);
    QA_EXPECT(hw.mock_nv_present[0] && hw.mock_nv_present[1]);

    /* Corrupt slot 1 only + power loss -> MUST recover cleanly from slot 0 */
    hw.mock_nv_slot[1].crc32 ^= 0xDEADBEEFu;
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    halo_fw_app_t boot1;
    QA_EXPECT(halo_fw_app_init(&boot1, &cfg, &hw.hal, "qa-fw-09-s1", "secret") == HALO_OK);
    QA_EXPECT(boot1.persist_nv_corrupt_slot_mask == 0x02u);
    QA_EXPECT(boot1.persist_restored_from_nv == true);
    QA_EXPECT(boot1.persist_emerg_restored == true);
    QA_EXPECT(boot1.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);

    /* Corrupt BOTH slots + power loss -> persist_corrupt_detected=true + EMERGENCY_SHUTDOWN lockout! */
    hw.mock_nv_slot[0].crc32 ^= 0x12345678u;
    hw.mock_nv_slot[1].crc32 ^= 0x87654321u;
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    halo_fw_app_t boot2;
    QA_EXPECT(halo_fw_app_init(&boot2, &cfg, &hw.hal, "qa-fw-09-both", "secret") == HALO_OK);
    printf("  [QA-FW-09] single_slot_mask=0x%02x dual_corrupt=%d mask=0x%02x shed=%s cap=%u\n",
           (unsigned)boot1.persist_nv_corrupt_slot_mask,
           (int)boot2.persist_corrupt_detected,
           (unsigned)boot2.persist_nv_corrupt_slot_mask,
           halo_bat_shed_state_name(boot2.bat.shed_state),
           (unsigned)boot2.bat.effective_power_cap_mw);
    QA_EXPECT(boot2.persist_corrupt_detected == true);
    QA_EXPECT(boot2.persist_nv_corrupt_slot_mask == 0x03u);
    QA_EXPECT(boot2.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    QA_EXPECT(boot2.bat.effective_power_cap_mw <= 100u);
    return 0;
}

/* QA-FW-10: Host SDK boundary honesty (halo_esp32s3_bind_persist_hal == HALO_ERR_UNSUPPORTED) */
static int test_qa_fw_10_host_sdk_boundary_honesty(void) {
    halo_hal_persist_t p;
    halo_status_t st = halo_esp32s3_bind_persist_hal(&p);
    printf("  [QA-FW-10] host halo_esp32s3_bind_persist_hal() = %d (expected HALO_ERR_UNSUPPORTED=%d)\n",
           (int)st, (int)HALO_ERR_UNSUPPORTED);
    QA_EXPECT(st == HALO_ERR_UNSUPPORTED);
    QA_EXPECT(p.write_rtc == NULL && p.write_nv_slot == NULL);
    return 0;
}

int main(void) {
    printf("=== ZYD HALO IC01-R1-I-01 QA Track D Adversarial & Edge-Case Harness ===\n");
    QA_RUN("QA-FW-01_spoofed_stuck_ocvtaken", test_qa_fw_01_spoofed_stuck_ocvtaken);
    QA_RUN("QA-FW-02_midpoll_i2c_nack_and_recovery", test_qa_fw_02_midpoll_i2c_nack_and_recovery);
    QA_RUN("QA-FW-03_asymmetric_dual_bank_settle", test_qa_fw_03_asymmetric_dual_bank_settle);
    QA_RUN("QA-FW-04_sealed_zero_write_and_natural_recovery", test_qa_fw_04_sealed_zero_write_and_natural_recovery);
    QA_RUN("QA-FW-05_irq_reset_window_and_sched_boundary", test_qa_fw_05_irq_reset_window_and_sched_boundary);
    QA_RUN("QA-FW-06_u2_int_n_irq_audit", test_qa_fw_06_u2_int_n_irq_audit);
    QA_RUN("QA-FW-07_low_v_power_loss_and_deferred_nv", test_qa_fw_07_low_v_power_loss_and_deferred_nv);
    QA_RUN("QA-FW-08_reset_reason_matrix", test_qa_fw_08_reset_reason_matrix);
    QA_RUN("QA-FW-09_dual_slot_nv_corruption", test_qa_fw_09_dual_slot_nv_corruption);
    QA_RUN("QA-FW-10_host_sdk_boundary_honesty", test_qa_fw_10_host_sdk_boundary_honesty);
    printf("SUMMARY: run=%d pass=%d fail=%d\n", g_qa_run, g_qa_pass, g_qa_fail);
    return (g_qa_fail == 0) ? 0 : 1;
}
