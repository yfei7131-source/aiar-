#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import unittest

BASE = pathlib.Path(__file__).resolve().parent


class TestIC01R1PDeliverables(unittest.TestCase):
    def test_required_files_exist_and_no_nested_zip(self) -> None:
        required = [
            "SIGNOFF.json",
            "FIXED_INPUT_INDEX.json",
            "R1P_POWER_R1O_INDEPENDENT_VERIFICATION_MATRIX.json",
            "R1P_7CLI_FAILURE_CODE_AND_POSCTRL_MATRIX.json",
            "R1P_EDA_STAGE1_ADMISSION_EVIDENCE.json",
            "R1P_VERIFICATION_EVIDENCE.json",
            "R1P_NATIVE_EXECUTION_LOG.txt",
            "README.md",
            "qa_r1p_pq1_power_verify.py",
            "qa_r1p_edge01_edge02_audit.py",
            "offline_v327_verify_kit/FROZEN_7CLI_CONTRACT.json",
            "offline_v327_verify_kit/verify_v327_offline.py",
            "offline_v327_verify_kit/test_offline_kit_contract.py",
            "offline_v327_verify_kit/EXPECTED_DIGESTS_AND_DEPS.json",
            "offline_v327_verify_kit/OFFLINE_KIT_README.md",
        ]
        for rel in required:
            self.assertTrue((BASE / rel).is_file(), f"Missing {rel}")
        self.assertEqual(list(BASE.rglob("*.zip")), [])

    def test_signoff_verdicts_and_governance_redlines(self) -> None:
        s = json.loads((BASE / "SIGNOFF.json").read_text(encoding="utf-8"))
        self.assertEqual(s["task_id"], "IC01-R1-P-01")
        self.assertEqual(s["starting_head_commit"], "8bf74a8d62ea53a915bb6933d893068f990ba6d6")
        sv = s["separate_verdicts"]
        self.assertEqual(sv["pq1_power_r1o_independent_verdict"], "CONDITIONAL_MODEL_PARTIAL_CLOSURE_REWORK_REQUIRED")
        self.assertEqual(sv["pq2_qa_7cli_binding_and_posctrl_verdict"], "CLOSED_VERIFIED_PASS")
        self.assertEqual(sv["pq3_eda_v327_stage1_admission_verdict"], "RECOMMEND_STAGE1_SCOPED_ADMISSION_POSIX_ISOLATED_ONLY")
        self.assertFalse(sv["pq3_eda_v327_stage1_self_activated"])
        red = s["preserved_governance_redlines"]
        self.assertEqual(red["formal_38_gates"], {"PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1})
        self.assertEqual(red["DEC_01_to_DEC_58"], "PRESERVED")
        self.assertEqual(red["M09"], "FAIL")
        self.assertFalse(s["platform_and_scope_boundaries"]["formal_routing_authorized"])

    def test_10_runtime_modules_untouched_sha256(self) -> None:
        exp = json.loads((BASE / "offline_v327_verify_kit/EXPECTED_DIGESTS_AND_DEPS.json").read_text(encoding="utf-8"))
        rt = BASE / "offline_v327_verify_kit/runtime"
        for rel, expected_sha in exp["governed_runtime_module_sha256"].items():
            self.assertEqual(hashlib.sha256((rt / rel).read_bytes()).hexdigest(), expected_sha)

    def test_pq1_power_matrix_and_2us_root_cause(self) -> None:
        pm = json.loads((BASE / "R1P_POWER_R1O_INDEPENDENT_VERIFICATION_MATRIX.json").read_text(encoding="utf-8"))
        self.assertTrue(pm["all_22_master_r1o_netlists_reproduced_rc0"])
        self.assertAlmostEqual(pm["o03_independent_energy_ledger_and_2us_root_cause"]["route_a_100mw_5us_520ms"]["v3v3_min_V"], 3.107833, places=5)
        rc2u = pm["o03_independent_energy_ledger_and_2us_root_cause"]["qa_root_cause_of_route_a_2us_276uJ_residual_anomaly"]["probe_metrics"]
        self.assertAlmostEqual(rc2u["bk3_err_mW"], 0.0, places=3)
        self.assertGreater(rc2u["bk18_err_mW"], 0.5)
        self.assertGreater(rc2u["extrapolated_520ms_residual_uJ"], 270.0)

    def test_pq2_7cli_binding_and_7_of_7_positive_controls(self) -> None:
        m = json.loads((BASE / "R1P_7CLI_FAILURE_CODE_AND_POSCTRL_MATRIX.json").read_text(encoding="utf-8"))
        self.assertEqual(m["verdict"], "CLOSED_VERIFIED_PASS")
        ex = m["native_wsl2_kicad909_execution"]
        self.assertEqual((ex["overall_status"], ex["exit_code"], ex["all_checks_passed"]), ("PASS", 0, True))
        self.assertTrue(ex["negative_7cli_failure_code_binding"]["pass"])
        self.assertEqual(len(ex["negative_7cli_failure_code_binding"]["per_cli"]), 7)
        self.assertTrue(ex["positive_7cli_fault_free_controls"]["all_7_passed_rc0"])
        self.assertEqual(len(ex["positive_7cli_fault_free_controls"]["per_cli"]), 7)
        self.assertTrue(ex["live_wrong_permission_counterexample"]["distinct_from_barrier_failure_code"])

    def test_pq3_edge01_5timepoints_and_edge02_ast(self) -> None:
        e = json.loads((BASE / "R1P_EDA_STAGE1_ADMISSION_EVIDENCE.json").read_text(encoding="utf-8"))
        inv = e["edge01_5_timepoint_and_edge02_ast_audit"]["posix_wsl2_kicad909"]["R1M_QA_EDGE_01"]["invariants"]
        for k, v in inv.items():
            self.assertTrue(v, f"EDGE-01 invariant failed: {k}")
        self.assertEqual(e["edge01_5_timepoint_and_edge02_ast_audit"]["posix_wsl2_kicad909"]["R1M_QA_EDGE_02"]["runtime_cli_caller_count"], 0)

    def test_contract_v3_unit_tests_pass(self) -> None:
        kit = BASE / "offline_v327_verify_kit"
        if os.name == "nt":
            r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(kit), "-p", "test_offline_kit_contract.py", "-v"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"Windows contract suite failed: {r.stdout} | {r.stderr}")
        else:
            # On POSIX, run fast contract & counterexample suite (tests 1-11); full live 7-CLI positive control verified separately in R1P_7CLI_FAILURE_CODE_AND_POSCTRL_MATRIX.json
            tests = [
                f"test_offline_kit_contract.TestOfflineKitContractV3.{fn}" for fn in (
                    "test_01_missing_pass_field_fails_rc1",
                    "test_02_missing_required_check_fails_rc1",
                    "test_03_not_run_returns_partial_rc2",
                    "test_04_blocked_returns_blocked_rc3",
                    "test_05_rc3_with_wrong_failure_code_rejected",
                    "test_06_rc3_with_unparsed_json_or_missing_failure_code_rejected",
                    "test_07_wrong_auth_or_permission_failure_rejected_as_barrier",
                    "test_08_no_fault_injected_rc0_fails_negative_binding",
                    "test_09_clean_7cli_binding_passes",
                    "test_10_wrong_dependency_fingerprint_or_wrong_os",
                    "test_11_simulated_missing_pcbnew_on_posix_returns_partial_rc2",
                )
            ]
            r = subprocess.run([sys.executable, "-m", "unittest"] + tests + ["-v"], cwd=kit, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"POSIX contract suite failed: {r.stdout} | {r.stderr}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
