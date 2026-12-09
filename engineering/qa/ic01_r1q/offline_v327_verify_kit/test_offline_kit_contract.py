#!/usr/bin/env python3
"""
Contract v4.0 Regression Tests
Closes: R1P-GPT-QA-01 (7-CLI uniqueness + external authoritative contract digest)
        R1P-GPT-QA-02 (independent traceable actual fault-path binding, zero echo)
Retains: R1O-GPT-QA-01 & R1N-GPT-QA-01

Covers ALL 20 negative counterexamples & positive controls:
  1-4)   R1N-GPT-QA-01 strict PASS/FAIL/PARTIAL/BLOCKED contract
  5-9)   R1O-GPT-QA-01 7-CLI failure_code binding counterexamples
  10-13) R1P-GPT-QA-01 counterexamples:
         - 7 duplicate "1_v3_apply" + 1 obs -> FAIL
         - Tampered / unknown / extra / missing CLI in contract or obs -> FAIL
         - Tampered contract SHA-256 / Git blob (pure evaluator + live file override) -> FAIL
  14-17) R1P-GPT-QA-02 counterexamples:
         - Wrong observed_fault_path -> FAIL
         - Missing observed_fault_path -> FAIL
         - Forged / missing fault_path_trace or mismatched barrier commit_id -> FAIL
         - Trace call frames missing enforcement site / contradicting claimed path -> FAIL
  18-19) Wrong dependency fingerprint / wrong OS / simulated missing pcbnew
  20)    Real native platform genuine run -> PASS (rc=0, all_checks_passed=True)
"""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT_DIR))
import verify_v327_offline as v327  # noqa: E402

CONTRACT_BYTES = (KIT_DIR / "FROZEN_7CLI_CONTRACT.json").read_bytes()
FROZEN_7CLI = json.loads(CONTRACT_BYTES.decode("utf-8"))
CONTRACT_SHA256 = v327.sha256_bytes(CONTRACT_BYTES)
CONTRACT_GIT_BLOB = v327.git_blob_sha1_bytes(CONTRACT_BYTES)

_CLEAN_FRAMES_BY_CLI = {
    "1_v3_apply": [
        "halo_patch_engine_v3.main",
        "halo_patch_engine_v3.apply_patch_v3",
        "halo_trust_core._verify_against_checkpoint",
        "halo_trust_core._load_and_verify_external_checkpoint_full",
    ],
    "2_v2_apply": [
        "apply_halo_v2_patch.main",
        "halo_patch_engine_v3.apply_patch_v3",
        "halo_trust_core._verify_against_checkpoint",
        "halo_trust_core._load_and_verify_external_checkpoint_full",
    ],
    "3_pe_apply": [
        "patch_engine.main",
        "halo_patch_engine_v3.apply_patch_v3",
        "halo_trust_core._verify_against_checkpoint",
        "halo_trust_core._load_and_verify_external_checkpoint_full",
    ],
    "4_exec_place": [
        "halo_eda_exec.main",
        "halo_unified_mutations.place_footprint_authorized",
        "halo_trust_core._verify_against_checkpoint",
        "halo_trust_core._load_and_verify_external_checkpoint_full",
    ],
    "5_exec_editsch": [
        "halo_eda_exec.main",
        "halo_unified_mutations.edit_schematic_authorized",
        "halo_trust_core._verify_against_checkpoint",
        "halo_trust_core._load_and_verify_external_checkpoint_full",
    ],
    "6_exec_routereg": [
        "halo_eda_exec.main",
        "halo_unified_mutations.route_region_authorized",
        "halo_trust_core._verify_against_checkpoint",
        "halo_trust_core._load_and_verify_external_checkpoint_full",
    ],
    "7_sipi_router": [
        "halo_v3_sipi_router.main",
        "halo_v3_sipi_router.run_halo_v3_sipi",
        "halo_trust_core._verify_against_checkpoint",
        "halo_trust_core._load_and_verify_external_checkpoint_full",
    ],
}


def _make_clean_7cli_obs() -> dict:
    commit_id = "0123456789abcdef0123456789abcdef"
    obs = {}
    for c in FROZEN_7CLI["clis"]:
        cid = c["cli_id"]
        frames = list(_CLEAN_FRAMES_BY_CLI[cid])
        derived_fp = v327.synthesize_observed_fault_path(c["script"], c["subcommand"], frames)
        obs[cid] = {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "observed_fault_path": derived_fp,
            "fault_path_trace": {
                "invoked_script_relpath": c["script"],
                "invoked_subcommand": c["subcommand"],
                "injected_barrier_path": "/tmp/mock/ledger_checkpoint.jsonl.durability.committing",
                "injected_barrier_sha256": "a" * 64,
                "injected_barrier_commit_id": commit_id,
                "barrier_exists_before_and_after": True,
                "observed_exception_checkpoint_path": "/tmp/mock/ledger_checkpoint.jsonl",
                "observed_exception_commit_id": commit_id,
                "observed_durability_state": "PROOF_COMMIT_DIR_FSYNC_PENDING",
                "captured_call_frames": frames,
            },
            "zero_output_files": True,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
    return obs


class TestOfflineKitContractV4(unittest.TestCase):
    # --- R1N-GPT-QA-01 strict contract tests (1-4) ---
    def test_01_missing_pass_field_fails_rc1(self) -> None:
        checks = {k: {"status": "PASS", "pass": True} for k in v327.REQUIRED_CHECKS_BY_PROFILE["posix_kicad9"]}
        checks["ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING"] = {"status": "NOT_RUN"}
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
            "AUTHORITATIVE_7CLI_CONTRACT_INTEGRITY": {"status": "PASS", "pass": True},
            "PROOF_04_windows_ntfs_isolated_and_prod_block": {"status": "BLOCKED", "pass": False},
        }
        res = v327.evaluate_verification_contract("windows_ntfs", checks)
        self.assertEqual((res["overall_status"], res["exit_code"], res["all_checks_passed"]), ("BLOCKED", 3, False))

    # --- R1O-GPT-QA-01 7-CLI failure_code binding tests (5-9) ---
    def test_05_rc3_with_wrong_failure_code_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["4_exec_place"]["actual_failure_code"] = "REPLAY_LEDGER_MISSING_BLOCKED"
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("4_exec_place:FAILURE_CODE_MISMATCH" in v for v in ev["violations"]))

    def test_06_rc3_with_unparsed_json_or_missing_failure_code_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["7_sipi_router"]["json_parsed"] = False
        obs["7_sipi_router"]["actual_failure_code"] = None
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("7_sipi_router:JSON_NOT_PARSED" in v for v in ev["violations"]))

    def test_07_wrong_auth_or_permission_failure_rejected_as_barrier(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["1_v3_apply"]["actual_exit_code"] = 1
        obs["1_v3_apply"]["actual_failure_code"] = "AUTH_OPERATION_NOT_ALLOWED"
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("1_v3_apply:EXIT_CODE_MISMATCH" in v for v in ev["violations"]))
        self.assertTrue(any("1_v3_apply:FAILURE_CODE_MISMATCH" in v for v in ev["violations"]))

    def test_08_no_fault_injected_rc0_fails_negative_binding(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["2_v2_apply"]["actual_exit_code"] = 0
        obs["2_v2_apply"]["actual_failure_code"] = None
        obs["2_v2_apply"]["zero_output_files"] = False
        obs["2_v2_apply"]["ledger_sha256_unchanged"] = False
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("2_v2_apply:NON_ZERO_OUTPUT_CREATED" in v for v in ev["violations"]))
        self.assertTrue(any("2_v2_apply:LEDGER_HASH_MUTATED" in v for v in ev["violations"]))

    def test_09_clean_7cli_binding_v4_passes(self) -> None:
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, _make_clean_7cli_obs(), contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"], ev["violations"]), ("PASS", True, []))
        self.assertEqual(ev["unique_contract_cli_count"], 7)
        self.assertEqual(ev["unique_observed_cli_count"], 7)
        self.assertTrue(all(v["fault_path_verified"] for v in ev["per_cli"].values()))

    # --- R1P-GPT-QA-01 counterexamples (10-13) ---
    def test_10_r1p_qa01_seven_duplicate_clis_plus_one_obs_rejected(self) -> None:
        dup_contract = copy.deepcopy(FROZEN_7CLI)
        dup_contract["clis"] = [copy.deepcopy(FROZEN_7CLI["clis"][0]) for _ in range(7)]
        single_obs = {"1_v3_apply": _make_clean_7cli_obs()["1_v3_apply"]}
        ev = v327.evaluate_7cli_negative_binding(dup_contract, single_obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("DUPLICATE_CLI_ID_IN_CONTRACT:1_v3_apply" in v for v in ev["violations"]))
        self.assertTrue(any("MISSING_AUTHORITATIVE_CLI_IN_CONTRACT:2_v2_apply" in v for v in ev["violations"]))
        self.assertTrue(any("2_v2_apply:MISSING_OBSERVATION" in v for v in ev["violations"]))

    def test_11_r1p_qa01_unknown_or_extra_cli_in_contract_or_obs_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["8_rogue_cli"] = copy.deepcopy(obs["1_v3_apply"])
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("UNKNOWN_OR_EXTRA_CLI_IN_OBSERVATIONS:8_rogue_cli" in v for v in ev["violations"]))

        tampered = copy.deepcopy(FROZEN_7CLI)
        tampered["clis"][6]["cli_id"] = "7_fake_cli"
        ev2 = v327.evaluate_7cli_negative_binding(tampered, _make_clean_7cli_obs(), contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev2["status"], ev2["pass"]), ("FAIL", False))
        self.assertTrue(any("UNKNOWN_CLI_ID_IN_CONTRACT:7_fake_cli" in v for v in ev2["violations"]))
        self.assertTrue(any("MISSING_AUTHORITATIVE_CLI_IN_CONTRACT:7_sipi_router" in v for v in ev2["violations"]))

    def test_12_r1p_qa01_tampered_or_missing_external_contract_digest_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256="0" * 64, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("CONTRACT_SHA256_MISMATCH_OR_MISSING" in v for v in ev["violations"]))

        ev2 = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob="f" * 40)
        self.assertEqual((ev2["status"], ev2["pass"]), ("FAIL", False))
        self.assertTrue(any("CONTRACT_GIT_BLOB_MISMATCH_OR_MISSING" in v for v in ev2["violations"]))

    def test_13_r1p_qa01_live_tampered_contract_file_on_disk_fails_rc1(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v4_tamper_") as td:
            bad_path = Path(td) / "TAMPERED_7CLI_CONTRACT.json"
            bad_doc = copy.deepcopy(FROZEN_7CLI)
            bad_doc["clis"] = [copy.deepcopy(FROZEN_7CLI["clis"][0]) for _ in range(7)]
            bad_path.write_text(json.dumps(bad_doc, indent=2) + "\n", encoding="utf-8")
            rep = v327.run_verification(profile="auto", skip_positive_controls=True, frozen_7cli_path_override=bad_path)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("FAIL", 1, False))
            self.assertFalse(rep["checks"]["AUTHORITATIVE_7CLI_CONTRACT_INTEGRITY"]["pass"])

    # --- R1P-GPT-QA-02 independent traceable fault-path counterexamples (14-17) ---
    def test_14_r1p_qa02_wrong_observed_fault_path_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["3_pe_apply"]["observed_fault_path"] = "UNRELATED_SHORTCIRCUIT_PATH"
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("3_pe_apply:FAULT_PATH_MISMATCH" in v for v in ev["violations"]))
        self.assertFalse(ev["per_cli"]["3_pe_apply"]["fault_path_verified"])

    def test_15_r1p_qa02_missing_observed_fault_path_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        del obs["5_exec_editsch"]["observed_fault_path"]
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("5_exec_editsch:MISSING_OBSERVED_FAULT_PATH" in v for v in ev["violations"]))

    def test_16_r1p_qa02_mismatched_barrier_commit_id_or_missing_trace_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["6_exec_routereg"]["fault_path_trace"]["observed_exception_commit_id"] = "deadbeef" * 4
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("6_exec_routereg:TRACE_BARRIER_COMMIT_ID_MISMATCH" in v for v in ev["violations"]))

        obs2 = _make_clean_7cli_obs()
        del obs2["7_sipi_router"]["fault_path_trace"]
        ev2 = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs2, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev2["status"], ev2["pass"]), ("FAIL", False))
        self.assertTrue(any("7_sipi_router:MISSING_FAULT_PATH_TRACE" in v for v in ev2["violations"]))

    def test_17_r1p_qa02_forged_claimed_path_contradicting_call_frames_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        # Claim expected_fault_path accurately, but live frames NEVER hit _verify_against_checkpoint!
        obs["2_v2_apply"]["fault_path_trace"]["captured_call_frames"] = [
            "apply_halo_v2_patch.main",
            "halo_patch_engine_v3.apply_patch_v3",
            "halo_trust_core.some_unrelated_auth_check",
        ]
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("2_v2_apply:TRACE_MISSING_ENFORCEMENT_FRAME" in v for v in ev["violations"]))
        self.assertTrue(any("2_v2_apply:TRACE_DERIVED_PATH_INCONSISTENT" in v for v in ev["violations"]))

    # --- Platform / dependency / genuine live execution tests (18-20) ---
    def test_18_wrong_dependency_fingerprint_or_wrong_os(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", override_expected_fingerprint="0" * 64, skip_positive_controls=True)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("FAIL", 1, False))
            self.assertFalse(rep["checks"]["DEPENDENCY_FINGERPRINT_WSL2_KICAD909"]["pass"])
        else:
            rep = v327.run_verification(profile="posix_kicad9")
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("BLOCKED", 3, False))

    def test_19_simulated_missing_pcbnew_on_posix_returns_partial_rc2(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", simulate_missing_pcbnew=True, skip_positive_controls=True)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("PARTIAL", 2, False))

    def test_20_real_native_platform_genuine_pass_rc0(self) -> None:
        rep = v327.run_verification(profile="auto")
        self.assertEqual(rep["overall_status"], "PASS", f"Expected PASS: {rep}")
        self.assertEqual(rep["exit_code"], 0)
        self.assertTrue(rep["all_checks_passed"])
        self.assertTrue(rep["checks"]["AUTHORITATIVE_7CLI_CONTRACT_INTEGRITY"]["pass"])
        if os.name == "posix":
            neg = rep["checks"]["ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING"]
            self.assertTrue(neg["pass"], f"Negative binding failed: {neg}")
            self.assertEqual(neg["unique_contract_cli_count"], 7)
            self.assertEqual(neg["unique_observed_cli_count"], 7)
            self.assertTrue(all(v["fault_path_verified"] for v in neg["per_cli"].values()))
            self.assertTrue(rep["checks"]["ALL_7_KICAD9_CLIS_POSITIVE_CONTROL"]["pass"])
            self.assertTrue(rep["checks"]["WRONG_PERMISSION_DISTINCT_ERROR_COUNTEREXAMPLE"]["pass"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
