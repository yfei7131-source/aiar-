#!/usr/bin/env python3
"""
IC01-R1-T-01 Deliverable Integrity, Schema & Governance Compliance Test Suite
Runs on BOTH native Windows Python and native WSL2 POSIX Python (and inside extracted ZIP).
"""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

QA_DIR = Path(__file__).resolve().parent
KIT_DIR = QA_DIR / "offline_v327_verify_kit"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git_blob_sha1(p: Path) -> str:
    b = p.read_bytes()
    return hashlib.sha1(f"blob {len(b)}\0".encode("ascii") + b).hexdigest()


class TestIC01R1TDeliverables(unittest.TestCase):
    def test_01_required_deliverables_exist_and_pure_lf(self) -> None:
        required = [
            "FIXED_INPUT_INDEX.json",
            "T0_BEFORE_AFTER_COUNTEREXAMPLES.json",
            "T1_TRUST_AND_REPLAY_CONTRACT.json",
            "T2_NATIVE_REGRESSION_EVIDENCE.json",
            "GATE_AND_DEFECT_MATRIX.json",
            "SIGNOFF.json",
            "R1T_NATIVE_EXECUTION_LOG.txt",
            "README.md",
            "qa_r1t_t0_before_after.py",
            "qa_r1t_edge01_edge02_audit.py",
            "test_ic01_r1t_deliverables.py",
            "offline_v327_verify_kit/verify_v327_offline.py",
            "offline_v327_verify_kit/test_offline_kit_contract.py",
            "offline_v327_verify_kit/FROZEN_7CLI_CONTRACT.json",
            "offline_v327_verify_kit/README.md",
        ]
        for rel in required:
            p = QA_DIR / rel
            self.assertTrue(p.is_file(), f"Missing required deliverable: {rel}")
            self.assertNotIn(b"\r\n", p.read_bytes(), f"CRLF detected in {rel}")

    def test_02_fixed_input_index_and_authoritative_7cli_contract_byte_identical(self) -> None:
        idx = json.loads((QA_DIR / "FIXED_INPUT_INDEX.json").read_text(encoding="utf-8"))
        self.assertEqual(idx["task_id"], "IC01-R1-T-01")
        self.assertTrue(idx["all_pinned_objects_verified"])
        self.assertEqual(len(idx["pinned_inputs"]), 12)
        for name, item in idx["pinned_inputs"].items():
            self.assertTrue(item["match"], f"Pinned object mismatch: {name}")
        cp = KIT_DIR / "FROZEN_7CLI_CONTRACT.json"
        self.assertEqual(sha256_file(cp), "aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c")
        self.assertEqual(git_blob_sha1(cp), "0b8a98580c17cb885f47c154d0d6bb1fbe1807cd")
        self.assertTrue(idx["pinned_06_eda_v327_runtime_integrity"]["ten_modules_untouched"])

    def test_03_t0_before_after_all_3_reproduced_and_4_verified(self) -> None:
        t0 = json.loads((QA_DIR / "T0_BEFORE_AFTER_COUNTEREXAMPLES.json").read_text(encoding="utf-8"))
        self.assertTrue(t0["all_3_new_central_counterexamples_reproduced_on_v42"])
        self.assertTrue(t0["all_4_after_cases_verified_on_v50"])
        ba = t0["before_vs_after_live_execution"]
        self.assertTrue(ba["all_3_before_reproduced"])
        self.assertTrue(ba["all_4_after_verified"])
        for ce in ("CE-T1", "CE-T2", "CE-T3"):
            self.assertTrue(ba["cases"][ce]["before_bug_reproduced"])
            self.assertTrue(ba["cases"][ce]["after_verified"])
        self.assertTrue(ba["cases"]["NORMAL_CONTROL"]["after_verified"])

    def test_04_t1_contract_v50_spec_and_evaluator_digest_match(self) -> None:
        t1 = json.loads((QA_DIR / "T1_TRUST_AND_REPLAY_CONTRACT.json").read_text(encoding="utf-8"))
        self.assertEqual(t1["contract_version"], "5.0")
        self.assertEqual(t1["evaluator_sha256"], sha256_file(KIT_DIR / "verify_v327_offline.py"))
        self.assertEqual(t1["evaluator_git_blob_sha1"], git_blob_sha1(KIT_DIR / "verify_v327_offline.py"))
        self.assertEqual(t1["exit_code_contract"], {"PASS": 0, "FAIL": 1, "PARTIAL": 2, "BLOCKED": 3})
        self.assertTrue(t1["anti_replay_and_mode_separation"]["evaluation_modes"]["HISTORICAL_ARCHIVE_READONLY"]["cannot_masquerade_as_fresh_execution"])
        self.assertTrue(t1["semantic_on_disk_verification"]["file_existence_and_sha256_not_sufficient"])

    def test_05_t2_platform_separation_and_governance_redlines(self) -> None:
        t2 = json.loads((QA_DIR / "T2_NATIVE_REGRESSION_EVIDENCE.json").read_text(encoding="utf-8"))
        posix = t2["strict_platform_separation"]["posix_wsl2_kicad909"]
        win = t2["strict_platform_separation"]["windows_11_ntfs"]
        self.assertEqual(posix["overall_status"], "PASS")
        self.assertEqual(posix["exit_code"], 0)
        self.assertTrue(posix["fresh_execution_attested"])
        self.assertTrue(posix["on_disk_semantic_verified"])
        self.assertEqual(posix["all_7_clis_positive_control"], "PASS")
        self.assertEqual(win["overall_status"], "PASS")
        self.assertEqual(win["exit_code"], 0)
        self.assertEqual(win["windows_production_admission"], "BLOCKED")
        self.assertFalse(t2["stage1_admission_recommendation"]["self_activated_by_qa"])
        self.assertEqual(t2["stage1_admission_recommendation"]["explicit_non_activated_boundaries"]["stages_2_to_7"], "BLOCKED")
        self.assertEqual(t2["stage1_admission_recommendation"]["explicit_non_activated_boundaries"]["real_physical_power_loss"], "NOT_RUN")

        g = json.loads((QA_DIR / "GATE_AND_DEFECT_MATRIX.json").read_text(encoding="utf-8"))
        self.assertEqual(g["remaining_gates_and_blockers"]["formal_38_gates"], "6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED")
        self.assertFalse(g["remaining_gates_and_blockers"]["formal_routing_authorized"])
        self.assertEqual(g["remaining_gates_and_blockers"]["snap_1"], "BLOCKED")

        s = json.loads((QA_DIR / "SIGNOFF.json").read_text(encoding="utf-8"))
        for k in (
            "task_id", "window", "input_commits", "input_sha256",
            "verified_items", "closed_defects", "remaining_defects",
            "owner_approval_required", "physical_blockers", "evidence_paths", "verdict",
        ):
            self.assertIn(k, s)
        self.assertFalse(s["stage1_recommendation"]["self_activated"])
        self.assertFalse(s["stage1_recommendation"]["formal_routing_authorized"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
