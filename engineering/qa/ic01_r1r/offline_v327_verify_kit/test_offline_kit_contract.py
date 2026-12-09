#!/usr/bin/env python3
"""
Contract v4.1 Regression Tests (30 Tests)
Closes:
  - R1Q-GPT-QA-01 (CE-01: missing/empty/wrong invoked_subcommand; ZERO auto-fill)
  - R1Q-GPT-QA-02 (CE-02/CE-03: unrelated/missing checkpoint path + independent fault-injection binding)
  - R1Q-GPT-QA-03 (CE-04/CE-05: reversed/inverted/spoofed call stacks + wrong-type/unhashable inputs)
Retains:
  - R1P-GPT-QA-01 & R1P-GPT-QA-02 (7-CLI uniqueness, external authoritative contract digest, fault-path trace)
  - R1O-GPT-QA-01 (7-CLI failure_code binding + wrong-permission + positive controls)
  - R1N-GPT-QA-01 (strict PASS/FAIL/PARTIAL/BLOCKED exit-code contract)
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

_MOCK_CP = "/tmp/mock/ledger_checkpoint.jsonl"
_MOCK_BARRIER = f"{_MOCK_CP}.durability.committing"
_MOCK_BARRIER_SHA = "a" * 64
_MOCK_COMMIT_ID = "0123456789abcdef0123456789abcdef"

_MOCK_INDEPENDENT_INJECTION = {
    "checkpoint_path": _MOCK_CP,
    "barrier_path": _MOCK_BARRIER,
    "barrier_sha256": _MOCK_BARRIER_SHA,
    "barrier_commit_id": _MOCK_COMMIT_ID,
}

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
                "injected_checkpoint_path": _MOCK_CP,
                "injected_barrier_path": _MOCK_BARRIER,
                "injected_barrier_sha256": _MOCK_BARRIER_SHA,
                "injected_barrier_commit_id": _MOCK_COMMIT_ID,
                "barrier_exists_before_and_after": True,
                "observed_exception_checkpoint_path": _MOCK_CP,
                "stdout_checkpoint_path": _MOCK_CP if cid != "7_sipi_router" else None,
                "observed_exception_commit_id": _MOCK_COMMIT_ID,
                "observed_durability_state": "PROOF_COMMIT_DIR_FSYNC_PENDING",
                "captured_call_frames": frames,
            },
            "zero_output_files": True,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
    return obs


class TestOfflineKitContractV41(unittest.TestCase):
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

    def test_09_clean_7cli_binding_v41_passes(self) -> None:
        ev = v327.evaluate_7cli_negative_binding(
            FROZEN_7CLI, _make_clean_7cli_obs(),
            contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB,
            expected_fault_injection=_MOCK_INDEPENDENT_INJECTION,
        )
        self.assertEqual((ev["status"], ev["pass"], ev["violations"]), ("PASS", True, []))
        self.assertEqual(ev["unique_contract_cli_count"], 7)
        self.assertEqual(ev["unique_observed_cli_count"], 7)
        self.assertTrue(ev["independent_fault_injection_checked"])
        self.assertTrue(all(
            v["fault_path_verified"] and v["subcommand_verified"] and v["checkpoint_path_verified"] and v["ordered_call_chain_verified"]
            for v in ev["per_cli"].values()
        ))

    # --- R1P-GPT-QA-01 & R1P-GPT-QA-02 counterexamples (10-17) ---
    def test_10_r1p_qa01_seven_duplicate_clis_plus_one_obs_rejected(self) -> None:
        dup_contract = copy.deepcopy(FROZEN_7CLI)
        dup_contract["clis"] = [copy.deepcopy(FROZEN_7CLI["clis"][0]) for _ in range(7)]
        single_obs = {"1_v3_apply": _make_clean_7cli_obs()["1_v3_apply"]}
        ev = v327.evaluate_7cli_negative_binding(dup_contract, single_obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("DUPLICATE_CLI_ID_IN_CONTRACT:1_v3_apply" in v for v in ev["violations"]))

    def test_11_r1p_qa01_unknown_or_extra_cli_in_contract_or_obs_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["8_rogue_cli"] = copy.deepcopy(obs["1_v3_apply"])
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("UNKNOWN_OR_EXTRA_CLI_IN_OBSERVATIONS" in v for v in ev["violations"]))

    def test_12_r1p_qa01_tampered_or_missing_external_contract_digest_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256="0" * 64, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        ev2 = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob="f" * 40)
        self.assertEqual((ev2["status"], ev2["pass"]), ("FAIL", False))

    def test_13_r1p_qa01_live_tampered_contract_file_on_disk_fails_rc1(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v41_tamper_") as td:
            bad_path = Path(td) / "TAMPERED_7CLI_CONTRACT.json"
            bad_doc = copy.deepcopy(FROZEN_7CLI)
            bad_doc["clis"] = [copy.deepcopy(FROZEN_7CLI["clis"][0]) for _ in range(7)]
            bad_path.write_text(json.dumps(bad_doc, indent=2) + "\n", encoding="utf-8")
            rep = v327.run_verification(profile="auto", skip_positive_controls=True, frozen_7cli_path_override=bad_path)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("FAIL", 1, False))
            self.assertFalse(rep["checks"]["AUTHORITATIVE_7CLI_CONTRACT_INTEGRITY"]["pass"])

    def test_14_r1p_qa02_wrong_observed_fault_path_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["3_pe_apply"]["observed_fault_path"] = "UNRELATED_SHORTCIRCUIT_PATH"
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("3_pe_apply:FAULT_PATH_MISMATCH" in v for v in ev["violations"]))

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
        obs2 = _make_clean_7cli_obs()
        del obs2["7_sipi_router"]["fault_path_trace"]
        ev2 = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs2, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev2["status"], ev2["pass"]), ("FAIL", False))

    def test_17_r1p_qa02_forged_claimed_path_contradicting_call_frames_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["2_v2_apply"]["fault_path_trace"]["captured_call_frames"] = [
            "apply_halo_v2_patch.main",
            "halo_patch_engine_v3.apply_patch_v3",
            "halo_trust_core.some_unrelated_auth_check",
        ]
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("2_v2_apply:TRACE_MISSING_ENFORCEMENT_FRAME" in v for v in ev["violations"]))

    # --- FIVE CENTRAL COUNTEREXAMPLES CE-01 .. CE-05 (18-22) ---
    def test_18_ce01_missing_invoked_subcommand_rejected_no_autofill(self) -> None:
        obs = _make_clean_7cli_obs()
        del obs["4_exec_place"]["fault_path_trace"]["invoked_subcommand"]
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertFalse(ev["per_cli"]["4_exec_place"]["subcommand_verified"])
        self.assertTrue(any("4_exec_place:TRACE_MISSING_OR_INVALID_SUBCOMMAND" in v for v in ev["violations"]))

    def test_19_ce02_unrelated_checkpoint_path_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["1_v3_apply"]["fault_path_trace"]["observed_exception_checkpoint_path"] = "/tmp/unrelated_dir/other_checkpoint.jsonl"
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertFalse(ev["per_cli"]["1_v3_apply"]["checkpoint_path_verified"])
        self.assertTrue(any("1_v3_apply:TRACE_CHECKPOINT_PATH_MISMATCH_VS_BARRIER" in v for v in ev["violations"]))

    def test_20_ce03_missing_checkpoint_path_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        del obs["2_v2_apply"]["fault_path_trace"]["observed_exception_checkpoint_path"]
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertFalse(ev["per_cli"]["2_v2_apply"]["checkpoint_path_verified"])
        self.assertTrue(any("2_v2_apply:TRACE_MISSING_OR_INVALID_OBSERVED_CHECKPOINT_PATH" in v for v in ev["violations"]))

    def test_21_ce04_reversed_call_stack_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["3_pe_apply"]["fault_path_trace"]["captured_call_frames"] = list(
            reversed(obs["3_pe_apply"]["fault_path_trace"]["captured_call_frames"])
        )
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertFalse(ev["per_cli"]["3_pe_apply"]["ordered_call_chain_verified"])
        self.assertTrue(any("3_pe_apply:TRACE_CALL_ORDER" in v or "3_pe_apply:TRACE_TERMINAL_FRAME" in v for v in ev["violations"]))

    def test_22_ce05_wrong_type_unhashable_call_stack_returns_structured_fail_no_typeerror(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["5_exec_editsch"]["fault_path_trace"]["captured_call_frames"] = [{"unhashable": "dict"}, ["nested_list"]]
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertFalse(ev["per_cli"]["5_exec_editsch"]["ordered_call_chain_verified"])
        self.assertTrue(any("5_exec_editsch:TRACE_INVALID_CALL_FRAME_ELEMENT_TYPE" in v for v in ev["violations"]))

    # --- NEW INDEPENDENT QA HARDENING COUNTEREXAMPLES (23-27) ---
    def test_23_new_mismatched_or_empty_subcommand_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["6_exec_routereg"]["fault_path_trace"]["invoked_subcommand"] = "place"  # wrong subcommand for route-region!
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("6_exec_routereg:TRACE_SUBCOMMAND_MISMATCH" in v for v in ev["violations"]))

    def test_24_new_forged_consistent_fake_checkpoint_vs_independent_injection_rejected(self) -> None:
        # Attacker forges BOTH barrier_path AND observed_exception_checkpoint_path to a fake self-consistent checkpoint!
        # Independent expected_fault_injection catches it!
        obs = _make_clean_7cli_obs()
        fake_cp = "/tmp/attacker_fake/cp.jsonl"
        for cid in obs:
            obs[cid]["fault_path_trace"]["injected_checkpoint_path"] = fake_cp
            obs[cid]["fault_path_trace"]["injected_barrier_path"] = f"{fake_cp}.durability.committing"
            obs[cid]["fault_path_trace"]["observed_exception_checkpoint_path"] = fake_cp
            if obs[cid]["fault_path_trace"]["stdout_checkpoint_path"] is not None:
                obs[cid]["fault_path_trace"]["stdout_checkpoint_path"] = fake_cp
        ev = v327.evaluate_7cli_negative_binding(
            FROZEN_7CLI, obs,
            contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB,
            expected_fault_injection=_MOCK_INDEPENDENT_INJECTION,
        )
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("TRACE_CHECKPOINT_MISMATCH_VS_INDEPENDENT_INJECTION" in v for v in ev["violations"]))

    def test_25_new_partially_inverted_delegate_before_entry_with_duplicate_tail_rejected(self) -> None:
        # Attacker puts delegated module BEFORE entry module, then appends valid tail to fool naive subsequence!
        obs = _make_clean_7cli_obs()
        obs["2_v2_apply"]["fault_path_trace"]["captured_call_frames"] = [
            "halo_patch_engine_v3.apply_patch_v3",  # delegate appears BEFORE entry!
            "apply_halo_v2_patch.main",
            "halo_patch_engine_v3.apply_patch_v3",
            "halo_trust_core._verify_against_checkpoint",
            "halo_trust_core._load_and_verify_external_checkpoint_full",
        ]
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("2_v2_apply:TRACE_CALL_ORDER_VIOLATION" in v for v in ev["violations"]))

    def test_26_new_cross_cli_inconsistent_checkpoint_binding_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        alt_cp = "/tmp/other_run/ledger_checkpoint.jsonl"
        obs["7_sipi_router"]["fault_path_trace"]["injected_checkpoint_path"] = alt_cp
        obs["7_sipi_router"]["fault_path_trace"]["injected_barrier_path"] = f"{alt_cp}.durability.committing"
        obs["7_sipi_router"]["fault_path_trace"]["observed_exception_checkpoint_path"] = alt_cp
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("CROSS_CLI_INCONSISTENT_FAULT_INJECTION_BINDING" in v for v in ev["violations"]))

    def test_27_new_non_list_frames_and_bool_as_int_exit_code_structured_fail(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["1_v3_apply"]["actual_exit_code"] = True  # bool is subclass of int in Python!
        obs["4_exec_place"]["fault_path_trace"]["captured_call_frames"] = {"not": "a_list"}
        obs["5_exec_editsch"]["fault_path_trace"]["invoked_subcommand"] = 12345
        ev = v327.evaluate_7cli_negative_binding(FROZEN_7CLI, obs, contract_sha256=CONTRACT_SHA256, contract_git_blob=CONTRACT_GIT_BLOB)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("1_v3_apply:EXIT_CODE_MISMATCH" in v for v in ev["violations"]))
        self.assertTrue(any("4_exec_place:TRACE_INVALID_CALL_FRAMES_TYPE" in v for v in ev["violations"]))
        self.assertTrue(any("5_exec_editsch:TRACE_MISSING_OR_INVALID_SUBCOMMAND" in v for v in ev["violations"]))

    # --- Platform / dependency / genuine live execution tests (28-30) ---
    def test_28_wrong_dependency_fingerprint_or_wrong_os(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", override_expected_fingerprint="0" * 64, skip_positive_controls=True)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("FAIL", 1, False))
            self.assertFalse(rep["checks"]["DEPENDENCY_FINGERPRINT_WSL2_KICAD909"]["pass"])
        else:
            rep = v327.run_verification(profile="posix_kicad9")
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("BLOCKED", 3, False))

    def test_29_simulated_missing_pcbnew_on_posix_returns_partial_rc2(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", simulate_missing_pcbnew=True, skip_positive_controls=True)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("PARTIAL", 2, False))

    def test_30_real_native_platform_genuine_pass_rc0(self) -> None:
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
            self.assertTrue(neg["independent_fault_injection_checked"])
            self.assertTrue(all(
                v["fault_path_verified"] and v["subcommand_verified"] and v["checkpoint_path_verified"] and v["ordered_call_chain_verified"]
                for v in neg["per_cli"].values()
            ))
            self.assertTrue(rep["checks"]["ALL_7_KICAD9_CLIS_POSITIVE_CONTROL"]["pass"])
            self.assertTrue(rep["checks"]["WRONG_PERMISSION_DISTINCT_ERROR_COUNTEREXAMPLE"]["pass"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
