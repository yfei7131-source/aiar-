#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-O-02 (DEC-49) — Independent Read-Only Analysis & Verification Script
Evaluates Route B 80 mW minimum-functionality budget (57 mW 3V3 / 20 mW 1V8 / 3 mW idle)
against fixed 02_FW @ 0ca5e6a9, fixed 00_MASTER N04/N01 @ 4fae4ff9, and manufacturer datasheets.

STRICT GOVERNANCE BOUNDARY:
- Read-only research analysis script located strictly inside firmware/docs/ic01_r1o/.
- Does NOT modify production firmware sources, sdkconfig, images, hardware contracts, or protocol.
- Does NOT freeze D08-B, power strategy, or the historical 35 ms POR unmask proposal.
- Separates N01 SPICE model values, vendor datasheet typicals, fixed FW constants, engineering
  estimates, and UNKNOWN/BLOCKED EVT physical measurements.
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = SCRIPT_DIR.parent.parent.parent

PINNED_COMMITS = {
    "central_main": "d249bea402883d39382dcda83d8e1a98a6cddf2e",
    "master_n04": "4fae4ff93d30f750f60f489edc867d873f464d8c",
    "fw_starting_head": "0ca5e6a92f374685f47fc159b5b1de563b187904",
}

PINNED_BLOBS = {
    ("d249bea402883d39382dcda83d8e1a98a6cddf2e", "research/INT-02/CR01-R5-R6-R3/IC01-R1-O/TASK_PLAN_AND_PROMPTS.md"):
        "e60d9baf01460d9b75a299506ad094b64b219aaa",
    ("0ca5e6a92f374685f47fc159b5b1de563b187904", "firmware/evidence/FW02_SHA256_MANIFEST.json"):
        "3cc6da44839e2ab8ec55ffbba1818849e0e53856",
    ("4fae4ff93d30f750f60f489edc867d873f464d8c", "engineering/master_r5_r6_r3/ic01_r1n_closure/N04_INTEGRATED_EVALUATION_AND_DELTA_TABLE.json"):
        "97509d209dce9dd293a01cbcb41545bfd4d24b56",
}


def git_blob_sha1(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("utf-8") + data).hexdigest()


def run_accounting_and_peak_analysis() -> Dict[str, Any]:
    # --- 1. Exact N01 Route B 80mW & Route A 100mW Plane Separation (4fae4ff9) ---
    # Source: N01_INTEGRATED_POWER_LEDGER.json late steady-state (530..545 ms)
    v_cell_ocv = 3.200
    i_cl_rb_ma = 38.100
    c_bus_uf = 264.0

    route_b = {
        "v_bus_V": 3.1203,
        "v_3v3_V": 3.1110,
        "v_1v8_V": 1.8000,
        "i_rb_late_mA": 32.734,
        "P_load_3v3_mW": 57.000,
        "P_load_1v8_mW": 20.000,
        "P_load_vbus_idle_peripherals_mW": 3.000,  # B_audr(1mW) + B_audl(1mW) + B_opt(1mW)
        "P_loss_1v8_lp5907_ldo_mW": 14.647,
        "P_loss_n03_supervisor_and_bleed_mW": 5.103,
        "P_loss_4branch_and_cell_esr_mW": 4.651,
        "P_loss_3v3_buck_passthrough_mW": 0.350,
        "P_ejected_left_2branch_vbus_draw_mW": 0.176,  # Already included inside 4-branch/total balance in N01
        "P_loss_total_reported_n01_mW": 24.751,
        "P_in_cell_reported_n01_mW": 104.751,
    }
    p_load_eff_b = route_b["P_load_3v3_mW"] + route_b["P_load_1v8_mW"] + route_b["P_load_vbus_idle_peripherals_mW"]
    assert math.isclose(p_load_eff_b, 80.0, abs_tol=1e-6)
    p_loss_components_sum = (
        route_b["P_loss_1v8_lp5907_ldo_mW"]
        + route_b["P_loss_n03_supervisor_and_bleed_mW"]
        + route_b["P_loss_4branch_and_cell_esr_mW"]
        + route_b["P_loss_3v3_buck_passthrough_mW"]
    )
    assert math.isclose(p_loss_components_sum, route_b["P_loss_total_reported_n01_mW"], abs_tol=1e-3), (
        f"N01 loss components {p_loss_components_sum} != reported {route_b['P_loss_total_reported_n01_mW']}"
    )
    assert math.isclose(p_load_eff_b + route_b["P_loss_total_reported_n01_mW"], route_b["P_in_cell_reported_n01_mW"], abs_tol=1e-3)

    i_3v3_budget_ma = route_b["P_load_3v3_mW"] / route_b["v_3v3_V"]
    i_1v8_budget_ma = route_b["P_load_1v8_mW"] / route_b["v_1v8_V"]
    i_vbus_idle_ma = route_b["P_load_vbus_idle_peripherals_mW"] / route_b["v_bus_V"]
    ldo_1v8_multiplier_at_3v3 = route_b["v_3v3_V"] / route_b["v_1v8_V"]
    i_rb_headroom_ma = i_cl_rb_ma - route_b["i_rb_late_mA"]
    p_cell_headroom_mw = i_rb_headroom_ma * v_cell_ocv

    # Non-3V3 current on single cell when 1V8=20mW (11.111mA) + 3mW idle + overhead = 32.734 - 18.322 = 14.412 mA
    i_non_3v3_on_rb_b_strict_ma = route_b["i_rb_late_mA"] - i_3v3_budget_ma
    max_3v3_before_icl_b_strict_ma = i_cl_rb_ma - i_non_3v3_on_rb_b_strict_ma

    # Sensitivity: If nosebridge 1V8 is actually <= 1.0 mW (0.556 mA) under CAM_PWDN=1 & VSYS_OPT_EN=0:
    i_1v8_pwdn_ma = 1.0 / route_b["v_1v8_V"]
    i_1v8_saved_ma = i_1v8_budget_ma - i_1v8_pwdn_ma
    p_3v3_reclaimed_mw = i_1v8_saved_ma * route_b["v_3v3_V"]
    p_3v3_equiv_budget_if_1v8_1mw_mw = route_b["P_load_3v3_mW"] + p_3v3_reclaimed_mw
    max_3v3_before_icl_if_1v8_1mw_ma = max_3v3_before_icl_b_strict_ma + i_1v8_saved_ma

    # --- 2. Instantaneous Peak & 264 uF Bus Droop Audit (NEVER hide peaks behind averages!) ---
    # Model: During burst of duration dt_ms with 3V3 load current i_3v3_peak_ma, total RB demand is
    # i_req_rb = i_3v3_peak_ma + i_non_3v3 (14.412 mA in B-Strict). Any excess over I_CL = 38.1 mA
    # discharges the 264 uF VBUS capacitor bank: dV_bus = (i_req_rb - I_CL) * dt / C_bus.
    # U19 trip threshold ~ 3.074 V (margin ~46 mV from 3.1203 V); ESP32-S3 brownout ~ 2.44..2.80 V.
    scenarios = [
        {
            "id": "PK-01-WIFI-TX-11B",
            "subsystem": "ESP32-S3 Wi-Fi 802.11b TX (20.5 dBm)",
            "evidence_class": "VENDOR_DATASHEET_TYP",
            "i_3v3_peak_mA": 350.0,
            "burst_ms": 2.0,
            "duty_pct_typical": 10.0,
            "notes": "Espressif ESP32-S3 Datasheet (~280..350 mA Wi-Fi TX peak @ 3.3V/25C)",
        },
        {
            "id": "PK-02-WIFI-RX",
            "subsystem": "ESP32-S3 Wi-Fi RX active",
            "evidence_class": "VENDOR_DATASHEET_TYP",
            "i_3v3_peak_mA": 100.0,
            "burst_ms": 5.0,
            "duty_pct_typical": 20.0,
            "notes": "Espressif ESP32-S3 Datasheet (~95..105 mA Wi-Fi RX)",
        },
        {
            "id": "PK-03-BLE-TX-0DBM",
            "subsystem": "ESP32-S3 BLE TX @ 0 dBm (single adv/conn packet)",
            "evidence_class": "VENDOR_DATASHEET_TYP",
            "i_3v3_peak_mA": 187.0,
            "burst_ms": 1.5,
            "duty_pct_typical": 0.5,
            "notes": "Espressif ESP32-S3 Datasheet (187 mA @ 0 dBm, 202 mA @ +9 dBm); avg <5mW masks fatal peak!",
        },
        {
            "id": "PK-04-BLE-RX",
            "subsystem": "ESP32-S3 BLE RX window",
            "evidence_class": "VENDOR_DATASHEET_TYP",
            "i_3v3_peak_mA": 93.0,
            "burst_ms": 1.5,
            "duty_pct_typical": 0.5,
            "notes": "Espressif ESP32-S3 Datasheet (93 mA BLE RX peak, CPU idle, periph off)",
        },
        {
            "id": "PK-05-FLASH-NVS-WRITE",
            "subsystem": "ESP32-S3 Quad Flash NVS erase/write (CPU 40MHz + Flash +20mA)",
            "evidence_class": "ENGINEERING_ESTIMATE_FROM_DATASHEET",
            "i_3v3_peak_mA": 45.0,
            "burst_ms": 10.0,
            "duty_pct_typical": 0.1,
            "notes": "Fixed 0ca5e6a9 fw_app.c 3050mV NVS gate triggers on 3.12V 1-cell -> exceeds 38.1mA I_CL!",
        },
        {
            "id": "PK-06-CPU-240MHZ-ACTIVE",
            "subsystem": "ESP32-S3 CPU 240 MHz active (RF OFF)",
            "evidence_class": "VENDOR_DATASHEET_TYP",
            "i_3v3_peak_mA": 90.0,
            "burst_ms": 100.0,
            "duty_pct_typical": 100.0,
            "notes": "Continuous active CPU 240 MHz RF OFF (~88..95 mA bare silicon)",
        },
        {
            "id": "PK-07-CPU-80MHZ-ACTIVE-TYP1",
            "subsystem": "ESP32-S3 Modem-sleep 80 MHz single-core 32b (Typ1 periph OFF)",
            "evidence_class": "VENDOR_DATASHEET_TYP",
            "i_3v3_peak_mA": 28.4,
            "burst_ms": 100.0,
            "duty_pct_typical": 100.0,
            "notes": "Espressif ESP32-S3 Datasheet Table Modem-sleep 80 MHz: 28.4 mA Typ1 / 42.6 mA Typ2",
        },
        {
            "id": "PK-08-CPU-80MHZ-WAITI-TYP1",
            "subsystem": "ESP32-S3 Modem-sleep 80 MHz WAITI idle (Typ1 periph OFF)",
            "evidence_class": "VENDOR_DATASHEET_TYP",
            "i_3v3_peak_mA": 22.0,
            "burst_ms": 100.0,
            "duty_pct_typical": 100.0,
            "notes": "22.0 mA = 68.4 mW > 57 mW 3V3 cap even in bare-chip Typ1 idle (Typ2=36.1 mA = 112.3 mW!)",
        },
        {
            "id": "PK-09-CPU-40MHZ-ACTIVE-TYP2",
            "subsystem": "ESP32-S3 Modem-sleep 40 MHz 1-core 32b (Typ2 periph ON)",
            "evidence_class": "VENDOR_DATASHEET_TYP",
            "i_3v3_peak_mA": 21.8,
            "burst_ms": 100.0,
            "duty_pct_typical": 100.0,
            "notes": "21.8 mA = 67.8 mW > 57 mW 3V3 cap continuously (excludes in-package FH4R2 PSRAM overhead)",
        },
        {
            "id": "PK-10-CPU-40MHZ-WAITI-TYP1",
            "subsystem": "ESP32-S3 Modem-sleep 40 MHz WAITI (Typ1 periph OFF, bare chip)",
            "evidence_class": "VENDOR_DATASHEET_TYP",
            "i_3v3_peak_mA": 13.2,
            "burst_ms": 100.0,
            "duty_pct_typical": 100.0,
            "notes": "41.1 mW bare-chip Typ1 ONLY; Typ2 (periph ON)=18.8mA (58.5mW) exceeds 57mW before PSRAM/sensors",
        },
        {
            "id": "PK-11-LIGHTSLEEP-40MHZ-POLL-BURST",
            "subsystem": "Light-sleep (~1.5 mA board est.) + 40 MHz XTAL safety poll (22 mA, 2 ms / 500 ms)",
            "evidence_class": "ENGINEERING_ESTIMATE_EVT_BLOCKED",
            "i_3v3_peak_mA": 22.0,
            "burst_ms": 2.0,
            "duty_pct_typical": 0.4,
            "notes": "Avg ~4.9 mW << 57 mW; peak 22mA + 14.41mA = 36.41mA < 38.1mA (thin 1.69mA margin; EVT BLOCKED)",
        },
        {
            "id": "PK-12-DEEPSLEEP-EMERG-HOLD",
            "subsystem": "Deep-sleep emergency hold (RTC RAM + EXT1 wake on VBUS/DET/BTN)",
            "evidence_class": "ENGINEERING_ESTIMATE_EVT_BLOCKED",
            "i_3v3_peak_mA": 1.0,
            "burst_ms": 500.0,
            "duty_pct_typical": 100.0,
            "notes": "Bare chip ~7-8 uA; conservative board floor ~0.5-1.0 mA incl. pull-ups/leakage -> ~3.1 mW << 57 mW",
        },
    ]

    peak_results: List[Dict[str, Any]] = []
    for sc in scenarios:
        i_3v3 = sc["i_3v3_peak_mA"]
        p_3v3_peak_mw = round(i_3v3 * route_b["v_3v3_V"], 3)
        i_rb_req_strict = round(i_3v3 + i_non_3v3_on_rb_b_strict_ma, 3)
        excess_strict_ma = max(0.0, i_rb_req_strict - i_cl_rb_ma)
        droop_strict_mv = round((excess_strict_ma * sc["burst_ms"]) / c_bus_uf * 1000.0, 2)
        v_bus_min_strict = round(route_b["v_bus_V"] - droop_strict_mv / 1000.0, 4)

        i_rb_req_1v8_1mw = round(i_3v3 + i_non_3v3_on_rb_b_strict_ma - i_1v8_saved_ma, 3)
        excess_1v8_1mw_ma = max(0.0, i_rb_req_1v8_1mw - i_cl_rb_ma)
        droop_1v8_1mw_mv = round((excess_1v8_1mw_ma * sc["burst_ms"]) / c_bus_uf * 1000.0, 2)
        v_bus_min_1v8_1mw = round(route_b["v_bus_V"] - droop_1v8_1mw_mv / 1000.0, 4)

        fits_57mw_steady = p_3v3_peak_mw <= route_b["P_load_3v3_mW"]
        survives_icl_strict = (excess_strict_ma == 0.0) or (v_bus_min_strict >= 3.074)
        verdict = "FAIL_OVER_BUDGET_AND_ICL"
        if not survives_icl_strict:
            verdict = "IMPOSSIBLE_BUS_COLLAPSE"
        elif not fits_57mw_steady and sc["duty_pct_typical"] >= 50.0:
            verdict = "FAIL_EXCEEDS_57MW_3V3_RAIL"
        elif not fits_57mw_steady and survives_icl_strict:
            verdict = "CONDITIONAL_DUTY_CYCLED_EVT_BLOCKED"
        elif sc["evidence_class"].endswith("EVT_BLOCKED"):
            verdict = "CONDITIONAL_MODEL_PASS_EVT_BLOCKED"
        else:
            verdict = "MARGINAL_TYP1_ONLY_NO_PSRAM_HEADROOM"

        peak_results.append({
            **sc,
            "p_3v3_peak_mW": p_3v3_peak_mw,
            "i_rb_demand_b_strict_mA": i_rb_req_strict,
            "i_excess_over_38p1mA_strict_mA": round(excess_strict_ma, 3),
            "c264uF_droop_b_strict_mV": droop_strict_mv,
            "v_bus_min_b_strict_V": v_bus_min_strict,
            "i_rb_demand_if_1v8_1mW_mA": i_rb_req_1v8_1mw,
            "c264uF_droop_if_1v8_1mW_mV": droop_1v8_1mw_mv,
            "v_bus_min_if_1v8_1mW_V": v_bus_min_1v8_1mw,
            "fits_57mW_3v3_peak": fits_57mw_steady,
            "verdict": verdict,
        })

    return {
        "schema": "zyd_halo_r1o_route_b_80mw_audit_calc_v1",
        "task_id": "IC01-R1-O-02",
        "window": "02_FW",
        "n01_route_b_two_plane_reconciliation": {
            "plane_a_effective_load_mW": {
                "3V3_load_mW": route_b["P_load_3v3_mW"],
                "3V3_load_mA_at_3p111V": round(i_3v3_budget_ma, 3),
                "1V8_load_mW": route_b["P_load_1v8_mW"],
                "1V8_load_mA_at_1p800V": round(i_1v8_budget_ma, 3),
                "VSYS_muted_peripherals_mW": route_b["P_load_vbus_idle_peripherals_mW"],
                "VSYS_muted_peripherals_mA_at_3p1203V": round(i_vbus_idle_ma, 3),
                "total_effective_load_mW": p_load_eff_b,
            },
            "plane_b_power_stage_and_static_losses_mW": {
                "U5_LP5907_1V8_LDO_heat_mW": route_b["P_loss_1v8_lp5907_ldo_mW"],
                "N03_supervisor_and_bleed_mW": route_b["P_loss_n03_supervisor_and_bleed_mW"],
                "N02_C1_4branch_and_cell_ESR_mW": route_b["P_loss_4branch_and_cell_esr_mW"],
                "U4_TPS62A01_3V3_passthrough_mW": route_b["P_loss_3v3_buck_passthrough_mW"],
                "total_power_tree_loss_mW": route_b["P_loss_total_reported_n01_mW"],
                "note_3mW_is_NOT_total_quiescent": (
                    "N01's 3.0 mW idle represents ONLY muted VSYS peripherals (B_audr+B_audl+B_opt = 1+1+1 mW); "
                    "real power-tree static+conversion overhead is 24.751 mW (8.25x larger) accounted separately."
                ),
            },
            "plane_c_battery_input_mW": {
                "P_in_cell_mW": route_b["P_in_cell_reported_n01_mW"],
                "I_rb_late_mA": route_b["i_rb_late_mA"],
                "I_rb_hard_I_CL_mA": i_cl_rb_ma,
                "remaining_cell_current_headroom_mA": round(i_rb_headroom_ma, 3),
                "remaining_cell_power_headroom_mW": round(p_cell_headroom_mw, 3),
                "accounting_identity_residual_mW": round(
                    route_b["P_in_cell_reported_n01_mW"] - (p_load_eff_b + route_b["P_loss_total_reported_n01_mW"]), 6
                ),
            },
            "lp5907_1v8_tax_and_rail_reallocation_sensitivity": {
                "lp5907_3v3_to_1v8_power_multiplier": round(ldo_1v8_multiplier_at_3v3, 4),
                "max_3v3_current_before_icl_b_strict_mA": round(max_3v3_before_icl_b_strict_ma, 3),
                "if_nosebridge_1v8_is_1mW_reclaimed_3v3_mW": round(p_3v3_reclaimed_mw, 3),
                "if_nosebridge_1v8_is_1mW_equiv_3v3_budget_mW": round(p_3v3_equiv_budget_if_1v8_1mw_mw, 3),
                "if_nosebridge_1v8_is_1mW_max_3v3_before_icl_mA": round(max_3v3_before_icl_if_1v8_1mw_ma, 3),
                "nosebridge_1v8_actual_pwdn_draw_status": "UNKNOWN_EVT_BLOCKED",
            },
        },
        "transient_peak_and_droop_scenarios": peak_results,
    }


def verify_pinned_git_blobs() -> List[Dict[str, Any]]:
    results = []
    for (commit, rel), exp_blob in PINNED_BLOBS.items():
        raw = subprocess.check_output(["git", "-C", str(REPO_DIR), "show", f"{commit}:{rel}"])
        actual_blob = git_blob_sha1(raw)
        assert actual_blob == exp_blob, f"Blob mismatch for {commit}:{rel}: {actual_blob} != {exp_blob}"
        results.append({
            "commit": commit,
            "path": rel,
            "bytes": len(raw),
            "git_blob_sha1": actual_blob,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "status": "PASS",
        })
    return results


def main() -> int:
    blob_checks = verify_pinned_git_blobs()
    calc = run_accounting_and_peak_analysis()
    calc["pinned_blob_verification"] = blob_checks

    out_path = SCRIPT_DIR / "OF2_PEAK_DROOP_AND_ACCOUNTING_CALC.json"
    out_path.write_text(json.dumps(calc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Self-assertions verifying key OF1/OF2 conclusions deterministically
    by_id = {x["id"]: x for x in calc["transient_peak_and_droop_scenarios"]}
    assert by_id["PK-01-WIFI-TX-11B"]["verdict"] == "IMPOSSIBLE_BUS_COLLAPSE"
    assert by_id["PK-03-BLE-TX-0DBM"]["verdict"] == "IMPOSSIBLE_BUS_COLLAPSE"
    assert by_id["PK-04-BLE-RX"]["verdict"] == "IMPOSSIBLE_BUS_COLLAPSE"
    assert by_id["PK-05-FLASH-NVS-WRITE"]["verdict"] == "IMPOSSIBLE_BUS_COLLAPSE"
    assert by_id["PK-07-CPU-80MHZ-ACTIVE-TYP1"]["verdict"] == "IMPOSSIBLE_BUS_COLLAPSE"
    assert by_id["PK-08-CPU-80MHZ-WAITI-TYP1"]["verdict"] == "FAIL_EXCEEDS_57MW_3V3_RAIL"
    assert by_id["PK-11-LIGHTSLEEP-40MHZ-POLL-BURST"]["verdict"] == "CONDITIONAL_DUTY_CYCLED_EVT_BLOCKED"
    assert by_id["PK-12-DEEPSLEEP-EMERG-HOLD"]["verdict"] == "CONDITIONAL_MODEL_PASS_EVT_BLOCKED"

    print("IC01-R1-O-02 ROUTE B 80mW POWER AUDIT SELF-CHECK: PASS")
    print(f"  Pinned Blobs Verified: {len(blob_checks)}/3")
    print(f"  N01 Route B Planes: Load=80.000mW (57/20/3) + Loss=24.751mW = Cell_In=104.751mW (Residual=0.000mW)")
    print(f"  Cell Headroom: I_RB=32.734mA vs I_CL=38.100mA -> {38.100 - 32.734:.3f}mA remaining")
    print(f"  LP5907 1V8 Tax: {calc['n01_route_b_two_plane_reconciliation']['lp5907_1v8_tax_and_rail_reallocation_sensitivity']['lp5907_3v3_to_1v8_power_multiplier']}x (14.647mW heat for 20mW 1V8 load)")
    for sc in calc["transient_peak_and_droop_scenarios"]:
        print(f"  [{sc['verdict']:36s}] {sc['id']:33s} | 3V3={sc['p_3v3_peak_mW']:7.2f}mW | RB_req={sc['i_rb_demand_b_strict_mA']:6.2f}mA | dV_264uF={sc['c264uF_droop_b_strict_mV']:7.2f}mV")
    print(f"  Output written: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
