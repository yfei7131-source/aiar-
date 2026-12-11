/*
 * IC01-R1-Q (QF2 / GAP-R1P-OTA-01) Read-Only OTA Flash Write Bypass Counterexamples
 * Compiled against UNMODIFIED fixed production 0ca5e6a9 (dfu_mgr.c + battery_mgr.c)!
 * ZERO modifications made to production OTA/DFU code — boundary research & evidence ONLY.
 *
 * Reproduces 5 real OTA Flash write admission bypasses in fixed 0ca5e6a9:
 *   CE-OTA-01: Single base cell (RB @ 3600 mV, SOC=40%) passes halo_bat_is_safe_for_ota() & halo_dfu_prepare()!
 *   CE-OTA-02: Unsafe 0 mA / 0-cell / 0 mV USB passes halo_bat_is_safe_for_ota() & halo_dfu_prepare()!
 *   CE-OTA-03: Active HW_SHED_N (GPIO35 LOW) & EMERGENCY_SHUTDOWN still pass halo_dfu_prepare()!
 *   CE-OTA-04: Mid-OTA power drop to 1 cell @ 3120 mV + WET fault still executes halo_dfu_write_chunk()!
 *   CE-OTA-05: halo_dfu_commit() & halo_dfu_confirm_boot() execute Flash otadata writes with ZERO power/safety
 *              check, and halo_dfu_confirm_boot() ignores HAL return errors!
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/dfu_mgr.h"
#include "halo/core/fw_app.h"
#include "halo/drivers/mock/hal_mock.h"
#include "halo/core/sha256_hmac.h"
#include <stdio.h>
#include <string.h>

static int g_repro = 0;
static int g_miss = 0;

#define OTA_CE_ASSERT(cond, msg) do { \
    if (!(cond)) { \
        fprintf(stderr, "  [UNEXPECTED] %s:%d: %s\n", __func__, __LINE__, (msg)); \
        return 1; \
    } \
} while (0)

#define RUN_OTA_CE(fn) do { \
    int rc = fn(); \
    if (rc == 0) { printf("[REPRODUCED] %s\n", #fn); g_repro++; } \
    else { printf("[NOT_REPRODUCED] %s\n", #fn); g_miss++; } \
} while (0)

static halo_status_t fail_ota_confirm(void *ctx, char *slot_out, size_t cap) {
    (void)ctx; (void)slot_out; (void)cap;
    return HALO_ERR_IO;
}

static void set_one_base_cell(halo_mock_hw_t *hw, uint16_t mv, uint8_t soc) {
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_BASE, true, mv, soc, 300, HALO_HW_PROT_NONE);
    halo_mock_inject_cell_observability(hw, HALO_CELL_RIGHT_BASE, HALO_MEAS_MEASURED, HALO_CELL_VALID_ALL, true, HALO_CHG_IDLE);
    halo_mock_inject_cell(hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    halo_mock_inject_cell(hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
}

/* CE-OTA-01: 1 single base cell @ 3600 mV (SOC=40%, EMERGENCY_SHUTDOWN!) passes halo_dfu_prepare()! */
static int ce_ota_01_single_cell_emergency_passes_prepare(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_dfu_mgr_t dfu;
    int perr = 0;
    const uint8_t img[16] = "halo_ota_test_01";
    char sha[65];
    halo_sha256_hex(img, sizeof(img), sha);

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    set_one_base_cell(&hw, 3600u, 40u);
    OTA_CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ota-01", "secret") == HALO_OK, "init");
    halo_dfu_init(&dfu, &cfg);

    halo_status_t st = halo_dfu_prepare(&dfu, &cfg, &hw.hal, &app.bat, &app.pwr, 1u, 1u,
                                        "1.0.1", "wifi_media", (uint32_t)sizeof(img), sha, &perr);
    printf("    0ca5e6a9 observed: cells=%u shed_state=%s is_safe_for_ota=%d prepare_rc=%d ota_active=%d\n",
           (unsigned)app.bat.active_healthy_cell_count, halo_bat_shed_state_name(app.bat.shed_state),
           (int)halo_bat_is_safe_for_ota(&app.bat), (int)st, (int)hw.ota_active);
    OTA_CE_ASSERT(app.bat.active_healthy_cell_count == 1u && app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN, "1c emerg");
    OTA_CE_ASSERT(st == HALO_OK && hw.ota_active, "expected bypass: 1-cell emergency passed halo_dfu_prepare!");
    return 0;
}

/* CE-OTA-02: 0 cells, 0 mV, unsafe 0 mA USB passes halo_dfu_prepare()! */
static int ce_ota_02_zero_cell_zero_ma_usb_passes_prepare(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_dfu_mgr_t dfu;
    int perr = 0;
    const uint8_t img[16] = "halo_ota_test_02";
    char sha[65];
    halo_sha256_hex(img, sizeof(img), sha);

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    for (int i = 0; i < HALO_CELL_COUNT; ++i) {
        halo_mock_inject_cell(&hw, (halo_cell_slot_t)i, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
    }
    halo_mock_inject_usbc(&hw, true, 0u); /* 0 mA unsafe USB! */
    OTA_CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ota-02", "secret") == HALO_OK, "init");
    halo_dfu_init(&dfu, &cfg);

    halo_status_t st = halo_dfu_prepare(&dfu, &cfg, &hw.hal, &app.bat, &app.pwr, 1u, 2u,
                                        "1.0.1", "usbc_maintenance", (uint32_t)sizeof(img), sha, &perr);
    printf("    0ca5e6a9 observed: cells=%u vsys=%umV usbc_ma=%u prepare_rc=%d ota_active=%d\n",
           (unsigned)app.bat.active_healthy_cell_count, (unsigned)app.bat.vsys_mv,
           (unsigned)hw.usbc.max_current_ma, (int)st, (int)hw.ota_active);
    OTA_CE_ASSERT(app.bat.active_healthy_cell_count == 0u && app.bat.vsys_mv == 0u && hw.usbc.max_current_ma == 0u, "0c 0mA");
    OTA_CE_ASSERT(st == HALO_OK && hw.ota_active, "expected bypass: 0-cell 0 mA USB passed halo_dfu_prepare!");
    return 0;
}

/* CE-OTA-03: Active HW_SHED_N (GPIO35 LOW) still passes halo_dfu_prepare()! */
static int ce_ota_03_hw_shed_active_passes_prepare(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_dfu_mgr_t dfu;
    int perr = 0;
    const uint8_t img[16] = "halo_ota_test_03";
    char sha[65];
    halo_sha256_hex(img, sizeof(img), sha);

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    OTA_CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ota-03", "secret") == HALO_OK, "init");
    halo_fw_app_on_hw_shed_n_irq(&app, true);
    halo_dfu_init(&dfu, &cfg);

    halo_status_t st = halo_dfu_prepare(&dfu, &cfg, &hw.hal, &app.bat, &app.pwr, 1u, 3u,
                                        "1.0.1", "wifi_media", (uint32_t)sizeof(img), sha, &perr);
    printf("    0ca5e6a9 observed: hw_shed_n=%d shed_state=%s prepare_rc=%d\n",
           (int)app.bat.hw_shed_n_asserted, halo_bat_shed_state_name(app.bat.shed_state), (int)st);
    OTA_CE_ASSERT(app.bat.hw_shed_n_asserted && st == HALO_OK, "expected bypass: HW_SHED_N active passed prepare!");
    return 0;
}

/* CE-OTA-04: Mid-OTA power collapse (4 cells -> 1 cell @ 3120 mV + WET fault) still writes Flash chunks! */
static int ce_ota_04_mid_ota_collapse_and_wet_still_writes_chunks(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_dfu_mgr_t dfu;
    int perr = 0;
    const uint8_t img[16] = "halo_ota_test_04";
    char sha[65];
    halo_sha256_hex(img, sizeof(img), sha);

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    OTA_CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ota-04", "secret") == HALO_OK, "init");
    halo_dfu_init(&dfu, &cfg);
    OTA_CE_ASSERT(halo_dfu_prepare(&dfu, &cfg, &hw.hal, &app.bat, &app.pwr, 1u, 4u,
                                   "1.0.1", "wifi_media", (uint32_t)sizeof(img), sha, &perr) == HALO_OK, "prep");

    /* Drop to 1 cell @ 3120 mV + WET cutoff MID-TRANSFER! */
    set_one_base_cell(&hw, 3120u, 8u);
    halo_mock_inject_wet_cutoff(&hw, true, true);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);

    /* halo_dfu_write_chunk has NO bm/pm parameter -> writes Flash right into 1-cell wet emergency! */
    halo_status_t wst = halo_dfu_write_chunk(&dfu, &hw.hal, dfu.session_id, 0u, 0u, img, sizeof(img), &perr);
    printf("    0ca5e6a9 observed: wet=%d cells=%u vsys=%umV write_chunk_rc=%d written_bytes=%u\n",
           (int)app.bat.wet_cutoff_left, (unsigned)app.bat.active_healthy_cell_count,
           (unsigned)app.bat.vsys_mv, (int)wst, (unsigned)hw.ota_written_bytes);
    OTA_CE_ASSERT(wst == HALO_OK && hw.ota_written_bytes == sizeof(img),
                  "expected bypass: mid-OTA write_chunk succeeded under wet 1-cell 3120mV!");
    return 0;
}

/* CE-OTA-05: halo_dfu_commit() commits otadata under wet 1-cell emergency AND halo_dfu_confirm_boot()
 *            ignores HALO_ERR_IO from ota_confirm_boot() while reporting HALO_OK & IDLE! */
static int ce_ota_05_commit_and_confirm_boot_no_gate_and_ignored_io_error(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;
    halo_dfu_mgr_t dfu;
    int perr = 0;
    const uint8_t img[16] = "halo_ota_test_05";
    char sha[65];
    halo_sha256_hex(img, sizeof(img), sha);

    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);
    halo_mock_hw_init(&hw);
    OTA_CE_ASSERT(halo_fw_app_init(&app, &cfg, &hw.hal, "ota-05", "secret") == HALO_OK, "init");
    halo_dfu_init(&dfu, &cfg);
    OTA_CE_ASSERT(halo_dfu_prepare(&dfu, &cfg, &hw.hal, &app.bat, &app.pwr, 1u, 5u,
                                   "1.0.1", "wifi_media", (uint32_t)sizeof(img), sha, &perr) == HALO_OK, "prep");
    OTA_CE_ASSERT(halo_dfu_write_chunk(&dfu, &hw.hal, dfu.session_id, 0u, 0u, img, sizeof(img), &perr) == HALO_OK, "chunk");

    /* Crash to wet 1-cell @ 3050 mV before commit & confirm_boot */
    set_one_base_cell(&hw, 3050u, 5u);
    halo_mock_inject_wet_cutoff(&hw, true, true);
    halo_mock_hw_advance_ms(&hw, 100u);
    halo_fw_app_step(&app);

    halo_status_t cst = halo_dfu_commit(&dfu, &hw.hal, dfu.session_id, sha, &perr);
    hw.hal.usbc.ota_confirm_boot = fail_ota_confirm; /* Inject HALO_ERR_IO on otadata confirm! */
    char slot_out[16] = {0};
    halo_status_t b_st = halo_dfu_confirm_boot(&dfu, &hw.hal, slot_out, sizeof(slot_out));
    printf("    0ca5e6a9 observed: commit_under_wet1c_rc=%d confirm_with_io_err_rc=%d dfu_state=%s\n",
           (int)cst, (int)b_st, halo_dfu_state_name(dfu.state));
    OTA_CE_ASSERT(cst == HALO_OK, "expected bypass: commit wrote otadata under wet 1-cell emergency!");
    OTA_CE_ASSERT(b_st == HALO_OK && dfu.state == HALO_DFU_IDLE,
                  "expected bypass: confirm_boot ignored HALO_ERR_IO and reported OK/IDLE!");
    return 0;
}

int main(void) {
    printf("=== IC01-R1-Q QF2 (GAP-R1P-OTA-01) Read-Only Counterexamples on UNMODIFIED 0ca5e6a9 ===\n");
    RUN_OTA_CE(ce_ota_01_single_cell_emergency_passes_prepare);
    RUN_OTA_CE(ce_ota_02_zero_cell_zero_ma_usb_passes_prepare);
    RUN_OTA_CE(ce_ota_03_hw_shed_active_passes_prepare);
    RUN_OTA_CE(ce_ota_04_mid_ota_collapse_and_wet_still_writes_chunks);
    RUN_OTA_CE(ce_ota_05_commit_and_confirm_boot_no_gate_and_ignored_io_error);
    printf("=== SUMMARY: %d/5 real GAP-R1P-OTA-01 bypasses reproduced (read-only audit), %d unexpected ===\n",
           g_repro, g_miss);
    return (g_miss == 0 && g_repro == 5) ? 0 : 1;
}
