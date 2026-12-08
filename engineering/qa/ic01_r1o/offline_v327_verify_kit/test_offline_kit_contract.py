#!/usr/bin/env python3
"""
Contract Regression Tests for R1N-GPT-QA-01 (Strict Offline Verifier Contract v2.0).
Proves ALL 5 required counterexamples & positive cases:
  1) Missing dependency (`pcbnew` absent on POSIX) -> PARTIAL (rc=2), NEVER rc=0 / all_checks_passed=True
  2) Missing `pass` field or missing required check -> FAIL (rc=1), NEVER defaults to True
  3) Wrong dependency fingerprint -> FAIL (rc=1), NEVER rc=0 / all_checks_passed=True
  4) Actual check failure -> FAIL (rc=1), all_checks_passed=False
  5) Real genuine execution on current native platform -> PASS (rc=0, all_checks_passed=True)
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT_DIR))
import verify_v327_offline as v327  # noqa: E402


class TestOfflineKitStrictContract(unittest.TestCase):
    def test_01_missing_pass_field_never_defaults_true(self) -> None:
        # Exact regression for R1N-GPT-QA-01 (`v.get("pass", True)` bug!)
        checks = {
            "DIGEST_AND_STATIC_INTEGRITY": {"status": "PASS", "pass": True},
            "DEPENDENCY_FINGERPRINT_WSL2_KICAD909": {"status": "PASS", "pass": True},
            "PROOF_01_step5_barrier_fail_closed_and_recover": {"status": "PASS", "pass": True},
            "PROOF_02_stacked_replace_cleanup_eio": {"status": "PASS", "pass": True},
            "PROOF_03_mutual_pending_and_sync_pending": {"status": "PASS", "pass": True},
            "ALL_7_KICAD9_CLIS_BARRIER_BLOCK": {"status": "NOT_RUN_PCBNEW_MISSING"},  # Missing `pass`!
        }
        res = v327.evaluate_verification_contract("posix_kicad9", checks)
        self.assertEqual(res["overall_status"], "FAIL")
        self.assertEqual(res["exit_code"], 1)
        self.assertFalse(res["all_checks_passed"])
        self.assertTrue(any("MISSING_OR_NONBOOL_PASS_FIELD" in r for r in res["reasons"]))

    def test_02_missing_required_check_fails(self) -> None:
        checks = {
            "DIGEST_AND_STATIC_INTEGRITY": {"status": "PASS", "pass": True},
        }
        res = v327.evaluate_verification_contract("posix_kicad9", checks)
        self.assertEqual(res["overall_status"], "FAIL")
        self.assertEqual(res["exit_code"], 1)
        self.assertFalse(res["all_checks_passed"])
        self.assertTrue(any("MISSING_REQUIRED_CHECK" in r for r in res["reasons"]))

    def test_03_not_run_or_missing_pcbnew_returns_partial_rc2(self) -> None:
        checks = {
            "DIGEST_AND_STATIC_INTEGRITY": {"status": "PASS", "pass": True},
            "DEPENDENCY_FINGERPRINT_WSL2_KICAD909": {"status": "NOT_RUN", "pass": False},
            "PROOF_01_step5_barrier_fail_closed_and_recover": {"status": "PASS", "pass": True},
            "PROOF_02_stacked_replace_cleanup_eio": {"status": "PASS", "pass": True},
            "PROOF_03_mutual_pending_and_sync_pending": {"status": "PASS", "pass": True},
            "ALL_7_KICAD9_CLIS_BARRIER_BLOCK": {"status": "NOT_RUN", "pass": False},
        }
        res = v327.evaluate_verification_contract("posix_kicad9", checks)
        self.assertEqual(res["overall_status"], "PARTIAL")
        self.assertEqual(res["exit_code"], 2)
        self.assertFalse(res["all_checks_passed"])

    def test_04_blocked_prerequisite_returns_blocked_rc3(self) -> None:
        checks = {
            "DIGEST_AND_STATIC_INTEGRITY": {"status": "PASS", "pass": True},
            "PROOF_04_windows_ntfs_isolated_and_prod_block": {"status": "BLOCKED", "pass": False},
        }
        res = v327.evaluate_verification_contract("windows_ntfs", checks)
        self.assertEqual(res["overall_status"], "BLOCKED")
        self.assertEqual(res["exit_code"], 3)
        self.assertFalse(res["all_checks_passed"])

    def test_05_wrong_dependency_fingerprint_fails_rc1(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", override_expected_fingerprint="0" * 64)
            self.assertEqual(rep["overall_status"], "FAIL")
            self.assertEqual(rep["exit_code"], 1)
            self.assertFalse(rep["all_checks_passed"])
            self.assertFalse(rep["checks"]["DEPENDENCY_FINGERPRINT_WSL2_KICAD909"]["pass"])
        else:
            # Cross-OS profile check on Windows -> BLOCKED (rc=3), NEVER PASS
            rep = v327.run_verification(profile="posix_kicad9")
            self.assertEqual(rep["overall_status"], "BLOCKED")
            self.assertEqual(rep["exit_code"], 3)
            self.assertFalse(rep["all_checks_passed"])

    def test_06_simulated_missing_pcbnew_on_posix_returns_partial_rc2(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", simulate_missing_pcbnew=True)
            self.assertEqual(rep["overall_status"], "PARTIAL")
            self.assertEqual(rep["exit_code"], 2)
            self.assertFalse(rep["all_checks_passed"])
            self.assertEqual(rep["checks"]["ALL_7_KICAD9_CLIS_BARRIER_BLOCK"]["status"], "NOT_RUN")

    def test_07_real_native_platform_genuine_pass_rc0(self) -> None:
        rep = v327.run_verification(profile="auto")
        self.assertEqual(rep["overall_status"], "PASS", f"Expected PASS: {rep}")
        self.assertEqual(rep["exit_code"], 0)
        self.assertTrue(rep["all_checks_passed"])
        self.assertTrue(rep["checks"]["DIGEST_AND_STATIC_INTEGRITY"]["all_10_modules_match"])
        self.assertTrue(rep["checks"]["DIGEST_AND_STATIC_INTEGRITY"]["bundle_sha256_match"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
