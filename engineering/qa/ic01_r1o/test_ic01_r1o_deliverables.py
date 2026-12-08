#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import unittest

BASE = pathlib.Path(__file__).resolve().parent


class TestIC01R1ODeliverables(unittest.TestCase):
    def test_required_files_exist_and_no_nested_zip(self) -> None:
        required = [
            "SIGNOFF.json",
            "R1O_FIXED_INPUT_INDEX.json",
            "R1O_POWER_R1N_INDEPENDENT_VERIFICATION_MATRIX.json",
            "R1O_QA_ENTRY_REGRESSION_MATRIX.json",
            "R1O_EDA_STAGE1_ADMISSION_EVIDENCE.json",
            "R1O_VERIFICATION_EVIDENCE.json",
            "R1O_NATIVE_EXECUTION_LOG.txt",
            "README.md",
            "qa_r1o_edge01_edge02_audit.py",
            "qa_r1o_oq1_power_verify.py",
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
        self.assertEqual(s["task_id"], "IC01-R1-O-01")
        self.assertEqual(s["starting_head_commit"], "aa49b3759d5e4f5985be80006675805235f751ff")
        sv = s["separate_verdicts"]
        self.assertEqual(sv["power_r1n_independent_verdict"], "CONDITIONAL_MODEL_PARTIAL_CLOSURE_REWORK_REQUIRED")
        self.assertEqual(sv["qa_entry_defects_verdict"], "CLOSED_VERIFIED_PASS")
        self.assertEqual(sv["eda_v327_stage1_admission_verdict"], "RECOMMEND_STAGE1_SCOPED_ADMISSION_POSIX_ISOLATED_ONLY")
        self.assertFalse(sv["eda_v327_stage1_self_activated"])
        red = s["preserved_governance_redlines"]
        self.assertEqual(red["formal_38_gates"], {"PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1})
        self.assertEqual(red["DEC_01_to_DEC_50"], "PRESERVED")
        self.assertEqual(red["M09"], "FAIL")
        self.assertFalse(s["platform_and_scope_boundaries"]["formal_routing_authorized"])

    def test_10_runtime_modules_untouched_sha256(self) -> None:
        exp = json.loads((BASE / "offline_v327_verify_kit/EXPECTED_DIGESTS_AND_DEPS.json").read_text(encoding="utf-8"))
        rt = BASE / "offline_v327_verify_kit/runtime"
        for rel, expected_sha in exp["governed_runtime_module_sha256"].items():
            self.assertEqual(hashlib.sha256((rt / rel).read_bytes()).hexdigest(), expected_sha)

    def test_power_matrix_oq1_key_metrics(self) -> None:
        pm = json.loads((BASE / "R1O_POWER_R1N_INDEPENDENT_VERIFICATION_MATRIX.json").read_text(encoding="utf-8"))
        self.assertTrue(pm["all_21_master_r1n_netlists_reproduced_rc0"])
        self.assertGreater(pm["integrated_520ms_and_step_convergence"]["route_a_100mw_5us_full520"]["v3v3_min_V"], 3.10)
        self.assertGreater(pm["integrated_520ms_and_step_convergence"]["route_b_80mw_5us_full520"]["v3v3_min_V"], 3.10)
        self.assertGreater(pm["defect_rulings"]["R1N-GPT-HW-01"]["evidence"]["route_a_100mw_n02c1"]["total_uncounted_ideal_sources_mW"], 0.15)
        self.assertLess(pm["defect_rulings"]["R1L-HW-K03D-TPD-01_AND_80ns_vs_40ns"]["evidence"]["n02_ramp_r50p0_peaks_A"]["n02c1_80n_pk"], -0.014)

    def test_qa_entry_regression_matrix_and_edge01_timepoints(self) -> None:
        qm = json.loads((BASE / "R1O_QA_ENTRY_REGRESSION_MATRIX.json").read_text(encoding="utf-8"))
        self.assertEqual(qm["R1N-GPT-QA-01"]["verdict"], "CLOSED_VERIFIED_PASS")
        self.assertEqual(qm["R1N-GPT-QA-02"]["verdict"], "CLOSED_VERIFIED_PASS")
        inv = qm["R1N-GPT-QA-02"]["posix_wsl2_kicad909_5_timepoint_audit"]["invariants"]
        for k, v in inv.items():
            self.assertTrue(v, f"EDGE-01 invariant failed: {k}")

    def test_offline_kit_contract_suite_passes_on_current_platform(self) -> None:
        r = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", str(BASE / "offline_v327_verify_kit"),
             "-p", "test_offline_kit_contract.py", "-v"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(r.returncode, 0, f"Contract suite failed: {r.stdout} | {r.stderr}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
