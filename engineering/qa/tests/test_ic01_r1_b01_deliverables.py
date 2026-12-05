"""Regression tests verifying IC01-R1-B-01 independent admission deliverables and hash integrity."""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

QA_DIR = Path(__file__).resolve().parents[1]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestIC01R1B01Deliverables(unittest.TestCase):
    def test_required_deliverables_exist_and_bind_pinned_commits(self) -> None:
        qa = json.loads((QA_DIR / "QA_ADMISSION.json").read_text(encoding="utf-8"))
        tb = json.loads((QA_DIR / "TRUST_BOUNDARY_RETEST.json").read_text(encoding="utf-8"))
        pwr = json.loads((QA_DIR / "POWER_M09_T02_REVIEW.json").read_text(encoding="utf-8"))
        snap = json.loads((QA_DIR / "SNAP1_GATE_MATRIX.json").read_text(encoding="utf-8"))

        # Verify exact pinned commits
        self.assertEqual(qa["pinned_inputs_and_hashes"]["central_management_main"], "463ca538407612e8be88fa1afe76e46fcd3cb837")
        self.assertEqual(qa["pinned_inputs_and_hashes"]["pinned_eda_target"]["commit"], "2f10094287a22597fafaa8f1b5ff03bcb714f80b")
        self.assertEqual(qa["pinned_inputs_and_hashes"]["pinned_master_target"]["commit"], "ab28e60cec9fb773c69b2308f06a00530b010cae")
        self.assertEqual(tb["target_under_test"]["pinned_commit"], "2f10094287a22597fafaa8f1b5ff03bcb714f80b")
        self.assertEqual(pwr["pinned_master_commit"], "ab28e60cec9fb773c69b2308f06a00530b010cae")
        self.assertEqual(snap["pinned_master_commit"], "ab28e60cec9fb773c69b2308f06a00530b010cae")

        # Verify explicit separate verdicts in PASS / REWORK / BLOCKED
        allowed = {"PASS", "REWORK", "BLOCKED"}
        eda_v = qa["admission_verdicts"]["eda_tool_admission_verdict"]
        master_v = qa["admission_verdicts"]["master_snapshot_admission_verdict"]
        self.assertIn(eda_v, allowed)
        self.assertIn(master_v, allowed)
        self.assertEqual(eda_v, "REWORK")
        self.assertEqual(master_v, "BLOCKED")
        self.assertEqual(tb["eda_admission_verdict"], eda_v)
        self.assertEqual(snap["master_snapshot_admission_verdict"], master_v)

        # Verify governance redlines strictly preserved
        gov = qa["governance"]
        self.assertFalse(gov["d08_b_approved"])
        self.assertFalse(gov["snap1_released"])
        self.assertFalse(gov["formal_pcb_routing_started"])
        self.assertFalse(gov["int03_released"])
        self.assertEqual(gov["gates_38_preserved_unmodified"], {"total": 38, "PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1})

    def test_cross_file_sha256_bindings_match_disk(self) -> None:
        qa = json.loads((QA_DIR / "QA_ADMISSION.json").read_text(encoding="utf-8"))
        idx = qa["deliverables_index"]
        for fname, rel in [
            ("TRUST_BOUNDARY_RETEST.json", "TRUST_BOUNDARY_RETEST.json"),
            ("POWER_M09_T02_REVIEW.json", "POWER_M09_T02_REVIEW.json"),
            ("SNAP1_GATE_MATRIX.json", "SNAP1_GATE_MATRIX.json"),
            ("IC01_R1_B01_NATIVE_TEST_LOG.txt", "evidence/IC01_R1_B01_NATIVE_TEST_LOG.txt"),
        ]:
            self.assertEqual(_sha256(QA_DIR / rel), idx[fname]["sha256"], f"SHA mismatch for {fname}")

    def test_trust_boundary_and_master_evidence_consistency(self) -> None:
        tb = json.loads((QA_DIR / "TRUST_BOUNDARY_RETEST.json").read_text(encoding="utf-8"))
        self.assertEqual(tb["vendor_22_native_test_suite_reexecution"]["passed_count"], 22)
        self.assertFalse(tb["static_trust_anchor_audit"]["has_pinned_trust_anchor_outside_executor_control"])
        tb_by_id = {t["test_id"]: t for t in tb["independent_adversarial_and_boundary_tests"]}
        self.assertTrue(tb_by_id["TB-01_DUAL_FORGE_AUTH_IDENTITY_AND_TRUSTED_BASELINE"]["exploit_succeeded_cli_bypassed"])
        self.assertTrue(tb_by_id["TB-03_MISSING_MANIFEST_WRONG_SHA_AND_PINNED_TAMPER_REJECTED"]["target_pcb_zero_byte_drift"])
        self.assertTrue(tb_by_id["TB-06_LOCKED_COPPER_PER_NET_REGRESSION_AND_ZERO_BYTE_ROLLBACK"]["all_protected_files_zero_byte_drift"])

        pwr = json.loads((QA_DIR / "POWER_M09_T02_REVIEW.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(pwr["m09_topology_and_criterion_comparison"]["original_m09_tb3a_single_branch"]["qa_native_ngspice_nts4101_V"], 2.330011, places=5)
        self.assertAlmostEqual(pwr["m09_topology_and_criterion_comparison"]["master_4branch_parallel_candidate"]["qa_native_ngspice_vsys_rec_V"], 4.327598, places=5)
        self.assertFalse(pwr["governance_preservation"]["d08_b_approved_by_qa"])

        snap = json.loads((QA_DIR / "SNAP1_GATE_MATRIX.json").read_text(encoding="utf-8"))
        self.assertTrue(all(snap["master_claimed_vs_qa_verified_parity"].values()))
        self.assertEqual(snap["totals_verified_natively_kicad9"]["drc_warnings"], 478)
        self.assertEqual(snap["totals_verified_natively_kicad9"]["drc_unconnected"], 525)
        self.assertEqual(snap["totals_verified_natively_kicad9"]["erc_warnings"], 14)


if __name__ == "__main__":
    unittest.main()
