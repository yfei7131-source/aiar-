#!/usr/bin/env python3
"""
IC01-R1-Q-01 Deliverables Cross-Platform Verification Test Suite
Runs on BOTH native Windows 11 NTFS (Python 3.14) and WSL2 POSIX + KiCad 9.0.9 (Python 3.12).
"""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

QA_DIR = Path(__file__).resolve().parent
KIT_DIR = QA_DIR / "offline_v327_verify_kit"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git_blob_sha1(p: Path) -> str:
    b = p.read_bytes()
    return hashlib.sha1(f"blob {len(b)}\0".encode("ascii") + b).hexdigest()


class TestIC01R1QDeliverables(unittest.TestCase):
    def test_01_all_required_deliverables_exist_and_valid_json(self) -> None:
        required_json = [
            "FIXED_INPUT_INDEX.json",
            "R1Q_POWER_R1P_INDEPENDENT_VERIFICATION_MATRIX.json",
            "R1Q_QA01_QA02_REPRO_AND_CONTRACT_V4_MATRIX.json",
            "R1Q_EDA_STAGE1_ADMISSION_EVIDENCE.json",
            "R1Q_VERIFICATION_EVIDENCE.json",
            "SIGNOFF.json",
        ]
        for fn in required_json:
            p = QA_DIR / fn
            self.assertTrue(p.is_file(), f"Missing {fn}")
            obj = json.loads(p.read_text(encoding="utf-8"))
            self.assertIsInstance(obj, dict)
        for fn in ("README.md", "R1Q_NATIVE_EXECUTION_LOG.txt", "qa_r1q_qq1_power_verify.py", "qa_r1q_repro_r1p_bugs.py", "qa_r1q_edge01_edge02_audit.py"):
            self.assertTrue((QA_DIR / fn).is_file(), f"Missing {fn}")

    def test_02_fixed_inputs_all_14_verified(self) -> None:
        idx = json.loads((QA_DIR / "FIXED_INPUT_INDEX.json").read_text(encoding="utf-8"))
        self.assertTrue(idx["all_pinned_objects_verified"])
        self.assertEqual(len(idx["pinned_inputs"]), 14)
        self.assertTrue(all(v["match"] for v in idx["pinned_inputs"].values()))
        # External authoritative 7-CLI contract byte-identical
        cp = KIT_DIR / "FROZEN_7CLI_CONTRACT.json"
        self.assertEqual(sha256_file(cp), "aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c")
        self.assertEqual(git_blob_sha1(cp), "0b8a98580c17cb885f47c154d0d6bb1fbe1807cd")

    def test_03_qq1_power_matrix_and_r1p_gpt_hw_01_diagnosis(self) -> None:
        m = json.loads((QA_DIR / "R1Q_POWER_R1P_INDEPENDENT_VERIFICATION_MATRIX.json").read_text(encoding="utf-8"))
        self.assertEqual(m["total_native_ngspice_runs"], 29)
        self.assertTrue(m["all_runs_exit_code_zero"])
        hw01 = m["key_independent_verifications"]["2_R1P_GPT_HW_01_215mW_dual_battery_DET_L_anomaly_diagnosis"]
        self.assertEqual(hw01["verdict"], "REWORK_REQUIRED_NETLIST_WIRING_AND_DUAL_CELL_ENVELOPE_SPLIT")
        probes = hw01["native_3way_probe_measurements"]
        self.assertAlmostEqual(probes["route_a_as_written_RB_LB_76p2mA"]["meas"]["q_v3_min"], 3.01824, places=4)
        self.assertAlmostEqual(probes["route_b_as_written_RB_LB_76p2mA"]["meas"]["q_v3_min"], 1.055149, places=4)
        self.assertGreater(probes["route_b_true_left_arm_detach_RB_RR_96p6mA"]["meas"]["q_v3_min"], 3.05)
        # Guarantee & physical boundaries strictly preserved
        self.assertIn("BLOCKED", m["separated_ruling_layers"]["manufacturer_guarantee_layer"]["TLV9021_9022_low_overdrive_10_20mV_tpd_max_guarantee"])
        self.assertEqual(m["separated_ruling_layers"]["physical_hardware_and_gate_layer"]["M09_historical_180mW_failure"], "FAIL_RETAINED")
        self.assertEqual(m["separated_ruling_layers"]["physical_hardware_and_gate_layer"]["T02_four_cell_safety_gate"], "OPEN_RETAINED")

    def test_04_qq2_repro_and_contract_v4_closure(self) -> None:
        m = json.loads((QA_DIR / "R1Q_QA01_QA02_REPRO_AND_CONTRACT_V4_MATRIX.json").read_text(encoding="utf-8"))
        self.assertEqual(m["verdict"], "CLOSED_VERIFIED_PASS")
        self.assertTrue(m["live_reproduction_on_pinned_r1p_evaluator"]["R1P_GPT_QA_01_reproductions"]["case_1a_7_duplicate_1_v3_apply_plus_1_obs"]["bug_reproduced"])
        self.assertTrue(m["live_reproduction_on_pinned_r1p_evaluator"]["R1P_GPT_QA_02_reproductions"]["case_2a_wrong_observed_fault_path_falsely_passes"]["bug_reproduced"])
        wsl = m["native_wsl2_kicad909_contract_v4_results"]
        self.assertEqual((wsl["overall_status"], wsl["exit_code"], wsl["all_checks_passed"]), ("PASS", 0, True))
        neg = wsl["negative_7cli_binding_with_independent_fault_path_trace"]
        self.assertEqual(neg["unique_contract_cli_count"], 7)
        self.assertEqual(neg["unique_observed_cli_count"], 7)
        self.assertTrue(neg["authoritative_contract_sha256_verified"])
        self.assertTrue(neg["authoritative_contract_git_blob_verified"])
        self.assertTrue(all(v["fault_path_verified"] for v in neg["per_cli"].values()))
        self.assertTrue(wsl["positive_7cli_fault_free_controls"]["all_7_passed_rc0"])

    def test_05_qq3_eda_stage1_boundaries_and_redlines(self) -> None:
        e = json.loads((QA_DIR / "R1Q_EDA_STAGE1_ADMISSION_EVIDENCE.json").read_text(encoding="utf-8"))
        self.assertTrue(e["runtime_integrity"]["all_10_modules_match"])
        self.assertTrue(e["runtime_integrity"]["bundle_sha256_match"])
        self.assertEqual(e["runtime_integrity"]["os_ftruncate_calls"], 0)
        self.assertFalse(e["stage1_admission_recommendation"]["self_activated_by_qa"])
        self.assertEqual(e["stage1_admission_recommendation"]["explicit_non_activated_boundaries"]["stages_2_to_7"], "BLOCKED")
        self.assertEqual(e["stage1_admission_recommendation"]["explicit_non_activated_boundaries"]["windows_production"], "BLOCKED")
        self.assertEqual(e["stage1_admission_recommendation"]["explicit_non_activated_boundaries"]["real_physical_power_loss"], "NOT_RUN")
        self.assertFalse(e["stage1_admission_recommendation"]["explicit_non_activated_boundaries"]["formal_routing_authorized"])

    def test_06_signoff_separate_verdicts_and_redlines(self) -> None:
        s = json.loads((QA_DIR / "SIGNOFF.json").read_text(encoding="utf-8"))
        self.assertEqual(s["task_id"], "IC01-R1-Q-01")
        self.assertEqual(s["separate_track_verdicts"]["QQ1_R1P_POWER_INDEPENDENT_VERIFICATION"]["overall_verdict"], "REWORK_SCOPED_R1P_GPT_HW_01")
        self.assertEqual(s["separate_track_verdicts"]["QQ2_R1P_GPT_QA_01_AND_QA_02_CLOSURE"]["R1P-GPT-QA-01"], "CLOSED_VERIFIED_PASS")
        self.assertEqual(s["separate_track_verdicts"]["QQ2_R1P_GPT_QA_01_AND_QA_02_CLOSURE"]["R1P-GPT-QA-02"], "CLOSED_VERIFIED_PASS")
        self.assertFalse(s["separate_track_verdicts"]["QQ3_EDA_V327_STAGE1_ADMISSION_EVIDENCE"]["self_activated_by_qa"])
        self.assertEqual(s["governance_redlines_preserved"]["formal_38_gates"], "6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED")
        self.assertFalse(s["governance_redlines_preserved"]["formal_routing_authorized"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
