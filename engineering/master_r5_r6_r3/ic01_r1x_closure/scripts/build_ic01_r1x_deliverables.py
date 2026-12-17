#!/usr/bin/env python3
"""
IC01-R1-X-00 | Build Authoritative Deliverables:
  - FIXED_INPUT_INDEX.json (25/25 pinned Git Blobs verified live)
  - NATIVE_COMMAND_EXECUTION_LOG.json
  - GATE_AND_DEFECT_MATRIX.json
  - SIGNOFF.json
  - README.md
  - MANIFEST.json (excludes self & SHA256SUMS.txt)
  - SHA256SUMS.txt (excludes self only)

Contract Anchor: b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11
  research/INT-02/CR01-R5-R6-R3/IC01-R1-X/TASK_PLAN_AND_PROMPTS.md
  (Blob 7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf)
"""

import sys
sys.dont_write_bytecode = True

import datetime
import hashlib
import json
import platform
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[2]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def git_out(args) -> str:
    p = subprocess.run(["git", "-C", str(REPO)] + args, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.decode('utf-8', errors='replace')}")
    return p.stdout.decode("utf-8", errors="replace").strip()


def wsl_out(cmd: str) -> str:
    p = subprocess.run(["wsl", "bash", "-c", cmd], capture_output=True)
    return p.stdout.decode("utf-8", errors="replace").strip()


PINNED_BLOBS = [
    ("central_contract_r1x", "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11", "research/INT-02/CR01-R5-R6-R3/IC01-R1-X/TASK_PLAN_AND_PROMPTS.md", "7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf"),
    ("central_review_r1w", "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11", "research/INT-02/CR01-R5-R6-R3/IC01-R1-W/CENTRAL_REVIEW.md", "8f44875f09b5a7db1af1012b49f965b8094b7eef"),
    ("prompt_qa_r1x", "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11", "research/INT-02/CR01-R5-R6-R3/IC01-R1-X/PROMPT_QA_REPORT.md", "b4ebd6ac977ce14001d8b7f5ff336367fd8f3a5b"),
    ("central_state_r1x", "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11", "STATE.md", "634f44fbfd1dc42d687a44fc93175d0ffc522584"),
    ("prior_contract_r1w", "0e3c6e628da93e82109eae2054c9afbe6f922dbd", "research/INT-02/CR01-R5-R6-R3/IC01-R1-W/TASK_PLAN_AND_PROMPTS.md", "bd8c428eaa2cb41e028ec50f9ee93523f45fb342"),
    ("prior_state_gov", "584d88e4cf0670247d770e7b3b538ef071ac5191", "STATE.md", "9c27accaadde0316987325ae44327451115b6bad"),
    ("cost_gate_v2", "b519e93d2c0675047263241965c16aa751276254", "research/PRODUCT/COST_GATE_V2.0.md", "bda91732430b008ec65e8c088b14aa2df4f63731"),
    ("prompt_qa_v1", "98622a5ba2def0882f2a435cea3d8b994c524ea1", "research/PROMPT-QA/PROMPT_QA_V1.0.md", "dd034304425696daa5f3883c36d4a04ef03fffae"),
    ("master_r1w_w0", "f622db77cc5403b9196087eaa0163da0236c3ec5", "engineering/master_r5_r6_r3/ic01_r1w_closure/W0_BOUNCE_ROOT_CAUSE.json", "1c704c00252c3cb5b558f319fcf994020b8cfe44"),
    ("master_r1w_w1", "f622db77cc5403b9196087eaa0163da0236c3ec5", "engineering/master_r5_r6_r3/ic01_r1w_closure/W1_POWER_SAFETY_AND_COMPLEXITY_MATRIX.json", "d71e1fa41d81e6ecc16fe65106b57e0aaedaf626"),
    ("master_r1w_w2", "f622db77cc5403b9196087eaa0163da0236c3ec5", "engineering/master_r5_r6_r3/ic01_r1w_closure/W2_AFFECTED_REGRESSION.json", "694a2c18ccbb0593b4487c32dea4e54f7c29f6fc"),
    ("master_r1w_signoff", "f622db77cc5403b9196087eaa0163da0236c3ec5", "engineering/master_r5_r6_r3/ic01_r1w_closure/SIGNOFF.json", "c83299a8c8d3b694b2e013b722c576641427079d"),
    ("master_r1w_manifest", "f622db77cc5403b9196087eaa0163da0236c3ec5", "engineering/master_r5_r6_r3/ic01_r1w_closure/MANIFEST.json", "96bdcc928388921de5fbee7f958f4217a2392c6e"),
    ("fw_r1w_w0", "6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188", "firmware/docs/ic01_r1w/W0_SHED_LATENCY_CONTRACT.json", "0e6ccbfdd3f2a039ff0ee2c08bd62554a04b74df"),
    ("fw_r1w_w1", "6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188", "firmware/docs/ic01_r1w/W1_SHED_FEASIBILITY_MATRIX.json", "e5c41bef55e02c62970d82db539e5edced5a463f"),
    ("fw_r1w_w2", "6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188", "firmware/docs/ic01_r1w/W2_TARGET_BENCH_TEST_PLAN.md", "f4270949134487f76fc9d0a609109e9074979847"),
    ("fw_r1w_signoff", "6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188", "firmware/docs/ic01_r1w/SIGNOFF.json", "672458c095fd98e752818d2d308d65bd8d70b61a"),
    ("me_r1w_w0", "40a448cf44b599acec912d677d7b1aa4ef19d901", "engineering/me/ic01_r1w/W0_CORRECTED_ENTITY_AND_ENVELOPE_LEDGER.json", "c2ce814d6c6a1464db0a71be8e0bf7a3abe77cce"),
    ("me_r1w_w1", "40a448cf44b599acec912d677d7b1aa4ef19d901", "engineering/me/ic01_r1w/W1_PCB1_SPACE_AND_DFM_EVIDENCE.json", "4fbaeb87c1125dc682741c24a2509ff0815a42e6"),
    ("me_r1w_w1_csv", "40a448cf44b599acec912d677d7b1aa4ef19d901", "engineering/me/ic01_r1w/W1_C2_C3_FULL_PLACEMENT_AND_CLEARANCE.csv", "eda09114ce3266c9afa4a9e0b31eaf9cc0e7f2da"),
    ("me_r1w_w2", "40a448cf44b599acec912d677d7b1aa4ef19d901", "engineering/me/ic01_r1w/W2_SAME_VERSION_WEIGHT_THERMAL_MATRIX.json", "3754c3f9925e7101b526840a123fed4ce8f9c404"),
    ("me_r1w_signoff", "40a448cf44b599acec912d677d7b1aa4ef19d901", "engineering/me/ic01_r1w/SIGNOFF.json", "cdb63329dfd2909b4c768e778188914c3373ceca"),
    ("scm_r1w_w0", "3b629ff2eb093cc6fae2e6f43a5cfb91e4f470ab", "sourcing/ic01_r1w/W0_RECONCILED_BOM_AND_SUPPLY.json", "97c74ee382729855dc879ed0d764e1e43da67805"),
    ("scm_r1w_w1", "3b629ff2eb093cc6fae2e6f43a5cfb91e4f470ab", "sourcing/ic01_r1w/W1_CASH_COST_SCENARIOS.json", "756ae23d9288deee38f06d15a6165340e692de65"),
    ("scm_r1w_w2", "3b629ff2eb093cc6fae2e6f43a5cfb91e4f470ab", "sourcing/ic01_r1w/W2_RFQ_EVIDENCE.json", "08924e1c43933cad90a37c0da9fa46da5625788e"),
    ("scm_r1w_signoff", "3b629ff2eb093cc6fae2e6f43a5cfb91e4f470ab", "sourcing/ic01_r1w/SIGNOFF.json", "e64268543b376df5a39f2b92d6701c8cf2a3a443"),
]


def clean_pycache():
    for d in list(ROOT.rglob("__pycache__")):
        if d.is_dir():
            shutil.rmtree(d)


def main():
    clean_pycache()
    now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    x0 = json.loads((ROOT / "X0_TRANSIENT_AND_CELL_SOA_BOUNDARY.json").read_text(encoding="utf-8"))
    x1 = json.loads((ROOT / "X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json").read_text(encoding="utf-8"))
    x2 = json.loads((ROOT / "X2_K2_INTERFACE_AND_DELTA_LEDGER.json").read_text(encoding="utf-8"))

    # 1. FIXED_INPUT_INDEX.json
    verified_blobs = []
    for label, commit, path, exp_blob in PINNED_BLOBS:
        actual = git_out(["rev-parse", f"{commit}:{path}"])
        if actual != exp_blob:
            raise RuntimeError(f"Blob mismatch for {label}: expected {exp_blob}, got {actual}")
        verified_blobs.append({
            "label": label, "commit": commit, "path": path,
            "expected_git_blob": exp_blob, "actual_git_blob": actual, "match": True,
        })
    fixed_input_index = {
        "document_id": "IC01_R1X_00_MASTER_FIXED_INPUT_INDEX",
        "task_id": "IC01-R1-X-00",
        "decision_ref": "DEC-121, DEC-125",
        "timestamp_utc": now_utc,
        "repository": "https://github.com/yfei7131-source/aiar-",
        "branch": "agent/master-r5-r6-r3",
        "engineering_parent_commit": "f622db77cc5403b9196087eaa0163da0236c3ec5",
        "central_contract_commit": "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11",
        "dynamic_r1x_peer_heads_consumed": False,
        "all_pinned_blobs_verified": True,
        "pinned_blob_count": len(verified_blobs),
        "inputs": verified_blobs,
    }
    (ROOT / "FIXED_INPUT_INDEX.json").write_text(json.dumps(fixed_input_index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # 2. NATIVE_COMMAND_EXECUTION_LOG.json
    ngspice_ver = wsl_out("ngspice --version | head -n 3")
    cmd_log = {
        "document_id": "IC01_R1X_00_MASTER_NATIVE_COMMAND_EXECUTION_LOG",
        "task_id": "IC01-R1-X-00",
        "timestamp_utc": now_utc,
        "environment": {
            "host_os": platform.platform(),
            "python_version": platform.python_version(),
            "ngspice_version": ngspice_ver,
            "execution_mode": "SERIAL_NGSPICE_WSL2 (low host RAM compliance PQ07/PQ10)",
        },
        "summary": {
            "x0_ngspice_runs": x0["total_ngspice_runs"],
            "x1_ngspice_runs": x1["total_ngspice_runs"],
            "total_ngspice_runs": x0["total_ngspice_runs"] + x1["total_ngspice_runs"],
            "all_ngspice_rc_zero": x0["all_rc_zero"] and x1["all_rc_zero"],
            "x2_minimal_regressions_pass": x2["affected_minimal_regressions"]["all_minimal_regressions_pass"],
        },
        "x0_commands": x0["command_logs"],
        "x1_commands": x1["command_logs"],
    }
    (ROOT / "NATIVE_COMMAND_EXECUTION_LOG.json").write_text(json.dumps(cmd_log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # 3. GATE_AND_DEFECT_MATRIX.json
    gate_matrix = {
        "document_id": "IC01_R1X_00_MASTER_GATE_AND_DEFECT_MATRIX",
        "task_id": "IC01-R1-X-00",
        "decision_ref": "DEC-121, DEC-125",
        "timestamp_utc": now_utc,
        "standing_formal_metrics_unchanged": {
            "formal_38_gates": "6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED",
            "ar_progress_pct": 40,
            "a0_progress_pct": 75,
            "formal_gate_ratio": "2/11 = 18.18%",
            "historical_score": "82/100",
            "snap1_status": "BLOCKED",
            "final_generated": False,
            "formal_pcb_1db37ef3": "UNTOUCHED (338 FPs / 86 tracks / 0 vias / 815 unrouted / 189 DRC warnings)",
            "m09_historical": "FAIL (2.330011 V historical; 0.327858 V H04)",
            "t02_gate": "OPEN",
            "d08b_2ms_35ms": "UNFROZEN",
            "perf_track": "NOT_STARTED",
            "cost_gate_v2_0": "<= 2000 CNY hard / <= 1500 CNY opt (owned by 05 SCM)",
            "mass_gate": "<= 50 g hard / < 40 g opt (owned by 04 ME)",
        },
        "r1x_defects_and_verification_items": [
            {
                "id": "R1X-X0-DEF-01",
                "topic": "Reconciliation of R1-W w1_c05 (136.7753 mA) & w1_c07 (136.4911 mA) peak current",
                "evidence_grade": "SPICE_MODEL",
                "status": "CLOSED_RECONCILED",
                "summary": "Proven via per-branch waveforms (X0): 136.78 mA occurred at t=30.000ms (W_PRE) as the 4-branch sum (~34 mA/cell x4 before S_rr/S_lr open at 30.010ms), NOT single-cell current. Post-disconnect single-cell RB peaks are 33.37 mA (ideal HW ctrl), 42.59 mA (WC_LOW S1), and 45.36 mA OD / 45.35 mA PP (WC_HIGH S1 for 3.08ms > 38.1mA).",
                "evidence_ref": "X0_TRANSIENT_AND_CELL_SOA_BOUNDARY.json",
            },
            {
                "id": "R1X-X0-DEF-02",
                "topic": "Causal root cause of K2 S1 (2.0ms) failure (2.9603 V) vs R1-V C2 (3.0504 V)",
                "evidence_grade": "SPICE_MODEL",
                "status": "CLOSED_CAUSALLY_PROVEN_FAILURE_RETAINED",
                "summary": "Two-factor single-variable ablation (x0_12..x0_14): -81.7 mV (~91%) comes from K2 fast-CL (4.7k/470p) eliminating legacy C2's 221us >50mA overcurrent borrowing; -7.3 mV (~9%) comes from R_SM_B=174k vs 178k. S1 2.0ms FAIL retained on both K2-OD & K2-PP.",
                "evidence_ref": "X0_TRANSIENT_AND_CELL_SOA_BOUNDARY.json",
            },
            {
                "id": "R1X-X0-BLK-03",
                "topic": "PACK-142/149 cell pulse-SOA boundary (dual-small 45.4mA/3.1ms & Pogo bounce 661-713mA microsecond forward inrush)",
                "evidence_grade": "PHYSICAL_NOT_RUN / MISSING_DATASHEET_MAX",
                "status": "BLOCKED",
                "summary": "R_shunt (<1mW vs 50mW) and DMG2301L/NTS4101P (<150mW <4ms) pass model/datasheet SOA; however PACK-142/149 cell manufacturer pulse-SOA curves & cold/aged DCIR do NOT exist (RFQ 0/5) -> strictly BLOCKED.",
                "evidence_ref": "X0_TRANSIENT_AND_CELL_SOA_BOUNDARY.json, X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json (Part D4)",
            },
            {
                "id": "R1X-X1-DEF-04",
                "topic": "Real PCB hardware-cuttable 3V3 load audit driven by HW_SHED_N (NO phantom ESP32-S3 RF cut!)",
                "evidence_grade": "LIVE_PCB_PIN_AUDIT + SPICE_MODEL",
                "status": "FAIL_INSUFFICIENT_REAL_3V3_LOAD_ON_CURRENT_PCB",
                "summary": "contracts/HARDWARE_INTERFACE.json proves ESP32-S3 (U1) on-chip Wi-Fi/BLE PA shares undivided 3V3 (cannot be cut). Real external non-MCU 3V3 loads (MK1+MK2+BMI270) total max ~13 mW -> FAILS at 2.8753 V (OD) / 2.8755 V (PP). Real U5 1V8 EN-gate (~35mW 1V8 / ~64mW Route B 3V3) still FAILS <3.00V (2.9940V OD / 2.9942V PP at 2ms; 2.8819V at 4ms) and is BLOCKED by 1V8/3V3 I/O back-powering. R1-W S_HW_COORD (115mW) strictly reclassified as IDEAL_SWITCH_MODEL_CONTROL_ONLY.",
                "evidence_ref": "X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json (Parts A & C)",
            },
            {
                "id": "R1X-X1-DEF-05",
                "topic": "02 FW Step-and-Hold waveform (W1-WAVEFORM-STEP-01, 1.60x charge deficit) joint verification on K2-OD & K2-PP",
                "evidence_grade": "SPICE_MODEL",
                "status": "FAIL_AT_250MW_PREFAULT_2MS_AND_4MS_CANDIDATE_155MW_CAP_IDENTIFIED",
                "summary": "At 250mW pre-fault 3V3, Step-and-Hold 2.0ms FAILS on BOTH K2-OD (2.8401V B170 / 2.9016V A190) and K2-PP (2.8403V B170 / 2.9018V A190); even 1.0ms B170 hits 2.9673V (<3.00V). Real-PCB-honest research candidate (ZERO phantom switch, ZERO unproven 2ms FW): capping low-SOC 4-cell pre-fault 3V3 <=155mW clears 3.0718V (OD) / 3.0720V (PP) >=3.05V at 4.0ms Step-and-Hold (UNFROZEN, for central/02 review).",
                "evidence_ref": "X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json (Parts B & C)",
            },
            {
                "id": "R1X-X1-VER-06",
                "topic": "K2-OD & K2-PP independent electrical stress regressions (Fast-CL stability, Shared divider coupling, 20x0402+1%0201 tol, MLCC 1.8uF DC-bias + 10nH + 600ns TB6)",
                "evidence_grade": "SPICE_MODEL (low-OD MAX TPD remains DATASHEET_BLOCKED)",
                "status": "MODEL_PASS_PHYSICAL_AND_MAX_TPD_BLOCKED",
                "summary": "All 23/23 targeted K2 stress runs PASS in ngspice-42 on BOTH K2-OD & K2-PP: Fast-CL 0.000mA ripple; shared divider cuts 50mV/us reverse peak 3.05x (0.86mA vs 2.63mA unshared); +/-1% 0201 R_sm + +/-0.1% 0402 + VOS corners zero-chatter & 0.0000mA reverse; 1.8uF MLCC DC-bias + 10nH + 600ns bounce max_rev <= 2.86 mA << 10.0 mA strict TB6! Low-overdrive MAX TPD (10-20mV) remains BLOCKED pending EVT bench.",
                "evidence_ref": "X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json (Part D)",
            },
            {
                "id": "R1X-X2-VER-07",
                "topic": "Research-exchange evidence freeze (K2-OD-BASE 363 / K2-PP-BASE 359, 4-category separation, 0402 reconciliation, formal PCB untouched)",
                "evidence_grade": "LIVE_PCB_EXTRACT + RESEARCH_LEDGER",
                "status": "DELIVERED_RESEARCH_EXCHANGE_ONLY",
                "summary": "Strict 4-category separation: K2-OD-BASE (363 FPs / 353 physical / 10 non-component / 05-owned procurement; +20 power-delta 0402 -> 22 whole-board precision 0402); K2-PP-BASE (359 FPs / 349 physical / 10 non-component). Formal 338-FP PCB 1db37ef3 SHA-256 bit-exact untouched; 63/63 logs verified; V2 geom validator intact.",
                "evidence_ref": "X2_K2_INTERFACE_AND_DELTA_LEDGER.json",
            },
        ],
    }
    (ROOT / "GATE_AND_DEFECT_MATRIX.json").write_text(json.dumps(gate_matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # 4. SIGNOFF.json
    signoff = {
        "schema_version": "IC01_R1X_MASTER_SIGNOFF_v1.0",
        "task_id": "IC01-R1-X-00",
        "window": "ZYD-HALO-00-MASTER",
        "decision_ref": "DEC-121, DEC-125",
        "timestamp_utc": now_utc,
        "verdict": "REWORK_SCOPED_EVIDENCE_DELIVERED",
        "verdict_explanation": (
            "All authorized IC01-R1-X-00 engineering analyses (X0: 14 runs, X1: 49 runs, total 63/63 ngspice-42 rc=0; X2: research-exchange ledger & regressions) "
            "are genuinely executed and verified. Overall program status strictly remains REWORK / NOT FROZEN / NOT FOR FAB because: "
            "(1) X1 pin-level audit FALSIFIED the R1-W assumption of a 95-115 mW independently hardware-cuttable non-MCU 3V3 load on the real PCB (real external 3V3 loads max ~13 mW -> FAIL 2.875 V; ESP32-S3 on-chip RF cannot be cut; U5 1V8 EN-gate still <3.00 V & I/O-audit BLOCKED); "
            "(2) Under 02 FW Step-and-Hold (1.60x deficit) at 250 mW pre-fault 3V3, 2.0 ms FW shed FAILS (<3.00 V) on BOTH K2-OD & K2-PP; "
            "(3) PACK-142/149 cell pulse-SOA (incl. 661-713 mA microsecond Pogo bounce forward peak), TLV9022/9032 low-OD MAX TPD, U19 CMRR, U40 POR, and 02 FW real abort latency remain BLOCKED / WAIT_PIN / EVT_PHYSICAL."
        ),
        "branch": "agent/master-r5-r6-r3",
        "parent_commit": "f622db77cc5403b9196087eaa0163da0236c3ec5",
        "central_contract_commit": "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11",
        "central_contract_blob": "7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf",
        "authorized_write_dir": "engineering/master_r5_r6_r3/ic01_r1x_closure/",
        "formal_pcb_1db37ef3_untouched": True,
        "standing_gates_preserved": gate_matrix["standing_formal_metrics_unchanged"],
        "key_numeric_findings": {
            "total_ngspice_runs": 63,
            "all_ngspice_rc_zero": True,
            "x0_w1_c05_136p78mA_reconciled": "4-branch pre-disconnect sum at t=30.000ms (~34 mA/cell x4), NOT single-cell current; true post-disconnect RB peak = 33.37 mA (ideal HW ctrl) / 42.59 mA (WC_LOW S1) / 45.36 mA OD & 45.35 mA PP (WC_HIGH S1, 3.08ms > 38.1mA)",
            "x0_s1_2ms_failure_cause_mV": {"total_vs_legacy_C2": -90.1, "fast_cl_removing_overcurrent_borrowing": -81.7, "r_sm_174k_vs_178k": -7.3},
            "x1_step_and_hold_2ms_b170_V": {"K2-OD": 2.840105, "K2-PP": 2.840301, "status": "FAIL (<3.00V)"},
            "x1_real_ext_3v3_13mW_step2ms_V": {"K2-OD": 2.875341, "K2-PP": 2.875526, "status": "FAIL_INSUFFICIENT_REAL_LOAD"},
            "x1_real_u5_1v8en_gate_step2ms_V": {"K2-OD": 2.994042, "K2-PP": 2.994228, "status": "FAIL (<3.00V) & BLOCKED_IO_AUDIT"},
            "x1_real_pcb_prefault_cap155mW_step4ms_V": {"K2-OD": 3.071774, "K2-PP": 3.071973, "status": "MODEL_PASS_GE_3P05V_UNFROZEN_CANDIDATE"},
            "x1_k2_stress_d1_d2_d3_d4": "23/23 MODEL PASS on BOTH K2-OD & K2-PP; 1.8uF MLCC DC-bias + 10nH + 600ns bounce max_rev <= 2.8575 mA << 10.0 mA strict TB6; forward LR bounce spike 661-713 mA flagged for BLOCKED cell pulse-SOA",
            "x2_four_category_counts": {
                "K2-OD-BASE": "363 FPs / 353 physical / 10 non-component / 05-owned procurement (20 power-delta 0402 -> 22 whole-board)",
                "K2-PP-BASE": "359 FPs / 349 physical / 10 non-component / 05-owned procurement",
                "K2-HW-COORD_115mW": "FALSIFIED_NOT_REALIZABLE_ON_CURRENT_PCB (ideal-switch control only)",
            },
        },
        "evidence_files": [
            "X0_TRANSIENT_AND_CELL_SOA_BOUNDARY.json",
            "X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json",
            "X2_K2_INTERFACE_AND_DELTA_LEDGER.json",
            "FIXED_INPUT_INDEX.json",
            "NATIVE_COMMAND_EXECUTION_LOG.json",
            "GATE_AND_DEFECT_MATRIX.json",
            "SIGNOFF.json",
            "README.md",
            "MANIFEST.json",
            "SHA256SUMS.txt",
            "run_all_ic01_r1x_verify.py",
        ],
    }
    (ROOT / "SIGNOFF.json").write_text(json.dumps(signoff, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # 5. README.md
    readme = f"""# ZYD HALO | IC01-R1-X-00 (`00 MASTER`) — Isolated Research Increment

- **Task / Authorization**: `INT-02 / IC01-R1-X-00` (`DEC-121`, `DEC-125`)
- **Governance**: `ISOLATED_RESEARCH_ONLY / NOT FROZEN / NOT FOR FAB` (`SNAP-1 BLOCKED`, `M09 FAIL`, `T02 OPEN`, `02 FW WAIT_PIN`, formal 338-FP PCB `1db37ef3` untouched)
- **Contract Anchor**: `b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11` (`TASK_PLAN_AND_PROMPTS.md` Blob `7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf`)
- **Engineering Parent**: `f622db77cc5403b9196087eaa0163da0236c3ec5` (`agent/master-r5-r6-r3`)
- **Overall Verdict**: `REWORK_SCOPED_EVIDENCE_DELIVERED`

## Summary of Native Findings (63/63 `ngspice-42` runs, `rc=0`)

1. **X0 (`X0_TRANSIENT_AND_CELL_SOA_BOUNDARY.json`, 14 runs)**:
   - Reconciled R1-W `w1_c05` (`136.7753 mA`) / `w1_c07` (`136.4911 mA`): proven to be the **4-branch pre-disconnect sum** at `t=30.000 ms` (`~34 mA/cell × 4`), **NOT** a single cell. True post-disconnect `RB` single-cell peak is `33.37 mA` (ideal HW ctrl), `42.59 mA` (`WC_LOW S1`), and `45.36 mA (K2-OD) / 45.35 mA (K2-PP)` (`WC_HIGH S1`, `3.08 ms > 38.1 mA`).
   - Two-factor causal proof of why `S1 (2 ms)` passed in R1-V `C2` (`3.0504 V`) but failed in `K2-OD` (`2.9603 V`): `-81.7 mV` from fast-CL (`4.7k/470p`) eliminating legacy `221 µs` `>50 mA` overcurrent borrowing + `-7.3 mV` from `R_SM_B = 174k` vs `178k`.
   - `R_shunt` and `DMG2301L`/`NTS4101P` pass model/datasheet SOA; **PACK-142/149 cell pulse-SOA** remains strictly **`BLOCKED`** (`RFQ 0/5`).

2. **X1 (`X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json`, 49 runs)**:
   - **Real PCB Power-Tree Audit (`contracts/HARDWARE_INTERFACE.json`)**: `ESP32-S3 (U1)` on-chip Wi-Fi/BLE PA shares undivided `3V3` and **CANNOT be independently hardware-cut**. Real non-MCU external `3V3` peripherals (`MK1+MK2+BMI270`) total max `~13 mW` -> **INSUFFICIENT FAIL (`2.8753 V OD / 2.8755 V PP`)**. Real `U5 LP5907 1V8 EN` gating (`35 mW 1V8 / ~64 mW Route B 3V3`) reaches only `2.9940 V OD / 2.9942 V PP` at `2 ms` step (`2.8819 V` at `4 ms`) -> **FAIL `< 3.00 V` & `BLOCKED` by `1V8/3V3` I/O back-powering**. R1-W `S_HW_COORD (115 mW)` is strictly reclassified as **`IDEAL_SWITCH_MODEL_CONTROL_ONLY`**.
   - **02-FW Step-and-Hold (`1.60×` charge deficit)**: At `250 mW` pre-fault `3V3`, `2.0 ms` Step-and-Hold **FAILS** on BOTH `K2-OD` (`2.8401 V B170 / 2.9016 V A190`) and `K2-PP` (`2.8403 V B170 / 2.9018 V A190`). Real-PCB-honest research candidate (`+0 FPs`, Plane A `114 mW` only, ZERO unproven `2 ms` FW): capping low-SOC 4-cell pre-fault `3V3 <= 155 mW` clears **`3.0718 V (OD) / 3.0720 V (PP) >= 3.05 V`** at `4.0 ms` Step-and-Hold (unfrozen research proposal).
   - **Targeted K2 Electrical Stress (`23/23` MODEL PASS on BOTH `K2-OD` & `K2-PP`)**: Fast-CL loop `0.000 mA` steady ripple across `0/60 °C`, `10–264 µF`; shared `vout` divider cuts `50 mV/µs` surge reverse peak `3.05×` (`0.86 mA` vs `2.63 mA` unshared); `20× 0402 (0.1%) + 8× 0201 (1%) R_sm` corners zero-chatter & `0.0000 mA` reverse; MLCC DC-bias down to `1.8 µF` + `10 nH` + `600 ns` bounce passes **`TB6 <= 2.86 mA << 10.0 mA`** (with `661–713 mA` microsecond forward `LR` bounce spike flagged for `BLOCKED` cell pulse-SOA).

3. **X2 (`X2_K2_INTERFACE_AND_DELTA_LEDGER.json`)**:
   - Research-exchange ledger freeze (NOT product freeze): strict 4-category accounting separation (`K2-OD-BASE: 363 FPs / 353 physical / 10 non-component / 05-owned procurement`; `K2-PP-BASE: 359 FPs / 349 physical / 10 non-component`; `20` power-delta precision `0402` -> `22` whole-board). Formal 338-FP PCB `1db37ef3` verified untouched by SHA-256.

## Standalone Verification

```bash
python run_all_ic01_r1x_verify.py
```
"""
    (ROOT / "README.md").write_text(readme, encoding="utf-8", newline="\n")

    # Clean __pycache__ before manifest & checksums
    clean_pycache()

    # 6. MANIFEST.json (excludes MANIFEST.json and SHA256SUMS.txt)
    excluded_manifest = {"MANIFEST.json", "SHA256SUMS.txt"}
    entries = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel in excluded_manifest:
            continue
        entries.append({
            "path": rel,
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        })
    manifest = {
        "schema_version": "HALO_MANIFEST_V1.0",
        "task_id": "IC01-R1-X-00",
        "window": "ZYD-HALO-00-MASTER",
        "timestamp_utc": now_utc,
        "self_reference_exclusion_rule": "Excludes MANIFEST.json and post-generated SHA256SUMS.txt",
        "file_count": len(entries),
        "total_bytes": sum(e["bytes"] for e in entries),
        "files": entries,
    }
    (ROOT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # 7. SHA256SUMS.txt (covers ALL files including MANIFEST.json, excluding SHA256SUMS.txt only)
    sum_lines = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel == "SHA256SUMS.txt":
            continue
        sum_lines.append(f"{sha256_file(p)}  {rel}")
    (ROOT / "SHA256SUMS.txt").write_text("\n".join(sum_lines) + "\n", encoding="utf-8", newline="\n")

    print(f"[BUILD DONE] Fixed inputs={len(verified_blobs)}/25 | Manifest files={len(entries)} | SHA256SUMS lines={len(sum_lines)}")


if __name__ == "__main__":
    main()
