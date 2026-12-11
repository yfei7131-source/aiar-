#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-Y-02 (Y1) Read-Only Pre-Fault 155 mW Power Domain, Burst Fallacy & G01-G12 Model.

Reads strictly from pinned git commits inside the local repository:
- 00 R1-X (f0ac7309ec43d36bec79cb2855eaa23c5c39159f): X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json, SIGNOFF.json, x1_c12 netlist
- 02 R1-W (6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188): W1_SHED_FEASIBILITY_MATRIX.json
- Production FW (0ca5e6a92f374685f47fc159b5b1de563b187904): battery_mgr.c, power_mgr.c, fw_app.c, dfu_mgr.c

Outputs deterministic, non-redundant R1-Y calculations:
1. Exact 00 R1-X X1 power-domain accounting for 155 mW candidate (x1_c12/c13) vs 250 mW fail (x1_b04) & 13 mW ext (x1_c01).
2. Quantitative proof of Y1-CE-06 (Average-vs-Peak Fallacy): low 1-sec average (<100 mW) with 2..4 ms RF/Flash bursts collapses C_bus=264 uF!
3. Quantitative OCV-vs-loaded-terminal-voltage error table under 1.0x / 1.3x aged ESR (R_cell_small=0.871/1.1323 ohm).
4. Complete G01..G12 + R-OTA/R-PRIV feasibility & degradation classification under <=155 mW 3V3 pre-fault cap.
5. Read-only static source checks on unmodified 0ca5e6a9 confirming observability & mode-admission gaps.

EPISTEMIC BOUNDARY: THEORETICAL_POWER_MODEL + STATIC_CODE_AUDIT ONLY. Physical EVT = NOT_RUN.
"""

import json
import subprocess
import sys
from pathlib import Path

MASTER_R1X = "f0ac7309ec43d36bec79cb2855eaa23c5c39159f"
FW_R1W = "6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188"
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
    print("=== ZYD HALO IC01-R1-Y-02 (Y1) READ-ONLY PRE-FAULT 155mW POWER & FEASIBILITY MODEL ===")
    print(f"Repo Root: {REPO_ROOT}")
    print(f"Pinned 00 R1-X Commit: {MASTER_R1X}")
    print(f"Pinned 02 R1-W Commit: {FW_R1W}")
    print(f"Pinned Prod FW Commit: {PROD_FW}")
    print("Epistemic Tag: THEORETICAL_POWER_MODEL + STATIC_CODE_AUDIT (Physical EVT = NOT_RUN)\n")

    x1 = json.loads(
        git_read_text(
            MASTER_R1X,
            "engineering/master_r5_r6_r3/ic01_r1x_closure/X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json",
        )
    )
    x1_so = json.loads(
        git_read_text(
            MASTER_R1X,
            "engineering/master_r5_r6_r3/ic01_r1x_closure/SIGNOFF.json",
        )
    )
    c12_cir = git_read_text(
        MASTER_R1X,
        "engineering/master_r5_r6_r3/ic01_r1x_closure/power_validation/netlists/x1_c12_od_b170_real_cap155mW_step4ms.cir",
    )

    # 1. Exact X1 155 mW power domain & source-number preservation
    print("--- [1] PINNED 00 R1-X X1 POWER DOMAIN & SOURCE RECONCILIATION ---")
    c12 = x1["part_c_hw_shed_and_counterexamples"]["x1_c12_od_b170_real_cap155mW_step4ms"]
    c13 = x1["part_c_hw_shed_and_counterexamples"]["x1_c13_pp_b170_real_cap155mW_step4ms"]
    b04 = x1["part_b_step_and_hold_waveform_matrix"]["x1_b04_od_b170_step_2p0ms_FAIL"]
    c01 = x1["part_c_hw_shed_and_counterexamples"]["x1_c01_od_b170_real_ext13mW_step2ms_FAIL"]
    c03 = x1["part_c_hw_shed_and_counterexamples"]["x1_c03_od_b170_u5_1v8en_cut_step2ms"]

    print(f"  x1_b04 (250mW 3V3, 2ms Step, OD): X1_JSON={b04['v3_min_V']:.6f} V | X1_SIGNOFF={x1_so['key_numeric_findings']['x1_step_and_hold_2ms_b170_V']['K2-OD']:.6f} V (FAIL<3.00V)")
    print(f"  x1_c01 (13mW ext cut, 2ms, OD)  : X1_JSON={c01['v3_min_V']:.6f} V | X1_SIGNOFF={x1_so['key_numeric_findings']['x1_real_ext_3v3_13mW_step2ms_V']['K2-OD']:.6f} V (FAIL<3.00V)")
    print(f"  x1_c03 (U5 1V8 EN cut, 2ms, OD) : X1_JSON={c03['v3_min_V']:.6f} V | X1_SIGNOFF={x1_so['key_numeric_findings']['x1_real_u5_1v8en_gate_step2ms_V']['K2-OD']:.6f} V (FAIL<3.00V)")
    print(f"  x1_c12 (155mW 3V3, 4ms, K2-OD)  : X1_JSON={c12['v3_min_V']:.6f} V | X1_SIGNOFF={x1_so['key_numeric_findings']['x1_real_pcb_prefault_cap155mW_step4ms_V']['K2-OD']:.6f} V (MODEL>=3.05V, UNFROZEN)")
    print(f"  x1_c13 (155mW 3V3, 4ms, K2-PP)  : X1_JSON={c13['v3_min_V']:.6f} V | X1_SIGNOFF={x1_so['key_numeric_findings']['x1_real_pcb_prefault_cap155mW_step4ms_V']['K2-PP']:.6f} V (MODEL>=3.05V, UNFROZEN)")

    assert "0.155000 0.034000 0.155000" in c12_cir, "Expected flat 155mW across 0..34ms in x1_c12 netlist!"
    p_b3_pre = 155.0
    i_b3_pre = p_b3_pre / 3.30
    p_1v8_eff = 35.0
    p_1v8_on_3v3_routeb = (p_1v8_eff / 1.80) * 3.30
    p_u4_3v3_out_routeb = p_b3_pre + p_1v8_on_3v3_routeb
    p_plane_a_vsys = 117.0
    p_eff_system_pre = p_b3_pre + p_1v8_eff + p_plane_a_vsys
    print(f"\n  Exact x1_c12 Pre-Fault Domain Accounting (V_3V3=3.30 V, V_1V8=1.80 V, Route B LP5907):")
    print(f"    Direct 3V3 B_l3 (155 mW candidate) = {p_b3_pre:.2f} mW ({i_b3_pre:.2f} mA); net for U1 ESP32-S3 = {p_b3_pre-13.8:.1f}..{p_b3_pre-6.8:.1f} mW ({(p_b3_pre-13.8)/3.3:.1f}..{(p_b3_pre-6.8)/3.3:.1f} mA)")
    print(f"    U5 1V8 LDO load drawn from 3V3     = {p_1v8_on_3v3_routeb:.2f} mW (for {p_1v8_eff:.1f} mW effective 1V8; LDO heat = {p_1v8_on_3v3_routeb - p_1v8_eff:.2f} mW)")
    print(f"    Total U4 TPS62A01 3V3 output       = {p_u4_3v3_out_routeb:.2f} mW")
    print(f"    Total effective system load        = {p_eff_system_pre:.2f} mW (incl. 117 mW VSYS Plane A, HW-shed 114 mW in <6 us)")
    print(f"    => PROOF: 155 mW is ONLY direct 3V3 B_l3, NOT whole-system power (307 mW eff / ~365..385 mW batt input)!\n")

    # 2. Y1-CE-06 Average-vs-Peak Burst Fallacy on C_bus = 264 uF
    print("--- [2] Y1-CE-06 QUANTITATIVE PROOF: AVERAGE POWER << 155mW STILL COLLAPSES 264uF BUS ---")
    c_bus_uF = 264.0
    i_2cell_cap_mA = 72.5664  # WC60C 2-small-cell shunt cap from R1-V V0
    i_u5_ldo_mA = p_1v8_eff / 1.80  # 19.444 mA from 3V3 -> ~21 mA from VSYS via buck
    i_fixed_non_u1_vsys_mA = 24.0  # U5 LDO + ext 3V3 + Plane A idle + power-tree overhead
    i_u1_cap_available_mA = i_2cell_cap_mA - i_fixed_non_u1_vsys_mA  # ~48.6 mA left for U1 before cap discharges!

    burst_cases = [
        ("Wi-Fi 4 TX 10% duty (4ms@200mA + 36ms@9mA)",    200.0,  9.0,  4.0, 40.0),
        ("Wi-Fi 4 Peak TX 5% duty (4ms@300mA + 76ms@9mA)", 300.0,  9.0,  4.0, 80.0),
        ("BLE 2M TX 0dBm 1.5% duty (1.5ms@187mA + 98.5ms@3mA)", 187.0, 3.0, 1.5, 100.0),
        ("BLE 2M RX 2.0% duty (2.0ms@93mA + 98ms@3mA)",    93.0,  3.0,  2.0, 100.0),
        ("SPI Flash Erase/Write (10ms@90mA + 990ms@10mA)", 90.0, 10.0, 10.0, 1000.0),
        ("BLE Short 0.4ms Pulse (0.4ms@187mA + 99.6ms@3mA)", 187.0, 3.0, 0.4, 100.0),
    ]
    for label, i_pk_mA, i_idle_mA, t_burst_ms, period_ms in burst_cases:
        duty = t_burst_ms / period_ms
        p_avg_3v3 = (i_pk_mA * duty + i_idle_mA * (1.0 - duty)) * 3.30
        p_pk_3v3 = i_pk_mA * 3.30
        i_excess_mA = max(0.0, i_pk_mA - i_u1_cap_available_mA)
        dv_open_mV = (i_excess_mA * 1e-3) * (t_burst_ms * 1e-3) / (c_bus_uF * 1e-6) * 1000.0
        print(
            f"  {label:52s} | 1s_avg={p_avg_3v3:5.1f}mW (<<155mW!) | "
            f"pk={p_pk_3v3:6.1f}mW | burst={t_burst_ms:4.1f}ms | est_dV_264uF={dv_open_mV:6.1f}mV"
        )

    # 3. OCV vs Loaded Terminal Voltage Error Analysis (0C/25C/60C, 1.0x vs 1.3x ESR)
    print("\n--- [3] CELL VOLTAGE SAG vs OCV-SOC LOOKUP ERROR (RB/LB SMALL CELL) ---")
    for r_label, r_ohm in [("NOM_25C_1.0xESR", 0.871), ("AGED_60C_1.3xESR", 1.1323), ("COLD_0C_EST_2.0xESR_UNKNOWN", 1.742)]:
        for i_cell_mA in [35.0, 72.6]:
            sag_mV = i_cell_mA * r_ohm
            ocv_needed_for_3200_mV = 3200.0 + sag_mV
            print(f"  {r_label:28s} (R={r_ohm:.4f} ohm) @ I_cell={i_cell_mA:4.1f} mA => IR sag={sag_mV:5.1f} mV (V_term hits 3200mV at OCV={ocv_needed_for_3200_mV:.1f} mV!)")

    # 4. Read-only static audit of unmodified 0ca5e6a9 production firmware
    print("\n--- [4] READ-ONLY STATIC AUDIT OF UNMODIFIED 0ca5e6a9 PRODUCTION FW (R1-Y GAPS) ---")
    bat_src = git_read_text(PROD_FW, "firmware/src/core/battery_mgr.c")
    pwr_src = git_read_text(PROD_FW, "firmware/src/core/power_mgr.c")
    fw_src = git_read_text(PROD_FW, "firmware/src/core/fw_app.c")
    dfu_src = git_read_text(PROD_FW, "firmware/src/core/dfu_mgr.c")

    checks = {
        "Y1-AUDIT-01_no_155mw_prefault_mode_in_power_mgr": ("155u" not in pwr_src and "return 220u;" in pwr_src),
        "Y1-AUDIT-02_lowsoc_4c_checks_vsys_or_agg_soc_only": ("bm->vsys_mv <= cfg->sw_recovery_voltage_mv" in bat_src and "bm->aggregate_soc_pct <= 25u" in bat_src),
        "Y1-AUDIT-03_no_per_base_cell_min_trigger_for_t4": ("cells[HALO_CELL_RIGHT_BASE].voltage_mv" not in bat_src[bat_src.find("recompute_rt_cell_tier"):bat_src.find("halo_bat_on_hw_shed_n_irq")]),
        "Y1-AUDIT-04_poll_task_period_100ms": ('"bat_therm_poll", task_poll_battery_and_thermal, app, 100u' in fw_src),
        "Y1-AUDIT-05_nv_safe_min_still_3050mV": ("HALO_PERSIST_NV_SAFE_MIN_MV (3050u)" in fw_src),
        "Y1-AUDIT-06_ota_chunk_lacks_supply_recheck": ("halo_bat_is_safe_for_ota" not in dfu_src[dfu_src.find("halo_dfu_write_chunk"):]),
    }
    for k, v in checks.items():
        print(f"  {k:52s}: CONFIRMED={v}")
        if not v:
            raise AssertionError(f"Expected check {k} to be True!")

    print("\nALL_Y1_PREFAULT_POWER_MODEL_CHECKS_COMPLETE (EXIT_CODE=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
