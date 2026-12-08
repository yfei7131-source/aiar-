#!/usr/bin/env python3
"""
Contract v3.0 Regression Tests (Closes R1O-GPT-QA-01 & retains R1N-GPT-QA-01).
Covers ALL 12 required negative counterexamples & positive controls:
  1-4) R1N-GPT-QA-01 strict PASS/FAIL/PARTIAL/BLOCKED contract (missing pass field,
       missing required check, NOT_RUN -> PARTIAL rc=2, BLOCKED -> rc=3)
  5-9) R1O-GPT-QA-01 7-CLI failure_code binding counterexamples:
       - Wrong failure_code even when rc=3 -> FAIL (never pass on rc=3 alone!)
       - Missing failure_code / JSON parse error even when rc=3 -> FAIL
       - Wrong permission / wrong auth rejection -> FAIL when checked as barrier rejection
       - No fault injected (rc=0 instead of rc=3) -> FAIL
       - Non-zero output or mutated target/ledger/checkpoint hash -> FAIL
  10) Wrong dependency fingerprint -> FAIL (rc=1) / wrong OS -> BLOCKED (rc=3)
  11) Simulated missing pcbnew on POSIX -> PARTIAL (rc=2)
  12) Real native platform genuine run -> PASS (rc=0, all_checks_passed=True;
      on WSL2 KiCad 9.0.9 runs full 7-CLI failure_code binding + wrong-permission
      distinction + ALL 7 legitimate fault-free positive controls!)
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT_DIR))
import verify_v327_offline as v327  # noqa: E402

FROZEN_7CLI = json.loads((KIT_DIR / "FROZEN_7CLI_CONTRACT.json").read_text(encoding="utf-8"))


def _make_clean_7cli_obs() -> dict:
    return {
        c["cli_id"]: {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "zero_output_files": True,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
        for c in FROZEN_7CLI["clis"]
    }


class TestOfflineKitContractV3(unittest.TestCase):
    def test_01_missing_pass_field_fails_rc1(self) -> None:
        checks = {k: {"status": "PASS", "pass": True} for k in v327.REQUIRED_CHECKS_BY_PROFILE["posix_kicad9"]}
        checks["ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING"] = {"status": "NOT_RUN"}  # missing pass!
        res = v327.evaluate_verification_contract("posix_kicad9", checks)
        self.assertEqual((res["overall_status"], res["exit_code"], res["all_checks_passed"]), ("FAIL", 1, False))

    def test_02_missing_required_check_fails_rc1(self) -> None:
        res = v327.evaluate_verification_contract("posix_kicad9", {"DIGEST_AND_STATIC_INTEGRITY": {"status": "PASS", "pass": True}})
        self.assertEqual((res["overall_status"], res["exit_code"], res["all_checks_passed"]), ("FAIL", 1, False))

    def test_03_not_run_returns_partial_rc2(self) -> None:
        checks = {k: {"status": "PASS", "pass": True} for k in v327.REQUIRED_CHECKS_BY_PROFILE["posix_kicad9"]}
        checks["ALL_7_KICAD9_CLIS_POSITIVE_CONTROL"] = {"status": "NOT_RUN", "pass": False}
        res = v327.evaluate_verification_contract("posix_kicad9", checks)
        self.assertEqual((res["overall_status"], res["exit_code"], res["all_checks_passed"]), ("PARTIAL", 2, False))

    def test_04_blocked_returns_blocked_rc3(self) -> None:
        checks = {
            "DIGEST_AND_STATIC_INTEGRITY": {"status": "PASS", "pass": True},
            "PROOF_04_windows_ntfs_isolated_and_prod_block": {"status": "BLOCKED", "pass": False},
        }
        res = v327.evaluate_verification_contract("windows_ntfs", checks)
        self.assertEqual((res["overall_status"], res["exit_code"], res["all_checks_passed"]), ("BLOCKED", 3, False))

    def test_05_rc3_with_wrong_failure_code_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["4_exec_place"]["actual_failure_code"] = "REPLAY_LEDGER_MISSING_BLOCKED"  # rc is still 3!
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("4_exec_place:FAILURE_CODE_MISMATCH" in v for v in ev["violations"]))

    def test_06_rc3_with_unparsed_json_or_missing_failure_code_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["7_sipi_router"]["json_parsed"] = False
        obs["7_sipi_router"]["actual_failure_code"] = None
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("7_sipi_router:JSON_NOT_PARSED" in v for v in ev["violations"]))

    def test_07_wrong_auth_or_permission_failure_rejected_as_barrier(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["1_v3_apply"]["actual_exit_code"] = 1
        obs["1_v3_apply"]["actual_failure_code"] = "AUTH_OPERATION_NOT_ALLOWED"
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("1_v3_apply:EXIT_CODE_MISMATCH" in v for v in ev["violations"]))
        self.assertTrue(any("1_v3_apply:FAILURE_CODE_MISMATCH" in v for v in ev["violations"]))

    def test_08_no_fault_injected_rc0_fails_negative_binding(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["2_v2_apply"]["actual_exit_code"] = 0
        obs["2_v2_apply"]["actual_failure_code"] = None
        obs["2_v2_apply"]["zero_output_files"] = False
        obs["2_v2_apply"]["ledger_sha256_unchanged"] = False
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("2_v2_apply:NON_ZERO_OUTPUT_CREATED" in v for v in ev["violations"]))
        self.assertTrue(any("2_v2_apply:LEDGER_HASH_MUTATED" in v for v in ev["violations"]))

    def test_09_clean_7cli_binding_passes(self) -> None:
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, _make_clean_7cli_obs())
        self.assertEqual((ev["status"], ev["pass"], ev["violations"]), ("PASS", True, []))

    def test_10_wrong_dependency_fingerprint_or_wrong_os(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", override_expected_fingerprint="0" * 64, skip_positive_controls=True)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("FAIL", 1, False))
            self.assertFalse(rep["checks"]["DEPENDENCY_FINGERPRINT_WSL2_KICAD909"]["pass"])
        else:
            rep = v327.run_verification(profile="posix_kicad9")
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("BLOCKED", 3, False))

    def test_11_simulated_missing_pcbnew_on_posix_returns_partial_rc2(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", simulate_missing_pcbnew=True, skip_positive_controls=True)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("PARTIAL", 2, False))

    def test_12_real_native_platform_genuine_pass_rc0(self) -> None:
        rep = v327.run_verification(profile="auto")
        self.assertEqual(rep["overall_status"], "PASS", f"Expected PASS: {rep}")
        self.assertEqual(rep["exit_code"], 0)
        self.assertTrue(rep["all_checks_passed"])
        if os.name == "posix":
            self.assertTrue(rep["checks"]["ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING"]["pass"])
            self.assertTrue(rep["checks"]["ALL_7_KICAD9_CLIS_POSITIVE_CONTROL"]["pass"])
            self.assertTrue(rep["checks"]["WRONG_PERMISSION_DISTINCT_ERROR_COUNTEREXAMPLE"]["pass"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
