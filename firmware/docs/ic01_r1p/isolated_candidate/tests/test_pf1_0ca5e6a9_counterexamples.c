/*
 * IC01-R1-P (PF1) Counterexample Reproduction Against UNMODIFIED Fixed 0ca5e6a9 Firmware
 *
 * Proves five real, source-reachable GAP-R1O-02 / persistence safety defects in unmodified
 * 0ca5e6a9:firmware/src/core/fw_app.c (Blob 692817ccd7fe08f419eca0bf096740ee151defe9):
 *   CE-R1P-01: Single RB cell @ 3120 mV (>=3050 mV, no USB) triggers NV Flash write (brownout hazard!)
 *   CE-R1P-02: Clear path (!active) bypasses ALL power/cell/HW checks and writes NV at 0 cells / 0 mV!
 *   CE-R1P-03: Unsafe USB (0 mA, 0 cells, 0 mV, wet fault active!) triggers NV write AND falsely clears
 *              persisted emergency lockout!
 *   CE-R1P-04: 2-cell degraded @ 3120 mV with HW_SHED_N active & unknown telemetry still writes NV!
 *   CE-R1P-05: Premature persist_nv_flush_pending=false clear on failure/deferral AND U2_INT_N IRQ writes NV!
 *
 * NOTE: Host mock exercises logic ONLY; does NOT simulate physical Flash brownout or EVT board.
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/fw_app.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdio.h>

static int g_ce_reproduced = 0;
static int g_ce_failed = 0;

#define CE_ASSERT(cond, msg) do { \
    if (!(cond)) { \
        fprintf(stderr, "  [UNEXPECTED] %s (line %d): %s\n", __func__, __LINE__, (msg)); \
        return 1; \
    } \
} while (0)

#define RUN_CE(fn) do { \
    int rc = fn(); \
    if (rc == 0) { \
        printf("[REPRODUCED] %s\n", #fn); \
        g_ce_reproduced++; \
    } else { \
        printf("[NOT_REPRODUCED] %s\n", #fn); \
        g_ce_failed++; \
    } \
} while (0)

static void set_one_cell(halo_mock_hw_t *hw, uint16_t mv) {
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_BASE, true, mv, 8u, 290, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
}

static void set_zero_cells(halo_mock_hw_t *hw) {
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        halo_mock_inject_cell(hw, (halo_cell_slot_t)i, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    }
}

/* CE-R1P-01: Single cell @ 3120 mV (RB I_CL=38.1 mA, 264 uF) -> unmodified 0ca5e6a9 writes NV Flash! */
static int ce_r1p_01_single_cell_3120mv_writes_nv(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-01", "secret") == HALO_OK, "init");

    set_one_cell(&hw, 3120u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);

    printf("    0ca5e6a9 observed: healthy_cells=%u vsys=%umV usbc=%d nv_writes=%u\n",
           (unsigned)app.bat.active_healthy_cell_count, (unsigned)app.bat.vsys_mv,
           (int)app.bat.usbc_power_present, (unsigned)hw.mock_nv_write_count);
    CE_ASSERT(app.bat.active_healthy_cell_count == 1u, "1 cell");
    CE_ASSERT(!app.bat.usbc_power_present, "no USB");
    CE_ASSERT(hw.mock_nv_write_count >= 1u, "expected bug: 0ca5e6a9 wrote NV on 1-cell 3120mV!");
    return 0;
}

/* CE-R1P-02: Clear path (!active) writes NV Flash even at 0 cells, 0 mV, no USB! */
static int ce_r1p_02_clear_path_writes_nv_with_zero_power(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-02", "secret") == HALO_OK, "init");

    set_zero_cells(&hw);
    halo_mock_inject_usbc(&hw, false, 0u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    uint32_t before = hw.mock_nv_write_count;

    (void)halo_fw_app_persist_emergency_state(&app, false, 0u);
    printf("    0ca5e6a9 observed: healthy_cells=%u vsys=%umV usbc=%d nv_writes_delta=%u\n",
           (unsigned)app.bat.active_healthy_cell_count, (unsigned)app.bat.vsys_mv,
           (int)app.bat.usbc_power_present, (unsigned)(hw.mock_nv_write_count - before));
    CE_ASSERT(app.bat.active_healthy_cell_count == 0u && app.bat.vsys_mv == 0u, "0 cells / 0 mV");
    CE_ASSERT(hw.mock_nv_write_count > before, "expected bug: 0ca5e6a9 !active bypassed all power checks!");
    return 0;
}

/* CE-R1P-03: Unsafe USB (0 mA, 0 cells, wet fault active!) writes NV AND falsely clears persisted lockout! */
static int ce_r1p_03_unsafe_usb_wet_bypass_and_false_clear(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-03", "secret") == HALO_OK, "init");

    /* Establish persisted emergency lockout via 1-cell emergency + WDT reset */
    set_one_cell(&hw, 3150u);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    halo_mock_hw_simulate_reset(&hw, HALO_RESET_WDT);

    /* Now inject UNSAFE USB (0 mA, 0 cells, 0 mV) PLUS active WET fault on boot! */
    set_zero_cells(&hw);
    halo_mock_inject_wet_cutoff(&hw, true, true);
    halo_mock_inject_usbc(&hw, true, 0u); /* attached & 5v flag true, but max_current_ma == 0! */
    uint32_t before = hw.mock_nv_write_count;

    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-03-boot", "secret") == HALO_OK, "re-init");
    printf("    0ca5e6a9 observed: wet=%d usbc_ma=%u cells=%u shed_state=%s restored=%d nv_delta=%u\n",
           (int)(app.bat.wet_cutoff_left || app.bat.wet_cutoff_right),
           (unsigned)hw.usbc.max_current_ma, (unsigned)app.bat.active_healthy_cell_count,
           halo_bat_shed_state_name(app.bat.shed_state), (int)app.persist_emerg_restored,
           (unsigned)(hw.mock_nv_write_count - before));
    CE_ASSERT(hw.mock_nv_write_count > before, "expected bug: 0ca5e6a9 wrote NV under 0mA wet USB!");
    CE_ASSERT(!app.persist_emerg_restored, "expected bug: 0ca5e6a9 falsely cleared persist_emerg_restored under wet 0mA USB!");
    return 0;
}

/* CE-R1P-04: 2 base cells @ 3120 mV + HW_SHED_N active + unknown telemetry still writes NV! */
static int ce_r1p_04_two_cell_uv_hwshed_unknown_writes_nv(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-04", "secret") == HALO_OK, "init");

    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3120u, 8u, 290, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, true, 3120u, 8u, 290, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell_observability(&hw, HALO_CELL_LEFT_BASE, HALO_MEAS_UNAVAILABLE, HALO_CELL_VALID_NONE, false, HALO_CHG_UNKNOWN);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    uint32_t before = hw.mock_nv_write_count;

    (void)halo_fw_app_persist_emergency_state(&app, true, HALO_RT_TRIG_HW_SHED_N_IRQ);
    printf("    0ca5e6a9 observed: cells=%u vsys=%umV hw_shed=%d unk_mask=0x%02x nv_delta=%u\n",
           (unsigned)app.bat.active_healthy_cell_count, (unsigned)app.bat.vsys_mv,
           (int)app.bat.hw_shed_n_asserted, (unsigned)app.bat.unknown_channel_mask,
           (unsigned)(hw.mock_nv_write_count - before));
    CE_ASSERT(hw.mock_nv_write_count > before, "expected bug: 0ca5e6a9 wrote NV under 2-cell UV+HW_SHED_N+unknown!");
    return 0;
}

/* CE-R1P-05: Premature persist_nv_flush_pending=false clear on failure/deferral AND U2_INT_N IRQ writes NV! */
static int ce_r1p_05_premature_pending_clear_and_u2_irq_nv_write(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-05", "secret") == HALO_OK, "init");

    /* Part A: ISR latches pending, then NV write fails -> 0ca5e6a9 ALREADY cleared persist_nv_flush_pending! */
    set_one_cell(&hw, 3150u);
    halo_mock_hw_advance_ms(&hw, 100u);
    hw.mock_nv_write_fail = true;
    halo_fw_app_on_rt_safety_irq(&app, false, false, true);
    CE_ASSERT(app.persist_nv_flush_pending == true, "pending set in ISR");
    (void)halo_fw_app_flush_pending_persistence(&app);
    printf("    0ca5e6a9 Part A: after failed flush, persist_nv_flush_pending=%d write_errs=%u\n",
           (int)app.persist_nv_flush_pending, (unsigned)app.persist_write_error_count);
    CE_ASSERT(app.persist_nv_flush_pending == false, "expected bug: 0ca5e6a9 cleared pending before write succeeded!");

    /* Part B: U2_INT_N IRQ does not set in_isr_context -> writes NV directly inside IRQ handler! */
    halo_mock_hw_init(&hw);
    CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ce-05-u2", "secret") == HALO_OK, "init2");
    set_one_cell(&hw, 3150u);
    uint32_t before = hw.mock_nv_write_count;
    halo_fw_app_on_u2_int_n_irq(&app);
    printf("    0ca5e6a9 Part B: U2_INT_N IRQ nv_writes_delta=%u\n", (unsigned)(hw.mock_nv_write_count - before));
    CE_ASSERT(hw.mock_nv_write_count > before, "expected bug: 0ca5e6a9 wrote NV inside U2_INT_N IRQ!");
    return 0;
}

int main(void) {
    printf("=== IC01-R1-P PF1 Counterexample Suite on UNMODIFIED 0ca5e6a9 ===\n");
    RUN_CE(ce_r1p_01_single_cell_3120mv_writes_nv);
    RUN_CE(ce_r1p_02_clear_path_writes_nv_with_zero_power);
    RUN_CE(ce_r1p_03_unsafe_usb_wet_bypass_and_false_clear);
    RUN_CE(ce_r1p_04_two_cell_uv_hwshed_unknown_writes_nv);
    RUN_CE(ce_r1p_05_premature_pending_clear_and_u2_irq_nv_write);
    printf("=== SUMMARY: %d/5 real 0ca5e6a9 counterexamples reproduced, %d unexpected ===\n",
           g_ce_reproduced, g_ce_failed);
    return (g_ce_failed == 0 && g_ce_reproduced == 5) ? 0 : 1;
}
