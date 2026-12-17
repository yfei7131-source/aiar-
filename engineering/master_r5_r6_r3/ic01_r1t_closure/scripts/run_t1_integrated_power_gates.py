#!/usr/bin/env python3
"""
IC01-R1-T-00 | T1: Integrated Power Architecture Necessary-Conditions Audit
and Asymmetric Finite-Impedance Coupled-Bus Native ngspice-42 Verification.

Scope & Governance:
  - Evaluates 2x TI LM66200DRLR (05_SCM SYS-IC-02) and 7 functional peer ICs
    using 8 verbatim-verified primary manufacturer PDFs.
  - Strictly enforces DEC-89 & frozen safety gates:
      * 4 independent cells (PACK-142, 38.1 mA/cell active hardware limit)
      * Simultaneous 4-cell parallel load sharing & dual magnetic quick-release
      * Strict per-branch TB6 |I_rev_peak| < 10.0 mA under asymmetric cells,
        asymmetric DCIR, finite Brow-FPC + Pogo bus impedance, async hot-plug,
        and frozen 24 / 50 mV/us bus pressure
      * Never treats 2 us typ (or any typ t_RCB / t_OFF) as a MAX guarantee
      * Missing vendor SPICE model / missing MAX t_RCB -> BLOCKED
      * Physical EVM & real cell SOA -> NOT_RUN
      * Any necessary-condition FAIL -> ELIMINATED_STOP_LAYOUT
  - Runs affected asymmetric + finite-bus-Z TB6 regression on discrete P02-C2
    (answering R1-S CENTRAL_REVIEW.md critique of symmetric ideal-bus TB6).
  - Read-only on formal PCBs (1db37ef3), formal BOM, formal FW, and prior closures.
"""

import sys
sys.dont_write_bytecode = True

import datetime
import hashlib
import json
import math
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parents[2]
NET_DIR = ROOT / "power_validation" / "netlists"
LOG_DIR = ROOT / "power_validation" / "logs"
WAV_DIR = ROOT / "power_validation" / "waveforms"
OUT_JSON = ROOT / "T1_INTEGRATED_POWER_NECESSARY_GATES.json"

NET_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
WAV_DIR.mkdir(parents=True, exist_ok=True)


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve())
    drive = s[0].lower()
    rest = s[2:].replace("\\", "/")
    return f"/mnt/{drive}{rest}"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_ngspice(case_id: str, cir_text: str):
    cir_path = NET_DIR / f"{case_id}.cir"
    log_path = LOG_DIR / f"{case_id}.log"
    cir_path.write_text(cir_text, encoding="utf-8", newline="\n")
    wsl_net_dir = win_to_wsl(NET_DIR)
    cmd = ["wsl", "bash", "-c", f"cd '{wsl_net_dir}' && ngspice -b '{case_id}.cir' -o '../logs/{case_id}.log'"]
    p = subprocess.run(cmd, capture_output=True)
    stdout_s = p.stdout.decode("utf-8", errors="replace")
    stderr_s = p.stderr.decode("utf-8", errors="replace")
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    aborted = ("run simulation(s) aborted" in log_text.lower()) or ("timestep too small" in log_text.lower())
    meas = {}
    for line in log_text.splitlines():
        m = re.match(r"^\s*([a-zA-Z0-9_]+)\s*=\s*([-+0-9.eE]+)", line)
        if m:
            try:
                meas[m.group(1)] = float(m.group(2))
            except ValueError:
                pass
    return {
        "case_id": case_id,
        "rc": p.returncode,
        "tran_aborted": aborted,
        "cmd": f"cd '{wsl_net_dir}' && ngspice -b '{case_id}.cir' -o '../logs/{case_id}.log'",
        "netlist_rel": f"power_validation/netlists/{case_id}.cir",
        "log_rel": f"power_validation/logs/{case_id}.log",
        "netlist_sha256": sha256_file(cir_path),
        "log_sha256": sha256_file(log_path) if log_path.exists() else None,
        "stdout_tail": stdout_s.strip()[-400:],
        "stderr_tail": stderr_s.strip()[-400:],
        "meas": meas,
    }


def parse_wrdata_columns(dat_path: Path, n_signals: int):
    """Parse ngspice wrdata (pairs of [time, val] per signal) into time + signal lists."""
    times = []
    sigs = [[] for _ in range(n_signals)]
    if not dat_path.exists():
        return times, sigs
    with open(dat_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 2 * n_signals:
                continue
            try:
                t = float(parts[0])
                vals = [float(parts[2 * k + 1]) for k in range(n_signals)]
            except ValueError:
                continue
            times.append(t)
            for k in range(n_signals):
                sigs[k].append(vals[k])
    return times, sigs


def extract_tb6_metrics_from_dat(dat_path: Path, t_start_s: float, t_ss_start_s: float):
    """
    Signals expected in wrdata order (6 signals):
      0: i_rb (A, positive = discharge, negative = reverse backfeed into battery)
      1: i_rr (A)
      2: i_lb (A)
      3: i_lr (A)
      4: vbus_r (V)
      5: vbus_l (V)
    """
    times, sigs = parse_wrdata_columns(dat_path, 6)
    names = ["RB", "RR", "LB", "LR"]
    per_branch = {}
    max_single_rev_mA = 0.0
    max_single_branch = None
    max_4br_sum_rev_mA = 0.0
    t_4br_sum_pk_us = None

    for idx, br in enumerate(names):
        min_i = 1e9
        t_at_min = None
        ss_vals = []
        for t, iv in zip(times, sigs[idx]):
            if t >= t_start_s:
                if iv < min_i:
                    min_i = iv
                    t_at_min = t
                if t >= t_ss_start_s:
                    ss_vals.append(iv)
        abs_rev_mA = max(0.0, -min_i * 1000.0)
        ss_avg_uA = (sum(ss_vals) / len(ss_vals) * 1e6) if ss_vals else 0.0
        per_branch[br] = {
            "min_current_mA_signed": round(min_i * 1000.0, 4),
            "abs_reverse_peak_mA": round(abs_rev_mA, 4),
            "t_peak_us": round(t_at_min * 1e6, 4) if t_at_min is not None else None,
            "ss_current_uA_signed": round(ss_avg_uA, 3),
            "strict_lt_10mA_pass": abs_rev_mA < 10.0,
        }
        if abs_rev_mA > max_single_rev_mA:
            max_single_rev_mA = abs_rev_mA
            max_single_branch = br

    for k, t in enumerate(times):
        if t < t_start_s:
            continue
        isum = sigs[0][k] + sigs[1][k] + sigs[2][k] + sigs[3][k]
        rev_sum_mA = max(0.0, -isum * 1000.0)
        if rev_sum_mA > max_4br_sum_rev_mA:
            max_4br_sum_rev_mA = rev_sum_mA
            t_4br_sum_pk_us = t * 1e6

    # Measure effective coupled bus voltage bounds & peak slew
    vr_win = [v for t, v in zip(times, sigs[4]) if t >= t_start_s]
    vl_win = [v for t, v in zip(times, sigs[5]) if t >= t_start_s]
    max_dvdt_r = 0.0
    max_dvdt_l = 0.0
    for k in range(1, len(times)):
        if times[k] < t_start_s:
            continue
        dt_us = (times[k] - times[k - 1]) * 1e6
        if dt_us > 1e-4:
            dr = (sigs[4][k] - sigs[4][k - 1]) * 1000.0 / dt_us
            dl = (sigs[5][k] - sigs[5][k - 1]) * 1000.0 / dt_us
            if dr > max_dvdt_r:
                max_dvdt_r = dr
            if dl > max_dvdt_l:
                max_dvdt_l = dl

    return {
        "waveform_samples": len(times),
        "per_branch": per_branch,
        "worst_branch": max_single_branch,
        "max_single_branch_abs_reverse_peak_mA": round(max_single_rev_mA, 4),
        "tb6_per_branch_strict_lt_10mA_pass": all(b["strict_lt_10mA_pass"] for b in per_branch.values()),
        "simultaneous_4branch_sum_abs_reverse_peak_mA": round(max_4br_sum_rev_mA, 4),
        "t_4branch_sum_peak_us": round(t_4br_sum_pk_us, 4) if t_4br_sum_pk_us is not None else None,
        "bus_coupling_observed": {
            "vbus_r_min_V": round(min(vr_win), 5) if vr_win else None,
            "vbus_r_max_V": round(max(vr_win), 5) if vr_win else None,
            "vbus_l_min_V": round(min(vl_win), 5) if vl_win else None,
            "vbus_l_max_V": round(max(vl_win), 5) if vl_win else None,
            "vbus_r_peak_slew_mV_per_us": round(max_dvdt_r, 3),
            "vbus_l_coupled_peak_slew_mV_per_us": round(max_dvdt_l, 3),
        },
    }


def build_primary_datasheet_ledger():
    """
    8 primary manufacturer PDFs downloaded and verified verbatim directly in R1-T.
    Every spec includes document number, revision, exact page citation, and PDF SHA-256.
    """
    return [
        {
            "candidate_id": "IC-01-LM66200DRLR",
            "role": "05_SCM SYS-IC-02 Primary Research Candidate (2x Dual-Input Power MUX)",
            "mpn": "TI LM66200DRLR",
            "qty_4cell_system": 2,
            "primary_pdf": {
                "filename": "TI_LM66200.pdf",
                "doc_id": "SLVSG04",
                "revision_date": "NOVEMBER 2021 (Package DRL0008A rev 4224486/G 11/2024)",
                "sha256": "0a70747e607286b215b82b35244d60eca9eba0a50728d83a96cbbc7fade75d85",
                "scm_citation_audit_note": "05_SCM S1 cited 'TI SLVSFZ5' alongside SHA256 0a70747e...; actual primary TI PDF matching SHA256 0a70747e... is SLVSG04 (November 2021).",
            },
            "package_and_pins": {
                "package": "SOT-5X3-8 (DRL0008A)",
                "max_xyz_mm": [2.20, 1.70, 0.60],
                "body_nominal_mm": [2.10, 1.60, 0.55],
                "pitch_mm": 0.50,
                "page_ref": "p.3 Table 5-1, p.18 Mechanical Data",
                "pinout": "1,5=GND; 2,7=VOUT; 3=VIN1; 4=ON_N; 6=VIN2; 8=ST (open-drain channel select indicator)",
                "pcb1_z2_apgr_fit": "Height 0.60mm MAX passes APG_R (<=0.74mm) & Z1/Z2/Z3; 2.50x2.00mm CrtYd fits B.Cu Z2/Z3 (FreeCAD 1.1.3 verified min_edge=1.47mm, min_obs=0.05mm, min_mech=0.15mm), PROVED_INFEASIBLE under F.Cu APG_R.",
            },
            "ratings_and_thermal": {
                "abs_max_V": "-0.3 to 6.0 V (VIN1, VIN2, VOUT, ON_N, ST), I_MAX = 2.5 A",
                "operating_V": "1.6 to 5.5 V",
                "operating_Tj_C": "-40 to +125 C (electrical tables guaranteed -40..+85 C / -40..+105 C as noted)",
                "esd": "+/-2000 V HBM, +/-500 V CDM",
                "thermal_RthetaJA_C_per_W": 111.5,
                "thermal_RthetaJB_C_per_W": 35.8,
                "page_ref": "p.4 Sec 6.1-6.4",
            },
            "electrical_and_rcb_guarantees": {
                "iq_typ_max_uA": "1.32/1.35 uA typ, 3.6/3.7 uA max (-40..85C, VIN=3.6V)",
                "isd_typ_max_uA": "0.05..0.1 uA typ, 1.3 uA max",
                "ron_3v3_mOhm": "40 mOhm typ, 48 mOhm max (25C), 55 mOhm max (-40..85C)",
                "v_rcb_rise_mV": "42 mV typ, 70 mV MAX (-40..105C, p.6 Sec 6.5)",
                "v_rcb_fall_mV": "17 mV min, 40 mV typ (p.6 Sec 6.5)",
                "i_rcb_peak_datasheet_A": "1.4 A typ, 4.0 A MAX (p.6 Sec 6.5)",
                "t_rcb_us": "2.0 us TYP ONLY — NO MAX GUARANTEED! Tested ONLY at VOUT > VINx + 1 V (p.6 Sec 6.6)",
                "low_overdrive_10_20mV_guarantee": "BLOCKED / NONE (comparator does not even trigger until V_OUT - V_IN >= 42 mV typ / 70 mV MAX!)",
                "por_uvlo_and_failure_mode": "Operating min 1.6 V; Sec 7.4 p.10 warns input collapse > 1 V/10 us when backup < 2.5 V forces device reset for t_D + t_SS = 2.5 ms blackout! No independent 38.1 mA current limiting (I_MAX=2.5 A).",
                "parallel_4cell_load_sharing": "FAIL — Sec 7.3.1 p.9 & Sec 7.4 p.10: single-active-channel automatic priority MUX (VIN1>VIN2 -> VOUT=VIN1; VIN2>VIN1 -> VOUT=VIN2; t_SW = 6.2 us typ, NO MAX). Cannot simultaneously share VIN1+VIN2 -> caps 4-cell pack at 2 active cells (76.2 mA max) and single-temple at 1 active cell (38.1 mA max)!",
                "dc_reverse_current_before_trip_mA": {
                    "physics_formula": "I_rev,trip = V_RCB,R / R_ON (IC senses V_OUT - V_IN across its OWN internal R_ON; upstream battery DCIR 0.44-0.55 ohm HIDES reverse drop from the IC comparator!)",
                    "typ_42mV_over_40mOhm_mA": 1050.0,
                    "max_70mV_over_48mOhm_mA": 1458.3,
                    "matches_datasheet_I_RCB": "TI SLVSG04 p.6 explicitly specifies I_RCB = 1.4 A typ / 4.0 A MAX!",
                    "permanent_nontrip_dc_latch_risk": "Any reverse current < 1.458 A (e.g. -1.378 A on LR in T1-05!) NEVER reaches V_RCB,R = 70 mV MAX across 48 mOhm -> LM66200 stays permanently latched ON in DC reverse conduction!",
                    "vs_tb6_10mA_gate": "CATASTROPHIC FAIL (105x to 146x ABOVE 10 mA EVEN AT ZERO dV/dt DC!)",
                },
                "mandatory_external_caps": "SLVSG04 Sec 9 p.13 recommends 1 uF on VIN1, VIN2, VOUT (adds >=4x C_IN 0201/0402).",
                "vendor_ngspice_model_available": False,
            },
            "necessary_conditions_verdict": "FAIL_ELIMINATED_STOP_LAYOUT",
            "fatal_failure_reasons": [
                "TOPOLOGY_FAIL: Single-active-channel priority MUX breaks frozen 4-cell 400 mW (needs 4 cells), 3-cell 320 mW (needs 3 cells), and single-temple 2-cell 190/170 mW (needs 2 cells).",
                "TB6_DC_AND_TRANSIENT_FAIL: V_RCB,R = 42 mV typ / 70 mV MAX across internal R_ON = 40..48 mOhm requires I_rev,trip = 1.05..1.46 A DC JUST TO TRIP (matching TI SLVSG04 p.6 I_RCB = 1.4 A typ / 4.0 A MAX!); upstream battery DCIR hides reverse drop so reverse currents < 1.46 A stay permanently latched ON in DC reverse conduction, and transient peaks reach 1.06..1.59 A (>100x over TB6 < 10 mA)!",
                "GUARANTEE_BLOCKED: t_RCB MAX, t_SW MAX, low-OD response, and unencrypted ngspice SPICE model are ALL absent.",
            ],
        },
        {
            "candidate_id": "IC-02-TPS2116DRLR",
            "role": "TI Pin/Silicon Peer to LM66200 (2x Dual-Input Power MUX)",
            "mpn": "TI TPS2116DRLR",
            "qty_4cell_system": 2,
            "primary_pdf": {
                "filename": "TI_TPS2116.pdf",
                "doc_id": "SLVSFG1A",
                "revision_date": "MAY 2021 (Rev A)",
                "sha256": "5babd88afb84e2e65c9c0da23b75f85758c0c730e34102a0fb746ac9573ed1d5",
            },
            "package_and_pins": {
                "package": "SOT-5X3-8 (DRL0008A)",
                "max_xyz_mm": [2.20, 1.70, 0.60],
                "pitch_mm": 0.50,
                "page_ref": "p.3, p.22",
                "pinout": "1=GND; 2,7=VOUT; 3=VIN1; 4=PR1; 5=MODE; 6=VIN2; 8=ST",
                "pcb1_z2_apgr_fit": "Same DRL0008A 2.20x1.70x0.60mm MAX as LM66200.",
            },
            "ratings_and_thermal": {
                "abs_max_V": "-0.3 to 6.0 V, I_MAX = 2.5 A",
                "operating_V": "1.6 to 5.5 V",
                "operating_Tj_C": "-40 to +125 C",
                "thermal_RthetaJA_C_per_W": 111.5,
                "page_ref": "p.4-5",
            },
            "electrical_and_rcb_guarantees": {
                "iq_typ_max_uA": "1.32 uA typ, 3.6 uA max",
                "ron_3v3_mOhm": "40 mOhm typ, 48 mOhm max (25C) / 55 mOhm max (-40..85C)",
                "v_rcb_rise_mV": "42 mV typ, 70 mV MAX (p.6)",
                "i_rcb_peak_datasheet_A": "1.4 A typ, 4.0 A MAX (p.6)",
                "t_rcb_us": "2.0 us TYP ONLY — NO MAX GUARANTEED! (p.7)",
                "low_overdrive_10_20mV_guarantee": "BLOCKED / NONE",
                "por_uvlo_and_failure_mode": "Same single-active-channel break-before-make priority MUX silicon family as LM66200 (p.10-12).",
                "parallel_4cell_load_sharing": "FAIL — Single-active-channel priority MUX (cannot load-share VIN1+VIN2).",
                "dc_reverse_current_before_trip_mA": {"typ_42mV_over_40mOhm_mA": 1050.0, "max_70mV_over_48mOhm_mA": 1458.3, "matches_datasheet_I_RCB": "1.4 A typ / 4.0 A MAX"},
                "vendor_ngspice_model_available": False,
            },
            "necessary_conditions_verdict": "FAIL_ELIMINATED_STOP_LAYOUT",
            "fatal_failure_reasons": [
                "Identical silicon topology & RCB failures as LM66200DRLR (single-active-channel MUX + V_RCB,R 42/70 mV + unguaranteed t_RCB 2 us typ).",
            ],
        },
        {
            "candidate_id": "IC-03-LM66100DCKR",
            "role": "Single-Channel Integrated Ideal Diode Peer (4x)",
            "mpn": "TI LM66100DCKR",
            "qty_4cell_system": 4,
            "primary_pdf": {
                "filename": "TI_LM66100.pdf",
                "doc_id": "SLVSEZ8A",
                "revision_date": "JUNE 2019 (Rev A)",
                "sha256": "83c17370a97b85ecebe20605da0b955d4ff6f9a474e9692b611a6685d7ad0f00",
            },
            "package_and_pins": {
                "package": "SC-70-6 (DCK0006A)",
                "max_xyz_mm": [2.15, 2.40, 1.10],
                "pitch_mm": 0.65,
                "page_ref": "p.3, p.20",
                "pinout": "1=CE_N; 2=GND; 3=ST; 4=VOUT; 5=VOUT; 6=VIN",
                "pcb1_z2_apgr_fit": "FAIL HEIGHT: 1.10 mm MAX violates APG_R (<=0.74mm), Z3 (<=0.75mm), F.Cu Front (<=0.86mm), and Z2 tall-budget.",
            },
            "ratings_and_thermal": {
                "abs_max_V": "-0.3 to 6.0 V, I_MAX = 1.5 A",
                "operating_V": "1.5 to 5.5 V",
                "operating_Tj_C": "-40 to +125 C",
                "thermal_RthetaJA_C_per_W": 212.9,
                "page_ref": "p.4",
            },
            "electrical_and_rcb_guarantees": {
                "iq_typ_max_uA": "0.15 uA typ, 1.3 uA max (4x = 5.2 uA max -> very low Iq)",
                "ron_3v3_mOhm": "79 mOhm typ, 95 mOhm max",
                "v_rcb_rise_mV": "V_OFF = 35 mV typ, 80 mV MAX (p.5 Sec 6.5)",
                "v_on_re_enable_mV": "V_ON = -250 mV min, -150 mV typ, -80 mV max (body diode 0.5-1.1 V conducts during onset!)",
                "i_rcb_peak_datasheet_A": "0.5 A typ, 1.0 A MAX (p.5)",
                "t_rcb_us": "t_OFF = 2.0 us TYP ONLY — NO MAX GUARANTEED! (p.6)",
                "low_overdrive_10_20mV_guarantee": "BLOCKED / NONE",
                "parallel_4cell_load_sharing": "CONDITIONAL_PASS (4 independent channels can share, but -150/-250 mV turn-on hysteresis degrades sharing threshold).",
                "dc_reverse_current_before_trip_mA": {"typ_35mV_over_79mOhm_mA": 443.0, "max_80mV_over_95mOhm_mA": 842.1, "matches_datasheet_I_RCB": "0.5 A typ / 1.0 A MAX"},
                "vendor_ngspice_model_available": False,
            },
            "necessary_conditions_verdict": "FAIL_ELIMINATED_STOP_LAYOUT",
            "fatal_failure_reasons": [
                "TB6_DC_AND_TRANSIENT_FAIL: V_OFF = 35 typ / 80 mV MAX across R_ON = 79..95 mOhm requires 443..842 mA DC just to trip (matching SLVSEZ8A I_RCB = 0.5/1.0 A) and hits ~979 mA transient at t_OFF = 2 us typ (NO MAX).",
                "HEIGHT_FAIL: 1.10 mm MAX SC-70-6 violates APG_R / Z3 / F.Cu Front and requires 4 tall packages (2 per board).",
            ],
        },
        {
            "candidate_id": "IC-04-LM73100RPWR",
            "role": "Single-Channel Active-ORing Ideal Diode / eFuse Peer (4x)",
            "mpn": "TI LM73100RPWR",
            "qty_4cell_system": 4,
            "primary_pdf": {
                "filename": "TI_LM7310.pdf",
                "doc_id": "SNOSDC0A",
                "revision_date": "DECEMBER 2020 (Rev A)",
                "sha256": "ebb2f673f8cf94c426618d00222b697fb7d2b1c1f2f1449ad4ca11388f10333d",
            },
            "package_and_pins": {
                "package": "VQFN-HR 10-pin (RPW0010A)",
                "max_xyz_mm": [2.10, 2.10, 1.00],
                "pitch_mm": 0.40,
                "page_ref": "p.3, p.49",
                "pinout": "1,2=IN; 3=EN/UVLO; 4=OVLO; 5=GND; 6=PG_N; 7=IMON; 8=ILIM; 9,10=OUT",
                "pcb1_z2_apgr_fit": "FAIL HEIGHT & AREA: 2.10x2.10x1.00 mm MAX fails APG_R/Z3/F.Cu Front and requires 2 tall 2.50x2.50 CrtYd packages on PCB1 Z2 (already 2/4 full!).",
            },
            "ratings_and_thermal": {
                "abs_max_V": "-0.3 to 28 V (IN/OUT), I_LIM = 0.6..5.5 A (cannot set 38.1 mA!)",
                "operating_V": "2.7 to 23 V",
                "operating_Tj_C": "-40 to +125 C",
                "thermal_RthetaJA_C_per_W": 60.4,
                "page_ref": "p.5",
            },
            "electrical_and_rcb_guarantees": {
                "iq_typ_max_uA": "I_Q(ON) = 347 uA typ / 492 uA max @ 2.7 V + I_OUTLKG(RCB) = 247.6 / 322 uA (p.6) -> 4x = 1.39..1.97 mA (~5.1..7.3 mW, WORSE than discrete 2.58 mW!)",
                "ron_3v3_mOhm": "28 mOhm typ, 48 mOhm max",
                "v_rcb_rise_mV": "V_REVTH = -29.3 mV typ, -36.5 mV MAX (p.6)",
                "t_rcb_us": "t_RCB = 1.0 us TYP ONLY — NO MAX GUARANTEED! (p.7)",
                "low_overdrive_10_20mV_guarantee": "BLOCKED / NONE",
                "parallel_4cell_load_sharing": "PASS (Active ORing supported, p.32).",
                "dc_reverse_current_before_trip_mA": {"typ_29p3mV_over_28mOhm_mA": 1046.4, "max_36p5mV_over_48mOhm_mA": 760.4},
                "vendor_ngspice_model_available": False,
            },
            "necessary_conditions_verdict": "FAIL_ELIMINATED_STOP_LAYOUT",
            "fatal_failure_reasons": [
                "TB6_DC_AND_TRANSIENT_FAIL: V_REVTH = 29.3 typ / 36.5 mV MAX across R_ON = 28..48 mOhm requires 760..1046 mA DC to trip and hits ~794 mA transient at t_RCB = 1 us typ (NO MAX).",
                "IQ_REGRESSION_FAIL: 4x quiescent power 5.1..7.3 mW exceeds discrete P02-C2 (2.58 mW) and worsens single-cell 80/100 mW power budget!",
                "HEIGHT_AND_AREA_FAIL: 2.10x2.10x1.00 mm MAX x2 on PCB1 fails Z2/APG_R/Z3.",
            ],
        },
        {
            "candidate_id": "IC-05-TPS25210RPWR",
            "role": "Single-Channel Ideal Diode / eFuse Peer (4x)",
            "mpn": "TI TPS25210A/LRPWR",
            "qty_4cell_system": 4,
            "primary_pdf": {
                "filename": "TI_TPS2521.pdf",
                "doc_id": "SLVSFX8A",
                "revision_date": "MARCH 2022 (Rev A)",
                "sha256": "cc2cce7abd8ac2deea3e81b950c874f3e2a58073c66f7b62f97235b0acc53e10",
            },
            "package_and_pins": {
                "package": "VQFN-HR 10-pin (RPW0010A)",
                "max_xyz_mm": [2.10, 2.10, 1.00],
                "pitch_mm": 0.40,
                "page_ref": "p.4, p.47",
                "pinout": "1,2=IN; 3=EN/UVLO; 4=OVLO; 5=GND; 6=PG_N; 7=IMON; 8=ILIM; 9,10=OUT",
                "pcb1_z2_apgr_fit": "FAIL HEIGHT & AREA (same 2.10x2.10x1.00 mm MAX RPW0010A as LM73100).",
            },
            "ratings_and_thermal": {
                "abs_max_V": "-0.3 to 20 V, I_LIM min = 0.5 A",
                "operating_V": "2.7 to 18 V",
                "operating_Tj_C": "-40 to +125 C",
                "thermal_RthetaJA_C_per_W": 60.4,
                "page_ref": "p.5-6",
            },
            "electrical_and_rcb_guarantees": {
                "iq_typ_max_uA": "I_Q(ON) = 411 uA typ / 593 uA max (p.7) -> 4x = 6.1..8.8 mW (WORSE than discrete 2.58 mW!)",
                "ron_3v3_mOhm": "28 mOhm typ, 48 mOhm max",
                "v_rcb_rise_mV": "V_REVTH = -29.1 mV typ, -36.5 mV MAX (p.8)",
                "t_rcb_us": "t_RCB = 1.0 us TYP ONLY — NO MAX GUARANTEED! (p.9)",
                "low_overdrive_10_20mV_guarantee": "BLOCKED / NONE",
                "parallel_4cell_load_sharing": "PASS",
                "dc_reverse_current_before_trip_mA": {"typ_29p1mV_over_28mOhm_mA": 1039.3, "max_36p5mV_over_48mOhm_mA": 760.4},
                "vendor_ngspice_model_available": False,
            },
            "necessary_conditions_verdict": "FAIL_ELIMINATED_STOP_LAYOUT",
            "fatal_failure_reasons": [
                "Same TB6 DC/transient FAIL (V_REVTH 29.1/36.5 mV, t_RCB 1 us typ NO MAX), worse Iq (6.1..8.8 mW), and 1.00 mm height FAIL as LM73100.",
            ],
        },
        {
            "candidate_id": "IC-06-LTC4415EDHC",
            "role": "Dual Independent Ideal Diode Peer (2x)",
            "mpn": "ADI LTC4415EDHC#PBF",
            "qty_4cell_system": 2,
            "primary_pdf": {
                "filename": "ADI_LTC4415.pdf",
                "doc_id": "4415fa",
                "revision_date": "Rev A, 04/2012",
                "sha256": "e35970b1d556a4ba92a5770a6e2cef88ab9e538e3f6fd580e2da9e8defd34831",
            },
            "package_and_pins": {
                "package": "DFN-16 (DHC)",
                "max_xyz_mm": [5.10, 3.10, 0.80],
                "pitch_mm": 0.50,
                "page_ref": "p.2, p.17",
                "pinout": "Dual independent IN1/OUT1 & IN2/OUT2 + EN1/EN2_N + CLIM1/2 + STAT1/2 + WARN1/2 + EPAD GND",
                "pcb1_z2_apgr_fit": "FAIL GEOMETRY: 5.10 x 3.10 x 0.80 mm MAX exceeds PCB1 Z2 CMER (2.64 x 3.105 mm) AND APG_R (<=0.74mm) / Z3 (<=0.75mm)!",
            },
            "ratings_and_thermal": {
                "abs_max_V": "-0.3 to 6.0 V, I_LIM programmable 0.5..4.0 A (cannot set 38.1 mA)",
                "operating_V": "1.7 to 5.5 V",
                "operating_Tj_C": "-40 to +125 C",
                "thermal_RthetaJA_C_per_W": 43.0,
                "page_ref": "p.2",
            },
            "electrical_and_rcb_guarantees": {
                "iq_typ_max_uA": "44 uA typ, 75 uA max per IC (2x = 150 uA max ~0.55 mW)",
                "ron_3v3_mOhm": "50 mOhm typ, 75 mOhm max",
                "v_rcb_rise_mV": "V_RTO = -50 mV min, -30 mV typ, -10 mV max (p.3 -> up to 50 mV reverse voltage before turn-off!)",
                "t_rcb_us": "t_OFF = 2.0 us TYP ONLY — NO MAX GUARANTEED! (p.3)",
                "low_overdrive_10_20mV_guarantee": "BLOCKED / NONE",
                "parallel_4cell_load_sharing": "PASS (dual independent ideal diodes support load sharing, p.15 Fig 8).",
                "dc_reverse_current_before_trip_mA": {"typ_30mV_over_50mOhm_mA": 600.0, "max_50mV_over_75mOhm_mA": 666.7},
                "mandatory_external_caps": "Requires 4.7 uF ceramic on EVERY IN and OUT pin (p.7 -> +8 caps!).",
                "vendor_ngspice_model_available": False,
            },
            "necessary_conditions_verdict": "FAIL_ELIMINATED_STOP_LAYOUT",
            "fatal_failure_reasons": [
                "TB6_DC_AND_TRANSIENT_FAIL: V_RTO up to 50 mV across R_ON = 50..75 mOhm requires 600..667 mA DC to trip and hits ~816 mA transient at t_OFF = 2 us typ (NO MAX).",
                "GEOMETRY_FAIL: 5.10 x 3.10 x 0.80 mm MAX cannot physically fit PCB1 Z2 CMER (2.64 x 3.105 mm).",
            ],
        },
        {
            "candidate_id": "IC-07-LTC4413EDD",
            "role": "Dual Independent Low-Iq Ideal Diode Peer (2x)",
            "mpn": "ADI LTC4413EDD#PBF",
            "qty_4cell_system": 2,
            "primary_pdf": {
                "filename": "ADI_LTC4413.pdf",
                "doc_id": "4413fd",
                "revision_date": "Rev D, 07/2015",
                "sha256": "5cae088218f6f6787378b4c5d2007c739c4ff1a56bfe6a071bc42b93554f70db",
            },
            "package_and_pins": {
                "package": "DFN-10 (DD 3mm x 3mm)",
                "max_xyz_mm": [3.10, 3.10, 0.80],
                "pitch_mm": 0.50,
                "page_ref": "p.2, p.12",
                "pinout": "1=INA; 2=ENBA; 3,11(EPAD)=GND; 4=ENBB; 5=INB; 6=OUTB; 7,8=NC; 9=STAT; 10=OUTA",
                "pcb1_z2_apgr_fit": "FAIL GEOMETRY: 3.10 x 3.10 x 0.80 mm MAX (pad span 3.55 mm) exceeds PCB1 Z2 CMER (2.64 x 3.105 mm) AND APG_R (<=0.74mm) / Z3 (<=0.75mm)!",
            },
            "ratings_and_thermal": {
                "abs_max_V": "-0.3 to 6.0 V, I_OC = 1.8 A min (2.6 A typ)",
                "operating_V": "2.5 to 5.5 V (UVLO turn-on <= 2.4 V, turn-off >= 1.7 V, p.2)",
                "operating_Tj_C": "-40 to +85 C guaranteed (0..85C spec, p.3 Note 2)",
                "thermal_RthetaJA_C_per_W": 40.0,
                "page_ref": "p.2-3",
            },
            "electrical_and_rcb_guarantees": {
                "iq_typ_max_uA": "I_QF = 25 uA typ, 40 uA max (2x = 80 uA max ~0.30 mW)",
                "ileak_rev_uA": "-1..+1 uA (V_IN=0, V_OUT=5.5V, p.3)",
                "ron_3v6_mOhm": "100 mOhm typ / 140 mOhm max (R_FWD reg), 140/200 mOhm (R_ON @ 1A), V_FWD = 28/38 mV",
                "v_rcb_rise_mV": "V_RTO = -5 mV min, +10 mV MAX (V_OUT - V_IN @ 3.6 V, p.3)",
                "t_rcb_us": "t_OFF = 4.0 us TYP ONLY (Note 7 guaranteed by design, NO MAX! p.3; p.5 G12 ENB turn-off 16 us; p.8 'Slow Response Time' EXPLICITLY WARNS: should NOT be used in high slew rate / fast transient environments!)",
                "low_overdrive_10_20mV_guarantee": "BLOCKED / NONE (datasheet p.8 explicitly disqualifies high slew-rate transients)",
                "parallel_4cell_load_sharing": "PASS (dual independent ideal diodes support load sharing, p.9 Table 1 & p.10 Fig 3).",
                "dc_reverse_current_before_trip_mA": {"max_10mV_over_140mOhm_mA": 71.4, "max_10mV_over_100mOhm_mA": 100.0},
                "mandatory_external_caps": "p.6 requires >=1 uF on INA/INB and >=4.7 uF (>=1 mOhm ESR) on OUTA/OUTB + slew < 0.5 V/us.",
                "vendor_ngspice_model_available": False,
            },
            "necessary_conditions_verdict": "FAIL_ELIMINATED_STOP_LAYOUT",
            "fatal_failure_reasons": [
                "TB6_DC_AND_TRANSIENT_FAIL: Even with V_RTO <= 10 mV across R_FWD = 100..140 mOhm, DC trip current is 71..100 mA (>7x over 10 mA!), and slow 4 us typ turn-off (NO MAX; p.8 explicitly warns against fast slew rates) drives ~281 mA peak under 50 mV/us!",
                "GEOMETRY_FAIL: 3.10 x 3.10 x 0.80 mm MAX (3.55 mm pad span) exceeds PCB1 Z2 CMER (2.64 x 3.105 mm).",
            ],
        },
        {
            "candidate_id": "IC-08-MAX40200",
            "role": "Ultra-Small Single-Channel Ideal Diode Peer (4x)",
            "mpn": "ADI MAX40200ANS+ / MAX40200AUK+",
            "qty_4cell_system": 4,
            "primary_pdf": {
                "filename": "ADI_MAX40200.pdf",
                "doc_id": "19-8728",
                "revision_date": "Rev 4, 02/2023",
                "sha256": "fb6e606b8093cb6db8644e9e320b35c36d4a3486dd7ed09b625b0b718ff49c46",
            },
            "package_and_pins": {
                "package": "4-WLP (0.73x0.73x0.50 mm, 0.35 mm pitch -> POFV/HDI!) OR SOT23-5 (2.95x3.00x1.45 mm MAX)",
                "max_xyz_mm": [0.73, 0.73, 0.50],
                "alt_sot23_max_xyz_mm": [2.95, 3.00, 1.45],
                "pitch_mm": 0.35,
                "page_ref": "p.1, p.10-12",
                "pinout": "A1=VDD; A2=EN; B1=OUT; B2=GND (WLP-4)",
                "pcb1_z2_apgr_fit": "4-WLP 0.35 mm bump pitch requires POFV/HDI (violates ordinary-TH-first); SOT23-5 1.45 mm FAILS height everywhere!",
            },
            "ratings_and_thermal": {
                "abs_max_V": "-0.3 to 6.0 V, I_MAX = 1.0 A",
                "operating_V": "1.5 to 5.5 V",
                "operating_Tj_C": "-40 to +125 C",
                "thermal_RthetaJA_C_per_W": 115.0,
                "page_ref": "p.2",
            },
            "electrical_and_rcb_guarantees": {
                "iq_typ_max_uA": "7 uA typ, 18 uA max @ 3.3 V (4x = 72 uA max ~0.26 mW)",
                "ron_3v3_mOhm": "120 mOhm typ (V_FWD ~ 43 mV @ 100 mA)",
                "v_rcb_rise_mV": "V_OFF_REV = 20 mV TYP ONLY (NO MAX! p.2)",
                "t_rcb_us": "NO t_RCB SPECIFIED! Enable = 65 us typ, Disable = 1.6 ms typ (p.3; p.9 states reverse turn-off time is comparable to enable/disable -> massive >1 A reverse surge!)",
                "cout_max_stability_uF": "MAX 100 uF (p.3) — VIOLATES frozen 264 uF system bus capacitance!",
                "low_overdrive_10_20mV_guarantee": "BLOCKED / NONE",
                "parallel_4cell_load_sharing": "PASS (4 independent channels), but C_OUT <= 100 uF stability limit FAILS 264 uF bus!",
                "dc_reverse_current_before_trip_mA": {"typ_20mV_over_120mOhm_mA": 166.7, "max": "UNSPECIFIED"},
                "vendor_ngspice_model_available": False,
            },
            "necessary_conditions_verdict": "FAIL_ELIMINATED_STOP_LAYOUT",
            "fatal_failure_reasons": [
                "TB6_CATASTROPHIC_FAIL: No t_RCB spec (65 us..1.6 ms turn-off) + unguaranteed 20 mV typ V_OFF drives >1 A reverse current under 24/50 mV/us!",
                "BUS_CAP_STABILITY_FAIL: Datasheet p.3 limits C_OUT <= 100 uF vs frozen 264 uF bus.",
                "DFM_OR_HEIGHT_FAIL: 0.35 mm WLP forces POFV/HDI; SOT23-5 1.45 mm violates all height zones.",
            ],
        },
    ]


def build_functional_equivalence_matrix():
    return {
        "frozen_system_requirements": {
            "F1_4cell_independent_charging": "4x independent chargers (2x PCB1 + 2x PCB2; BQ25170DSGR baseline, separate from ideal-diode block).",
            "F2_4cell_independent_protection_and_38p1mA_clim": "4x BQ2970x + CSD85301Q2 primary pack protection AND 4x 38.1 mA active hardware current limiters (SGM8199A2 + TLV9041 + DMG2301L) MUST remain intact upstream of ideal diodes — NO commercial ideal diode IC offers 38.1 mA precision limiting.",
            "F3_simultaneous_4cell_parallel_load_sharing": "All 4 cells (4x38.1=152.4 mA for 400 mW), any 3 cells (114.3 mA for 320 mW), and any 2 cells on one temple (76.2 mA for 190/170 mW) MUST simultaneously share load without ping-pong collapse.",
            "F4_strict_per_branch_tb6_lt_10mA": "Every individual branch (RB, RR, LB, LR) MUST maintain |I_rev_peak| < 10.0 mA under DC, asymmetric voltages/DCIR, finite bus impedance, async hot-plug/detach, and 24/50 mV/us pressure, plus <= -15 mV steady reverse blocking.",
            "F5_dual_quick_release_and_hw_fast_shed": "Mechanical DET_L/DET_R + U19/U39/U40/U41 hardware fast-shed chain remains independent; ideal-diode IC ST pin does NOT replace DET or UVLO fast-shed.",
            "F6_frozen_264uF_bus_and_low_iq": "Must be stable on frozen 264 uF split bus (132+132 uF across Brow FPC) and not worsen single-cell 80/100 mW static budget (>2.58 mW).",
            "F7_pcb1_pcb2_geometry_and_ordinary_th": "Must fit PCB1/PCB2 Z-height (APG_R <=0.74mm, Z3 <=0.75mm, F.Cu Front <=0.86mm) and ordinary-TH-first DFM (no 0.35 mm WLP/HDI).",
        },
        "candidate_gate_matrix": [
            {"candidate": "Discrete P02-C2 (Opt1 TLV9022 / Opt2 MCP6566)", "F1": "PASS", "F2": "PASS", "F3_parallel_4cell": "PASS", "F4_tb6_model_and_guarantee": "MIXED / NEW_HOTPLUG_FAIL (24/50mV/us asym finite-bus 2.65-3.49 mA PASS; REAL 4.15V->3.20/3.35V hot-plug FAILS at -82.55/-83.86 mA on RR & -26.85 mA on RB due to AC-clamp pre-trip defect R1T-HW-P02C2-ACCLAMP-PRETRIP-01; 50ns fast bounce LB=-35.68 mA; LOW_OD_MAX_TPD BLOCKED!)", "F5": "PASS", "F6_bus_iq": "PASS (2.58 mW)", "F7_pcb1_geom": "PROVED_INFEASIBLE_ON_FROZEN_PCB1_Z2", "overall": "RETAIN_ISOLATED_WITH_BLOCKERS_AND_NEW_HOTPLUG_DEFECT"},
            {"candidate": "2x TI LM66200DRLR (05_SCM SYS-IC-02)", "F1": "PASS", "F2": "REQUIRES_4x_CLIM_RETAINED", "F3_parallel_4cell": "FAIL (Single-Active-Channel Priority MUX -> max 2 cells total / 1 cell per temple!)", "F4_tb6_model_and_guarantee": "FAIL (DC trip 1.05-1.46 A = V_RCB/R_ON; Permanent DC latch <1.46A; Transient 1.06-1.59 A; t_RCB MAX ABSENT)", "F5": "PASS_WITH_EXT_SHED", "F6_bus_iq": "PASS (0.03 mW)", "F7_pcb1_geom": "PASS_B_CU_Z2_Z3_ONLY", "overall": "FAIL_ELIMINATED_STOP_LAYOUT"},
            {"candidate": "2x TI TPS2116DRLR", "F1": "PASS", "F2": "REQUIRES_4x_CLIM_RETAINED", "F3_parallel_4cell": "FAIL (Single-Active-Channel Priority MUX)", "F4_tb6_model_and_guarantee": "FAIL (DC trip 1.05-1.46 A; t_RCB MAX ABSENT)", "F5": "PASS_WITH_EXT_SHED", "F6_bus_iq": "PASS (0.03 mW)", "F7_pcb1_geom": "PASS_B_CU_Z2_Z3_ONLY", "overall": "FAIL_ELIMINATED_STOP_LAYOUT"},
            {"candidate": "4x TI LM66100DCKR", "F1": "PASS", "F2": "REQUIRES_4x_CLIM_RETAINED", "F3_parallel_4cell": "CONDITIONAL (-150/-250 mV turn-on hysteresis)", "F4_tb6_model_and_guarantee": "FAIL (DC trip 443-842 mA; Transient ~979 mA; t_OFF MAX ABSENT)", "F5": "PASS_WITH_EXT_SHED", "F6_bus_iq": "PASS (0.02 mW)", "F7_pcb1_geom": "FAIL (1.10 mm height)", "overall": "FAIL_ELIMINATED_STOP_LAYOUT"},
            {"candidate": "4x TI LM73100RPWR", "F1": "PASS", "F2": "REQUIRES_4x_CLIM_RETAINED", "F3_parallel_4cell": "PASS (Active ORing)", "F4_tb6_model_and_guarantee": "FAIL (DC trip 760-1046 mA; Transient ~794 mA; t_RCB MAX ABSENT)", "F5": "PASS_WITH_EXT_SHED", "F6_bus_iq": "FAIL (5.1-7.3 mW > discrete!)", "F7_pcb1_geom": "FAIL (1.00 mm height x2 PCB1)", "overall": "FAIL_ELIMINATED_STOP_LAYOUT"},
            {"candidate": "4x TI TPS25210A/LRPWR", "F1": "PASS", "F2": "REQUIRES_4x_CLIM_RETAINED", "F3_parallel_4cell": "PASS (Active ORing)", "F4_tb6_model_and_guarantee": "FAIL (DC trip 760-1039 mA; Transient ~794 mA; t_RCB MAX ABSENT)", "F5": "PASS_WITH_EXT_SHED", "F6_bus_iq": "FAIL (6.1-8.8 mW > discrete!)", "F7_pcb1_geom": "FAIL (1.00 mm height x2 PCB1)", "overall": "FAIL_ELIMINATED_STOP_LAYOUT"},
            {"candidate": "2x ADI LTC4415EDHC", "F1": "PASS", "F2": "REQUIRES_4x_CLIM_RETAINED", "F3_parallel_4cell": "PASS (Dual Independent)", "F4_tb6_model_and_guarantee": "FAIL (DC trip 600-667 mA; Transient ~816 mA; t_OFF MAX ABSENT)", "F5": "PASS_WITH_EXT_SHED", "F6_bus_iq": "PASS (0.55 mW; +8x 4.7uF caps)", "F7_pcb1_geom": "FAIL (5.10x3.10x0.80 mm > Z2 CMER)", "overall": "FAIL_ELIMINATED_STOP_LAYOUT"},
            {"candidate": "2x ADI LTC4413EDD", "F1": "PASS", "F2": "REQUIRES_4x_CLIM_RETAINED", "F3_parallel_4cell": "PASS (Dual Independent)", "F4_tb6_model_and_guarantee": "FAIL (DC trip 71-100 mA; Slow 4 us typ turn-off ~281 mA; p.8 warns against fast slew!)", "F5": "PASS_WITH_EXT_SHED", "F6_bus_iq": "PASS (0.30 mW; +8 caps)", "F7_pcb1_geom": "FAIL (3.10x3.10x0.80 mm > Z2 CMER)", "overall": "FAIL_ELIMINATED_STOP_LAYOUT"},
            {"candidate": "4x ADI MAX40200", "F1": "PASS", "F2": "REQUIRES_4x_CLIM_RETAINED", "F3_parallel_4cell": "PASS", "F4_tb6_model_and_guarantee": "FAIL (DC trip 167 mA typ; No t_RCB; 65us-1.6ms turn-off -> ~1.71 A reverse peak!)", "F5": "PASS_WITH_EXT_SHED", "F6_bus_iq": "FAIL (C_OUT max 100 uF < 264 uF!)", "F7_pcb1_geom": "FAIL (0.35 mm WLP=HDI / SOT23=1.45 mm)", "overall": "FAIL_ELIMINATED_STOP_LAYOUT"},
        ],
    }


def make_lm66200_parallel_fail_cir(case_id: str, mode: str) -> str:
    """
    mode = '4cell_400mW' or '2cell_190mW_detach'
    Uses real 4x HALO_BRANCH_CLIM_ONLY (38.1mA/cell) + 2x LM66200_BEHAV_SLVSG04 +
    asymmetric voltages/DCIR + finite coupled Brow FPC (0.18 ohm / 15 nH) + 264uF (132+132uF).
    """
    dat_rel = f"../waveforms/{case_id}.dat"
    if mode == "4cell_400mW":
        p_load = 0.400
        l_sw = "V_l_det n_ldet 0 DC 3.3"  # Left temple stays attached
        title = "T1-01 LM66200 4-Cell 400mW Parallel Sharing Topology Failure Proof"
    else:
        p_load = 0.190
        l_sw = "V_l_det n_ldet 0 PWL(0 3.3 5.0m 3.3 5.01m 0.0 30m 0.0)"  # Left temple detaches at 5ms!
        title = "T1-02 LM66200 Single-Temple Detach 190mW 2-Cell Sharing Failure Proof"

    return f"""* {title}
.include ../lib/halo_ic01_r1t_integrated_eval.lib
.temp 27.0
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 cshunt=1e-12 trtol=7

* Reference for frozen PACK-142 active hardware current limiters (Vref_cl = 1.250 V, SGM8199A2 gain=100 V/V:
* RB/LB mini cells RSENSE=0.330 ohm -> 37.88 mA; RR/LR main cells RSENSE=0.215 ohm -> 58.14 mA; matches R1-S/R1-R!)
V_ref_cl vref_cl 0 DC 1.250

* Right Temple (PCB1): Asymmetric voltages & DCIR + SLVSG04 p.13 mandatory 1uF VIN1/VIN2 bypass + Pogo
V_rb n_rb0 0 DC 3.45
R_rb n_rb0 n_rb_in 0.440
X_cl_rb n_rb_in n_rb_cl vref_cl 0 HALO_BRANCH_CLIM_ONLY PARAMS: RSENSE=0.330
C_in_rb n_rb_cl 0 1u
V_rr n_rr0 0 DC 3.40
R_rr n_rr0 n_rr_in 0.550
X_cl_rr n_rr_in n_rr_cl vref_cl 0 HALO_BRANCH_CLIM_ONLY PARAMS: RSENSE=0.215
C_in_rr n_rr_cl 0 1u
X_lm_r n_rb_cl n_rr_cl n_r_out 0 LM66200_BEHAV_SLVSG04 PARAMS: RON=0.048 VRCBR=0.042 VRCBF=0.017 TRCB_US=2.0 TSW_US=6.2 VHYST=0.020 IQ_UA=3.7
R_pogo_r n_r_out n_r_pogo 0.050
L_pogo_r n_r_pogo vbus_r 3n

* Left Temple (PCB2): Asymmetric voltages & DCIR + SLVSG04 p.13 mandatory 1uF VIN1/VIN2 bypass + Pogo + detach
V_lb n_lb0 0 DC 3.48
R_lb n_lb0 n_lb_in 0.400
X_cl_lb n_lb_in n_lb_cl vref_cl 0 HALO_BRANCH_CLIM_ONLY PARAMS: RSENSE=0.330
C_in_lb n_lb_cl 0 1u
V_lr n_lr0 0 DC 3.42
R_lr n_lr0 n_lr_in 0.480
X_cl_lr n_lr_in n_lr_cl vref_cl 0 HALO_BRANCH_CLIM_ONLY PARAMS: RSENSE=0.215
C_in_lr n_lr_cl 0 1u
X_lm_l n_lb_cl n_lr_cl n_l_out 0 LM66200_BEHAV_SLVSG04 PARAMS: RON=0.048 VRCBR=0.042 VRCBF=0.017 TRCB_US=2.0 TSW_US=6.2 VHYST=0.020 IQ_UA=3.7
{l_sw}
S_det_l n_l_out n_l_sw n_ldet 0 SW_DET_T1
.model SW_DET_T1 SW(Ron=0.050 Roff=100Meg Vt=1.65 Vh=-0.3)
L_pogo_l n_l_sw vbus_l 3n

* Real Finite Coupled Bus (264uF frozen total = 132uF PCB1 + 132uF PCB2 across Brow FPC 0.18 ohm / 15 nH)
C_bus_r vbus_r n_esr_r 132u
R_esr_r n_esr_r 0 0.020
C_bus_l vbus_l n_esr_l 132u
R_esr_l n_esr_l 0 0.020
R_fpc_vsys vbus_r n_fpc_mid 0.180
L_fpc_vsys n_fpc_mid vbus_l 15n

* Constant-power system load on PCB1 V_SYS (ramps smoothly 0 -> {p_load} W over 2..4ms after CLIM settle, ~88% DCDC effective)
V_p_en n_pen 0 PWL(0 0 2.0m 0 4.0m 1.0 30m 1.0)
B_load vbus_r 0 I={{ V(n_pen) * ({p_load} / 0.88) / max(V(vbus_r), 1.5) * (0.5 + 0.5*tanh((V(vbus_r)-1.2)/0.1)) }}

.tran 20u 25m 0 20u
.control
run
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
let i_tot = i_rb + i_rr + i_lb + i_lr
meas tran vbus_r_min MIN v(vbus_r) FROM=2.0m TO=25.0m
meas tran vbus_r_end AVG v(vbus_r) FROM=20.0m TO=25.0m
meas tran vbus_l_min MIN v(vbus_l) FROM=2.0m TO=25.0m
meas tran i_tot_avg AVG i_tot FROM=8.0m TO=25.0m
meas tran i_rb_avg AVG i_rb FROM=8.0m TO=25.0m
meas tran i_rr_avg AVG i_rr FROM=8.0m TO=25.0m
meas tran i_lb_avg AVG i_lb FROM=8.0m TO=25.0m
meas tran i_lr_avg AVG i_lr FROM=8.0m TO=25.0m
set wr_vecnames
wrdata {dat_rel} i_rb i_rr i_lb i_lr v(vbus_r) v(vbus_l)
quit
.endc
.end
"""


def make_tb6_asym_finite_bus_cir(case_id: str, dut_type: str, slew_mv_us: float, params: dict) -> str:
    """
    Asymmetric low-SOC 4-battery voltages & DCIR + finite Brow FPC bus coupling (0.18 ohm / 15 nH)
    + split 132uF + 132uF bus caps + finite Pogo impedance (0.05 ohm / 3 nH).
    Surge injected onto PCB1 V_SYS_R at frozen 24 or 50 mV/us (3.15 -> 4.35 V).
    """
    dat_rel = f"../waveforms/{case_id}.dat"
    t_ramp_us = 1200.0 / slew_mv_us  # 1.20 V / slew_mv_us
    t_end_ramp_ms = 0.300 + t_ramp_us / 1000.0
    t_stop_ms = max(0.380, t_end_ramp_ms + 0.045)
    if dut_type == "max40200":
        t_stop_ms = max(0.460, t_end_ramp_ms + 0.120)
    temp_c = params.get("temp_c", 27.0)

    if dut_type == "lm66200":
        ron = params["ron"]
        vrcbr = params["vrcbr"]
        trcb = params["trcb_us"]
        dut_block = f"""
X_lm_r n_rb n_rr n_r_out 0 LM66200_BEHAV_SLVSG04 PARAMS: RON={ron} VRCBR={vrcbr} VRCBF=0.017 TRCB_US={trcb} TSW_US=6.2 VHYST=0.010 IQ_UA=3.7
X_lm_l n_lb n_lr n_l_out 0 LM66200_BEHAV_SLVSG04 PARAMS: RON={ron} VRCBR={vrcbr} VRCBF=0.017 TRCB_US={trcb} TSW_US=6.2 VHYST=0.010 IQ_UA=3.7
R_pogo_r n_r_out n_rp 0.050
L_pogo_r n_rp vbus_r 3n
R_pogo_l n_l_out n_lp 0.050
L_pogo_l n_lp vbus_l 3n
"""
    elif dut_type in ("lm66100", "lm73100", "ltc4415", "ltc4413", "max40200"):
        ron = params["ron"]
        vrev = params["vrev_th"]
        vrec = params["vrec_th"]
        toff = params["toff_us"]
        iq = params["iq_ua"]
        dut_block = f"""
X_d_rb n_rb n_r_out 0 IDEAL_DIODE_PEER_BEHAV PARAMS: RON={ron} VREV_TH={vrev} VREC_TH={vrec} TOFF_US={toff} IQ_UA={iq}
X_d_rr n_rr n_r_out 0 IDEAL_DIODE_PEER_BEHAV PARAMS: RON={ron} VREV_TH={vrev} VREC_TH={vrec} TOFF_US={toff} IQ_UA={iq}
X_d_lb n_lb n_l_out 0 IDEAL_DIODE_PEER_BEHAV PARAMS: RON={ron} VREV_TH={vrev} VREC_TH={vrec} TOFF_US={toff} IQ_UA={iq}
X_d_lr n_lr n_l_out 0 IDEAL_DIODE_PEER_BEHAV PARAMS: RON={ron} VREV_TH={vrev} VREC_TH={vrec} TOFF_US={toff} IQ_UA={iq}
R_pogo_r n_r_out n_rp 0.050
L_pogo_r n_rp vbus_r 3n
R_pogo_l n_l_out n_lp 0.050
L_pogo_l n_lp vbus_l 3n
"""
    elif dut_type == "p02c2":
        tpd_ns = params["tpd_ns"]
        dut_block = f"""
X_d_rb n_rb n_r_out 0 P02_C2_R1R_E96_IDEAL_DIODE PARAMS: R_SP_T=20038 R_SP_B=199620 R_SM_T=19962 R_SM_B=178338 R_FP_T=20038 R_FP_B=199620 R_FM_T=19962 R_FM_B=187355 R_HYS_F=9900000 VOS_SRV=-0.00160 VOS_CMP=0.00650 TPD_NS={tpd_ns} IQ_CMP_UA=16.0
X_d_rr n_rr n_r_out 0 P02_C2_R1R_E96_IDEAL_DIODE PARAMS: R_SP_T=20038 R_SP_B=199620 R_SM_T=19962 R_SM_B=178338 R_FP_T=20038 R_FP_B=199620 R_FM_T=19962 R_FM_B=187355 R_HYS_F=9900000 VOS_SRV=-0.00160 VOS_CMP=0.00650 TPD_NS={tpd_ns} IQ_CMP_UA=16.0
X_d_lb n_lb n_l_out 0 P02_C2_R1R_E96_IDEAL_DIODE PARAMS: R_SP_T=20038 R_SP_B=199620 R_SM_T=19962 R_SM_B=178338 R_FP_T=20038 R_FP_B=199620 R_FM_T=19962 R_FM_B=187355 R_HYS_F=9900000 VOS_SRV=-0.00160 VOS_CMP=0.00650 TPD_NS={tpd_ns} IQ_CMP_UA=16.0
X_d_lr n_lr n_l_out 0 P02_C2_R1R_E96_IDEAL_DIODE PARAMS: R_SP_T=20038 R_SP_B=199620 R_SM_T=19962 R_SM_B=178338 R_FP_T=20038 R_FP_B=199620 R_FM_T=19962 R_FM_B=187355 R_HYS_F=9900000 VOS_SRV=-0.00160 VOS_CMP=0.00650 TPD_NS={tpd_ns} IQ_CMP_UA=16.0
R_pogo_r n_r_out n_rp 0.050
L_pogo_r n_rp vbus_r 3n
R_pogo_l n_l_out n_lp 0.050
L_pogo_l n_lp vbus_l 3n
"""
    else:
        raise ValueError(dut_type)

    t_ss_from = t_stop_ms - 0.015
    step = "20n" if dut_type != "max40200" else "50n"
    if dut_type == "p02c2":
        step = "10n"

    return f"""* T1 Asymmetric 4-Branch Finite-Bus-Z TB6 Test: {case_id} ({slew_mv_us} mV/us, T={temp_c}C)
.include ../lib/halo_ic01_r1t_integrated_eval.lib
.temp {temp_c}
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

* Asymmetric battery voltages (3.18 / 3.20 / 3.22 / 3.24 V) & asymmetric DCIR (0.44 / 0.55 / 0.40 / 0.48 ohm)
V_rb n_rb0 0 DC 3.18
R_rb n_rb0 n_rb 0.440
V_rr n_rr0 0 DC 3.20
R_rr n_rr0 n_rr 0.550
V_lb n_lb0 0 DC 3.22
R_lb n_lb0 n_lb 0.400
V_lr n_lr0 0 DC 3.24
R_lr n_lr0 n_lr 0.480

{dut_block}

* Finite Coupled Bus: PCB1 VBUS_R <-> Brow FPC (0.18 ohm / 15 nH) <-> PCB2 VBUS_L (132uF + 132uF = 264uF frozen)
C_bus_r vbus_r n_esr_r 132u
R_esr_r n_esr_r 0 0.020
C_bus_l vbus_l n_esr_l 132u
R_esr_l n_esr_l 0 0.020
R_fpc_vsys vbus_r n_fpc_mid 0.180
L_fpc_vsys n_fpc_mid vbus_l 15n

* Bus surge fault injected onto PCB1 VBUS_R via finite source impedance R_src=0.01 ohm
V_surge n_src 0 PWL(0 3.15 0.300m 3.15 {t_end_ramp_ms:.6f}m 4.35 {t_stop_ms + 0.02:.6f}m 4.35)
R_src n_src vbus_r 0.010

.tran {step} {t_stop_ms:.6f}m 0.295m {step}
.control
run
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
let i_sum = i_rb + i_rr + i_lb + i_lr
meas tran pk_rb MIN i_rb FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_rr MIN i_rr FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_lb MIN i_lb FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_lr MIN i_lr FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_4br_sum MIN i_sum FROM=0.295m TO={t_stop_ms:.6f}m
meas tran ss_4br_sum AVG i_sum FROM={t_ss_from:.6f}m TO={t_stop_ms:.6f}m
wrdata {dat_rel} i_rb i_rr i_lb i_lr v(vbus_r) v(vbus_l)
quit
.endc
.end
"""


def make_asym_hotplug_cir(case_id: str, dut_type: str, params: dict) -> str:
    """
    REAL physical asynchronous hot-plug test (NO external PWL bus ramp!).
    Right temple (RB=3.20V/0.44ohm, RR=3.35V/0.55ohm) powers PCB1+PCB2 bus (40mA idle load).
    At t=0.300ms, charged Left temple (LB=3.80V/0.40ohm, LR=4.15V/0.48ohm) hot-plugs via
    magnetic Pogo (0.05 ohm / 3 nH) & Brow FPC (0.18 ohm / 15 nH) into 264uF bus (132+132uF).
    Uses smooth negative-hysteresis Pogo switch (Vh=-0.5) to eliminate unphysical 1ps step
    discontinuity while preserving real closure ramp time (1 us nominal or 50 ns fast bounce).
    For discrete P02-C2, instantiates COMPLETE HALO_BRANCH_R1R_E96 (upstream 38.1mA hardware
    current limiter + hot-plug clamp + P02-C2 ideal diode) matching actual PCB1/PCB2 hardware!
    """
    dat_rel = f"../waveforms/{case_id}.dat"
    t_stop_ms = 0.600
    t_ss_from = 0.550
    t_close_us = params.get("t_close_us", 1.0)
    t_close_end_ms = 0.300 + t_close_us / 1000.0

    if dut_type == "lm66200":
        ron = params["ron"]
        vrcbr = params["vrcbr"]
        trcb = params["trcb_us"]
        dut_block = f"""
X_lm_r n_rb n_rr n_r_out 0 LM66200_BEHAV_SLVSG04 PARAMS: RON={ron} VRCBR={vrcbr} VRCBF=0.017 TRCB_US={trcb} TSW_US=6.2 VHYST=0.010 IQ_UA=3.7
X_lm_l n_lb n_lr n_l_out 0 LM66200_BEHAV_SLVSG04 PARAMS: RON={ron} VRCBR={vrcbr} VRCBF=0.017 TRCB_US={trcb} TSW_US=6.2 VHYST=0.010 IQ_UA=3.7
"""
        step = "20n"
    elif dut_type == "p02c2_fullbranch":
        tpd_ns = params["tpd_ns"]
        dut_block = f"""
* Complete HALO_BRANCH_R1R_E96 (frozen Vref=1.250V: RB/LB RSENSE=0.330 -> 37.88mA, RR/LR RSENSE=0.215 -> 58.14mA + P02-C2)
V_ref_cl vref_cl 0 DC 1.250
X_br_rb n_rb n_r_out vref_cl 0 HALO_BRANCH_R1R_E96 PARAMS: RSENSE=0.330 TPD_NS={tpd_ns} IQ_CMP_UA=16.0
X_br_rr n_rr n_r_out vref_cl 0 HALO_BRANCH_R1R_E96 PARAMS: RSENSE=0.215 TPD_NS={tpd_ns} IQ_CMP_UA=16.0
X_br_lb n_lb n_l_out vref_cl 0 HALO_BRANCH_R1R_E96 PARAMS: RSENSE=0.330 TPD_NS={tpd_ns} IQ_CMP_UA=16.0
X_br_lr n_lr n_l_out vref_cl 0 HALO_BRANCH_R1R_E96 PARAMS: RSENSE=0.215 TPD_NS={tpd_ns} IQ_CMP_UA=16.0
"""
        step = "25n" if t_close_us >= 0.5 else "10n"
    else:
        raise ValueError(dut_type)

    v_rb_init = params.get("v_rb", 3.20)
    v_rr_init = params.get("v_rr", 3.35)
    return f"""* T1 Real Physical Asynchronous Hot-Plug Surge (4.15V Left Temple -> {v_rb_init}/{v_rr_init}V Right Bus, t_close={t_close_us}us): {case_id}
.include ../lib/halo_ic01_r1t_integrated_eval.lib
.temp 27.0
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 cshunt=1e-12 itl1=400 itl4=250 trtol=7

* Severely asymmetric SOC: Right temple low-SOC ({v_rb_init} / {v_rr_init} V), Left temple high-SOC (3.80 / 4.15 V)
V_rb n_rb0 0 DC {v_rb_init}
R_rb n_rb0 n_rb 0.440
V_rr n_rr0 0 DC {v_rr_init}
R_rr n_rr0 n_rr 0.550
V_lb n_lb0 0 DC 3.80
R_lb n_lb0 n_lb 0.400
V_lr n_lr0 0 DC 4.15
R_lr n_lr0 n_lr 0.480

{dut_block}

* Right temple connected continuously via magnetic Pogo
R_pogo_r n_r_out n_rp 0.050
L_pogo_r n_rp vbus_r 3n

* Left temple magnetic Pogo closes smoothly at t = 0.300ms over {t_close_us}us (Vh=-0.5 smooth conductance transition)
V_hp_ctrl n_hp 0 PWL(0 0 0.300m 0 {t_close_end_ms:.6f}m 3.3 0.650m 3.3)
S_pogo_l n_l_out n_lp n_hp 0 SW_HP_T1
.model SW_HP_T1 SW(Ron=0.050 Roff=100Meg Vt=1.65 Vh=-0.5)
L_pogo_l n_lp vbus_l 3n

* Real Finite Coupled Bus (264uF = 132uF PCB1 + 132uF PCB2 across Brow FPC 0.18 ohm / 15 nH) + 40mA system idle load
C_bus_r vbus_r n_esr_r 132u
R_esr_r n_esr_r 0 0.020
C_bus_l vbus_l n_esr_l 132u
R_esr_l n_esr_l 0 0.020
R_fpc_vsys vbus_r n_fpc_mid 0.180
L_fpc_vsys n_fpc_mid vbus_l 15n
R_sys_idle vbus_r 0 82.0

.tran {step} {t_stop_ms:.6f}m 0.295m {step}
.control
run
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
let i_sum = i_rb + i_rr + i_lb + i_lr
meas tran pk_rb MIN i_rb FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_rr MIN i_rr FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_lb MIN i_lb FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_lr MIN i_lr FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_4br_sum MIN i_sum FROM=0.295m TO={t_stop_ms:.6f}m
meas tran ss_4br_sum AVG i_sum FROM={t_ss_from:.6f}m TO={t_stop_ms:.6f}m
wrdata {dat_rel} i_rb i_rr i_lb i_lr v(vbus_r) v(vbus_l)
quit
.endc
.end
"""


def analyze_parallel_dat(dat_path: Path, t_eval_start_s: float = 0.008):
    times, sigs = parse_wrdata_columns(dat_path, 6)
    max_sim_active = 0
    ping_pong_switches = 0
    prev_r_dom = None
    vr_vals = []
    vl_vals = []
    itot_vals = []
    for k, t in enumerate(times):
        if t < t_eval_start_s:
            continue
        irb, irr, ilb, ilr = sigs[0][k], sigs[1][k], sigs[2][k], sigs[3][k]
        active = sum(1 for x in (irb, irr, ilb, ilr) if x > 0.005)
        if active > max_sim_active:
            max_sim_active = active
        r_dom = 1 if irb > irr else 2
        if prev_r_dom is not None and r_dom != prev_r_dom:
            ping_pong_switches += 1
        prev_r_dom = r_dom
        vr_vals.append(sigs[4][k])
        vl_vals.append(sigs[5][k])
        itot_vals.append((irb + irr + ilb + ilr) * 1000.0)
    return {
        "samples_in_eval_window": len(vr_vals),
        "max_simultaneously_conducting_cells_gt_5mA": max_sim_active,
        "right_lm66200_ping_pong_channel_flips": ping_pong_switches,
        "vbus_r_min_V": round(min(vr_vals), 5) if vr_vals else None,
        "vbus_r_end_V": round(vr_vals[-1], 5) if vr_vals else None,
        "vbus_l_min_V": round(min(vl_vals), 5) if vl_vals else None,
        "itot_max_mA": round(max(itot_vals), 3) if itot_vals else None,
        "itot_avg_mA": round(sum(itot_vals) / len(itot_vals), 3) if itot_vals else None,
    }


def main():
    print("[T1] Starting Integrated Power Necessary-Conditions Native ngspice-42 Audit...")
    t_ver = subprocess.run(["wsl", "ngspice", "--version"], capture_output=True)
    ver_txt = (t_ver.stdout.decode("utf-8", errors="replace") + "\n" + t_ver.stderr.decode("utf-8", errors="replace")).strip()
    ngspice_ver = next((ln.strip() for ln in ver_txt.splitlines() if "ngspice" in ln.lower()), "ngspice-42")
    print(f"[T1] Native simulator: {ngspice_ver}")

    command_logs = []

    # --- Group A: LM66200 Parallel Load-Sharing Topology Failure Proofs ---
    group_a = {}
    for cid, mode, req_desc in [
        ("t1_01_lm66200_4cell_400mW_parallel_fail", "4cell_400mW", "4-cell 400 mW (~135 mA required; 4x38.1=152.4 mA available if all 4 share)"),
        ("t1_02_lm66200_2cell_190mW_detach_fail", "2cell_190mW_detach", "Single-temple detach 190 mW (~61 mA required; 2x38.1=76.2 mA available if 2 share)"),
    ]:
        cir = make_lm66200_parallel_fail_cir(cid, mode)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed rc={res['rc']} aborted={res['tran_aborted']}"
        dat_path = WAV_DIR / f"{cid}.dat"
        metrics = analyze_parallel_dat(dat_path, t_eval_start_s=0.008)
        assert metrics["samples_in_eval_window"] > 100 and metrics["vbus_r_end_V"] is not None, f"{cid} missing steady-window samples!"
        v_end = metrics["vbus_r_end_V"]
        passed = (v_end is not None and v_end > 3.05)
        group_a[cid] = {
            "requirement": req_desc,
            "rc": res["rc"],
            "netlist": res["netlist_rel"],
            "log": res["log_rel"],
            "waveform_dat": f"power_validation/waveforms/{cid}.dat",
            "ngspice_meas": res["meas"],
            "waveform_analysis": metrics,
            "topology_gate_verdict": "PASS" if passed else "FAIL_COLLAPSE_SINGLE_ACTIVE_CHANNEL_MUX",
        }
        command_logs.append(res)
        print(f"  [{cid}] rc={res['rc']} max_active_cells={metrics['max_simultaneously_conducting_cells_gt_5mA']} "
              f"vbus_r_end={v_end}V itot_avg={metrics['itot_avg_mA']}mA flips={metrics['right_lm66200_ping_pong_channel_flips']} -> {group_a[cid]['topology_gate_verdict']}")

    # --- Group B: LM66200 Asymmetric + Finite-Bus-Z TB6 Sweeps ---
    group_b = {}
    lm_cases = [
        ("t1_03_lm66200_tb6_24mvus_42mv_2us_typ", 24.0, {"ron": 0.040, "vrcbr": 0.042, "trcb_us": 2.0, "label": "24 mV/us, V_RCBR=42mV typ, t_RCB=2.0us typ (NOT a MAX guarantee!)"}),
        ("t1_04_lm66200_tb6_50mvus_42mv_2us_typ", 50.0, {"ron": 0.040, "vrcbr": 0.042, "trcb_us": 2.0, "label": "50 mV/us, V_RCBR=42mV typ, t_RCB=2.0us typ (NOT a MAX guarantee!)"}),
        ("t1_05_lm66200_tb6_50mvus_70mv_2us_wc", 50.0, {"ron": 0.048, "vrcbr": 0.070, "trcb_us": 2.0, "label": "50 mV/us, V_RCBR=70mV MAX, t_RCB=2.0us typ"}),
        ("t1_06_lm66200_tb6_50mvus_70mv_4us_stress", 50.0, {"ron": 0.055, "vrcbr": 0.070, "trcb_us": 4.0, "label": "50 mV/us, V_RCBR=70mV MAX, t_RCB=4.0us unguaranteed PVT stress"}),
        ("t1_07_lm66200_tb6_50mvus_70mv_6us_stress", 50.0, {"ron": 0.055, "vrcbr": 0.070, "trcb_us": 6.0, "label": "50 mV/us, V_RCBR=70mV MAX, t_RCB=6.0us unguaranteed PVT stress"}),
    ]
    for cid, slew, prm in lm_cases:
        cir = make_tb6_asym_finite_bus_cir(cid, "lm66200", slew, prm)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed rc={res['rc']} aborted={res['tran_aborted']}"
        dat_path = WAV_DIR / f"{cid}.dat"
        t_stop_ms = max(0.380, 0.300 + 1.2 / slew + 0.045)
        m = extract_tb6_metrics_from_dat(dat_path, t_start_s=0.000295, t_ss_start_s=(t_stop_ms - 0.015) * 1e-3)
        group_b[cid] = {
            "condition": prm["label"],
            "model_epistemic_tag": "BEHAVIORAL_DATASHEET_MODEL_NO_VENDOR_SPICE_AND_NO_MAX_TRCB",
            "rc": res["rc"],
            "netlist": res["netlist_rel"],
            "log": res["log_rel"],
            "waveform_dat": f"power_validation/waveforms/{cid}.dat",
            "ngspice_meas": res["meas"],
            "metrics": m,
            "verdict": "PASS" if m["tb6_per_branch_strict_lt_10mA_pass"] else "FAIL_EXCEEDS_TB6_10MA",
        }
        command_logs.append(res)
        print(f"  [{cid}] max_branch={m['worst_branch']} {m['max_single_branch_abs_reverse_peak_mA']} mA (sum={m['simultaneous_4branch_sum_abs_reverse_peak_mA']} mA) -> {group_b[cid]['verdict']}")

    # Real physical async hot-plug on LM66200
    cid_hp_lm = "t1_08_lm66200_tb6_asym_hotplug_4v15_into_3v20"
    cir_hp_lm = make_asym_hotplug_cir(cid_hp_lm, "lm66200", {"ron": 0.048, "vrcbr": 0.070, "trcb_us": 2.0, "t_close_us": 1.0})
    res_hp_lm = run_ngspice(cid_hp_lm, cir_hp_lm)
    assert res_hp_lm["rc"] == 0 and not res_hp_lm["tran_aborted"]
    m_hp_lm = extract_tb6_metrics_from_dat(WAV_DIR / f"{cid_hp_lm}.dat", t_start_s=0.000295, t_ss_start_s=0.000550)
    group_b[cid_hp_lm] = {
        "condition": "Real async hot-plug: Left temple (LB=3.80V, LR=4.15V) hot-plugs into Right bus (RB=3.20V, RR=3.35V) via Pogo+Brow FPC (NO PWL ramp!)",
        "model_epistemic_tag": "BEHAVIORAL_DATASHEET_MODEL_NO_VENDOR_SPICE_AND_NO_MAX_TRCB",
        "rc": res_hp_lm["rc"],
        "netlist": res_hp_lm["netlist_rel"],
        "log": res_hp_lm["log_rel"],
        "waveform_dat": f"power_validation/waveforms/{cid_hp_lm}.dat",
        "ngspice_meas": res_hp_lm["meas"],
        "metrics": m_hp_lm,
        "verdict": "PASS" if m_hp_lm["tb6_per_branch_strict_lt_10mA_pass"] else "FAIL_EXCEEDS_TB6_10MA",
    }
    command_logs.append(res_hp_lm)
    print(f"  [{cid_hp_lm}] max_branch={m_hp_lm['worst_branch']} {m_hp_lm['max_single_branch_abs_reverse_peak_mA']} mA -> {group_b[cid_hp_lm]['verdict']}")

    # --- Group C: Peer Integrated ICs Asymmetric + Finite-Bus-Z TB6 (50 mV/us) ---
    group_c = {}
    peer_cases = [
        ("t1_09_lm66100_tb6_50mvus_80mv_2us", "lm66100", {"ron": 0.095, "vrev_th": 0.080, "vrec_th": 0.015, "toff_us": 2.0, "iq_ua": 1.3, "label": "4x TI LM66100DCKR (SLVSEZ8A: V_OFF=80mV MAX, t_OFF=2.0us typ NO MAX)"}),
        ("t1_10_lm73100_tb6_50mvus_36p5mv_1us", "lm73100", {"ron": 0.048, "vrev_th": 0.0365, "vrec_th": 0.015, "toff_us": 1.0, "iq_ua": 492.0, "label": "4x TI LM73100RPWR (SNOSDC0A: V_REVTH=36.5mV MAX, t_RCB=1.0us typ NO MAX)"}),
        ("t1_11_ltc4415_tb6_50mvus_50mv_2us", "ltc4415", {"ron": 0.075, "vrev_th": 0.050, "vrec_th": 0.010, "toff_us": 2.0, "iq_ua": 37.5, "label": "2x ADI LTC4415EDHC (4415fa: V_RTO=50mV MAX, t_OFF=2.0us typ NO MAX)"}),
        ("t1_12_ltc4413_tb6_50mvus_10mv_4us", "ltc4413", {"ron": 0.140, "vrev_th": 0.010, "vrec_th": 0.005, "toff_us": 4.0, "iq_ua": 20.0, "label": "2x ADI LTC4413EDD (4413fd: V_RTO=10mV MAX, t_OFF=4.0us typ NO MAX, p.8 slow warn)"}),
        ("t1_13_max40200_tb6_50mvus_20mv_65us", "max40200", {"ron": 0.120, "vrev_th": 0.020, "vrec_th": 0.005, "toff_us": 65.0, "iq_ua": 18.0, "label": "4x ADI MAX40200 (19-8728: V_OFF=20mV typ NO MAX, t_OFF~65us typ vs 1.6ms disable)"}),
    ]
    for cid, dut, prm in peer_cases:
        cir = make_tb6_asym_finite_bus_cir(cid, dut, 50.0, prm)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed rc={res['rc']} aborted={res['tran_aborted']}"
        t_stop_ms = 0.460 if dut == "max40200" else 0.380
        m = extract_tb6_metrics_from_dat(WAV_DIR / f"{cid}.dat", t_start_s=0.000295, t_ss_start_s=(t_stop_ms - 0.015) * 1e-3)
        group_c[cid] = {
            "condition": prm["label"],
            "model_epistemic_tag": "BEHAVIORAL_DATASHEET_MODEL_NO_VENDOR_SPICE_AND_NO_MAX_TRCB",
            "rc": res["rc"],
            "netlist": res["netlist_rel"],
            "log": res["log_rel"],
            "waveform_dat": f"power_validation/waveforms/{cid}.dat",
            "ngspice_meas": res["meas"],
            "metrics": m,
            "verdict": "PASS" if m["tb6_per_branch_strict_lt_10mA_pass"] else "FAIL_EXCEEDS_TB6_10MA",
        }
        command_logs.append(res)
        print(f"  [{cid}] max_branch={m['worst_branch']} {m['max_single_branch_abs_reverse_peak_mA']} mA (sum={m['simultaneous_4branch_sum_abs_reverse_peak_mA']} mA) -> {group_c[cid]['verdict']}")

    # --- Group D: Discrete P02-C2 Affected Regression under REAL Asymmetric + Finite Coupled Bus ---
    group_d = {}
    p02_cases = [
        ("t1_14_p02c2_asym_finite_bus_24mvus_80ns_27c", 24.0, {"tpd_ns": 80.0, "temp_c": 27.0, "label": "Discrete P02-C2 Asymmetric + Finite Brow-FPC Bus, 24 mV/us, t_pd=80ns, 27C"}),
        ("t1_15_p02c2_asym_finite_bus_50mvus_80ns_0c", 50.0, {"tpd_ns": 80.0, "temp_c": 0.0, "label": "Discrete P02-C2 Asymmetric + Finite Brow-FPC Bus, 50 mV/us, t_pd=80ns, 0C"}),
        ("t1_16_p02c2_asym_finite_bus_50mvus_80ns_27c", 50.0, {"tpd_ns": 80.0, "temp_c": 27.0, "label": "Discrete P02-C2 Asymmetric + Finite Brow-FPC Bus, 50 mV/us, t_pd=80ns, 27C"}),
        ("t1_17_p02c2_asym_finite_bus_50mvus_400ns_27c", 50.0, {"tpd_ns": 400.0, "temp_c": 27.0, "label": "Discrete P02-C2 Asymmetric + Finite Brow-FPC Bus, 50 mV/us, t_pd=400ns, 27C"}),
        ("t1_18_p02c2_asym_finite_bus_50mvus_600ns_27c", 50.0, {"tpd_ns": 600.0, "temp_c": 27.0, "label": "Discrete P02-C2 Asymmetric + Finite Brow-FPC Bus, 50 mV/us, t_pd=600ns stress, 27C"}),
    ]
    for cid, slew, prm in p02_cases:
        cir = make_tb6_asym_finite_bus_cir(cid, "p02c2", slew, prm)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed rc={res['rc']} aborted={res['tran_aborted']}"
        t_stop_ms = max(0.380, 0.300 + 1.2 / slew + 0.045)
        m = extract_tb6_metrics_from_dat(WAV_DIR / f"{cid}.dat", t_start_s=0.000295, t_ss_start_s=(t_stop_ms - 0.015) * 1e-3)
        group_d[cid] = {
            "condition": prm["label"],
            "model_epistemic_tag": "SPICE_MODEL_SCOPED_LOW_OD_MAX_TPD_STILL_BLOCKED",
            "rc": res["rc"],
            "netlist": res["netlist_rel"],
            "log": res["log_rel"],
            "waveform_dat": f"power_validation/waveforms/{cid}.dat",
            "ngspice_meas": res["meas"],
            "metrics": m,
            "verdict": "PASS_MODEL_SCOPED_LT_10MA_PER_BRANCH" if m["tb6_per_branch_strict_lt_10mA_pass"] else "FAIL_EXCEEDS_TB6_10MA",
        }
        command_logs.append(res)
        print(f"  [{cid}] max_branch={m['worst_branch']} {m['max_single_branch_abs_reverse_peak_mA']} mA (sum={m['simultaneous_4branch_sum_abs_reverse_peak_mA']} mA) -> {group_d[cid]['verdict']}")

    # Real physical async hot-plug on Complete Discrete Branch HALO_BRANCH_R1R_E96 (frozen Vref=1.25V, 37.88/58.14mA CLIM + P02-C2)
    for cid, tpd_ns, t_close_us, v_rb, v_rr in [
        ("t1_19_p02c2_fullbranch_hotplug_smooth1us_80ns", 80.0, 1.0, 3.20, 3.35),
        ("t1_20_p02c2_fullbranch_hotplug_smooth1us_600ns", 600.0, 1.0, 3.20, 3.35),
        ("t1_21_p02c2_fullbranch_hotplug_fast50ns_80ns", 80.0, 0.05, 3.30, 3.32),
    ]:
        cir = make_asym_hotplug_cir(cid, "p02c2_fullbranch", {"tpd_ns": tpd_ns, "t_close_us": t_close_us, "v_rb": v_rb, "v_rr": v_rr})
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed rc={res['rc']} aborted={res['tran_aborted']}"
        m = extract_tb6_metrics_from_dat(WAV_DIR / f"{cid}.dat", t_start_s=0.000295, t_ss_start_s=0.000550)
        group_d[cid] = {
            "condition": f"Complete Discrete Branch (frozen Vref=1.25V CLIM + P02-C2) Real Async Hot-Plug: Left (3.80/4.15V) into Right ({v_rb}/{v_rr}V) via Pogo+Brow FPC, t_close={t_close_us}us, t_pd={tpd_ns}ns, 27C",
            "model_epistemic_tag": "SPICE_MODEL_SCOPED_LOW_OD_MAX_TPD_STILL_BLOCKED",
            "rc": res["rc"],
            "netlist": res["netlist_rel"],
            "log": res["log_rel"],
            "waveform_dat": f"power_validation/waveforms/{cid}.dat",
            "ngspice_meas": res["meas"],
            "metrics": m,
            "verdict": "PASS_MODEL_SCOPED_LT_10MA_PER_BRANCH" if m["tb6_per_branch_strict_lt_10mA_pass"] else "FAIL_EXCEEDS_TB6_10MA",
        }
        command_logs.append(res)
        print(f"  [{cid}] max_branch={m['worst_branch']} {m['max_single_branch_abs_reverse_peak_mA']} mA (sum={m['simultaneous_4branch_sum_abs_reverse_peak_mA']} mA) -> {group_d[cid]['verdict']}")

    report = {
        "document_id": "ZYD-HALO-IC01-R1-T-00-T1-INTEGRATED-POWER-NECESSARY-GATES",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "simulator": ngspice_ver,
        "governance": {
            "status": "NOT FROZEN / NOT FOR FAB — ISOLATED NECESSARY-CONDITIONS AUDIT ONLY",
            "formal_pcb_1db37ef3_unmodified": True,
            "formal_fw_unmodified": True,
            "tb6_frozen_gate": "STRICT per-branch |I_rev_peak| < 10.0 mA (never waived; never substituted with typ t_RCB)",
            "physical_evm_and_cell_soa": "NOT_RUN (model verification NEVER substitutes for physical bench / EVM / cell SOA)",
            "vendor_spice_models_and_max_trcb": "BLOCKED (0/8 audited commercial ideal-diode ICs guarantee MAX t_RCB or low-OD 10-20mV MAX t_PD or supply unencrypted ngspice models)",
            "d08_b_status": "UNAPPROVED (190/170 mW & 35 ms remain unfrozen research candidates)",
            "historical_failures_retained": [
                "M09 historical RR 2.330011 V FAIL",
                "H04 0.327858 V FAIL",
                "A120 / A180 / B100 / B120 / B180 FAIL",
                "215 mW RB+LB Route B 1.055149 V collapse FAIL",
                "215 mW RB+LB Route A UNSAFE (<5% margin: AVG 40..50ms 75.1791 mA / +1.0209 mA; pt 50ms 73.9060 mA / +2.2940 mA; AVG 530..545ms 73.3883 mA / +2.8117 mA; peak 76.1754 mA)",
                "Non-DET UVLO negative margin (-7.35% RA / -10.82% RB)",
                "T02 OPEN",
            ],
        },
        "four_battery_functional_equivalence_matrix": build_functional_equivalence_matrix(),
        "primary_manufacturer_datasheet_ledger": build_primary_datasheet_ledger(),
        "native_ngspice42_verification": {
            "group_a_lm66200_parallel_sharing_topology": group_a,
            "group_b_lm66200_asymmetric_finite_bus_tb6": group_b,
            "group_c_peer_integrated_ics_asymmetric_finite_bus_tb6": group_c,
            "group_d_discrete_p02c2_asymmetric_finite_bus_affected_regression": group_d,
        },
        "t1_engineering_conclusion": {
            "lm66200drlr_sys_ic_02_disposition": "ELIMINATED_STOP_LAYOUT",
            "all_8_audited_commercial_integrated_ics_disposition": "ALL_8_FAIL_NECESSARY_CONDITIONS_ELIMINATED_STOP_LAYOUT",
            "primary_reasons_lm66200_eliminated": [
                "1. Structural Topology Failure (SLVSG04 Sec 7.3.1/7.4 + native ngspice T1-01/T1-02): single-active-channel priority MUX cannot share VIN1+VIN2 simultaneously -> caps 4-cell pack at 2 cells (76.2 mA max < 135 mA for 400 mW) and single-temple at 1 cell (38.1 mA < 61 mA for 190 mW), causing ping-pong oscillation and V_SYS collapse.",
                "2. First-Principles & Native SPICE TB6 < 10 mA Failure (SLVSG04 Sec 6.5/6.6 + native ngspice T1-03..T1-08): LM66200 senses V_OUT - V_IN across its own internal R_ON = 40..48 mOhm (upstream battery DCIR hides reverse voltage from the IC!), requiring I_rev,trip = V_RCB,R / R_ON = 1.05 A typ / 1.46 A MAX JUST TO TRIP (matching TI SLVSG04 p.6 I_RCB = 1.4 A typ / 4.0 A MAX!). Reverse currents below 1.46 A (e.g. -1.378 A on LR in T1-05) NEVER trip the comparator and stay permanently latched ON in DC reverse conduction; transient peaks reach 1.06..1.59 A (>100x above TB6 < 10 mA) and real async hot-plug hits ~480+ mA!",
                "3. Unresolved Manufacturer Guarantee & Model Blockers: t_RCB MAX, t_SW MAX, low-OD response, and unencrypted ngspice SPICE model are ALL absent -> BLOCKED.",
            ],
            "discrete_p02c2_asymmetric_finite_bus_status": "MIXED / NEW P0 DEFECT EXPOSED (R1T-HW-P02C2-ACCLAMP-PRETRIP-01): Under 24/50 mV/us asymmetric finite-Brow-FPC ramps (T1-14..T1-18), P02-C2 stays at 2.65..3.49 mA/branch (4br sum 3.34..4.47 mA). HOWEVER, under REAL physical asymmetric temple hot-plug (4.15V Left -> 3.20/3.35V Right, complete HALO_BRANCH_R1R_E96, T1-19/T1-20), RR peaks at -82.55 mA (80ns) / -83.86 mA (600ns) and RB peaks at -26.85 mA because the 187k/200k comparator threshold (+20 mV forward) pre-trips cmp_out LOW during normal +14 mV forward conduction (v_co_298 = 1.96 mV!), pre-depleting the AC-coupled C_bp_f=150pF fast PNP clamp before the surge arrives! Under fast 50ns Pogo snap (T1-21), LB also exhibits a -35.68 mA displacement/LC spike. Formal TB6 remains NOT_PASSED, low-OD MAX t_PD remains BLOCKED, physical EVM/SOA remain NOT_RUN, and discrete PCB1 Z2 placement remains PROVED_INFEASIBLE on frozen PCB1 footprints.",
            "new_defects_discovered_in_t1": [
                {
                    "defect_id": "R1T-HW-P02C2-ACCLAMP-PRETRIP-01",
                    "severity": "P0",
                    "scope": "Isolated discrete P02-C2 (P02_C2_R1R_E96_IDEAL_DIODE) under real asymmetric hot-plug",
                    "evidence": "T1-19 (RR=-82.5517 mA @ 411.09 us, RB=-26.8458 mA @ 339.64 us), T1-20 (RR=-83.8564 mA), T1-21 (LB=-35.6750 mA @ 300.03 us under 50ns Pogo closure)",
                    "root_cause": "R_FM_B=187k vs R_FP_B=200k places X_cmp trip at +20 mV forward; when servo/load forward drop is <20 mV (e.g. +14 mV in T1-19), X_cmp pre-trips LOW (v_co=1.96 mV) BEFORE the reverse event, depleting AC-coupled C_bp_f=150pF so Q_p_f fast PNP clamp never fires during slow/medium hot-plug bus rise (+2.5 mV/us). Requires DC-coupled or threshold-separated fast clamp redesign before any discrete TB6 pass.",
                }
            ],
            "downstream_layout_gate": "STOPPED — Do NOT proceed to 4-layer PCB routing, formal ECO, or SYS-IC-02 layout on LM66200DRLR or any failed peer.",
        },
        "command_logs": command_logs,
    }

    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[T1] SUCCESS: {OUT_JSON} written ({len(command_logs)} native ngspice-42 runs, all rc=0).")


if __name__ == "__main__":
    main()
