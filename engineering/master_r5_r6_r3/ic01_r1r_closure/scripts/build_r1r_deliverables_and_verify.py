import os, json, hashlib, subprocess, shutil
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPO_ROOT = os.path.abspath(os.path.join(ROOT, "..", "..", ".."))

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def git_blob_oid(commit_path):
    p = subprocess.run(["git", "-C", REPO_ROOT, "rev-parse", commit_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return p.stdout.strip() if p.returncode == 0 else None

def clean_pycache():
    for dp, dns, _ in os.walk(ROOT):
        if "__pycache__" in dns:
            shutil.rmtree(os.path.join(dp, "__pycache__"), ignore_errors=True)

def main():
    clean_pycache()
    r0 = json.load(open(os.path.join(ROOT, "R0_DETL_DUAL_DERATING_U40_CLOSURE.json"), encoding="utf-8"))
    r1 = json.load(open(os.path.join(ROOT, "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json"), encoding="utf-8"))
    r2 = json.load(open(os.path.join(ROOT, "R2_AFFECTED_REGRESSIONS_AND_JOINT_FEASIBILITY_MATRIX.json"), encoding="utf-8"))

    # 1. FIXED_INPUT_INDEX.json
    pinned_specs = [
        ("TASK_PLAN_R1R", "c0c1923bcfc02fe28463305780243b0fe7e6810a", "research/INT-02/CR01-R5-R6-R3/IC01-R1-R/TASK_PLAN_AND_PROMPTS.md", "710988683568bca4639bbdf9134e1503ef18dece"),
        ("CENTRAL_REVIEW_R1Q", "c0c1923bcfc02fe28463305780243b0fe7e6810a", "research/INT-02/CR01-R5-R6-R3/IC01-R1-Q/CENTRAL_REVIEW.md", "ecda1e01c5aef417c3a422025e6ba61550d6b77c"),
        ("PERF_CONTRACT_V1", "c0c1923bcfc02fe28463305780243b0fe7e6810a", "research/PERF-100X/PERF_CONTRACT_V1.0.md", "7692d648cc436ff67f90ef0993b7b416f5bc59a4"),
        ("STATE_MD", "c0c1923bcfc02fe28463305780243b0fe7e6810a", "STATE.md", "5e45936694d676d7f2588bcda80df8bf9d23caa3"),
        ("TASK_PLAN_R1Q", "9fc56230c88d98f1362ff4b31528d1cef7e6cdcf", "research/INT-02/CR01-R5-R6-R3/IC01-R1-Q/TASK_PLAN_AND_PROMPTS.md", "881881a7b13077cf96f0090c945ea43628fe79f3"),
        ("PROMPT_QA_V1", "98622a5ba2def0882f2a435cea3d8b994c524ea1", "research/PROMPT-QA/PROMPT_QA_V1.0.md", "dd034304425696daa5f3883c36d4a04ef03fffae"),
        ("R1P_P01", "13c8d364d962dbe37cff7a5887899bc1a93ff032", "engineering/master_r5_r6_r3/ic01_r1p_closure/P01_HIGH_INTEGRATION_ENVELOPE_AND_DELTA.json", "9ef52417a0fbeda4d79c4e55c419c62e32ba640d"),
        ("R1P_P02", "13c8d364d962dbe37cff7a5887899bc1a93ff032", "engineering/master_r5_r6_r3/ic01_r1p_closure/P02_LOW_OD_TPD_AND_QUIESCENT_CLOSURE.json", "97417da499a441c912412d3dc2c9f61e67c1d489"),
        ("R1P_P03", "13c8d364d962dbe37cff7a5887899bc1a93ff032", "engineering/master_r5_r6_r3/ic01_r1p_closure/P03_U40_POR_VPOR_SAFETY_REGRESSIONS.json", "e5a6ee66d7abcc1e937767574766f4f72b92546c"),
        ("R1P_P04", "13c8d364d962dbe37cff7a5887899bc1a93ff032", "engineering/master_r5_r6_r3/ic01_r1p_closure/P04_ENERGY_CONVERGENCE_AND_COLLAPSE_LEDGER.json", "14d9e993765dd9cadf33357b4b27812624a20972"),
        ("QA_R1Q_POWER", "1dd66e51b106bc7f3d5cd12ebae0795f6a38471d", "engineering/qa/ic01_r1q/R1Q_POWER_R1P_INDEPENDENT_VERIFICATION_MATRIX.json", "deb57d763991dcf3ec57189c6a391fd4c87819ab"),
        ("ME_R1Q", "b54a45ed21193ff29a3e6ce09d01eac3d0c71288", "engineering/me/ic01_r1q/ME_R1Q_QM1_QM2_QM3_VERIFICATION.json", "e70683f1a7d787aab68917cbf1dc5a930ea2a828"),
        ("SCM_R1Q_LEDGER", "6d60306845c8e6fa84b16c3ff779da9f82477dc3", "sourcing/ic01_r1q/SCM_R1Q_4GROUP_CASH_COST_LEDGER.json", "7aa837707abdc902f63f7b65eecb718da00490b7"),
        ("SCM_R1Q_QS2", "6d60306845c8e6fa84b16c3ff779da9f82477dc3", "sourcing/ic01_r1q/SCM_R1Q_QS2_MPN_DATASHEET_AND_QUOTE_EVIDENCE.json", "1d5b974d4f4e465f5003a8f823522e4792a08d3f"),
    ]
    fixed_index = {
        "document_id": "ZYD-HALO-IC01-R1-R-00-FIXED-INPUT-INDEX",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "parent_branch": "agent/master-r5-r6-r3",
        "parent_head_commit": "13c8d364d962dbe37cff7a5887899bc1a93ff032",
        "central_auth_commit": "c0c1923bcfc02fe28463305780243b0fe7e6810a",
        "dynamic_r1r_other_windows_consumed": False,
        "formal_three_board_anchor_1db37ef3": r1["formal_three_board_baseline_verification"],
        "verified_pinned_inputs": []
    }
    for name, cmt, path, expected in pinned_specs:
        actual = git_blob_oid(f"{cmt}:{path}")
        fixed_index["verified_pinned_inputs"].append({
            "name": name, "commit": cmt, "path": path,
            "expected_blob": expected, "actual_blob": actual,
            "verified_match": (actual == expected)
        })
    open(os.path.join(ROOT, "FIXED_INPUT_INDEX.json"), "w", encoding="utf-8").write(json.dumps(fixed_index, indent=2, ensure_ascii=False))

    # 2. GATE_AND_DEFECT_MATRIX.json
    gate_matrix = {
        "document_id": "ZYD-HALO-IC01-R1-R-00-GATE-AND-DEFECT-MATRIX",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "formal_38_gates_unchanged": {
            "PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1,
            "snapshot_metrics": {"AR_pct": 40.0, "A0_pct": 75.0, "formal_passed_ratio": "2/11=18.2%", "historical_score": "82/100"},
            "snap1_status": "BLOCKED", "final_generated": False, "d08_b_approved": False, "t02_status": "OPEN", "m09_status": "FAIL"
        },
        "defects": [
            {
                "id": "R1P-GPT-HW-01",
                "title": "DET_L netlist wiring bug (opened RR+LR leaving RB+LB=76.2mA) & Dual-Small-Cell power boundary",
                "model_layer": "CLOSED_IN_R1R_ISOLATED_CANDIDATE",
                "manufacturer_layer": "NA",
                "physical_layer": "BLOCKED_EVT_PHYSICAL_DET_AND_SOA",
                "approval_layer": "WAIT_OWNER_D08B_AND_01_QA_INDEPENDENT_AUDIT",
                "evidence": "R0_DETL_DUAL_DERATING_U40_CLOSURE.json: Reproduced R1-P bug (Route A 3.018240V unsafe margin / Route B 1.055149V collapse); verified true DET_L (RB+RR=96.6mA: A 3.076945V +23.8%, B 3.065757V +17.0%) & symmetric DET_R (LB+LR=96.6mA); derived dual-small-cell RB+LB (76.2mA) safe derated ceilings (>=10% headroom): Route A 190mW (+14.1%), Route B 170mW (+14.1%); identified non-DET UVLO hiccup requiring FW GPIO35 mute latch."
            },
            {
                "id": "R1Q-GPT-HW-01",
                "title": "U40 MPN citation mismatch (QA cited TPS3840PL30DBVR while citing SBVS050)",
                "model_layer": "CLOSED_EXACT_NETLIST_AND_DATASHEET_AUDIT",
                "manufacturer_layer": "CONDITIONAL (SBVS050 CT=Open 12/20/28ms & V_POR<=0.80V @ t_rise>=15us/V GUARANTEED; t_pd=20us typ only -> mitigated by U19 Ch2 + U41)",
                "physical_layer": "BLOCKED_EVT_POR_AND_TPD_BENCH",
                "approval_layer": "WAIT_01_QA_CORRECTION_AND_FW_35MS_UNFROZEN",
                "evidence": "R0_DETL_DUAL_DERATING_U40_CLOSURE.json: Confirmed MASTER U40 === TI TPS3808G12DRVR identically across P01, P03, ME, SCM, and SPICE netlist X_u40_por (VIT=1.12V); separated DET 0.3us model delay vs 12.4/20.7/29.0ms POR release vs 35ms UNFROZEN FW proposal."
            },
            {
                "id": "R1Q-ME-CNT-01",
                "title": "4-FP discrepancy between R1-P headline (+16/+12/+18/+14) and ME_R1Q exact ledger (+20/+16/+22/+18)",
                "model_layer": "CLOSED_RECONCILED_LINE_BY_LINE",
                "manufacturer_layer": "NA",
                "physical_layer": "NA",
                "approval_layer": "WAIT_04_ME_AND_05_SCM_SYNC",
                "evidence": "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json: Reconciled P01 table sum (+20/+16/+22/+18) vs headline double-subtraction (-4 existing D_PD slots), preserved formal 338-FP (183/139/16) anchor unmodified, and logged complete SPICE passive completeness."
            },
            {
                "id": "R1Q-ME-PCB1-SPATIAL-01",
                "title": "PCB1 spatial placement FAIL across all 4 options (U40/U41/U_CMP_R/L_1V8 vs APG_R/Z2/Z3)",
                "model_layer": "PROVED_GLOBAL_LOWER_BOUND_INFEASIBLE_ON_FROZEN_EXISTING_PCB1_POSITIONS",
                "manufacturer_layer": "NA",
                "physical_layer": "BLOCKED_NO_AUTHORIZED_REPACK_OR_OUTLINE_ECO",
                "approval_layer": "OWNER_DECISION_REQUIRED_FOR_LAYOUT_UNLOCK",
                "evidence": "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json: Exact 0.10mm MER + exhaustive branch-and-bound solver on frozen 183-FP PCB1 proved: F.Cu Front has 0 WSON/BAT54 slots; Opt2 Z2 has 0 tall slots; Opt1 Z2 has exactly 2 pockets (U15/U18 = 2.6x3.1 & 2.5x2.9mm) -> max 2/4 (R1-R relief RA) or 2/3 (R1-R relief RB); even stripping ALL existing 0201s yields one 2.9x7.2mm strip fitting at most 2 WSONs (floor(7.2/2.5)=2)."
            },
            {
                "id": "R1Q-SCM-STOCK-3904LP-01",
                "title": "MMBT3904LP-7 (Q_U41) 0-stock non-stock supply risk & 0.35mm DFN pitch",
                "model_layer": "CLOSED_BY_SSM3K15AMFV_NMOS_VERIFIED_IN_R2",
                "manufacturer_layer": "PASS_IN_STOCK_GUARANTEED_SPECS (Toshiba SSM3K15AMFV,L3F SOT-723 0.55mm MAX, Vth 0.8-1.5V, Rds<=6ohm)",
                "physical_layer": "BLOCKED_EVT_BENCH",
                "approval_layer": "WAIT_04_ME_AND_05_SCM_VERIFICATION",
                "evidence": "R1 & R2 JSONs: Replaced MMBT3904LP-7 with in-stock Toshiba SSM3K15AMFV,L3F (eliminates R_U41_B = -1 FP, removes 0.35mm BTC pitch); verified all 10us..50ms slow-droop & 3.8V WC corners in ngspice-42."
            },
            {
                "id": "R1Q-SCM-RES-0201-01 / R1Q-GPT-SCM-02",
                "title": "Non-existent thin-film 0201 0.1% 178k/200k, E192 189k/49.3k/50.5k, and non-standard 15M 0201",
                "model_layer": "CLOSED_BY_STANDARD_E96_RT0402_AND_10M_EXISTING_BOM",
                "manufacturer_layer": "PASS_REAL_IN_STOCK_E96_THIN_FILM (NO thick-film RE0201 auto-substitution!)",
                "physical_layer": "BLOCKED_04_ME_AREA_REAUDIT_FOR_0402",
                "approval_layer": "WAIT_04_ME_AND_05_SCM_VERIFICATION",
                "evidence": "R1 & R2 JSONs: Replaced 189k->187k (RT0402BRD07187KL), 15M->10M (existing RC0201FR-0710ML), 49.3k/50.5k->49.9k/51.1k (existing RT0402BRD0749K9L + RT0402BRD0751K1L), and locked 178k/200k to real thin-film RT0402 0.1%; verified P02-C2 & P03 & 520ms integrated regressions in ngspice-42."
            },
            {
                "id": "R1Q-SCM-PIN-BAS16-01",
                "title": "BAS16LP-7 Pin 1/Pin 2 polarity audit & SOD-923 drop-in check",
                "model_layer": "CLOSED_AUDITED_WITH_DROPIN_SOD923_ALTERNATIVE",
                "manufacturer_layer": "VERIFIED (DS30505 Rev 14-2 p.1 Pin 1=K / Pin 2=A per Central Review; ROHM 1SS400CMT2R SOD-923 0.40mm MAX verified drop-in match to existing SOD923_VMN2M_ROHM_IPC!)",
                "physical_layer": "FIRST_ARTICLE_AOI_POLARITY_CHECK_REQUIRED",
                "approval_layer": "WAIT_05_SCM_QUOTE_FOR_1SS400CMT2R",
                "evidence": "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json"
            },
            {
                "id": "R1O-HW-LOW-OD-TPD-01",
                "title": "Comparator low-overdrive (10/20mV) guaranteed max t_PD missing (TLV9022 & MCP6566)",
                "model_layer": "PASS_AT_80NS_TO_600NS_STRESS_TESTED",
                "manufacturer_layer": "BLOCKED_NO_VENDOR_LOW_OD_GUARANTEE",
                "physical_layer": "BLOCKED_EVT_BENCH_CHARACTERIZATION",
                "approval_layer": "OPEN_BLOCKER",
                "evidence": "R1 & R2 JSONs (honestly retained BLOCKED; never upgraded typical specs to guaranteed max)."
            },
            {
                "id": "R1O-SCM-BUDGET-01",
                "title": "A0 QTY=1 cash <= ¥3,000 hard gate (all 4 R1-Q groups FAIL: min ¥3,285.42 Lab Opt / ¥3,363.12 AXI Opt; RFQ 0/5)",
                "model_layer": "NA",
                "manufacturer_layer": "FAIL_ALL_4_R1Q_GROUPS_EXCEED_3000_CNY",
                "physical_layer": "BLOCKED_FORMAL_RFQ_0_OF_5",
                "approval_layer": "OWNER_BUDGET_OR_COSTDOWN_DECISION_REQUIRED",
                "evidence": "R2_AFFECTED_REGRESSIONS_AND_JOINT_FEASIBILITY_MATRIX.json (pinned 6d603068 SCM_R1Q ledger; zero fabricated quotes or cost pass)."
            },
            {
                "id": "R1F-HW-CMRR-01 / M09 / T02 / EVT_PHYSICAL",
                "title": "Historical M09 FAIL, T02 OPEN, U19 CMRR @ 3.08V, physical DET, real cell SOA, <=41C thermal, G13/G16 scale mass",
                "model_layer": "PRESERVED_UNMODIFIED",
                "manufacturer_layer": "BLOCKED",
                "physical_layer": "BLOCKED_EVT_HARDWARE",
                "approval_layer": "OPEN_FROZEN_GOVERNANCE_GATES",
                "evidence": "Preserved unmodified across R0/R1/R2."
            }
        ]
    }
    open(os.path.join(ROOT, "GATE_AND_DEFECT_MATRIX.json"), "w", encoding="utf-8").write(json.dumps(gate_matrix, indent=2, ensure_ascii=False))

    # 3. NATIVE_COMMAND_EXECUTION_LOG.json
    ng_ver = subprocess.run(["wsl", "bash", "-lc", "ngspice -v | head -n 3"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout.strip()
    py_ver = subprocess.run(["python", "--version"], stdout=subprocess.PIPE, text=True).stdout.strip()
    git_ver = subprocess.run(["git", "--version"], stdout=subprocess.PIPE, text=True).stdout.strip()
    exec_log = {
        "document_id": "ZYD-HALO-IC01-R1-R-00-NATIVE-COMMAND-EXECUTION-LOG",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "tool_versions": {"ngspice": ng_ver, "python": py_ver, "git": git_ver},
        "r0_runs": r0["command_logs"],
        "r1_script": {"script": "scripts/run_r1_ledger_mpn_pcb1_geometry.py", "rc": 0},
        "r2_runs": r2["command_logs"],
        "total_native_ngspice_runs": len(r0["command_logs"]) + len(r2["command_logs"]),
        "all_exit_codes_zero": all(x["rc"] == 0 for x in r0["command_logs"] + r2["command_logs"])
    }
    open(os.path.join(ROOT, "NATIVE_COMMAND_EXECUTION_LOG.json"), "w", encoding="utf-8").write(json.dumps(exec_log, indent=2, ensure_ascii=False))

    # 4. SIGNOFF.json
    signoff = {
        "task_id": "IC01-R1-R-00",
        "window": "ZYD-HALO-00-MASTER",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "branch": "agent/master-r5-r6-r3",
        "parent_head_commit": "13c8d364d962dbe37cff7a5887899bc1a93ff032",
        "input_commits": {
            "central_auth": "c0c1923bcfc02fe28463305780243b0fe7e6810a",
            "master_r1p": "13c8d364d962dbe37cff7a5887899bc1a93ff032",
            "qa_r1q": "1dd66e51b106bc7f3d5cd12ebae0795f6a38471d",
            "me_r1q": "b54a45ed21193ff29a3e6ce09d01eac3d0c71288",
            "scm_r1q": "6d60306845c8e6fa84b16c3ff779da9f82477dc3"
        },
        "input_sha256": {
            "formal_pcb1_1db37ef3": r1["formal_three_board_baseline_verification"]["PCB1"]["sha256"],
            "formal_pcb2_1db37ef3": r1["formal_three_board_baseline_verification"]["PCB2"]["sha256"],
            "formal_pcb3_1db37ef3": r1["formal_three_board_baseline_verification"]["PCB3"]["sha256"],
            "task_plan_r1r_blob": "710988683568bca4639bbdf9134e1503ef18dece"
        },
        "verified_items": [
            "R0-1: Reproduced R1-P DET_L wiring bug (RB+LB=76.2mA @ 215mW: Route A 3.018240V unsafe margin / Route B 1.055149V collapse)",
            "R0-2: Verified corrected true DET_L (RB+RR=96.6mA, V_dl=0, V_dr=5) & symmetric DET_R (LB+LR=96.6mA) @ 215/220mW (A +23.8%, B +17.0% headroom)",
            "R0-3: Derived Dual-Small-Cell RB+LB (76.2mA) derated safe power envelopes (>=10% headroom): Route A 190mW (+14.1%), Route B 170mW (+14.1%), plus proved non-DET UVLO hiccup requires FW GPIO35 mute latch",
            "R0-4: Audited U40 === TI TPS3808G12DRVR (SBVS050 Rev. N pp.7-9, CT=Open 12/20/28ms, V_POR<=0.80V) and corrected QA TPS3840PL30DBVR mis-citation",
            "R1-1: Reconciled 4-FP discrepancy (+16/+12/+18/+14 vs +20/+16/+22/+18) without modifying formal 338-FP anchor",
            "R1-2: Front-loaded real MPNs & passive fixes (MMBT3904LP-7 -> in-stock SSM3K15AMFV; E192 189k/49.3k/50.5k -> E96 187k/49.9k/51.1k; 15M -> 10M existing BOM; thin-film RT0402 0.1%; BAS16LP-7 audited + 1SS400CMT2R drop-in SOD-923 alt; D_VDD_OR -> 2x RB521CM-30T2R Z2 relief)",
            "R1-3: Proved exact 0.10mm MER & exhaustive branch-and-bound geometric infeasibility on frozen 183-FP PCB1 (max 2/4 RA, 2/3 RB in Z2; max 2 WSONs even with all 0201s stripped!)",
            "R2: Verified affected P02-C2, P03, and 520ms integrated energy-ledger regressions in native ngspice-42 (all rc=0, residual < 0.1uJ) and assembled 4-group same-version Joint Feasibility Matrix"
        ],
        "closed_defects": [
            "R1P-GPT-HW-01 (Model Layer — DET_L wiring bug fixed & dual-small-cell derated envelopes quantified)",
            "R1Q-GPT-HW-01 (Documentation/Netlist Audit — U40 TPS3808G12DRVR verified & QA TPS3840 mis-citation corrected)",
            "R1Q-ME-CNT-01 (Ledger Audit — 4-FP discrepancy reconciled line-by-line)",
            "R1Q-SCM-STOCK-3904LP-01 (Isolated Candidate — replaced by in-stock Toshiba SSM3K15AMFV,L3F)",
            "R1Q-SCM-RES-0201-01 / R1Q-GPT-SCM-02 (Isolated Candidate — standard in-stock E96 thin-film RT0402 + existing BOM 10M, zero thick-film auto-sub)",
            "R1Q-SCM-PIN-BAS16-01 (Audited against DS30505 Rev 14-2 p.1 & KiCad SOD-923 + drop-in ROHM 1SS400CMT2R alternative)"
        ],
        "remaining_defects": [
            "R1Q-ME-PCB1-SPATIAL-01 (PROVED GLOBAL LOWER-BOUND FAIL on frozen PCB1 layout: 2/4 Opt1 RA, 2/3 Opt1 RB, 0/3 Opt2 RA, 0/2 Opt2 RB — requires owner-authorized layout repack, thin-IC integration, or outline/cross-board ECO!)",
            "R1O-HW-LOW-OD-TPD-01 (BLOCKED: zero manufacturer guaranteed max t_PD @ 10/20mV OD for TLV9022DSGR & MCP6566)",
            "R1O-SCM-BUDGET-01 (FAIL: all 4 R1-Q groups exceed ¥3,000 QTY=1 hard cap, min ¥3,285.42 Lab Opt / ¥3,363.12 AXI Opt, RFQ 0/5)",
            "R1F-HW-CMRR-01 (BLOCKED: U19 CMRR @ 3.08V no vendor guarantee)",
            "M09_HISTORICAL_FAIL (2.330011V FAIL retained) & T02_OPEN"
        ],
        "owner_approval_required": [
            "DEC_PENDING_PCB1_UNLOCK: Choose PCB1 spatial unlock path (authorized formal non-locked layout repack vs <=0.60mm supervisor/zero-drift redesign vs outline/cross-board ECO)",
            "DEC_PENDING_D08B: Approve/reject dual-small-cell RB+LB derated envelopes (Route A 190mW / Route B 170mW) & single-cell Route A 100mW / Route B 80mW",
            "DEC_PENDING_BUDGET_AND_RFQ: Resolve A0 QTY=1 <=¥3,000 hard gate (+¥285.42..+¥368.60 gap, RFQ 0/5)",
            "DEC_PENDING_FW_35MS_AND_UVLO_MUTE_LATCH: Approve 35ms release interface & FW GPIO35 mute latch for non-DET dual-small-cell faults",
            "DEC_PENDING_ROUTE_SELECTION: Final architecture remains UNSELECTED (final_architecture_selected=false)"
        ],
        "physical_blockers": [
            "Real LiPo cell SOA & overcurrent protection bench verification",
            "Physical Pogo DET switch ramp & ISR latency verification",
            "Comparator 10/20mV low-overdrive propagation delay bench test",
            "U40 TPS3808G12 sense-to-reset t_pd & U19 CMRR @ 3.08V bench test",
            "G26 <=41C thermal wear chamber test & G13/G16 physical scale mass weighing"
        ],
        "evidence_paths": [
            "FIXED_INPUT_INDEX.json",
            "R0_DETL_DUAL_DERATING_U40_CLOSURE.json",
            "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json",
            "R2_AFFECTED_REGRESSIONS_AND_JOINT_FEASIBILITY_MATRIX.json",
            "GATE_AND_DEFECT_MATRIX.json",
            "NATIVE_COMMAND_EXECUTION_LOG.json",
            "power_validation/lib/halo_ic01_r1r_portable.lib",
            "run_all_ic01_r1r_verify.py"
        ],
        "governance": {
            "not_frozen_not_for_fab": True,
            "formal_routing_authorized": False,
            "final_architecture_selected": False,
            "formal_38_gates": "6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED",
            "snap1_status": "BLOCKED",
            "final_generated": False
        },
        "verdict": "PARTIAL_CLOSURE_WITH_PROVED_PCB1_AND_COMMERCIAL_BLOCKERS_RETAINED"
    }
    open(os.path.join(ROOT, "SIGNOFF.json"), "w", encoding="utf-8").write(json.dumps(signoff, indent=2, ensure_ascii=False))

    # 5. README.md
    readme = f"""# ZYD HALO｜IC01-R1-R-00｜ZYD-HALO-00-MASTER

- **Governance**: `NOT FROZEN / NOT FOR FAB`｜`formal_routing_authorized = false`｜`final_architecture_selected = false`｜`SNAP-1 BLOCKED`
- **Branch**: `agent/master-r5-r6-r3` (Parent HEAD: `13c8d364d962dbe37cff7a5887899bc1a93ff032`; Central Auth: `c0c1923bcfc02fe28463305780243b0fe7e6810a`)
- **Write Scope**: Isolated exclusively to `engineering/master_r5_r6_r3/ic01_r1r_closure/`. Formal 3-board PCBs (`1db37ef3`, `338` FPs) are 100% untouched.

## Summary of R0 / R1 / R2 Outcomes
1. **R0 (`R0_DETL_DUAL_DERATING_U40_CLOSURE.json`)**:
   - Reproduced R1-P `DET_L` wiring bug (`RB+LB = 76.2 mA @ 215 mW`: Route A `3.018240 V` unsafe `<5%` margin / Route B `1.055149 V` collapse).
   - Verified corrected true `DET_L` (`RB+RR = 96.6 mA, V_dl=0, V_dr=5`) & symmetric `DET_R` (`LB+LR = 96.6 mA`) at `215/220 mW` (`Route A +23.8%`, `Route B +17.0%` current headroom; Route B `V3min = 3.065757 V` exact 6-digit match to QA `1dd66e51`).
   - Derived dual-small-cell (`RB+LB = 76.2 mA`) safe derated power envelopes (`>=10%` current-limit headroom): **Route A `190 mW` (`+14.1%`)**, **Route B `170 mW` (`+14.1%`)** (UNAPPROVED D08-B proposals), and proved non-DET dual-small-cell faults trigger `U19 Ch1` UVLO requiring FW `GPIO35` mute latch to prevent hiccup cycling.
   - Audited `U40 === TI TPS3808G12DRVR` (`SBVS050 Rev. N pp.7-9`, `CT=Open 12/20/28 ms`, `V_POR <= 0.80 V @ t_rise >= 15 us/V`) and corrected QA's `TPS3840PL30DBVR` mis-citation (`R1Q-GPT-HW-01`).
2. **R1 (`R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json`)**:
   - Reconciled `R1Q-ME-CNT-01` (`+16/+12/+18/+14` headline vs `+20/+16/+22/+18` ledger) line-by-line while preserving formal `338`-FP anchor.
   - Front-loaded real in-stock MPN closures: `MMBT3904LP-7 -> Toshiba SSM3K15AMFV,L3F` (`SOT-723 0.55 mm MAX`, `-1` FP `R_U41_B`), `189k/49.3k/50.5k E192 -> 187k/49.9k/51.1k E96 RT0402 0.1%`, `15M -> 10M` existing BOM, `178k/200k -> real thin-film RT0402 0.1%` (NO thick-film `RE0201` auto-sub!), `BAS16LP-7` audited + drop-in `ROHM 1SS400CMT2R` (`SOD-923 0.40 mm MAX`), and `D_VDD_OR -> 2x existing RB521CM-30T2R` (`0.40 mm MAX` freeing `3.92 mm²` in `Z2`).
   - **Proved exact global geometric lower-bound infeasibility on frozen 183-FP PCB1** (`0.10 mm` MER + exhaustive branch-and-bound): `F.Cu Front` has `0` WSON slots; `Opt2 Z2` has `0` tall slots; `Opt1 Z2` has exactly `2` pockets (`U15/U18`), packing at most `2/4` (`RA`) or `2/3` (`RB`), and even stripping ALL existing `0201`s leaves a single `2.9x7.2 mm` strip fitting at most `2` WSONs (`floor(7.2/2.5)=2`).
3. **R2 (`R2_AFFECTED_REGRESSIONS_AND_JOINT_FEASIBILITY_MATRIX.json`)**:
   - Verified affected `P02-C2`, `P03`, and `520 ms` integrated energy-ledger regressions in native `ngspice-42` (`rc=0`, residual `< 0.1 uJ`).
   - Assembled same-version 4-group Joint Feasibility Matrix with strict 3-layer separation (`MODEL / MANUFACTURER / PHYSICAL-COMMERCIAL`), honestly preserving PCB1 geometry FAIL, Low-OD `BLOCKED`, QTY=1 `<= ¥3,000` FAIL (`¥3,285.42..¥3,368.60`, `RFQ 0/5`), and `M09 FAIL / T02 OPEN`.

## Reproducibility
Run `python run_all_ic01_r1r_verify.py` to verify all JSON ledgers, exact PCB1 geometry proofs, and manifest integrity.
"""
    open(os.path.join(ROOT, "README.md"), "w", encoding="utf-8").write(readme)

    # 6. MANIFEST.json (strictly excludes MANIFEST.json & SHA256SUMS.txt!)
    clean_pycache()
    files = []
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in sorted(dns) if d != "__pycache__"]
        for fn in sorted(fns):
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            if rel in ("MANIFEST.json", "SHA256SUMS.txt"):
                continue
            sz = os.path.getsize(full)
            assert sz > 0, f"Empty file detected: {rel}"
            files.append({"path": rel, "bytes": sz, "sha256": sha256_file(full)})

    manifest = {
        "schema_version": "ZYD_HALO_DELIVERY_MANIFEST_v1.0",
        "task_id": "IC01-R1-R-00",
        "window": "ZYD-HALO-00-MASTER",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "self_reference_exclusion_rule": "Excludes MANIFEST.json and post-generated SHA256SUMS.txt; external .zip.sha256 is NEVER placed inside ZIP.",
        "file_count": len(files),
        "total_bytes": sum(x["bytes"] for x in files),
        "files": files
    }
    open(os.path.join(ROOT, "MANIFEST.json"), "w", encoding="utf-8").write(json.dumps(manifest, indent=2, ensure_ascii=False))

    # 7. SHA256SUMS.txt (covers EVERY file in ROOT except SHA256SUMS.txt itself!)
    sha_lines = []
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in sorted(dns) if d != "__pycache__"]
        for fn in sorted(fns):
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            if rel == "SHA256SUMS.txt":
                continue
            sha_lines.append(f"{sha256_file(full)}  {rel}")
    sha_lines.sort(key=lambda s: s.split("  ", 1)[1])
    open(os.path.join(ROOT, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(sha_lines) + "\n")

    print(f"Built deliverables cleanly: MANIFEST={len(files)} files, SHA256SUMS={len(sha_lines)} entries (0 empty files, 0 __pycache__).")

if __name__ == "__main__":
    main()
