#!/usr/bin/env python3
"""
Unit tests verifying ZYD HALO IC01-R1-M-01 independent QA deliverables,
pinned commits/blobs/hashes, 10 runtime module digests, Q01-Q04 native evidence,
preserved raw 36/38 regression counts, Stage 1 recommendation boundaries, and governance baselines.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent


class TestIC01R1MDeliverables(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.signoff = json.loads((BASE / "SIGNOFF.json").read_text(encoding="utf-8"))
        cls.index = json.loads((BASE / "R1M_FIXED_INPUT_INDEX.json").read_text(encoding="utf-8"))
        cls.matrix = json.loads((BASE / "R1M_DEFECT_AND_ADMISSION_MATRIX.json").read_text(encoding="utf-8"))
        cls.evidence = json.loads((BASE / "R1M_VERIFICATION_EVIDENCE.json").read_text(encoding="utf-8"))

    def test_required_files_exist_and_pure_lf(self) -> None:
        required = [
            "SIGNOFF.json",
            "R1M_FIXED_INPUT_INDEX.json",
            "R1M_DEFECT_AND_ADMISSION_MATRIX.json",
            "R1M_VERIFICATION_EVIDENCE.json",
            "R1M_NATIVE_EXECUTION_LOG.txt",
            "README.md",
            "qa_r1m_q01_parity.py",
            "qa_r1m_q02_q04_adversarial.py",
            "qa_r1m_q03_posix_regressions.py",
            "test_ic01_r1m_deliverables.py",
        ]
        for rel in required:
            p = BASE / rel
            self.assertTrue(p.exists(), f"Missing {rel}")
            raw = p.read_bytes()
            self.assertGreater(len(raw), 100, f"Too small: {rel}")
            self.assertNotIn(b"\r\n", raw, f"CRLF found in {rel}")

    def test_pinned_commits_blobs_and_10_runtime_modules(self) -> None:
        self.assertEqual(self.signoff["starting_head"], "d2cd80bd231419ca82fb305e58c864b41020b3cf")
        pc = self.signoff["pinned_commits"]
        self.assertEqual(pc["tested_eda_v327_commit"], "374018b7bfbea621a95bfebc5d33f70ca6fcb2b9")
        self.assertEqual(pc["tested_eda_v327_signoff_blob"], "1a3aed3c74c74a0af0d2c6c454a4946035298ca1")
        self.assertEqual(pc["historical_eda_v326_commit"], "c51f9415c79f1afb8b3e1d0a0587782ad4c24cff")
        self.assertEqual(pc["qa_r1k_counterexample_anchor"], "cd3b0286058216b677f15274216e540a536da3e2")
        self.assertEqual(pc, self.index["pinned_commits"])
        self.assertEqual(pc, self.evidence["pinned_commits"])

        rd = self.index["verified_v327_runtime_digests"]
        self.assertTrue(rd["all_10_governed_modules_match_signoff"])
        self.assertTrue(rd["executor_code_bundle_match_signoff"])
        self.assertTrue(rd["dependency_fingerprint_match_signoff"])
        self.assertEqual(len(rd["governed_runtime_module_sha256"]), 10)
        self.assertEqual(rd["executor_code_bundle_sha256"], "6cedf862be5d0080077dcbe9c93b5243acf61c0770fbbae302324672bcb4ab2c")
        self.assertEqual(rd["dependency_fingerprint_sha256_wsl2_kicad909"], "d1cd846e55be30615c680f4cb5006852513151176c9b831a7b4679cd0573a586")

    def test_q01_v326_reproduced_and_v327_closed(self) -> None:
        q1p = self.evidence["Q01_original_counterexample_parity"]["posix_proof01_to_03"]
        q1w = self.evidence["Q01_original_counterexample_parity"]["windows_ntfs_proof04"]
        self.assertTrue(q1p["v326_original"]["PROOF_01"]["defect_reproduced_0B_deadlock"])
        self.assertTrue(q1p["v327_candidate"]["PROOF_01"]["remediated_clean_recovery"])
        self.assertTrue(q1p["v326_original"]["PROOF_02"]["defect_reproduced_silent_destruction"])
        self.assertTrue(q1p["v327_candidate"]["PROOF_02"]["remediated_honest_propagation_and_recovery"])
        self.assertTrue(q1p["v326_original"]["PROOF_03"]["defect_reproduced_bypass_and_false_flag"])
        self.assertTrue(q1p["v327_candidate"]["PROOF_03"]["remediated_strict_coordination"])
        self.assertTrue(q1w["v326_original"]["defect_reproduced_false_durably_committed"])
        self.assertTrue(q1w["v327_candidate"]["remediated_never_trusts_unflushed_and_recovers"])

    def test_q02_q04_adversarial_and_7cli_kicad9_verified(self) -> None:
        qp = self.evidence["Q02_and_Q04_independent_persistence_7cli_and_adversarial"]["posix_wsl2_kicad9"]
        qw = self.evidence["Q02_and_Q04_independent_persistence_7cli_and_adversarial"]["windows_native_ntfs"]
        # 6-step proof commit: steps 1..6a all fail-closed pre-recovery and recover cleanly
        m01 = qp["ADV_M01_6step_proof_commit_matrix"]
        for k in (
            "step1_proof_tmp_open_eio", "step2_proof_file_fsync_eio",
            "step3a_barrier_replace_eio", "step3b_barrier_dir_fsync_eio",
            "step4_proof_replace_eio", "step5_proof_dir_fsync_eio", "step6a_barrier_unlink_eio",
        ):
            self.assertFalse(m01[k]["fresh_subproc_pre_recovery"]["ok"], k)
            self.assertEqual(m01[k]["recover_rc"], 0, k)
            self.assertTrue(m01[k]["fresh_subproc_post_recovery"]["ok"], k)
            self.assertGreater(m01[k]["proof_bytes"], 0, k)

        # Static audit + 7 CLIs + valid apply
        m04 = qp["ADV_M04_static_and_7cli_kicad9"]
        self.assertTrue(m04["static_audit"]["verify_only_clean"])
        self.assertEqual(m04["static_audit"]["os_ftruncate_calls_in_halo_trust_core"], 0)
        self.assertTrue(m04["all_7_clis_blocked_and_zero_output_written"])
        self.assertEqual(m04["production_formal_path_without_isolated_mode"]["rc"], 3)
        self.assertEqual(m04["valid_isolated_apply_after_recovery"]["rc"], 0)
        self.assertTrue(m04["valid_isolated_apply_after_recovery"]["output_created"])

        # Native Windows NTFS
        self.assertTrue(qw["all_windows_production_blocked_rc3"])
        for c in ("tmp_open_eio", "file_fsync_eio", "replace_eio"):
            self.assertEqual(qw["windows_stage4_matrix"][c]["proof_phase_on_disk"], "PENDING_REPLACE_AND_DIR_FSYNC")
            self.assertEqual(qw["windows_stage4_matrix"][c]["load_pre_recovery"][1], 3)
            self.assertEqual(qw["windows_stage4_matrix"][c]["recover_rc"], 0)

        # New non-blocking edge finding reproduced on both platforms
        self.assertTrue(qp["ADV_M02_rollback_and_stacked_faults"]["M02c_pre_proof_upgrade_stage2_replace_eio_NEW_EDGE"]["reproduced_metadata_misreport_fail_closed"])
        self.assertTrue(qw["windows_M02c_pre_proof_upgrade_stage2_replace_eio"]["dangling_pending_proof_left"])

    def test_q03_raw_36_of_38_preserved_and_semantic_equivalence(self) -> None:
        q3p = self.evidence["Q03_historical_and_v327_regressions"]["posix_wsl2_kicad9"]
        q3w = self.evidence["Q03_historical_and_v327_regressions"]["windows_native_ntfs"]
        self.assertEqual(q3p["unmodified_suites"]["v327_proof_atomicity_matrix"]["raw_exit_code"], 0)
        self.assertEqual(q3p["unmodified_suites"]["v326_dirfsync_regression_unmodified"]["raw_exit_code"], 1)
        self.assertEqual(q3p["unmodified_suites"]["v325_checkpoint_regression_unmodified"]["raw_exit_code"], 1)
        self.assertEqual(q3p["unmodified_suites"]["v324_ledger_qa_regression_unmodified"]["raw_exit_code"], 0)
        self.assertEqual(q3p["qa_semantic_equivalence_version_audit"]["v326_qa_copy_version_aware"]["rc"], 0)
        self.assertEqual(q3p["qa_semantic_equivalence_version_audit"]["v325_qa_copy_version_aware"]["rc"], 0)
        self.assertEqual(q3w["raw_total_passed"], 8)
        self.assertEqual(q3w["raw_total_tests"], 8)

    def test_stage1_recommendation_and_governance_boundaries(self) -> None:
        rec = self.signoff["stage1_independent_qa_recommendation"]
        self.assertEqual(rec["recommendation"], "RECOMMEND_STAGE1_SCOPED_ADMISSION_POSIX_ISOLATED_ONLY")
        self.assertFalse(rec["qa_self_authorized"])
        self.assertEqual(self.signoff["item_verdicts"]["R1K-EDA-PROOF-04_windows_production"], "BLOCKED")
        self.assertEqual(self.signoff["item_verdicts"]["real_physical_host_power_loss_testing"], "NOT_RUN")
        self.assertEqual(self.signoff["item_verdicts"]["stages_2_to_7_and_production_deployment"], "BLOCKED")
        g = self.signoff["governance_baselines_preserved"]
        self.assertEqual(g["formal_gates_total"], 38)
        self.assertEqual(g["formal_gates_breakdown"], {"PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1})
        self.assertEqual(g["snap_1_status"], "BLOCKED")
        self.assertFalse(g["formal_routing_authorized"])


if __name__ == "__main__":
    unittest.main()
