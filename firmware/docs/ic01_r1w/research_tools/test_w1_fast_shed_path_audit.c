/*
 * ZYD HALO IC01-R1-W-02 (W1) Independent Read-Only Host Fast-Shed Path Audit
 *
 * GOVERNANCE & EPISTEMIC BOUNDARY:
 * - Linked strictly against UNMODIFIED production firmware 0ca5e6a92f374685f47fc159b5b1de563b187904.
 * - Research-only audit & host logic test; ZERO production files modified.
 * - Host timing/logic tests NEVER substitute for physical ESP32-S3FH4R2 ISR latency (t1-t0),
 *   FreeRTOS scheduling, RF PA cessation (t4), or 3V3 rail nadir (t_vmin), which remain NOT_RUN.
 *
 * Tests executed:
 * - W1-AUDIT-01: Driver fast-shed ordering (Wi-Fi -> Audio -> I2C0 U2.P4) & HW-first OPT lockout
 * - W1-AUDIT-02: Reproduce concrete code-audit finding W1-CODE-03 in unmodified 0ca5e6a9:
 *                halo_fw_app_on_hw_shed_n_irq() -> halo_pwr_enforce_rt_safety() invokes
 *                set_opt_rail_enable(false) [I2C0 TCA6408A] BEFORE wifi_stop_media_ap()!
 * - W1-AUDIT-03: Zero NV Flash writes inside ISR context + immediate <1 us RTC emergency latch
 * - W1-AUDIT-04: 4-cycle metallic Pogo bounce coalescing & 500 ms RECOVERY_HOLD anti-false-release
 * - W1-AUDIT-05: Cold-boot CE-FW-06 uncertain/brownout reset conservative RECOVERY_HOLD preservation
 * - W1-AUDIT-06: Honest non-ESP persistence boundary (HALO_ERR_UNSUPPORTED) & Octal-PSRAM SKU guard
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/fw_app.h"
#include "halo/core/power_mgr.h"
#include "halo/drivers/esp32s3_r1d_hal.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdio.h>
#include <string.h>

static int g_tests_run = 0;
static int g_tests_pass = 0;

#define W1_EXPECT(cond) do { \
    if (!(cond)) { \
        fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        return 1; \
    } \
} while (0)

#define W1_TEST(fn) do { \
    g_tests_run++; \
    if ((fn)() == 0) { \
        g_tests_pass++; \
        printf("[PASS] %s\n", #fn); \
    } else { \
        printf("[FAIL] %s\n", #fn); \
        return 1; \
    } \
} while (0)

typedef enum {
    EV_NONE = 0,
    EV_WIFI_STOP = 1,
    EV_AUDIO_STOP = 2,
    EV_OPT_DISABLE = 3,
    EV_I2C_U2_WRITE = 4
} shed_trace_ev_t;

typedef struct {
    halo_mock_hw_t *base;
    halo_status_t (*orig_wifi_stop)(void *ctx);
    halo_status_t (*orig_audio_stop)(void *ctx);
    halo_status_t (*orig_opt_en)(void *ctx, bool enable);
    halo_status_t (*orig_i2c_write)(void *ctx, uint8_t bus_id, uint8_t addr7,
                                    uint8_t reg, const uint8_t *data, size_t len);
    shed_trace_ev_t log[32];
    int count;
    int nv_calls_while_in_isr;
    int rtc_calls_while_in_isr;
    const halo_fw_app_t *watched_app;
    halo_status_t (*orig_nv_write)(void *ctx, uint8_t slot_idx, const halo_persist_emerg_record_t *rec);
    halo_status_t (*orig_rtc_write)(void *ctx, const halo_persist_emerg_record_t *rec);
    halo_status_t (*orig_rtc_read)(void *ctx, halo_persist_emerg_record_t *out);
    halo_status_t (*orig_nv_read)(void *ctx, uint8_t slot_idx, halo_persist_emerg_record_t *out);
    halo_reset_reason_t (*orig_reset_reason)(void *ctx);
} shed_tracer_t;

static void trace_push(shed_tracer_t *tr, shed_trace_ev_t ev) {
    if (tr && tr->count < 32) {
        tr->log[tr->count++] = ev;
    }
}

static halo_status_t traced_wifi_stop(void *ctx) {
    shed_tracer_t *tr = (shed_tracer_t *)ctx;
    trace_push(tr, EV_WIFI_STOP);
    return tr->orig_wifi_stop ? tr->orig_wifi_stop(tr->base) : HALO_OK;
}

static halo_status_t traced_audio_stop(void *ctx) {
    shed_tracer_t *tr = (shed_tracer_t *)ctx;
    trace_push(tr, EV_AUDIO_STOP);
    return tr->orig_audio_stop ? tr->orig_audio_stop(tr->base) : HALO_OK;
}

static halo_status_t traced_opt_en(void *ctx, bool enable) {
    shed_tracer_t *tr = (shed_tracer_t *)ctx;
    if (!enable) {
        trace_push(tr, EV_OPT_DISABLE);
    }
    return tr->orig_opt_en ? tr->orig_opt_en(tr->base, enable) : HALO_OK;
}

static halo_status_t traced_i2c_write(void *ctx, uint8_t bus_id, uint8_t addr7,
                                      uint8_t reg, const uint8_t *data, size_t len) {
    shed_tracer_t *tr = (shed_tracer_t *)ctx;
    if (bus_id == 0u && addr7 == 0x20u && reg == HALO_TCA6408A_REG_OUTPUT) {
        trace_push(tr, EV_I2C_U2_WRITE);
    }
    return tr->orig_i2c_write ? tr->orig_i2c_write(tr->base, bus_id, addr7, reg, data, len) : HALO_OK;
}

static halo_status_t traced_nv_write(void *ctx, uint8_t slot_idx, const halo_persist_emerg_record_t *rec) {
    shed_tracer_t *tr = (shed_tracer_t *)ctx;
    if (tr->watched_app && tr->watched_app->in_isr_context) {
        tr->nv_calls_while_in_isr++;
    }
    return tr->orig_nv_write ? tr->orig_nv_write(tr->base, slot_idx, rec) : HALO_OK;
}

static halo_status_t traced_rtc_write(void *ctx, const halo_persist_emerg_record_t *rec) {
    shed_tracer_t *tr = (shed_tracer_t *)ctx;
    if (tr->watched_app && tr->watched_app->in_isr_context) {
        tr->rtc_calls_while_in_isr++;
    }
    return tr->orig_rtc_write ? tr->orig_rtc_write(tr->base, rec) : HALO_OK;
}

static halo_status_t traced_rtc_read(void *ctx, halo_persist_emerg_record_t *out) {
    shed_tracer_t *tr = (shed_tracer_t *)ctx;
    return tr->orig_rtc_read ? tr->orig_rtc_read(tr->base, out) : HALO_ERR_NOT_READY;
}

static halo_status_t traced_nv_read(void *ctx, uint8_t slot_idx, halo_persist_emerg_record_t *out) {
    shed_tracer_t *tr = (shed_tracer_t *)ctx;
    return tr->orig_nv_read ? tr->orig_nv_read(tr->base, slot_idx, out) : HALO_ERR_NOT_READY;
}

static halo_reset_reason_t traced_reset_reason(void *ctx) {
    shed_tracer_t *tr = (shed_tracer_t *)ctx;
    return tr->orig_reset_reason ? tr->orig_reset_reason(tr->base) : HALO_RESET_NORMAL;
}

static const char *ev_name(shed_trace_ev_t ev) {
    switch (ev) {
        case EV_WIFI_STOP: return "WIFI_STOP";
        case EV_AUDIO_STOP: return "AUDIO_STOP";
        case EV_OPT_DISABLE: return "OPT_DISABLE";
        case EV_I2C_U2_WRITE: return "I2C0_U2_P4_WRITE";
        default: return "NONE";
    }
}

static void init_healthy_4cell_mock(halo_mock_hw_t *hw) {
    halo_mock_hw_init(hw);
    hw->now_ms = 1000u;
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_BASE, true, 3750u, 70u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_BASE, true, 3750u, 70u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_DETACHABLE, true, 3780u, 72u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_DETACHABLE, true, 3780u, 72u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_usbc(hw, false, 0u);
    halo_mock_inject_wet_cutoff(hw, false, false);
    halo_mock_inject_accessory(hw, true, HALO_EXT_ACC_DAILY_MINI);
}

/* W1-AUDIT-01: Driver fast-shed ordering & HW-first OPT lockout */
static int test_w1_audit_01_driver_fast_shed_order(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    halo_mock_hw_t hw;
    init_healthy_4cell_mock(&hw);

    shed_tracer_t tr;
    memset(&tr, 0, sizeof(tr));
    tr.base = &hw;
    tr.orig_wifi_stop = hw.hal.wireless.wifi_stop_media_ap;
    tr.orig_audio_stop = hw.hal.audio.stop_playback;
    tr.orig_opt_en = hw.hal.power_hw.set_opt_rail_enable;
    tr.orig_i2c_write = hw.hal.i2c.write_reg;

    halo_hal_t traced_hal = hw.hal;
    traced_hal.wireless.ctx = &tr;
    traced_hal.wireless.wifi_stop_media_ap = traced_wifi_stop;
    traced_hal.audio.ctx = &tr;
    traced_hal.audio.stop_playback = traced_audio_stop;
    traced_hal.power_hw.ctx = &tr;
    traced_hal.power_hw.set_opt_rail_enable = traced_opt_en;
    traced_hal.i2c.ctx = &tr;
    traced_hal.i2c.write_reg = traced_i2c_write;

    halo_esp32s3_r1d_driver_t drv;
    W1_EXPECT(halo_esp32s3_r1d_driver_init(&drv, &cfg, &traced_hal.i2c) == HALO_OK);
    tr.count = 0; /* Clear init I2C writes */

    W1_EXPECT(halo_esp32s3_r1d_execute_fast_shed(&drv, &traced_hal, true) == HALO_OK);
    printf("  [W1-AUDIT-01] driver execute_fast_shed order (%d events):", tr.count);
    for (int i = 0; i < tr.count; ++i) {
        printf(" %d=%s", i + 1, ev_name(tr.log[i]));
    }
    printf("\n");

    W1_EXPECT(tr.count == 4);
    W1_EXPECT(tr.log[0] == EV_WIFI_STOP);
    W1_EXPECT(tr.log[1] == EV_AUDIO_STOP);
    W1_EXPECT(tr.log[2] == EV_I2C_U2_WRITE);
    W1_EXPECT(tr.log[3] == EV_OPT_DISABLE);

    /* Hardware-Protection-First: NEVER allow OPT re-enable while HW_SHED_N latched */
    W1_EXPECT(halo_esp32s3_tca6408a_set_opt_en(&drv, true, true) == HALO_ERR_SAFETY_LOCKOUT);
    W1_EXPECT(halo_esp32s3_tca6408a_set_opt_en(&drv, true, false) == HALO_ERR_SAFETY_LOCKOUT);
    return 0;
}

/* W1-AUDIT-02: Reproduce W1-CODE-03 ordering inversion in unmodified 0ca5e6a9 power_mgr.c:54-62 */
static int test_w1_audit_02_reproduce_w1_code_03_order_inversion(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    halo_mock_hw_t hw;
    init_healthy_4cell_mock(&hw);

    shed_tracer_t tr;
    memset(&tr, 0, sizeof(tr));
    tr.base = &hw;
    tr.orig_wifi_stop = hw.hal.wireless.wifi_stop_media_ap;
    tr.orig_audio_stop = hw.hal.audio.stop_playback;
    tr.orig_opt_en = hw.hal.power_hw.set_opt_rail_enable;

    halo_hal_t traced_hal = hw.hal;
    traced_hal.wireless.ctx = &tr;
    traced_hal.wireless.wifi_stop_media_ap = traced_wifi_stop;
    traced_hal.audio.ctx = &tr;
    traced_hal.audio.stop_playback = traced_audio_stop;
    traced_hal.power_hw.ctx = &tr;
    traced_hal.power_hw.set_opt_rail_enable = traced_opt_en;

    halo_fw_app_t app;
    W1_EXPECT(halo_fw_app_init(&app, &cfg, &traced_hal, "HALO-W1-02", "secret-r1w") == HALO_OK);
    tr.count = 0;

    halo_fw_app_on_hw_shed_n_irq(&app, true);
    printf("  [W1-AUDIT-02] fw_app_on_hw_shed_n_irq -> power_mgr order (%d events):", tr.count);
    for (int i = 0; i < tr.count; ++i) {
        printf(" %d=%s", i + 1, ev_name(tr.log[i]));
    }
    printf("\n");

    /* Confirm factual code-audit finding W1-CODE-03 on unmodified 0ca5e6a9:
     * power_mgr.c:54-62 invokes set_opt_rail_enable(false) BEFORE wifi_stop_media_ap()! */
    W1_EXPECT(tr.count >= 3);
    W1_EXPECT(tr.log[0] == EV_OPT_DISABLE);
    W1_EXPECT(tr.log[1] == EV_WIFI_STOP);
    W1_EXPECT(tr.log[2] == EV_AUDIO_STOP);
    printf("  [W1-AUDIT-02] REPRODUCED_W1_CODE_03: OPT_DISABLE (I2C0) fired BEFORE WIFI_STOP in power_mgr.c:54-62!\n");
    return 0;
}

/* W1-AUDIT-03: Zero NV Flash write inside ISR + immediate RTC latch on emergency */
static int test_w1_audit_03_zero_nv_flash_in_isr_and_rtc_latch(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    halo_mock_hw_t hw;
    init_healthy_4cell_mock(&hw);

    shed_tracer_t tr;
    memset(&tr, 0, sizeof(tr));
    tr.base = &hw;
    tr.orig_nv_write = hw.hal.persist.write_nv_slot;
    tr.orig_rtc_write = hw.hal.persist.write_rtc;
    tr.orig_rtc_read = hw.hal.persist.read_rtc;
    tr.orig_nv_read = hw.hal.persist.read_nv_slot;
    tr.orig_reset_reason = hw.hal.persist.get_reset_reason;

    halo_hal_t traced_hal = hw.hal;
    traced_hal.persist.ctx = &tr;
    traced_hal.persist.write_nv_slot = traced_nv_write;
    traced_hal.persist.write_rtc = traced_rtc_write;
    traced_hal.persist.read_rtc = traced_rtc_read;
    traced_hal.persist.read_nv_slot = traced_nv_read;
    traced_hal.persist.get_reset_reason = traced_reset_reason;

    halo_fw_app_t app;
    tr.watched_app = &app;
    W1_EXPECT(halo_fw_app_init(&app, &cfg, &traced_hal, "HALO-W1-03", "secret-r1w") == HALO_OK);

    /* Remove LEFT_BASE and run one poll (3 healthy cells remain), then drop both detachables via RT IRQ -> 1-cell emergency */
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 300, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    W1_EXPECT(app.bat.active_healthy_cell_count == 3u);

    uint32_t nv_before = hw.mock_nv_write_count;
    uint32_t rtc_before = hw.mock_rtc_write_count;

    halo_fw_app_on_rt_safety_irq(&app, false, false, false);
    halo_fw_app_on_hw_shed_n_irq(&app, true);

    W1_EXPECT(tr.nv_calls_while_in_isr == 0);
    W1_EXPECT(tr.rtc_calls_while_in_isr >= 1);
    W1_EXPECT(hw.mock_nv_write_count == nv_before);
    W1_EXPECT(hw.mock_rtc_write_count > rtc_before);
    W1_EXPECT(app.persist_nv_flush_pending == true);
    W1_EXPECT(app.pwr.emergency_shutdown_initiated == true);
    W1_EXPECT(app.bat.effective_power_cap_mw == 100u);
    printf("  [W1-AUDIT-03] nv_calls_in_isr=%d rtc_calls_in_isr=%d rtc_writes=%u flush_pending=%d emerg_cap=%umW\n",
           tr.nv_calls_while_in_isr,
           tr.rtc_calls_while_in_isr,
           (unsigned)(hw.mock_rtc_write_count - rtc_before),
           app.persist_nv_flush_pending ? 1 : 0,
           (unsigned)app.bat.effective_power_cap_mw);
    return 0;
}

/* W1-AUDIT-04: 4-cycle Pogo bounce coalescing & 500 ms RECOVERY_HOLD anti-false-release */
static int test_w1_audit_04_pogo_bounce_and_recovery_hold(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    halo_mock_hw_t hw;
    init_healthy_4cell_mock(&hw);

    halo_fw_app_t app;
    W1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "HALO-W1-04", "secret-r1w") == HALO_OK);

    /* Simulate 4-cycle metallic Pogo bounce on HW_SHED_N over 2 ms (cf. 00 R1-V V1) */
    for (int cyc = 0; cyc < 4; ++cyc) {
        halo_fw_app_on_hw_shed_n_irq(&app, true);
        W1_EXPECT(app.bat.shed_state == HALO_SHED_STATE_HW_ACTIVE);
        W1_EXPECT(app.pwr.wifi_tx_throttled == true);
        W1_EXPECT(app.pwr.audio_muted_for_shed == true);
        halo_fw_app_on_hw_shed_n_irq(&app, false);
        W1_EXPECT(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
        if (cyc < 3) {
            halo_mock_hw_advance_ms(&hw, 1u);
        }
    }

    /* Premature Wi-Fi mode request during RECOVERY_HOLD MUST be blocked */
    int err = 0;
    W1_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &err) == HALO_ERR_SAFETY_LOCKOUT);
    W1_EXPECT(err == 1401);

    /* At +499 ms after last release -> still blocked */
    halo_mock_hw_advance_ms(&hw, 499u);
    W1_EXPECT(halo_bat_evaluate_safe_recovery(&app.bat, &cfg, hw.now_ms) == false);
    W1_EXPECT(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);

    /* At +500 ms with 4 healthy cells & 3750 mV -> allowed to recover */
    halo_mock_hw_advance_ms(&hw, 1u);
    W1_EXPECT(halo_bat_evaluate_safe_recovery(&app.bat, &cfg, hw.now_ms) == true);
    W1_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL);
    printf("  [W1-AUDIT-04] 4-cycle bounce coalesced (hw_shed_irqs=%u), 499ms=BLOCKED, 500ms=RECOVERED\n",
           (unsigned)app.bat.hw_shed_irq_count);
    return 0;
}

/* W1-AUDIT-05: Cold-boot CE-FW-06 uncertain/brownout reset preserves conservative RECOVERY_HOLD */
static int test_w1_audit_05_cold_boot_uncertain_reset_recovery_hold(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    halo_mock_hw_t hw;
    init_healthy_4cell_mock(&hw);

    /* Plant a valid historical REC_CLEARED in NV slot 0, lose RTC, simulate BROWNOUT reset */
    halo_persist_emerg_record_t old_clear;
    memset(&old_clear, 0, sizeof(old_clear));
    old_clear.magic = HALO_PERSIST_MAGIC;
    old_clear.version = HALO_PERSIST_VERSION;
    old_clear.seq = 7u;
    old_clear.flags = HALO_PERSIST_FLAG_REC_CLEARED;
    old_clear.crc32 = halo_persist_crc32(&old_clear);
    hw.mock_nv_present[0] = true;
    hw.mock_nv_slot[0] = old_clear;
    hw.mock_rtc_present = false;
    hw.mock_reset_reason = HALO_RESET_BROWNOUT;

    halo_fw_app_t app;
    W1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "HALO-W1-05", "secret-r1w") == HALO_OK);

    W1_EXPECT(app.persist_power_loss_unrecorded == true);
    W1_EXPECT(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
    W1_EXPECT(app.bat.safe_state_latched == true);
    W1_EXPECT(app.pwr.wifi_tx_throttled == true);
    printf("  [W1-AUDIT-05] BROWNOUT + lost RTC + stale REC_CLEARED -> RECOVERY_HOLD (unrecorded=%d, wifi_throttled=%d)\n",
           app.persist_power_loss_unrecorded ? 1 : 0,
           app.pwr.wifi_tx_throttled ? 1 : 0);
    return 0;
}

/* W1-AUDIT-06: Honest non-ESP persistence boundary & Octal-PSRAM SKU lock */
static int test_w1_audit_06_honest_boundary_and_sku_guard(void) {
    halo_hal_persist_t p;
    W1_EXPECT(halo_esp32s3_bind_persist_hal(&p) == HALO_ERR_UNSUPPORTED);

    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    W1_EXPECT(halo_bsp_validate_r1d_sku_and_pins(&cfg) == true);
    W1_EXPECT(cfg.hw_shed_n_gpio == 35);
    W1_EXPECT(cfg.u2_int_n_gpio == 34);

    /* Mutate local copy to simulate prohibited Octal-PSRAM config */
    cfg.octal_psram_prohibited = false;
    W1_EXPECT(halo_bsp_validate_r1d_sku_and_pins(&cfg) == false);
    printf("  [W1-AUDIT-06] non-ESP persist=HALO_ERR_UNSUPPORTED, GPIO35/34 Quad-PSRAM lock=VERIFIED\n");
    return 0;
}

int main(void) {
    printf("=== ZYD HALO IC01-R1-W-02 (W1) READ-ONLY HOST FAST-SHED AUDIT ===\n");
    printf("Source: UNMODIFIED production firmware 0ca5e6a92f374685f47fc159b5b1de563b187904\n");
    printf("Epistemic Tag: HOST_TIMING_MODEL (logic/ordering ONLY; physical silicon t0..t5 NOT_RUN)\n\n");

    W1_TEST(test_w1_audit_01_driver_fast_shed_order);
    W1_TEST(test_w1_audit_02_reproduce_w1_code_03_order_inversion);
    W1_TEST(test_w1_audit_03_zero_nv_flash_in_isr_and_rtc_latch);
    W1_TEST(test_w1_audit_04_pogo_bounce_and_recovery_hold);
    W1_TEST(test_w1_audit_05_cold_boot_uncertain_reset_recovery_hold);
    W1_TEST(test_w1_audit_06_honest_boundary_and_sku_guard);

    printf("\nSUMMARY: %d/%d PASS (HOST_LOGIC_AND_CODE_AUDIT_ONLY; PHYSICAL_EVT=NOT_RUN)\n",
           g_tests_pass, g_tests_run);
    return (g_tests_pass == g_tests_run) ? 0 : 1;
}
