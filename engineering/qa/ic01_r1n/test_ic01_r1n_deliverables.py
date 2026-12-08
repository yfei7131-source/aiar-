#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import unittest

BASE = pathlib.Path(__file__).resolve().parent


class TestIC01R1NDeliverables(unittest.TestCase):
    def test_required_files_exist_and_no_nested_zip(self) -> None:
        required = [
            "SIGNOFF.json",
            "R1N_FIXED_INPUT_INDEX.json",
            "R1N_EDA_REMAINING_ADMISSION_MATRIX.json",
            "R1N_POWER_R1M_VERIFICATION_MATRIX.json",
            "R1N_FOLLOWUP_ACCEPTANCE_CHECKLIST.json",
            "R1N_VERIFICATION_EVIDENCE.json",
            "R1N_NATIVE_EXECUTION_LOG.txt",
            "README.md",
            "offline_v327_verify_kit/verify_v327_offline.py",
            "offline_v327_verify_kit/EXPECTED_DIGESTS_AND_DEPS.json",
            "offline_v327_verify_kit/OFFLINE_KIT_README.md",
        ]
        for rel in required:
            self.assertTrue((BASE / rel).is_file(), f"Missing {rel}")
        zips = list(BASE.rglob("*.zip"))
        self.assertEqual(zips, [], f"Nested zip forbidden: {zips}")

    def test_signoff_separate_verdicts_and_redlines(self) -> None:
        s = json.loads((BASE / "SIGNOFF.json").read_text(encoding="utf-8"))
        self.assertEqual(s["task_id"], "IC01-R1-N-01")
        self.assertEqual(s["starting_head_commit"], "470596aae272e0e285464fc4db987b8e3be90009")
        sv = s["separate_verdicts"]
        self.assertEqual(sv["eda_v327_stage1_admission_verdict"], "RECOMMEND_STAGE1_SCOPED_ADMISSION_POSIX_ISOLATED_ONLY")
        self.assertFalse(sv["eda_v327_stage1_self_activated"])
        self.assertEqual(sv["power_r1m_verification_verdict"], "REJECT_JOINT_ADMISSION_REWORK_REQUIRED")
        self.assertEqual(sv["eda_v327_edge_defects"]["R1M-QA-EDGE-01"]["severity"], "P2_LOW")
        self.assertEqual(sv["eda_v327_edge_defects"]["R1M-QA-EDGE-02"]["severity"], "INFO_LOW")
        red = s["preserved_governance_redlines"]
        self.assertEqual(red["formal_38_gates"], {"PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1})
        self.assertEqual(red["M09"], "FAIL")
        self.assertEqual(red["T02"], "OPEN")
        self.assertEqual(red["SNAP_1"], "BLOCKED")
        self.assertFalse(s["platform_and_scope_boundaries"]["formal_routing_authorized"])
        self.assertEqual(s["platform_and_scope_boundaries"]["windows_production"], "BLOCKED")
        self.assertEqual(s["platform_and_scope_boundaries"]["real_physical_power_loss"], "NOT_RUN")

    def test_eda_matrix_and_10_module_digests(self) -> None:
        em = json.loads((BASE / "R1N_EDA_REMAINING_ADMISSION_MATRIX.json").read_text(encoding="utf-8"))
        self.assertTrue(em["q01_integrity_and_offline_kit"]["all_10_module_sha256_match"])
        self.assertEqual(em["q01_integrity_and_offline_kit"]["os_ftruncate_calls"], 0)
        self.assertTrue(em["q02_edge_audit_and_reevaluation"]["R1M-QA-EDGE-01"]["all_7_real_kicad909_clis_blocked_rc3"])
        self.assertFalse(em["q02_edge_audit_and_reevaluation"]["R1M-QA-EDGE-01"]["unproven_state_ever_trusted"])
        self.assertFalse(em["q02_edge_audit_and_reevaluation"]["R1M-QA-EDGE-01"]["permanently_blocked"])
        self.assertEqual(em["q02_edge_audit_and_reevaluation"]["R1M-QA-EDGE-02"]["static_runtime_caller_scan"]["runtime_cli_caller_count"], 0)

        exp = json.loads((BASE / "offline_v327_verify_kit/EXPECTED_DIGESTS_AND_DEPS.json").read_text(encoding="utf-8"))
        rt = BASE / "offline_v327_verify_kit/runtime"
        for rel, expected_sha in exp["governed_runtime_module_sha256"].items():
            actual = hashlib.sha256((rt / rel).read_bytes()).hexdigest()
            self.assertEqual(actual, expected_sha, f"Digest mismatch: {rel}")

    def test_power_matrix_native_ngspice42_proofs(self) -> None:
        pm = json.loads((BASE / "R1N_POWER_R1M_VERIFICATION_MATRIX.json").read_text(encoding="utf-8"))
        self.assertEqual(pm["overall_power_verdict"], "REJECT_JOINT_ADMISSION_REWORK_REQUIRED")
        d1 = pm["r1m_gpt_hw_defects"]["R1M-GPT-HW-01"]["native_ngspice42_evidence"]
        self.assertGreater(d1["standalone_M01_A2_100mW_true_500ms_dwell_vmin_V"], 3.0)
        self.assertLess(d1["joint_M01_A2_100mW_plus_M02B2_10p2mW_vmin_V"], 0.1)
        self.assertLess(d1["joint_M01_A2_100mW_plus_M02B2_2p75mA_vmin_V"], 0.1)
        self.assertGreater(d1["joint_M01_B_80mW_plus_M02B2_10p2mW_vmin_V"], 3.0)
        d3 = pm["r1m_gpt_hw_defects"]["R1M-GPT-HW-03"]["native_ngspice42_evidence"]
        self.assertGreater(d3["d2_100us_OPT_EN_max_V"], 2.5)
        self.assertGreater(d3["d2_1ms_SDMODE_R_max_V"], 1.0)
        d5 = pm["r1m_gpt_hw_defects"]["R1M-GPT-HW-05"]["native_ngspice42_evidence"]
        self.assertLess(d5["m02_ramp_r50p0_192k_m02b2_pk_A"], -0.010)

    def test_followup_checklist_not_preemptive(self) -> None:
        fc = json.loads((BASE / "R1N_FOLLOWUP_ACCEPTANCE_CHECKLIST.json").read_text(encoding="utf-8"))
        self.assertFalse(fc["preemptive_acceptance_of_r1n_candidates"])
        self.assertEqual(len(fc["mandatory_entry_criteria_for_next_power_candidate"]), 5)

    def test_offline_kit_executes_cleanly_on_current_platform(self) -> None:
        kit_script = BASE / "offline_v327_verify_kit/verify_v327_offline.py"
        r = subprocess.run([sys.executable, str(kit_script)], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, f"Offline kit failed: {r.stdout}\n{r.stderr}")
        # Extract JSON block from stdout (skipping any wxWidgets debug lines on WSL2)
        idx = r.stdout.find("{")
        self.assertGreaterEqual(idx, 0)
        payload = json.loads(r.stdout[idx:])
        self.assertTrue(payload["all_checks_passed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
