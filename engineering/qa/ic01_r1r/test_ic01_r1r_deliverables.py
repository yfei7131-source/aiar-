#!/usr/bin/env python3
"""
IC01-R1-R-01 Deliverables Cross-Platform Verification Test Suite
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


class TestIC01R1RDeliverables(unittest.TestCase):
    def test_01_all_required_deliverables_exist_and_valid_json(self) -> None:
        for fn in (
            "FIXED_INPUT_INDEX.json",
            "GATE_AND_DEFECT_MATRIX.json",
            "R1R_CE01_CE05_BEFORE_AFTER_MATRIX.json",
            "R1R_EDA_STAGE1_ADMISSION_EVIDENCE.json",
            "R1R_VERIFICATION_EVIDENCE.json",
            "SIGNOFF.json",
        ):
            p = QA_DIR / fn
            self.assertTrue(p.is_file(), f"Missing {fn}")
            self.assertIsInstance(json.loads(p.read_text(encoding="utf-8")), dict)
        for fn in ("README.md", "R1R_NATIVE_EXECUTION_LOG.txt", "qa_r1r_ce01_ce05_before_after.py", "qa_r1r_edge01_edge02_audit.py"):
            self.assertTrue((QA_DIR / fn).is_file(), f"Missing {fn}")

    def test_02_fixed_inputs_and_authoritative_contract_untouched(self) -> None:
        idx = json.loads((QA_DIR / "FIXED_INPUT_INDEX.json").read_text(encoding="utf-8"))
        self.assertTrue(idx["all_pinned_objects_verified"])
        self.assertEqual(len(idx["pinned_inputs"]), 12)
        self.assertTrue(all(v["match"] for v in idx["pinned_inputs"].values()))
        cp = KIT_DIR / "FROZEN_7CLI_CONTRACT.json"
        self.assertEqual(sha256_file(cp), "aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c")
        self.assertEqual(git_blob_sha1(cp), "0b8a98580c17cb885f47c154d0d6bb1fbe1807cd")

    def test_03_ce01_to_ce05_before_reproduced_and_after_closed(self) -> None:
        m = json.loads((QA_DIR / "R1R_CE01_CE05_BEFORE_AFTER_MATRIX.json").read_text(encoding="utf-8"))
        self.assertEqual(m["verdict"], "CLOSED_VERIFIED_PASS")
        ba = m["before_vs_after_live_execution"]
        self.assertTrue(ba["all_5_before_reproduced"])
        self.assertTrue(ba["all_6_after_verified"])
        for cid in ("CE-01", "CE-02", "CE-03", "CE-04", "CE-05"):
            self.assertTrue(ba["cases"][cid]["before_bug_reproduced"])
            self.assertEqual(ba["cases"][cid]["after_r1r_v41"]["status"], "FAIL")
            self.assertIsNone(ba["cases"][cid]["after_r1r_v41"]["exception"])
        self.assertEqual(ba["cases"]["NORMAL_CONTROL"]["after_r1r_v41"]["status"], "PASS")

    def test_04_eda_stage1_runtime_integrity_and_boundaries(self) -> None:
        e = json.loads((QA_DIR / "R1R_EDA_STAGE1_ADMISSION_EVIDENCE.json").read_text(encoding="utf-8"))
        self.assertTrue(e["runtime_integrity"]["all_10_modules_match"])
        self.assertTrue(e["runtime_integrity"]["bundle_sha256_match"])
        self.assertEqual(e["runtime_integrity"]["os_ftruncate_calls"], 0)
        self.assertEqual(e["strict_platform_separation"]["posix_wsl2_kicad909"]["overall_status"], "PASS")
        self.assertEqual(e["strict_platform_separation"]["windows_11_ntfs"]["overall_status"], "PASS")
        self.assertFalse(e["stage1_admission_recommendation"]["self_activated_by_qa"])
        b = e["stage1_admission_recommendation"]["explicit_non_activated_boundaries"]
        self.assertEqual(b["stages_2_to_7"], "BLOCKED")
        self.assertEqual(b["windows_production"], "BLOCKED")
        self.assertEqual(b["real_physical_power_loss"], "NOT_RUN")
        self.assertFalse(b["formal_routing_authorized"])

    def test_05_signoff_and_gate_matrix_redlines(self) -> None:
        s = json.loads((QA_DIR / "SIGNOFF.json").read_text(encoding="utf-8"))
        g = json.loads((QA_DIR / "GATE_AND_DEFECT_MATRIX.json").read_text(encoding="utf-8"))
        self.assertEqual(s["task_id"], "IC01-R1-R-01")
        self.assertEqual(s["actual_verdicts"]["CE01_to_CE05_remediation"]["R1Q-GPT-QA-01_CE01"], "CLOSED_VERIFIED_PASS")
        self.assertEqual(s["actual_verdicts"]["CE01_to_CE05_remediation"]["R1Q-GPT-QA-02_CE02_CE03"], "CLOSED_VERIFIED_PASS")
        self.assertEqual(s["actual_verdicts"]["CE01_to_CE05_remediation"]["R1Q-GPT-QA-03_CE04_CE05"], "CLOSED_VERIFIED_PASS")
        self.assertFalse(s["actual_verdicts"]["EDA_v327_stage1_admission_recommendation"]["self_activated_by_qa"])
        self.assertEqual(g["remaining_gates_and_blockers"]["formal_38_gates"], "6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED")
        self.assertFalse(g["remaining_gates_and_blockers"]["formal_routing_authorized"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
