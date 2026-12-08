import hashlib
import json
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class TestIC01R1KDeliverables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.signoff = json.loads((BASE_DIR / "SIGNOFF.json").read_text(encoding="utf-8"))
        cls.matrix = json.loads((BASE_DIR / "R1K_DEFECT_AND_ADMISSION_MATRIX.json").read_text(encoding="utf-8"))
        cls.evidence = json.loads((BASE_DIR / "R1K_VERIFICATION_EVIDENCE.json").read_text(encoding="utf-8"))
        cls.log_text = (BASE_DIR / "R1K_NATIVE_TEST_LOG.txt").read_text(encoding="utf-8")

    def test_01_all_deliverable_files_present_and_pure_lf(self):
        expected = [
            "SIGNOFF.json",
            "R1K_DEFECT_AND_ADMISSION_MATRIX.json",
            "R1K_VERIFICATION_EVIDENCE.json",
            "R1K_NATIVE_TEST_LOG.txt",
            "qa_r1k_eda_v326_independent_audit.py",
            "qa_r1k_windows_ntfs_audit.py",
            "test_ic01_r1k_deliverables.py",
        ]
        for fname in expected:
            p = BASE_DIR / fname
            self.assertTrue(p.exists(), f"Missing deliverable: {fname}")
            self.assertNotIn(b"\r\n", p.read_bytes(), f"CRLF detected in {fname}")

    def test_02_pinned_commits_and_governance_redlines(self):
        self.assertEqual(self.signoff["task_id"], "IC01-R1-K-01")
        self.assertEqual(self.signoff["window"], "01_QA")
        self.assertEqual(self.signoff["branch"], "agent/qa-02")
        self.assertEqual(self.signoff["starting_head"], "684702c7c579a6bedbdae02c00173506b032cdb8")
        self.assertEqual(self.signoff["tested_eda_candidate_commit"], "c51f9415c79f1afb8b3e1d0a0587782ad4c24cff")
        self.assertEqual(self.signoff["comparison_v325_commit"], "2ea4779aef389d5b846d38280ea2cd12793d311e")
        self.assertEqual(self.signoff["pinned_inputs"]["central_r1k_commit"], "743c3883c7eece845107400c30b06608f5452cda")
        gov = self.signoff["preserved_governance"]
        self.assertEqual(gov["formal_gates_total"], 38)
        self.assertEqual(gov["formal_gates_breakdown"], {"PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1})
        self.assertFalse(gov["formal_gates_modified_by_qa"])
        self.assertFalse(gov["formal_routing_authorized"])
        self.assertEqual(gov["stages_2_to_7_status"], "BLOCKED")
        self.assertEqual(gov["snap1_status"], "BLOCKED")
        self.assertEqual(gov["manufacturing_release_status"], "NOT FROZEN / NOT FOR FAB")
        self.assertFalse(gov["jlc_cli_research_branch_treated_as_tested_version"])
        self.assertFalse(gov["production_ledger_or_keys_touched"])
        self.assertFalse(gov["eda06_source_modified_by_qa"])

    def test_03_v325_dirfsync_repro_and_v326_fix_verified(self):
        k1 = self.evidence["qa_independent_wsl2"]["QA_K01_v325_repro_vs_v326_fix"]
        self.assertTrue(k1["v325_reproduction"]["v325_false_idempotent_success_reproduced"])
        self.assertTrue(k1["v326_remediation"]["remediation_verified"])
        self.assertEqual(k1["v326_remediation"]["first_call_err"], ["REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED", 3])
        self.assertEqual(k1["v326_remediation"]["proof_phase_during_fault"], "PENDING_REPLACE_AND_DIR_FSYNC")
        self.assertEqual(k1["v326_remediation"]["proof_phase_after_recovery"], "DURABLY_COMMITTED")

    def test_04_new_durability_proof_counterexamples_reproduced(self):
        k5 = self.evidence["qa_independent_wsl2"]["QA_K05_adversarial_proof_boundary_probes"]
        self.assertTrue(k5["CE_PROOF_01_stage4_proof_fsync_deadlock"]["reproduced_permanent_recovery_deadlock"])
        self.assertEqual(k5["CE_PROOF_01_stage4_proof_fsync_deadlock"]["checkpoint"]["proof_file_truncated_to_bytes"], 0)
        self.assertEqual(k5["CE_PROOF_01_stage4_proof_fsync_deadlock"]["ledger"]["proof_file_truncated_to_bytes"], 0)
        self.assertTrue(k5["CE_PROOF_02_pre_replace_cleanup_destroys_prior_proof"]["reproduced_silent_prior_proof_destruction"])
        self.assertEqual(k5["CE_PROOF_02_pre_replace_cleanup_destroys_prior_proof"]["prior_valid_proof_destroyed_to_bytes"], 0)
        self.assertTrue(k5["CE_PROOF_03_recovery_asymmetry_and_flag"]["part_a_unproven_ledger_bypass"]["cp_marked_durably_committed_while_ledger_unproven"])
        self.assertTrue(k5["CE_PROOF_03_recovery_asymmetry_and_flag"]["part_b_checkpoint_seal_required_flag"]["flag_inconsistency_reproduced"])
        self.assertTrue(k5["CE_PROOF_04_proof_integrity_guards"]["all_rejected_fail_closed"])
        self.assertEqual(self.signoff["overall_r1k_verdict"], "REWORK")
        self.assertEqual(self.signoff["stage1_technical_admission_recommendation"], "REWORK_REQUIRED_BEFORE_STAGE1_ADMISSION")
        self.assertFalse(self.signoff["explicit_decisions"]["recommend_stage1_admission_for_c51f9415"])

    def test_05_v325_raw_5of6_preserved_and_native_matrices_verified(self):
        mats = self.evidence["unmodified_native_matrices"]
        self.assertEqual(mats["v326_wsl2_kicad9"]["returncode"], 0)
        self.assertEqual(mats["v326_wsl2_kicad9"]["summary"]["passed_count"], 11)
        self.assertEqual(mats["v326_wsl2_kicad9"]["summary"]["total_count"], 11)
        # Preserve raw v3.2.5 5/6 rc=1 failure record verbatim!
        self.assertEqual(mats["v325_wsl2_kicad9"]["returncode"], 1)
        self.assertEqual(mats["v325_wsl2_kicad9"]["summary"]["passed_count"], 5)
        self.assertEqual(mats["v325_wsl2_kicad9"]["summary"]["total_count"], 6)
        self.assertEqual(len(mats["v325_wsl2_kicad9"]["summary"]["failed_tests"]), 1)
        self.assertIn("SEC-I06", mats["v325_wsl2_kicad9"]["summary"]["failed_tests"][0]["test_id"])
        self.assertEqual(mats["v324_wsl2_kicad9"]["returncode"], 0)
        self.assertEqual(mats["v324_wsl2_kicad9"]["summary"]["passed_count"], 7)
        self.assertEqual(mats["v326_win_ntfs"]["returncode"], 0)
        self.assertEqual(mats["v325_win_ntfs"]["returncode"], 0)
        self.assertEqual(mats["v324_win_ntfs"]["returncode"], 0)
        self.assertTrue(self.evidence["qa_independent_win_ntfs"]["all_production_blocked_rc3"])
        self.assertTrue(self.evidence["qa_independent_win_ntfs"]["win_stage4_proof_commit_eio"]["windows_leaves_durably_committed_falsely_on_fsync_eio"])

    def test_06_dec09_digests_and_matrix_counts_consistent(self):
        k6 = self.evidence["qa_independent_wsl2"]["QA_K06_dec09_and_runtime_audit"]
        self.assertTrue(k6["runtime_digests_check"]["code_bundle_matches_signoff"])
        self.assertTrue(k6["runtime_digests_check"]["dep_fp_matches_signoff"])
        self.assertTrue(k6["all_10_runtime_modules_match_signoff"])
        self.assertTrue(k6["verify_only_runtime_invariant"]["clean_verify_only"])
        self.assertTrue(k6["dec09_dual_root_audit"]["disjoint_isolated_roots_ok"])
        self.assertTrue(k6["dec09_dual_root_audit"]["colluding_shared_key_rejected"])
        self.assertTrue(k6["dec09_dual_root_audit"]["production_master_root_blocked"])
        self.assertTrue(k6["dec09_dual_root_audit"]["production_qa_root_blocked"])

        counts = {"PASS_SCOPED": 0, "REWORK": 0, "BLOCKED": 0}
        for item in self.matrix["items"]:
            counts[item["verdict"]] += 1
        self.assertEqual(counts, self.matrix["summary_counts"])

        for rel, exp_sha in self.evidence["qa_independent_test_sources_sha256"].items():
            fname = Path(rel).name
            self.assertEqual(hashlib.sha256((BASE_DIR / fname).read_bytes()).hexdigest(), exp_sha)


if __name__ == "__main__":
    unittest.main()
