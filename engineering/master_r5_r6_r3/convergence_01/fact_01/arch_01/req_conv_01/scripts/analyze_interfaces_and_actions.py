#!/usr/bin/env python3
"""
IC01-CONV-03 | REQ-CONV-01 | A2 (Four Charging Slots & Bilateral Pogo),
A3 (Complete Camera Path, Privacy Interlock & 2-Side vs 4-Branch Unidentifiability),
and A4 (Candidate Protection & Unified Root-Cause / Next-Actions Matrix).

Contract Anchor: fb00989fd5a67d1a0d77a1944e51833000e89252
  research/INT-02/CR01-R5-R6-R3/IC01-CONV-03/REQ_CONV_01_CONTRACT_AND_PROMPT_QA.md
  (Blob 6554c20cd0123d53414d99b78c24963c50b77608)

Strict Governance:
  - Pure primary-source audit & analytical calculations; ZERO schematic/PCB edits.
  - ZERO RFQ edits/sends; ZERO unauthorized capture implementation.
  - Preserves OD-367 & PP-363 as sole active research candidates, S0-S5 PLAN_ONLY.
  - Keeps strict bounded elimination (BQ25120A single-IC-4-cell & ESP32-S3-MINI-1
    flat-mount on 7.8 mm board) WITHOUT expanding elimination to bare-die / PMIC / SiP.
"""

import sys
sys.dont_write_bytecode = True

import datetime
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[5]
OUT_IFACE = ROOT / "INTERFACE_CONVERGENCE.json"
OUT_NEXT = ROOT / "NEXT_ACTIONS.json"


def git_rev_parse(spec: str) -> str:
    p = subprocess.run(["git", "-C", str(REPO), "rev-parse", spec], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"git rev-parse failed for {spec}")
    return p.stdout.decode("utf-8").strip()


def bq25170_ichg_bounds_mA(r_iset_kohm: float, res_tol: float = 0.01) -> dict:
    # TI SLUSDJ8A: K_ISET min=270, nom=300, max=330 A*ohm for 10 < ICHG < 800 mA
    # I_CHG (mA) = K_ISET (A*ohm) / R_ISET (kohm)
    nom = 300.0 / r_iset_kohm
    lo = 270.0 / (r_iset_kohm * (1.0 + res_tol))
    hi = 330.0 / (r_iset_kohm * (1.0 - res_tol))
    return {"min_mA": round(lo, 5), "nom_mA": round(nom, 5), "max_mA": round(hi, 5)}


def bq25170_vreg_bounds_V(v_nom: float, acc_frac: float = 0.008) -> dict:
    # TI SLUSDJ8A Sec 6.5: +/-0.8% regulation accuracy over -40..125 C junction
    return {"min_V": round(v_nom * (1.0 - acc_frac), 4), "nom_V": v_nom, "max_V": round(v_nom * (1.0 + acc_frac), 4)}


def build_interface_convergence() -> dict:
    hi_commit = "1b78cec742ff84356350b0ecdfce3bf2640a2064"
    hi_blob = git_rev_parse(f"{hi_commit}:contracts/HARDWARE_INTERFACE.json")
    bom_blob = git_rev_parse(f"{hi_commit}:engineering/master_r5_r6_r3/eco_staging_candidate/BOM_r6r3_master_integrated.csv")
    hi = json.loads((REPO / "contracts/HARDWARE_INTERFACE.json").read_text(encoding="utf-8-sig"))
    live = hi["live_ic_and_active_pin_tables_auto_extracted"]

    # ------------------------------------------------------------------
    # A2a: Four Charging Slots (RB / RR / LB / LR)
    # ------------------------------------------------------------------
    slot_defs = [
        ("RB", "PCB1", "U7", "U9", "BQ29700DSER", "Q1", "R_VSET_RB", 27.0, 4.20, "R_ISET_RB", 15.0, "NTC_RB", "Base_Right_Fixed"),
        ("RR", "PCB1", "U8", "U10", "BQ29703DSER", "Q2", "R_VSET_RR", 24.0, 4.35, "R_ISET_RR", 19.1, "NTC_RR", "Tail_Right_Removable_Pogo"),
        ("LB", "PCB2", "U22", "U24", "BQ29700DSER", "Q5", "R_VSET_LB", 27.0, 4.20, "R_ISET_LB", 15.0, "NTC_LB", "Base_Left_Fixed"),
        ("LR", "PCB2", "U23", "U25", "BQ29703DSER", "Q6", "R_VSET_LR", 24.0, 4.35, "R_ISET_LR", 19.1, "NTC_LR", "Tail_Left_Removable_Pogo"),
    ]
    slots = []
    for tag, brd, chg, prot, prot_mpn, pfet, rv_ref, rv_k, vpol, ri_ref, ri_k, ntc, role in slot_defs:
        chg_pins = live[brd][chg]["pins"]
        prot_pins = live[brd][prot]["pins"]
        ichg = bq25170_ichg_bounds_mA(ri_k, 0.01)
        vreg = bq25170_vreg_bounds_V(vpol, 0.008)
        slots.append({
            "slot": tag, "board": brd, "role": role,
            "charger_ic": f"{brd}:{chg} (BQ25170DSGR)",
            "charger_pins_verified": chg_pins,
            "protection_ic": f"{brd}:{prot} ({prot_mpn}) + {brd}:{pfet} (CSD85301Q2)",
            "protection_pins_verified": prot_pins,
            "ntc_net": ntc,
            "vset": {"ref": f"{brd}:{rv_ref}", "r_kohm": rv_k, "exact_res_mpn": "UNKNOWN", "policy_V": vpol, "guaranteed_full_temp_bounds_V": vreg},
            "iset": {"ref": f"{brd}:{ri_ref}", "r_kohm": ri_k, "exact_res_mpn": "UNKNOWN", "calculated_ichg_1pct_res_mA": ichg, "lt_50mA_stability_rc_present_on_pcb": False, "ti_slusdj8a_p14_warning": "Nominal ICHG < 50 mA; TI SLUSDJ8A p.14 recommends stability RC on ISET — NOT present in fixed netlist!"},
            "tb6_charging_conflict_note": f"Nominal charge current {ichg['nom_mA']:.2f} mA (> 10.0 mA) violates literal all-direction TB6 < 10 mA if TB6 covers charging.",
        })

    slot_compat_matrix = [
        {
            "pack_variant": "PACK-142 (Priority Candidate)",
            "cell_composition": {"LP400718_4p20V": 2, "GRP220535_4p35V": 2, "GRP220550_4p35V": 0},
            "slot_voltage_class_match_with_2plus2": True,
            "installation_safety_confirmed": False,
            "status": "WAIT_EVIDENCE",
            "gaps_and_risks": [
                "Slot voltage count match (2x4.20V + 2x4.35V) does NOT confirm cell identity, internal PCM thresholds, or BQ29700/29703 coordination.",
                "R_VSET/R_ISET exact MPNs & tempcos are UNKNOWN; ISET stability RC (<50 mA, SLUSDJ8A p.14) missing.",
                "NTC beta/R25 curve vs BQ25170 JEITA TS thresholds unverified; charge termination under parallel system load unverified.",
                "Swapping a 4.20 V LP400718 into a 4.35 V slot (RR/LR) would overcharge by +150 mV (up to 4.3848 V MAX -> thermal/swelling hazard!).",
            ],
        },
        {
            "pack_variant": "PACK-149 (Backup Candidate)",
            "cell_composition": {"LP400718_4p20V": 1, "GRP220535_4p35V": 2, "GRP220550_4p35V": 1},
            "slot_voltage_class_match_with_2plus2": False,
            "installation_safety_confirmed": False,
            "status": "CONFLICT_SLOT_MISMATCH_AND_WAIT_APPROVAL",
            "gaps_and_risks": [
                "PACK-149 requires 1 normal (4.20 V) + 3 HV (4.35 V) cells, conflicting with fixed board 2x4.20 V (RB/LB) + 2x4.35 V (RR/LR) VSET!",
                "Placing the 3rd HV cell (GRP220550) in a 4.20 V slot undercharges it (unquantified capacity loss); placing a 4.20 V cell in a 4.35 V slot causes hazardous overcharge.",
                "Reconfiguring any slot VSET/protection IC (BQ29700 -> BQ29703) requires formal owner approval (WAIT_APPROVAL) & full RFQ evidence (WAIT_EVIDENCE).",
            ],
        },
        {
            "pack_variant": "Cross-Slot / Mis-Installation Matrix (4.20 V cell in 4.35 V slot or vice-versa)",
            "slot_voltage_class_match_with_2plus2": False,
            "installation_safety_confirmed": False,
            "status": "HAZARD_NO_KEYING_PROOF",
            "gaps_and_risks": [
                "4.20 V cell in 4.35 V slot: OVERCHARGE HAZARD (4.35 V +/-0.8% = up to 4.3848 V; BQ29703 OVP is ~4.425 V -> does NOT catch 4.20 V cell overcharge!).",
                "4.35 V cell in 4.20 V slot: Chronic undercharge / SOC imbalance across parallel branches.",
                "Removable tail Pogo modules (RR/LR) MUST have mechanical/electrical keying so L/R or base/tail chemistry cannot be cross-mated.",
            ],
        },
    ]

    # ------------------------------------------------------------------
    # A2b: Bilateral Pogo Pinout (PCB2:J_POGO_L & PCB3:J_POGO_R)
    # ------------------------------------------------------------------
    pogo_l_pins = live["PCB2"]["J_POGO_L"]["pins"]
    pogo_r_pins = live["PCB3"]["J_POGO_R"]["pins"]
    pogo_mapping_table = []
    for pin_no in [str(i) for i in range(1, 9)]:
        pogo_mapping_table.append({
            "board_pad_number": int(pin_no),
            "PCB2_J_POGO_L_net": pogo_l_pins.get(pin_no, "UNKNOWN"),
            "PCB3_J_POGO_R_net": pogo_r_pins.get(pin_no, "UNKNOWN"),
            "connector_body_pin_number": "UNKNOWN (no signed vendor 2x4 1.27mm mechanical drawing in repo)",
            "mating_target_face_pin_number": "UNKNOWN (plug-to-target mirror orientation & L/R symmetry unverified)",
            "vendor_contact_number_rfq03": "UNKNOWN (RFQ-03 specifies contact 7 recessed 0.18+/-0.05 mm; board pad 5=DET, pad 7=GND)",
            "make_break_sequence": "UNKNOWN (recessed pin MUST be DET make-last/break-first, NEVER GND!)",
        })

    pogo_audit = {
        "source_commit": hi_commit,
        "source_blobs": {"hardware_interface": hi_blob, "rfq_01_05_readiness": "b2414d8d76b470dac3d2500fcdb912c85b7087db", "evidence_01_register": "780179fe4406f81b2ab49832366b95b8d52dac96"},
        "board_pad_to_vendor_contact_table": pogo_mapping_table,
        "det5_vs_rfq7_resolution_status": "UNKNOWN_WAIT_EVIDENCE (NOT proven error, NOT proven safe — guessing prohibited!)",
        "exact_conflict_description": (
            "On BOTH formal PCBs (PCB2:J_POGO_L and PCB3:J_POGO_R), board pad 5 = DET_{L/R}_REM and board pad 7 = GND. "
            "RFQ-03 specifies 2x4 1.27 mm pitch with contact 7 recessed by 0.18 +/- 0.05 mm (stroke 0.48 mm), while EVIDENCE_01 associates DET with recess. "
            "Under 1-to-1 identity numbering, contact 7 would recess GND (SEVERE SAFETY HAZARD: GND breaks before V5/VBAT!). "
            "Under mirrored/rotated 2x4 vendor numbering, contact 7 could align with board pad 5 on one side, BUT L and R temples are mirror-symmetric. "
            "Without signed vendor mechanical drawings defining pin-1 index, plug face vs target face, L/R mirror symmetry, tolerance stack, and make/break order, the mapping is strictly UNKNOWN."
        ),
        "verifiable_failure_conditions": [
            {"fault": "GND_breaks_before_VBAT_or_V5", "mechanism": "If recessed pin maps to pad 7 (GND), disconnecting temple floats BAT_N/GND while V5/VBAT/NTC remain contacted -> back-powering & ESD latch-up hazard."},
            {"fault": "DET_does_not_break_first", "mechanism": "If DET breaks AFTER VBAT_SW, HW_SHED_N (<6 us) fires late after tail cell already disconnects -> brownout collapse."},
            {"fault": "Contact_bounce_4_closures", "mechanism": "4-closure contact bounce produces 661-1742.94 mA microsecond forward inrush (Z1 model) -> contact pitting / cell pulse-SOA unverified (BLOCKED)."},
            {"fault": "Wet_short_adjacent_pads", "mechanism": "Adjacent pads 1(V5_POGO), 2(VBAT_SW), 6(WET_PAD), 7(GND) on 1.27 mm pitch: wet bridge requires verified WET_EN_L/R fail-safe cut-off at reset/MCU-stuck/split-flex."},
            {"fault": "Open_NTC_or_open_BAT_N", "mechanism": "Open NTC_RR/LR must disable BQ25170 charging via TS fault window; open BAT_N must isolate branch cleanly without floating gate drive."},
        ],
    }

    # ------------------------------------------------------------------
    # A3: Camera Complete Data Path, Privacy Protection & 2-Side vs 4-Branch Unidentifiability
    # ------------------------------------------------------------------
    u1_pins = live["PCB1"]["U1"]["pins"]
    u2_pins = live["PCB1"]["U2"]["pins"]
    r1_pins = live["PCB1"]["J_FPC_R1"]["pins"]
    r2_pins = live["PCB1"]["J_FPC_R2"]["pins"]
    u5_pins = live["PCB1"]["U5"]["pins"]

    u1_unassigned = sorted([int(k) for k, v in u1_pins.items() if v == ""])
    # On ESP32-S3FH4R2 (QFN-56, internal 4MB Quad-SPI Flash + 2MB Quad-SPI PSRAM):
    # QFN-56 pins 30..35 are SPICS1/SPIHD/SPIWP/SPICS0/SPICLK/SPIQ/SPID (internal Flash/PSRAM bus — NOT free user GPIOs!).
    u1_internal_spi_pins = [p for p in u1_unassigned if 30 <= p <= 35]
    u1_remaining_non_spi_pins = [p for p in u1_unassigned if p not in u1_internal_spi_pins]
    r2_unassigned = sorted([int(k) for k, v in r2_pins.items() if v == ""])
    r1_unassigned = sorted([int(k) for k, v in r1_pins.items() if v == ""])

    camera_audit = {
        "source_commit": hi_commit,
        "source_blobs": {"hardware_interface": hi_blob, "bom_r6r3": bom_blob},
        "sensor_identity": {
            "bom_line_u5_13": "OV5640-DVP-MOD (or GC2145) — 'DVP Camera Module + Privacy LED Hardware' on Brow_FPC",
            "exact_mpn_and_module_datasheet": "UNKNOWN (WAIT_EVIDENCE; no brow-FPC schematic or camera module pinout exists in repo)",
        },
        "verified_present_signals": {
            "timing_only_nets": {
                "CAM_PCLK": "PCB1:U1.19 <-> PCB1:J_FPC_R2.1",
                "CAM_VSYNC": "PCB1:U1.21 <-> PCB1:J_FPC_R2.2",
                "CAM_HREF": "PCB1:U1.22 <-> PCB1:J_FPC_R2.3",
            },
            "control_bus": {"I2C1_SDA": "PCB1:U1.23 <-> J_FPC_R1.12", "I2C1_SCL": "PCB1:U1.24 <-> J_FPC_R1.13"},
            "power_rails_to_brow": {"1V8": "PCB1:U5.1 (LP5907SNX-1.8/NOPB, EN tied permanently to 3V3 on pin 3!) -> J_FPC_R1.10", "3V3": "J_FPC_R1.11"},
            "privacy_feedback": {"PRIVACY_LED_SENSE": "J_FPC_R2.10 <-> R_PRIV_PD (100k->GND) <-> PCB1:U2.4 (TCA6408A input sense ONLY — NOT a hardware capture-disable interlock!)"},
        },
        "missing_or_unverified_signals": {
            "CAM_D0_to_D7_data_bus": "NOT_FOUND_IN_PCB1_SCHEMATIC_OR_NETLIST (UNKNOWN whether bridged/multiplexed on off-board brow FPC)",
            "CAM_XCLK_master_clock": "NOT_FOUND_IN_PCB1_SCHEMATIC_OR_NETLIST (UNKNOWN whether external crystal on camera module or missing MCU pin)",
            "CAM_PWDN_and_CAM_RESET": "NOT_FOUND_IN_PCB1_SCHEMATIC_OR_NETLIST (UNKNOWN)",
            "hardware_privacy_power_cutoff_switch": "NOT_FOUND_IN_PCB1_SCHEMATIC_OR_NETLIST (U5.3 EN is tied directly to 3V3; PRIVACY_LED_SENSE is read-only telemetry on U2.4, NOT a hardware power/clock gate!)",
        },
        "esp32_s3fh4r2_pin_budget_arithmetic": {
            "u1_total_unassigned_pads": u1_unassigned,
            "u1_consumed_by_internal_qspi_flash_psram_pins_30_35": u1_internal_spi_pins,
            "u1_max_remaining_non_spi_unassigned_pins": u1_remaining_non_spi_pins,
            "u1_remaining_non_spi_count": len(u1_remaining_non_spi_pins),
            "strapping_pins_among_remaining": [51, 52],
            "standard_8bit_parallel_dvp_additional_pins_needed": "9-10 pins (D0..D7 + XCLK [+ PWDN/RESET])",
            "j_fpc_r2_unassigned_pins": r2_unassigned,
            "j_fpc_r1_unassigned_pins": r1_unassigned,
            "honest_verdict": (
                "UNKNOWN_WAIT_EVIDENCE (DO NOT invent fake GPIOs; DO NOT claim capture works OR is impossible!). "
                "PCB1:U1 currently has ONLY 6 unassigned non-SPI pins (including strapping pins 51/52), which is strictly fewer than 9-10 pins needed for direct 8-bit parallel DVP (D0..D7 + XCLK) without either GPIO reassignment/expansion OR an off-board serial/SPI camera bridge on the undocumented brow FPC."
            ),
        },
        "legal_informed_privacy_architecture_and_verification_spec": {
            "design_principles": [
                "Maintain frozen sleek appearance: flush/low-profile hidden camera with recognizable lens and visible capture status indicator; NO brow-center LED.",
                "Independent hardware interlock REQUIRED: Camera AVDD/DVDD/DOVDD power (and XCLK/data enable) MUST be physically gated in series with the visible capture status indicator circuit so that open-circuit/shorted/unlit privacy indicator OR revoked user consent physically prevents sensor power/clocking regardless of MCU firmware state.",
                "Fail-safe default OFF on MCU reset, firmware crash, FPC disconnect, or low-battery HW_SHED_N.",
                "Zero unauthorized/covert capture code or hardware bypass paths permitted.",
            ],
            "future_controlled_local_verification_protocol": [
                "Synthetic/local bench only (no personal/external data capture or upload).",
                "Test P-01: Power-on & MCU-held-in-reset -> verify camera supply < 0.05 V and indicator OFF.",
                "Test P-02: Open-circuit privacy LED fault injection -> verify hardware interlock forces camera supply OFF and U2.4 PRIVACY_LED_SENSE reads LOW.",
                "Test P-03: Authorized capture enable -> verify indicator illuminates BEFORE sensor power/XCLK rises, and user revocation cuts power within bounded deterministic hardware delay.",
            ],
        },
        "four_branch_vs_two_side_observability_proof": {
            "observed_quantities": ["I_R = I_RB + I_RR (via PCB1:U6 BQ27427)", "I_L = I_LB + I_LR (via PCB2:U21 BQ27427)"],
            "observation_matrix_A": [[1, 1, 0, 0], [0, 0, 1, 1]],
            "matrix_rank": 2,
            "unknown_branch_currents": 4,
            "nullspace_dimension": 2,
            "nullspace_basis": [[1, -1, 0, 0], [0, 0, 1, -1]],
            "proof_conclusion": (
                "Because rank(A)=2 < 4, ANY circulating/asymmetric current delta (+d, -d, 0, 0) or (0, 0, +d, -d) produces ZERO change in (I_R, I_L). "
                "Likewise, 4-cell ADC voltages cannot uniquely invert transient branch currents when cell DCIR(SOC, T, age) is unknown. "
                "Therefore 2-side gauge sums CANNOT certify per-branch SOA or TB6 compliance!"
            ),
        },
    }

    iface_out = {
        "document_id": "IC01_CONV_03_REQ_CONV_01_INTERFACE_CONVERGENCE",
        "task_id": "IC01-CONV-03 / REQ-CONV-01",
        "decision_ref": "DEC-176, DEC-178",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "governance": "PAPER_AND_ANALYTICAL_AUDIT_ONLY / ZERO_SCHEMATIC_OR_PCB_CHANGES / ZERO_RFQ_SENT / ZERO_LIVE_ENERGIZING",
        "a2a_four_charging_slots": {
            "slots": slots,
            "pack_compatibility_and_mismatch_matrix": slot_compat_matrix,
            "charging_evidence_gaps_and_approval_proposal": {
                "status": "WAIT_EVIDENCE_AND_WAIT_APPROVAL",
                "evidence_needed": ["Exact MPN/tempco for R_VSET/R_ISET", "BQ25170 <50 mA ISET RC stability check", "NTC R25/beta vs JEITA window", "PACK-142/149 cell PCM thresholds vs BQ29700/29703 coordination"],
                "approval_needed": "Owner ruling on whether PACK-149 (1+3) requires a formal VSET/protection slot change or remains strictly incompatible with fixed 2+2 boards; owner ruling on TB6 vs 15.7-22.2 mA charging currents.",
            },
        },
        "a2b_bilateral_pogo_interface": pogo_audit,
        "a3_camera_path_privacy_and_observability": camera_audit,
    }
    OUT_IFACE.write_text(json.dumps(iface_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # ------------------------------------------------------------------
    # A4: Candidate Protection & Unified Root-Cause / Next-Minimum-Action Matrix
    # ------------------------------------------------------------------
    next_actions = {
        "document_id": "IC01_CONV_03_REQ_CONV_01_NEXT_ACTIONS",
        "task_id": "IC01-CONV-03 / REQ-CONV-01",
        "decision_ref": "DEC-177, DEC-178",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "governance": "NO_NEW_ACTIVE_CANDIDATES / NO_WBS_PROMOTION / NO_DEFECT_AUTO_CLOSURE / REUSE_CLOSED_82_VALIDATOR_TESTS",
        "candidate_and_opportunity_protection": {
            "sole_active_research_candidates": ["K2-OD-UNIFIED-367 (Priority)", "K2-PP-UNIFIED-363 (Secondary)"],
            "mvp_validation_plan_status": "S0..S5 strictly PLAN_ONLY (S0 mandatory prerequisite before any live energizing)",
            "strictly_bounded_eliminations_DO_NOT_EXPAND": [
                {"item": "BQ25120AYFPR single-IC direct 4-cell management / standalone MCU buck", "reason": "1 charger channel vs 4 independent cells needed; 300 mA buck < 500 mA ESP32-S3 single-supply recommendation (-200 mA shortfall); 0.40 mm DSBGA unverified for ordinary-TH (DEC-177)."},
                {"item": "ESP32-S3-MINI-1-N4R2 flat-mount on existing 7.8 mm PCB1", "reason": "Min projected width 15.2 mm exceeds 7.8 mm board width by +7.4 mm at any flat rotation (DEC-177)."},
            ],
            "protected_research_opportunities_NOT_ELIMINATED": [
                "ESP32-S3 bare-die / QFN-56 (U1) and future SiP / compact packaging studies (subject to vendor mechanical/RF/TH evidence).",
                "Mature local PMIC / dual-channel same-side ideal-diode / current-sense integration (WAIT_EVIDENCE: must prove per-branch isolation, reverse blocking & worst-case error).",
                "Peak-admission / functional power-staging concepts (WAIT_EVIDENCE: requires real A0 workload & cell SOA curves).",
                "Minimal-architecture concepts (dual-base / board consolidation) strictly WAIT_APPROVAL (no constraint changes authorized).",
            ],
            "reused_validator_baseline": "DEC-174 closed CONV01-GPT-FACT-01 P1 via 82/82 tests (78 self + 4 central) on validate_fact_ledger_candidate.py (Blob ad113823); NOT re-run in REQ-CONV-01.",
        },
        "unified_root_cause_and_next_minimum_action_table": [
            {
                "id": "ACT-01",
                "root_cause": "TB6 wording drift ('快速反向峰值绝对值<10mA' -> '每支路绝对峰值严格<10mA') conflicts mathematically with continuous passive battery power >=128/64 mW (at <=3.2V) and 15.7-22.2 mA charging",
                "classification": "CONFLICT / WAIT_APPROVAL",
                "owner": "Owner + Central Review",
                "minimum_next_authorization": "Owner DEC ruling splitting TB6 into (a) Reverse Blocking Gate (node, direction, window, BW, limit) and (b) Separate Forward Steady/Pulse SOA Gate anchored to vendor curves; keep standing gate unchanged until signed.",
                "verification_gate": "Zero contradiction between power delivery, charging, reverse blocking, and cell SOA.",
            },
            {
                "id": "ACT-02",
                "root_cause": "Missing PACK-142 (LP400718/GRP220535) & PACK-149 (GRP220550) manufacturer pulse-SOA curves (sub-ms bounce 661-1743 mA, 3-10 ms, 50-200 ms), reverse-current tolerance, cold/aged DCIR, and internal PCM thresholds",
                "classification": "WAIT_EVIDENCE",
                "owner": "05 SCM (RFQ-01 / RFQ-02 — currently WAIT_SEND) + Cell Vendors",
                "minimum_next_authorization": "Central/Owner authorization to dispatch strictly minimum text-only RFQ-01 & RFQ-02 (plus any approved pulse-SOA addendum) when legal outbound channel is approved.",
                "verification_gate": "Signed vendor datasheets covering SOC 100/50/20/5% x Temp 0/25/45/60 C DCIR & pulse SOA.",
            },
            {
                "id": "ACT-03",
                "root_cause": "PACK-149 (1x4.20V + 3x4.35V) conflicts with fixed 2+2 board charging slots (RB/LB 4.20V, RR/LR 4.35V); R_VSET/R_ISET exact MPNs & <50 mA BQ25170 ISET RC stability unverified",
                "classification": "CONFLICT / WAIT_APPROVAL / WAIT_EVIDENCE",
                "owner": "Owner + 00 MASTER",
                "minimum_next_authorization": "Confirm PACK-142 (2+2) as sole slot-compatible pack for fixed 2+2 boards (or approve formal slot ECO before any PACK-149 build); verify BQ25170 <50 mA ISET RC & NTC curve in next authorized design pass.",
                "verification_gate": "Zero overcharge hazard across all 4 slots + signed BQ25170/BQ2970x/PCM coordination check.",
            },
            {
                "id": "ACT-04",
                "root_cause": "Bilateral Pogo pad 5=DET / pad 7=GND vs RFQ-03 contact 7 recessed 0.18 mm has no signed vendor mechanical drawing or L/R mating/mirror map",
                "classification": "UNKNOWN / WAIT_EVIDENCE",
                "owner": "05 SCM (RFQ-03 WAIT_SEND) + 00 MASTER + 04 ME",
                "minimum_next_authorization": "Obtain signed 2x4 1.27 mm vendor drawing (pin-1 index, plug vs target face, L/R mirror symmetry, make/break order, tolerances) BEFORE any RFQ freeze or PCB change.",
                "verification_gate": "Proven DET break-first / GND break-last on BOTH L and R temples under worst-case mechanical tilt.",
            },
            {
                "id": "ACT-05",
                "root_cause": "Camera data bus (D0..D7), XCLK, PWDN, exact sensor MPN, and independent hardware privacy power/clock interlock are missing from PCB1 netlist; U1 has only 6 unassigned non-SPI pins",
                "classification": "UNKNOWN / WAIT_EVIDENCE",
                "owner": "00 MASTER + Brow-FPC / Camera Module Definition",
                "minimum_next_authorization": "Authoritative brow-FPC schematic & camera module pinout + hardware privacy interlock circuit (power/XCLK gated by visible capture indicator, fail-safe OFF) before any camera capture work.",
                "verification_gate": "Complete pin-to-pin signal map (no fake GPIOs) + P-01..P-03 synthetic bench privacy tests.",
            },
            {
                "id": "ACT-06",
                "root_cause": "Remaining component vendor MAX gaps: TLV9022/9032 low-overdrive (10-20 mV) MAX TPD, Murata GRM155R61A106ME44D C(V,T,age) @ 4.2-4.35 V 60 C, MMDT3906V-7 NRND status, 5 open FACT conflicts (U38/U39/U40_G12/R_SHED_V1/V2), and ordinary-TH DFM (PCB1 WSON-8)",
                "classification": "WAIT_EVIDENCE / KNOWN_OPEN",
                "owner": "00 MASTER + 04 ME + 05 SCM (on future pinned dispatch)",
                "minimum_next_authorization": "Targeted vendor documentation & S0 bench-only fixture plan (strictly PLAN_ONLY until authorized).",
                "verification_gate": "Closed FACT identity conflicts + signed vendor curves + ordinary-TH fab capability confirmation.",
            },
        ],
    }
    OUT_NEXT.write_text(json.dumps(next_actions, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"[A2/A3/A4 DONE] Slots={len(slots)} | Pogo pads={len(pogo_mapping_table)} | U1 non-SPI free pins={len(u1_remaining_non_spi_pins)} | Next actions={len(next_actions['unified_root_cause_and_next_minimum_action_table'])}")


if __name__ == "__main__":
    build_interface_convergence()
