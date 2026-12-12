#!/usr/bin/env python3
"""
HALO-SAFETY-ICD-01 (IC01-CONV-04 | DEC-179..184)
Reproducible builder for A1..A4 primary-source engineering deliverables:
  - SAFETY_CONTRACT_DRAFT.json  (A1 / DEC-180)
  - VENDOR_EVIDENCE.json        (A2 / DEC-181)
  - SYSTEM_ICD.json             (A3 / DEC-182)
  - EDA_KNOWLEDGE_REVIEW.json   (A4 / DEC-183)
  - SOURCE_INDEX.json           (All pinned internal + external Blobs & SHA-256)
  - NEXT_ACTIONS.json           (Unified root-cause -> minimum next authorization)

Strictly read-only on all historical directories, parent files, formal PCBs,
05 SCM fixed commit, and external read-only repository metadata.
"""

import sys
sys.dont_write_bytecode = True

import datetime
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[5]  # aiar_master_r5r6r3
REQ_CONV_01 = ROOT.parent / "req_conv_01"

PARENT_COMMIT = "d25f68e908f91cd8f4fb0341f8173818b3308e68"
PARENT_TREE = "52b009d891ec61361869aa373c344b096f89dd7a"
CENTRAL_COMMIT = "55e66a4253df7245d55d566307645763c348bf6b"
CENTRAL_TREE = "b57eab6c810ae56073ddf38825f44a5bb69596f8"
SCM_05_COMMIT = "6413ffaf2c5bbd38785ba6894979b796e631a1f4"
SCM_05_TREE = "406d6aea15d4c6e8edbe8bd4edffc7f9aca50219"
EXT_REPO_COMMIT = "520aa88857800a600cb3229bfc8223d1f6255095"
EXT_REPO_TREE = "74284e318194594d267e7719330da62156d363f4"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def git_rev(spec: str) -> str:
    r = subprocess.run(["git", "rev-parse", spec], cwd=REPO, capture_output=True, text=True, check=True)
    return r.stdout.strip()


def write_json(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def build_safety_contract(now_utc: str) -> dict:
    # Live read-only load of REQ-CONV-01 accepted provenance & analytical bounds
    rt = json.loads((REQ_CONV_01 / "REQ_TRACE.json").read_text(encoding="utf-8"))
    pf = json.loads((REQ_CONV_01 / "POWER_FEASIBILITY.json").read_text(encoding="utf-8"))

    return {
        "document_id": "IC01_CONV_04_HALO_SAFETY_CONTRACT_DRAFT",
        "task_id": "IC01-CONV-04 / HALO-SAFETY-ICD-01",
        "decision_ref": "DEC-179, DEC-180, DEC-184",
        "timestamp_utc": now_utc,
        "status": "DRAFT_WAIT_APPROVAL",
        "governance_invariants": {
            "standing_tb6_gate_unchanged": "Per-branch absolute peak current strictly < 10.0 mA (strict '<', NOT '<=').",
            "historical_z1_16_of_16_fail_retained": True,
            "m09_fail_and_t02_open_retained": True,
            "d08b_unfrozen": True,
            "reverse_subcheck_cannot_override_standing_gate": True,
            "historical_wording_change_does_not_prove_requirement_error": True,
            "new_spice_prohibited_in_this_round": True,
            "s0_to_s5_fixture_status": "PLAN_ONLY / ZERO_LIVE_ENERGIZING",
            "reused_provenance_sources": {
                "REQ_TRACE_blob": git_rev(f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/REQ_TRACE.json"),
                "POWER_FEASIBILITY_blob": git_rev(f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/POWER_FEASIBILITY.json"),
                "historical_stages_reused_without_rework": len(rt["chronological_approval_chain"]),
            },
        },
        "same_boundary_conditional_context": {
            "theorem": pf["conditional_theorem_same_boundary"]["necessary_inequality"],
            "bounds_at_3p20V_mW": pf["conditional_theorem_same_boundary"]["key_bounds_at_3p20V"],
            "archived_model_references_mW": {
                "OD_4cell_pre_P_term": 334.5984,
                "OD_2cell_post_P_term": 205.785,
                "PP_4cell_pre_P_term": 334.5984,
                "PP_2cell_post_P_term": 205.696,
                "note": "Historical SPICE model references ONLY (includes 35 mW legacy optical dummy in 4-cell pre-fault); MUST NOT be treated as measured real A0 display-less workload (which is UNKNOWN)."
            },
            "a0_real_displayless_workload_mW": "UNKNOWN (no hardware measurement; legacy 35 mW optical dummy NOT pre-credited as verified margin)",
            "frozen_bus_cap_bridge": pf["capacitor_storage_bridge_bound"],
        },
        "separated_safety_regimes_draft": [
            {
                "regime_id": "SC-01_REVERSE_BLOCKING_AND_HOTPLUG",
                "regime_name": "Reverse-Current Blocking, Bus Surge & Hot-Plug Backfeed Safety",
                "approval_status": "DRAFT_WAIT_APPROVAL",
                "standing_vs_proposed": {
                    "current_binding_gate": "STANDING_TB6_ALL_DIRECTION_ABS_LT_10MA (UNCHANGED; 16/16 Z1 FAIL retained)",
                    "proposed_draft_sub_gate_id": "TB6-REV (DRAFT_WAIT_APPROVAL)",
                    "proposed_draft_steady_blocking": "Reverse-bias steady cutoff threshold <= -15 mV (inherited H00-B/R1-J/R1-K; steady leakage <= 5.0 uA historical target)",
                    "proposed_draft_transient_limit": "Per-branch reverse current into cell magnitude |I_rev_peak| < 10.0 mA (strict '<') — NOTE: 10.0 mA originates from H00-B H05 engineering benchmark (cd301564), NOT a signed cell-vendor reverse-current SOA curve; vendor reverse tolerance is UNKNOWN / WAIT_EVIDENCE.",
                    "historical_charge_reference": "Q_rev <= 0.20 uC (earliest R5-R5 8802da31); charge MUST NOT substitute for peak current.",
                },
                "measurement_node": "Per-branch battery cell terminal / tab (outside pack PCM, upstream of R_shunt and Q_rev/Q_lim; explicitly distinct from switch branch by ~171 uA quiescent current and distinct from VSYS bus sum).",
                "current_sign_and_direction": "Positive = discharge out of cell (+I_cell); Negative = reverse backfeed into cell (-I_cell) during discharge/hot-plug/surge (explicitly excluding intentional VBUS charging covered by SC-04).",
                "applicable_events": [
                    "50 mV/us bus voltage step / surge (40/80/150/250/400/600 ns low-OD delay stress)",
                    "Single-side or bilateral tail Pogo hot-plug / 4-closure contact bounce",
                    "Asymmetric cell SOC/voltage parallel equalization (e.g., 3.20 V base vs 4.35 V tail)",
                    "USB VBUS attach/detach and debugger asynchronous back-powering"
                ],
                "time_window": {
                    "start": "t_event - 10 us (pre-event steady baseline verification)",
                    "end": "t_event + 1.0 ms (bounce/surge) or until steady reverse-blocked leakage is confirmed (e.g., 0.295..0.900 ms in archived Z1 4-closure bounce)",
                    "steady_vs_transient": "Dual-gated: steady blocking (-15 mV) AND transient peak (< 10.0 mA pending owner approval & vendor reverse tolerance)"
                },
                "operating_envelope_soc_temp_age_pvt": {
                    "soc_pct": [5, 20, 50, 100],
                    "temperature_C": "0..60 C guaranteed (ambient/operating); 0..45 C charging",
                    "aging_and_esr": "Fresh and end-of-life (+30% aged ESR model baseline; actual aged cell DCIR UNKNOWN / WAIT_EVIDENCE)",
                    "pvt_corners": "Worst-case comparator V_OS, low-OD T_PD MAX (currently UNKNOWN for TLV9022/9032 at 10-20 mV), resistor tolerance/TC, MLCC C(V,T,age) (GRM155R61A106ME44D UNKNOWN), MOSFET V_th/R_ds(on)"
                },
                "measurement_bandwidth_sampling_and_error": {
                    "probe_bandwidth_min": ">= 20 MHz current probe / isolated shunt differential amplifier (sub-ms bounce transients)",
                    "sampling_rate_min": ">= 100 MS/s (<= 10 ns sample period; aligned with Z1 dt_max=5 ns)",
                    "calibration_uncertainty_and_guardband": "Guardband = limit - U_95 (exact bench instrument uncertainty U_95 = UNKNOWN until S0 fixture calibration; uncalibrated readings CANNOT pass)"
                },
                "protection_and_fault_conditions": [
                    "Independent branch ideal-diode comparator + Q_rev MOSFET (OD-367 / PP-363)",
                    "Backup pack protection BQ29700/BQ29703 + CSD85301Q2 (note: ~2.5-4.0 A OCD does NOT trip on mA reverse currents)",
                    "Fail-safe open/off under FPC disconnect, U39/U40 VPOR/POR brownout, or comparator fault"
                ],
                "provenance_and_gaps": {
                    "approved_sources": ["8802da31 (R5-R5 <=100mA/0.2uC)", "cd301564 (H00-B H05 <10mA rev)", "2e23ce71 (R1-J)", "743c3883 (R1-K)", "fb00989f (DEC-175 standing bidirectional)"],
                    "unknown_or_missing_limits": [
                        "Vendor guaranteed reverse-current / pulse-charge tolerance for LP400718 / GRP220535 / GRP220550: UNKNOWN (WAIT_EVIDENCE)",
                        "TLV9022DSGR / TLV9032DSGR guaranteed MAX T_PD at 10-20 mV overdrive across 0-60 C: UNKNOWN (WAIT_EVIDENCE)",
                        "Owner approval separating TB6-REV from forward discharge/charging: WAIT_APPROVAL"
                    ]
                },
                "acceptance_method": "Analytical gate check + archived SPICE provenance + future authorized S0 bench fixture with calibrated >=20 MHz / >=100 MS/s per-branch sensing (NOT 2-side U6/U21 sums)."
            },
            {
                "regime_id": "SC-02_FORWARD_CONTINUOUS_SUPPLY",
                "regime_name": "Forward Continuous Battery Discharge & Sustained Power Delivery",
                "approval_status": "DRAFT_WAIT_APPROVAL",
                "standing_vs_proposed": {
                    "current_binding_gate": "STANDING_TB6_ALL_DIRECTION_ABS_LT_10MA (CONFLICT with continuous passive power >=128/64 mW @ <=3.20 V)",
                    "proposed_draft_sub_gate_id": "TB6-FWD-CONT (DRAFT_WAIT_APPROVAL)",
                    "proposed_draft_limit": "Per-branch continuous discharge strictly <= min(vendor guaranteed continuous I_max(T,SOC,age), hardware current-limit max, thermal G26 <= 41.0 C bound). Exact guaranteed continuous limits: UNKNOWN (WAIT_EVIDENCE; catalog 1C=40 mA LP400718 / 2C=62 mA GRP220535 are unverified catalog figures, NOT signed HALO guarantees; hardware CL nom 38.1 / 58.1 mA uncertified without vendor SOA)."
                },
                "measurement_node": "Per-branch battery cell terminal / tab (I_RB, I_RR, I_LB, I_LR independently — NOT 2-side U6/U21 sums which have matrix rank 2 < 4).",
                "current_sign_and_direction": "Positive = continuous discharge out of cell (+I_cell).",
                "applicable_events": [
                    "4-cell normal steady operation (PACK-142: 2x LP400718 + 2x GRP220535)",
                    "3-cell degraded operation (single-branch withdrawal/fault)",
                    "2-cell degraded operation (dual-tail withdrawal or single-side loss)",
                    "1-cell emergency shutdown / safe-off transition (D08-B unfrozen; historical 120 mW FAIL & 100 mW candidate retained)"
                ],
                "time_window": {
                    "start": "Post-startup steady state (after initial inrush & >= 500 ms dwell verification)",
                    "end": "Continuous thermal & voltage equilibrium until low-voltage cutoff / safe shutdown",
                    "steady_vs_transient": "CONTINUOUS_STEADY_STATE"
                },
                "operating_envelope_soc_temp_age_pvt": {
                    "soc_pct": [5, 20, 50, 100],
                    "temperature_C": "0..60 C operating; human-skin contact G26 <= 41.0 C hard thermal gate",
                    "aging_and_esr": "Fresh and end-of-life cold/hot DCIR matrix required (SOC x T x age) — currently UNKNOWN / WAIT_EVIDENCE",
                    "pvt_corners": "Hardware current-limit op-amp/shunt tolerance, TPS62A01/LP5907 efficiency, U19 UVLO Vfall > 3.05 V / Vrise <= 3.10 V / 3.12 V release (candidate)"
                },
                "measurement_bandwidth_sampling_and_error": {
                    "probe_bandwidth_min": "DC..100 kHz average/RMS + low-drift Kelvin shunt sense",
                    "sampling_rate_min": ">= 100 kS/s continuous logging across >= 500 ms dwell + thermal soak",
                    "calibration_uncertainty_and_guardband": "Guardband = limit - U_95 (bench calibration U_95 = UNKNOWN until S0 setup)"
                },
                "protection_and_fault_conditions": [
                    "Per-branch active current limit (38.1 mA base / 58.1 mA tail nominal design targets; tolerance & PVT unverified on bench)",
                    "HW_SHED_N rapid hardware load shedding (candidate; real sheddable A0 load inventory UNKNOWN without measured A0 rail breakdown)",
                    "U19 UVLO + U40 POR/VPOR supervisor",
                    "G26 skin temperature <= 41.0 C hard safety gate"
                ],
                "provenance_and_gaps": {
                    "approved_sources": ["POWER_FEASIBILITY.json (86a37131)", "DEC-175", "G26 <= 41 C standing gate"],
                    "unknown_or_missing_limits": [
                        "Real A0 display-less ESP32-S3/audio/BLE/camera steady workload (mW): UNKNOWN (do NOT substitute legacy 334.6 mW SPICE model as real A0 load)",
                        "Signed LP400718 / GRP220535 / GRP220550 continuous SOA & SOC x T aged DCIR: UNKNOWN (WAIT_EVIDENCE)",
                        "D08-B power/shed envelope approval: WAIT_APPROVAL",
                        "Owner approval separating continuous discharge from TB6 < 10 mA: WAIT_APPROVAL"
                    ]
                },
                "acceptance_method": "Conditional power/energy ledger + future authorized S0 per-branch Kelvin shunt bench measurement & thermal camera G26 verification (EVT physical)."
            },
            {
                "regime_id": "SC-03_FORWARD_PULSE_SOA_AND_BOUNCE",
                "regime_name": "Forward Pulse SOA, Pogo Bounce Inrush & RF/Load Burst Safety",
                "approval_status": "DRAFT_WAIT_APPROVAL",
                "standing_vs_proposed": {
                    "current_binding_gate": "STANDING_TB6_ALL_DIRECTION_ABS_LT_10MA (Z1 4-closure bounce 16/16 FAIL: 59.09..1742.94 mA fwd)",
                    "proposed_draft_sub_gate_id": "TB6-FWD-PULSE-SOA (DRAFT_WAIT_APPROVAL)",
                    "proposed_draft_limit": "Multi-window envelope (sub-ms Pogo bounce: peak I_pk, positive charge Q_pos, action integral I^2*t, 4-closure repetition; 3-10 ms burst; 50-200 ms burst) strictly bounded by signed cell vendor pulse SOA, Pogo contact pulse rating, pack PCM trip/recovery curve, and MOSFET SOA. ALL exact vendor pulse limits are currently UNKNOWN / WAIT_EVIDENCE (cannot scale from 1C/2C scalar or collapse 4-closure bounce into a rectangular pulse)."
                },
                "measurement_node": "Simultaneous per-branch cell terminal/tab (cell SOA & PCM) AND Pogo contact pins 2/3 (tail contact pitting/thermal stress) AND Q_rev/Q_lim drain-source (MOSFET SOA).",
                "current_sign_and_direction": "Positive = forward pulse discharge out of cell (+I_cell) into bus/local capacitor C_LOC or RF/audio burst.",
                "applicable_events": [
                    "Sub-ms 4-closure Pogo contact bounce (Z1 model 0.295..0.900 ms: max I_pk=1742.94 mA on PP_bounce_1p0 LR; max Q_pos=93.1984 uC & I^2*t=8.05434e-5 A^2s on OD_bounce_1p0 LR; earlier separate Y max 1747.132 mA)",
                    "3-10 ms dynamic load/RF TX bursts (e.g., BLE 0 dBm 3.3 V x 176 mA = 580.8 mW 0.4 ms illustration — 3V3 rail only, NOT directly equal to cell amps)",
                    "50-200 ms audio / wake / camera peak bursts"
                ],
                "time_window": {
                    "start": "t_closure_0 - 10 us (sub-ms bounce) or t_burst_0 - 1 ms (3-200 ms burst)",
                    "end": "t_closure_last + 1.0 ms (bounce full train, NOT single pulse width) or t_burst_end + 10 ms recovery",
                    "steady_vs_transient": "TRANSIENT_MULTI_WINDOW_PULSE"
                },
                "operating_envelope_soc_temp_age_pvt": {
                    "soc_pct": [5, 20, 50, 100],
                    "temperature_C": "0..60 C (cold 0 C worst droop / high DCIR; hot 60 C worst thermal / low R_on peak inrush)",
                    "aging_and_esr": "Fresh (minimum DCIR -> worst peak inrush) AND aged (maximum DCIR -> worst voltage droop)",
                    "pvt_corners": "C_LOC effective capacitance at 4.2/4.35 V 60 C (GRM155R61A106ME44D UNKNOWN), Pogo contact resistance & bounce time distribution (UNKNOWN), parasitic inductance (10 nH model assumption)"
                },
                "measurement_bandwidth_sampling_and_error": {
                    "probe_bandwidth_min": ">= 20 MHz (sub-ms bounce peak & I^2*t integration without aliasing)",
                    "sampling_rate_min": ">= 100 MS/s (<= 10 ns resolution) for sub-ms bounce; >= 1 MS/s for 3-200 ms pulses",
                    "calibration_uncertainty_and_guardband": "Numerical integration error on Q_pos and I^2*t + probe gain/offset U_95 (UNKNOWN until S0 fixture calibration)"
                },
                "protection_and_fault_conditions": [
                    "Internal cell PCM overcurrent/short-circuit trip & recovery time (UNKNOWN — WAIT_EVIDENCE)",
                    "External BQ29700 (~2.5 A est.) / BQ29703 (~4.0 A est.) + CSD85301Q2 OCD/SCP coordination",
                    "Pogo contact arcing / pitting / wear resistance degradation over 10,000 cycles (UNKNOWN)"
                ],
                "provenance_and_gaps": {
                    "approved_sources": ["EVIDENCE_01_REGISTER.json stress_gap (780179fe)", "Z1_ENERGY_AND_SAFETY_FEASIBILITY.json (0b4cc40d)"],
                    "unknown_or_missing_limits": [
                        "Cell vendor sub-ms / 3-10 ms / 50-200 ms pulse SOA (peak, Q, I^2*t, droop, cycle life): UNKNOWN (WAIT_EVIDENCE; RFQ-01/02 137 mA draft does NOT cover 661-1743 mA bounce)",
                        "Pogo per-contact pulse current rating & bounce duration/count distribution: UNKNOWN (WAIT_EVIDENCE; RFQ-03 only cites <=50 mOhm static)",
                        "Internal cell PCM transient blanking time & trip threshold: UNKNOWN (WAIT_EVIDENCE)"
                    ]
                },
                "acceptance_method": "Signed vendor pulse SOA + future authorized S0 calibrated bench fixture measuring I(t), V_term(t), Q_pos, I^2*t per branch across fresh/aged & cold/hot corners."
            },
            {
                "regime_id": "SC-04_CHARGING_SAFETY",
                "regime_name": "Four-Slot Independent Charging, Overcharge Protection & Thermal Cutoff Safety",
                "approval_status": "DRAFT_WAIT_APPROVAL",
                "standing_vs_proposed": {
                    "current_binding_gate": "STANDING_TB6_ALL_DIRECTION_ABS_LT_10MA (CONFLICT with installed BQ25170 nominal charge currents: 20.00 mA RB/LB and 15.71 mA RR/LR)",
                    "proposed_draft_sub_gate_id": "TB6-CHG (DRAFT_WAIT_APPROVAL)",
                    "proposed_draft_limit": "Per-slot V_CHG strictly within cell max charge voltage (RB/LB <= 4.20 V class; RR/LR <= 4.35 V class) and I_CHG strictly <= vendor guaranteed charge current at actual T_cell (0..45 C); ISET low-current (<50 mA) loop stability verified per TI SLUSDJ8A §7.3.1.1."
                },
                "measurement_node": "Per-slot BQ25170 OUT pin (VBAT_SW_RB/RR/LB/LR), cell terminal/tab, BQ2970x BAT/VSS/V- pins, and TS/NTC pin.",
                "current_sign_and_direction": "Negative relative to discharge convention (controlled charging current into cell while USB VBUS_5V = 5.0 V is present).",
                "applicable_events": [
                    "Normal USB-C 5 V CC/CV charging across all 4 slots (RB/LB 20.0 mA @ 4.20 V; RR/LR 15.71 mA @ 4.35 V)",
                    "Charging under concurrent system load (charge termination / safety timer behavior)",
                    "Hot/cold battery temperature fault (TS pin cutoff — standard BQ25170 basic Cold/Hot window, NOT BQ25170J JEITA)",
                    "Single-fault overcharge / wrong-voltage-class cell insertion hazard"
                ],
                "time_window": {
                    "start": "USB VBUS attach (t_vbus_0) through pre-charge, CC, CV, termination, and recharge cycles",
                    "end": "Charge termination / fault latch / VBUS removal",
                    "steady_vs_transient": "CONTINUOUS_CHARGING_AND_LOOP_STABILITY_TRANSIENT"
                },
                "operating_envelope_soc_temp_age_pvt": {
                    "soc_pct": [0, 5, 50, 100],
                    "temperature_C": "0..45 C nominal Li-Ion charge window (exact cell vendor charge temp window WAIT_EVIDENCE); skin G26 <= 41.0 C",
                    "aging_and_esr": "Fresh & aged cells (higher DCIR triggers earlier CV entry and affects termination)",
                    "pvt_corners": "BQ25170 VBAT_REG (+/-0.5% @25C, full-temp min/max table pending extraction), K_ISET=300 (+/-10% typ/spec), R_VSET/R_ISET exact MPN/tolerance/TC (UNKNOWN), missing <50 mA ISET RC compensation network"
                },
                "measurement_bandwidth_sampling_and_error": {
                    "probe_bandwidth_min": "DC accuracy <= +/-0.1% voltage / <= +/-1% current + >= 1 MHz AC probe on ISET & OUT to check <50 mA loop oscillation",
                    "sampling_rate_min": ">= 10 MS/s for ISET stability check; >= 10 S/s for full CC/CV thermal profile",
                    "calibration_uncertainty_and_guardband": "DMM/shunt U_95 <= 5 mV on VBAT_REG so 4.20 V / 4.35 V compliance is strictly guardbanded"
                },
                "protection_and_fault_conditions": [
                    "Primary charger regulation: BQ25170DSGR (U7/U8/U22/U23) — currently MISSING TI SLUSDJ8A §7.3.1.1 recommended <50 mA ISET RC stability filter",
                    "Secondary board OVP/UVP/OCC: BQ29700DSER (RB/LB: OVP 4.275 V, UVP 2.80 V, OCC -100 mV) & BQ29703DSER (RR/LR: OVP 4.425 V, UVP 2.30 V, OCC -100 mV) + CSD85301Q2",
                    "CRITICAL SLOT HAZARD: PACK-149 (1x4.20V + 3x4.35V) conflicts with fixed 2+2 board slots; placing a 4.20 V cell in a 4.35 V slot is NOT caught by BQ29703 (OVP 4.425 V)",
                    "Tertiary cell internal PCM OVP/OCC (UNKNOWN / WAIT_EVIDENCE)"
                ],
                "provenance_and_gaps": {
                    "approved_sources": ["INTERFACE_CONVERGENCE.json (83d8ddf4)", "TI_BQ25170_SLUSDJ8A.pdf (raw sha256 90ddfdb3...)", "TI SLUSBU9 BQ2970x"],
                    "unknown_or_missing_limits": [
                        "Exact R_VSET / R_ISET resistor MPNs & TC: UNKNOWN",
                        "BQ25170 <50 mA ISET RC stability verification on actual load: WAIT_EVIDENCE / NOT_INSTANTIATED",
                        "Cell NTC presence (LP400718 BAT02 states 'NTC no') & NTC R25/Beta curve vs BQ25170 TS window: WAIT_EVIDENCE",
                        "Internal cell PCM OVP/UVP/OCC vs BQ29700/BQ29703 coordination: WAIT_EVIDENCE",
                        "Owner approval excluding controlled charging (15.7-22.2 mA) from TB6 < 10 mA & ruling on PACK-149 slot mismatch: WAIT_APPROVAL"
                    ]
                },
                "acceptance_method": "Primary datasheet tolerance stack + signed cell PCM/NTC specs + future authorized S0 bench CC/CV, ISET AC stability, and TS cold/hot fault cutoff test."
            }
        ],
        "explicit_non_conclusions": [
            "This draft DOES NOT modify, waive, or relax the standing per-branch |I_peak| < 10.0 mA gate.",
            "This draft DOES NOT close R1Z-GPT-04, M09, T02, or any of the 38 technical gates.",
            "This draft DOES NOT claim historical TB6 reverse-only wording proves the current standing requirement is wrong.",
            "This draft DOES NOT authorize SPICE re-runs, formal ECO, live energizing, or RFQ dispatch."
        ]
    }


def build_vendor_evidence(now_utc: str) -> dict:
    return {
        "document_id": "IC01_CONV_04_VENDOR_EVIDENCE_AND_MIN_RFQ_DRAFT",
        "task_id": "IC01-CONV-04 / HALO-SAFETY-ICD-01",
        "decision_ref": "DEC-181, DEC-184",
        "timestamp_utc": now_utc,
        "status": "WAIT_EVIDENCE / RFQ_DRAFT_ONLY_NOT_SENT",
        "governance": {
            "pack_142_priority_research_only": True,
            "pack_142_not_formally_selected": True,
            "pack_149_1plus3_conflict_retained": True,
            "fixed_board_slots_unchanged": "RB=4.20V(27k/15k), LB=4.20V(27k/15k), RR=4.35V(24k/19.1k), LR=4.35V(24k/19.1k)",
            "zero_rfq_sent": True,
            "zero_procurement": True,
            "zero_unauthorized_disclosure": True,
            "zero_charger_setting_changes": True
        },
        "battery_and_charging_vendor_evidence": [
            {
                "item_id": "VE-BAT-LP400718",
                "part_number": "LP400718",
                "pack_role": "PACK-142 base cells (2 pcs: RB, LB; 4.20 V slots); PACK-149 base cell (1 pc)",
                "source_document": {
                    "ref_key": "BAT02 (05 SCM EVIDENCE_01_REGISTER.json Blob 780179fe)",
                    "url": "https://polybattery.com/product/4mm-thin-3-7-volt-small-rechargeable-lipo-battery-40mah-lp400718",
                    "revision": "UNKNOWN",
                    "page_or_section": "Supplier web product electrical table & quantity breaks",
                    "raw_sha256": "UNKNOWN (web-only page check; no signed manufacturer datasheet PDF in repo)"
                },
                "applicable_conditions": "Supplier web listing: 0.5C charge/discharge at 23+/-5 C, >=80% after 500 cycles; lists 'PCM yes, NTC no'.",
                "guaranteed_values": {},
                "typical_or_catalog_values": {
                    "capacity_mAh": "40 min / 45 typ (supplier listing only — NOT signed HALO guarantee)",
                    "nominal_voltage_V": 3.7,
                    "charge_voltage_V": 4.20,
                    "listed_discharge_mA": "40 mA (1C catalog)",
                    "listed_charge_mA": "20 mA (0.5C catalog)",
                    "listed_impedance_mOhm": "<200 mOhm (measurement method/frequency unresolved — NOT DCIR)",
                    "listed_mass_g": "~0.8 g",
                    "listed_pcm_ntc": "PCM=yes (thresholds UNKNOWN), NTC=no"
                },
                "missing_values_wait_evidence": [
                    "Approved exact manufacturer/factory SKU & assembly revision (same code 'LP400718' appears with conflicting protection specs across vendors)",
                    "Signed SOC [100,50,20,5]% x Temp [0,25,45,60] C fresh & aged DCIR matrix (incl. PCM & tab)",
                    "Signed pulse SOA: sub-ms Pogo bounce (peak, Q, I^2*t, 4 closures), 3-10 ms, 50-200 ms, and reverse-current tolerance",
                    "Internal PCM exact OVP/UVP/OCD/OCC/SCP thresholds, blanking delays, and recovery behavior vs external BQ29700DSER",
                    "Folded-tab + PCM max envelope (<= 19.5 x 7.60 x 4.10 mm) & measured mass",
                    "Absence of internal NTC vs PCB NTC_RB/NTC_LB thermal coupling to cell body"
                ],
                "halosafety_applicability": "UNKNOWN",
                "status": "WAIT_EVIDENCE"
            },
            {
                "item_id": "VE-BAT-GRP220535",
                "part_number": "GRP220535",
                "pack_role": "PACK-142 removable tail cells (2 pcs: RR, LR; 4.35 V slots); PACK-149 tail cells (2 pcs)",
                "source_document": {
                    "ref_key": "BAT01 (05 SCM EVIDENCE_01_REGISTER.json Blob 780179fe)",
                    "url": "https://www.grepow.com/shaped-battery/ultra-narrow-battery.html",
                    "revision": "UNKNOWN",
                    "page_or_section": "Grepow ultra-narrow shaped battery catalog table",
                    "raw_sha256": "UNKNOWN (web-only catalog table; no signed manufacturer datasheet PDF in repo)"
                },
                "applicable_conditions": "Catalog row only; generic Grepow low-temperature line explicitly NOT transferable to GRP220535.",
                "guaranteed_values": {},
                "typical_or_catalog_values": {
                    "capacity_mAh": 31.0,
                    "charge_voltage_V": 4.35,
                    "catalog_discharge_rate": "2C (62 mA catalog — NOT signed HALO guarantee)"
                },
                "missing_values_wait_evidence": [
                    "Exact HV SKU, lot specification & signed manufacturer datasheet",
                    "Signed SOC [100,50,20,5]% x Temp [0,25,45,60] C fresh & aged DCIR matrix (incl. PCM & folded tab)",
                    "Signed pulse SOA covering sub-ms bounce (up to 1742.94 mA / 93.2 uC / 8.05e-5 A^2s in Z1 model), 3-10 ms, 50-200 ms, and reverse-current tolerance",
                    "Internal PCM thresholds & recovery vs external BQ29703DSER + CSD85301Q2",
                    "Measured mass & max envelope with folded tabs + PCM (<= 39.2 x 5.75 x 2.50 mm)",
                    "Internal NTC availability & thermal coupling to NTC_RR / NTC_LR"
                ],
                "halosafety_applicability": "UNKNOWN",
                "status": "WAIT_EVIDENCE"
            },
            {
                "item_id": "VE-BAT-GRP220550",
                "part_number": "GRP220550",
                "pack_role": "PACK-149 backup candidate 3rd HV cell (1 pc) — CONFLICTS with fixed 2+2 board charging slots!",
                "source_document": {
                    "ref_key": "BAT01 (05 SCM EVIDENCE_01_REGISTER.json Blob 780179fe)",
                    "url": "https://www.grepow.com/shaped-battery/ultra-narrow-battery.html",
                    "revision": "UNKNOWN",
                    "page_or_section": "Grepow ultra-narrow shaped battery catalog table",
                    "raw_sha256": "UNKNOWN (web-only catalog table)"
                },
                "applicable_conditions": "Catalog row only; PACK-149 composition (1x LP400718 4.20V + 2x GRP220535 4.35V + 1x GRP220550 4.35V = 1+3) structurally conflicts with fixed 2+2 board VSET.",
                "guaranteed_values": {},
                "typical_or_catalog_values": {
                    "capacity_mAh": 47.0,
                    "charge_voltage_V": 4.35,
                    "catalog_discharge_rate": "2C (94 mA catalog — NOT signed HALO guarantee)"
                },
                "missing_values_wait_evidence": [
                    "All signed SOA/DCIR/PCM/mass/envelope items (<= 51.5 x 5.75 x 2.75 mm) identical to GRP220535",
                    "Formal Owner DEC ruling on 1+3 vs 2+2 slot incompatibility before any PACK-149 engineering adoption"
                ],
                "halosafety_applicability": "CONFLICT_SLOT_MISMATCH_AND_UNKNOWN",
                "status": "CONFLICT_SLOT_MISMATCH / WAIT_EVIDENCE / WAIT_APPROVAL"
            },
            {
                "item_id": "VE-IC-BQ25170DSGR",
                "part_number": "BQ25170DSGR",
                "pack_role": "4x independent linear chargers: PCB1:U7 (RB), PCB1:U8 (RR), PCB2:U22 (LB), PCB2:U23 (LR)",
                "source_document": {
                    "ref_key": "TI_BQ25170_SLUSDJ8A.pdf (git 001fd2a2:sourcing/ic01_r1x/evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf)",
                    "git_blob": "6352ef011b9449798abf1ee0228a7e19c00a5a4c",
                    "url": "https://www.ti.com/lit/ds/symlink/bq25170.pdf",
                    "revision": "SLUSDJ8A",
                    "page_or_section": "§7.3.1.1 ISET Pin Detection (<50 mA RC stability recommendation); VSET bin table; p.32 DSG0008A mechanical drawing",
                    "raw_sha256": "90ddfdb38e001e2b528a3b7605acad04ba7bfd36bc5594d27cff002076c7b545"
                },
                "applicable_conditions": "1s Li-Ion linear charger; V_IN = 3.0..6.6 V; VSET digital resistor binning (+/-1%, <200 ppm/C recommended); I_CHG = K_ISET / R_ISET; standard BQ25170 uses basic TS Cold/Hot cutoff (NOT BQ25170J JEITA foldback).",
                "guaranteed_values": {
                    "vset_bin_27k_V": "4.20 V bin (RB/LB); TI VBAT_REG accuracy +/-0.5% (25 C); full-temp +/-0.8% bounds in repo ledger = [4.1664, 4.2336] V (exact full-temp table row min/max extraction from local PDF pending OCR/PDF parser)",
                    "vset_bin_24k_V": "4.35 V bin (RR/LR); full-temp +/-0.8% bounds in repo ledger = [4.3152, 4.3848] V",
                    "dsg0008a_package": "WSON-8 DSG 2.00 x 2.00 x 0.80 mm max + EPAD (SLUSDJ8A p.32 verified in FACT_01)"
                },
                "typical_or_catalog_values": {
                    "K_ISET": "300 A*Ohm (300 V*mA) +/-10% accuracy spec -> RB/LB (15.0 kOhm 1%) = 20.00 mA nom [17.82..22.22 mA]; RR/LR (19.1 kOhm 1%) = 15.71 mA nom [14.00..17.45 mA]",
                    "ts_profile": "Basic Cold/Hot charge suspend (NOT JEITA current/voltage step-down, which requires BQ25170J)"
                },
                "missing_values_wait_evidence": [
                    "CRITICAL DESIGN GAP: All 4 channels run at 15.7-20.0 mA (< 50 mA), where TI SLUSDJ8A §7.3.1.1 explicitly recommends an extra RC filter on ISET for current-loop stability — NO ISET RC network is instantiated on formal PCB1/PCB2!",
                    "Exact MPN, tolerance & temperature coefficient of R_VSET_RB/RR/LB/LR and R_ISET_RB/RR/LB/LR (marked UNKNOWN in FACT_01)",
                    "Charge termination accuracy & safety-timer behavior under concurrent parallel system load",
                    "Exact NTC R25/Beta match to BQ25170 TS Cold/Hot ratio thresholds"
                ],
                "halosafety_applicability": "PARTIAL_WITH_CRITICAL_LOW_CURRENT_COMPENSATION_GAP",
                "status": "WAIT_EVIDENCE / DESIGN_GAP_FLAGGED_NO_ECO"
            },
            {
                "item_id": "VE-IC-BQ2970X_AND_CSD85301Q2",
                "part_number": "BQ29700DSER (U9/U24) + BQ29703DSER (U10/U25) + CSD85301Q2 (Q1/Q2/Q5/Q6)",
                "pack_role": "4x independent external single-cell hardware protection ICs + dual common-drain N-FETs",
                "source_document": {
                    "ref_key": "FACT_01_SOURCE_INDEX.json (919fc6b2765e7cc4 BQ2970; d4f43fbf807274c6 CSD85301Q2)",
                    "url": "https://www.ti.com/lit/ds/symlink/bq2970.pdf ; https://www.ti.com/lit/ds/symlink/csd85301q2.pdf",
                    "revision": "TI SLUSBU9 (exact rev letter pending local PDF text verification) ; TI SLPS489",
                    "page_or_section": "Device Comparison Table (OVP/UVP/OCC/OCD/SCP) & Electrical Characteristics",
                    "raw_sha256": "BQ2970: 011527de4b541f4ce5170c7621b383cb5fcc5e2e01fee9caeaaaaa54cc495e56 ; CSD85301Q2: d4623adcf700327fae30092d2426a162d1ea57f09841e60c2ca2fdf244c5d449"
                },
                "applicable_conditions": "OVP/UVP sensed BAT-VSS; OCC/OCD/SCP sensed as V_DS drop across dual common-drain CSD85301Q2 (V- to VSS).",
                "guaranteed_values": {
                    "BQ29700DSER_nominal_thresholds": "V_OVP=4.275 V, V_UVP=2.80 V, V_OCC=-0.100 V, V_OCD=+0.100 V, V_SCP=0.500 V (exact -40..85 C min/max bounds from SLUSBU9 table pending local text extraction)",
                    "BQ29703DSER_nominal_thresholds": "V_OVP=4.425 V, V_UVP=2.30 V, V_OCC=-0.100 V, V_OCD=+0.160 V, V_SCP=0.500 V"
                },
                "typical_or_catalog_values": {
                    "estimated_ocd_current_with_CSD85301Q2": "With dual-FET series R_DS(on) ~32-50 mOhm, V_OCD=0.100 V (BQ29700) trips around ~2.0-3.1 A and V_OCD=0.160 V (BQ29703) trips around ~3.2-5.0 A (~50x-100x above 40/62 mA 1C/2C cell rating!).",
                    "protection_role_reality": "External BQ2970x+CSD85301Q2 acts as OVP/UVP and hard short-circuit backup ONLY — it CANNOT provide fine 40-100 mA overcurrent protection!"
                },
                "missing_values_wait_evidence": [
                    "Full-temperature (-40..85 C) min/max OVP/UVP/OCD/OCC tolerances and delay times extracted directly from verified SLUSBU9 revision",
                    "CSD85301Q2 R_DS(on) worst-case min/max at V_GS = 2.8..4.35 V across 0..60 C",
                    "Series protection coordination between external BQ29700/BQ29703 and internal cell PCM (which trips first, latch/auto-recovery conflict, added series impedance)"
                ],
                "halosafety_applicability": "BACKUP_OVP_UVP_SCP_ONLY / COORDINATION_UNKNOWN",
                "status": "WAIT_EVIDENCE"
            },
            {
                "item_id": "VE-PASSIVE-NTC",
                "part_number": "NTC_RB / NTC_RR / NTC_LB / NTC_LR (Murata NCP15 series candidate)",
                "pack_role": "4-slot battery temperature sensing into BQ25170 TS pins",
                "source_document": {
                    "ref_key": "FACT_01_SOURCE_INDEX.json (ce742d86ea81dca0)",
                    "url": "https://www.murata.com/-/media/webrenewal/products/thermistor/ntc/ncp/ncp15.ashx?cvid=20231225010000000000&la=en-us",
                    "revision": "UNKNOWN",
                    "page_or_section": "UNKNOWN",
                    "raw_sha256": "UNKNOWN"
                },
                "applicable_conditions": "Must match BQ25170 TS bias current & Cold/Hot voltage ratio windows and maintain physical thermal coupling to each cell.",
                "guaranteed_values": {},
                "typical_or_catalog_values": {
                    "nominal_type": "10 kOhm NTC assumed in legacy notes"
                },
                "missing_values_wait_evidence": [
                    "Exact installed NTC MPN, R25 tolerance, B25/50 or B25/85 constant & tolerance",
                    "Physical mounting/thermal coupling to base cells (LP400718 listing explicitly says 'NTC no') and removable tail cells (NTC_RR/LR routed across Pogo pin 4)",
                    "Verified Cold (0 C) and Hot (45 C) actual trip temperatures with BQ25170 TS ratios"
                ],
                "halosafety_applicability": "UNKNOWN",
                "status": "WAIT_EVIDENCE"
            }
        ],
        "indexed_05_scm_existing_gaps_no_duplicate_search": {
            "source_commit": SCM_05_COMMIT,
            "source_blob": "780179fe4406f81b2ab49832366b95b8d52dac96",
            "rule": "Indexed by dependency ONLY per DEC-181; ZERO duplicate web searches executed for already-closed/exhausted 05 SCM gaps.",
            "items": [
                {"id": "TLV9022DSGR / TLV9032DSGR", "status": "WAIT_EVIDENCE", "gap": "SNOSDA3H (sha256 0a240955...) provides TYP_ONLY at 100 mV OD; guaranteed MAX T_PD at 10-20 mV OD across 0-60 C is UNKNOWN"},
                {"id": "GRM155R61A106ME44D (C_LOC)", "status": "WAIT_EVIDENCE", "gap": "Murata dynamic list 2608 has ME11/ME18 only, NOT ME44D; C(V,T,age) at 4.2/4.35 V 60 C is UNKNOWN"},
                {"id": "POGO 2x4 1.27 mm SMT", "status": "WAIT_EVIDENCE", "gap": "CFE BF37111-10254H0A rejected (10-pin round 2.54 mm); exact 8-pin 2x4 drawing, pin-1 index, mirror map & bounce curve UNKNOWN"},
                {"id": "TH-DFM (WSON-8/6 on 0.80 mm 6L/4L ENIG)", "status": "WAIT_EVIDENCE", "gap": "JLCPCB written ordinary-TH fanout & opposite-face mask clearance confirmation pending RFQ-04"},
                {"id": "RFQ-05 (0712 micro-box speaker)", "status": "WAIT_SEND", "gap": "Indexed in 05 SCM RFQ_01_05_READINESS.json (b2414d8d); out of A2 battery/Pogo focus"}
            ]
        },
        "minimal_incremental_rfq_supplement_drafts": {
            "dispatch_status": "DRAFT_ONLY / NOT_SENT / ZERO_EXTERNAL_TRANSMISSION",
            "disclosure_policy": "Text-only minimum engineering parameters ONLY; ZERO CAD, ZERO private waveforms, ZERO proprietary schematic/PCB disclosure, ZERO purchasing/payment.",
            "prerequisites_before_any_send": [
                "Owner / Central formal dispatch authorization",
                "Verified vendor engineering recipient & lawful outbound sender account (currently UNVERIFIED in 05 SCM CHANNEL_CHECK.json)"
            ],
            "drafts": [
                {
                    "rfq_id": "RFQ-01-DELTA-DRAFT",
                    "target_parts": ["GRP220535 (31 mAh, 4.35 V — PACK-142 priority)", "GRP220550 (47 mAh, 4.35 V — PACK-149 backup, separate line)"],
                    "existing_05_baseline_sha256": "60636ea0759f40c1802e2fd6e9816addc2e749f92788000509d82841ae36f045",
                    "minimum_incremental_questions_draft": [
                        "1. Signed datasheet specifying exact SKU/lot, continuous max discharge/charge current across 0/25/45/60 C, and permitted reverse-current / reverse-charge tolerance (peak & charge).",
                        "2. Signed SOC [100,50,20,5]% x Temp [0,25,45,60] C DCIR (deltaV/deltaI method, fresh AND aged/end-of-life, including internal PCM and folded tab).",
                        "3. Signed pulse SOA across sub-ms (0.1-1 ms single & 4-pulse train: max peak current, charge, I^2*t), 3-10 ms, and 50-200 ms windows (note: existing 137 mA draft does NOT cover sub-ms hot-plug inrush).",
                        "4. Exact internal PCM IC model & thresholds (OVP, UVP, OCD, OCC, SCP, trip/release delays) + whether an internal 10 kOhm NTC can be integrated or is absent."
                    ]
                },
                {
                    "rfq_id": "RFQ-02-DELTA-DRAFT",
                    "target_parts": ["LP400718 (40 mAh, 4.20 V — PACK-142 priority)"],
                    "existing_05_baseline_sha256": "28a239d1944d4d24bb3067840651a5895401e890e541e75a80e11abe88cdd802",
                    "minimum_incremental_questions_draft": [
                        "1. Confirm actual cell manufacturer, exact protected SKU, and whether internal 10 kOhm NTC is available (public listing states 'NTC no').",
                        "2. Signed SOC [100,50,20,5]% x Temp [0,25,45,60] C fresh & aged DCIR (deltaV/deltaI method, NOT 1 kHz AC impedance).",
                        "3. Signed pulse SOA (sub-ms 4-pulse train peak/Q/I^2*t, 3-10 ms, 50-200 ms) and reverse-current tolerance.",
                        "4. Signed internal PCM OVP/UVP/OCD/OCC/SCP thresholds & release behavior for series coordination with external BQ29700DSER."
                    ]
                },
                {
                    "rfq_id": "RFQ-03-DELTA-DRAFT",
                    "target_parts": ["2x4 1.27 mm pitch SMT Pogo connector + gold-plated target pad set (L & R temples)"],
                    "existing_05_baseline_sha256": "f38a9fcfdb87117e95a20659a67358d5d647b5ef0863541fa3c33ce8fa331db1",
                    "minimum_incremental_questions_draft": [
                        "1. Signed 2D mechanical drawing + exact MPN specifying pin-1 index, full 1..8 contact numbering on BOTH plug face and mating target face, and whether L/R mirror-symmetric variants exist.",
                        "2. Exact physical location and numbering of the recessed make-last/break-first pin (0.18 +/- 0.05 mm recess, 0.48 mm stroke) + guaranteed make/break sequence under mating tilt/skew tolerance so DET ALWAYS breaks first and GND ALWAYS breaks last on BOTH left and right sides.",
                        "3. Per-contact bounce duration/closure-count distribution, pulse current rating (sub-ms inrush), contact resistance after 10,000 cycles/sweat exposure, and mating interface compatibility with PCB 1x8 0.70 mm flex pad array (or required carrier flex adapter)."
                    ]
                }
            ]
        }
    }


def build_system_icd(now_utc: str) -> dict:
    # Live hash of formal PCBs to prove read-only geometry extraction
    pcb1 = REPO / "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb"
    pcb2 = REPO / "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb"
    pcb3 = REPO / "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb"

    return {
        "document_id": "IC01_CONV_04_SYSTEM_ICD",
        "task_id": "IC01-CONV-04 / HALO-SAFETY-ICD-01",
        "decision_ref": "DEC-182, DEC-184",
        "timestamp_utc": now_utc,
        "status": "REWORK_SCOPED / UNKNOWN_INTERFACES_BLOCKED",
        "governance": "READ_ONLY_EXTRACTION_FROM_FIXED_FORMAL_PCBS_AND_CONTRACTS / ZERO_ECO / ZERO_FAKE_GPIOS / ZERO_COVERT_CAPTURE / ZERO_LIVE_ENERGIZING",
        "formal_pcb_sources_verified": {
            "PCB1": {"path": pcb1.relative_to(REPO).as_posix(), "sha256": sha256_file(pcb1)},
            "PCB2": {"path": pcb2.relative_to(REPO).as_posix(), "sha256": sha256_file(pcb2)},
            "PCB3": {"path": pcb3.relative_to(REPO).as_posix(), "sha256": sha256_file(pcb3)},
        },
        "icd_01_bilateral_pogo_end_to_end": {
            "overall_status": "UNKNOWN_WAIT_EVIDENCE (DO NOT infer mating from pin numbers or boolean flags!)",
            "critical_geometry_finding_from_live_kicad_pcb": {
                "pcb2_j_pogo_l": {
                    "footprint": "HALO_R6R3_REAL:POGO_8P_QR_FLEX_IPC",
                    "value": "CN-8PIN-MAG-QR-SET",
                    "layer": "F.Cu",
                    "position_mm": {"x": 28.4, "y": 3.7, "rot_deg": 0},
                    "physical_pad_array_geometry": "1x8 single-row linear 0.70 mm pitch flex-solder pads (x=0, y=-2.45..+2.45 mm in 0.70 mm steps) — NOT a 2x4 1.27 mm SMT connector footprint!"
                },
                "pcb3_j_pogo_r": {
                    "footprint": "HALO_R6R3_REAL:POGO_8P_QR_FLEX_IPC",
                    "value": "CN-8PIN-MAG-QR-SET",
                    "layer": "F.Cu",
                    "position_mm": {"x": 16.05, "y": 3.7, "rot_deg": 0},
                    "physical_pad_array_geometry": "1x8 single-row linear 0.70 mm pitch flex-solder pads (x=0, y=-2.45..+2.45 mm in 0.70 mm steps) — identical un-mirrored pad numbering on F.Cu!"
                },
                "rfq03_target_connector": "2x4 array, 1.27 mm pitch SMT Pogo pin header + flat gold target inside 4.80 x 5.50 x 6.40 mm carrier, contact 7 recessed 0.18 +/- 0.05 mm, working stroke 0.48 mm.",
                "structural_mismatch_discovered": "There is an UNDOCUMENTED physical transition between the PCB 1x8 0.70 mm flex-solder pad array (POGO_8P_QR_FLEX_IPC) and the 2x4 1.27 mm Pogo carrier in RFQ-03. Furthermore, BOTH PCB2 (Left) and PCB3 (Right) place pads 1..8 identically on F.Cu without mirror mapping, whereas left and right temples are mirror-symmetric across the sagittal plane!"
            },
            "four_hop_physical_chain": [
                {"hop": 1, "segment": "Board solder pad (PCB2:J_POGO_L / PCB3:J_POGO_R, 1x8 0.70 mm)", "status": "VERIFIED_IN_FORMAL_PCB"},
                {"hop": 2, "segment": "Interconnect flex / adapter harness (1x8 0.70 mm -> 2x4 1.27 mm carrier)", "status": "UNKNOWN (missing schematic & L/R pinout drawing)"},
                {"hop": 3, "segment": "2x4 1.27 mm Pogo plug face (vendor contact 1..8, recessed pin 0.18+/-0.05 mm)", "status": "UNKNOWN (no signed vendor drawing or pin-1 index)"},
                {"hop": 4, "segment": "Removable tail module target face (L vs R sagittal mirror symmetry, tilt tolerance, make/break order)", "status": "UNKNOWN (no signed vendor/ME mating tolerance stack)"}
            ],
            "board_pad_table": [
                {"pad": 1, "y_mm": -2.45, "PCB2_J_POGO_L": "V5_POGO_L", "PCB3_J_POGO_R": "V5_POGO_R", "hop2_harness": "UNKNOWN", "hop3_vendor_contact": "UNKNOWN", "hop4_target_face": "UNKNOWN", "required_sequence": "INTERMEDIATE (after GND, before DET)"},
                {"pad": 2, "y_mm": -1.75, "PCB2_J_POGO_L": "VBAT_SW_LR", "PCB3_J_POGO_R": "VBAT_SW_RR", "hop2_harness": "UNKNOWN", "hop3_vendor_contact": "UNKNOWN", "hop4_target_face": "UNKNOWN", "required_sequence": "INTERMEDIATE (after GND, before DET)"},
                {"pad": 3, "y_mm": -1.05, "PCB2_J_POGO_L": "BAT_LR_N", "PCB3_J_POGO_R": "BAT_RR_N", "hop2_harness": "UNKNOWN", "hop3_vendor_contact": "UNKNOWN", "hop4_target_face": "UNKNOWN", "required_sequence": "MAKE_FIRST_OR_WITH_GND (before VBAT_SW)"},
                {"pad": 4, "y_mm": -0.35, "PCB2_J_POGO_L": "NTC_LR", "PCB3_J_POGO_R": "NTC_RR", "hop2_harness": "UNKNOWN", "hop3_vendor_contact": "UNKNOWN", "hop4_target_face": "UNKNOWN", "required_sequence": "INTERMEDIATE"},
                {"pad": 5, "y_mm": 0.35, "PCB2_J_POGO_L": "DET_L_REM", "PCB3_J_POGO_R": "DET_R_REM", "hop2_harness": "UNKNOWN", "hop3_vendor_contact": "UNKNOWN (MUST map to recessed pin!)", "hop4_target_face": "UNKNOWN", "required_sequence": "MAKE_LAST / BREAK_FIRST (mandatory recessed pin)"},
                {"pad": 6, "y_mm": 1.05, "PCB2_J_POGO_L": "WET_PAD_L", "PCB3_J_POGO_R": "WET_PAD_R", "hop2_harness": "UNKNOWN", "hop3_vendor_contact": "UNKNOWN", "hop4_target_face": "UNKNOWN", "required_sequence": "INTERMEDIATE"},
                {"pad": 7, "y_mm": 1.75, "PCB2_J_POGO_L": "GND", "PCB3_J_POGO_R": "GND", "hop2_harness": "UNKNOWN", "hop3_vendor_contact": "UNKNOWN (HAZARD if RFQ contact 7 recess lands here!)", "hop4_target_face": "UNKNOWN", "required_sequence": "MAKE_FIRST / BREAK_LAST (NEVER recessed!)"},
                {"pad": 8, "y_mm": 2.45, "PCB2_J_POGO_L": "GND", "PCB3_J_POGO_R": "GND", "hop2_harness": "UNKNOWN", "hop3_vendor_contact": "UNKNOWN", "hop4_target_face": "UNKNOWN", "required_sequence": "MAKE_FIRST / BREAK_LAST"}
            ],
            "mandatory_mating_acceptance_criteria": {
                "left_and_right_must_both_pass_independently": True,
                "required_make_order": "GND (pads 7,8) & BAT_N (pad 3) BEFORE V5/VBAT/NTC/WET BEFORE DET (pad 5)",
                "required_break_order": "DET (pad 5) strictly FIRST (at least delta_h_min > worst_case_tilt_displacement before VBAT_SW/V5), GND strictly LAST",
                "worst_case_tolerance_check": "recess_min (0.18 - 0.05 = 0.13 mm) MUST exceed (2x4_pin_pitch_span * sin(max_mating_tilt_deg) + coplanarity_tol + carrier_stack_tol) — currently UNKNOWN because mating tilt & carrier tolerance stack are missing!"
            }
        },
        "icd_02_four_slot_charging_interface": {
            "status": "WAIT_EVIDENCE_AND_PACK149_CONFLICT",
            "fixed_slots": {
                "RB": {"board": "PCB1", "charger": "U7 BQ25170DSGR", "prot": "U9 BQ29700DSER + Q1 CSD85301Q2", "VSET": "27k -> 4.20 V", "ISET": "15k -> 20.00 mA", "ISET_lt50mA_RC": False},
                "RR": {"board": "PCB1/PCB3 via J_TAIL_1/3 & J_POGO_R", "charger": "U8 BQ25170DSGR", "prot": "U10 BQ29703DSER + Q2 CSD85301Q2", "VSET": "24k -> 4.35 V", "ISET": "19.1k -> 15.71 mA", "ISET_lt50mA_RC": False},
                "LB": {"board": "PCB2", "charger": "U22 BQ25170DSGR", "prot": "U24 BQ29700DSER + Q5 CSD85301Q2", "VSET": "27k -> 4.20 V", "ISET": "15k -> 20.00 mA", "ISET_lt50mA_RC": False},
                "LR": {"board": "PCB2 via J_POGO_L", "charger": "U23 BQ25170DSGR", "prot": "U25 BQ29703DSER + Q6 CSD85301Q2", "VSET": "24k -> 4.35 V", "ISET": "19.1k -> 15.71 mA", "ISET_lt50mA_RC": False}
            },
            "pack_142_vs_pack_149": {
                "PACK_142": "2x4.20V + 2x4.35V matches fixed 2+2 slot count ONLY; safety remains WAIT_EVIDENCE",
                "PACK_149": "1x4.20V + 3x4.35V CONFLICTS with fixed 2+2 board slots (CONFLICT_SLOT_MISMATCH retained; zero setting changes)"
            }
        },
        "icd_03_brow_fpc_and_camera_privacy": {
            "overall_status": "UNKNOWN_WAIT_EVIDENCE / HARDWARE_PRIVACY_INTERLOCK_MISSING",
            "brow_fpc_three_connector_audit": {
                "PCB1_J_FPC_R1": {"part": "FH35C-25S-0.3SHW(50)", "layer": "B.Cu", "at_mm": [10.0, 2.5], "wired_pins": 21, "unassigned_pins": [22, 23, 24, 25], "key_rails_and_buses": ["VSYS", "VBUS_5V", "GND", "I2C_SDA/SCL", "SPI_OPT_*", "1V8", "3V3", "I2C1_SDA/SCL", "ADC_VBAT_LB/LR", "WET_EN_L", "ADC_SKIN_L", "OPT_DET", "VSYS_OPT_EN", "HW_SHED_N"]},
                "PCB1_J_FPC_R2": {"part": "FH35C-25S-0.3SHW(50)", "layer": "B.Cu", "at_mm": [20.1, 2.5], "wired_pins": 12, "unassigned_pins": [13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25], "key_signals": ["CAM_PCLK (p1)", "CAM_VSYNC (p2)", "CAM_HREF (p3)", "I2S_BCLK/LRCLK/DOUT/DIN (p4..7)", "DET_L_REM (p8)", "WET_INT (p9)", "PRIVACY_LED_SENSE (p10)", "BTN_MAIN (p11)", "GND (p12)"]},
                "PCB2_J_FPC_L1": {"part": "FH35C-25S-0.3SHW(50)", "layer": "B.Cu", "at_mm": [4.95, 3.7], "wired_pins": 17, "unassigned_pins": [5, 6, 20, 21, 22, 23, 24, 25], "note": "Carries VSYS/VBUS/GND/I2S/DET_L_REM/3V3/I2C1/ADC/WET_EN_L/HW_SHED_N — does NOT carry 1V8, CAM_*, OPT_*, or PRIVACY_LED_SENSE; brow FPC schematic/netlist does NOT exist in repo (UNKNOWN)."}
            },
            "camera_subsystem_complete_chain_audit": {
                "module_exact_mpn": "UNKNOWN (BOM U5-13 lists ambiguous 'OV5640-DVP-MOD (or GC2145)'; no datasheet or pinout in repo)",
                "present_signals": ["CAM_PCLK (U1.19->J_FPC_R2.1)", "CAM_VSYNC (U1.21->J_FPC_R2.2)", "CAM_HREF (U1.22->J_FPC_R2.3)", "I2C1_SDA/SCL (U1.23/24->J_FPC_R1.12/13)", "1V8 always-on from U5 LP5907 (EN tied to 3V3!)", "3V3", "PRIVACY_LED_SENSE (J_FPC_R2.10 -> 100k PD -> U2.4 TCA6408A read-only input)"],
                "missing_signals_not_invented": ["CAM_D0..CAM_D7 parallel pixel data bus", "CAM_XCLK master clock", "CAM_PWDN / CAM_RESET", "Dedicated switchable camera power rail(s) (AVDD/DVDD/DOVDD)", "Independent hardware privacy interlock switch"],
                "u1_esp32_s3fh4r2_pin_budget": {
                    "remaining_non_spi_unassigned_pins": [8, 28, 41, 42, 51, 52],
                    "count": 6,
                    "includes_strapping_pins": [51, 52],
                    "required_for_8bit_parallel_dvp": "9-10 pins (D0..D7 + XCLK [+ PWDN/RESET]) -> strictly exceeds 6 remaining pins without reassignment or off-board bridge",
                    "no_fake_gpio_rule": "ZERO fake GPIOs assigned; camera capture readiness is strictly UNKNOWN_WAIT_EVIDENCE."
                }
            },
            "legal_informed_privacy_and_failsafe_contract": {
                "frozen_industrial_design_constraint": "Flush/low-profile hidden camera integration with recognizable lens and visible capture status indicator; NO brow-center LED.",
                "mandatory_hardware_interlock_requirements": [
                    "1. Informed Consent & Recognizable State: Capture MUST be visually recognizable to bystanders/user whenever sensor is powered or clocked.",
                    "2. Independent Hardware Power/Clock Interlock: Camera AVDD/DVDD/DOVDD load switch AND XCLK gate MUST be electrically interlocked in hardware with the visible capture status indicator current path (NOT software-only GPIO!).",
                    "3. Revocation & Fault Fail-Safe: User consent revocation, open-circuit/shorted privacy LED fault, MCU reset/hang, FPC disconnect, or HW_SHED_N MUST deterministically force camera rails < 0.05 V and XCLK OFF in hardware.",
                    "4. Zero Covert Capture: No hardware bypass path, no unlit capture mode, no unauthorized acquisition code."
                ],
                "planned_synthetic_local_verification_only": [
                    "P-01: Power-on & MCU held in RESET -> camera supply < 0.05 V, indicator OFF.",
                    "P-02: Open-circuit & short-circuit fault injection on privacy indicator -> hardware interlock forces camera supply OFF and U2.4 PRIVACY_LED_SENSE reports fault.",
                    "P-03: Authorized local enable & immediate revocation -> indicator illuminates BEFORE sensor supply/XCLK rises; revocation cuts supply deterministically within bounded hardware delay."
                ]
            }
        },
        "icd_04_four_branch_current_observability": {
            "status": "PROVEN_UNOBSERVABLE_FROM_2_SIDE_SUMS / BENCH_ONLY_PLAN",
            "existing_onboard_gauges": ["PCB1:U6 (BQ27427YZFR) -> measures I_R = I_RB + I_RR", "PCB2:U21 (BQ27427YZFR) -> measures I_L = I_LB + I_LR"],
            "linear_algebra_proof": {
                "observation_matrix_A": [[1, 1, 0, 0], [0, 0, 1, 1]],
                "rank_A": 2,
                "unknown_branches": 4,
                "nullspace_dim": 2,
                "nullspace_basis": [[1, -1, 0, 0], [0, 0, 1, -1]],
                "implication": "Arbitrary circulating/asymmetric branch current delta (+d, -d, 0, 0) or (0, 0, +d, -d) lies in ker(A) and produces ZERO observable signature in (I_R, I_L). Moreover, BQ27427 series sense is charge-blind under existing topology, and 4-cell ADC voltages cannot invert transient branch currents without known DCIR(SOC,T,age)."
            },
            "safety_verification_rule": "2-side sums (U6/U21) CANNOT substitute for independent 4-branch SOA or TB6 evidence.",
            "planned_non_intrusive_verification_plan_only": {
                "status": "PLAN_ONLY / S0_BENCH_FIXTURE / ZERO_LIVE_ENERGIZING / ZERO_PCB_ECO",
                "method": "External S0 test fixture inserts 4 calibrated Kelvin current-sense shunts (or 4x >=20 MHz DC/AC current probes) strictly in series with individual cell tabs (RB, RR, LB, LR) synchronized on a 4-channel >=100 MS/s oscilloscope alongside V_cell_term and DET/HW_SHED_N."
            }
        }
    }


def build_eda_knowledge_review(now_utc: str) -> dict:
    # Load static metadata of the 30 external rules extracted earlier (read-only)
    scratch_meta = Path(r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\0813ba81-fc7a-4eaa-9e88-c4f8f6fe4dfa\scratch\conv04\pcbk_30_rules_meta.json")
    rules_30 = json.loads(scratch_meta.read_text(encoding="utf-8"))

    return {
        "document_id": "IC01_CONV_04_EDA_KNOWLEDGE_01_REVIEW",
        "task_id": "IC01-CONV-04 / HALO-SAFETY-ICD-01",
        "decision_ref": "DEC-183, DEC-184",
        "timestamp_utc": now_utc,
        "status": "STATIC_ISOLATED_REVIEW_COMPLETE / EXTERNAL_EXECUTION_NOT_RUN",
        "external_reference_pinned": {
            "repo": "https://github.com/pyl312/pcb-knowledge-agent",
            "commit": EXT_REPO_COMMIT,
            "tree": EXT_REPO_TREE,
            "license": "MIT (Copyright (c) 2026 PCB-K Agent contributors; Blob 9ba3382eecc4bc489b574e13daf44910194cb065)",
            "reuse_policy": "Methodology study ONLY (no external script execution, no third-party code copied verbatim; MIT attribution preserved in case of any future approved code reuse).",
            "isolation_compliance": {
                "third_party_scripts_executed": False,
                "private_halo_data_uploaded": False,
                "external_cloud_login": False,
                "extra_dependencies_installed": False,
                "new_cost_incurred_cny": 0.0,
                "new_agent_or_parallel_fact_source_created": False,
                "kicad_9_0_9_formal_main_platform_unchanged": True,
                "eda_v3_2_7_production_boundaries_unchanged": True
            }
        },
        "structured_knowledge_and_admission_review": {
            "external_rule_inventory": {
                "total_rules": len(rules_30),
                "by_scene": {
                    "power": sum(1 for r in rules_30 if r["scene"] == "power"),
                    "mcu": sum(1 for r in rules_30 if r["scene"] == "mcu"),
                    "usb": sum(1 for r in rules_30 if r["scene"] == "usb"),
                },
                "external_provenance_limitation": "External docs/limitations.md §3.4 explicitly admits all 30 rules cite generic '通用硬件设计规范（整理）' (20 AI-drafted, 10 compiled) with ZERO third-party engineer review. Therefore 0/30 external rules may bind HALO production hard gates without primary-datasheet applicability proof and independent central review.",
                "all_30_rule_ids": [r["id"] for r in rules_30]
            },
            "critical_retrieval_defect_identified_for_halo": {
                "external_code_ref": "agent/retrieval.py (Blob c9269332da83c05ce403b19152e16ba355cc30fc)",
                "mechanism": "detect_scene() picks a SINGLE winning scene (power OR mcu OR usb), and retrieve(..., k=8) filters to rule.scene == scene then truncates at Top-K.",
                "halo_safety_failure_mode": "HALO PCB1/PCB2/PCB3 are multi-domain boards combining 4-battery power, ESP32-S3 MCU strapping/RF, USB-C CC/ESD, and Pogo fast-shed. Single-scene filtering drops ALL rules from the other 2 domains, and Top-K=8 drops lower-scored safety rules (e.g., power has 14 rules -> at least 6 rules dropped even inside power!).",
                "halo_mandatory_remediation": [
                    "1. Mandatory safety rules (tier='MANDATORY_SAFETY') MUST ALWAYS load in full, completely bypassing single-scene filtering and Top-K truncation.",
                    "2. Multi-domain queries MUST union all matched domains rather than picking argmax(hits).",
                    "3. Cross-domain omission or UNKNOWN rule applicability MUST return BLOCKED_UNKNOWN / FAIL — NEVER PASS."
                ]
            },
            "minimal_halo_fact_and_gate_schema_mapping": {
                "required_fields": ["id", "fixed_source", "applicability_scope", "constraint", "counterexample", "executable_check", "evidence", "status"],
                "single_source_of_truth_binding": "Maps directly onto existing FACT_01_LEDGER.json + 38 standing gates + SAFETY_CONTRACT_DRAFT.json — ZERO parallel fact database.",
                "representative_mapped_rules": [
                    {
                        "id": "HALO-SAFE-TB6-001",
                        "tier": "MANDATORY_SAFETY",
                        "fixed_source": "DEC-175 / REQ_TRACE.json (6d7697d5) / SAFETY_CONTRACT_DRAFT.json",
                        "applicability_scope": ["power", "pogo", "battery", "charging"],
                        "constraint": "Standing gate: per-branch |I_peak| < 10.0 mA (strict '<'); non-finite/missing node/window rejected; reverse subcheck cannot overwrite standing verdict.",
                        "counterexample": "eval_tb6(1, NaN, true, true) -> false PASS (CONV03-GPT-02); Z1 PP_bounce_1p0 fwd=1742.94 mA / rev=0.47 mA.",
                        "executable_check": "safety_icd_01/candidate_validators.py::eval_tb6_candidate",
                        "evidence": "VALIDATION_RESULTS.json (CONV03-GPT-02 tests)",
                        "status": "RESEARCH_CANDIDATE_ACTIVE (standing gate unchanged)"
                    },
                    {
                        "id": "HALO-SAFE-POGO-001",
                        "tier": "MANDATORY_SAFETY",
                        "fixed_source": "DEC-182 / SYSTEM_ICD.json / formal PCB2:J_POGO_L & PCB3:J_POGO_R",
                        "applicability_scope": ["power", "pogo", "mechanical"],
                        "constraint": "Bilateral L/R Pogo mating requires signed drawing hash + 4-hop map + mirror orientation + DET break-first / GND break-last + finite positive tilt tolerance margin.",
                        "counterexample": "eval_pogo_release(5, 5, true) -> false VERIFIED (CONV03-GPT-03).",
                        "executable_check": "safety_icd_01/candidate_validators.py::eval_pogo_mating_candidate",
                        "evidence": "VALIDATION_RESULTS.json (CONV03-GPT-03 tests)",
                        "status": "RESEARCH_CANDIDATE_ACTIVE (Pogo remains UNKNOWN_WAIT_EVIDENCE)"
                    },
                    {
                        "id": "HALO-SAFE-CHG-001",
                        "tier": "MANDATORY_SAFETY",
                        "fixed_source": "TI_BQ25170_SLUSDJ8A.pdf §7.3.1.1 (sha256 90ddfdb3...)",
                        "applicability_scope": ["power", "charging"],
                        "constraint": "BQ25170 I_CHG < 50 mA requires ISET RC stability compensation; VSET 2+2 slots MUST match cell max charge voltage.",
                        "counterexample": "PACK-149 (1+3) on 2+2 board; 15.7-20.0 mA BQ25170 without ISET RC.",
                        "executable_check": "Cross-checked in VENDOR_EVIDENCE.json & SYSTEM_ICD.json (no formal ECO authorized)",
                        "evidence": "VENDOR_EVIDENCE.json VE-IC-BQ25170DSGR",
                        "status": "WAIT_EVIDENCE / OPEN_GAP"
                    },
                    {
                        "id": "EXT-REF-POWER-001 (from power-ldo-io-cap-001 / power-output-cap-esr-001)",
                        "tier": "EXTERNAL_ADVISORY_UNREVIEWED",
                        "fixed_source": "pyl312/pcb-knowledge-agent@520aa888 knowledge/power/power-ldo-io-cap-001.md (Blob cc5594a3)",
                        "applicability_scope": ["power", "ldo"],
                        "constraint": "LDO IN/OUT caps rated >=2x working V, placed close, ESR stability region checked — ADVISORY ONLY; HALO LP5907SNX-1.8 MUST use TI SNVS798 (sha256 f5deda2f...) rather than generic AMS1117 rule.",
                        "counterexample": "Blindly applying AMS1117 ESR rule or 2x voltage rule without Murata DC-bias derating.",
                        "executable_check": "NOT_BOUND_TO_HARD_GATE",
                        "evidence": "External docs/limitations.md §3.4 (unreviewed)",
                        "status": "REFERENCE_ONLY_NOT_PRODUCTION_GATE"
                    },
                    {
                        "id": "EXT-REF-USB-001 (from usb-cc-resistor-001 / usb-esd-001)",
                        "tier": "EXTERNAL_ADVISORY_UNREVIEWED",
                        "fixed_source": "pyl312/pcb-knowledge-agent@520aa888 knowledge/usb/usb-cc-resistor-001.md & usb-esd-001.md",
                        "applicability_scope": ["usb", "esd"],
                        "constraint": "USB-C CC1/CC2 & ESD placement — ADVISORY ONLY; HALO uses TUSB320LAIRWBR (TI SLLSER1) + USBLC6-2SC6 (ST DS4260 Rev 7, sha256 bc30154f...) instead of passive 5.1k-only CC.",
                        "counterexample": "External generic 5.1k CC rule conflicts with HALO active TUSB320LAI CC controller if enforced blindly!",
                        "executable_check": "NOT_BOUND_TO_HARD_GATE",
                        "evidence": "HALO COMPONENT_DATASHEET_EVIDENCE.json U35 / D1 / D2",
                        "status": "REFERENCE_ONLY_APPLICABILITY_CONFLICT_NOTED"
                    }
                ]
            }
        },
        "jlc_eda_cli_static_capability_and_five_distinctions": {
            "scope": "STATIC_ANALYSIS_ONLY (ZERO client launch, ZERO cloud project creation, ZERO autoRouting/clearRouting, ZERO production transfer).",
            "kiCad_remains_formal_main_platform": True,
            "jlc_cli_role": "ISOLATED_AUXILIARY_CANDIDATE_ONLY (NOT_RUN in CONV-04)",
            "static_api_observations_from_pinned_recipes": {
                "recipes_audited": [
                    "agent/recipes/drc.js (Blob f0c138e0)",
                    "agent/recipes/layout_route.js (Blob e7b7991d)",
                    "agent/recipes/stackup.js (Blob 5c5f2f24)",
                    "agent/recipes/verify_netlist.js (Blob 739da994)",
                    "cases/case1-ldo/invoke-runs/20261211-165815/results.json (Blob 811d5f98)",
                    "docs/limitations.md (Blob 9961ab5e)"
                ],
                "hard_blockers_for_halo_production": [
                    "ONLINE-only cloud mode (cannot switch offline, no local .eprj3 file generated -> violates HALO local immutable Git & zero-private-upload boundary!).",
                    "Headless export blocked by GUI dialog (sys_FileSystem.saveFile cannot export Gerber/BOM/CPL headlessly).",
                    "Physical stackup API (@alpha savePhysicalStackingConfiguration) returns false; getStackup() remains 2 copper layers / 62.993 mil (cannot express HALO 0.80 mm 6L/4L FR-4 stackup).",
                    "Pure ASCII short paths required (HALO workspace contains Chinese path characters 'AI-AR眼镜/产品设计/AI眼镜').",
                    "Global clearRouting() + autoRouting() is STRICTLY PROHIBITED on HALO locked copper / formal PCBs."
                ]
            },
            "mandatory_five_distinctions": [
                {
                    "id": "DIST-01",
                    "pair": "Copper layer enablement vs Physical stackup",
                    "evidence": "results.json stackup step: setTheNumberOfCopperLayers(4) -> enabledCopperLayers=[1,2,15,16] (layerStatus===1), while physical.copper=['Top Layer','Bottom Layer'] and totalThickness=62.993 mil; docs/limitations.md §4.6 confirms savePhysicalStackingConfiguration is @alpha and returns false.",
                    "halo_rule": "Enabling 4/6 signal layers NEVER certifies physical board thickness (0.80 mm), dielectric spacing, impedance, or ordinary-TH drill/aspect-ratio stackup."
                },
                {
                    "id": "DIST-02",
                    "pair": "Full-pin netlist vs Wired-pin subset",
                    "evidence": "results.json verify_netlist: componentCount=7, pinCount=30, wire_nets wired=24 (J1 pins A6/A7/B6/B7/A8/B8 left ''); docs/limitations.md §4.4 confirms wire_nets only draws 40 mil stubs using net labels.",
                    "halo_rule": "A wired-pin subset check NEVER certifies full-pin electrical connectivity, unconnected pin safety, or cross-board FPC/Pogo harness mapping."
                },
                {
                    "id": "DIST-03",
                    "pair": "DRC passed=true vs Product safety",
                    "evidence": "drc.js checks eda.pcb_Drc.check(true,false,false) (passed=true, violationCount=0 on 7-part AMS1117 board); layout_route.js §4.7 shows autoRouting even self-reports success=true while DRC has Connection Error until clearRouting()+retry.",
                    "halo_rule": "DRC 0 violations NEVER proves TB6 reverse blocking, cell SOA, G26 thermal <=41 C, Pogo make/break safety, BQ25170 <50 mA stability, or hardware privacy interlock."
                },
                {
                    "id": "DIST-04",
                    "pair": "Library ID existence vs Real stock / orderability",
                    "evidence": "docs/limitations.md §4.9: lib_Device.getByLcscIds only confirms LCSC catalog entry & footprint exist, NOT inventory, price, MOQ, or JLCPCB SMT stock.",
                    "halo_rule": "Library existence NEVER closes SCM RFQ, real cash cost (<=2000 CNY hard gate), or component lead-time / NRND risk."
                },
                {
                    "id": "DIST-05",
                    "pair": "Design-plan text A/B vs Real engineering-artifact A/B",
                    "evidence": "cases/case1-ldo/ab-report.md & ab-evidence.md explicitly warn: '评估对象是设计方案文本，尚无 PCB 产物，不能作为 G3 最终验收证据'.",
                    "halo_rule": "Text-plan checklist improvement (e.g., 6->0 violations) CANNOT be reported as verified PCB/hardware engineering improvement or production speedup."
                }
            ],
            "isolated_minimal_verification_contract_not_run": {
                "execution_status": "NOT_RUN (requires separate explicit central/owner authorization; ZERO external CLI execution in CONV-04)",
                "allowed_future_scope_if_authorized": "Synthetic non-private dummy test board ONLY (no HALO IP, no cloud upload of HALO files), read-only API capability probe verifying offline availability, stackup readback, full-pin netlist diff, and headless export exit code.",
                "explicitly_forbidden": ["Opening or uploading HALO private schematics/PCBs to external cloud", "autoLayout / autoRouting / clearRouting on HALO boards", "Replacing KiCad 9.0.9 or weakening EDA v3.2.7 ledger/fail-closed controls"]
            }
        },
        "real_rd_efficiency_measurement_contract": {
            "decision_ref": "DEC-165, DEC-183",
            "perf_00_standing_status": "CONDITIONAL / 0/7 (unchanged; 100x speedup UNPROVEN — NEVER claimed!)",
            "controlled_ab_protocol": {
                "fixed_controls": [
                    "Identical pinned input commit/Blobs & identical acceptance rubric",
                    "Fixed model identifier, temperature/decoding parameters, and tool permissions",
                    "Fixed mandatory safety rule set (bypassing Top-K) vs baseline",
                    "Evaluation strictly on real verifiable engineering artifacts (KiCad netlist/ERC/DRC, Python verifier exit codes, primary-source hashes) — NEVER text-plan self-grades"
                ],
                "mandatory_metrics": [
                    "defect_escape_rate_and_false_pass_rate (independent central audit)",
                    "wall_clock_time_seconds (measured locally per step)",
                    "token_usage_input_output (UNKNOWN if not exposed by harness)",
                    "quota_and_monetary_cost_cny (UNKNOWN if not exposed by harness)",
                    "wait_time_and_rework_cycles (measured from actual retry/rework log)",
                    "valid_evidence_increment (count of newly verified Blobs / closed root causes / reproducible tests)"
                ],
                "anti_inflation_rules": [
                    "Any unmeasured metric MUST be recorded as 'UNKNOWN' — NEVER estimated or extrapolated.",
                    "No '100x' or percentage efficiency claim permitted without >=3 replicated real-artifact trials and independent central verification."
                ]
            },
            "conv04_actual_observed_telemetry": {
                "note": "Actual obtainable local telemetry for this CONV-04 run; unavailable platform metrics honestly marked UNKNOWN.",
                "token_usage": "UNKNOWN (not exposed to local shell/Python runtime)",
                "api_quota_consumed": "UNKNOWN (not exposed to local shell/Python runtime)",
                "external_cost_cny": 0.0,
                "network_retries_observed": "Transient GitHub API EOF on 3/40 static blob reads during external repo inspection; resolved via retry with 100% git-blob SHA-1 verification.",
                "rework_cycles_on_validators": 0,
                "valid_evidence_increment": "4 core JSON convergence specs + 3 independent research candidate validators (CONV03-GPT-01/02/03) + synthetic anti-Top-K rule guard + live KiCad PCB 1x8 0.70 mm Pogo geometry proof + verified TI SLUSDJ8A §7.3.1.1 <50 mA gap."
            }
        }
    }


def build_next_actions(now_utc: str) -> dict:
    return {
        "document_id": "IC01_CONV_04_NEXT_ACTIONS",
        "task_id": "IC01-CONV-04 / HALO-SAFETY-ICD-01",
        "decision_ref": "DEC-179..184",
        "timestamp_utc": now_utc,
        "governance": "NO_WBS_PROMOTION / NO_DEFECT_AUTO_CLOSURE / OD367_PP363_SOLE_ACTIVE_CANDIDATES / S0_S5_PLAN_ONLY",
        "unified_root_cause_and_minimum_authorization_table": [
            {
                "action_id": "NA-01",
                "root_cause": "Standing TB6 absolute peak (<10 mA all directions) conflicts mathematically with continuous passive power (>=128/64 mW @ <=3.20 V) and BQ25170 charging (15.7-22.2 mA); separated draft SC-01..SC-04 delivered.",
                "linked_artifacts": ["SAFETY_CONTRACT_DRAFT.json"],
                "status": "DRAFT_WAIT_APPROVAL",
                "minimum_next_authorization": "Central independent review + Owner DEC ruling on separating TB6-REV, TB6-FWD-CONT, TB6-FWD-PULSE-SOA, and TB6-CHG (and retaining standing gate until vendor SOA arrives)."
            },
            {
                "action_id": "NA-02",
                "root_cause": "Missing signed cell datasheets (LP400718 / GRP220535 / GRP220550): SOC x T aged DCIR, sub-ms/3-10ms/50-200ms pulse SOA, reverse-current tolerance, internal PCM thresholds, and NTC availability; PACK-149 (1+3) conflicts with 2+2 board slots.",
                "linked_artifacts": ["VENDOR_EVIDENCE.json"],
                "status": "WAIT_EVIDENCE / WAIT_SEND / WAIT_APPROVAL",
                "minimum_next_authorization": "Owner/Central authorization of lawful outbound channel + verified vendor engineering contact to send minimal text-only RFQ-01/02 drafts (with delta questions), plus Owner ruling on PACK-149 slot mismatch."
            },
            {
                "action_id": "NA-03",
                "root_cause": "Bilateral Pogo physical mismatch: formal PCB2:J_POGO_L & PCB3:J_POGO_R use un-mirrored 1x8 0.70 mm flex pads (POGO_8P_QR_FLEX_IPC, pad5=DET, pad7=GND), whereas RFQ-03 specifies 2x4 1.27 mm Pogo with contact 7 recessed 0.18+/-0.05 mm and NO signed vendor drawing or intermediate flex pinout.",
                "linked_artifacts": ["SYSTEM_ICD.json", "VENDOR_EVIDENCE.json"],
                "status": "UNKNOWN_WAIT_EVIDENCE",
                "minimum_next_authorization": "Obtain signed 2x4 1.27 mm vendor drawing (pin-1, plug/target face, L/R mirror, make/break tilt tolerance) via authorized RFQ-03 AND define the 1x8-to-2x4 flex adapter ICD before any PCB ECO."
            },
            {
                "action_id": "NA-04",
                "root_cause": "BQ25170DSGR runs all 4 slots at 15.7-20.0 mA (<50 mA) without TI SLUSDJ8A §7.3.1.1 recommended ISET RC stability filter; exact R_VSET/R_ISET/NTC MPNs & BQ2970x/PCM series coordination unverified.",
                "linked_artifacts": ["VENDOR_EVIDENCE.json", "SYSTEM_ICD.json"],
                "status": "WAIT_EVIDENCE / FUTURE_ECO_CANDIDATE",
                "minimum_next_authorization": "After cell PCM/NTC specs arrive, authorize dedicated charging-slot ECO review (adding ISET RC, pinning R_VSET/R_ISET/NTC MPNs, checking BQ25170 vs BQ25170J TS requirements)."
            },
            {
                "action_id": "NA-05",
                "root_cause": "Camera data bus (D0..D7), XCLK, PWDN, exact sensor MPN, brow-FPC schematic, and independent hardware privacy power/clock interlock are missing; U1 ESP32-S3FH4R2 has only 6 unassigned non-SPI pins (<9-10 needed for 8-bit DVP).",
                "linked_artifacts": ["SYSTEM_ICD.json"],
                "status": "UNKNOWN_WAIT_EVIDENCE",
                "minimum_next_authorization": "Authorize brow-FPC & camera module interface definition + hardware-interlocked privacy indicator/power-cutoff design (zero fake GPIOs, zero covert capture) prior to any camera capture software or PCB ECO."
            },
            {
                "action_id": "NA-06",
                "root_cause": "Three research validator gaps (CONV03-GPT-01/02/03) + external PCB-K retrieval Top-K safety omission + JLCPCB CLI static limitations.",
                "linked_artifacts": ["EDA_KNOWLEDGE_REVIEW.json", "candidate_validators.py", "VALIDATION_RESULTS.json"],
                "status": "CANDIDATE_READY_FOR_CENTRAL_VERIFY",
                "minimum_next_authorization": "Central GPT independent verification of CONV03-GPT-01/02/03 candidate validators; keep JLCPCB CLI NOT_RUN and KiCad 9.0.9 as formal platform; authorize S0 non-intrusive 4-branch bench fixture ONLY after safety/vendor prerequisites clear."
            }
        ]
    }


def build_source_index(now_utc: str) -> dict:
    # Verify pinned internal Blobs live
    internal_specs = [
        ("PARENT_HEAD", PARENT_COMMIT),
        ("PARENT_TREE", f"{PARENT_COMMIT}^{{tree}}"),
        ("CENTRAL_HEAD", CENTRAL_COMMIT),
        ("CENTRAL_TREE", f"{CENTRAL_COMMIT}^{{tree}}"),
        ("SCM_05_HEAD", SCM_05_COMMIT),
        ("SCM_05_TREE", f"{SCM_05_COMMIT}^{{tree}}"),
        ("STATE.md", f"{CENTRAL_COMMIT}:STATE.md"),
        ("CONTRACT_CONV04", f"{CENTRAL_COMMIT}:research/INT-02/CR01-R5-R6-R3/IC01-CONV-04/SAFETY_ICD_01_CONTRACT_AND_PROMPT_QA.md"),
        ("CENTRAL_REVIEW_CONV03", f"{CENTRAL_COMMIT}:research/INT-02/CR01-R5-R6-R3/IC01-CONV-03/CENTRAL_REVIEW.md"),
        ("CONTRACT_CONV03", "fb00989fd5a67d1a0d77a1944e51833000e89252:research/INT-02/CR01-R5-R6-R3/IC01-CONV-03/REQ_CONV_01_CONTRACT_AND_PROMPT_QA.md"),
        ("PROMPT_QA_V1.0", "98622a5ba2def0882f2a435cea3d8b994c524ea1:research/PROMPT-QA/PROMPT_QA_V1.0.md"),
        ("RFQ_01_05_READINESS", f"{SCM_05_COMMIT}:sourcing/convergence_01/evidence_01/RFQ_01_05_READINESS.json"),
        ("EVIDENCE_01_REGISTER", f"{SCM_05_COMMIT}:sourcing/convergence_01/evidence_01/EVIDENCE_01_REGISTER.json"),
        ("R3_REQ_TRACE", f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/REQ_TRACE.json"),
        ("R3_POWER_FEASIBILITY", f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/POWER_FEASIBILITY.json"),
        ("R3_INTERFACE_CONVERGENCE", f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/INTERFACE_CONVERGENCE.json"),
        ("R3_NEXT_ACTIONS", f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/NEXT_ACTIONS.json"),
        ("R3_SOURCE_INDEX", f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/SOURCE_INDEX.json"),
        ("R3_SIGNOFF", f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/SIGNOFF.json"),
        ("R3_VALIDATION_RESULTS", f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/VALIDATION_RESULTS.json"),
        ("R3_VERIFY_PY", f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/run_all_req_conv_01_verify.py"),
        ("R3_GUARDS_PY", f"{PARENT_COMMIT}:engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/scripts/test_req_conv_01_guards.py"),
        ("TI_BQ25170_SLUSDJ8A_PDF", "001fd2a2ccd0e1c0116f87d5d6874956dc61fe17:sourcing/ic01_r1x/evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf"),
    ]
    internal_verified = []
    for label, spec in internal_specs:
        internal_verified.append({"label": label, "git_spec": spec, "verified_sha": git_rev(spec)})

    # Load verified external static index
    ext_idx_path = Path(r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\0813ba81-fc7a-4eaa-9e88-c4f8f6fe4dfa\scratch\conv04\ext_fetched_index.json")
    ext_entries = json.loads(ext_idx_path.read_text(encoding="utf-8"))
    ext_key_paths = {
        "LICENSE",
        "README.md",
        "docs/limitations.md",
        "agent/retrieval.py",
        "agent/knowledge.py",
        "agent/audit.py",
        "agent/recipes/drc.js",
        "agent/recipes/layout_route.js",
        "agent/recipes/stackup.js",
        "agent/recipes/verify_netlist.js",
        "cases/case1-ldo/bom.json",
        "cases/case1-ldo/ab-report.md",
        "cases/case1-ldo/ab-evidence.md",
        "cases/case1-ldo/invoke-runs/20261211-165815/results.json",
    }
    ext_key_verified = [e for e in ext_entries if e["path"] in ext_key_paths]
    ext_key_verified.sort(key=lambda x: x["path"])

    # Formal PCBs untouched hashes
    pcb_files = [
        "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb",
        "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb",
        "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb",
    ]
    formal_pcbs = [
        {"path": rel, "bytes": (REPO / rel).stat().st_size, "sha256": sha256_file(REPO / rel)}
        for rel in pcb_files
    ]

    # Parent req_conv_01 read-only baseline SHA-256 snapshot (for CONV03-GPT-01 immutability audit)
    req_conv_01_snapshot = []
    for p in sorted(REQ_CONV_01.rglob("*")):
        if p.is_file():
            req_conv_01_snapshot.append({
                "rel_path": p.relative_to(REQ_CONV_01).as_posix(),
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
            })

    return {
        "document_id": "IC01_CONV_04_SOURCE_INDEX",
        "task_id": "IC01-CONV-04 / HALO-SAFETY-ICD-01",
        "timestamp_utc": now_utc,
        "internal_pinned_git_objects": internal_verified,
        "external_pinned_repo": {
            "repo": "https://github.com/pyl312/pcb-knowledge-agent",
            "commit": EXT_REPO_COMMIT,
            "tree": EXT_REPO_TREE,
            "total_blobs_fetched_and_verified": len(ext_entries),
            "key_files_verified": ext_key_verified
        },
        "formal_pcbs_untouched_sha256": formal_pcbs,
        "parent_req_conv_01_readonly_snapshot": req_conv_01_snapshot,
        "vendor_datasheet_hashes_indexed": [
            {"mpn": "BQ25170DSGR", "doc": "TI SLUSDJ8A", "sha256": "90ddfdb38e001e2b528a3b7605acad04ba7bfd36bc5594d27cff002076c7b545", "verified_local": True},
            {"mpn": "BQ29700DSER / BQ29703DSER", "doc": "TI SLUSBU9", "sha256": "011527de4b541f4ce5170c7621b383cb5fcc5e2e01fee9caeaaaaa54cc495e56", "verified_local": False, "source": "FACT_01_SOURCE_INDEX"},
            {"mpn": "CSD85301Q2", "doc": "TI SLPS489", "sha256": "d4623adcf700327fae30092d2426a162d1ea57f09841e60c2ca2fdf244c5d449", "verified_local": False, "source": "FACT_01_SOURCE_INDEX"},
            {"mpn": "BQ27427YZFR", "doc": "TI SLUSEA5", "sha256": "9a33c79392690a11c591c031aecf837299fc61b5af96196665674499a58a7bcc", "verified_local": False, "source": "FACT_01_SOURCE_INDEX"},
            {"mpn": "TLV9022DSGR / TLV9032DSGR", "doc": "TI SNOSDA3H", "sha256": "0a2409559fef33672a86614153f74034743883581abda8635c04d89879e852bd", "verified_local": True, "source": "001fd2a2 evidence_pdfs"},
            {"mpn": "LP5907SNX-1.8/NOPB", "doc": "TI SNVS798 Rev Q", "sha256": "f5deda2f0cd6f251622fa0fbb57fd0ddff831b797f96b9a0a53ed35059e1c4ba", "verified_local": False, "source": "EVIDENCE_01_SOURCE_INDEX"},
            {"mpn": "LP400718 / GRP220535 / GRP220550 / Pogo 2x4 / OV5640-GC2145 / NTC", "doc": "MISSING_SIGNED_VENDOR_PDF", "sha256": "UNKNOWN", "verified_local": False}
        ]
    }


def main():
    now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    ROOT.mkdir(parents=True, exist_ok=True)
    write_json(ROOT / "SAFETY_CONTRACT_DRAFT.json", build_safety_contract(now_utc))
    write_json(ROOT / "VENDOR_EVIDENCE.json", build_vendor_evidence(now_utc))
    write_json(ROOT / "SYSTEM_ICD.json", build_system_icd(now_utc))
    write_json(ROOT / "EDA_KNOWLEDGE_REVIEW.json", build_eda_knowledge_review(now_utc))
    write_json(ROOT / "NEXT_ACTIONS.json", build_next_actions(now_utc))
    write_json(ROOT / "SOURCE_INDEX.json", build_source_index(now_utc))
    print("[BUILD_A1_A4] Generated 6 core JSON artifacts successfully.")


if __name__ == "__main__":
    main()
