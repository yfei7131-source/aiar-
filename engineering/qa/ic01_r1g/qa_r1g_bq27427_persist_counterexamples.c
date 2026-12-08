/*
 * ZYD HALO IC01-R1-G-01 Track 3 — Independent QA Adversarial C11 Counterexample Suite
 * Target: Fixed 02_FW @ 329b4a60ae3851d9345cb4744887153e38ed91ac (UNMODIFIED production C sources!)
 *
 * Proves 6 concrete, reproducible behavioral defects against TI BQ27427 SLUUCD5B & M02 power-loss boundaries:
 *   CE-FW-01: Stale pre-charge OCVTAKEN==1 (small/medium charge <=15% dSOC) skips SOFT_RESET & falsely promotes stale SOC to MEASURED!
 *   CE-FW-02: Stale pre-charge OCVTAKEN==1 (large charge >15% dSOC) skips SOFT_RESET & deadlocks permanently in STALE with runaway error counter!
 *   CE-FW-03: Realistic async SOFT_RESET (1000ms settling time, OCVTAKEN=0 initially) causes infinite 100ms reset storm (never converges)!
 *   CE-FW-04: SEALED / non-responding BQ27427 (OCVTAKEN stays 0) has zero retry cap, zero backoff, zero timeout!
 *   CE-FW-05: Real-time IRQ-triggered emergency shutdown (on_rt_safety_irq / on_hw_shed_n_irq) NEVER calls persist (neither RTC nor NV written)!
 *   CE-FW-06: Low-V (<3050mV) emergency skip after prior REC_CLEARED in NV silently masks power-loss crash (persist_power_loss_unrecorded==false)!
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
        hw->bq27427_volt_mv[b] = v_mv;
        hw->bq27427_curr_ma[b] = i_ma;
        hw->bq27427_flags[b] = flags;
        hw->bq27427_temp_0p1k[b] = 3031u;
    }
    hw->bq27427_soc_pct[0] = soc_r;
    hw->bq27427_soc_pct[1] = soc_l;
}

/* Realistic TI BQ27427 asynchronous SOFT_RESET (0x0042) I2C emulator */
typedef struct {
    halo_mock_hw_t *hw;
    uint32_t settle_delay_ms;  /* e.g. 1000 ms for realistic async OCV+resim; 0xFFFFFFFF for SEALED/ignored */
    bool sealed_ignore;
    bool reset_pending[2];
    uint64_t reset_start_ms[2];
    uint32_t soft_reset_writes[2];
    uint32_t completed_resets[2];
    uint8_t post_reset_soc[2];
} async_bq_ctx_t;

static halo_status_t async_bq_write(void *ctx, uint8_t bus_id, uint8_t addr, uint8_t reg, const uint8_t *data, size_t len) {
    async_bq_ctx_t *a = (async_bq_ctx_t *)ctx;
    if (addr == 0x55u && bus_id < 2u && reg == 0x00u && data && len >= 2u) {
        uint16_t subcmd = (uint16_t)((uint16_t)data[0] | ((uint16_t)data[1] << 8));
        if (subcmd == 0x0042u) {
            a->soft_reset_writes[bus_id]++;
            if (!a->sealed_ignore) {
                /* Realistic BQ27427: SOFT_RESET clears OCVTAKEN immediately and takes ~1000ms asynchronously!
                 * If host re-issues SOFT_RESET before completion, internal reset restarts! */
                a->hw->bq27427_flags[bus_id] &= (uint16_t)(~HALO_BQ27427_FLAG_OCVTAKEN);
                a->reset_pending[bus_id] = true;
                a->reset_start_ms[bus_id] = a->hw->now_ms;
            }
            return HALO_OK;
        }
    }
    return HALO_OK;
}

static halo_status_t async_bq_read(void *ctx, uint8_t bus_id, uint8_t addr, uint8_t reg, uint8_t *data_out, size_t len) {
    async_bq_ctx_t *a = (async_bq_ctx_t *)ctx;
    if (!data_out || len == 0u) return HALO_OK;
    memset(data_out, 0, len);
    if (addr == 0x55u && bus_id < 2u && len >= 2u) {
        if (a->reset_pending[bus_id] && !a->sealed_ignore &&
            (a->hw->now_ms - a->reset_start_ms[bus_id]) >= a->settle_delay_ms) {
            a->reset_pending[bus_id] = false;
            a->completed_resets[bus_id]++;
            a->hw->bq27427_flags[bus_id] |= HALO_BQ27427_FLAG_OCVTAKEN;
            a->hw->bq27427_soc_pct[bus_id] = a->post_reset_soc[bus_id];
        }
        uint16_t v = 0u;
        if (reg == 0x02u) v = a->hw->bq27427_temp_0p1k[bus_id];
        else if (reg == 0x04u) v = a->hw->bq27427_volt_mv[bus_id];
        else if (reg == 0x06u) v = a->hw->bq27427_flags[bus_id];
        else if (reg == 0x10u) v = (uint16_t)a->hw->bq27427_curr_ma[bus_id];
        else if (reg == 0x1Cu) v = a->hw->bq27427_soc_pct[bus_id];
        data_out[0] = (uint8_t)(v & 0xFFu);
        data_out[1] = (uint8_t)((v >> 8) & 0xFFu);
    }
    return HALO_OK;
}

int main(void) {
    halo_board_config_t cfg;
    halo_bsp_get_candidate_ic01_r1d_config(&cfg, HALO_PACK_PACK142);

    int reproduced_count = 0;

    /* ---- CE-FW-01: Stale pre-charge OCVTAKEN==1 (12% charge delta <= 15% threshold) -> FALSE MEASURED PROMOTION ---- */
    {
        halo_mock_hw_t hw;
        halo_fw_app_t app;
        halo_mock_hw_init(&hw);
        halo_fw_app_init(&app, &cfg, &hw.hal, "ce-fw-01", "secret");

        /* Pre-charge state: rested at 50% SOC, OCVTAKEN==1 already set! */
        set_cells(&hw, 3800u, 0, 50u, 50u);
        setup_bq(&hw, 3800u, 0, 50u, 50u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN);
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);

        /* VBUS charge upstream of BQ27427: real cells charge from 3800mV (50%) -> 3875mV (~62% OCV),
         * while charge-blind BQ27427 sees 0mA -> retains stale SOC=50% AND stale pre-charge OCVTAKEN==1! */
        halo_mock_inject_usbc(&hw, true, 500u);
        set_cells(&hw, 3875u, 0, 50u, 50u);
        setup_bq(&hw, 3875u, 0, 50u, 50u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN);
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);

        /* Unplug VBUS and relax 61s at -4mA/bank */
        halo_mock_inject_usbc(&hw, false, 0u);
        set_cells(&hw, 3875u, -2, 50u, 50u);
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);
        halo_mock_hw_advance_ms(&hw, 61000u);
        halo_fw_app_step(&app);

        bool bug = (hw.bq27427_soft_reset_count[0] == 0u &&
                    hw.bq27427_soft_reset_count[1] == 0u &&
                    app.bat.ocv_resync_pending == false &&
                    app.bat.soc_provenance == HALO_SOC_PROV_MEASURED &&
                    app.bat.aggregate_soc_pct == 50u);
        printf("CE-FW-01_STALE_OCVTAKEN_FALSE_MEASURED: reproduced=%d sr0=%u sr1=%u pending=%d prov=%s soc_pct=%u adc_ocv_soc=%u\n",
               bug ? 1 : 0, hw.bq27427_soft_reset_count[0], hw.bq27427_soft_reset_count[1],
               app.bat.ocv_resync_pending ? 1 : 0, halo_bat_soc_provenance_name(app.bat.soc_provenance),
               app.bat.aggregate_soc_pct, halo_bat_adc_ocv_mv_to_soc(3875u));
        if (bug) reproduced_count++;
    }

    /* ---- CE-FW-02: Stale pre-charge OCVTAKEN==1 (large charge >15% dSOC) -> PERMANENT STALE DEADLOCK ---- */
    {
        halo_mock_hw_t hw;
        halo_fw_app_t app;
        halo_mock_hw_init(&hw);
        halo_fw_app_init(&app, &cfg, &hw.hal, "ce-fw-02", "secret");

        /* Charge from 40% to 95% (4140mV) while charge-blind BQ27427 retains stale 40% & stale OCVTAKEN==1 */
        halo_mock_inject_usbc(&hw, true, 500u);
        set_cells(&hw, 4140u, 0, 40u, 40u);
        setup_bq(&hw, 4140u, 0, 40u, 40u, HALO_BQ27427_FLAG_BAT_DET | HALO_BQ27427_FLAG_OCVTAKEN);
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);

        halo_mock_inject_usbc(&hw, false, 0u);
        set_cells(&hw, 4140u, -2, 40u, 40u);
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);
        halo_mock_hw_advance_ms(&hw, 61000u);

        for (int t = 0; t < 20; ++t) {
            halo_fw_app_step(&app);
            halo_mock_hw_advance_ms(&hw, 100u);
        }

        bool bug = (hw.bq27427_soft_reset_count[0] == 0u &&
                    hw.bq27427_soft_reset_count[1] == 0u &&
                    app.bat.ocv_resync_pending == true &&
                    app.bat.soc_provenance == HALO_SOC_PROV_STALE &&
                    app.bat.ocv_resync_error_count == 20u);
        printf("CE-FW-02_STALE_OCVTAKEN_DEADLOCK: reproduced=%d sr0=%u sr1=%u pending=%d prov=%s err_cnt=%u\n",
               bug ? 1 : 0, hw.bq27427_soft_reset_count[0], hw.bq27427_soft_reset_count[1],
               app.bat.ocv_resync_pending ? 1 : 0, halo_bat_soc_provenance_name(app.bat.soc_provenance),
               app.bat.ocv_resync_error_count);
        if (bug) reproduced_count++;
    }

    /* ---- CE-FW-03: Realistic Async SOFT_RESET (1000ms settle) -> INFINITE 100ms RESET STORM ---- */
    {
        halo_mock_hw_t hw;
        halo_fw_app_t app;
        halo_mock_hw_init(&hw);
        async_bq_ctx_t actx;
        memset(&actx, 0, sizeof(actx));
        actx.hw = &hw;
        actx.settle_delay_ms = 1000u; /* 1.0 s realistic BQ27427 SOFT_RESET + OCV settle time */
        actx.sealed_ignore = false;
        actx.post_reset_soc[0] = 95u;
        actx.post_reset_soc[1] = 95u;
        hw.hal.i2c.ctx = &actx;
        hw.hal.i2c.write_reg = async_bq_write;
        hw.hal.i2c.read_reg = async_bq_read;

        halo_fw_app_init(&app, &cfg, &hw.hal, "ce-fw-03", "secret");
        halo_mock_inject_usbc(&hw, true, 500u);
        set_cells(&hw, 4140u, 0, 45u, 45u);
        setup_bq(&hw, 4140u, 0, 45u, 45u, HALO_BQ27427_FLAG_BAT_DET); /* OCVTAKEN=0 */
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);

        halo_mock_inject_usbc(&hw, false, 0u);
        set_cells(&hw, 4140u, -2, 45u, 45u);
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);
        halo_mock_hw_advance_ms(&hw, 61000u);

        /* Run 30 periodic scheduler ticks (3.0 seconds = 3x settle_delay_ms!) */
        for (int t = 0; t < 30; ++t) {
            halo_fw_app_step(&app);
            halo_mock_hw_advance_ms(&hw, 100u);
        }

        bool bug = (actx.soft_reset_writes[0] == 30u &&
                    actx.soft_reset_writes[1] == 30u &&
                    actx.completed_resets[0] == 0u &&
                    actx.completed_resets[1] == 0u &&
                    app.bat.ocv_resync_pending == true &&
                    app.bat.ocv_resync_error_count == 30u &&
                    app.bat.soc_provenance == HALO_SOC_PROV_INVALID);
        printf("CE-FW-03_ASYNC_SOFT_RESET_STORM: reproduced=%d sr_writes=%u/%u completed=%u/%u pending=%d prov=%s err_cnt=%u\n",
               bug ? 1 : 0, actx.soft_reset_writes[0], actx.soft_reset_writes[1],
               actx.completed_resets[0], actx.completed_resets[1],
               app.bat.ocv_resync_pending ? 1 : 0, halo_bat_soc_provenance_name(app.bat.soc_provenance),
               app.bat.ocv_resync_error_count);
        if (bug) reproduced_count++;
    }

    /* ---- CE-FW-04: SEALED / Unresponsive Gauge -> ZERO RETRY CAP / ZERO TIMEOUT ---- */
    {
        halo_mock_hw_t hw;
        halo_fw_app_t app;
        halo_mock_hw_init(&hw);
        async_bq_ctx_t actx;
        memset(&actx, 0, sizeof(actx));
        actx.hw = &hw;
        actx.settle_delay_ms = 1000u;
        actx.sealed_ignore = true; /* Gauge SEALED: ignores 0x0042 per TI SLUUCD5B */
        hw.hal.i2c.ctx = &actx;
        hw.hal.i2c.write_reg = async_bq_write;
        hw.hal.i2c.read_reg = async_bq_read;

        halo_fw_app_init(&app, &cfg, &hw.hal, "ce-fw-04", "secret");
        halo_mock_inject_usbc(&hw, true, 500u);
        set_cells(&hw, 4140u, 0, 45u, 45u);
        setup_bq(&hw, 4140u, 0, 45u, 45u, HALO_BQ27427_FLAG_BAT_DET);
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);

        halo_mock_inject_usbc(&hw, false, 0u);
        set_cells(&hw, 4140u, -2, 45u, 45u);
        halo_mock_hw_advance_ms(&hw, 100u);
        halo_fw_app_step(&app);
        halo_mock_hw_advance_ms(&hw, 61000u);

        for (int t = 0; t < 20; ++t) {
            halo_fw_app_step(&app);
            halo_mock_hw_advance_ms(&hw, 100u);
        }

        bool bug = (actx.soft_reset_writes[0] == 20u && actx.soft_reset_writes[1] == 20u &&
                    app.bat.ocv_resync_error_count == 20u);
        printf("CE-FW-04_SEALED_UNBOUNDED_RETRY: reproduced=%d sr_writes=%u/%u err_cnt=%u\n",
               bug ? 1 : 0, actx.soft_reset_writes[0], actx.soft_reset_writes[1], app.bat.ocv_resync_error_count);
        if (bug) reproduced_count++;
    }

    /* ---- CE-FW-05: Real-Time IRQ Emergency Shutdown NEVER Persists to RTC or NV! ---- */
    {
        halo_mock_hw_t hw;
        halo_fw_app_t app;
        halo_mock_hw_init(&hw);
        halo_fw_app_init(&app, &cfg, &hw.hal, "ce-fw-05", "secret");

        /* Drop to 1 healthy cell + trigger wet/RT IRQ (primary real-time safety entry!) at 3150mV (>=3050mV) */
        halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3150u, 12u, 290, HALO_HW_PROT_NONE);
        halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
        halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
        halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
        halo_mock_inject_wet_cutoff(&hw, true, true);

        /* Primary real-time path: on_rt_safety_irq enters EMERGENCY_SHUTDOWN immediately */
        halo_fw_app_on_rt_safety_irq(&app, false, false, true);

        /* Even after 5 subsequent 100ms scheduler polls, was_emerg was already true -> persist NEVER called! */
        for (int t = 0; t < 5; ++t) {
            halo_mock_hw_advance_ms(&hw, 100u);
            halo_fw_app_step(&app);
        }

        bool emerg_active = app.pwr.emergency_shutdown_initiated && (app.bat.shed_state == HALO_SHED_STATE_EMERGENCY_SHUTDOWN);
        bool persisted_anywhere = hw.mock_rtc_present || hw.mock_nv_present[0] || hw.mock_nv_present[1];

        /* Simulate WDT reset -> check if lockout restored! */
        halo_mock_inject_wet_cutoff(&hw, false, false);
        set_cells(&hw, 3900u, -2, 80u, 80u);
        halo_mock_hw_simulate_reset(&hw, HALO_RESET_WDT);
        halo_fw_app_init(&app, &cfg, &hw.hal, "ce-fw-05", "secret");

        bool bug = (emerg_active && !persisted_anywhere && !app.persist_emerg_restored &&
                    app.bat.shed_state == HALO_SHED_STATE_NORMAL);
        printf("CE-FW-05_RT_IRQ_EMERGENCY_NEVER_PERSISTED: reproduced=%d emerg_was=%d persisted=%d restored=%d post_boot_state=%d\n",
               bug ? 1 : 0, emerg_active ? 1 : 0, persisted_anywhere ? 1 : 0,
               app.persist_emerg_restored ? 1 : 0, (int)app.bat.shed_state);
        if (bug) reproduced_count++;
    }

    /* ---- CE-FW-06: Low-V (<3050mV) Emergency Crash After Prior REC_CLEARED Masks Power-Loss! ---- */
    {
        halo_mock_hw_t hw;
        halo_fw_app_t app;
        halo_mock_hw_init(&hw);
        halo_fw_app_init(&app, &cfg, &hw.hal, "ce-fw-06", "secret");

        /* Step 1: Prior historical emergency -> safe recovery -> writes REC_CLEARED (seq=2) into NV slot! */
        halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3150u, 8u, 290, HALO_HW_PROT_NONE);
        halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
        halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
        halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
        halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

        /* Recover via VBUS so REC_CLEARED is committed to NV Flash */
        halo_mock_inject_usbc(&hw, true, 500u);
        set_cells(&hw, 3900u, 0, 80u, 80u);
        halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
        halo_mock_hw_advance_ms(&hw, 600u); halo_fw_app_step(&app);
        halo_mock_inject_usbc(&hw, false, 0u);
        halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);

        /* Step 2: New real 1-cell emergency crash at vsys=3020mV (<3050mV NV safe gate!) ->
         * RTC gets seq=N EMERG_ACTIVE, NV Flash write is SKIPPED (old REC_CLEARED remains in NV!). */
        halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_BASE, true, 3020u, 4u, 290, HALO_HW_PROT_NONE);
        halo_mock_inject_cell(&hw, HALO_CELL_RIGHT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
        halo_mock_inject_cell(&hw, HALO_CELL_LEFT_BASE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
        halo_mock_inject_cell(&hw, HALO_CELL_LEFT_DETACHABLE, false, 0u, 0u, 250, HALO_HW_PROT_NONE);
        halo_mock_hw_advance_ms(&hw, 100u); halo_fw_app_step(&app);
        bool nv_skipped = app.persist_nv_write_degraded;

        /* Step 3: Complete power loss (VDD=0V wipes RTC) + cells rebound open-circuit on reboot */
        halo_mock_hw_simulate_reset(&hw, HALO_RESET_POWER_LOSS);
        set_cells(&hw, 3480u, -2, 20u, 20u);
        halo_fw_app_init(&app, &cfg, &hw.hal, "ce-fw-06", "secret");

        bool bug = (nv_skipped &&
                    app.persist_restored_from_nv == true &&
                    app.persist_power_loss_unrecorded == false &&
                    app.persist_emerg_restored == false &&
                    app.bat.shed_state == HALO_SHED_STATE_NORMAL);
        printf("CE-FW-06_LOWV_POWERLOSS_MASKED_BY_PRIOR_CLEAR: reproduced=%d nv_skipped=%d restored_nv=%d unrecorded_flag=%d emerg_restored=%d state=%d\n",
               bug ? 1 : 0, nv_skipped ? 1 : 0, app.persist_restored_from_nv ? 1 : 0,
               app.persist_power_loss_unrecorded ? 1 : 0, app.persist_emerg_restored ? 1 : 0,
               (int)app.bat.shed_state);
        if (bug) reproduced_count++;
    }

    printf("QA_R1G_TRACK3_COUNTEREXAMPLES_REPRODUCED: %d/6\n", reproduced_count);
    return (reproduced_count == 6) ? 0 : 1;
}
