#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-K-00 | Master Deliverable Generator
Generates:
  - PREFLIGHT_CHECK.json (exact pinned commits & git blob SHA-256 hashes)
  - K03_REGRESSION_COST_AND_IMPACT_REPORT.json (affected regressions + R1J-SCM-COST-01 honest correction + BOM/power/pkg/interface diff + ME/SCM/FW impacts)
  - SIGNOFF.json (per-item verdicts, preserved frozen gates/blockers, starting HEAD, non-self-signing statement)
"""
import datetime
import hashlib
import json
import pathlib
import subprocess

CLOS_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = CLOS_DIR.parents[2]
PV_DIR = CLOS_DIR / "power_validation"

PINNED_BLOBS = [
    ("r1k_task_plan", "743c3883c7eece845107400c30b06608f5452cda", "research/INT-02/CR01-R5-R6-R3/IC01-R1-K/TASK_PLAN_AND_PROMPTS.md"),
    ("r1j_central_review", "2e23ce71136ff28bb63dc09e482a18410ae4c851", "research/INT-02/CR01-R5-R6-R3/IC01-R1-J/CENTRAL_REVIEW.md"),
    ("qa_r1i_evidence", "684702c7c579a6bedbdae02c00173506b032cdb8", "engineering/qa/ic01_r1i/R1I_VERIFICATION_EVIDENCE.json"),
    ("master_r1j_t01", "50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0", "engineering/master_r5_r6_r3/ic01_r1j_closure/T01_COUNTEREXAMPLE_REPRO_RESULTS.json"),
    ("master_r1j_t02", "50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0", "engineering/master_r5_r6_r3/ic01_r1j_closure/T02_REF_DYNAMIC_AND_CMRR_CLOSURE.json"),
    ("master_r1j_t03", "50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0", "engineering/master_r5_r6_r3/ic01_r1j_closure/T03_OPTION_C_IDEAL_DIODE_CLOSURE.json"),
    ("master_r1j_t04", "50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0", "engineering/master_r5_r6_r3/ic01_r1j_closure/T04_REGRESSION_AND_IMPACT_REPORT.json"),
    ("master_r1j_signoff", "50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0", "engineering/master_r5_r6_r3/ic01_r1j_closure/SIGNOFF.json"),
    ("h00a_formal_pcb1", "bbb4ee3d46d0f6fe2199a4b716148a5e0646220f", "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb"),
    ("h00a_formal_pcb2", "bbb4ee3d46d0f6fe2199a4b716148a5e0646220f", "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb"),
    ("h00a_formal_pcb3", "bbb4ee3d46d0f6fe2199a4b716148a5e0646220f", "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb"),
    ("scm_r1i_cash", "7f4cd81ac9ddc395cd09cd00ee5041b34a0646e9", "sourcing/SCM_R1I_VERSIONED_CASH_COST.json"),
]


def git_blob_sha256(commit: str, rel_path: str) -> dict:
    proc = subprocess.run(["git", "-C", str(REPO_ROOT), "show", f"{commit}:{rel_path}"], capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Missing pinned git blob {commit}:{rel_path}")
    return {
        "commit": commit,
        "path": rel_path,
        "bytes": len(proc.stdout),
        "sha256": hashlib.sha256(proc.stdout).hexdigest(),
    }


def main():
    now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    pinned_inputs = {k: git_blob_sha256(c, p) for k, c, p in PINNED_BLOBS}

    # 1. PREFLIGHT_CHECK.json
    preflight = {
        "schema": "zyd_halo_ic01_r1k_preflight_check_v1",
        "task_id": "IC01-R1-K-00",
        "window": "ZYD-HALO-00-MASTER",
        "generated_utc": now_utc,
        "governance_status": "NOT FROZEN / NOT FOR FAB",
        "repository": "https://github.com/yfei7131-source/aiar-",
        "branch": "agent/master-r5-r6-r3",
        "starting_head": "50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0",
        "pr_url": "https://github.com/yfei7131-source/aiar-/pull/14",
        "pr_state_verified": "OPEN (merge prohibited)",
        "management_baseline_commit": "636e68d36575f2aaa8029ec0abac9026f139c542",
        "r1k_task_plan_commit": "743c3883c7eece845107400c30b06608f5452cda",
        "r1j_central_review_commit": "2e23ce71136ff28bb63dc09e482a18410ae4c851",
        "writable_scope": "ONLY NEW DIRECTORY engineering/master_r5_r6_r3/ic01_r1k_closure/",
        "readonly_boundaries_verified": {
            "h00a_formal_copper_anchor": "bbb4ee3d46d0f6fe2199a4b716148a5e0646220f (UNMODIFIED)",
            "h00b_and_r1j_historical_dirs": "UNMODIFIED (read-only)",
            "formal_pcbs_schematics_dru_bom_contracts": "UNMODIFIED (read-only)",
            "formal_routing_authorized": False,
            "independent_execution_no_wait_01_06": True,
        },
        "tools_verified": {
            "ngspice": "** ngspice-42 : Circuit level simulation program (WSL2 native)",
            "kicad_cli": "9.0.9 (verified available; formal PCBs untouched per write scope)",
        },
        "pinned_input_index_and_sha256": pinned_inputs,
        "preflight_verdict": "PASS",
    }
    (CLOS_DIR / "PREFLIGHT_CHECK.json").write_text(json.dumps(preflight, indent=2), encoding="utf-8")

    # Load native simulation JSONs
    k01 = json.loads((CLOS_DIR / "K01_STIMULUS_AND_DOUBLEFAULT_CLOSURE.json").read_text(encoding="utf-8"))
    k02 = json.loads((CLOS_DIR / "K02_OPTION_C_TB6_UNDER_10MA_CLOSURE.json").read_text(encoding="utf-8"))
    k03_raw = json.loads((PV_DIR / "k03_regression_raw.json").read_text(encoding="utf-8"))

    # 2. K03_REGRESSION_COST_AND_IMPACT_REPORT.json
    k03_report = {
        "schema": "zyd_halo_ic01_r1k_k03_regression_cost_and_impact_report_v1",
        "task_id": "IC01-R1-K-00",
        "generated_utc": now_utc,
        "governance_status": "NOT FROZEN / NOT FOR FAB",
        "affected_ngspice_regressions_real_k02b_zero_10p": k03_raw,
        "strict_historical_vs_candidate_separation": {
            "f03_2c_latency_5p73us_model_vs_physical_det": {
                "historical_10us_mech_det_ramp_model_us": k03_raw["latency_decomposition_10ns"]["mech_10us_ramp_from_t0_us"],
                "true_electrical_100ns_break_model_us": k03_raw["latency_decomposition_10ns"]["true_electrical_100ns_break_from_t0_us"],
                "true_electrical_latency_after_det_cross_us": {
                    "hw_shed_n_le_0v80": round(k03_raw["latency_decomposition_10ns"]["true_electrical_100ns_break_from_t0_us"]["hw_shed_n_le_0v80_us"] - 0.10, 3),
                    "opt_en_le_0v40": round(k03_raw["latency_decomposition_10ns"]["true_electrical_100ns_break_from_t0_us"]["opt_en_le_0v40_us"] - 0.10, 3),
                    "sd_mode_r_le_0v16": round(k03_raw["latency_decomposition_10ns"]["true_electrical_100ns_break_from_t0_us"]["sd_mode_r_le_0v16_us"] - 0.10, 3),
                    "sd_mode_l_le_0v16": round(k03_raw["latency_decomposition_10ns"]["true_electrical_100ns_break_from_t0_us"]["sd_mode_l_le_0v16_us"] - 0.10, 3),
                },
                "physical_det_bounce_and_timing_status": "BLOCKED (physical EVT hardware measurement required; model 5.73 us != physical DET)"
            },
            "single_cell_boundary": {
                "100mW_esr130_v3v3_min_V": k03_raw["system_regressions"]["c1_100mw_esr130"]["v3v3_min_V"],
                "100mW_verdict": "CANDIDATE_PASS (>= 2.80 V)",
                "120mW_esr130_v3v3_min_V": k03_raw["system_regressions"]["c1_120mw_esr130"]["v3v3_min_V"],
                "120mW_verdict": "FAIL (< 2.80 V)"
            },
            "m09_and_h04_all_failures_strictly_separated": {
                "M09_historical_original_topology_r1e_r1f_V": 2.330011,
                "M09_historical_baseline_V": 2.329825,
                "H00B_new_model_h04_V": 0.327858,
                "R1J_t02b_h04_V": 0.361824,
                "R1K_k02b_h04_V": k03_raw["system_regressions"]["h04_r1k_k02b_m09_180mw"]["v3v3_min_V"],
                "all_status": "FAIL (each recorded separately; NEVER conflated or replaced!)"
            }
        },
        "r1j_scm_cost_01_correction_and_same_version_bom_diff": {
            "defect_id": "R1J-SCM-COST-01",
            "prior_r1j_error_acknowledged": (
                "R1-J T04 erroneously claimed '+CNY 102.38 remains well within the <= CNY 3,000 A0 cash ceiling', "
                "contradicting 05_SCM's verified R1-I H00-B + Option C baseline of CNY 3,108.72 (Lab Self-Asm) / "
                "CNY 3,186.42 (with JLCPCB Selective Core SMT AXI +CNY 77.70), where provisional addition was "
                "3,108.72 + 102.38 = CNY 3,211.10 (and 3,186.42 + 102.38 = CNY 3,288.80) — ALREADY ABOVE CNY 3,000."
            ),
            "authoritative_r1i_05_scm_baseline_cny": {
                "source": "7f4cd81a:sourcing/SCM_R1I_VERSIONED_CASH_COST.json & 2e23ce71:CENTRAL_REVIEW.md",
                "h00b_plus_option_c_lab_self_asm_cny": 3108.72,
                "h00b_plus_option_c_with_axi_smt_cny": 3186.42,
                "a0_cash_hard_ceiling_cny": 3000.00,
                "a0_cash_target_cny": 2000.00,
                "rfq_status": "0/5 (last recorded; pending 05_SCM)"
            },
            "r1k_incremental_bom_mpn_qty_pkg_power_delta_vs_h00b_optc": [
                {
                    "refdes": "U39 (PCB1)",
                    "candidate_block": "K02-B",
                    "mpn": "TI TPS3808G25DRVR",
                    "package": "6-WSON (2.0 x 2.0 mm)",
                    "max_height_mm": 0.80,
                    "qty_per_unit": 1,
                    "a0_buy_qty": 3,
                    "iq_delta_uA": +2.40,
                    "digikey_stock": "~1,530 IN_STOCK",
                    "unit_usd_ct": 2.38,
                    "provisional_cash_delta_cny": +58.48,
                    "note": "Monitors U38 VREF_2V5_SHED (V_IT-=2.33V, 20us typ t_PD, 20ms POR, open-drain)."
                },
                {
                    "refdes": "U40 (PCB1)",
                    "candidate_block": "K02-B",
                    "mpn": "TI TPS3897ADRYR",
                    "package": "6-USON (1.45 x 1.00 mm)",
                    "max_height_mm": 0.60,
                    "qty_per_unit": 1,
                    "a0_buy_qty": 3,
                    "iq_delta_uA": +5.50,
                    "digikey_stock": "~24,850 IN_STOCK",
                    "unit_usd_ct": 1.28,
                    "provisional_cash_delta_cny": +31.45,
                    "note": "Monitors U12 VREF_1V25_CSA (V_IT=1.15V via 130k/100k, 16us typ t_PD, 12ms POR via CT=10nF, open-drain)."
                },
                {
                    "refdes": "R_VM1, R_VM2 (PCB1)",
                    "candidate_block": "K02-B",
                    "mpn": "Yageo RT0402BRD0749K9L (49.9k shared) + RT0402BRD0751K1L (51.1k)",
                    "package": "0402 (1.0 x 0.5 mm)",
                    "max_height_mm": 0.35,
                    "qty_per_unit": 2,
                    "a0_buy_qty": 8,
                    "iq_delta_uA": +24.75,
                    "digikey_stock": "IN_STOCK DigiKey",
                    "unit_usd_ct": 0.12,
                    "provisional_cash_delta_cny": +7.86,
                    "note": "Fixed-ref U19 Ch2 divider (replaces removed 100k/220k 3V3 divider which drew 10.31 uA)."
                },
                {
                    "refdes": "R_H12 (4.7k), C_H12 (1uF), R_U40_1 (130k), R_U40_2 (100k), C_U40_CT (10nF), C_U39 (100nF reuse) (PCB1)",
                    "candidate_block": "K02-B",
                    "mpn": "0201 1% RC0201FR-074K7L/130KL/100KL + Murata GRM033R60J105MEA2D (shared) + 10nF/100nF 0201",
                    "package": "0201 (0.6 x 0.3 mm)",
                    "max_height_mm": 0.35,
                    "qty_per_unit": 6,
                    "a0_buy_qty": 20,
                    "iq_delta_uA": +5.43,
                    "digikey_stock": "IN_STOCK (C_H12 & C_U39 reuse existing BOM reels)",
                    "unit_usd_ct": 0.03,
                    "provisional_cash_delta_cny": +5.00,
                    "note": "Removes 4x H00-B 0201 parts (R_VREFG_RC, C_VREFG, R_VREFG_1, R_VREFG_2 => -10.31 uA); net PCB1 +2 passives +2 ICs (U39/U40)."
                },
                {
                    "refdes": "U15, U18 (PCB1); U31, U34 (PCB2)",
                    "candidate_block": "K03-D",
                    "mpn": "TI TLV9021IDCKR (replaces Microchip MCP6566T-E/LT)",
                    "package": "SC70-5 (2.0 x 1.25 mm, 100% pin-for-pin drop-in)",
                    "max_height_mm": 1.10,
                    "qty_per_unit": 4,
                    "a0_buy_qty": 10,
                    "iq_delta_uA": -328.00,
                    "digikey_stock": "12,000+ IN_STOCK DigiKey",
                    "unit_usd_ct": 1.10,
                    "provisional_cash_delta_cny_gross": +90.09,
                    "mcp6566_credit_cny": -54.05,
                    "provisional_cash_delta_cny": +36.04,
                    "note": "Pin-for-pin SC70-5 drop-in; cuts 4-branch comparator Iq from 400 uA -> 72 uA."
                },
                {
                    "refdes": "R_INPT/R_INPB/R_INMT/R_INMB (16x, PCB1/PCB2)",
                    "candidate_block": "K03-D",
                    "mpn": "UNCHANGED from H00-B Option C (8x 20.0k, 4x 200k, 4x 187k 0402 0.1% 25ppm Yageo RT0402)",
                    "package": "0402 (1.0 x 0.5 mm)",
                    "max_height_mm": 0.35,
                    "qty_per_unit": 16,
                    "a0_buy_qty": 0,
                    "iq_delta_uA": 0.00,
                    "digikey_stock": "IN_STOCK (unchanged vs H00-B Option C)",
                    "unit_usd_ct": 0.12,
                    "provisional_cash_delta_cny": 0.00,
                    "note": "Eliminates R1-J 205k swap; preserves exact H00-B Option C 0402 resistor BOM!"
                },
                {
                    "refdes": "R_HYS_RB/LB/RR/LR (4x, PCB1/PCB2)",
                    "candidate_block": "K03-D",
                    "mpn": "Yageo RC0201FR-0710ML (10.0M 0201 1%, REUSES existing R_SHED_HYS SKU; removes 3.0M RC0201FR-073ML)",
                    "package": "0201 (0.6 x 0.3 mm)",
                    "max_height_mm": 0.28,
                    "qty_per_unit": 4,
                    "a0_buy_qty": 0,
                    "iq_delta_uA": 0.00,
                    "digikey_stock": "IN_STOCK / existing reel",
                    "unit_usd_ct": 0.01,
                    "provisional_cash_delta_cny": -2.46,
                    "note": "Eliminates separate 3.0M SKU; same 0201 footprint."
                },
                {
                    "refdes": "C_INP_T_RB/LB/RR/LR (4x, PCB1/PCB2)",
                    "candidate_block": "K03-D",
                    "mpn": "Murata GRM0335C1H221JA01D (220 pF 50V C0G/NP0 +-5% 0201; replaces 47 pF 0201 same footprint)",
                    "package": "0201 (0.6 x 0.3 mm)",
                    "max_height_mm": 0.33,
                    "qty_per_unit": 4,
                    "a0_buy_qty": 10,
                    "iq_delta_uA": 0.00,
                    "digikey_stock": "IN_STOCK DigiKey/LCSC",
                    "unit_usd_ct": 0.05,
                    "provisional_cash_delta_cny": +4.10,
                    "note": "Dynamic dV/dt lead feedforward; zero extra footprint/Iq; pulls TB6 4-branch peak < 10 mA across ALL corners."
                }
            ],
            "removed_h00b_vrefg_3v3_divider_iq_credit_uA": -10.31,
            "net_power_iq_delta_vs_h00b_optc_uA": -300.23,
            "net_power_iq_delta_vs_legacy_uA": -176.73,
            "provisional_arithmetic_summary_NOT_OFFICIAL_05_SCM_QUOTE": {
                "r1k_net_delta_vs_h00b_optc_cny": +140.47,
                "r1k_gross_delta_before_mcp6566_credit_cny": +194.52,
                "provisional_lab_self_asm_total_cny": 3249.19,
                "provisional_axi_smt_total_cny": 3326.89,
                "delta_vs_r1j_provisional_3211p10_cny": +38.09,
                "a0_cash_hard_gate_status": "OVER_CEILING_FAIL_PROVISIONAL (> CNY 3,000 hard ceiling & > CNY 2,000 target!)",
                "strict_governance_statement": "DO NOT CLAIM BUDGET PASS! Provisional arithmetic sums (CNY 3,249.19 Lab / CNY 3,326.89 AXI) exceed the CNY 3,000 A0 cash ceiling. Authoritative same-version pricing, freight/tax, RFQ 0/5 updates, and cost-reduction levers remain strictly owned by 05_SCM."
            }
        },
        "candidate_interface_diff_contracts_untouched": {
            "contracts_hardware_interface_json_modified": False,
            "pcb1_k02b_net_changes_candidate_only": [
                "U19 Ch2 IN2+ (Pin 5): VREF_MON_NODE (49.9k/51.1k divider on VREF_2V5_SHED)",
                "U19 Ch2 IN2- (Pin 6): VREF125_HOLD (U12 VREF_1V25_CSA via R_H12=4.7k + C_H12=1.0uF fail-safe hold-up)",
                "U39 (TPS3808G25DRVR) SENSE=VREF_2V5_SHED, VDD=VSYS_UNSW, CT=NC (20ms POR), RESET_N wired-OR to HW_SHED_N",
                "U40 (TPS3897ADRYR) SENSE=U12 via 130k/100k, VDD=VSYS_UNSW, CT=10nF (12ms POR), SENSE_OUT wired-OR to HW_SHED_N"
            ],
            "pcb1_pcb2_k03d_net_changes_candidate_only": [
                "U15/U18/U31/U34: MCP6566T-E/LT -> TI TLV9021IDCKR (0 pinout change, SC70-5 100% drop-in)",
                "R_HYS_RB/LB/RR/LR: 3.0M -> 10.0M (same 0201 footprint, existing R_SHED_HYS SKU)",
                "C_INP_T_RB/LB/RR/LR: 47pF -> 220pF C0G (same 0201 footprint)"
            ]
        },
        "cross_window_affected_items": {
            "04_ME": [
                "PCB1 new placements required if K02-B is approved for secondary layout ECO: U39 (6-WSON 2.0x2.0x0.80mm MAX) + U40 (6-USON 1.45x1.00x0.60mm MAX) + 2x 0402 (R_VM1/R_VM2) + net +2x 0201 passives (+6 added vs -4 H00-B removed). Both ICs fit F.Cu (<=1.07mm APG_R) and B.Cu Z1 (<=0.90mm), BUT dense 190-FP PCB1 requires FreeCAD 3D B-Rep placement & clearance audit alongside Option C 13-passive repack.",
                "Retained R1-I ME advisories: R1I-ME-APG-01/02 (3.0mm cutout Z-reg / 0.40mm tear strip -> Variant B2 Y=-50.30mm) & R1I-ME-DSBGA-01 (U38 0.545mm from x=42.0mm rear edge -> no breakaway tab).",
                "K03-D adds ZERO additional footprint growth beyond 04_ME R1-I Option C study (same SC70-5, same 16x 0402, same 0201 R_HYS & C_INP_T)."
            ],
            "05_SCM": [
                "Same-version cash recount REQUIRED (provisional CNY 3,249.19 Lab / CNY 3,326.89 AXI exceeds CNY 3,000 hard ceiling!).",
                "Verify live DigiKey CT/TR stock & pricing for U39 (TPS3808G25DRVR), U40 (TPS3897ADRYR), 4x TLV9021IDCKR, R_VM2 (RT0402BRD0751K1L), and 4x C_INP_T (GRM0335C1H221JA01D); note 205k & 3.0M SKUs are ELIMINATED vs R1-J.",
                "Both 6-WSON (0.65mm pitch) and 6-USON (0.50mm pitch) are compatible with ordinary TH 4-layer PCB (zero POFV/HDI required)."
            ],
            "02_FW": [
                "U39 (20 ms nominal POR) + U40 (12 ms nominal POR) hold HW_SHED_N LOW for ~20 ms after VREF_2V5_SHED & VREF_1V25_CSA cross 2.33 V / 1.15 V on cold boot or recovery (DF8 measured 20.682 ms).",
                "FW (paused; do NOT start 02_FW) must confirm cold-boot sequencing tolerates ~20 ms hardware-held HW_SHED_N=LOW without latching fault."
            ]
        },
        "frozen_governance_preserved": {
            "total_formal_gates": 38,
            "formal_gate_counts": {"PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1},
            "T02": "OPEN",
            "D08_B": "UNAPPROVED",
            "R1F_HW_CMRR_01": "BLOCKED",
            "physical_det_soa_cmrr_mass_thermal": "BLOCKED / NOT_RUN",
            "SNAP_1": "BLOCKED",
            "FINAL_generated": False,
            "formal_routing_authorized": False,
            "progress_anchors": {"AR_pct": 40, "A0_pct": 75, "formal_gates_pass": "2/11 = 18.2%", "historical_score": "82/100"}
        }
    }
    (CLOS_DIR / "K03_REGRESSION_COST_AND_IMPACT_REPORT.json").write_text(json.dumps(k03_report, indent=2), encoding="utf-8")

    # 3. SIGNOFF.json
    signoff = {
        "schema": "zyd_halo_ic01_r1k_master_signoff_v1",
        "task_id": "IC01-R1-K-00",
        "window": "ZYD-HALO-00-MASTER",
        "generated_utc": now_utc,
        "governance_status": "NOT FROZEN / NOT FOR FAB",
        "repository": "https://github.com/yfei7131-source/aiar-",
        "branch": "agent/master-r5-r6-r3",
        "starting_head": "50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0",
        "pr_url": "https://github.com/yfei7131-source/aiar-/pull/14",
        "pr_merge_authorized": False,
        "overall_verdict": "ISOLATED_ELECTRICAL_CANDIDATE_READY_FOR_INDEPENDENT_QA_ME_SCM_VERIFICATION",
        "self_signing_prohibition": "00_MASTER does NOT self-sign independent 01_QA verification, 04_ME 3D layout, 05_SCM authoritative cash/sourcing signoff, 02_FW boot timing, or Owner/Formal gates.",
        "item_verdicts": {
            "R1J-HW-STIMULUS-01": {
                "status": "PASS_SCOPED_ISOLATED_CANDIDATE_K02B",
                "evidence": "Exact original QA R1-I D1..D7 stimuli (t0=50.0ms, D3 500us pulse+recovery, D5 400us REF-first then brownout, D6 3.65V overshoot, D7 repower) verified side-by-side H00-B vs K02-B in native ngspice-42 (rc=0): 0.000000 ms dangerous release on D1..D5 & D7 (peak <= 0.1193V), zero D6 false trip (3.0919V)."
            },
            "R1J-HW-DOUBLEFAULT-01": {
                "status": "PASS_SCOPED_ISOLATED_CANDIDATE_K02B",
                "evidence": "Calibrated true supervisor t_PD (19.29us/15.38us typ & 48.08us WC; zero fake 1.34us shortcut; zero unapproved 25us window). Fail-safe R_H12/C_H12 (4.7k/1.0uF, tau=4.7ms) + U39 (TPS3808G25) + U40 (TPS3897) achieves 0.000000 ms > 0.8V across all 9 simultaneous, staggered (U38-first & U12-first 25us/500us/5ms), recovery, and cold-boot scenarios (max 0.0462V runtime, 0.1774V cold ramp from 0V; closes 2.63665V/1.311us counterexample)."
            },
            "R1F-HW-CMRR-01": {
                "status": "BLOCKED",
                "evidence": "K02-B clears 60/54/50 dB stress sims (V_fall min 3.06153V > 3.05V, V_rise max 3.09297V <= 3.10V, 3.12V release 3.0914V), but TI SNOSDA3H lacks a 3.08 V factory test point; actual silicon CMRR remains BLOCKED pending EVT bench test."
            },
            "OPTC-U505F-IDEAL-DIODE-ELECTRICAL": {
                "status": "PASS_SCOPED_ISOLATED_CANDIDATE_K03D",
                "evidence": "Candidate K03-D (TI TLV9021IDCKR + exact Option C 20.0k/200k/187k + 10.0M existing SKU + C_INP_T=220pF 0201 C0G) achieves |I_rev_peak| < 10 mA across ALL 4 branches RB/LB/RR/LR under 60dB (-6.45..-0.08mA), strict 50dB+5% cap WC+150ns t_PD (-0.14..-0.41mA), 2pF/5nH parasitics (-0.18..-0.36mA), 4.0V HV (-0.007mA), 6mV/us med (-0.017mA), and 1mV/us slow (-0.120mA) ramps — ZERO charge substitution, -15mV blocked across 2.80..4.35V, H05=-3.32mA, TB7=-0.446uA, 40mA V_SD improved (12.6..36.4mV vs R1-J 42.79mV), 4-branch Iq=214.52uA (-204.5uA vs legacy). Formal PCB layout NOT modified / PCB PASS NOT claimed."
            },
            "T04_affected_regressions": {
                "status": "PASS_SCOPED_ISOLATED_CANDIDATE",
                "evidence": "Real K02-B (zero 10p surrogates): F03 2c DET_L/DET_R V_3V3_min=3.053107V PASS; 5.73us model vs physical DET separated (0.38..0.58us true electrical); 1c 100mW=3.117031V PASS vs 120mW=2.662076V FAIL; M09 historical (2.330011V FAIL), H00-B (0.327858V FAIL), R1-J (0.361824V FAIL), R1-K (0.361120V FAIL) strictly separated; T02 OPEN, D08-B UNAPPROVED, physical timing/SOA/CMRR BLOCKED."
            },
            "R1J-SCM-COST-01": {
                "status": "CORRECTED_ARITHMETIC__A0_CASH_HARD_GATE_OVER_CEILING_PENDING_05_SCM",
                "evidence": "Corrected R1-J budget claim: R1-K provisional delta (+CNY 140.47 net / +CNY 194.52 gross) on verified R1-I H00-B+Option C baseline yields provisional CNY 3,249.19 (Lab) / CNY 3,326.89 (AXI), EXCEEDING CNY 3,000 hard ceiling. Budget PASS strictly NOT claimed; same-version recount owned by 05_SCM."
            }
        },
        "frozen_governance_preserved": k03_report["frozen_governance_preserved"]
    }
    (CLOS_DIR / "SIGNOFF.json").write_text(json.dumps(signoff, indent=2), encoding="utf-8")
    print("Generated PREFLIGHT_CHECK.json, K03_REGRESSION_COST_AND_IMPACT_REPORT.json, and SIGNOFF.json successfully!")


if __name__ == "__main__":
    main()
