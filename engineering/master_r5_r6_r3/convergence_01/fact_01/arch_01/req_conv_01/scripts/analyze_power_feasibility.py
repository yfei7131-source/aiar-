#!/usr/bin/env python3
"""
IC01-CONV-03 | REQ-CONV-01 | A1: TB6 First-Principles Chronological Traceability
and Same-Boundary Analytical Power Feasibility Proof.

Contract Anchor: fb00989fd5a67d1a0d77a1944e51833000e89252
  research/INT-02/CR01-R5-R6-R3/IC01-CONV-03/REQ_CONV_01_CONTRACT_AND_PROMPT_QA.md
  (Blob 6554c20cd0123d53414d99b78c24963c50b77608)

Strict Governance:
  - ZERO new SPICE simulations; ZERO modification to historical gates/FAILs.
  - Standing gate remains unchanged: per-branch absolute peak strictly < 10 mA
    (does NOT auto-inherit historical reverse-only scope as current gate).
  - Every historical milestone verified live against immutable Git commit/path/blob.
  - Pure analytical proofs with exact dimensional accounting & boundary controls.
"""

import sys
sys.dont_write_bytecode = True

import datetime
import hashlib
import json
import math
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[5]
OUT_REQ_TRACE = ROOT / "REQ_TRACE.json"
OUT_POWER_FEAS = ROOT / "POWER_FEASIBILITY.json"


def git_rev_parse(spec: str) -> str:
    p = subprocess.run(["git", "-C", str(REPO), "rev-parse", spec], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"git rev-parse failed for {spec}: {p.stderr.decode('utf-8', errors='replace')}")
    return p.stdout.decode("utf-8").strip()


def git_show_line(commit: str, rel_path: str, line_no: int) -> tuple[str, str]:
    blob = git_rev_parse(f"{commit}:{rel_path}")
    p = subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{rel_path}"], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"git show failed for {commit}:{rel_path}")
    lines = p.stdout.decode("utf-8", errors="replace").splitlines()
    if line_no < 1 or line_no > len(lines):
        raise RuntimeError(f"Line {line_no} out of range ({len(lines)}) for {commit}:{rel_path}")
    return blob, lines[line_no - 1]


def build_req_trace() -> dict:
    # Chronological primary-source chain — EVERY quote verified live from immutable Git objects!
    raw_stages = [
        {
            "stage_id": "TB6-HIST-01",
            "date": "2026-12-03",
            "phase": "CR01-R5-R5 Task Registration (Earliest Verifiable TB6 Origin)",
            "commit": "8802da31628cbfcb9bd11da2c62ac26401c38256",
            "path": "research/INT-02/CR01-R5-R5/TASK.md",
            "line_no": 9,
            "measurement_node": "UNKNOWN_IN_TASK_MD (inherited R5-R4 SPICE branch ideal-diode current node)",
            "current_direction": "REVERSE_UNIDIRECTIONAL (reverse turn-off transient + reverse charge)",
            "abs_or_unidirectional": "UNIDIRECTIONAL_REVERSE_MAGNITUDE",
            "trigger_event": "R5-R4 inherited TB6 reverse-current transient stimulus",
            "time_window": "UNKNOWN_IN_TASK_MD (inherited from R5-R4 SPICE fixture)",
            "steady_or_transient": "TRANSIENT_TURN_OFF",
            "sampling_bw_uncertainty": "UNKNOWN (SPICE behavioral transient only; no physical probe/BW/uncertainty defined)",
            "per_branch_or_sum": "PER_BRANCH (single-branch / 4-branch ideal-diode turn-off)",
            "operating_condition_and_limit": "Reverse peak <= 100 mA AND reverse charge <= 0.2 uC (historical failure observed: 254.70 mA & 1.043 uC)",
        },
        {
            "stage_id": "TB6-HIST-02",
            "date": "2026-12-04",
            "phase": "R6-R3 Power Rectification Engineering Model & Report",
            "commit": "cd3015648d24e9dcad156cdf813907c7d0162c7d",
            "path": "engineering/master_r5_r6_r3/b_power_spice/POWER_RECTIFICATION_REPORT_R6R3.md",
            "line_no": 32,
            "measurement_node": "Branch battery/Q_rev ideal-diode current (i_rev_pk per branch RB/LB/RR/LR)",
            "current_direction": "REVERSE_UNIDIRECTIONAL (negative signed current into cell)",
            "abs_or_unidirectional": "UNIDIRECTIONAL_REVERSE_SIGNED",
            "trigger_event": "Fast reverse transient turn-off (TB6-ALL4 with +5/+10 mV comparator V_OS)",
            "time_window": "Transient reversal turn-off window (step 0.20 us -> 0.10 us convergence check)",
            "steady_or_transient": "TRANSIENT_TURN_OFF",
            "sampling_bw_uncertainty": "SPICE transient max step 0.10-0.20 us; physical probe/BW/uncertainty UNKNOWN",
            "per_branch_or_sum": "PER_BRANCH (RB=-16.55 mA, LB=-22.79 mA, RR/LR=-17.63 mA)",
            "operating_condition_and_limit": "Historical <= 100 mA & <= 0.2 uC PASS (q_rev=0.00761 uC)",
        },
        {
            "stage_id": "TB6-HIST-03",
            "date": "2026-12-07",
            "phase": "IC01-R1-H H00-B H05 Study — First Appearance of 10 mA Limit",
            "commit": "cd3015648d24e9dcad156cdf813907c7d0162c7d",
            "path": "engineering/master_r5_r6_r3/ic01_r1h_closure/H00B_U505F_DIVIDER_CLOSURE_STUDY.json",
            "line_no": 164,
            "measurement_node": "Ideal-diode branch current during fast-step reversal",
            "current_direction": "REVERSE_UNIDIRECTIONAL ('fast-step reversal peak improves to -1.676 mA (<< 10 mA limit)')",
            "abs_or_unidirectional": "UNIDIRECTIONAL_REVERSE_MAGNITUDE",
            "trigger_event": "Fast-step bus voltage reversal (H05 dynamic divider RC study)",
            "time_window": "Fast-step reversal transient window",
            "steady_or_transient": "TRANSIENT_REVERSE_STEP",
            "sampling_bw_uncertainty": "SPICE simulation only; physical probe/BW/uncertainty UNKNOWN",
            "per_branch_or_sum": "PER_BRANCH",
            "operating_condition_and_limit": "Fast-step reversal peak magnitude < 10 mA (tightened from historical 100 mA by 10x; NO separate standalone cell-vendor SOA derivation documented -> origin of 10 mA tightening is H00-B H05 engineering benchmark)",
        },
        {
            "stage_id": "TB6-HIST-04",
            "date": "2026-12-07",
            "phase": "IC01-R1-J Central Task Plan — Formal Inheritance of <10 mA Reverse Peak",
            "commit": "2e23ce71136ff28bb63dc09e482a18410ae4c851",
            "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-J/TASK_PLAN_AND_PROMPTS.md",
            "line_no": 16,
            "measurement_node": "Four ideal-diode branches (U15/U18/U31/U34)",
            "current_direction": "REVERSE_UNIDIRECTIONAL ('快速反向峰值绝对值<10mA（继承H00-B H05判据）')",
            "abs_or_unidirectional": "ABS_OF_REVERSE_PEAK_ONLY (|I_rev_peak| < 10 mA)",
            "trigger_event": "Dynamic reverse-voltage transient & -15 mV steady reverse blocking",
            "time_window": "Dynamic reverse transient window (steady reverse separately gated at -15 mV)",
            "steady_or_transient": "TRANSIENT_REVERSE_PEAK (distinct from -15 mV steady reverse blocking)",
            "sampling_bw_uncertainty": "UNKNOWN for physical bench; SPICE model only",
            "per_branch_or_sum": "PER_BRANCH (all 4 branches U15/U18/U31/U34)",
            "operating_condition_and_limit": "Fast reverse peak absolute value < 10 mA; steady reverse blocking at -15 mV; charge cannot substitute for peak",
        },
        {
            "stage_id": "TB6-HIST-05",
            "date": "2026-12-07",
            "phase": "IC01-R1-K Central Task Plan — Explicit TB6 Binding to Reverse Peak <10 mA",
            "commit": "743c3883c7eece845107400c30b06608f5452cda",
            "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-K/TASK_PLAN_AND_PROMPTS.md",
            "line_no": 12,
            "measurement_node": "Four battery branches (RB/RR/LB/LR)",
            "current_direction": "REVERSE_UNIDIRECTIONAL ('Option C TB6四支路反向峰值最差76.5398mA，保持绝对值<10mA')",
            "abs_or_unidirectional": "ABS_OF_REVERSE_PEAK_ONLY",
            "trigger_event": "Option C dynamic reverse transient (TB6)",
            "time_window": "Dynamic reverse transient window (R1-K later added R1K-HW-WINDOW-01 boundary audit)",
            "steady_or_transient": "TRANSIENT_REVERSE_PEAK",
            "sampling_bw_uncertainty": "SPICE only; physical probe/BW/uncertainty UNKNOWN",
            "per_branch_or_sum": "PER_BRANCH (all 4 branches; worst 76.5398 mA FAIL)",
            "operating_condition_and_limit": "Per-branch reverse peak magnitude < 10 mA (strictly no charge-for-peak substitution)",
        },
        {
            "stage_id": "TB6-HIST-06",
            "date": "2026-12-11",
            "phase": "IC01-R1-W/X Engineering Verdict Code (Reverse-Only Implementation)",
            "commit": "f0ac7309ec43d36bec79cb2855eaa23c5c39159f",
            "path": "engineering/master_r5_r6_r3/ic01_r1x_closure/scripts/run_x1_hw_shed_and_waveforms.py",
            "line_no": 727,
            "measurement_node": "Battery voltage source terminal current -i(V_rb/V_rr/V_lb/V_lr) in 4-cycle Pogo bounce",
            "current_direction": "REVERSE_UNIDIRECTIONAL (code computes max(0.0, -m['pk_*'] * 1000.0) < 10.0 while fwd_LR=661..713 mA reported separately)",
            "abs_or_unidirectional": "ABS_OF_REVERSE_ONLY_IN_CODE",
            "trigger_event": "4-cycle Pogo contact bounce (0.295..0.900 ms) & 50 mV/us bus surge",
            "time_window": "0.295 ms to 0.900 ms (bounce) / 0.295 ms to 0.380 ms (50 mV/us surge)",
            "steady_or_transient": "TRANSIENT_BOUNCE_AND_SURGE",
            "sampling_bw_uncertainty": "SPICE 25 ns (bounce) / 10 ns (surge) max step; no physical probe/BW",
            "per_branch_or_sum": "PER_BRANCH (max of RB/RR/LB/LR)",
            "operating_condition_and_limit": "Reverse magnitude < 10.0 mA per branch (forward steady 38.1 mA CL & bounce forward inrush tracked separately)",
        },
        {
            "stage_id": "TB6-HIST-07",
            "date": "2026-12-11",
            "phase": "IC01-R1-Y Central Contract — Summary Text Drops '反向' Qualifier",
            "commit": "95d4b341e091c31ddc45ce35d80e5cfa8e9bc463",
            "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-Y/TASK_PLAN_AND_PROMPTS.md",
            "line_no": 5,
            "measurement_node": "Unspecified in compressed summary sentence ('TB6每支路峰值绝对值严格<10mA')",
            "current_direction": "AMBIGUOUS_UNQUALIFIED_IN_TEXT (word '反向' omitted in compressed summary constraint)",
            "abs_or_unidirectional": "UNQUALIFIED_ABSOLUTE_PEAK_IN_TEXT (|I_branch| < 10 mA if read literally)",
            "trigger_event": "Unspecified in summary line (inherits standing constraints)",
            "time_window": "Unspecified in summary line (UNKNOWN whether hot-plug/reverse transient only or all-time)",
            "steady_or_transient": "UNSPECIFIED_IN_SUMMARY_TEXT",
            "sampling_bw_uncertainty": "UNKNOWN",
            "per_branch_or_sum": "PER_BRANCH",
            "operating_condition_and_limit": "Strict < 10 mA per-branch peak absolute value (literally unqualified as to direction or window)",
        },
        {
            "stage_id": "TB6-HIST-08",
            "date": "2026-12-12",
            "phase": "IC01-R1-Z Engineering Dual-Report & 16/16 All-Direction Failures",
            "commit": "d1cd3a86388016a6d096040155975e49e383674a",
            "path": "engineering/master_r5_r6_r3/ic01_r1z_closure/Z1_ENERGY_AND_SAFETY_FEASIBILITY.json",
            "line_no": 272,
            "measurement_node": "Four branch battery terminals in Y1-19/20 4-closure bounce (0.295..0.900 ms, dt<=5 ns)",
            "current_direction": "DUAL_REPORTED: TB6_reverse_only (<=2.817775 mA PASS) vs absolute_all_direction_lt10 (16/16 FAIL; max fwd 1742.94 mA)",
            "abs_or_unidirectional": "EXPLICIT_SPLIT_REVERSE_VS_ALL_DIRECTION_ABS",
            "trigger_event": "4-closure Pogo bounce (60 C, 3.2/3.35/3.80/4.35 V, C_LOC=1.0/1.5 uF, 600 ns, 10 nH)",
            "time_window": "0.295 ms to 0.900 ms (dt_max=5 ns)",
            "steady_or_transient": "TRANSIENT_4_CLOSURE_BOUNCE",
            "sampling_bw_uncertainty": "SPICE dt_max=5 ns; physical probe/BW/uncertainty UNKNOWN",
            "per_branch_or_sum": "PER_BRANCH (4 branches x 4 cases = 16 branch evaluations -> 16/16 FAIL under all-direction abs <10 mA)",
            "operating_condition_and_limit": "Explicitly flags conflict between historical reverse-only and unqualified absolute current; no absolute sign-off",
        },
        {
            "stage_id": "TB6-HIST-09",
            "date": "2026-12-12",
            "phase": "IC01-R1-Z Central Review — Registration of R1Z-GPT-04 P0 & Retention of Strict Absolute Peak",
            "commit": "fb00989fd5a67d1a0d77a1944e51833000e89252",
            "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-Z/CENTRAL_REVIEW.md",
            "line_no": 9,
            "measurement_node": "Per-branch (exact physical node & time window not yet formally bound in central spec)",
            "current_direction": "BIDIRECTIONAL_ABSOLUTE_ENFORCED_PENDING_CLARIFICATION ('R1Z-GPT-04 P0审查→R-B：TB6绝对峰值与反向子判据混淆')",
            "abs_or_unidirectional": "BIDIRECTIONAL_ABSOLUTE_STRICT_LT_10MA (standing gate line 11)",
            "trigger_event": "All evaluated events (not yet narrowed by owner ruling)",
            "time_window": "Not narrowed (standing text unqualified)",
            "steady_or_transient": "UNSPECIFIED_PENDING_OWNER_RULING",
            "sampling_bw_uncertainty": "UNKNOWN",
            "per_branch_or_sum": "PER_BRANCH",
            "operating_condition_and_limit": "Retains 'TB6每支路绝对峰值严格<10mA' without auto-reverting to reverse-only",
        },
        {
            "stage_id": "TB6-HIST-10",
            "date": "2026-12-12",
            "phase": "IC01-CONV-02 Central Review (DEC-175) — Current Authoritative Standing Ruling",
            "commit": "fb00989fd5a67d1a0d77a1944e51833000e89252",
            "path": "research/INT-02/CR01-R5-R6-R3/IC01-CONV-02/CENTRAL_REVIEW.md",
            "line_no": 8,
            "measurement_node": "Per-branch (authorizes REQ-CONV-01 to trace hot-plug node, window, direction, approval chain, normal supply & cell SOA)",
            "current_direction": "BIDIRECTIONAL_ABSOLUTE_RETAINED_AS_CURRENT_GATE ('保留每支路绝对峰值严格<10mA，历史16/16失败')",
            "abs_or_unidirectional": "BIDIRECTIONAL_ABSOLUTE_STRICT_LT_10MA (strict <, NOT <=)",
            "trigger_event": "Un-narrowed pending DEC-175 investigation & future owner ruling",
            "time_window": "Un-narrowed (explicitly listed as pending verification in DEC-175)",
            "steady_or_transient": "BOTH_UNDER_INVESTIGATION (notes conditional <128/64 mW continuous bound if applied to continuous supply)",
            "sampling_bw_uncertainty": "UNKNOWN (physical test measurement definition required)",
            "per_branch_or_sum": "PER_BRANCH (explicitly notes 1742.94 mA fwd & 2.817775 mA rev are distinct branch/case model statistics)",
            "operating_condition_and_limit": "Standing gate: per-branch |I_peak| < 10.0 mA strictly retained; owner approval required for any semantic/scope clarification",
        },
    ]

    chain = []
    for st in raw_stages:
        blob, verbatim = git_show_line(st["commit"], st["path"], st["line_no"])
        item = dict(st)
        item["blob"] = blob
        item["verbatim_quote"] = verbatim.strip()
        chain.append(item)

    req_trace = {
        "document_id": "IC01_CONV_03_REQ_CONV_01_REQ_TRACE",
        "task_id": "IC01-CONV-03 / REQ-CONV-01",
        "decision_ref": "DEC-175, DEC-178",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "standing_gate_unchanged": {
            "current_binding_gate": "Per-branch absolute peak current strictly < 10.0 mA (strict inequality '<', NOT '<=')",
            "historical_reverse_only_auto_inherited": False,
            "historical_16_of_16_z1_failures_retained": True,
            "m09_fail_and_t02_open_retained": True,
            "modified_or_relaxed_by_this_study": False,
        },
        "chronological_approval_chain": chain,
        "key_provenance_findings": {
            "earliest_verifiable_tb6": "2026-12-03 commit 8802da31 (CR01-R5-R5/TASK.md:9): reverse-current transient turn-off with <=100 mA peak & <=0.2 uC charge (pre-R5-R5 original R5-R4 author/owner sign-off doc NOT in current repo -> pre-2026-12-03 root origin is UNKNOWN).",
            "origin_of_10mA_number": "2026-12-07 commit cd301564 (H00B_U505F_DIVIDER_CLOSURE_STUDY.json:164) benchmarked fast-step reversal peak (-1.676 mA << 10 mA limit), formally adopted by Central in 2e23ce71 (IC01-R1-J/TASK_PLAN_AND_PROMPTS.md:16) as '快速反向峰值绝对值<10mA（继承H00-B H05判据）'. No cell-manufacturer datasheet derivation of 10 mA exists in the repo (WAIT_EVIDENCE).",
            "exact_text_drift_point": "2026-12-11 commit 95d4b341 (IC01-R1-Y/TASK_PLAN_AND_PROMPTS.md:5) compressed '快速反向峰值绝对值<10mA' to 'TB6每支路峰值绝对值严格<10mA' (omitting '反向'). R1-Z (d1cd3a86) exposed the 16/16 forward-inrush failure under literal bidirectional reading; Central registered R1Z-GPT-04 P0 and preserved the strict bidirectional wording pending owner clarification (DEC-175).",
            "unverified_gaps_marked_unknown": [
                "Pre-2026-12-03 R5-R4 original TB6 authoring rationale and physical test-bench probe/bandwidth/uncertainty definition: UNKNOWN.",
                "Whether the 10 mA threshold has any independent cell-vendor reverse-charge/pulse-current datasheet basis for LP400718 / GRP220535 / GRP220550: UNKNOWN / WAIT_EVIDENCE (RFQ 0/5).",
                "Whether owner intends TB6 to govern (a) reverse-only blocking transient, (b) hot-plug/fault window only, or (c) all-time bidirectional branch current: WAIT_APPROVAL.",
            ],
        },
        "mutually_exclusive_interpretations": [
            {
                "id": "INT-H1",
                "interpretation": "TB6 governs REVERSE (backfeed-into-cell) transient peak magnitude only: |I_rev_peak| < 10.0 mA during bus surge / hot-plug / bounce / reverse-bias events; forward steady/pulse currents are governed separately by current-limit (38.1/58.1 mA) and cell/contact/MOSFET pulse SOA.",
                "supporting_evidence": [
                    "TB6-HIST-01..06 (8802da31, cd301564, 2e23ce71, 743c3883, f0ac7309) unanimously define TB6 as reverse-current turn-off / '快速反向峰值绝对值<10mA'.",
                    "Compatible with continuous 4-cell/2-cell power delivery (334.6 / 205.8 mW) and existing 38.1 mA / 58.1 mA hardware current-limit architecture.",
                ],
                "refuting_or_blocking_evidence": [
                    "NOT currently authorized: R1-Y/Z/CONV-02 standing text says '每支路绝对峰值严格<10mA' without '反向' qualifier (DEC-175).",
                    "Does NOT by itself prove forward Pogo inrush (59..1742.94 mA) or 38.1 mA steady discharge is safe for PACK-142/149 cells — forward cell pulse SOA & DCIR remain strictly BLOCKED (RFQ 0/5)!",
                ],
                "status": "WAIT_APPROVAL_AND_WAIT_EVIDENCE (cannot be self-adopted)",
            },
            {
                "id": "INT-H2",
                "interpretation": "TB6 governs ALL-DIRECTION, ALL-TIME per-branch absolute current peak: |I_branch(t)| < 10.0 mA across normal discharge, charging, hot-plug, bounce, and fault.",
                "supporting_evidence": [
                    "Literal reading of standing text in R1-Y L5, R1-Z L11, CONV-02 DEC-175 ('每支路绝对峰值严格<10mA').",
                    "Zero risk of silently hiding large forward inrush peaks (up to 1742.94 mA in Z1) behind a reverse-only pass.",
                ],
                "refuting_or_blocking_evidence": [
                    "Mathematically incompatible with continuous passive battery power >= 128 mW (4 cells @ <=3.2 V) or >= 64 mW (2 cells @ <=3.2 V) — see POWER_FEASIBILITY.json exact proof.",
                    "Incompatible with existing BQ25170 charging currents (15.7–20.0 mA nominal > 10 mA) and all archived power profiles (334.6 / 205.8 mW) and Z1 bounce (16/16 FAIL).",
                ],
                "status": "CURRENT_STANDING_GATE_CONFLICTS_WITH_CONTINUOUS_POWER_AND_CHARGING (CONFLICT / WAIT_APPROVAL)",
            },
            {
                "id": "INT-H3",
                "interpretation": "TB6 governs ONLY a bounded fault/hot-plug/de-energized isolation window (NOT continuous normal discharge/charging), requiring |I_branch| < 10 mA in both directions during that specific window.",
                "supporting_evidence": [
                    "Eliminates contradiction with continuous 128/64 mW supply while restricting hot-plug contact arcing.",
                ],
                "refuting_or_blocking_evidence": [
                    "No primary historical document defines a bidirectional <10 mA hot-plug-only window; even during hot-plug closure, charging a discharged local capacitor C_LOC from a 4.35 V cell produces 59–1743 mA forward inrush unless series pre-charge impedance >= ~115 ohm is inserted (which would add >4.4 V drop at 38 mA!).",
                ],
                "status": "NO_PRIMARY_SOURCE_AND_HIGH_IMPEDANCE_CONFLICT (UNKNOWN / WAIT_APPROVAL)",
            },
        ],
        "minimal_clarification_proposal_for_owner": {
            "approval_status": "WAIT_APPROVAL",
            "proposed_split_for_owner_ruling_ONLY": [
                "1. Separate Reverse Blocking Gate (TB6-REV): explicit node (battery terminal / cell tab), direction (reverse into cell only), window (steady -15 mV + dynamic surge/hot-plug/bounce), bandwidth/probe spec, and limit (e.g., <10 mA pending vendor reverse-charge tolerance confirmation).",
                "2. Separate Forward Steady & Pulse SOA Gate (TB6-FWD-SOA): explicit node (cell terminal & Pogo contact), separate continuous limit (governed by 1C/2C & BQ25170 ISET) and sub-ms / 3-10 ms / 50-200 ms forward pulse limits (peak, I^2*t, charge, droop) anchored strictly to signed Grepow & LP400718 manufacturer SOA curves (currently WAIT_EVIDENCE).",
                "3. Keep standing gate UNCHANGED and M09/T02/Z1 16-of-16 FAIL intact until owner signs a formal DEC ruling.",
            ],
        },
    }
    OUT_REQ_TRACE.write_text(json.dumps(req_trace, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return req_trace


def build_power_feasibility() -> dict:
    """
    Pure analytical recalculation & conditional necessity inequalities.
    ZERO SPICE runs! Uses exact fixed numbers from Z0/Z1/Y1/ARCH-01.
    """
    I_limit_mA = 10.0  # strict < 10.0 mA per branch
    # 1. Exact conditional inequality grid: P_term = sum_{i=1..N} V_i * I_i < N * V_max * 10 mA
    voltage_grid_V = [3.0, 3.2, 3.7, 4.2, 4.35]
    branch_counts = [4, 3, 2, 1]
    inequality_table = []
    for n in branch_counts:
        for vmax in voltage_grid_V:
            p_upper_mW = round(n * vmax * I_limit_mA, 4)
            inequality_table.append({
                "active_branches_N": n,
                "terminal_voltage_upper_bound_V": vmax,
                "per_branch_strict_current_bound_mA": I_limit_mA,
                "strict_terminal_power_upper_bound_mW": p_upper_mW,
                "inequality_statement": f"If all N={n} active branches satisfy 0 <= V_i <= {vmax:.2f} V and |I_i| < 10.0 mA (no other sustained power source), then P_term = sum(V_i*I_i) < {p_upper_mW:.2f} mW strictly.",
            })

    # 2. Exact comparison against archived fixed terminal powers (Z0 / ARCH-01 / DEC-175)
    archived_refs = [
        {"ref_id": "OD_y1_02_pre_4cell", "variant": "OD-367", "Z0_case": "y1_02_od_b170_155mW_step4ms_ctrl", "state": "pre_fault_4cell", "N": 4, "V_ocv_V": 3.20, "archived_P_term_mW": 334.5984, "archived_P_ideal_src_mW": 337.6296, "archived_P_useful_mW": 295.3644, "includes_legacy_optical_dummy_mW": 35.0},
        {"ref_id": "OD_y1_02_post_2cell", "variant": "OD-367", "Z0_case": "y1_02_od_b170_155mW_step4ms_ctrl", "state": "post_fault_2cell", "N": 2, "V_ocv_V": 3.20, "archived_P_term_mW": 205.7850, "archived_P_ideal_src_mW": None, "archived_P_useful_mW": 170.0, "includes_legacy_optical_dummy_mW": 1.0},
        {"ref_id": "PP_y1_03_pre_4cell", "variant": "PP-363", "Z0_case": "y1_03_pp_b170_155mW_step4ms_ctrl", "state": "pre_fault_4cell", "N": 4, "V_ocv_V": 3.20, "archived_P_term_mW": 334.5984, "archived_P_ideal_src_mW": 337.6296, "archived_P_useful_mW": 295.3644, "includes_legacy_optical_dummy_mW": 35.0},
        {"ref_id": "PP_y1_03_post_2cell", "variant": "PP-363", "Z0_case": "y1_03_pp_b170_155mW_step4ms_ctrl", "state": "post_fault_2cell", "N": 2, "V_ocv_V": 3.20, "archived_P_term_mW": 205.6960, "archived_P_ideal_src_mW": None, "archived_P_useful_mW": 170.0, "includes_legacy_optical_dummy_mW": 1.0},
    ]
    same_boundary_checks = []
    for ref in archived_refs:
        p_strict_upper = ref["N"] * ref["V_ocv_V"] * I_limit_mA  # 128.0 mW (N=4) / 64.0 mW (N=2)
        min_max_branch_mA = ref["archived_P_term_mW"] / (ref["N"] * ref["V_ocv_V"])
        # Even if terminal voltage were at 4.35V nominal max OCV (upper bound across entire SOC!)
        p_upper_4p35 = ref["N"] * 4.35 * I_limit_mA  # 174.0 mW (N=4) / 87.0 mW (N=2)
        min_max_branch_4p35_mA = ref["archived_P_term_mW"] / (ref["N"] * 4.35)
        same_boundary_checks.append({
            **ref,
            "strict_upper_at_3p20V_mW": round(p_strict_upper, 4),
            "excess_ratio_at_3p20V": round(ref["archived_P_term_mW"] / p_strict_upper, 4),
            "at_least_one_branch_I_lower_bound_3p20V_mA": round(min_max_branch_mA, 4),
            "compatible_at_3p20V_same_boundary": ref["archived_P_term_mW"] < p_strict_upper,
            "strict_upper_even_at_4p35V_mW": round(p_upper_4p35, 4),
            "at_least_one_branch_I_lower_bound_4p35V_mA": round(min_max_branch_4p35_mA, 4),
            "compatible_even_at_4p35V_same_boundary": ref["archived_P_term_mW"] < p_upper_4p35,
            "proof_note": "By pigeonhole principle on P_term = sum(V_i*I_i) with V_i <= V_ocv (passive discharge, no external source): max_i(I_i) >= P_term / (N * V_ocv). Holds without assuming equal current sharing!",
        })

    # 3. Capacitor storage & transient energy bridge bound (exact 264.0 uF bus + 22 uF 3V3)
    c_bus_uF = 264.0
    v_start = 3.15
    v_min_allow = 3.00
    delta_e_bus_uJ = 0.5 * (c_bus_uF * 1e-6) * (v_start**2 - v_min_allow**2) * 1e6  # uJ
    # Time that 264 uF can bridge a power deficit (P_deficit = 334.6 - 128.0 = 206.6 mW -> dt = dE / P_def)
    p_def_4c_mW = 334.5984 - 128.0
    p_def_2c_mW = 205.7850 - 64.0
    t_bridge_4c_ms = delta_e_bus_uJ / (p_def_4c_mW * 1e3) * 1e3  # uJ / mW = ms
    t_bridge_2c_ms = delta_e_bus_uJ / (p_def_2c_mW * 1e3) * 1e3

    # 4. A0 Display-Less vs Legacy Optical Dummy Load (DO NOT pre-deduct unverified savings!)
    # In Y1/Z0 models, B_opt drew 35 mW pre-fault (34 mW active + 1 mW idle) on VSYS.
    # A0 has NO display, so real A0 optical draw is 0 mW, BUT actual real-world A0 ESP32-S3/audio/camera
    # power has NOT been bench-measured (UNKNOWN). Even IF one hypothetically subtracted 35 mW from 334.5984 mW:
    # 334.5984 - 35.0 = 299.5984 mW >> 128.0 mW (still 2.34x above 128 mW)!
    p_hypo_no_opt_mW = round(334.5984 - 35.0, 4)

    # 5. Measurement node separation & dimensional controls
    node_alignment = [
        {"node": "Cell_Terminal (V_cell_term, I_cell_term)", "relationship": "Inside pack/tab before R_shunt & MOSFETs; P_term = sum(V_cell_term * I_cell_term) <= P_ideal_OCV - sum(I^2 * R_cell_DCIR)."},
        {"node": "Switch_Branch (I_shunt / Q_lim / Q_rev)", "relationship": "Differs from Cell_Terminal by branch IC quiescent currents (~171 uA/branch for SGM8199+TLV9041+dividers)."},
        {"node": "Pogo_Contact (J_POGO_R/L pin 2 & 3)", "relationship": "Carries ONLY removable tail branch (RR or LR), NOT base cells (RB/LB); contact resistance <= 50 mOhm spec (unverified) & bounce microsecond inrush up to 1742.94 mA in Z1 model."},
        {"node": "VSYS_Bus (vbus, C_bus=264 uF)", "relationship": "Post-OR-ing sum of 4 branches + C_bus displacement current (I_bus = sum(I_br) - C_bus*dV/dt). Cannot uniquely resolve per-branch current!"},
        {"node": "3V3_Direct_Load (B_l3) vs U4_Output vs 1V8_Load (B_l1)", "relationship": "In Route B (LP5907 LDO), U4 3V3 buck output supplies BOTH B_l3 (155 mW) AND U5 LDO input (35 mW + 25.36 mW LDO loss = 60.36 mW; total U4 out ~215.4 mW). Never double-count 1V8!"},
    ]

    # 6. Independent cell SOA / DCIR / protection / thermal boundaries (strictly separated from TB6!)
    cell_and_thermal_bounds = {
        "PACK_142_base_LP400718": {"nominal_mAh": 40.0, "nominal_V": 4.20, "catalog_C_rate": "1C (40 mA) — UNVERIFIED catalog only", "hardware_CL_nom_mA": 38.1, "vendor_pulse_SOA_and_DCIR": "WAIT_EVIDENCE (RFQ-02 WAIT_SEND)"},
        "PACK_142_tail_GRP220535": {"nominal_mAh": 31.0, "nominal_V": 4.35, "catalog_C_rate": "2C (62 mA) — UNVERIFIED catalog only", "hardware_CL_nom_mA": 58.1, "vendor_pulse_SOA_and_DCIR": "WAIT_EVIDENCE (RFQ-01 WAIT_SEND)"},
        "PACK_149_alt_GRP220550": {"nominal_mAh": 47.0, "nominal_V": 4.35, "catalog_C_rate": "2C (94 mA) — UNVERIFIED catalog only", "slot_mismatch_note": "1 base + 3 HV cells conflicts with 2+2 board slots (see INTERFACE_CONVERGENCE.json)", "vendor_pulse_SOA_and_DCIR": "WAIT_EVIDENCE (RFQ-01 WAIT_SEND)"},
        "thermal_gate_G26": "Skin contact temperature <= 41.0 C (unchanged; physical thermal bench EVT BLOCKED)",
        "independent_protection_BQ2970x": "PCB1:U9/PCB2:U24 (BQ29700DSER, 4.20V class) & PCB1:U10/PCB2:U25 (BQ29703DSER, 4.35V class) — exact OVP/UVP/OCD thresholds & coordination with internal cell PCM remain WAIT_EVIDENCE",
        "required_vendor_and_bench_measurement_definition": {
            "DCIR_matrix_required": "SOC [100, 50, 20, 5]% x Temp [0, 25, 45, 60] C x [fresh, aged] incl. PCM & tab resistance",
            "pulse_SOA_windows_required": "Sub-ms Pogo bounce (peak, I^2*t, charge, 4x closures) + 3-10 ms + 50-200 ms + reverse-current tolerance",
            "bench_measurement_definition_required": "Exact sense node (tab vs shunt), probe bandwidth (>= 20 MHz for sub-ms bounce vs <= 100 kHz for steady), sampling rate (>= 100 MS/s for bounce), calibration uncertainty, and separate pass/fail criteria for reverse vs forward.",
        },
    }

    out = {
        "document_id": "IC01_CONV_03_REQ_CONV_01_POWER_FEASIBILITY",
        "task_id": "IC01-CONV-03 / REQ-CONV-01",
        "decision_ref": "DEC-175, DEC-178",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "method": "PURE_ANALYTICAL_RECALCULATION_ZERO_NEW_SPICE",
        "standing_gate_statement": "Retains per-branch |I_peak| < 10.0 mA as current standing gate; proves conditional impossibility ONLY under the explicit same-boundary assumptions below; does NOT declare TB6 wrong if its approved scope excludes continuous normal discharge.",
        "conditional_theorem_same_boundary": {
            "assumptions": [
                "A1: Current gate |I_i(t)| < 10.0 mA applies to EVERY active battery branch i=1..N at the cell terminal during continuous discharge.",
                "A2: Passive battery discharge only (no USB VBUS or other external sustained energy source).",
                "A3: Terminal voltage satisfies 0 <= V_i(t) <= V_max (e.g., V_max = 3.20 V low-SOC OCV, noting actual V_term = OCV - I*R_DCIR <= OCV).",
            ],
            "necessary_inequality": "P_term(t) = sum_{i=1..N} V_i(t)*I_i(t) < N * V_max * 0.010 A (strict inequality)",
            "key_bounds_at_3p20V": {"N4_strict_upper_mW": 128.0, "N3_strict_upper_mW": 96.0, "N2_strict_upper_mW": 64.0, "N1_strict_upper_mW": 32.0},
            "full_voltage_branch_grid": inequality_table,
        },
        "recalculation_vs_archived_power_references": same_boundary_checks,
        "capacitor_storage_bridge_bound": {
            "C_bus_frozen_uF": c_bus_uF,
            "voltage_window_V": [v_start, v_min_allow],
            "usable_energy_delta_uJ": round(delta_e_bus_uJ, 4),
            "bridge_duration_against_4cell_deficit_206p6mW_ms": round(t_bridge_4c_ms, 4),
            "bridge_duration_against_2cell_deficit_141p8mW_ms": round(t_bridge_2c_ms, 4),
            "conclusion": f"The frozen 264 uF bus capacitor stores only {delta_e_bus_uJ:.2f} uJ between 3.15 V and 3.00 V — sufficient to bridge a 206.6 mW deficit for only {t_bridge_4c_ms:.3f} ms (4-cell) or {t_bridge_2c_ms:.3f} ms (2-cell), NOT sustained operation.",
        },
        "a0_displayless_vs_legacy_optical_dummy_load": {
            "legacy_model_optical_dummy_pre_mW": 35.0,
            "legacy_model_optical_dummy_post_mW": 1.0,
            "a0_real_display_load_mW": 0.0,
            "pre_deduction_prohibited_rule": "A0 has no display, so legacy 35 mW optical dummy load is NOT real A0 hardware; however, unmeasured real A0 ESP32-S3/audio/camera power is UNKNOWN and MUST NOT be pre-credited as verified savings.",
            "hypothetical_diagnostic_without_35mW_optical_mW": p_hypo_no_opt_mW,
            "still_exceeds_128mW_by_ratio": round(p_hypo_no_opt_mW / 128.0, 4),
            "diagnostic_conclusion": f"Even hypothetically removing the entire 35 mW legacy optical dummy load leaves {p_hypo_no_opt_mW:.4f} mW — still 2.34x above the strict 128.0 mW 4-cell boundary at 3.20 V!",
        },
        "measurement_node_alignment": node_alignment,
        "cell_soa_dcir_protection_and_thermal_bounds": cell_and_thermal_bounds,
    }
    OUT_POWER_FEAS.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return out


def main():
    rt = build_req_trace()
    pf = build_power_feasibility()
    print(f"[A1 DONE] REQ_TRACE stages={len(rt['chronological_approval_chain'])} (all Blobs verified live) | POWER_FEASIBILITY grid={len(pf['conditional_theorem_same_boundary']['full_voltage_branch_grid'])} | 4c_upper={pf['conditional_theorem_same_boundary']['key_bounds_at_3p20V']['N4_strict_upper_mW']}mW | 2c_upper={pf['conditional_theorem_same_boundary']['key_bounds_at_3p20V']['N2_strict_upper_mW']}mW | C_bus_dE={pf['capacitor_storage_bridge_bound']['usable_energy_delta_uJ']}uJ")


if __name__ == "__main__":
    main()
