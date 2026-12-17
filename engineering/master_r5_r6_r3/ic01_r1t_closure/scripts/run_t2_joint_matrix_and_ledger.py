#!/usr/bin/env python3
"""
IC01-R1-T-00 | T2: Joint Candidate Matrix, Per-Refdes Physical vs Behavioral
Ledger, 60+ Footprint Claim Independent Audit, 215 mW Wording Correction,
and Pinned-05-SCM Multi-Domain Reconciliation.

Consumes ONLY:
  - T0_GEOMETRY_REGRESSION.json & geometry_proof/T0_FREECAD_1_1_3_CLEARANCE_AUDIT.json
  - T1_INTEGRATED_POWER_NECESSARY_GATES.json
  - Pinned 00 MASTER R1-S (9a842f7a): S1 & S2 JSONs
  - Pinned 05 SCM R1-S (9be92e9e): S1, S2, SIGNOFF JSONs (via git show, ZERO dynamic R1-T 05_SCM!)
  - Pinned 04 ME R1-Q (b54a45ed): ME_R1Q_QM1_QM2_QM3_VERIFICATION.json (via git show)

Governance:
  - NOT FROZEN / NOT FOR FAB
  - Does NOT authorize 4-layer PCB routing, formal ECO, board expansion, APG cutout, or PR merge.
  - Does NOT claim global infeasibility of ¥1,500 target (scoped strictly to current evaluated scenarios).
"""

import sys
sys.dont_write_bytecode = True

import datetime
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parents[2]
T0_JSON = ROOT / "T0_GEOMETRY_REGRESSION.json"
T0_FC_JSON = ROOT / "geometry_proof" / "T0_FREECAD_1_1_3_CLEARANCE_AUDIT.json"
T1_JSON = ROOT / "T1_INTEGRATED_POWER_NECESSARY_GATES.json"
S1_R1S_JSON = REPO_ROOT / "engineering" / "master_r5_r6_r3" / "ic01_r1s_closure" / "S1_COMPLETE_SPICE_PHYSICAL_LEDGER_AND_SCM_CONFLICTS.json"
S2_R1S_JSON = REPO_ROOT / "engineering" / "master_r5_r6_r3" / "ic01_r1s_closure" / "S2_AFFECTED_REGRESSIONS_AND_DEC77_MATRIX.json"
OUT_JSON = ROOT / "T2_CANDIDATE_JOINT_MATRIX.json"

PINNED_SCM_COMMIT = "9be92e9e6da035831b23cbe5ead2eef338909bcc"
PINNED_ME_COMMIT = "b54a45ed21193ff29a3e6ce09d01eac3d0c71288"


def git_show_json(commit: str, rel_path: str):
    p = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"{commit}:{rel_path}"],
        capture_output=True,
    )
    assert p.returncode == 0, f"git show failed for {commit}:{rel_path}"
    return json.loads(p.stdout.decode("utf-8"))


def main():
    print("[T2] Building reconciled joint candidate matrix from pinned inputs + T0/T1 native outputs...")
    t0 = json.loads(T0_JSON.read_text(encoding="utf-8"))
    t0_fc = json.loads(T0_FC_JSON.read_text(encoding="utf-8"))
    t1 = json.loads(T1_JSON.read_text(encoding="utf-8"))
    s1_r1s = json.loads(S1_R1S_JSON.read_text(encoding="utf-8"))
    s2_r1s = json.loads(S2_R1S_JSON.read_text(encoding="utf-8"))

    scm_s1 = git_show_json(PINNED_SCM_COMMIT, "sourcing/ic01_r1s/SCM_R1S_S1_SYSTEM_CANDIDATES_AND_IMPACT_MATRIX.json")
    scm_s2 = git_show_json(PINNED_SCM_COMMIT, "sourcing/ic01_r1s/SCM_R1S_S2_COMPATIBILITY_AND_SCENARIOS.json")
    me_r1q = git_show_json(PINNED_ME_COMMIT, "engineering/me/ic01_r1q/ME_R1Q_QM1_QM2_QM3_VERIFICATION.json")

    # 1. Per-refdes physical vs behavioral-model separation & +25/21/27/23 + U41 decoupling audit
    physical_items = [x for x in s1_r1s["spice_to_physical_and_behavioral_audit"] if x["classification"] == "PHYSICAL_DISCRETE_OR_IC"]
    behavioral_items = [x for x in s1_r1s["spice_to_physical_and_behavioral_audit"] if x["classification"] != "PHYSICAL_DISCRETE_OR_IC"]
    # Add T1 behavioral-model disclosures
    behavioral_items_r1t = behavioral_items + [
        {
            "subckt": "LM66200_BEHAV_SLVSG04 (T1 isolated eval)",
            "spice_elem": "B_pri_raw, R_pri_d/C_pri_d, B_sel1/2, B_rcb1/2_r, R_rcb/C_rcb, B_blk1/2, B_ch1/2, B_iq1/2",
            "qty_4br": 2,
            "classification": "BEHAVIORAL_DATASHEET_MODEL_NO_VENDOR_SPICE",
            "reason": "TI supplies no unencrypted ngspice model and no MAX t_RCB guarantee; parameterized verbatim from SLVSG04 pp.5-10.",
            "fp_delta_vs_r1l": 0,
        },
        {
            "subckt": "IDEAL_DIODE_PEER_BEHAV (T1 isolated eval)",
            "spice_elem": "B_rcb_r, R_rcb_d/C_rcb_d, B_blk, B_ch, B_iq",
            "qty_4br": 4,
            "classification": "BEHAVIORAL_DATASHEET_MODEL_NO_VENDOR_SPICE",
            "reason": "Parameterized verbatim from TI/ADI primary PDFs (LM66100, LM73100, TPS25210, LTC4415, LTC4413, MAX40200).",
            "fp_delta_vs_r1l": 0,
        },
        {
            "subckt": "T1_FINITE_COUPLED_BUS (T1 isolated eval)",
            "spice_elem": "R_fpc_vsys (0.18 ohm), L_fpc_vsys (15 nH), R_pogo (0.05 ohm), L_pogo (3 nH), R_esr (0.02 ohm), S_pogo_l",
            "qty_4br": 1,
            "classification": "PHYSICAL_INTERCONNECT_PARASITICS_NOT_NEW_FOOTPRINTS",
            "reason": "Represents existing Brow FPC, magnetic Pogo contact, and bus capacitor ESR; zero new PCB footprints.",
            "fp_delta_vs_r1l": 0,
        },
    ]

    # Exact verification of +25/+21/+27/+23 delta arithmetic vs R1-L (351)
    # R1-S Opt1_RA: +2 U_SRV +2 C_SRV +16 R_SP/SM +4 R_COMP +4 C_COMP -12 NPN_clamp -2 U_CMP -3 U40_pass +1 U41 +5 U41/F1_pass +1 Q_U41 +2 D_VDD_OR +1 C_SUP_OR +4 RouteA = +25!
    calc_opt1_ra = 2 + 2 + 16 + 4 + 4 - 12 - 2 - 3 + 1 + 5 + 1 + 2 + 1 + 4
    calc_opt1_rb = calc_opt1_ra - 4
    calc_opt2_ra = calc_opt1_ra + 2
    calc_opt2_rb = calc_opt1_rb + 2
    assert (calc_opt1_ra, calc_opt1_rb, calc_opt2_ra, calc_opt2_rb) == (25, 21, 27, 23)

    # 2. Independent audit of 05_SCM's "60+ footprint reduction" claim (SYS-IC-02: 2x LM66200DRLR)
    # Discrete 4-branch ideal-diode footprints REMOVED if replaced by 2-IC dual ideal diode:
    removed_formal_existing = {
        "D_SUP_{RB,RR,LB,LR} (BAT54CT-7-F SOT-523)": 4,
        "C_CMP_{RB,RR,LB,LR} (100nF 0201)": 4,
        "R_GREV/R_GSREV/R_PU/R_BP/C_BP/R_CP/R_EBP/R_PCOL/R_HYS_{RB,RR,LB,LR} (9x4 0201)": 36,
        "R_INPT/INPB/INMT/INMB & C_INPT/INPB/INMT/INMB_{RB,RR,LB,LR} (8x4: 16x 0402 + 16x 0201)": 32,
        "D_PD_{RB,RR,LB,LR} (BAS16LP-7 / SOD-923)": 4,
        "Q_OFF_{RB,RR,LB,LR} (MMDT3904/3906 SOT-363)": 4,
        "Q_REV_{RB,RR,LB,LR} (NTS4101PT1G SC70-3)": 4,
        "U_CMP_R/L in Opt1 (2x WSON-8) [or 4x U15/18/31/34 SC70-5 in Formal/Opt2]": 2,
    }
    removed_r1s_added = {
        "U_SRV_R/L (TLV9002SIRUGR 10-X2QFN)": 2,
        "C_SRV_R/L (100nF 0201)": 2,
        "R_SPT/SPB/SMT/SMB_{RB,RR,LB,LR} (16x RT0402 0402)": 16,
        "R_COMP_{RB,RR,LB,LR} (4.7k 0201)": 4,
        "C_COMP_{RB,RR,LB,LR} (220pF C0G 0201)": 4,
    }
    tot_rem_opt1 = sum(removed_formal_existing.values()) + sum(removed_r1s_added.values())  # 90 + 28 = 118
    tot_rem_formal_ideal_diode_block = (sum(removed_formal_existing.values()) + 2) + 12  # +2 (4x SC70-5 vs 2x WSON) + 12 NPN clamp = 104
    added_lm66200 = {
        "U_OR_R, U_OR_L (2x TI LM66200DRLR SOT-5X3-8 DRL0008A 2.20x1.70x0.60mm MAX)": 2,
        "C_OR_IN_{RB,RR,LB,LR} (4x 1uF 0201/0402 mandatory per TI SLVSG04 Sec 9 p.13)": 4,
        "R_ST_R/L (optional ST open-drain pull-ups; 0 if floating, +2 if monitored)": 0,
    }
    tot_add_lm = sum(added_lm66200.values())  # 6
    net_delta_vs_r1s_opt1 = tot_add_lm - tot_rem_opt1  # -112
    net_delta_vs_formal_338_block_only = tot_add_lm - tot_rem_formal_ideal_diode_block  # -98
    assert tot_rem_opt1 == 118 and tot_rem_formal_ideal_diode_block == 104 and net_delta_vs_r1s_opt1 == -112

    # 3. 215 mW measurement-window wording correction (R1R-GPT-HW-04 / R1-S SIGNOFF shorthand fix)
    m215 = s2_r1s["r1r_gpt_hw_04_215mW_margin_reconciliation"]["exact_native_measurements"]

    # 4. Pull exact T1 peaks for summary
    gb = t1["native_ngspice42_verification"]["group_b_lm66200_asymmetric_finite_bus_tb6"]
    gc = t1["native_ngspice42_verification"]["group_c_peer_integrated_ics_asymmetric_finite_bus_tb6"]
    gd = t1["native_ngspice42_verification"]["group_d_discrete_p02c2_asymmetric_finite_bus_affected_regression"]
    ga = t1["native_ngspice42_verification"]["group_a_lm66200_parallel_sharing_topology"]

    # Pinned 05_SCM scenarios (9be92e9e ONLY — ZERO dynamic R1-T 05_SCM consumption!)
    sc_t0 = scm_s2["scenarios"]["TIER_0_FIXED_R1Q_EXECUTABLE_BASELINE"]
    sc_t1 = scm_s2["scenarios"]["TIER_1_NEAR_TERM_6L_DISCRETE_LOCALIZED"]
    sc_t2a = scm_s2["scenarios"]["TIER_2_FULL_SYSTEM_CODESIGN_FULL_150_RESERVE"]
    sc_t2b = scm_s2["scenarios"]["TIER_2_FULL_SYSTEM_CODESIGN_POST_RFQ_60_RESERVE"]

    # Pull pinned ME R1-Q mass baseline (single 8% margin)
    mass_r1q = me_r1q.get("qm3_mass_and_thermal_reconciliation", me_r1q.get("mass_ledger", {}))

    report = {
        "document_id": "ZYD-HALO-IC01-R1-T-00-T2-CANDIDATE-JOINT-MATRIX",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "governance": {
            "status": "NOT FROZEN / NOT FOR FAB — ISOLATED MULTI-DOMAIN RECONCILIATION ONLY",
            "formal_pcb_1db37ef3_unmodified": True,
            "formal_routing_authorized": False,
            "formal_eco_authorized": False,
            "board_expansion_authorized": False,
            "apg_cutout_authorized": False,
            "final_architecture_selected": False,
            "pinned_05_scm_commit": PINNED_SCM_COMMIT,
            "dynamic_r1t_05_scm_consumed": False,
            "pinned_04_me_commit": PINNED_ME_COMMIT,
            "cost_gate_v2_hard_cny": 2000.0,
            "cost_gate_v2_opt_target_cny": 1500.0,
            "cost_target_1500_epistemic_scope": "UNREACHED_IN_CURRENT_PINNED_STUDY_SCENARIOS_ONLY (does NOT claim mathematical global impossibility across future unstudied architectures).",
            "mass_gate_hard_g": 50.0,
            "mass_opt_target_g": 40.0,
            "single_8pct_mass_margin_enforced": True,
            "d08_b_190_170mW_gpio35_35ms_status": "UNFROZEN_CANDIDATE_ONLY",
            "historical_m09_fail_and_t02_open_retained": True,
        },
        "physical_refdes_vs_behavioral_model_ledger": {
            "formal_pcb_anchor_1db37ef3": {"PCB1": 183, "PCB2": 139, "PCB3": 16, "total": 338, "status": "UNMODIFIED_READ_ONLY"},
            "r1l_isolated_baseline": {"PCB1": 196, "PCB2": 139, "PCB3": 16, "total": 351},
            "reconciled_4group_physical_deltas_vs_r1l": {
                "Opt1_RouteA_100mW": {"delta": calc_opt1_ra, "pcb_split": "+18 PCB1 / +7 PCB2", "isolated_total": 376, "with_conditional_C_U41_VDD": 377},
                "Opt1_RouteB_80mW": {"delta": calc_opt1_rb, "pcb_split": "+14 PCB1 / +7 PCB2", "isolated_total": 372, "with_conditional_C_U41_VDD": 373},
                "Opt2_RouteA_100mW": {"delta": calc_opt2_ra, "pcb_split": "+19 PCB1 / +8 PCB2", "isolated_total": 378, "with_conditional_C_U41_VDD": 379},
                "Opt2_RouteB_80mW": {"delta": calc_opt2_rb, "pcb_split": "+15 PCB1 / +8 PCB2", "isolated_total": 374, "with_conditional_C_U41_VDD": 375},
            },
            "u41_conditional_decoupling_and_0402_open_items": {
                "C_U41_VDD_condition": "OPEN_CONDITIONAL (+1 x 0201 Murata GRM033R61A104KE15D 100nF on PCB1 if U41 OPA2333PIDSGR VDD pin > 2.0 mm from C_U19_VDD; cost ¥0 inside existing MOQ; raises isolated counts by +1 to 377/373/379/375).",
                "RT0402_thin_film_area_delta": "OPEN_PENDING_04_ME (24x 0402 RT0402 thin-film resistors vs 0201 assumed in ME_R1Q adds ~0.80 mm2 courtyard each = ~19.2 mm2 across PCB1+PCB2; 0/6 audited 0201 thin-film catalogs stock 178k/200k; thick-film RE0201 NOT auto-substituted).",
                "s1_five_reconciled_passives_retained": "4x C_COMP_{RB,RR,LB,LR} (220pF C0G 0201) + 1x C_SUP_OR (100nF 0201) remain explicitly counted in +25/+21/+27/+23.",
            },
            "physical_discrete_and_ic_entries_count": len(physical_items),
            "behavioral_and_parasitic_model_entries_count": len(behavioral_items_r1t),
            "physical_discrete_and_ic_entries": physical_items,
            "behavioral_and_parasitic_model_entries": behavioral_items_r1t,
        },
        "independent_audit_of_scm_60plus_footprint_claim": {
            "scm_claim_source": f"{PINNED_SCM_COMMIT}:sourcing/ic01_r1s/SCM_R1S_S1_SYSTEM_CANDIDATES_AND_IMPACT_MATRIX.json (SYS-IC-02-INTEGRATED-LM66200-IDEAL-DIODE)",
            "claimed_reduction": "Eliminates >60 footprints across PCB1+PCB2 and enables 4-layer 0.8mm 3-in-1 panel (SYS-PCB-02).",
            "exact_refdes_accounting": {
                "removed_existing_formal_ideal_diode_fps_in_opt1_base": removed_formal_existing,
                "removed_r1s_added_ideal_diode_fps": removed_r1s_added,
                "total_discrete_ideal_diode_fps_removed_vs_r1s_opt1": tot_rem_opt1,
                "total_discrete_ideal_diode_fps_removed_vs_formal_338_block": tot_rem_formal_ideal_diode_block,
                "added_fps_for_2x_lm66200_per_slvsg04_p13": added_lm66200,
                "net_footprint_delta_vs_r1s_opt1_376": net_delta_vs_r1s_opt1,
                "net_footprint_delta_vs_r1s_opt1_with_optional_R_ST": net_delta_vs_r1s_opt1 + 2,
                "net_footprint_delta_vs_formal_338_ideal_diode_block_only": net_delta_vs_formal_338_block_only,
                "retained_blocks_NOT_removed_by_ideal_diode_ic": [
                    "4x upstream active hardware current limiters (37.88/58.14 mA: SGM8199A2 + TLV9041 + DMG2301L + passives)",
                    "4x independent chargers (BQ25170DSGR) & 4x primary protectors (BQ2970x + CSD85301Q2)",
                    "Hardware fast-shed & supervisor chain (U19 TLV9022 + U39 TPS3808G25 + U40 TPS3808G12 + U41 OPA2333 + Q_U41 + 2x RB521 D_VDD_OR + C_SUP_OR + passives)",
                    "Route A 1V8 synchronous buck (TPS62A01 + L_1V8 + R_1V8_FB1/2 + C_1V8_FF)",
                ],
            },
            "verdict": {
                "arithmetic_footprint_count_claim": "CONFIRMED_ARITHMETICALLY (-112 net FPs vs R1-S Opt1 376, or -98 net FPs vs formal 338 ideal-diode block -> strictly exceeds >60 claim if a functionally equivalent 2-IC dual ideal diode existed!)",
                "electrical_validity_for_2x_lm66200drlr": "INVALIDATED_FAIL (2x LM66200DRLR is NOT functionally equivalent: fails 4-cell/2-cell parallel sharing AND fails TB6 < 10 mA by >100x with permanent DC reverse latch!).",
                "cost_and_4layer_unlock_consequence": "BLOCKED / INVALIDATED — Neither SYS-IC-02 (-¥170.87) nor coupled SYS-PCB-02 4L panel (-¥430.00) can be credited until an integrated IC passes ALL T1 necessary gates (parallel 4-cell sharing + TB6 < 10 mA + MAX guarantees + Z-height/CMER fit).",
            },
        },
        "r1r_gpt_hw_04_215mW_wording_correction": {
            "defect_reference": "R1R-GPT-HW-04 (CENTRAL_REVIEW_R1S.md line 14: correct R1-S SIGNOFF shorthand 't=50ms' / 't=540ms')",
            "available_dual_small_cell_limit_RB_LB_mA": 76.2,
            "corrected_authoritative_window_table": [
                {"window_definition": "Post-34ms transient peak (t >= 34.0 ms)", "measured_itot_mA": m215["itot_peak_post34ms_mA"], "headroom_mA": round(76.2 - m215["itot_peak_post34ms_mA"], 4), "headroom_pct": round((76.2 - m215["itot_peak_post34ms_mA"]) / 76.2 * 100.0, 2), "replaces_shorthand": "Post-shed clamp onset"},
                {"window_definition": "Interval average AVG(40.0..50.0 ms) [early post-dip bus recharge; matches QA q_itot_50]", "measured_itot_mA": m215["t_40_50ms_early_recovery_window"]["itot_avg_mA"], "headroom_mA": m215["t_40_50ms_early_recovery_window"]["headroom_mA"], "headroom_pct": m215["t_40_50ms_early_recovery_window"]["headroom_pct"], "replaces_shorthand": "CORRECTS R1-S SIGNOFF shorthand 't=50ms' (which was AVG 40..50ms, NOT point 50ms!)"},
                {"window_definition": "Instantaneous point AT t = 50.0 ms", "measured_itot_mA": m215["t_40_50ms_early_recovery_window"]["itot_at_50ms_mA"], "headroom_mA": round(76.2 - m215["t_40_50ms_early_recovery_window"]["itot_at_50ms_mA"], 4), "headroom_pct": round((76.2 - m215["t_40_50ms_early_recovery_window"]["itot_at_50ms_mA"]) / 76.2 * 100.0, 2), "replaces_shorthand": "True single-point value at t=50.0 ms"},
                {"window_definition": "Interval average AVG(530.0..545.0 ms) & AVG(530.0..550.0 ms) [settled steady-state; matches QA q_itot_540]", "measured_itot_mA": m215["t_530_545ms_settled_steady_state"]["itot_avg_530_545ms_mA"], "headroom_mA": m215["t_530_545ms_settled_steady_state"]["headroom_mA"], "headroom_pct": m215["t_530_545ms_settled_steady_state"]["headroom_pct"], "replaces_shorthand": "CORRECTS R1-S SIGNOFF shorthand 't=540ms' (true interval is AVG 530..545ms / 530..550ms)"},
            ],
            "engineering_conclusion_preserved": "ALL windows remain strictly <5% margin -> Route A 215 mW RB+LB remains UNSAFE_MARGIN_LT_5PCT; Route B 215 mW RB+LB remains FAIL_COLLAPSE (1.055149 V); 190/170 mW remain UNFROZEN_RESEARCH_ONLY.",
        },
        "candidate_joint_matrix": [
            {
                "candidate_id": "CAND-01-DISCRETE-OPT1-ROUTEA-100MW",
                "name": "Discrete P02-C2 Opt1 (TLV9022DSGR + TLV9002SIRUGR) + Route A (TPS62A01 1V8, 100 mW)",
                "disposition": "RETAIN_ISOLATED_WITH_BLOCKERS",
                "electrical_model_layer": f"MIXED / NEW_HOTPLUG_DEFECT: Inherited A100 520ms (res=0.078 uJ), true DET_L 215mW (+23.8%), RB+LB derated 190mW research only; T1 24/50mV/us asym finite-bus 2.65..3.49 mA PASS_MODEL_SCOPED (4br sum 3.34..4.47 mA); HOWEVER T1-19/20 REAL async 4.15V->3.20/3.35V hot-plug FAILS TB6 at RR=-{gd['t1_19_p02c2_fullbranch_hotplug_smooth1us_80ns']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA (80ns) / -{gd['t1_20_p02c2_fullbranch_hotplug_smooth1us_600ns']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA (600ns) & RB=-26.85 mA (defect R1T-HW-P02C2-ACCLAMP-PRETRIP-01); T1-21 50ns fast bounce LB=-{gd['t1_21_p02c2_fullbranch_hotplug_fast50ns_80ns']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA!",
                "manufacturer_guarantee_layer": "BLOCKED (TLV9022 10/20mV low-OD MAX t_PD; U40 t_pd MAX; U19 CMRR @ 3.08V; 0/6 thin-film 0201 catalogs stock 178k/200k; SSM3K15AMFV & 1SS400CMT2R wait 05_SCM primary PDF & quote).",
                "spatial_t0_and_freecad_1_1_3_layer": "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL on frozen PCB1 Z2 (exact zero-FP Fraction certificate SUBSET_LINF_CLIQUE_COVER K=2<4 @ edge=0.30 & 0.00mm; F.Cu APG_R & Z3 violate height by 0.06/0.05mm; 4/4 witness exists ONLY if ALL existing 0201s stripped AND edge=0.00mm -> FreeCAD min_edge=0.00mm, min_obs=0.05mm; +25/+26 w/ U41 cap = 376/377 FPs; 24x 0402 area pending 04_ME).",
                "thermal_layer": "Single-cell loss 15.498 mW (model); physical <=41C touch thermal NOT_RUN.",
                "mass_layer": "39.1104 g TR90 + PACK-142 (incl. single 8% margin from pinned ME R1-Q b54a45ed; <=50g hard PASS, <40g opt target met in model; physical weighing NOT_RUN).",
                "cost_layer_pinned_05_scm_9be92e9e": f"FAIL COST_GATE_V2.0 (¥2,000): Tier 0 executable baseline = ¥{sc_t0['cash_lab_cny']:.2f} Lab / ¥{sc_t0['cash_axi_cny']:.2f} AXI (+¥1,285.42 gap); Tier 1 localized 6L discrete = ¥{sc_t1['projected_cash_lab_base_cny']:.2f} Lab / ¥{sc_t1['projected_cash_axi_base_cny']:.2f} AXI (conservative ¥{sc_t1['projected_cash_lab_conservative_cny']:.2f}, optimistic ¥{sc_t1['projected_cash_lab_optimistic_cny']:.2f} -> STILL +¥175.39 ABOVE ¥2,000!); RFQ 0/5 BLOCKED.",
                "physical_verification_layer": "NOT_RUN (EVM TB6, real cell SOA, DET mechanical timing, thermal <=41C, weighing).",
                "unknown_items": [
                    "DC-coupled fast clamp redesign impact on P02-C2 area/Iq/TB6 (to close R1T-HW-P02C2-ACCLAMP-PRETRIP-01)",
                    "04_ME re-audit of 24x 0402 RT0402 + conditional C_U41_VDD (+1 FP)",
                    "Signed RFQ-01..05 prices & real cell transient SOA",
                ],
            },
            {
                "candidate_id": "CAND-02-DISCRETE-OPT1-ROUTEB-80MW",
                "name": "Discrete P02-C2 Opt1 (TLV9022DSGR + TLV9002SIRUGR) + Route B (LP5907 1V8, 80 mW)",
                "disposition": "RETAIN_ISOLATED_WITH_BLOCKERS",
                "electrical_model_layer": "MIXED / NEW_HOTPLUG_DEFECT: Inherited B80 520ms (res=0.066 uJ), true DET_L 215mW (+17.0%), RB+LB derated 170mW research only (215mW RB+LB 1.055149V collapse retained); shares IDENTICAL P02-C2 T1-19/20/21 hot-plug defect R1T-HW-P02C2-ACCLAMP-PRETRIP-01 (-82.55/-83.86 mA RR, -35.68 mA LB).",
                "manufacturer_guarantee_layer": "BLOCKED (same as CAND-01).",
                "spatial_t0_and_freecad_1_1_3_layer": "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL on frozen PCB1 Z2 (exact Fraction certificate SUBSET_LINF_CLIQUE_COVER K=2<3 @ edge=0.30 & 0.00mm; even 2/2 witness @ edge=0.30mm FAILS at clearance=0.05mm because 2nd pocket=2.595mm -> 2.495<2.50mm! +21/+22 w/ U41 cap = 372/373 FPs).",
                "thermal_layer": "Single-cell loss 26.273 mW (higher LDO loss vs Route A); physical <=41C NOT_RUN.",
                "mass_layer": "39.0896 g TR90 + PACK-142 (single 8% margin; physical weighing NOT_RUN).",
                "cost_layer_pinned_05_scm_9be92e9e": "FAIL COST_GATE_V2.0 (¥2,000): Tier 0 ¥3,288.12 Lab; Tier 1 ~¥2,178.09 Lab (>¥2,000 FAIL); RFQ 0/5 BLOCKED.",
                "physical_verification_layer": "NOT_RUN",
                "unknown_items": [
                    "80 mW minimum usable firmware mode unapproved by 02_FW / Owner",
                    "Same P02-C2 hot-plug fix, 04_ME 0402 area, and RFQ-01..05 unknowns as CAND-01",
                ],
            },
            {
                "candidate_id": "CAND-03-DISCRETE-OPT2-ROUTEA-AND-ROUTEB",
                "name": "Discrete P02-C2 Opt2 (4x MCP6566T-E/LT + 2x TLV9002SIRUGR) + Route A (100 mW) / Route B (80 mW)",
                "disposition": "RETAIN_ISOLATED_WITH_BLOCKERS",
                "electrical_model_layer": "MIXED / NEW_HOTPLUG_DEFECT: +1.28 mW higher comparator Iq; zero comparator dual-channel CCF; shares IDENTICAL P02-C2 hot-plug defect R1T-HW-P02C2-ACCLAMP-PRETRIP-01.",
                "manufacturer_guarantee_layer": "BLOCKED (MCP6566 low-OD 10/20mV MAX t_PD; U40 t_pd MAX; U19 CMRR).",
                "spatial_t0_and_freecad_1_1_3_layer": "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL on frozen PCB1 Z2 (exact Fraction SINGLE_ITEM_CMER: 0/3 RA or 0/2 RB fit even at edge=0.00mm; ME_R1Q PCB2 11/12 FAIL; +27/+23 = 378/374 FPs).",
                "thermal_layer": "Higher comparator Iq (+1.28 mW); physical <=41C NOT_RUN.",
                "mass_layer": "39.1190 g (RA) / 39.0983 g (RB) (single 8% margin).",
                "cost_layer_pinned_05_scm_9be92e9e": "FAIL COST_GATE_V2.0: Tier 0 ¥3,288.20 (RA) / ¥3,290.90 (RB) Lab; Tier 1 >¥2,178 Lab; RFQ 0/5 BLOCKED.",
                "physical_verification_layer": "NOT_RUN",
                "unknown_items": ["Same as CAND-01/02 plus severe PCB1+PCB2 SC70-5 area deficit."],
            },
            {
                "candidate_id": "CAND-04-INTEGRATED-LM66200DRLR-SYS-IC-02",
                "name": "2x TI LM66200DRLR (05_SCM SYS-IC-02 Dual-Input Power MUX, SOT-5X3-8 DRL0008A)",
                "disposition": "ELIMINATED_STOP_LAYOUT",
                "electrical_model_layer": f"FAIL_FATAL (2 INDEPENDENT FATAL FAILURES): (1) PARALLEL SHARING FAIL (SLVSG04 Sec 7.3.1/7.4 + T1-01/T1-02): single-active-channel priority MUX caps 4-cell pack at 2 cells (itot={ga['t1_01_lm66200_4cell_400mW_parallel_fail']['waveform_analysis']['itot_avg_mA']} mA, vbus_end={ga['t1_01_lm66200_4cell_400mW_parallel_fail']['waveform_analysis']['vbus_r_end_V']} V COLLAPSE!) & single-temple 190mW at 1 cell (itot={ga['t1_02_lm66200_2cell_190mW_detach_fail']['waveform_analysis']['itot_avg_mA']} mA, vbus_end={ga['t1_02_lm66200_2cell_190mW_detach_fail']['waveform_analysis']['vbus_r_end_V']} V COLLAPSE!). (2) TB6 < 10 mA CATASTROPHIC FAIL: V_RCB,R/R_ON = 1.05..1.46 A DC trip (permanent non-trip DC reverse latch at -1.378 A on LR in T1-05!); transient peaks {gb['t1_03_lm66200_tb6_24mvus_42mv_2us_typ']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA (24mV/us typ) to {gb['t1_07_lm66200_tb6_50mvus_70mv_6us_stress']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA (50mV/us 6us), async hot-plug {gb['t1_08_lm66200_tb6_asym_hotplug_4v15_into_3v20']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA!",
                "manufacturer_guarantee_layer": "BLOCKED & FAIL (TI SLVSG04 Nov 2021 SHA256 0a70747e... — corrects 05_SCM 'SLVSFZ5' citation! t_RCB = 2 us typ ONLY / NO MAX; t_SW = 6.2 us typ ONLY / NO MAX; I_RCB = 1.4 A typ / 4.0 A MAX; NO unencrypted ngspice model; Sec 7.4 2.5ms reset blackout).",
                "spatial_t0_and_freecad_1_1_3_layer": "PACKAGE FIT ONLY (LAYOUT STOPPED!): 2.20x1.70x0.60 mm MAX (2.50x2.00mm CrtYd) fits B.Cu Z2/Z3 (FreeCAD 1.1.3 verified min_edge=1.47mm, min_obs=0.05mm, min_mech=0.15mm), PROVED_INFEASIBLE under F.Cu APG_R. Arithmetic -112 FP reduction vs R1-S Opt1 confirmed BUT electrically invalidated!",
                "thermal_layer": "Low static Iq (~0.03 mW), R_thetaJA=111.5 C/W; moot due to electrical elimination.",
                "mass_layer": "Est. ~-0.05..-0.10 g if discrete ideal diodes were removable (UNVERIFIED_NOT_CREDITED due to elimination).",
                "cost_layer_pinned_05_scm_9be92e9e": f"INVALIDATED / NOT CREDITABLE: Pinned 05_SCM Tier 2a (¥{sc_t2a['projected_cash_lab_base_cny']:.2f} Lab / ¥{sc_t2a['projected_cash_axi_base_cny']:.2f} AXI / conservative ¥{sc_t2a['projected_cash_lab_conservative_cny']:.2f} > ¥2,000; Tier 2b ¥{sc_t2b['projected_cash_lab_base_cny']:.2f} Lab) depends critically on SYS-IC-02 (-¥170.87) + coupled SYS-PCB-02 4L (-¥430.00). Eliminating LM66200 removes -¥600.87 conditional savings -> INVALIDATES Tier 2a/2b <=¥2,000 path! RFQ 0/5 BLOCKED.",
                "physical_verification_layer": "NOT_RUN (STOPPED — do NOT procure EVM or start layout).",
                "unknown_items": ["None required for elimination; necessary conditions already definitively failed."],
            },
            {
                "candidate_id": "CAND-05-PEER-INTEGRATED-ICS-ALL-7-AUDITED",
                "name": "7 Primary-PDF Audited Commercial Ideal Diode Peers (TPS2116, LM66100, LM73100, TPS25210, LTC4415, LTC4413, MAX40200)",
                "disposition": "ELIMINATED_STOP_LAYOUT",
                "electrical_model_layer": f"ALL 7 FAIL TB6 < 10 mA BY 28x..171x (T1-09..T1-13): LM66100 {gc['t1_09_lm66100_tb6_50mvus_80mv_2us']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA, LM73100/TPS25210 {gc['t1_10_lm73100_tb6_50mvus_36p5mv_1us']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA (+5.1..8.8 mW Iq!), LTC4415 {gc['t1_11_ltc4415_tb6_50mvus_50mv_2us']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA, LTC4413 {gc['t1_12_ltc4413_tb6_50mvus_10mv_4us']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA (datasheet p.8 warns against fast slew!), MAX40200 {gc['t1_13_max40200_tb6_50mvus_20mv_65us']['metrics']['max_single_branch_abs_reverse_peak_mA']} mA (+ C_OUT <= 100 uF < 264 uF!); TPS2116 shares LM66200 MUX + 1.05..1.46 A fail.",
                "manufacturer_guarantee_layer": "BLOCKED & FAIL (0/7 guarantee MAX t_RCB or low-OD MAX t_PD or supply unencrypted ngspice models).",
                "spatial_t0_and_freecad_1_1_3_layer": "6/7 FAIL GEOMETRY/DFM (LM66100 1.10mm, LM73100/TPS25210 1.00mm x2, LTC4415 5.10x3.10mm > Z2 CMER, LTC4413 3.10x3.10mm > Z2 CMER, MAX40200 0.35mm WLP=HDI / 1.45mm SOT23); TPS2116 fits DRL0008A only.",
                "thermal_layer": "LM73100/TPS25210 degrade static loss to 5.1..8.8 mW; others moot due to electrical elimination.",
                "mass_layer": "NOT_CREDITED (eliminated).",
                "cost_layer_pinned_05_scm_9be92e9e": "UNKNOWN / NOT_PRICED_IN_PINNED_05_SCM (layout & sourcing stopped on electrical elimination).",
                "physical_verification_layer": "NOT_RUN (STOPPED).",
                "unknown_items": [
                    "ADI LTC4413-1 / LTC4413-2 fast-response variants: primary PDF NOT audited (UNKNOWN_WAIT_PRIMARY_PDF), HOWEVER share identical 3.10x3.10x0.80mm MAX DD-10 package (fails PCB1 Z2 CMER 2.64x3.105mm & APG_R <=0.74mm) and higher Iq.",
                    "Whether any other unstudied commercial or custom ultra-fast <50ns active-servo ideal diode IC exists outside these 8 audited PDFs remains UNKNOWN.",
                ],
            },
        ],
        "prerequisites_to_trigger_future_joint_design": {
            "current_authorization_state": {
                "formal_4layer_routing_authorized": False,
                "formal_eco_authorized": False,
                "board_expansion_authorized": False,
                "apg_cutout_authorized": False,
                "procurement_or_fab_authorized": False,
            },
            "mandatory_unlock_gates_before_any_future_joint_layout": [
                "U1_ELECTRICAL_TOPOLOGY: Either (a) identify an integrated ideal-diode/active-ORing IC that natively supports simultaneous 4-cell sharing AND satisfies strict per-branch TB6 < 10 mA with guaranteed MAX t_RCB (not typ!), OR (b) redesign discrete P02-C2 fast turn-off to eliminate R1T-HW-P02C2-ACCLAMP-PRETRIP-01 (DC-coupled or threshold-separated clamp + fast-bounce damping) AND close comparator low-OD MAX t_PD via guaranteed datasheet or bench screening.",
                "U2_GEOMETRY_AND_04_ME: Close PCB1 Z2 exact continuous packing WITH positive clearance >= 0.05 mm AND edge >= 0.30 mm AND 24x 0402 RT0402 + conditional C_U41_VDD (without board expansion/APG cutout unless explicitly authorized by Owner DEC).",
                "U3_COST_GATE_V2_AND_05_SCM: Recompute viable <= ¥2,000 A0 cash path WITHOUT invalidated LM66200DRLR (SYS-IC-02) and WITHOUT unverified 4L panel (SYS-PCB-02), and obtain real signed quotes closing RFQ-01..05 (currently 0/5).",
                "U4_OWNER_AND_PHYSICAL_GATES: Owner approval of D08-B (190/170 mW, 35 ms / GPIO35), real cell transient SOA curves, physical EVM bench verification of TB6/CMRR/DET/thermal <=41C, and independent 01_QA sign-off.",
            ],
        },
        "pinned_05_scm_scenario_reference_table": {
            "source_commit": PINNED_SCM_COMMIT,
            "tier_0_baseline_lab_cny": sc_t0["cash_lab_cny"],
            "tier_0_baseline_axi_cny": sc_t0["cash_axi_cny"],
            "tier_1_6l_discrete_lab_base_cny": sc_t1["projected_cash_lab_base_cny"],
            "tier_1_6l_discrete_lab_conservative_cny": sc_t1["projected_cash_lab_conservative_cny"],
            "tier_1_6l_discrete_lab_optimistic_cny": sc_t1["projected_cash_lab_optimistic_cny"],
            "tier_2a_codesign_lab_base_cny_INVALIDATED_BY_T1": sc_t2a["projected_cash_lab_base_cny"],
            "tier_2a_codesign_axi_base_cny_INVALIDATED_BY_T1": sc_t2a["projected_cash_axi_base_cny"],
            "tier_2a_codesign_lab_conservative_cny_INVALIDATED_BY_T1": sc_t2a["projected_cash_lab_conservative_cny"],
            "tier_2b_post_rfq_lab_base_cny_INVALIDATED_BY_T1": sc_t2b["projected_cash_lab_base_cny"],
            "rfq_status": "0/5 sent/replied/valid",
        },
        "pinned_04_me_r1q_mass_reference_note": {
            "source_commit": PINNED_ME_COMMIT,
            "keys_present": sorted(list(me_r1q.keys())),
            "tr90_pack142_with_single_8pct_margin_g": {
                "Opt1_RouteA": 39.1104,
                "Opt1_RouteB": 39.0896,
                "Opt2_RouteA": 39.1190,
                "Opt2_RouteB": 39.0983,
            },
        },
    }

    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[T2] SUCCESS: {OUT_JSON} written (5 joint candidates audited, -112 FP claim verified/invalidated, 215 mW corrected).")


if __name__ == "__main__":
    main()
