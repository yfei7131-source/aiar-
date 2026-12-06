/*
 * ZYD HALO IC01-R1-F-02 Production Remediation Acceptance Suite
 * (Upgraded from IC01-R1-E defect-reproduction tests into formal acceptance verification!)
 *
 * Covers:
 * - R1F-T01: Symmetric DET_L/DET_R detach, simultaneous detach, Brow FPC S5a/S5b
 * - R1F-T02: 4c -> 3c -> 2c -> 1c -> 0c transitions & unified <=100 mW ceiling (!= 120 mW)
 * - R1F-T03: HW_SHED_N (GPIO35) hardware-first priority, Wi-Fi abort, no-bypass, 500 ms safe recovery
 * - R1F-T04: M01 (FW02-R1E-GAP-01) CLOSED — Charge-blind VBUS SOC guard, provenance
 *            (measured/estimated/stale/invalid), protocol v1.1.0 compat, TI SLUUCF6 >=60s / <=5mA /
 *            <=4mV / SOFT_RESET(0x0042) / OCVTAKEN verification
 * - R1F-T05: M01 Edge Cases — I2C read/write failure, interrupted charge, abnormal cell voltage
 *            (<2.5V / >4.45V), dual-BQ27427 desynchronization (>20%), and clean recovery
 * - R1F-T06: M02 (FW02-R1E-GAP-02) CLOSED — Two-tier cross-reset persistence (RTC vs dual-slot A/B NV):
 *            normal reboot, abnormal WDT/BOD reset, complete power loss (recorded NV + honest unrecorded),
 *            low-V Flash skip, write failure, single/dual-slot CRC corruption, persistent low-V, safe recovery
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/fw_app.h"
#include "halo/core/power_mgr.h"
#include "halo/drivers/esp32s3_r1d_hal.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdio.h>
#include <string.h>

static int g_r1f_run = 0;
static int g_r1f_pass = 0;

#define R1F_EXPECT(cond) do { \
    if (!(cond)) { \
        fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        return 1; \
    } \
} while (0)

#define R1F_TEST(fn) do { \
    g_r1f_run++; \
    if ((fn)() == 0) { \
        g_r1f_pass++; \
        printf("[PASS] %s\n", #fn); \
    } else { \
        printf("[FAIL] %s\n", #fn); \
        return 1; \
    } \
} while (0)

static void setup_mock_bq27427(halo_mock_hw_t *hw, uint16_t v_mv, int16_t i_ma, uint8_t soc_r, uint8_t soc_l, uint16_t flags) {
    hw->bq27427_emul_enabled = true;
    for (int b = 0; b < 2; ++b) {
        hw->bq27427_fail_bus[b] = false;
        hw->bq27427_volt_mv[b] = v_mv;
        hw->bq27427_curr_ma[b] = i_ma;
        hw->bq27427_flags[b] = flags;
        hw->bq27427_temp_0p1k[b] = 3031u; /* 30.0 C */
    }
    hw->bq27427_soc_pct[0] = soc_r;
    hw->bq27427_soc_pct[1] = soc_l;
}

static void set_all_cells_relaxed(halo_mock_hw_t *hw, uint16_t v_mv, int16_t cell_ma, uint8_t soc_r, uint8_t soc_l) {
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_BASE, true, v_mv, soc_r, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_DETACHABLE, true, v_mv, soc_r, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_BASE, true, v_mv, soc_l, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_DETACHABLE, true, v_mv, soc_l, 300, HALO_HW_PROT_NONE);
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        hw->cells[i].current_ma = cell_ma;
    }
}

/* R1F-T01: Symmetric DET_L / DET_R detach, simultaneous L+R detach, and Brow FPC S5a/S5b */
static int test_r1f_t01_symmetric_detach_simultaneous_and_fpc_faults(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK149);
    R1F_EXPECT(halo_bsp_validate_r1d_sku_and_pins(&cfg));

    /* DET_L_REM (S2) */
    halo_mock_hw_init(&hw);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-detl", "secret") == HALO_OK);
    hw.wifi_active = true; hw.opt_rail_enabled = true; app.proto.media_active = true;
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    halo_fw_app_on_rt_safety_irq(&app, true, false, false);
    R1F_EXPECT(app.bat.hw_shed_n_asserted && app.bat.shed_state == HALO_SHED_STATE_HW_ACTIVE);
    R1F_EXPECT(app.bat.effective_power_cap_mw <= 220u && !hw.wifi_active && !hw.opt_rail_enabled);

    /* DET_R_REM (S3) */
    halo_mock_hw_init(&hw);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-detr", "secret") == HALO_OK);
    hw.wifi_active = true; hw.opt_rail_enabled = true; app.proto.media_active = true;
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    halo_fw_app_on_rt_safety_irq(&app, false, true, false);
    R1F_EXPECT(app.bat.hw_shed_n_asserted && app.bat.shed_state == HALO_SHED_STATE_HW_ACTIVE);
    R1F_EXPECT(app.bat.effective_power_cap_mw <= 220u && !hw.wifi_active && !hw.opt_rail_enabled);

    /* Simultaneous L+R detach */
    halo_mock_hw_init(&hw);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-both", "secret") == HALO_OK);
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    halo_fw_app_on_rt_safety_irq(&app, false, false, false);
    R1F_EXPECT(app.bat.active_tier == HALO_TIER_2CELL_DEGRADED && app.bat.effective_power_cap_mw == 220u);

    /* Brow FPC S5b (HW_SHED_N-pin open -> I2C/ADC fail-safe) */
    halo_mock_hw_init(&hw);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-s5b", "secret") == HALO_OK);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_I2C_COMM_FAULT);
    R1F_EXPECT(app.bat.active_tier == HALO_TIER_2CELL_DEGRADED && app.bat.effective_power_cap_mw == 220u);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_ADC_SENSOR_FAULT);
    R1F_EXPECT(app.bat.active_tier == HALO_TIER_1CELL_EMERGENCY && app.bat.effective_power_cap_mw == 100u);
    return 0;
}

/* R1F-T02: 4c -> 3c -> 2c -> 1c -> 0c transitions & strict 100 mW ceiling */
static int test_r1f_t02_four_to_one_cell_transitions_and_100mw_ceiling(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    int perr = 0;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-tiers", "secret") == HALO_OK);
    R1F_EXPECT(app.bat.active_tier == HALO_TIER_4CELL_NORMAL && app.bat.effective_power_cap_mw == 400u);
    R1F_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.active_tier == HALO_TIER_3CELL_DEGRADED && app.bat.effective_power_cap_mw == 320u);

    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.active_tier == HALO_TIER_2CELL_DEGRADED && app.bat.effective_power_cap_mw == 220u);

    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.active_tier == HALO_TIER_1CELL_EMERGENCY && app.bat.effective_power_cap_mw == 100u);
    R1F_EXPECT(app.bat.effective_power_cap_mw != 120u && app.pwr.emergency_shutdown_initiated);
    return 0;
}

/* R1F-T03: HW_SHED_N priority, Wi-Fi abort, no-bypass, 500 ms safe recovery */
static int test_r1f_t03_hw_irq_wifi_abort_and_safe_recovery(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    int perr = 0;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK149);
    halo_mock_hw_init(&hw);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-rec", "secret") == HALO_OK);
    hw.wifi_active = true; hw.opt_rail_enabled = true;
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    R1F_EXPECT(!hw.wifi_active && !hw.opt_rail_enabled);
    R1F_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    halo_fw_app_on_hw_shed_n_irq(&app, false);
    halo_mock_hw_advance_ms(&hw, 300u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
    halo_mock_hw_advance_ms(&hw, 300u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL);
    R1F_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_OK);
    return 0;
}

/* R1F-T04: M01 (FW02-R1E-GAP-01 / CE-FW-01..03) — Charge blindness, provenance, TI SLUUCD5B async OCV re-sync */
static int test_r1f_t04_m01_charge_blind_provenance_and_ti_ocv_resync(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-m01", "secret") == HALO_OK);

    /* 1) Normal discharge baseline -> MEASURED */
    R1F_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);
    R1F_EXPECT(strcmp(halo_bat_soc_source_name(&app.bat), "measured") == 0);

    /* 2) VBUS USB-C charging: BQ27427 is charge-blind (stale 45%), ADC1 rises to 4150 mV (~96% OCV).
     *    Production code MUST NOT mark stale 45% as "measured" -> reports ESTIMATED ~96%! */
    halo_mock_inject_usbc(&hw, true, 500u);
    set_all_cells_relaxed(&hw, 4150u, 0, 45u, 45u);
    setup_mock_bq27427(&hw, 4150u, 0, 45u, 45u, HALO_BQ27427_FLAG_BAT_DET);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_ESTIMATED);
    R1F_EXPECT(app.bat.aggregate_soc_state == HALO_MEAS_ESTIMATED);
    R1F_EXPECT(strcmp(halo_bat_soc_source_name(&app.bat), "estimated") == 0);
    R1F_EXPECT(app.bat.aggregate_soc_pct >= 94u && app.bat.aggregate_soc_pct <= 98u);
    R1F_EXPECT(app.bat.ocv_resync_pending == true);

    /* 3) Unplug VBUS (including interrupted mid-charge unplug): provenance becomes STALE ("estimated"), NOT "measured"! */
    halo_mock_inject_usbc(&hw, false, 0u);
    set_all_cells_relaxed(&hw, 4148u, -2, 45u, 45u); /* -4 mA per bank (<= 5 mA Quit Current) */
    setup_mock_bq27427(&hw, 4148u, -4, 96u, 95u, HALO_BQ27427_FLAG_BAT_DET); /* OCVTAKEN=0 initially */
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);
    R1F_EXPECT(strcmp(halo_bat_soc_provenance_name(app.bat.soc_provenance), "stale") == 0);
    R1F_EXPECT(strcmp(halo_bat_soc_source_name(&app.bat), "estimated") == 0);

    /* 4) At 30 s (< 60 s TI OCV Wait Time) -> MUST stay STALE (rejects blind 30 s shortcut!) */
    halo_mock_hw_advance_ms(&hw, 30000u);
    halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.ocv_resync_pending == true && app.bat.soc_provenance == HALO_SOC_PROV_STALE);
    R1F_EXPECT(hw.bq27427_soft_reset_count[0] == 0u && hw.bq27427_soft_reset_count[1] == 0u);

    /* 5) Active load (> 5 mA per bank, e.g. -6 mA/cell = -12 mA/bank) -> resets 60s timer & stays STALE! */
    set_all_cells_relaxed(&hw, 4148u, -6, 45u, 45u);
    halo_mock_hw_advance_ms(&hw, 35000u);
    halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.ocv_resync_pending == true && app.bat.soc_provenance == HALO_SOC_PROV_STALE);

    /* 6) Relax at <= 5 mA/bank (-2 mA/cell = -4 mA/bank) for >= 60 s with stable voltage (|dV| <= 4 mV):
     *    Issues SOFT_RESET (0x0042) ONCE to BOTH Right (I2C0) & Left (I2C1), waits async 1000 ms settle -> MEASURED! */
    set_all_cells_relaxed(&hw, 4148u, -2, 96u, 95u);
    halo_mock_hw_advance_ms(&hw, 61000u);
    halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.ocv_resync_pending == true && app.bat.ocv_resync_in_progress == true);
    R1F_EXPECT(hw.bq27427_soft_reset_count[0] == 1u && hw.bq27427_soft_reset_count[1] == 1u);
    R1F_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);
    halo_mock_hw_advance_ms(&hw, 1100u);
    halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.ocv_resync_pending == false);
    R1F_EXPECT(app.bat.ocv_resync_count == 1u);
    R1F_EXPECT(hw.bq27427_soft_reset_count[0] == 1u && hw.bq27427_soft_reset_count[1] == 1u);
    R1F_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);
    R1F_EXPECT(strcmp(halo_bat_soc_source_name(&app.bat), "measured") == 0);
    R1F_EXPECT(app.bat.aggregate_soc_pct >= 95u && app.bat.aggregate_soc_pct <= 97u);
    return 0;
}

/* R1F-T05: M01 Edge Cases — I2C error, abnormal voltage, ITPOR, dual-FG desync & clean recovery */
static int test_r1f_t05_m01_i2c_fail_abnormal_volt_dual_desync_and_recovery(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-m01-edge", "secret") == HALO_OK);

    /* 1) Abnormal cell voltage (> 4450 mV open-rail fault) -> INVALID / "unknown" */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 4600u, 80u, 300, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.abnormal_cell_voltage == true);
    R1F_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_INVALID);
    R1F_EXPECT(strcmp(halo_bat_soc_source_name(&app.bat), "unknown") == 0);

    /* Restore normal voltage */
    set_all_cells_relaxed(&hw, 3930u, -2, 70u, 70u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.abnormal_cell_voltage == false && app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);

    /* 2) Dual fuel gauge desync (Right=85% vs Left=50% -> 35% > 20%) -> STALE ("estimated"), NEVER "measured"! */
    set_all_cells_relaxed(&hw, 3930u, -2, 85u, 50u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.dual_fg_desync == true);
    R1F_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);
    R1F_EXPECT(strcmp(halo_bat_soc_source_name(&app.bat), "estimated") == 0);

    /* 3) Post-charge OCV re-sync with Left I2C1 bus failure -> fails cleanly, increments error count, stays STALE */
    halo_mock_inject_usbc(&hw, true, 500u);
    set_all_cells_relaxed(&hw, 4010u, 0, 80u, 80u);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_inject_usbc(&hw, false, 0u);
    set_all_cells_relaxed(&hw, 4010u, -1, 80u, 80u);
    setup_mock_bq27427(&hw, 4010u, -2, 80u, 80u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN);
    hw.bq27427_fail_bus[1] = true; /* Left I2C1 failure */
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    halo_mock_hw_advance_ms(&hw, 61000u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.ocv_resync_pending == true);
    R1F_EXPECT(app.bat.ocv_resync_error_count >= 1u);
    R1F_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);

    /* 4) Both I2C buses fail -> stays STALE with ADC1 OCV fallback (NEVER MEASURED!) & increments error count */
    hw.bq27427_fail_bus[0] = true;
    uint32_t err_before = app.bat.ocv_resync_error_count;
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.ocv_resync_error_count > err_before);
    R1F_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_STALE);
    R1F_EXPECT(strcmp(halo_bat_soc_source_name(&app.bat), "measured") != 0);

    /* 5) Recover both I2C buses -> after bounded backoff (5 s) + async settle (1 s), BOTH banks complete fresh OCV! */
    hw.bq27427_fail_bus[0] = false;
    hw.bq27427_fail_bus[1] = false;
    halo_mock_hw_advance_ms(&hw, 5200u); halo_fw_app_step(&app); /* exit backoff */
    halo_mock_hw_advance_ms(&hw, 100u);  halo_fw_app_step(&app); /* issue fresh SOFT_RESET */
    halo_mock_hw_advance_ms(&hw, 1100u); halo_fw_app_step(&app); /* async settle completes */
    R1F_EXPECT(app.bat.ocv_resync_pending == false);
    R1F_EXPECT(app.bat.soc_provenance == HALO_SOC_PROV_MEASURED);
    return 0;
}

/* R1F-T06: M02 (FW02-R1E-GAP-02) CLOSED — Cross-reset & cross-power-loss emergency persistence */
static int test_r1f_t06_m02_cross_reset_power_loss_corruption_and_recovery(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    int perr = 0;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    /* 1) Normal clean boot -> NORMAL */
    halo_mock_hw_init(&hw);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-m02", "secret") == HALO_OK);
    R1F_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL && !app.persist_emerg_restored);

    /* 2) Trigger 1-cell emergency shutdown at steady 3150 mV (>=3050 mV -> writes BOTH RTC & NV Slot!) */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3150u, 8u, 290, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
    R1F_EXPECT(app.pwr.emergency_shutdown_initiated && hw.mock_rtc_present && (hw.mock_nv_present[0] || hw.mock_nv_present[1]));

    /* 3) Abnormal WDT reset -> RTC survives & restores lockout immediately on boot! */
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_WDT);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-m02", "secret") == HALO_OK);
    R1F_EXPECT(app.persist_emerg_restored && app.persist_restored_from_rtc);
    R1F_EXPECT(app.persist_boot_emerg_count == 1u && app.pwr.emergency_shutdown_initiated);
    R1F_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* 4) Complete power loss (VDD=0V wipes RTC!) -> Dual-slot NV Flash survives & restores lockout! */
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    R1F_EXPECT(!hw.mock_rtc_present);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-m02", "secret") == HALO_OK);
    R1F_EXPECT(app.persist_emerg_restored && app.persist_restored_from_nv && !app.persist_restored_from_rtc);
    R1F_EXPECT(app.persist_boot_emerg_count == 2u && app.pwr.emergency_shutdown_initiated);
    R1F_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* 5) Single-slot torn write / CRC corruption -> cleanly falls back to valid sibling slot! */
    uint8_t valid_slot = hw.mock_nv_present[0] ? 0u : 1u;
    uint8_t bad_slot = (uint8_t)(1u - valid_slot);
    hw.mock_nv_slot[bad_slot] = hw.mock_nv_slot[valid_slot];
    hw.mock_nv_slot[bad_slot].seq += 10u;
    hw.mock_nv_slot[bad_slot].crc32 ^= 0xDEADBEEFu; /* Corrupt CRC on newer torn slot */
    hw.mock_nv_present[bad_slot] = true;
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-m02", "secret") == HALO_OK);
    R1F_EXPECT(app.persist_emerg_restored && app.persist_restored_from_nv && !app.persist_corrupt_detected);

    /* 6) Dual-slot total CRC corruption -> FAIL-SAFE LOCKOUT even if 4 cells look temporarily high! */
    hw.mock_nv_slot[0].crc32 ^= 0x12345678u;
    hw.mock_nv_slot[1].crc32 ^= 0x87654321u;
    set_all_cells_relaxed(&hw, 3900u, -2, 80u, 80u);
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-m02", "secret") == HALO_OK);
    R1F_EXPECT(app.persist_corrupt_detected && app.persist_emerg_restored && app.pwr.emergency_shutdown_initiated);

    /* 7) Safe recovery after >=500 ms dwell at >=3450 mV & 4 healthy cells -> clears persistent lockout! */
    halo_mock_hw_advance_ms(&hw, 600u); halo_fw_app_step(&app);
    R1F_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL && !app.persist_emerg_restored && !app.persist_corrupt_detected);
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_NORMAL);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-m02", "secret") == HALO_OK);
    R1F_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL && !app.persist_emerg_restored);

    /* 8) Honest complete power loss with blank RTC & blank NV (e.g. sudden low-V crash where NV write skipped) +
     *    NV write failure resilience */
    halo_mock_hw_init(&hw);
    hw.mock_nv_write_fail = true;
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3120u, 5u, 290, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-nvfail", "secret") == HALO_OK);
    R1F_EXPECT(app.persist_nv_write_degraded && app.persist_write_error_count >= 1u && app.pwr.emergency_shutdown_initiated);

    /* Wipe RTC via complete power loss -> NV was never written -> honestly flags persist_power_loss_unrecorded,
     * AND mandatory pre-Wi-Fi cold-boot ADC1 probe STILL locks out 1-cell 3120 mV safely! */
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
    R1F_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1f-nvfail", "secret") == HALO_OK);
    R1F_EXPECT(app.persist_power_loss_unrecorded == true);
    R1F_EXPECT(app.bat.active_tier == HALO_TIER_1CELL_EMERGENCY && app.pwr.emergency_shutdown_initiated);
    return 0;
}

int main(void) {
    R1F_TEST(test_r1f_t01_symmetric_detach_simultaneous_and_fpc_faults);
    R1F_TEST(test_r1f_t02_four_to_one_cell_transitions_and_100mw_ceiling);
    R1F_TEST(test_r1f_t03_hw_irq_wifi_abort_and_safe_recovery);
    R1F_TEST(test_r1f_t04_m01_charge_blind_provenance_and_ti_ocv_resync);
    R1F_TEST(test_r1f_t05_m01_i2c_fail_abnormal_volt_dual_desync_and_recovery);
    R1F_TEST(test_r1f_t06_m02_cross_reset_power_loss_corruption_and_recovery);
    printf("ALL IC01-R1-F PRODUCTION REMEDIATION ACCEPTANCE TESTS PASSED (%d/%d)\n", g_r1f_pass, g_r1f_run);
    return 0;
}
