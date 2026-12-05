#include "halo/bsp/bsp_board_config.h"
#include "halo/core/dfu_mgr.h"
#include "halo/core/fw_app.h"
#include "halo/core/sha256_hmac.h"
#include "halo/drivers/esp32s3_r1d_hal.h"
#include "halo/drivers/mock/hal_mock.h"
#include "halo/hal/hal_i2c_router.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Guarded ESP32-S3 adapter symbols */
extern halo_status_t halo_esp32s3_hal_bind_guarded(const halo_board_config_t *cfg, halo_hal_t *out_hal);
extern halo_status_t halo_esp32s3_bmi270_init_guarded(const halo_board_config_t *cfg, halo_i2c_router_t *router);

static int g_tests_run = 0;
static int g_tests_passed = 0;

#define EXPECT_TRUE(cond) do { \
    if (!(cond)) { \
        fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        return 1; \
    } \
} while (0)

#define RUN_TEST(fn) do { \
    g_tests_run++; \
    if ((fn)() == 0) { \
        g_tests_passed++; \
        printf("[PASS] %s\n", #fn); \
    } else { \
        printf("[FAIL] %s\n", #fn); \
        return 1; \
    } \
} while (0)

static int test_sha256_and_hmac_kat(void) {
    char hex[65];
    halo_sha256_hex((const uint8_t *)"abc", 3u, hex);
    EXPECT_TRUE(strcmp(hex, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad") == 0);

    /* RFC 4231 Test Case 2: key="Jefe", data="what do ya want for nothing?" */
    halo_hmac_sha256_hex("Jefe", "what do ya want for nothing?", hex);
    EXPECT_TRUE(strcmp(hex, "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843") == 0);
    EXPECT_TRUE(halo_consttime_streq(hex, "5BDCC146BF60754E6A042426089575C75A003F089D2739839DEC58B964EC3843"));
    EXPECT_TRUE(!halo_consttime_streq(hex, "0000"));
    return 0;
}

static int test_bsp_unfrozen_profiles_and_esp32_guard(void) {
    halo_board_config_t c_mock, c_fh4r2, c_n8r2, c_pico;
    halo_bsp_get_host_mock_config(&c_mock);
    halo_bsp_get_candidate_s3fh4r2_pack142_config(&c_fh4r2);
    halo_bsp_get_candidate_s3pico_n8r2_pack149_config(&c_n8r2);
    halo_bsp_get_candidate_s3pico_pack149_config(&c_pico);

    EXPECT_TRUE(!c_mock.pins_frozen && !c_mock.hardware_validated);
    EXPECT_TRUE(!c_fh4r2.pins_frozen && !c_fh4r2.hardware_validated);
    EXPECT_TRUE(!c_n8r2.pins_frozen && !c_n8r2.hardware_validated);
    EXPECT_TRUE(!c_pico.pins_frozen && !c_pico.hardware_validated);
    EXPECT_TRUE(!c_mock.usbc_physical_transport_verified);
    EXPECT_TRUE(!c_fh4r2.usbc_physical_transport_verified);
    EXPECT_TRUE(!c_n8r2.usbc_physical_transport_verified);
    EXPECT_TRUE(!c_pico.usbc_physical_transport_verified);
    EXPECT_TRUE(!c_fh4r2.bmi270_vddio_matched);
    EXPECT_TRUE(c_fh4r2.i2c_topology == HALO_I2C_TOPO_UNCONFIRMED);
    EXPECT_TRUE(!halo_bsp_is_ready_for_real_hw_flash(&c_fh4r2));
    EXPECT_TRUE(!halo_bsp_is_ready_for_real_hw_flash(&c_n8r2));
    EXPECT_TRUE(!halo_bsp_is_ready_for_real_hw_flash(&c_pico));
    EXPECT_TRUE(c_fh4r2.gpio_map[HALO_SIG_BTN_MAIN] == HALO_PIN_UNASSIGNED);
    EXPECT_TRUE(c_fh4r2.i2c_addr_bq27427_left == HALO_I2C_ADDR_UNCONFIRMED);

    halo_hal_t guarded;
    memset(&guarded, 0, sizeof(guarded));
    EXPECT_TRUE(halo_esp32s3_hal_bind_guarded(&c_fh4r2, &guarded) == HALO_ERR_HW_UNFROZEN);
    bool lvl = false;
    EXPECT_TRUE(guarded.gpio.read(NULL, HALO_SIG_BTN_MAIN, &lvl) == HALO_ERR_HW_UNFROZEN);
    EXPECT_TRUE(!guarded.camera.is_privacy_interlock_verified(NULL));
    return 0;
}

static int test_i2c_router_dual_bus_mux_and_0x55_conflict_guard(void) {
    halo_mock_hw_t hw;
    halo_mock_hw_init(&hw);

    /* Case 1: Unconfirmed unfrozen default -> HALO_ERR_HW_UNFROZEN */
    halo_board_config_t cfg_unfrozen;
    halo_bsp_get_candidate_s3fh4r2_pack142_config(&cfg_unfrozen);
    halo_i2c_router_t router;
    EXPECT_TRUE(halo_i2c_router_init(&router, &cfg_unfrozen, &hw.hal.i2c) == HALO_ERR_HW_UNFROZEN);
    uint8_t v = 0u;
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_BQ27427_RIGHT, 0x04u, &v, 1u) == HALO_ERR_HW_UNFROZEN);

    /* Case 2: R2 actual bug reproduction (dual 0x55 on SAME bus without mux) -> HALO_ERR_I2C_ADDR_CONFLICT */
    halo_board_config_t cfg_conflict = cfg_unfrozen;
    cfg_conflict.i2c_topology = HALO_I2C_TOPO_DUAL_BUS;
    cfg_conflict.i2c_bus_pcb1 = 0u;
    cfg_conflict.i2c_bus_pcb2 = 0u; /* Same bus! */
    cfg_conflict.i2c_addr_bq27427_right = 0x55u;
    cfg_conflict.i2c_addr_bq27427_left = 0x55u;
    EXPECT_TRUE(halo_i2c_router_init(&router, &cfg_conflict, &hw.hal.i2c) == HALO_ERR_I2C_ADDR_CONFLICT);
    EXPECT_TRUE(router.conflict_0x55_detected == true);
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_BQ27427_LEFT, 0x04u, &v, 1u) == HALO_ERR_I2C_ADDR_CONFLICT);

    /* Case 3: Option A (Recommended Dual-Bus I2C0 PCB1 + I2C1 PCB2) -> zero collision! */
    halo_board_config_t cfg_dual = cfg_unfrozen;
    cfg_dual.i2c_topology = HALO_I2C_TOPO_DUAL_BUS;
    cfg_dual.i2c_bus_pcb1 = 0u;
    cfg_dual.i2c_bus_pcb2 = 1u;
    cfg_dual.i2c_addr_bq27427_right = 0x55u;
    cfg_dual.i2c_addr_bq27427_left = 0x55u;
    cfg_dual.i2c_addr_tca6408a = 0x20u;
    cfg_dual.i2c_addr_bmi270 = 0x68u;
    cfg_dual.bmi270_vddio_matched = false; /* R2 hazard still unfixed */
    EXPECT_TRUE(halo_i2c_router_init(&router, &cfg_dual, &hw.hal.i2c) == HALO_OK);
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_BQ27427_RIGHT, 0x04u, &v, 1u) == HALO_OK);
    EXPECT_TRUE(hw.i2c_last_bus_id == 0u && hw.i2c_last_addr == 0x55u);
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_BQ27427_LEFT, 0x04u, &v, 1u) == HALO_OK);
    EXPECT_TRUE(hw.i2c_last_bus_id == 1u && hw.i2c_last_addr == 0x55u);
    /* BMI270 MUST be blocked while bmi270_vddio_matched == false! */
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_BMI270, 0x00u, &v, 1u) == HALO_ERR_LEVEL_MISMATCH);
    /* TUSB320L MUST be blocked while J_TAIL_3 I2C is unrouted! */
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_TUSB320L, 0x08u, &v, 1u) == HALO_ERR_HW_UNFROZEN);

    /* Case 4: Option B (TCA9543A 2-ch mux @ 0x70) -> automatic channel switching CH0 vs CH1 */
    halo_board_config_t cfg_mux = cfg_dual;
    cfg_mux.i2c_topology = HALO_I2C_TOPO_MUX_TCA9543A;
    cfg_mux.i2c_mux_addr = 0x70u;
    cfg_mux.bmi270_vddio_matched = true;
    EXPECT_TRUE(halo_i2c_router_init(&router, &cfg_mux, &hw.hal.i2c) == HALO_OK);
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_BQ27427_RIGHT, 0x04u, &v, 1u) == HALO_OK);
    EXPECT_TRUE(hw.i2c_mux_state == 0x01u && hw.i2c_last_addr == 0x55u);
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_BQ27427_LEFT, 0x04u, &v, 1u) == HALO_OK);
    EXPECT_TRUE(hw.i2c_mux_state == 0x02u && hw.i2c_last_addr == 0x55u);
    EXPECT_TRUE(router.mux_switch_count == 2u);

    /* Guarded BMI270 startup contract check */
    cfg_mux.bmi270_vddio_matched = false;
    EXPECT_TRUE(halo_esp32s3_bmi270_init_guarded(&cfg_mux, &router) == HALO_ERR_LEVEL_MISMATCH);
    cfg_mux.bmi270_vddio_matched = true;
    cfg_mux.pins_frozen = false;
    EXPECT_TRUE(halo_esp32s3_bmi270_init_guarded(&cfg_mux, &router) == HALO_ERR_HW_UNFROZEN);
    /* Synthetic post-freeze simulation test verifies CHIP_ID=0x24 + INTERNAL_STATUS=0x01 */
    cfg_mux.pins_frozen = true;
    EXPECT_TRUE(halo_esp32s3_bmi270_init_guarded(&cfg_mux, &router) == HALO_OK);
    hw.i2c_bmi270_chip_id = 0xFFu;
    EXPECT_TRUE(halo_esp32s3_bmi270_init_guarded(&cfg_mux, &router) == HALO_ERR_IO);
    return 0;
}

static int test_event_queue_priority_and_bounds(void) {
    halo_event_queue_t q;
    halo_evq_init(&q);

    halo_event_t normal_ev = { HALO_EV_BUTTON_SHORT, HALO_EV_PRIO_NORMAL, 100u, 1u, 0u };
    halo_event_t high_ev   = { HALO_EV_WET_FAULT,    HALO_EV_PRIO_HIGH,   101u, 2u, 0u };
    EXPECT_TRUE(halo_evq_push(&q, &normal_ev) == HALO_OK);
    EXPECT_TRUE(halo_evq_push(&q, &high_ev) == HALO_OK);

    halo_event_t out;
    /* High-priority safety event must preempt normal event. */
    EXPECT_TRUE(halo_evq_pop(&q, &out) && out.type == HALO_EV_WET_FAULT);
    EXPECT_TRUE(halo_evq_pop(&q, &out) && out.type == HALO_EV_BUTTON_SHORT);
    EXPECT_TRUE(!halo_evq_pop(&q, &out));

    /* Fill normal queue to capacity and confirm clean overflow counter. */
    for (size_t i = 0; i < HALO_EVQ_NORMAL_CAPACITY; ++i) {
        EXPECT_TRUE(halo_evq_push(&q, &normal_ev) == HALO_OK);
    }
    EXPECT_TRUE(halo_evq_push(&q, &normal_ev) == HALO_ERR_NO_SPACE);
    EXPECT_TRUE(q.drop_count == 1u);
    return 0;
}

static uint32_t g_sched_hits = 0u;
static void dummy_task(void *ctx, uint64_t now_ms) {
    (void)ctx; (void)now_ms;
    g_sched_hits++;
}

static int test_scheduler_and_watchdog(void) {
    halo_scheduler_t s;
    g_sched_hits = 0u;
    halo_sched_init(&s, 1000u, 0u);
    EXPECT_TRUE(halo_sched_register(&s, "t100", dummy_task, NULL, 100u, 0u) == HALO_OK);
    EXPECT_TRUE(halo_sched_tick(&s, 50u) == 0u);
    EXPECT_TRUE(halo_sched_tick(&s, 100u) == 1u && g_sched_hits == 1u);
    /* Jump > 2x period triggers overrun counter cleanly. */
    EXPECT_TRUE(halo_sched_tick(&s, 500u) == 1u && s.overrun_count == 1u);
    EXPECT_TRUE(halo_sched_wdt_ok(&s, 1400u));
    EXPECT_TRUE(!halo_sched_wdt_ok(&s, 1600u));
    EXPECT_TRUE(halo_sched_set_enabled(&s, "t100", false) == HALO_OK);
    EXPECT_TRUE(halo_sched_tick(&s, 2000u) == 0u);
    return 0;
}

static int test_fsm_lifecycle_and_fault_latch(void) {
    halo_fsm_t fsm;
    halo_fsm_init(&fsm, 0u);
    EXPECT_TRUE(fsm.state == HALO_STATE_BOOT);
    EXPECT_TRUE(halo_fsm_transition(&fsm, HALO_STATE_ACTIVE, 10u) != HALO_OK);
    EXPECT_TRUE(halo_fsm_transition(&fsm, HALO_STATE_STANDBY, 20u) == HALO_OK);
    EXPECT_TRUE(halo_fsm_transition(&fsm, HALO_STATE_ACTIVE, 30u) == HALO_OK);

    halo_fsm_set_fault_bits(&fsm, HALO_FAULT_WET_LEFT, 40u);
    EXPECT_TRUE(fsm.state == HALO_STATE_FAULT);
    EXPECT_TRUE(halo_fsm_transition(&fsm, HALO_STATE_STANDBY, 50u) != HALO_OK);
    EXPECT_TRUE(halo_fsm_transition(&fsm, HALO_STATE_RECOVERY, 55u) == HALO_ERR_SAFETY_LOCKOUT);

    halo_fsm_clear_fault_bits(&fsm, HALO_FAULT_WET_LEFT, 60u);
    EXPECT_TRUE(fsm.state == HALO_STATE_STANDBY);
    return 0;
}

static int test_4battery_hotswap_and_3p20v_hysteresis(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_host_mock_config(&cfg);
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "test-dev", "secret") == HALO_OK);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_STANDBY);
    EXPECT_TRUE(app.bat.hw_protection_primary == true);
    EXPECT_TRUE(app.bat.priority == HALO_DISCHARGE_DETACHABLE_PRIMARY);
    EXPECT_TRUE(strcmp(halo_bat_telemetry_capability_name(&app.bat), "full_measured") == 0);
    EXPECT_TRUE(strcmp(halo_bat_soc_source_name(&app.bat), "measured") == 0);

    /* Remove both detachable cells sequentially -> continuous power on base cells (BASE_ONLY_DERATED). */
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, 0u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_STANDBY);
    EXPECT_TRUE(app.bat.hotswap_in_progress);

    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, 0u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_STANDBY);
    EXPECT_TRUE(app.bat.priority == HALO_DISCHARGE_BASE_ONLY_DERATED);

    /* Voltage sags to 3.19V (below WP1 TB5 3.20V cutoff) -> enters LOW_BATTERY. */
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, true, 3190u, 5u, 320, 0u);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3190u, 5u, 320, 0u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_LOW_BATTERY);
    EXPECT_TRUE(!halo_bat_is_safe_for_high_power(&app.bat));

    /* Hysteresis check: 3.35V is still below 3.45V recovery threshold -> stays LOW_BATTERY. */
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, true, 3350u, 14u, 320, 0u);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3350u, 14u, 320, 0u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_LOW_BATTERY);

    /* Reinsert healthy detachable cell (4.10V, 85%) -> recovers cleanly via RECOVERY -> STANDBY. */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, true, 4100u, 85u, 320, 0u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_STANDBY);
    EXPECT_TRUE(app.bat.priority == HALO_DISCHARGE_DETACHABLE_PRIMARY);
    return 0;
}

static int test_4battery_observability_honesty_and_fault_codes(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_host_mock_config(&cfg);
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "test-dev", "secret") == HALO_OK);

    /* Mark left_detachable as UNAVAILABLE -> must report degraded_partial + estimated + unknown_mask bit3 + code 2012. */
    halo_mock_inject_cell_observability(&hw, HALO_CELL_LEFT_DETACHABLE,
                                        HALO_MEAS_UNAVAILABLE, HALO_CELL_VALID_NONE, false, HALO_CHG_UNKNOWN);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.bat.unknown_channel_mask == (1u << HALO_CELL_LEFT_DETACHABLE));
    EXPECT_TRUE(strcmp(halo_bat_telemetry_capability_name(&app.bat), "degraded_partial") == 0);
    EXPECT_TRUE(strcmp(halo_bat_soc_source_name(&app.bat), "estimated") == 0);

    bool found_2012 = false;
    for (size_t i = 0; i < app.bat.active_fault_count; ++i) {
        if (app.bat.active_fault_codes[i] == HALO_FCODE_CELL_TELEM_UNAVAIL) found_2012 = true;
    }
    EXPECT_TRUE(found_2012);

    /* Inject dual-BQ27427 0x55 conflict -> ALL cells untrusted, OTA blocked, fault 2011 surfaced! */
    halo_fw_app_set_i2c_faults(&app, true, true);
    EXPECT_TRUE(app.bat.unknown_channel_mask == 0x0Fu);
    EXPECT_TRUE(strcmp(halo_bat_soc_source_name(&app.bat), "unknown") == 0);
    EXPECT_TRUE(!halo_bat_is_safe_for_ota(&app.bat));

    bool found_2011 = false, found_2013 = false;
    for (size_t i = 0; i < app.bat.active_fault_count; ++i) {
        if (app.bat.active_fault_codes[i] == HALO_FCODE_I2C_CONFLICT_0X55) found_2011 = true;
        if (app.bat.active_fault_codes[i] == HALO_FCODE_BMI270_LEVEL_FAULT) found_2013 = true;
    }
    EXPECT_TRUE(found_2011 && found_2013);
    return 0;
}

static int test_thermal_governor_and_a1_power_gating(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_host_mock_config(&cfg);
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "test-dev", "secret") == HALO_OK);

    int perr = 0;
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M4_A1_AR_SHORT, &app.bat, &perr) != HALO_OK);
    EXPECT_TRUE(perr == 1405);

    halo_mock_inject_accessory(&hw, true, HALO_EXT_ACC_DAILY_MINI);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M2A_A1_BLE2M, &app.bat, &perr) == HALO_OK);
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M4_A1_AR_SHORT, &app.bat, &perr) != HALO_OK && perr == 1405);

    halo_mock_inject_accessory(&hw, true, HALO_EXT_ACC_PACK_EXT_NECKBAND);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M4_A1_AR_SHORT, &app.bat, &perr) == HALO_OK);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(hw.opt_rail_enabled == true);

    halo_mock_inject_skin_temp(&hw, 422, 415);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.pwr.thermal_state == HALO_THERM_SHUTDOWN);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_FAULT);
    EXPECT_TRUE(app.pwr.current_mode == HALO_PMODE_M0_A0_IDLE);
    EXPECT_TRUE(hw.opt_rail_enabled == false);

    halo_mock_inject_skin_temp(&hw, 360, 360);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.pwr.thermal_state == HALO_THERM_NORMAL);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_STANDBY);
    return 0;
}

static int test_dfu_state_machine_sha256_and_rollback_recovery(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_host_mock_config(&cfg);
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "test-dev", "secret") == HALO_OK);

    const uint8_t img_part1[] = "ZYD-HALO-";
    const uint8_t img_part2[] = "FW02-BIN!";
    uint8_t full_img[18];
    memcpy(full_img, img_part1, 9u);
    memcpy(full_img + 9u, img_part2, 9u);
    char valid_sha[65];
    halo_sha256_hex(full_img, 18u, valid_sha);

    halo_dfu_mgr_t dfu;
    halo_dfu_init(&dfu, &cfg);
    EXPECT_TRUE(!dfu.usbc_physical_transport_verified);

    int perr = 0;
    /* Oversized image rejected with 1602 */
    EXPECT_TRUE(halo_dfu_prepare(&dfu, &cfg, &hw.hal, &app.bat, &app.pwr, 1u, 1u,
                                 "0.2.0", "wifi_media", cfg.max_ota_slot_bytes + 1u, valid_sha, &perr) != HALO_OK);
    EXPECT_TRUE(perr == 1602);

    /* Valid prepare -> PREPARED */
    EXPECT_TRUE(halo_dfu_prepare(&dfu, &cfg, &hw.hal, &app.bat, &app.pwr, 1u, 2u,
                                 "0.2.0", "wifi_media", 18u, valid_sha, &perr) == HALO_OK);
    EXPECT_TRUE(dfu.state == HALO_DFU_PREPARED);

    /* Out-of-order chunk rejected with 1605 without aborting session */
    EXPECT_TRUE(halo_dfu_write_chunk(&dfu, &hw.hal, dfu.session_id, 2u, 18u, img_part2, 9u, &perr) == HALO_ERR_DFU_SEQ);
    EXPECT_TRUE(perr == 1605);
    EXPECT_TRUE(dfu.active_session == true);

    /* Write corrupted bytes -> commit MUST fail with 1603 and transition to FAILED_RECOVERED keeping ota_0! */
    const uint8_t bad_bytes[18] = "CORRUPTED-PAYLOAD!";
    EXPECT_TRUE(halo_dfu_write_chunk(&dfu, &hw.hal, dfu.session_id, 0u, 0u, bad_bytes, 18u, &perr) == HALO_OK);
    EXPECT_TRUE(halo_dfu_commit(&dfu, &hw.hal, dfu.session_id, valid_sha, &perr) == HALO_ERR_AUTH);
    EXPECT_TRUE(perr == 1603);
    EXPECT_TRUE(dfu.state == HALO_DFU_FAILED_RECOVERED);
    EXPECT_TRUE(dfu.rollback_armed == true);
    EXPECT_TRUE(strcmp(dfu.active_slot, "ota_0") == 0);

    /* Happy path across 2 sequential chunks -> incremental SHA-256 matches -> READY_TO_REBOOT + confirm! */
    EXPECT_TRUE(halo_dfu_prepare(&dfu, &cfg, &hw.hal, &app.bat, &app.pwr, 1u, 3u,
                                 "0.2.0", "wifi_media", 18u, valid_sha, &perr) == HALO_OK);
    EXPECT_TRUE(halo_dfu_write_chunk(&dfu, &hw.hal, dfu.session_id, 0u, 0u, img_part1, 9u, &perr) == HALO_OK);
    EXPECT_TRUE(halo_dfu_write_chunk(&dfu, &hw.hal, dfu.session_id, 1u, 9u, img_part2, 9u, &perr) == HALO_OK);
    EXPECT_TRUE(halo_dfu_commit(&dfu, &hw.hal, dfu.session_id, valid_sha, &perr) == HALO_OK);
    EXPECT_TRUE(dfu.state == HALO_DFU_READY_TO_REBOOT);
    EXPECT_TRUE(dfu.rollback_armed == true);
    EXPECT_TRUE(strcmp(dfu.active_slot, "ota_1") == 0);

    char confirmed_slot[16] = {0};
    EXPECT_TRUE(halo_dfu_confirm_boot(&dfu, &hw.hal, confirmed_slot, sizeof(confirmed_slot)) == HALO_OK);
    EXPECT_TRUE(strcmp(confirmed_slot, "ota_1") == 0);
    EXPECT_TRUE(dfu.state == HALO_DFU_IDLE);
    return 0;
}

static int test_fault_injection_hw_prot_wet_i2c_and_ble_drop(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_host_mock_config(&cfg);
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "test-dev", "secret") == HALO_OK);

    /* FI-01: USB-C charging active, then JEITA cell over-temp (46C) disables that cell's charger. */
    halo_mock_inject_usbc(&hw, true, 500u);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3900u, 70u, 460, 0u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(hw.cell_charge_enabled[HALO_CELL_RIGHT_BASE] == false);
    EXPECT_TRUE(hw.cell_charge_enabled[HALO_CELL_LEFT_BASE] == true);
    EXPECT_TRUE(app.bat.cells[HALO_CELL_RIGHT_BASE].charger_state == HALO_CHG_THERMAL_PAUSED);

    /* FI-02: BQ29700 hardware OC protection trips -> immediate FAULT + all charging disabled. */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3900u, 70u, 320, HALO_HW_PROT_OC);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_FAULT);
    EXPECT_TRUE(hw.cell_charge_enabled[HALO_CELL_RIGHT_BASE] == false);
    EXPECT_TRUE(!halo_bat_is_safe_for_ota(&app.bat));

    /* Clear HW prot -> recovers to STANDBY. */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3900u, 70u, 320, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_STANDBY);

    /* FI-03: Wet-state cutoff -> FAULT + all 4 chargers disabled. */
    halo_mock_inject_wet_cutoff(&hw, true, false);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_FAULT);
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        EXPECT_TRUE(hw.cell_charge_enabled[i] == false);
    }
    halo_mock_inject_wet_cutoff(&hw, false, false);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_STANDBY);

    /* FI-04: I2C NACK injection returns HALO_ERR_IO cleanly. */
    hw.i2c_fail_next = true;
    uint8_t dummy = 0u;
    EXPECT_TRUE(hw.hal.i2c.read_reg(hw.hal.i2c.ctx, 0u, 0x55u, 0x00u, &dummy, 1u) == HALO_ERR_IO);
    EXPECT_TRUE(hw.hal.i2c.read_reg(hw.hal.i2c.ctx, 0u, 0x55u, 0x00u, &dummy, 1u) == HALO_OK);

    /* FI-05: BLE disconnect revokes Wi-Fi AP and bumps session_epoch. */
    uint32_t old_epoch = app.proto.session_epoch;
    app.proto.media_active = true;
    hw.wifi_active = true;
    halo_fw_app_on_ble_disconnect(&app);
    EXPECT_TRUE(app.proto.session_epoch == old_epoch + 1u);
    EXPECT_TRUE(!app.proto.media_active);
    EXPECT_TRUE(!hw.wifi_active);

    /* FI-06: Physical 1s hold revokes consent and Wi-Fi media. */
    app.proto.privacy_consent_camera = true;
    app.proto.media_active = true;
    hw.wifi_active = true;
    halo_fw_app_button_action(&app, HALO_EV_BUTTON_HOLD_1S_REVOKE);
    EXPECT_TRUE(!app.proto.privacy_consent_camera);
    EXPECT_TRUE(!app.proto.media_active && !hw.wifi_active);

    return 0;
}

static int test_r6r3_eco_candidate_bsp_and_router_alignment(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_i2c_router_t router;

    halo_bsp_get_candidate_r6r3_eco_unfrozen_config(&cfg);
    halo_mock_hw_init(&hw);

    /* Must remain strictly unfrozen / NOT ready for real HW flash while pins are unassigned. */
    EXPECT_TRUE(!cfg.pins_frozen && !cfg.hardware_validated);
    EXPECT_TRUE(!cfg.usbc_physical_transport_verified);
    EXPECT_TRUE(!halo_bsp_is_ready_for_real_hw_flash(&cfg));
    EXPECT_TRUE(cfg.i2c_topology == HALO_I2C_TOPO_DUAL_BUS);
    EXPECT_TRUE(cfg.bmi270_vddio_matched == true);
    EXPECT_TRUE(cfg.usbc_tusb320l_i2c_routed == false);
    EXPECT_TRUE(cfg.skin_ntc_valid_mask == 0x00u);

    /* Dual-bus I2C0/I2C1 resolves U6/U21 0x55 without conflict, allows BMI270 (3V3), blocks TUSB320L I2C. */
    EXPECT_TRUE(halo_i2c_router_init(&router, &cfg, &hw.hal.i2c) == HALO_OK);
    EXPECT_TRUE(!router.conflict_0x55_detected);
    EXPECT_TRUE(!router.bmi270_level_fault);

    uint8_t v = 0u;
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_BQ27427_RIGHT, 0x04u, &v, 1u) == HALO_OK);
    EXPECT_TRUE(hw.i2c_last_bus_id == 0u && hw.i2c_last_addr == 0x55u);
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_BQ27427_LEFT, 0x04u, &v, 1u) == HALO_OK);
    EXPECT_TRUE(hw.i2c_last_bus_id == 1u && hw.i2c_last_addr == 0x55u);
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_BMI270, 0x00u, &v, 1u) == HALO_OK);
    EXPECT_TRUE(hw.i2c_last_bus_id == 0u && hw.i2c_last_addr == 0x68u && v == 0x24u);
    EXPECT_TRUE(halo_i2c_router_read_reg(&router, HALO_I2C_DEV_TUSB320L, 0x08u, &v, 1u) == HALO_ERR_HW_UNFROZEN);

    /* Guarded ESP32-S3 BMI270 init still refuses real target bring-up while pins_frozen == false. */
    EXPECT_TRUE(halo_esp32s3_bmi270_init_guarded(&cfg, &router) == HALO_ERR_HW_UNFROZEN);
    return 0;
}

static int test_ic01_r1_eco_adc_ntc_and_d09_power_adaptation(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_i2c_router_t router;

    halo_bsp_get_candidate_ic01_r1_unfrozen_config(&cfg);
    halo_mock_hw_init(&hw);

    /* IC01-R1 candidate bound to MASTER ab28e60 MUST stay unfrozen until M01..M08 & SNAP-1 close. */
    EXPECT_TRUE(!cfg.pins_frozen && !cfg.hardware_validated);
    EXPECT_TRUE(!cfg.usbc_physical_transport_verified);
    EXPECT_TRUE(!halo_bsp_is_ready_for_real_hw_flash(&cfg));
    EXPECT_TRUE(cfg.cell_adc_vbat_routed == true);
    EXPECT_TRUE(cfg.skin_ntc_routed == true);
    EXPECT_TRUE(cfg.charger_stat_ce_routed == false);
    EXPECT_TRUE(cfg.skin_ntc_valid_mask == 0x00u);
    EXPECT_TRUE(halo_i2c_router_init(&router, &cfg, &hw.hal.i2c) == HALO_OK);

    /* Verify ECO-R1-05 1M/1M ADC1 battery divider scaling (3.00V / 3.20V / 4.35V). */
    EXPECT_TRUE(halo_bsp_adc_mv_to_vbat_mv(1500u, &cfg) == 3000u);
    EXPECT_TRUE(halo_bsp_adc_mv_to_vbat_mv(1600u, &cfg) == 3200u);
    EXPECT_TRUE(halo_bsp_adc_mv_to_vbat_mv(2175u, &cfg) == 4350u);

    /* Verify ECO-R1-05 NCP15XH103F03RC (10k/10k @ 3.30V, B=3380K) skin NTC LUT accuracy (<=0.5C). */
    int16_t t_x10 = 0;
    EXPECT_TRUE(halo_bsp_skin_ntc_mv_to_c_x10(1650u, 3300u, &cfg, &t_x10) && t_x10 == 250);
    EXPECT_TRUE(halo_bsp_skin_ntc_mv_to_c_x10(1350u, 3300u, &cfg, &t_x10) && t_x10 >= 347 && t_x10 <= 353);
    EXPECT_TRUE(halo_bsp_skin_ntc_mv_to_c_x10(1185u, 3300u, &cfg, &t_x10) && t_x10 >= 406 && t_x10 <= 414);
    EXPECT_TRUE(halo_bsp_skin_ntc_mv_to_c_x10(864u, 3300u, &cfg, &t_x10) && t_x10 >= 547 && t_x10 <= 553);
    EXPECT_TRUE(!halo_bsp_skin_ntc_mv_to_c_x10(0u, 3300u, &cfg, &t_x10));
    EXPECT_TRUE(!halo_bsp_skin_ntc_mv_to_c_x10(3300u, 3300u, &cfg, &t_x10));

    /* Verify D09-FW-01: with charger_stat_ce_routed==false, charger state stays UNKNOWN and
     * charge-while-wear skin thermal warn (>=39.0C) immediately sheds active mode to M0_A0_IDLE! */
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "ic01-r1-dev", "secret") == HALO_OK);
    int perr = 0;
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_OK);
    EXPECT_TRUE(app.pwr.current_mode == HALO_PMODE_M1_A0_WIFI4);

    halo_mock_inject_usbc(&hw, true, 500u);
    halo_mock_inject_skin_temp(&hw, 392, 360);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.bat.cells[HALO_CELL_RIGHT_BASE].charger_state == HALO_CHG_UNKNOWN);
    EXPECT_TRUE(app.pwr.thermal_state == HALO_THERM_WARN_DERATE);
    EXPECT_TRUE(app.pwr.current_mode == HALO_PMODE_M0_A0_IDLE);
    EXPECT_TRUE(app.pwr.derated == true);
    return 0;
}

static int test_ic01_r1c_real_pinout_bsp_and_pack142_400mw_conservative_cap(void) {
    halo_board_config_t cfg142, cfg149;
    halo_mock_hw_t hw;
    halo_fw_app_t app142, app149;

    halo_bsp_get_candidate_ic01_r1c_unfrozen_config(&cfg142, HALO_PACK_PACK142);
    halo_bsp_get_candidate_ic01_r1c_unfrozen_config(&cfg149, HALO_PACK_PACK149);

    /* Governance redlines: MUST remain unfrozen & blocked for flash while D01/D02 open & unapproved. */
    EXPECT_TRUE(!cfg142.pins_frozen && !cfg142.hardware_validated && !cfg142.power_criteria_frozen);
    EXPECT_TRUE(!cfg142.tusb320l_gnd_pin10_verified && !cfg142.contract_netlist_pin_parity_verified);
    EXPECT_TRUE(!cfg142.hw_fast_shed_assist_present && !cfg142.u2_int_routed_to_mcu);
    EXPECT_TRUE(!halo_bsp_is_ready_for_real_hw_flash(&cfg142));
    EXPECT_TRUE(!halo_bsp_is_ready_for_real_hw_flash(&cfg149));

    /* Real QFN-56 physical pin alignment extracted from 8e0a2cee:PCB1.net */
    EXPECT_TRUE(cfg142.boot0_gpio == 0);
    EXPECT_TRUE(cfg142.uart0_tx_gpio == 43 && cfg142.uart0_rx_gpio == 44);
    EXPECT_TRUE(cfg142.i2c0_sda_gpio == 9 && cfg142.i2c0_scl_gpio == 10);
    EXPECT_TRUE(cfg142.i2c1_sda_gpio == 17 && cfg142.i2c1_scl_gpio == 18);
    EXPECT_TRUE(cfg142.gpio_map[HALO_SIG_BTN_MAIN] == 21);
    EXPECT_TRUE(cfg142.gpio_map[HALO_SIG_DET_R_REM] == 11 && cfg142.gpio_map[HALO_SIG_DET_L_REM] == 12);
    EXPECT_TRUE(cfg142.gpio_map[HALO_SIG_WET_FAULT_L] == 13 && cfg142.gpio_map[HALO_SIG_WET_FAULT_R] == 13);
    EXPECT_TRUE(cfg142.gpio_map[HALO_SIG_IMU_INT1] == 33);
    EXPECT_TRUE(cfg142.spi_opt_cs_l_gpio == 8 && cfg142.spi_opt_cs_r_gpio == 48 &&
                cfg142.spi_opt_mosi_gpio == 47 && cfg142.spi_opt_clk_gpio == 38);
    EXPECT_TRUE(cfg142.adc_map[HALO_ADC_NTC_CELL_RB] == 1 && cfg142.adc_map[HALO_ADC_NTC_CELL_RR] == 2 &&
                cfg142.adc_map[HALO_ADC_NTC_CELL_LR] == 4 && cfg142.adc_map[HALO_ADC_NTC_CELL_LB] == 7 &&
                cfg142.adc_map[HALO_ADC_NTC_SKIN_R] == 5 && cfg142.adc_map[HALO_ADC_NTC_SKIN_L] == 6);

    /* PACK-142 conservative 400 mW candidate cap (REJECTS 450 mW / 480 mW M1_A0_WIFI4 on battery!) */
    EXPECT_TRUE(cfg142.tier4_lowsoc_cap_mw == 400u && cfg142.enforce_pack142_400mw_always);
    EXPECT_TRUE(cfg142.tier3_degraded_cap_mw == 320u && cfg142.tier3_shed_budget_us == 2000u);
    EXPECT_TRUE(cfg142.tier2_degraded_cap_mw == 220u && cfg142.tier2_shed_budget_us == 500u);
    EXPECT_TRUE(cfg142.tier1_emergency_cap_mw == 120u);
    EXPECT_TRUE(cfg149.tier4_lowsoc_cap_mw == 545u);

    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app142, &cfg142, &hw.hal, "ic01-r1c-142", "secret") == HALO_OK);
    int perr = 0;
    /* 480 mW M1_A0_WIFI4 exceeds conservative 400 mW PACK-142 cap -> MUST be rejected! */
    EXPECT_TRUE(halo_pwr_request_mode(&app142.pwr, HALO_PMODE_M1_A0_WIFI4, &app142.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);
    EXPECT_TRUE(perr == 1401);
    EXPECT_TRUE(app142.bat.effective_power_cap_mw == 400u);

    /* PACK-149 4-cell candidate (545 mW cap) permits 480 mW M1_A0_WIFI4 when 4 cells are healthy. */
    EXPECT_TRUE(halo_fw_app_init(&app149, &cfg149, &hw.hal, "ic01-r1c-149", "secret") == HALO_OK);
    EXPECT_TRUE(halo_pwr_request_mode(&app149.pwr, HALO_PMODE_M1_A0_WIFI4, &app149.bat, &perr) == HALO_OK);
    EXPECT_TRUE(app149.bat.effective_power_cap_mw == 545u);
    return 0;
}

static int test_ic01_r1c_four_battery_tiered_rt_shedding_and_wet_irq(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1c_unfrozen_config(&cfg, HALO_PACK_PACK149);
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "ic01-r1c-rt", "secret") == HALO_OK);

    /* Start concurrent Wi-Fi + A1 optical active load (M2A = 520 mW <= 545 mW on 4-cell PACK-149). */
    hw.opt_det_present = true;
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    int perr = 0;
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M2A_A1_BLE2M, &app.bat, &perr) == HALO_OK);
    hw.wifi_active = true;
    hw.opt_rail_enabled = true;
    app.proto.media_active = true;

    /* 1) 4-cell -> 3-cell via immediate DET_R_REM IRQ (bypasses 100 ms poll!):
     *    Must clamp to 320 mW (2 ms candidate), shed M2A -> M0_A0_IDLE, cut OPT rail & stop Wi-Fi AP. */
    halo_fw_app_on_rt_safety_irq(&app, false, true, false);
    EXPECT_TRUE(app.bat.active_tier == HALO_TIER_3CELL_DEGRADED);
    EXPECT_TRUE(app.bat.effective_power_cap_mw == 320u);
    EXPECT_TRUE(app.bat.active_shed_budget_us == 2000u);
    EXPECT_TRUE(app.pwr.current_mode == HALO_PMODE_M0_A0_IDLE);
    EXPECT_TRUE(app.pwr.wifi_tx_throttled == true);
    EXPECT_TRUE(!hw.wifi_active && !hw.opt_rail_enabled && !app.proto.media_active);
    EXPECT_TRUE(!app.pwr.emergency_shutdown_initiated);
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* 2) 3-cell -> 2-cell via DET_L_REM IRQ:
     *    Must clamp to 220 mW (0.5 ms candidate), mute audio, keep OPT/Wi-Fi off. */
    halo_fw_app_on_rt_safety_irq(&app, false, false, false);
    EXPECT_TRUE(app.bat.active_tier == HALO_TIER_2CELL_DEGRADED);
    EXPECT_TRUE(app.bat.effective_power_cap_mw == 220u);
    EXPECT_TRUE(app.bat.active_shed_budget_us == 500u);
    EXPECT_TRUE(app.pwr.audio_muted_for_shed == true);
    EXPECT_TRUE(!app.pwr.emergency_shutdown_initiated);

    /* 3) 2-cell -> 1-cell emergency (lose LB base cell as well -> only RB remains):
     *    Must clamp to 120 mW and initiate mandatory controlled safe shutdown! */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.bat.active_tier == HALO_TIER_1CELL_EMERGENCY);
    EXPECT_TRUE(app.bat.effective_power_cap_mw == 120u);
    EXPECT_TRUE(app.bat.emergency_shutdown_required == true);
    EXPECT_TRUE(app.pwr.emergency_shutdown_initiated == true);
    EXPECT_TRUE(app.pwr.current_mode == HALO_PMODE_M0_A0_IDLE);

    /* 4) Wet IRQ during concurrent load -> immediate 0 mW lockout & FAULT state. */
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "ic01-r1c-wet", "secret") == HALO_OK);
    hw.wifi_active = true;
    hw.opt_rail_enabled = true;
    app.proto.media_active = true;
    halo_fw_app_on_rt_safety_irq(&app, true, true, true);
    EXPECT_TRUE(app.bat.active_tier == HALO_TIER_0CELL_LOCKOUT);
    EXPECT_TRUE(app.bat.effective_power_cap_mw == 0u);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_FAULT);
    EXPECT_TRUE(!hw.wifi_active && !hw.opt_rail_enabled && !app.proto.media_active);
    return 0;
}

static int test_ic01_r1c_comm_sensor_and_watchdog_fault_failsafe(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1c_unfrozen_config(&cfg, HALO_PACK_PACK149);
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "ic01-r1c-fi", "secret") == HALO_OK);
    int perr = 0;
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_OK);

    /* 1) Single I2C0 comm fault during active load -> fail-safe derate to <=220 mW (tier 2) & shed Wi-Fi. */
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_I2C_COMM_FAULT);
    EXPECT_TRUE(app.bat.active_tier == HALO_TIER_2CELL_DEGRADED);
    EXPECT_TRUE(app.bat.effective_power_cap_mw == 220u);
    EXPECT_TRUE(app.pwr.current_mode == HALO_PMODE_M0_A0_IDLE);
    EXPECT_TRUE(!app.pwr.emergency_shutdown_initiated);

    /* 2) Persistent (>=3) I2C/ADC sensor failure -> escalate to 1-cell emergency controlled shutdown (<=120 mW). */
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_I2C_COMM_FAULT);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_ADC_SENSOR_FAULT);
    EXPECT_TRUE(app.bat.active_tier == HALO_TIER_1CELL_EMERGENCY);
    EXPECT_TRUE(app.bat.effective_power_cap_mw == 120u);
    EXPECT_TRUE(app.pwr.emergency_shutdown_initiated == true);

    /* 3) Firmware watchdog panic -> immediate 0 mW lockout & FAULT state. */
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "ic01-r1c-wdt", "secret") == HALO_OK);
    halo_fw_app_on_watchdog_or_sensor_fault(&app, HALO_RT_TRIG_WATCHDOG_FAULT);
    EXPECT_TRUE(app.bat.active_tier == HALO_TIER_0CELL_LOCKOUT);
    EXPECT_TRUE(app.pwr.emergency_shutdown_initiated == true);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_FAULT);
    return 0;
}

static int test_ic01_r1d_bsp_sku_lock_u2_int_hw_shed_and_100mw_unification(void) {
    halo_board_config_t cfg142, cfg149, cfg_bad_octal;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg142, HALO_PACK_PACK142);
    halo_bsp_get_candidate_ic01_r1d_config(&cfg149, HALO_PACK_PACK149);

    /* R1-D HARDWARE_INTERFACE v1.4.0 pin & feature bindings */
    EXPECT_TRUE(halo_bsp_validate_r1d_sku_and_pins(&cfg142));
    EXPECT_TRUE(halo_bsp_validate_r1d_sku_and_pins(&cfg149));
    EXPECT_TRUE(cfg142.u2_int_n_gpio == 34 && cfg142.hw_shed_n_gpio == 35);
    EXPECT_TRUE(cfg142.u2_int_routed_to_mcu && cfg142.hw_fast_shed_assist_present);
    EXPECT_TRUE(cfg142.bq27427_series_sense_routed && cfg142.octal_psram_prohibited);
    EXPECT_TRUE(cfg142.tusb320l_gnd_pin10_verified && cfg142.contract_netlist_pin_parity_verified);

    /* Governance redlines: D08-B & pins remain NOT FROZEN / NOT FOR FAB */
    EXPECT_TRUE(!cfg142.power_criteria_frozen && !cfg142.pins_frozen && !cfg142.hardware_validated);
    EXPECT_TRUE(!halo_bsp_is_ready_for_real_hw_flash(&cfg142));

    /* Unified conservative single-cell 100 mW emergency cap (T07 3.142 V steady proof) + 3.0 ms 2-cell target */
    EXPECT_TRUE(cfg142.tier4_lowsoc_cap_mw == 400u && cfg149.tier4_lowsoc_cap_mw == 545u);
    EXPECT_TRUE(cfg142.tier3_degraded_cap_mw == 320u);
    EXPECT_TRUE(cfg142.tier2_degraded_cap_mw == 220u && cfg142.tier2_hw_assisted_shed_budget_us == 3000u);
    EXPECT_TRUE(cfg142.tier1_emergency_cap_mw == 100u && cfg142.hw_shed_recovery_dwell_ms == 500u);

    /* Strict ESP32-S3FH4R2 Quad-PSRAM SKU lock MUST reject Octal-PSRAM N8R8 (collides with GPIO33-35!) */
    cfg_bad_octal = cfg142;
    cfg_bad_octal.mcu_candidate = HALO_MCU_CANDIDATE_ESP32S3_PICO_N8R8;
    cfg_bad_octal.psram_size_bytes = 8u * 1024u * 1024u;
    EXPECT_TRUE(!halo_bsp_validate_r1d_sku_and_pins(&cfg_bad_octal));
    return 0;
}

static int test_ic01_r1d_hw_shed_n_priority_safe_recovery_and_no_bypass(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK149);
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "ic01-r1d-shed", "secret") == HALO_OK);

    /* Start active concurrent load: A1 optical + Wi-Fi AP + audio playback */
    hw.opt_det_present = true;
    halo_fw_app_on_u2_int_n_irq(&app); /* GPIO34 U2_INT_N immediately refreshes OPT_DET */
    EXPECT_TRUE(app.bat.u2_int_irq_count == 1u && app.pwr.opt_det_present == true);

    int perr = 0;
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M2A_A1_BLE2M, &app.bat, &perr) == HALO_OK);
    hw.wifi_active = true;
    hw.opt_rail_enabled = true;
    app.proto.media_active = true;

    /* 1) Assert HW_SHED_N (GPIO35) LOW -> Hardware protection primary; immediate Wi-Fi/audio/optical cutoff! */
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    EXPECT_TRUE(app.bat.hw_shed_n_asserted == true);
    EXPECT_TRUE(app.bat.shed_state == HALO_SHED_STATE_HW_ACTIVE);
    EXPECT_TRUE(app.bat.effective_power_cap_mw <= 220u);
    EXPECT_TRUE(app.pwr.current_mode == HALO_PMODE_M0_A0_IDLE);
    EXPECT_TRUE(app.pwr.wifi_tx_throttled && app.pwr.audio_muted_for_shed);
    EXPECT_TRUE(!hw.wifi_active && !hw.opt_rail_enabled && !app.proto.media_active);

    /* 2) NO BYPASS: attempting to re-enable M1/M2A while HW_SHED_N LOW MUST fail with 1401 */
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);
    EXPECT_TRUE(perr == 1401);

    /* 3) Release HW_SHED_N HIGH -> MUST enter RECOVERY_HOLD and block premature re-enable before 500 ms dwell */
    halo_fw_app_on_hw_shed_n_irq(&app, false);
    EXPECT_TRUE(app.bat.hw_shed_n_asserted == false);
    EXPECT_TRUE(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
    halo_mock_hw_advance_ms(&hw, 200u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_ERR_SAFETY_LOCKOUT);

    /* 4) Low voltage (<3450 mV) MUST block recovery even after dwell expires */
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        halo_mock_inject_cell(&hw, (halo_cell_slot_t)i, true, 3250u, 15u, 300, HALO_HW_PROT_NONE);
    }
    halo_mock_hw_advance_ms(&hw, 500u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.bat.shed_state == HALO_SHED_STATE_RECOVERY_HOLD);

    /* 5) Rail restored (>=3850 mV) + 4 healthy cells + >=500 ms dwell -> safe recovery to NORMAL */
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        halo_mock_inject_cell(&hw, (halo_cell_slot_t)i, true, 3850u, 75u, 300, HALO_HW_PROT_NONE);
    }
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.bat.shed_state == HALO_SHED_STATE_NORMAL);
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M1_A0_WIFI4, &app.bat, &perr) == HALO_OK);

    /* 6) 1-cell emergency on R1-D enforces unified <=100 mW controlled shutdown! */
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.bat.active_tier == HALO_TIER_1CELL_EMERGENCY);
    EXPECT_TRUE(app.bat.effective_power_cap_mw == 100u);
    EXPECT_TRUE(app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
    EXPECT_TRUE(app.pwr.emergency_shutdown_initiated == true);
    return 0;
}

static int test_ic01_r1d_real_drivers_dual_bq27427_series_and_tca6408a_lockout(void) {
    halo_board_config_t cfg, bad_cfg;
    halo_mock_hw_t hw;
    halo_esp32s3_r1d_driver_t drv;

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);

    /* Real R1-D driver init succeeds on FH4R2 and refuses prohibited Octal-PSRAM SKU */
    bad_cfg = cfg;
    bad_cfg.mcu_candidate = HALO_MCU_CANDIDATE_ESP32S3_PICO_N8R8;
    EXPECT_TRUE(halo_esp32s3_r1d_driver_init(&drv, &bad_cfg, &hw.hal.i2c) == HALO_ERR_UNSUPPORTED);
    EXPECT_TRUE(halo_esp32s3_r1d_driver_init(&drv, &cfg, &hw.hal.i2c) == HALO_OK);
    EXPECT_TRUE(drv.bound == true && drv.u2_output_shadow == 0x00u);

    /* Dual BQ27427 true series-sense reads across independent I2C0 (Right 0x55) & I2C1 (Left 0x55) */
    halo_bq27427_bank_sample_t rb, lb;
    EXPECT_TRUE(halo_esp32s3_bq27427_read_bank(&drv, false, &rb) == HALO_OK);
    EXPECT_TRUE(hw.i2c_last_bus_id == 0u && hw.i2c_last_addr == 0x55u && rb.valid && rb.series_sense_enabled);
    EXPECT_TRUE(halo_esp32s3_bq27427_read_bank(&drv, true, &lb) == HALO_OK);
    EXPECT_TRUE(hw.i2c_last_bus_id == 1u && hw.i2c_last_addr == 0x55u && lb.valid && lb.series_sense_enabled);

    /* TCA6408A driver reads U2 inputs & blocks VSYS_OPT_EN_MCU while HW_SHED_N active */
    halo_tca6408a_inputs_t u2_in;
    EXPECT_TRUE(halo_esp32s3_tca6408a_read_inputs(&drv, &u2_in) == HALO_OK);
    EXPECT_TRUE(hw.i2c_last_bus_id == 0u && hw.i2c_last_addr == 0x20u);
    EXPECT_TRUE(halo_esp32s3_tca6408a_set_opt_en(&drv, true, true) == HALO_ERR_SAFETY_LOCKOUT);
    EXPECT_TRUE((drv.u2_output_shadow & HALO_U2_BIT_VSYS_OPT_EN_MCU) == 0u);

    /* Execute fast-shed driver hook: aborts Wi-Fi AP, mutes audio, syncs optical latch OFF */
    hw.wifi_active = true;
    hw.opt_rail_enabled = true;
    EXPECT_TRUE(halo_esp32s3_r1d_execute_fast_shed(&drv, &hw.hal, true) == HALO_OK);
    EXPECT_TRUE(!hw.wifi_active && !hw.opt_rail_enabled);
    EXPECT_TRUE(drv.wifi_abort_calls == 1u && drv.audio_mute_calls == 1u && drv.opt_shed_calls == 1u);
    return 0;
}

int main(void) {
    RUN_TEST(test_sha256_and_hmac_kat);
    RUN_TEST(test_bsp_unfrozen_profiles_and_esp32_guard);
    RUN_TEST(test_i2c_router_dual_bus_mux_and_0x55_conflict_guard);
    RUN_TEST(test_r6r3_eco_candidate_bsp_and_router_alignment);
    RUN_TEST(test_ic01_r1_eco_adc_ntc_and_d09_power_adaptation);
    RUN_TEST(test_ic01_r1c_real_pinout_bsp_and_pack142_400mw_conservative_cap);
    RUN_TEST(test_ic01_r1c_four_battery_tiered_rt_shedding_and_wet_irq);
    RUN_TEST(test_ic01_r1c_comm_sensor_and_watchdog_fault_failsafe);
    RUN_TEST(test_ic01_r1d_bsp_sku_lock_u2_int_hw_shed_and_100mw_unification);
    RUN_TEST(test_ic01_r1d_hw_shed_n_priority_safe_recovery_and_no_bypass);
    RUN_TEST(test_ic01_r1d_real_drivers_dual_bq27427_series_and_tca6408a_lockout);
    RUN_TEST(test_event_queue_priority_and_bounds);
    RUN_TEST(test_scheduler_and_watchdog);
    RUN_TEST(test_fsm_lifecycle_and_fault_latch);
    RUN_TEST(test_4battery_hotswap_and_3p20v_hysteresis);
    RUN_TEST(test_4battery_observability_honesty_and_fault_codes);
    RUN_TEST(test_thermal_governor_and_a1_power_gating);
    RUN_TEST(test_dfu_state_machine_sha256_and_rollback_recovery);
    RUN_TEST(test_fault_injection_hw_prot_wet_i2c_and_ble_drop);

    printf("ALL C11 FIRMWARE CORE & FAULT INJECTION TESTS PASSED (%d/%d)\n", g_tests_passed, g_tests_run);
    return 0;
}
