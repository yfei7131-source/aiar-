/*
 * ZYD HALO IC01-R1-Y-02 (Y1) Independent Read-Only Pre-Fault 155 mW Power Audit
 *
 * GOVERNANCE & EPISTEMIC BOUNDARY:
 * - Linked strictly against UNMODIFIED production firmware 0ca5e6a92f374685f47fc159b5b1de563b187904.
 * - Research-only audit & counterexample reproduction; ZERO production files modified.
 * - Does NOT repeat R1-W's 6 latency regimes; focuses exclusively on R1-Y pre-fault 155 mW 3V3
 *   observability, mode admission, SOC/topology blindness, polling lag, and OTA/NV hazards.
 * - Host logic tests NEVER substitute for physical EVT power or transient measurement (NOT_RUN).
 *
 * Counterexamples reproduced on unmodified 0ca5e6a9:
 * - Y1-CE-01: Hidden low-SOC base cells (RB=LB=3.20 V / 5%) masked by fresh detachables (RR=LR=3.90 V / 80%)
 *             -> 0ca5e6a9 leaves strict_tier4_cap_active=false and ADMITS M1_A0_WIFI4 (480 mW)!
 * - Y1-CE-02: No 155 mW 3V3 pre-fault mode exists in 0ca5e6a9 (low-SOC 4-cell cap is 400 mW; M0_A0_IDLE=220 mW!)
 * - Y1-CE-03: Charge-blind post-VBUS STALE SOC + SEALED BQ27427 (HALO_ERR_AUTH) at VSYS=3.48 V
 *             -> 0ca5e6a9 leaves strict_tier4_cap_active=false and admits Wi-Fi despite untrusted SOC!
 * - Y1-CE-04: 100 ms periodic polling lag vs 4 ms detach window -> 50 ms after cells sag to 3.18 V,
 *             0ca5e6a9 state machine has NOT yet observed the sag or reduced cap!
 * - Y1-CE-05: At low-SOC 4-cell (3.20 V, SOC=20%), unmodified 0ca5e6a9 ADMITS both OTA chunk write
 *             (halo_dfu_prepare/write_chunk) AND NV Flash write (vsys>=3050 mV) inside the 155 mW danger zone!
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/dfu_mgr.h"
#include "halo/core/fw_app.h"
#include "halo/core/power_mgr.h"
#include "halo/drivers/esp32s3_r1d_hal.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdio.h>
#include <string.h>

static int g_run = 0;
static int g_pass = 0;

#define Y1_EXPECT(cond) do { \
    if (!(cond)) { \
        fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        return 1; \
    } \
} while (0)

#define Y1_TEST(fn) do { \
    g_run++; \
    if ((fn)() == 0) { \
        g_pass++; \
        printf("[PASS] %s\n", #fn); \
    } else { \
        printf("[FAIL] %s\n", #fn); \
        return 1; \
    } \
} while (0)

static void setup_4cell_base(halo_mock_hw_t *hw,
                             uint16_t v_base_mv, uint8_t soc_base,
                             uint16_t v_det_mv, uint8_t soc_det) {
    halo_mock_hw_init(hw);
    hw->now_ms = 1000u;
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_BASE, true, v_base_mv, soc_base, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_BASE, true, v_base_mv, soc_base, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_DETACHABLE, true, v_det_mv, soc_det, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_DETACHABLE, true, v_det_mv, soc_det, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_usbc(hw, false, 0u);
    halo_mock_inject_wet_cutoff(hw, false, false);
    halo_mock_inject_accessory(hw, false, HALO_EXT_ACC_DAILY_MINI);
}

/* Y1-CE-01: Hidden low-SOC base cells (3.20 V) masked by fresh detachables (3.90 V) */
static int test_y1_ce01_hidden_low_soc_base_cells(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    cfg.enforce_pack142_400mw_always = false;

    halo_mock_hw_t hw;
    setup_4cell_base(&hw, 3200u, 5u, 3900u, 80u);

    halo_fw_app_t app;
    Y1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "HALO-Y1-01", "secret-r1y") == HALO_OK);

    int proto_err = 0;
    halo_status_t st = halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &proto_err);
    printf("  [Y1-CE-01] RB=LB=3200mV(5%%), RR=LR=3900mV(80%%) -> vsys=%umV agg_soc=%u%% strict_t4=%d cap=%umW wifi_req=%d(err=%d)\n",
           (unsigned)app.bat.vsys_mv,
           (unsigned)app.bat.aggregate_soc_pct,
           app.bat.strict_tier4_cap_active ? 1 : 0,
           (unsigned)app.bat.effective_power_cap_mw,
           (int)st,
           proto_err);

    /* Confirm counterexample: unmodified 0ca5e6a9 misses low-SOC base cells and admits 480 mW Wi-Fi! */
    Y1_EXPECT(app.bat.vsys_mv > cfg.sw_recovery_voltage_mv);
    Y1_EXPECT(app.bat.aggregate_soc_pct > 25u);
    Y1_EXPECT(app.bat.strict_tier4_cap_active == false);
    Y1_EXPECT(st == HALO_OK);
    Y1_EXPECT(app.pwr.current_mode == HALO_PMODE_M1_A0_WIFI4);
    printf("  [Y1-CE-01] REPRODUCED: 0ca5e6a9 admitted M1_A0_WIFI4 (480mW) while RB/LB were already at 3.20V!\n");
    return 0;
}

/* Y1-CE-02: Even when all 4 cells are 3.20 V (10% SOC), 0ca5e6a9 caps only at 400 mW and M0_IDLE=220 mW (>155 mW) */
static int test_y1_ce02_no_155mw_mode_in_0ca5e6a9(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    halo_mock_hw_t hw;
    setup_4cell_base(&hw, 3200u, 10u, 3200u, 10u);

    halo_fw_app_t app;
    Y1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "HALO-Y1-02", "secret-r1y") == HALO_OK);

    uint16_t m0_mw = halo_pwr_mode_mw(HALO_PMODE_M0_A0_IDLE);
    uint16_t m1_mw = halo_pwr_mode_mw(HALO_PMODE_M1_A0_WIFI4);
    printf("  [Y1-CE-02] 4c@3200mV(10%%) -> strict_t4=%d cap=%umW M0_A0_IDLE=%umW M1_A0_WIFI4=%umW\n",
           app.bat.strict_tier4_cap_active ? 1 : 0,
           (unsigned)app.bat.effective_power_cap_mw,
           (unsigned)m0_mw,
           (unsigned)m1_mw);

    Y1_EXPECT(app.bat.strict_tier4_cap_active == true);
    Y1_EXPECT(app.bat.effective_power_cap_mw == 400u);
    Y1_EXPECT(m0_mw == 220u);
    Y1_EXPECT(m0_mw > 155u);
    printf("  [Y1-CE-02] REPRODUCED: Lowest 0ca5e6a9 power mode is 220mW (>155mW) and low-SOC 4c cap is 400mW!\n");
    return 0;
}

/* Y1-CE-03: Charge-blind post-VBUS STALE SOC + SEALED BQ27427 (HALO_ERR_AUTH) at 3.72 V surface-charge rebound */
static int test_y1_ce03_post_vbus_stale_soc_and_sealed_gauge(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    cfg.enforce_pack142_400mw_always = false;

    halo_mock_hw_t hw;
    setup_4cell_base(&hw, 3720u, 50u, 3720u, 50u);
    hw.bq27427_emul_enabled = true;
    for (int b = 0; b < 2; ++b) {
        hw.bq27427_sealed[b] = true;
        hw.bq27427_ctrl_status[b] = HALO_BQ27427_CTRL_INITCOMP | HALO_BQ27427_CTRL_SS; /* INITCOMP=1, SEALED */
        hw.bq27427_volt_mv[b] = 3720u;
        hw.bq27427_curr_ma[b] = -2;
        hw.bq27427_soc_pct[b] = 50u; /* Stale pre-charge gauge value */
        hw.bq27427_flags[b] = HALO_BQ27427_FLAG_BAT_DET;
        hw.bq27427_temp_0p1k[b] = 3031u;
    }

    halo_fw_app_t app;
    Y1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "HALO-Y1-03", "secret-r1y") == HALO_OK);

    /* Attach VBUS then unplug -> charge-blind session leaves SOC STALE; SEALED gauge blocks SOFT_RESET */
    halo_mock_inject_usbc(&hw, true, 500u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);

    halo_mock_inject_usbc(&hw, false, 0u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);

    /* Advance 62 s in 1 s increments (respecting 5 s scheduler WDT) -> SEALED gauge fails resync with AUTH */
    for (int s = 0; s < 62; ++s) {
        halo_mock_hw_advance_ms(&hw, 1000u);
        halo_fw_app_step(&app);
    }

    int proto_err = 0;
    halo_status_t st = halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &proto_err);
    printf("  [Y1-CE-03] post-VBUS SEALED gauge -> soc_prov=%d (STALE=%d) pending=%d resync_err=%u sealed=%d vsys=%umV strict_t4=%d wifi_req=%d\n",
           (int)app.bat.soc_provenance,
           (int)HALO_SOC_PROV_STALE,
           app.bat.ocv_resync_pending ? 1 : 0,
           (unsigned)app.bat.ocv_resync_error_count,
           app.bat.bank_sync[0].sealed_detected ? 1 : 0,
           (unsigned)app.bat.vsys_mv,
           app.bat.strict_tier4_cap_active ? 1 : 0,
           (int)st);

    Y1_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);
    Y1_EXPECT(app.bat.ocv_resync_pending == true || app.bat.ocv_resync_error_count >= 1u);
    Y1_EXPECT(app.bat.strict_tier4_cap_active == false);
    Y1_EXPECT(st == HALO_OK);
    printf("  [Y1-CE-03] REPRODUCED: Post-VBUS STALE SOC (unverified after 62s) still admitted M1_A0_WIFI4 without fail-closed pre-limit!\n");
    return 0;
}

/* Y1-CE-04: 100 ms periodic polling lag vs 4 ms transient window */
static int test_y1_ce04_100ms_poll_lag_vs_4ms_window(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    cfg.enforce_pack142_400mw_always = false;

    halo_mock_hw_t hw;
    setup_4cell_base(&hw, 3750u, 70u, 3750u, 70u);

    halo_fw_app_t app;
    Y1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "HALO-Y1-04", "secret-r1y") == HALO_OK);
    Y1_EXPECT(app.bat.strict_tier4_cap_active == false);

    /* Sudden load-induced sag drops all 4 cells to 3180 mV; advance 50 ms (12.5x longer than 4 ms!) */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3180u, 10u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, true, 3180u, 10u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, true, 3180u, 10u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, true, 3180u, 10u, 300, HALO_HW_PROT_NONE);

    halo_mock_hw_advance_ms(&hw, 50u);
    halo_fw_app_step(&app);
    uint16_t vsys_at_50ms = app.bat.vsys_mv;
    bool strict_at_50ms = app.bat.strict_tier4_cap_active;

    /* Advance another 50 ms (total 100 ms -> periodic poll fires) */
    halo_mock_hw_advance_ms(&hw, 50u);
    halo_fw_app_step(&app);
    uint16_t vsys_at_100ms = app.bat.vsys_mv;
    bool strict_at_100ms = app.bat.strict_tier4_cap_active;

    printf("  [Y1-CE-04] cell sag to 3180mV -> @+50ms: vsys=%umV strict=%d (BLIND!) | @+100ms: vsys=%umV strict=%d\n",
           (unsigned)vsys_at_50ms, strict_at_50ms ? 1 : 0,
           (unsigned)vsys_at_100ms, strict_at_100ms ? 1 : 0);

    Y1_EXPECT(vsys_at_50ms == 3750u);
    Y1_EXPECT(strict_at_50ms == false);
    Y1_EXPECT(vsys_at_100ms == 3180u);
    Y1_EXPECT(strict_at_100ms == true);
    printf("  [Y1-CE-04] REPRODUCED: 100ms poll is 25x slower than 4ms Step-and-Hold -> reactive throttling is impossible!\n");
    return 0;
}

/* Y1-CE-05: Mid-session OTA chunk write & NV Flash write BOTH execute at low-SOC 4-cell (3.20 V) in 0ca5e6a9! */
static int test_y1_ce05_low_soc_4cell_ota_and_nv_flash_bypass(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    halo_mock_hw_t hw;
    setup_4cell_base(&hw, 3750u, 70u, 3750u, 70u);

    halo_fw_app_t app;
    Y1_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "HALO-Y1-05", "secret-r1y") == HALO_OK);

    /* Prepare OTA legitimately at 3.75 V (70% SOC), then cells sag to 3.20 V (10% SOC) */
    halo_dfu_mgr_t dfu;
    halo_dfu_init(&dfu, &cfg);
    int ota_err = 0;
    const char *dummy_sha = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef";
    halo_status_t st_ota = halo_dfu_prepare(&dfu, &cfg, &hw.hal, &app.bat, &app.pwr,
                                            1u, 1u, "0.9.9-test", "wifi_media",
                                            64u, dummy_sha, &ota_err);
    Y1_EXPECT(st_ota == HALO_OK);

    /* Now all 4 cells drop to 3.20 V (10% SOC) low-SOC pre-fault danger zone */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3200u, 10u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, true, 3200u, 10u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, true, 3200u, 10u, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, true, 3200u, 10u, 300, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    Y1_EXPECT(app.bat.vsys_mv == 3200u);

    /* Unmodified 0ca5e6a9 halo_dfu_write_chunk() does NOT re-check supply -> writes Flash chunk at 3.20 V! */
    uint8_t chunk[16];
    memset(chunk, 0xA5, sizeof(chunk));
    int chunk_err = 0;
    halo_status_t st_chunk = halo_dfu_write_chunk(&dfu, &hw.hal, dfu.session_id, 0u, 0u, chunk, sizeof(chunk), &chunk_err);

    /* Unmodified 0ca5e6a9 NV persistence gate (3050 mV) ALSO permits NV Flash write at 3.20 V! */
    uint32_t nv_before = hw.mock_nv_write_count;
    halo_status_t st_nv = halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_NONE);
    uint32_t nv_delta = hw.mock_nv_write_count - nv_before;

    printf("  [Y1-CE-05] OTA prepared@3750mV -> sag to 4c@3200mV(10%%) -> ota_chunk=%d(err=%d) nv_write_st=%d nv_delta=%u\n",
           (int)st_chunk, chunk_err, (int)st_nv, (unsigned)nv_delta);

    Y1_EXPECT(st_chunk == HALO_OK);
    Y1_EXPECT(nv_delta == 1u);
    printf("  [Y1-CE-05] REPRODUCED: Mid-session OTA Flash chunk & NV Flash write BOTH ran at 3.20V low-SOC!\n");
    return 0;
}

int main(void) {
    printf("=== ZYD HALO IC01-R1-Y-02 (Y1) READ-ONLY PRE-FAULT 155mW COUNTEREXAMPLE AUDIT ===\n");
    printf("Source: UNMODIFIED production firmware 0ca5e6a92f374685f47fc159b5b1de563b187904\n");
    printf("Epistemic Tag: HOST_LOGIC_COUNTEREXAMPLE_ONLY (physical EVT power/transient = NOT_RUN)\n\n");

    Y1_TEST(test_y1_ce01_hidden_low_soc_base_cells);
    Y1_TEST(test_y1_ce02_no_155mw_mode_in_0ca5e6a9);
    Y1_TEST(test_y1_ce03_post_vbus_stale_soc_and_sealed_gauge);
    Y1_TEST(test_y1_ce04_100ms_poll_lag_vs_4ms_window);
    Y1_TEST(test_y1_ce05_low_soc_4cell_ota_and_nv_flash_bypass);

    printf("\nSUMMARY: %d/%d COUNTEREXAMPLES REPRODUCED ON UNMODIFIED 0ca5e6a9 (PHYSICAL_EVT=NOT_RUN)\n",
           g_pass, g_run);
    return (g_pass == g_run) ? 0 : 1;
}
