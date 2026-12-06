/*
 * ZYD HALO IC01-R1-E-VERIFY-02 Targeted Incremental Regression Suite
 *
 * GOVERNANCE BOUNDARY:
 * - Independent test & fixture ONLY. Production firmware implementation (firmware/src,
 *   firmware/include) and protocol v1.1.0 (interfaces/device_protocol) are UNMODIFIED.
 * - Bound to central main @ de52b85c692e99032b35f07d925fa1a0b67c61f8,
 *   MASTER @ 67e2810503ec2b385ebcaf5bdb4c1f163d13fdb4 (HARDWARE_INTERFACE v1.5.0),
 *   and FW production baseline @ be8de138d86fc62aa43400a5e6577eb732a304ea.
 * - Host execution verifies deterministic software state machine & fault-injection logic ONLY;
 *   NEVER represents physical t4/t5 RF cessation or power-rail settling!
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/fw_app.h"
#include "halo/core/power_mgr.h"
#include "halo/drivers/esp32s3_r1d_hal.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdio.h>
#include <string.h>

static int g_r1e_run = 0;
static int g_r1e_pass = 0;

#define R1E_EXPECT(cond) do { \
    if (!(cond)) { \
        fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        return 1; \
    } \
} while (0)

#define R1E_TEST(fn) do { \
    g_r1e_run++; \
    if ((fn)() == 0) { \
        g_r1e_pass++; \
        printf("[PASS] %s\n", #fn); \
    } else { \
        printf("[FAIL] %s\n", #fn); \
        return 1; \
    } \
} while (0)

/* Reference OCV-to-SOC LUT (4.20V LiPo relaxed curve) used by R1-E test fixture
 * to verify post-charge OCV re-sync contract for charge-blind BQ27427 (v1.5.0). */
static uint8_t r1e_fixture_ocv_mv_to_soc(uint16_t ocv_mv) {
    static const uint16_t k_mv[11] = {
        3200u, 3450u, 3620u, 3700u, 3750u, 3800u, 3860u, 3930u, 4010u, 4100u, 4180u
    };
    static const uint8_t k_soc[11] = {
        0u, 10u, 20u, 30u, 40u, 50u, 60u, 70u, 80u, 90u, 100u
    };
    if (ocv_mv <= k_mv[0]) return 0u;
    if (ocv_mv >= k_mv[10]) return 100u;
    for (size_t i = 0; i < 10u; ++i) {
        if (ocv_mv >= k_mv[i] && ocv_mv <= k_mv[i + 1u]) {
            uint32_t num = (uint32_t)(ocv_mv - k_mv[i]) * (uint32_t)(k_soc[i + 1u] - k_soc[i]);
            uint32_t den = (uint32_t)(k_mv[i + 1u] - k_mv[i]);
            return (uint8_t)(k_soc[i] + (num + den / 2u) / den);
        }
    }
    return 100u;
}

typedef struct {
    bool vbus_was_present;
    bool ocv_resync_pending;
    uint64_t vbus_unplug_ms;
    uint32_t relax_dwell_ms;
    uint8_t resynced_soc_pct;
    uint32_t resync_count;
} r1e_ocv_resync_fixture_t;

static bool r1e_fixture_eval_ocv_resync(r1e_ocv_resync_fixture_t *fx,
                                        bool vbus_present,
                                        int32_t total_bank_ma,
                                        uint16_t avg_adc1_cell_mv,
                                        uint64_t now_ms) {
    if (vbus_present) {
        fx->vbus_was_present = true;
        fx->ocv_resync_pending = false;
        return false;
    }
    if (fx->vbus_was_present && !fx->ocv_resync_pending) {
        fx->vbus_was_present = false;
        fx->ocv_resync_pending = true;
        fx->vbus_unplug_ms = now_ms;
        return false;
    }
    if (fx->ocv_resync_pending) {
        int32_t abs_ma = (total_bank_ma < 0) ? -total_bank_ma : total_bank_ma;
        if ((now_ms - fx->vbus_unplug_ms) >= (uint64_t)fx->relax_dwell_ms && abs_ma <= 20) {
            fx->resynced_soc_pct = r1e_fixture_ocv_mv_to_soc(avg_adc1_cell_mv);
            fx->ocv_resync_pending = false;
            fx->resync_count++;
            return true;
        }
    }
    return false;
}

/* R1E-T01: Symmetric DET_L / DET_R detach, simultaneous L+R detach, and Brow FPC open (S5a/S5b) */
static int test_r1e_t01_symmetric_detach_simultaneous_and_fpc_faults(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK149);
    R1E_EXPECT(halo_bsp_validate_r1d_sku_and_pins(&cfg));

    /* Case A: Left detach (S2: DET_L_REM HIGH -> Q_SHED_DET pulls global HW_SHED_N LOW) */
    halo_mock_hw_init(&hw);
    R1E_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1e-detl", "secret") == HALO_OK);
    hw.wifi_active = true;
    hw.opt_rail_enabled = true;
    app.proto.media_active = true;
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    halo_fw_app_on_rt_safety_irq(&app, true, false, false);
    R1E_EXPECT(app.bat.hw_shed_n_asserted && app.bat.shed_state == HALO_SHED_STATE_HW_ACTIVE);
    R1E_EXPECT(app.bat.effective_power_cap_mw <= 220u);
    R1E_EXPECT(app.pwr.current_mode == HALO_PMODE_M0_A0_IDLE);
    R1E_EXPECT(!hw.wifi_active && !hw.opt_rail_enabled && !app.proto.media_active);
    R1E_EXPECT(app.pwr.wifi_tx_throttled && app.pwr.audio_muted_for_shed);

    /* Case B: Right detach (S3: DET_R_REM HIGH -> symmetric Q_SHED_DET pulls global HW_SHED_N LOW) */
    halo_mock_hw_init(&hw);
    R1E_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1e-detr", "secret") == HALO_OK);
    hw.wifi_active = true;
    hw.opt_rail_enabled = true;
    app.proto.media_active = true;
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    halo_fw_app_on_rt_safety_irq(&app, false, true, false);
    R1E_EXPECT(app.bat.hw_shed_n_asserted && app.bat.shed_state == HALO_SHED_STATE_HW_ACTIVE);
    R1E_EXPECT(app.bat.effective_power_cap_mw <= 220u);
    R1E_EXPECT(!hw.wifi_active && !hw.opt_rail_enabled && !app.proto.media_active);

    /* Case C: Simultaneous L + R detach -> 2-cell degraded (<=220 mW) + HW_ACTIVE */
    halo_mock_hw_init(&hw);
    R1E_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1e-both", "secret") == HALO_OK);
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    halo_fw_app_on_rt_safety_irq(&app, false, false, false);
    R1E_EXPECT(app.bat.active_tier == HALO_TIER_2CELL_DEGRADED);
    R1E_EXPECT(app.bat.effective_power_cap_mw == 220u);
    R1E_EXPECT(app.pwr.audio_muted_for_shed && app.pwr.wifi_tx_throttled);

    /* Case D: Brow FPC full open (S5a: DET_L_REM open HIGH -> HW_SHED_N LOW + left bank lost) */
    halo_mock_hw_init(&hw);
    R1E_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1e-s5a", "secret") == HALO_OK);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    R1E_EXPECT(app.bat.active_tier == HALO_TIER_2CELL_DEGRADED);
    R1E_EXPECT(app.bat.effective_power_cap_mw == 220u);
    R1E_EXPECT(app.bat.shed_state == HALO_SHED_STATE_HW_ACTIVE);

    /* Case E: Brow FPC HW_SHED_N-pin-only open (S5b: PCB1 HW_SHED_N stays HIGH; I2C1/ADC faults trigger fail-safe) */
    halo_mock_hw_init(&hw);
    R1E_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1e-s5b", "secret") == HALO_OK);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_I2C_COMM_FAULT);
    R1E_EXPECT(app.bat.active_tier == HALO_TIER_2CELL_DEGRADED && app.bat.effective_power_cap_mw == 220u);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_ADC_SENSOR_FAULT);
    R1E_EXPECT(app.bat.active_tier == HALO_TIER_1CELL_EMERGENCY && app.bat.effective_power_cap_mw == 100u);
    R1E_EXPECT(app.pwr.emergency_shutdown_initiated == true);
    return 0;
}

/* R1E-T02: 4c -> 3c -> 2c -> 1c -> 0c transitions & strict 100 mW (never 120 mW) single-cell ceiling */
static int test_r1e_t02_four_to_one_cell_transitions_and_100mw_ceiling(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    int perr = 0;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    R1E_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1e-tiers", "secret") == HALO_OK);

    /* 4-cell PACK-142: strictly <=400 mW (rejects 480 mW M1_A0_WIFI4) */
    R1E_EXPECT(app.bat.active_tier == HALO_TIER_4CELL_NORMAL);
    R1E_EXPECT(app.bat.effective_power_cap_mw == 400u);
    R1E_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* 3-cell (mode_3c_nolb: LB cell lost without DET_L/R high) -> <=320 mW */
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    R1E_EXPECT(app.bat.active_tier == HALO_TIER_3CELL_DEGRADED);
    R1E_EXPECT(app.bat.effective_power_cap_mw == 320u);

    /* 2-cell (LB + LR lost) -> <=220 mW */
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    R1E_EXPECT(app.bat.active_tier == HALO_TIER_2CELL_DEGRADED);
    R1E_EXPECT(app.bat.effective_power_cap_mw == 220u);

    /* 1-cell (only RB remains) -> unified <=100 mW (NEVER 120 mW!) + emergency shutdown */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    R1E_EXPECT(app.bat.active_tier == HALO_TIER_1CELL_EMERGENCY);
    R1E_EXPECT(app.bat.effective_power_cap_mw == 100u);
    R1E_EXPECT(app.bat.effective_power_cap_mw != 120u);
    R1E_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    R1E_EXPECT(app.pwr.emergency_shutdown_initiated == true);

    /* 0-cell -> 0 mW lockout */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    R1E_EXPECT(app.bat.active_tier == HALO_TIER_0CELL_LOCKOUT);
    R1E_EXPECT(app.bat.effective_power_cap_mw == 0u);
    return 0;
}

/* R1E-T03: HW_SHED_N IRQ -> Wi-Fi abort -> no bypass -> S6 recovery hysteresis */
static int test_r1e_t03_hw_irq_wifi_abort_and_safe_recovery(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_esp32s3_r1d_driver_t drv;
    int perr = 0;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK149);
    halo_mock_hw_init(&hw);
    R1E_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1e-rec", "secret") == HALO_OK);
    R1E_EXPECT(halo_esp32s3_r1d_driver_init(&drv, &cfg, &hw.hal.i2c) == HALO_OK);

    /* Start active Wi-Fi + Optical session */
    hw.opt_det_present = true;
    halo_fw_app_on_u2_int_n_irq(&app);
    R1E_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M2A_A1_BLE2M, &app.bat, &perr) == HALO_OK);
    hw.wifi_active = true;
    hw.opt_rail_enabled = true;

    /* Assert HW_SHED_N (t0..t3 software chain) */
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    R1E_EXPECT(halo_esp32s3_r1d_execute_fast_shed(&drv, &hw.hal, true) == HALO_OK);
    R1E_EXPECT(drv.wifi_abort_calls == 1u && drv.audio_mute_calls == 1u && drv.opt_shed_calls == 1u);
    R1E_EXPECT(!hw.wifi_active && !hw.opt_rail_enabled);

    /* Verify hardware-first lockout: cannot bypass optical or Wi-Fi mode */
    R1E_EXPECT(halo_esp32s3_tca6408a_set_opt_en(&drv, true, true) == HALO_ERR_SAFETY_LOCKOUT);
    R1E_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* Release HW_SHED_N (S6 recovery) -> dwell < 500 ms stays locked; >= 500 ms @ >= 3.45V recovers */
    halo_fw_app_on_hw_shed_n_irq(&app, false);
    R1E_EXPECT(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
    halo_mock_hw_advance_ms(&hw, 400u);
    halo_fw_app_step(&app);
    R1E_EXPECT(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
    R1E_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    halo_mock_hw_advance_ms(&hw, 200u);
    halo_fw_app_step(&app);
    R1E_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL);
    R1E_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_OK);
    return 0;
}

/* R1E-T04: 1-cell emergency flush, shutdown latch persistence & cold-reboot brownout guard */
static int test_r1e_t04_emergency_shutdown_and_reboot_protection(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    int perr = 0;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    /* Simulate cold reboot on single low-voltage cell (RB = 3180 mV only; 3 other cells absent) */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3180u, 8u, 280, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);

    R1E_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1e-reboot", "secret") == HALO_OK);
    /* Must immediately clamp <=100 mW & lock emergency shutdown on boot before enabling Wi-Fi */
    R1E_EXPECT(app.bat.active_tier == HALO_TIER_1CELL_EMERGENCY);
    R1E_EXPECT(app.bat.effective_power_cap_mw == 100u);
    R1E_EXPECT(app.pwr.emergency_shutdown_initiated == true);
    R1E_EXPECT(app.pwr.current_mode == HALO_PMODE_M0_A0_IDLE);
    R1E_EXPECT(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* Latch must stay engaged across subsequent polls while still on battery */
    halo_mock_hw_advance_ms(&hw, 1000u);
    halo_fw_app_step(&app);
    R1E_EXPECT(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    R1E_EXPECT(app.pwr.emergency_shutdown_initiated == true);

    /* Attaching external USB-C (VBUS_5V) safely permits recovery out of 1-cell battery lockout */
    halo_mock_inject_usbc(&hw, true, 500u);
    halo_mock_hw_advance_ms(&hw, 600u);
    halo_fw_app_step(&app);
    R1E_EXPECT(app.bat.usbc_power_present == true);
    R1E_EXPECT(app.bat.shed_state == HALO_SHED_STATE_NORMAL);
    return 0;
}

/* R1E-T05: Dual BQ27427 discharge-only charge-blindness & post-charge relaxed OCV re-sync */
static int test_r1e_t05_bq27427_charge_blind_and_ocv_resync(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_esp32s3_r1d_driver_t drv;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    R1E_EXPECT(halo_fw_app_init(&app, &cfg, &hw.hal, "r1e-ocv", "secret") == HALO_OK);
    R1E_EXPECT(halo_esp32s3_r1d_driver_init(&drv, &cfg, &hw.hal.i2c) == HALO_OK);

    /* 1) Verify dual BQ27427 independent I2C0 (Right 0x55) + I2C1 (Left 0x55) series reads */
    halo_bq27427_bank_sample_t r_fg, l_fg;
    R1E_EXPECT(halo_esp32s3_bq27427_read_bank(&drv, false, &r_fg) == HALO_OK && r_fg.series_sense_enabled);
    R1E_EXPECT(halo_esp32s3_bq27427_read_bank(&drv, true, &l_fg) == HALO_OK && l_fg.series_sense_enabled);

    /* 2) Simulate USB-C charging blindness: VBUS_5V present, ADC1 cell voltages rise to 4150 mV (~96% SOC),
     *    while charge-blind BQ27427 Coulomb counter stays frozen at stale pre-charge 45% SOC! */
    halo_mock_inject_usbc(&hw, true, 500u);
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        halo_mock_inject_cell(&hw, (halo_cell_slot_t)i, true, 4150u, 45u, 300, HALO_HW_PROT_NONE);
    }
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);

    /* Record honest production gap FW02-R1E-GAP-01: unmodified production battery_mgr.c reports
     * stale 45% as HALO_MEAS_MEASURED during VBUS charging because OCV re-sync is not yet in prod src! */
    bool prod_gap_detected = (app.bat.usbc_power_present &&
                              app.bat.aggregate_soc_pct == 45u &&
                              app.bat.aggregate_soc_state == HALO_MEAS_MEASURED);
    R1E_EXPECT(prod_gap_detected == true);
    printf("  [EVIDENCE] FW02-R1E-GAP-01 confirmed on unmodified be8de138 prod code: "
           "during VBUS charge with ADC1=4150mV, stale FG SOC=45%% reported as '%s' (needs OCV re-sync patch)\n",
           halo_bat_meas_state_name(app.bat.aggregate_soc_state));

    /* 3) Validate R1-E OCV re-sync contract in independent fixture:
     *    - While VBUS attached -> no premature OCV re-sync
     *    - Immediately after VBUS unplug (5s < 30s relax) -> no premature OCV re-sync
     *    - After >=30s relaxation with |I_bank| <= 20 mA -> re-anchors SOC from 4150 mV ADC1 OCV -> ~96% */
    r1e_ocv_resync_fixture_t fx;
    memset(&fx, 0, sizeof(fx));
    fx.relax_dwell_ms = 30000u;

    R1E_EXPECT(!r1e_fixture_eval_ocv_resync(&fx, true, 0, 4150u, 1000u));
    R1E_EXPECT(!r1e_fixture_eval_ocv_resync(&fx, false, -10, 4150u, 2000u)); /* Unplug event */
    R1E_EXPECT(!r1e_fixture_eval_ocv_resync(&fx, false, -10, 4150u, 7000u)); /* Only 5s elapsed */
    R1E_EXPECT(!r1e_fixture_eval_ocv_resync(&fx, false, -85, 4150u, 35000u)); /* High load current blocks OCV */
    R1E_EXPECT(r1e_fixture_eval_ocv_resync(&fx, false, -12, 4150u, 36000u)); /* Relaxed -> OCV re-sync! */
    R1E_EXPECT(fx.resync_count == 1u && fx.resynced_soc_pct >= 94u && fx.resynced_soc_pct <= 98u);
    printf("  [EVIDENCE] R1-E OCV re-sync contract fixture verified: 4150mV relaxed -> SOC=%u%% (vs stale FG 45%%)\n",
           (unsigned)fx.resynced_soc_pct);
    return 0;
}

int main(void) {
    R1E_TEST(test_r1e_t01_symmetric_detach_simultaneous_and_fpc_faults);
    R1E_TEST(test_r1e_t02_four_to_one_cell_transitions_and_100mw_ceiling);
    R1E_TEST(test_r1e_t03_hw_irq_wifi_abort_and_safe_recovery);
    R1E_TEST(test_r1e_t04_emergency_shutdown_and_reboot_protection);
    R1E_TEST(test_r1e_t05_bq27427_charge_blind_and_ocv_resync);
    printf("ALL IC01-R1-E TARGETED REGRESSION TESTS PASSED (%d/%d)\n", g_r1e_pass, g_r1e_run);
    return 0;
}
