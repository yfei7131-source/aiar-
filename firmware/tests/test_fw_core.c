#include "halo/bsp/bsp_board_config.h"
#include "halo/core/fw_app.h"
#include "halo/core/sha256_hmac.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Guarded ESP32-S3 adapter symbol */
extern halo_status_t halo_esp32s3_hal_bind_guarded(const halo_board_config_t *cfg, halo_hal_t *out_hal);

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
    halo_board_config_t c_mock, c_fh4r2, c_pico;
    halo_bsp_get_host_mock_config(&c_mock);
    halo_bsp_get_candidate_s3fh4r2_pack142_config(&c_fh4r2);
    halo_bsp_get_candidate_s3pico_pack149_config(&c_pico);

    EXPECT_TRUE(!c_mock.pins_frozen && !c_mock.hardware_validated);
    EXPECT_TRUE(!c_fh4r2.pins_frozen && !c_fh4r2.hardware_validated);
    EXPECT_TRUE(!c_pico.pins_frozen && !c_pico.hardware_validated);
    EXPECT_TRUE(!halo_bsp_is_ready_for_real_hw_flash(&c_fh4r2));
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
    /* Illegal direct BOOT -> ACTIVE must be rejected. */
    EXPECT_TRUE(halo_fsm_transition(&fsm, HALO_STATE_ACTIVE, 10u) != HALO_OK);
    EXPECT_TRUE(halo_fsm_transition(&fsm, HALO_STATE_STANDBY, 20u) == HALO_OK);
    EXPECT_TRUE(halo_fsm_transition(&fsm, HALO_STATE_ACTIVE, 30u) == HALO_OK);

    /* Fault latches until explicitly cleared. */
    halo_fsm_set_fault_bits(&fsm, HALO_FAULT_WET_LEFT, 40u);
    EXPECT_TRUE(fsm.state == HALO_STATE_FAULT);
    EXPECT_TRUE(halo_fsm_transition(&fsm, HALO_STATE_STANDBY, 50u) != HALO_OK);
    EXPECT_TRUE(halo_fsm_transition(&fsm, HALO_STATE_RECOVERY, 55u) == HALO_ERR_SAFETY_LOCKOUT);

    /* Clearing fault transitions FAULT -> RECOVERY -> STANDBY automatically. */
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

static int test_thermal_governor_and_a1_power_gating(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_host_mock_config(&cfg);
    halo_mock_hw_init(&hw);
    EXPECT_TRUE(halo_fw_app_init(&app, &cfg, &hw.hal, "test-dev", "secret") == HALO_OK);

    /* A1 M4/M5 hard-locked when OPT_DET=false. */
    int perr = 0;
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M4_A1_AR_SHORT, &app.bat, &perr) != HALO_OK);
    EXPECT_TRUE(perr == 1405);

    /* OPT_DET=true alone unlocks M2A (520mW) but STILL locks M4 (920mW) without PACK-EXT. */
    halo_mock_inject_accessory(&hw, true, HALO_EXT_ACC_DAILY_MINI);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M2A_A1_BLE2M, &app.bat, &perr) == HALO_OK);
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M4_A1_AR_SHORT, &app.bat, &perr) != HALO_OK && perr == 1405);

    /* Attach PACK-EXT -> M4 unlocked and VSYS_OPT rail enabled on next poll. */
    halo_mock_inject_accessory(&hw, true, HALO_EXT_ACC_PACK_EXT_NECKBAND);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(halo_pwr_request_mode(&app.pwr, HALO_PMODE_M4_A1_AR_SHORT, &app.bat, &perr) == HALO_OK);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(hw.opt_rail_enabled == true);

    /* Skin spikes to 42.2C -> SHUTDOWN -> FAULT + drops to M0_A0_IDLE + cuts VSYS_OPT rail. */
    halo_mock_inject_skin_temp(&hw, 422, 415);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.pwr.thermal_state == HALO_THERM_SHUTDOWN);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_FAULT);
    EXPECT_TRUE(app.pwr.current_mode == HALO_PMODE_M0_A0_IDLE);
    EXPECT_TRUE(hw.opt_rail_enabled == false);

    /* Cool down to 36.0C -> automatic recovery to STANDBY. */
    halo_mock_inject_skin_temp(&hw, 360, 360);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    EXPECT_TRUE(app.pwr.thermal_state == HALO_THERM_NORMAL);
    EXPECT_TRUE(app.fsm.state == HALO_STATE_STANDBY);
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

    /* FI-07: OTA dual-bank write + commit + confirm happy path. */
    const uint8_t img[] = "ZYD-HALO-A0-FW-BIN";
    char img_sha[65];
    halo_sha256_hex(img, sizeof(img) - 1u, img_sha);
    char slot_out[16] = {0};
    EXPECT_TRUE(hw.hal.usbc.ota_begin(hw.hal.usbc.ctx, (uint32_t)(sizeof(img) - 1u), img_sha, slot_out, sizeof(slot_out)) == HALO_OK);
    EXPECT_TRUE(strcmp(slot_out, "ota_1") == 0);
    EXPECT_TRUE(hw.hal.usbc.ota_write_chunk(hw.hal.usbc.ctx, img, sizeof(img) - 1u) == HALO_OK);
    EXPECT_TRUE(hw.hal.usbc.ota_commit(hw.hal.usbc.ctx, img_sha) == HALO_OK);
    char active_slot[16] = {0};
    EXPECT_TRUE(hw.hal.usbc.ota_confirm_boot(hw.hal.usbc.ctx, active_slot, sizeof(active_slot)) == HALO_OK);
    EXPECT_TRUE(strcmp(active_slot, "ota_1") == 0);

    return 0;
}

int main(void) {
    RUN_TEST(test_sha256_and_hmac_kat);
    RUN_TEST(test_bsp_unfrozen_profiles_and_esp32_guard);
    RUN_TEST(test_event_queue_priority_and_bounds);
    RUN_TEST(test_scheduler_and_watchdog);
    RUN_TEST(test_fsm_lifecycle_and_fault_latch);
    RUN_TEST(test_4battery_hotswap_and_3p20v_hysteresis);
    RUN_TEST(test_thermal_governor_and_a1_power_gating);
    RUN_TEST(test_fault_injection_hw_prot_wet_i2c_and_ble_drop);

    printf("ALL C11 FIRMWARE CORE & FAULT INJECTION TESTS PASSED (%d/%d)\n", g_tests_passed, g_tests_run);
    return 0;
}
