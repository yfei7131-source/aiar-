#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-W-02 (W1) Read-Only Analytical Shed Latency & 00 R1-V Cross-Check Tool.

Reads strictly from pinned git commits inside the local repository:
- 00 R1-V (e118f40b874073976aa384b2448e64057e8580e0): V0_DERATE_SAFETY_BOUNDARY.json & V1_CAUSAL_AND_REPORT_EVIDENCE.json
- Production FW (0ca5e6a92f374685f47fc159b5b1de563b187904): esp32s3_hal_adapter.c, fw_app.c, power_mgr.c, sdkconfig.defaults.esp32s3fh4r2_r1d

Outputs deterministic cross-check numbers for W1_SHED_FEASIBILITY_MATRIX.json:
1. Exact 00 R1-V V0 shed-profile results (S0=4.0ms, S1=2.0ms, S2=1.0ms) for Route B & Route A at NOM_27C and WC_LOW_LIM_60C_ESR130.
2. Waveform-shape charge/energy equivalence between V0 linear-ramp profiles and real ESP32-S3 RF PA step-plateau load drops on C_bus = 264 uF.
3. Exact 00 R1-V V1 metallic 4-cycle Pogo bounce timing vs firmware ISR timescale proof.
4. Automated read-only static source inspection of 0ca5e6a9 confirming W1-CODE-01..W1-CODE-05.
5. Analytical ESP32-S3FH4R2 latency decomposition across 6 concurrency regimes vs 0.5 / 1.0 / 2.0 / 3.5 / 4.0 ms candidates.

EPISTEMIC BOUNDARY: THEORETICAL_WCET_BOUND + HOST_TIMING_MODEL ONLY. Physical EVT = NOT_RUN.
"""

import json
import subprocess
import sys
from pathlib import Path

MASTER_R1V = "e118f40b874073976aa384b2448e64057e8580e0"
PROD_FW = "0ca5e6a92f374685f47fc159b5b1de563b187904"

REPO_ROOT = Path(__file__).resolve().parents[4]


def git_read_text(commit: str, rel_path: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"{commit}:{rel_path}"],
        capture_output=True,
        check=True,
    )
    return res.stdout.decode("utf-8")


def main() -> int:
    print("=== ZYD HALO IC01-R1-W-02 (W1) READ-ONLY ANALYTICAL & V0/V1 CROSS-CHECK ===")
    print(f"Repo Root: {REPO_ROOT}")
    print(f"Pinned 00 R1-V Commit: {MASTER_R1V}")
    print(f"Pinned Prod FW Commit: {PROD_FW}")
    print("Epistemic Tag: THEORETICAL_WCET_BOUND + HOST_TIMING_MODEL (Physical EVT = NOT_RUN)\n")

    v0 = json.loads(
        git_read_text(
            MASTER_R1V,
            "engineering/master_r5_r6_r3/ic01_r1v_closure/V0_DERATE_SAFETY_BOUNDARY.json",
        )
    )
    v1 = json.loads(
        git_read_text(
            MASTER_R1V,
            "engineering/master_r5_r6_r3/ic01_r1v_closure/V1_CAUSAL_AND_REPORT_EVIDENCE.json",
        )
    )

    # 1. Exact 00 R1-V V0 shed-profile summary & waveform-shape charge-integral equivalence
    print("--- [1] 00 R1-V V0 SHED PROFILES & LINEAR-RAMP vs STEP-PLATEAU EQUIVALENCE ---")
    profiles = v0["part_c_derating_and_shed_control_boundary_sweep"]["shed_profiles_defined"]
    for pname, pinfo in profiles.items():
        t_isr = float(pinfo["t_isr_ms"])
        t_ramp = float(pinfo["t_ramp_ms"])
        t_tot = t_isr + t_ramp
        t_equiv_step = t_isr + 0.5 * t_ramp
        ratio_step_to_linear = t_tot / t_equiv_step
        print(
            f"  {pname}: t_isr={t_isr:.2f}ms, t_ramp={t_ramp:.2f}ms, t_total={t_tot:.2f}ms | "
            f"linear_ramp_equiv_full_hold={t_equiv_step:.3f}ms | "
            f"real_step_plateau_at_t_total_draws={ratio_step_to_linear:.2f}x charge!"
        )

    c_bus_uF = 264.0
    print(f"\n  Bulk Bus Capacitor Physics (C_bus = {c_bus_uF:.1f} uF, WC60C 2-cell clamp I_shunt = 72.5664 mA):")
    for i_exc_mA, label in [
        (55.0, "Moderate Wi-Fi/MCU excess (~180mW excess over 72.6mA cap)"),
        (120.0, "Active Wi-Fi 4 TX burst (~200mA total -> ~127mA excess)"),
        (220.0, "Peak Wi-Fi 4 TX PA (~300mA total -> ~227mA excess)"),
    ]:
        for dt_ms in [0.5, 1.0, 1.25, 2.0, 2.5, 3.5, 4.0]:
            dv_V = (i_exc_mA * 1e-3) * (dt_ms * 1e-3) / (c_bus_uF * 1e-6)
            if dt_ms in (0.5, 1.25, 2.0, 3.5):
                print(
                    f"    I_excess={i_exc_mA:5.1f} mA ({label[:28]:28s}) for {dt_ms:4.2f} ms => "
                    f"ideal open-loop dV_cap = {dv_V*1000.0:6.1f} mV"
                )

    print("\n--- [2] PINNED 00 R1-V V0 KEY ANCHOR POINTS (EXACT RETRIEVAL) ---")
    pc_res = v0["part_c_derating_and_shed_control_boundary_sweep"]["results"]
    pb_pvt = v0["part_b_timestep_convergence_and_pvt_stress_on_a190_b170"]["pvt_tolerance_aged_esr_stress_s0_4ms"]
    pa_rep = v0["part_a_verbatim_f08_f09_reproduction_and_decomposition"]["verbatim_reproductions"]

    key_cases = [
        ("A02_B170_S0_4ms_NOM", pa_rep["v0_a02_repro_u1_f09_b170"]["reproduced_v3_min_V"], pa_rep["v0_a02_repro_u1_f09_b170"]["t_v3_min_ms"], "FAIL<3.00V"),
        ("B10_B170_S0_4ms_WC60_ESR130", pb_pvt["v0_b10_b170_wc_low_60c_esr130"]["v3_min_V"], pb_pvt["v0_b10_b170_wc_low_60c_esr130"]["t_v3_min_ms"], "FAIL<3.00V"),
        ("A01_A190_S0_4ms_NOM", pa_rep["v0_a01_repro_u1_f08_a190"]["reproduced_v3_min_V"], pa_rep["v0_a01_repro_u1_f08_a190"]["t_v3_min_ms"], "PASS_MODEL_NOM"),
        ("B07_A190_S0_4ms_WC60_ESR130", pb_pvt["v0_b07_a190_wc_low_60c_esr130"]["v3_min_V"], pb_pvt["v0_b07_a190_wc_low_60c_esr130"]["t_v3_min_ms"], "FAIL<3.00V"),
        ("C10_B170_S1_2ms_NOM", pc_res["v0_c10_c2_rb_170mW_s1_nom"]["v3_min_V"], pc_res["v0_c10_c2_rb_170mW_s1_nom"]["t_v3_min_ms"], pc_res["v0_c10_c2_rb_170mW_s1_nom"]["verdict"]),
        ("C14_B170_S1_2ms_WC60_ESR130", pc_res["v0_c14_c2_rb_170mW_s1_wc60_esr130"]["v3_min_V"], pc_res["v0_c14_c2_rb_170mW_s1_wc60_esr130"]["t_v3_min_ms"], pc_res["v0_c14_c2_rb_170mW_s1_wc60_esr130"]["verdict"]),
        ("C26_A190_S1_2ms_NOM", pc_res["v0_c26_c2_ra_190mW_s1_nom"]["v3_min_V"], pc_res["v0_c26_c2_ra_190mW_s1_nom"]["t_v3_min_ms"], pc_res["v0_c26_c2_ra_190mW_s1_nom"]["verdict"]),
        ("C30_A190_S1_2ms_WC60_ESR130", pc_res["v0_c30_c2_ra_190mW_s1_wc60_esr130"]["v3_min_V"], pc_res["v0_c30_c2_ra_190mW_s1_wc60_esr130"]["t_v3_min_ms"], pc_res["v0_c30_c2_ra_190mW_s1_wc60_esr130"]["verdict"]),
        ("C17_B170_S2_1ms_WC60_ESR130", pc_res["v0_c17_c2_rb_170mW_s2_wc60_esr130"]["v3_min_V"], pc_res["v0_c17_c2_rb_170mW_s2_wc60_esr130"]["t_v3_min_ms"], pc_res["v0_c17_c2_rb_170mW_s2_wc60_esr130"]["verdict"]),
        ("C33_A190_S2_1ms_WC60_ESR130", pc_res["v0_c33_c2_ra_190mW_s2_wc60_esr130"]["v3_min_V"], pc_res["v0_c33_c2_ra_190mW_s2_wc60_esr130"]["t_v3_min_ms"], pc_res["v0_c33_c2_ra_190mW_s2_wc60_esr130"]["verdict"]),
    ]
    for name, vmin, tmin, verd in key_cases:
        print(f"  {name:30s}: V3V3_min={vmin:.6f} V @ t={tmin:.4f} ms (dt={tmin-30.0:.4f} ms) -> {verd}")

    # 3. Pogo bounce timing from V1
    print("\n--- [3] 00 R1-V V1 POGO BOUNCE TIMESCALE vs FW ISR ---")
    bounce = v1["part_c_metallic_pogo_bounce_and_wc_pvt_delay_energy_stress"]
    for cid in [
        "v1_c01_c2_pogo_bounce_80ns_27c_nom",
        "v1_c02_c2_pogo_bounce_600ns_60c_wcvos",
        "v1_c03_c2_pogo_bounce_600ns_0c_wcvos",
        "v1_c04_c3_pogo_bounce_600ns_60c_wcvos",
    ]:
        m = bounce[cid]["metrics"]
        wb = m["worst_reverse_branch"]
        pk = m["per_branch"][wb]["min_signed_mA"]
        tpk = m["per_branch"][wb]["t_reverse_peak_us"]
        print(f"  {cid:40s}: worst={wb} {pk:+.6f} mA @ t={tpk:.4f} us -> {bounce[cid]['verdict']}")

    # 4. Read-only static audit of unmodified 0ca5e6a9 production sources
    print("\n--- [4] READ-ONLY STATIC AUDIT OF UNMODIFIED 0ca5e6a9 PRODUCTION FW ---")
    hal_src = git_read_text(PROD_FW, "firmware/src/drivers/esp32s3_stub/esp32s3_hal_adapter.c")
    pwr_src = git_read_text(PROD_FW, "firmware/src/core/power_mgr.c")
    fw_src = git_read_text(PROD_FW, "firmware/src/core/fw_app.c")
    sdk_cfg = git_read_text(PROD_FW, "firmware/sdkconfig.defaults.esp32s3fh4r2_r1d")

    checks = {
        "W1-CODE-01a_isr_lacks_xTaskNotifyFromISR": ("xTaskNotifyFromISR" not in hal_src),
        "W1-CODE-01b_init_lacks_gpio_install_isr_service": ("gpio_install_isr_service" not in hal_src),
        "W1-CODE-02_blocking_esp_wifi_stop_in_fast_shed": ("esp_wifi_stop()" in hal_src),
        "W1-CODE-03_power_mgr_opt_before_wifi_stop": (
            pwr_src.find("set_opt_rail_enable(hal->power_hw.ctx, false)")
            < pwr_src.find("wifi_stop_media_ap(hal->wireless.ctx)")
        ),
        "W1-CODE-04a_sdkconfig_lacks_SPI_FLASH_AUTO_SUSPEND": ("CONFIG_SPI_FLASH_AUTO_SUSPEND=y" not in sdk_cfg),
        "W1-CODE-04b_sdkconfig_FREERTOS_HZ_1000": ("CONFIG_FREERTOS_HZ=1000" in sdk_cfg),
        "W1-CODE-05_fw_app_hw_shed_isr_calls_step_sync": (
            "halo_fw_app_step(app);" in fw_src[fw_src.find("halo_fw_app_on_hw_shed_n_irq"):]
        ),
    }
    for k, val in checks.items():
        print(f"  {k:52s}: CONFIRMED={val}")
        if not val:
            raise AssertionError(f"Expected static audit check {k} to be True!")

    # 5. Analytical ESP32-S3FH4R2 latency budget across 6 concurrency regimes (ms)
    print("\n--- [5] ESP32-S3FH4R2 ANALYTICAL WORST-CASE LATENCY BY CONCURRENCY REGIME (THEORETICAL_WCET_BOUND) ---")
    regimes = [
        # name, (t0_t1_nom, t0_t1_wc), (t1_t2_nom, t1_t2_wc), (t2_t3_nom, t2_t3_wc), (t3_t4_nom, t3_t4_wc), (t4_t5_nom, t4_t5_wc)
        ("C0_IDLE_NO_RF_NO_FLASH",            (0.005, 0.025), (0.010, 0.040), (0.040, 0.150), (0.000, 0.050), (0.050, 0.150)),
        ("C1_BLE_2M_ACTIVE_NO_FLASH",         (0.005, 0.080), (0.010, 0.050), (0.060, 0.250), (0.300, 1.500), (0.050, 0.200)),
        ("C2_WIFI_BOUNDED_TXOP_IRAM_NOFLASH", (0.005, 0.100), (0.010, 0.050), (0.060, 0.300), (0.350, 1.200), (0.080, 0.250)),
        ("C3_WIFI_UNBOUNDED_AMPDU_0CA5_STOP", (0.008, 0.250), (0.015, 0.060), (0.200, 3.000), (1.500, 5.484), (0.100, 0.500)),
        ("C4_SPINLOCK_PLUS_I2C0_INVERSION",   (0.050, 0.350), (0.015, 0.060), (0.300, 10.000),(1.000, 5.484), (0.100, 0.500)),
        ("C5_SPI_FLASH_NVS_OTA_CACHE_OFF",    (0.500, 50.000),(0.015, 0.060), (0.500, 50.000),(1.000, 5.484), (0.100, 0.500)),
    ]
    targets_ms = [0.5, 1.0, 2.0, 3.5, 4.0]
    for rname, s1, s2, s3, s4, s5 in regimes:
        nom_tot = s1[0] + s2[0] + s3[0] + s4[0] + s5[0]
        wc_tot = s1[1] + s2[1] + s3[1] + s4[1] + s5[1]
        fits = {f"{t}ms": (wc_tot <= t) for t in targets_ms}
        fit_str = " ".join(f"{k}={'OK' if v else 'EXCEED'}" for k, v in fits.items())
        print(f"  {rname:35s}: nom={nom_tot:6.3f}ms  wc_bound={wc_tot:7.3f}ms | {fit_str}")

    print("\nALL_W1_ANALYTICAL_CROSS_CHECKS_COMPLETE (EXIT_CODE=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
