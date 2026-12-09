#!/usr/bin/env python3
"""
Contract v4.2 Regression Tests (36 Tests)
Closes:
  - R1R-GPT-QA-01:
      * CE-01: Duplicated legal call frames -> FAIL
      * CE-02: Inserted unrelated / spoofed call frames -> FAIL
  - R1R-GPT-QA-02:
      * CE-03: Missing independent expected_fault_injection context -> FAIL
      * CE-04: Missing context + all-7 /tmp/forged checkpoint replacement -> FAIL
      * Plus on-disk /tmp/forged counterexample, stale run_tx_id replay, self_reported source,
        and mutated ledger/target/checkpoint SHA-256 bindings -> FAIL
Retains:
  - Old R1-R 5 Central Counterexamples (R1Q-GPT-QA-01/02/03)
  - R1P-GPT-QA-01/02, R1O-GPT-QA-01, R1N-GPT-QA-01
  - Real native platform genuine run -> PASS (rc=0)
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

_MOCK_RUN_TX = "r1s_v42_unit_tx_0001"
_MOCK_CP = "/tmp/mock/ledger_checkpoint.jsonl"
_MOCK_LED = "/tmp/mock/replay_ledger.json"
_MOCK_BARRIER = f"{_MOCK_CP}.durability.committing"
_MOCK_CP_SHA = "b" * 64
_MOCK_LED_SHA = "c" * 64
_MOCK_BARRIER_SHA = "a" * 64
_MOCK_COMMIT_ID = "0123456789abcdef0123456789abcdef"
_MOCK_PCB_SHA = "d" * 64
_MOCK_SCH_SHA = "e" * 64

_MOCK_INDEPENDENT_INJECTION = {
    "injection_source": "independent_harness_barrier_injection",
    "run_tx_id": _MOCK_RUN_TX,
    "checkpoint_path": _MOCK_CP,
    "checkpoint_sha256": _MOCK_CP_SHA,
    "ledger_path": _MOCK_LED,
    "ledger_sha256": _MOCK_LED_SHA,
    "barrier_path": _MOCK_BARRIER,
    "barrier_sha256": _MOCK_BARRIER_SHA,
    "barrier_commit_id": _MOCK_COMMIT_ID,
    "target_sha256_by_cli": {
        cid: (_MOCK_SCH_SHA if cid == "5_exec_editsch" else _MOCK_PCB_SHA)
        for cid in v327.AUTHORITATIVE_7CLI_SPECS
    },
}


def _make_clean_7cli_obs(with_bootstrap_prefix: bool = True) -> dict:
    prefix = list(v327.ALLOWED_PROBE_BOOTSTRAP_PREFIXES[0]) if with_bootstrap_prefix else []
    obs = {}
    for c in FROZEN_7CLI["clis"]:
        cid = c["cli_id"]
        frames = prefix + list(v327.AUTHORITATIVE_7CLI_SPECS[cid]["exact_legal_call_chain"])
        derived_fp = v327.synthesize_observed_fault_path(c["script"], c["subcommand"], frames)
        tgt_sha = _MOCK_SCH_SHA if cid == "5_exec_editsch" else _MOCK_PCB_SHA
        obs[cid] = {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "observed_fault_path": derived_fp,
            "fault_path_trace": {
                "run_tx_id": _MOCK_RUN_TX,
                "invoked_script_relpath": c["script"],
                "invoked_subcommand": c["subcommand"],
                "injected_checkpoint_path": _MOCK_CP,
                "injected_barrier_path": _MOCK_BARRIER,
                "injected_barrier_sha256": _MOCK_BARRIER_SHA,
                "injected_barrier_commit_id": _MOCK_COMMIT_ID,
                "barrier_exists_before_and_after": True,
                "observed_exception_checkpoint_path": _MOCK_CP,
                "stdout_checkpoint_path": _MOCK_CP if cid != "7_sipi_router" else None,
                "stdout_audit_checkpoint_sha256": _MOCK_CP_SHA if cid != "7_sipi_router" else None,
                "observed_exception_commit_id": _MOCK_COMMIT_ID,
                "observed_durability_state": "PROOF_COMMIT_DIR_FSYNC_PENDING",
                "captured_call_frames": frames,
            },
            "zero_output_files": True,
            "target_sha256_after": tgt_sha,
            "ledger_sha256_after": _MOCK_LED_SHA,
            "checkpoint_sha256_after": _MOCK_CP_SHA,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
    return obs


def _eval(obs: dict, *, contract=None, sha=CONTRACT_SHA256, blob=CONTRACT_GIT_BLOB, inj="DEFAULT", on_disk=False) -> dict:
    return v327.evaluate_7cli_negative_binding(
        FROZEN_7CLI if contract is None else contract,
        obs,
        contract_sha256=sha,
        contract_git_blob=blob,
        expected_fault_injection=_MOCK_INDEPENDENT_INJECTION if inj == "DEFAULT" else inj,
        verify_on_disk=on_disk,
    )


class TestOfflineKitContractV42(unittest.TestCase):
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
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("4_exec_place:FAILURE_CODE_MISMATCH" in v for v in ev["violations"]))

    def test_06_rc3_with_unparsed_json_or_missing_failure_code_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["7_sipi_router"]["json_parsed"] = False
        obs["7_sipi_router"]["actual_failure_code"] = None
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("7_sipi_router:JSON_NOT_PARSED" in v for v in ev["violations"]))

    def test_07_wrong_auth_or_permission_failure_rejected_as_barrier(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["1_v3_apply"]["actual_exit_code"] = 1
        obs["1_v3_apply"]["actual_failure_code"] = "AUTH_OPERATION_NOT_ALLOWED"
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("1_v3_apply:EXIT_CODE_MISMATCH" in v for v in ev["violations"]))

    def test_08_no_fault_injected_rc0_fails_negative_binding(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["2_v2_apply"]["actual_exit_code"] = 0
        obs["2_v2_apply"]["actual_failure_code"] = None
        obs["2_v2_apply"]["zero_output_files"] = False
        obs["2_v2_apply"]["ledger_sha256_unchanged"] = False
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("2_v2_apply:NON_ZERO_OUTPUT_CREATED" in v for v in ev["violations"]))

    def test_09_clean_7cli_binding_v42_passes_with_and_without_bootstrap(self) -> None:
        for with_prefix in (True, False):
            ev = _eval(_make_clean_7cli_obs(with_bootstrap_prefix=with_prefix))
            self.assertEqual((ev["status"], ev["pass"], ev["violations"]), ("PASS", True, []))
            self.assertTrue(ev["independent_fault_injection_verified"])
            self.assertTrue(all(
                v["fault_path_verified"] and v["exact_call_chain_verified"] and v["independent_injection_bound"]
                for v in ev["per_cli"].values()
            ))

    # --- R1P-GPT-QA-01 & R1P-GPT-QA-02 counterexamples (10-17) ---
    def test_10_r1p_qa01_seven_duplicate_clis_plus_one_obs_rejected(self) -> None:
        dup_contract = copy.deepcopy(FROZEN_7CLI)
        dup_contract["clis"] = [copy.deepcopy(FROZEN_7CLI["clis"][0]) for _ in range(7)]
        ev = _eval({"1_v3_apply": _make_clean_7cli_obs()["1_v3_apply"]}, contract=dup_contract)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("DUPLICATE_CLI_ID_IN_CONTRACT:1_v3_apply" in v for v in ev["violations"]))

    def test_11_r1p_qa01_unknown_or_extra_cli_in_obs_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["8_rogue_cli"] = copy.deepcopy(obs["1_v3_apply"])
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("UNKNOWN_OR_EXTRA_CLI_IN_OBSERVATIONS" in v for v in ev["violations"]))

    def test_12_r1p_qa01_tampered_external_contract_digest_rejected(self) -> None:
        ev = _eval(_make_clean_7cli_obs(), sha="0" * 64)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        ev2 = _eval(_make_clean_7cli_obs(), blob="f" * 40)
        self.assertEqual((ev2["status"], ev2["pass"]), ("FAIL", False))

    def test_13_r1p_qa01_live_tampered_contract_file_on_disk_fails_rc1(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v42_tamper_") as td:
            bad_path = Path(td) / "TAMPERED_7CLI_CONTRACT.json"
            bad_doc = copy.deepcopy(FROZEN_7CLI)
            bad_doc["clis"] = [copy.deepcopy(FROZEN_7CLI["clis"][0]) for _ in range(7)]
            bad_path.write_text(json.dumps(bad_doc, indent=2) + "\n", encoding="utf-8")
            rep = v327.run_verification(profile="auto", skip_positive_controls=True, frozen_7cli_path_override=bad_path)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("FAIL", 1, False))

    def test_14_r1p_qa02_wrong_observed_fault_path_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["3_pe_apply"]["observed_fault_path"] = "UNRELATED_SHORTCIRCUIT_PATH"
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("3_pe_apply:FAULT_PATH_MISMATCH" in v for v in ev["violations"]))

    def test_15_r1p_qa02_missing_observed_fault_path_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        del obs["5_exec_editsch"]["observed_fault_path"]
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("5_exec_editsch:MISSING_OBSERVED_FAULT_PATH" in v for v in ev["violations"]))

    def test_16_r1p_qa02_mismatched_barrier_commit_id_or_missing_trace_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["6_exec_routereg"]["fault_path_trace"]["observed_exception_commit_id"] = "deadbeef" * 4
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        obs2 = _make_clean_7cli_obs()
        del obs2["7_sipi_router"]["fault_path_trace"]
        ev2 = _eval(obs2)
        self.assertEqual((ev2["status"], ev2["pass"]), ("FAIL", False))

    def test_17_r1p_qa02_forged_claimed_path_contradicting_call_frames_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["2_v2_apply"]["fault_path_trace"]["captured_call_frames"] = [
            "apply_halo_v2_patch.<module>",
            "halo_patch_engine_v3.apply_patch_v3",
            "halo_trust_core.some_unrelated_auth_check",
        ]
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("2_v2_apply:TRACE_UNRELATED_OR_UNEXPECTED_FRAME" in v for v in ev["violations"]))

    # --- OLD FIVE CENTRAL COUNTEREXAMPLES R1Q-GPT-QA-01..03 (18-22) ---
    def test_18_old_ce01_missing_invoked_subcommand_rejected_no_autofill(self) -> None:
        obs = _make_clean_7cli_obs()
        del obs["4_exec_place"]["fault_path_trace"]["invoked_subcommand"]
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("4_exec_place:TRACE_MISSING_OR_INVALID_SUBCOMMAND" in v for v in ev["violations"]))

    def test_19_old_ce02_unrelated_checkpoint_path_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["1_v3_apply"]["fault_path_trace"]["observed_exception_checkpoint_path"] = "/tmp/unrelated_dir/other_checkpoint.jsonl"
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("1_v3_apply:TRACE_CHECKPOINT_PATH_MISMATCH_VS_BARRIER" in v for v in ev["violations"]))

    def test_20_old_ce03_missing_checkpoint_path_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        del obs["2_v2_apply"]["fault_path_trace"]["observed_exception_checkpoint_path"]
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("2_v2_apply:TRACE_MISSING_OR_INVALID_OBSERVED_CHECKPOINT_PATH" in v for v in ev["violations"]))

    def test_21_old_ce04_reversed_call_stack_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["3_pe_apply"]["fault_path_trace"]["captured_call_frames"] = list(
            reversed(obs["3_pe_apply"]["fault_path_trace"]["captured_call_frames"])
        )
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("3_pe_apply:TRACE_EXACT_CALL_CHAIN_MISMATCH" in v for v in ev["violations"]))

    def test_22_old_ce05_wrong_type_unhashable_call_stack_structured_fail_no_typeerror(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["5_exec_editsch"]["fault_path_trace"]["captured_call_frames"] = [{"unhashable": "dict"}, ["nested_list"]]
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("5_exec_editsch:TRACE_INVALID_CALL_FRAME_ELEMENT_TYPE" in v for v in ev["violations"]))

    # --- NEW FOUR CENTRAL COUNTEREXAMPLES R1R-GPT-QA-01..02 (23-26) ---
    def test_23_new_ce01_duplicated_legal_call_frames_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        base = list(v327.AUTHORITATIVE_7CLI_SPECS["1_v3_apply"]["exact_legal_call_chain"])
        # Insert duplicate of legal frame right next to itself!
        base.insert(2, "halo_patch_engine_v3.apply_patch_v3")
        obs["1_v3_apply"]["fault_path_trace"]["captured_call_frames"] = base
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertFalse(ev["per_cli"]["1_v3_apply"]["exact_call_chain_verified"])
        self.assertTrue(any("1_v3_apply:TRACE_DUPLICATE_CALL_FRAME:halo_patch_engine_v3.apply_patch_v3" in v for v in ev["violations"]))

    def test_24_new_ce02_inserted_unrelated_call_frame_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        base = list(v327.AUTHORITATIVE_7CLI_SPECS["4_exec_place"]["exact_legal_call_chain"])
        base.insert(2, "unrelated_attacker_module.spoofed_wrapper")
        obs["4_exec_place"]["fault_path_trace"]["captured_call_frames"] = base
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertFalse(ev["per_cli"]["4_exec_place"]["exact_call_chain_verified"])
        self.assertTrue(any("4_exec_place:TRACE_UNRELATED_OR_UNEXPECTED_FRAME:unrelated_attacker_module.spoofed_wrapper" in v for v in ev["violations"]))

    def test_25_new_ce03_missing_independent_fault_injection_context_rejected(self) -> None:
        ev = _eval(_make_clean_7cli_obs(), inj=None)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertFalse(ev["independent_fault_injection_verified"])
        self.assertTrue(any("MISSING_INDEPENDENT_FAULT_INJECTION_CONTEXT" in v for v in ev["violations"]))

    def test_26_new_ce04_missing_context_plus_all_7_forged_tmp_paths_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        forged_cp = "/tmp/forged/ledger_checkpoint.jsonl"
        forged_bar = f"{forged_cp}.durability.committing"
        for cid in obs:
            tr = obs[cid]["fault_path_trace"]
            tr["injected_checkpoint_path"] = forged_cp
            tr["injected_barrier_path"] = forged_bar
            tr["observed_exception_checkpoint_path"] = forged_cp
            if tr.get("stdout_checkpoint_path") is not None:
                tr["stdout_checkpoint_path"] = forged_cp
        ev = _eval(obs, inj=None)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("MISSING_INDEPENDENT_FAULT_INJECTION_CONTEXT" in v for v in ev["violations"]))

    # --- ADDITIONAL INDEPENDENT ANTI-FORGERY, ANTI-REPLAY & TYPE-SAFETY COUNTEREXAMPLES (27-33) ---
    def test_27_on_disk_forged_nonexistent_tmp_forged_context_rejected(self) -> None:
        # Even if attacker supplies /tmp/forged in BOTH context AND observations, verify_on_disk=True rejects it!
        obs = _make_clean_7cli_obs()
        forged_cp = "/tmp/forged/nonexistent_checkpoint_v42.jsonl"
        forged_bar = f"{forged_cp}.durability.committing"
        forged_inj = copy.deepcopy(_MOCK_INDEPENDENT_INJECTION)
        forged_inj["checkpoint_path"] = forged_cp
        forged_inj["barrier_path"] = forged_bar
        forged_inj["ledger_path"] = "/tmp/forged/nonexistent_ledger_v42.json"
        for cid in obs:
            tr = obs[cid]["fault_path_trace"]
            tr["injected_checkpoint_path"] = forged_cp
            tr["injected_barrier_path"] = forged_bar
            tr["observed_exception_checkpoint_path"] = forged_cp
            if tr.get("stdout_checkpoint_path") is not None:
                tr["stdout_checkpoint_path"] = forged_cp
        ev = _eval(obs, inj=forged_inj, on_disk=True)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("ON_DISK_CHECKPOINT_FILE_NOT_FOUND" in v for v in ev["violations"]))

    def test_28_replayed_stale_run_tx_id_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["7_sipi_router"]["fault_path_trace"]["run_tx_id"] = "stale_previous_run_tx_9999"
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("7_sipi_router:TRACE_RUN_TX_ID_MISMATCH_OR_REPLAY" in v for v in ev["violations"]))

    def test_29_self_reported_injection_source_rejected(self) -> None:
        bad_inj = copy.deepcopy(_MOCK_INDEPENDENT_INJECTION)
        bad_inj["injection_source"] = "self_reported"
        ev = _eval(_make_clean_7cli_obs(), inj=bad_inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("EXPECTED_FAULT_INJECTION_INVALID_SOURCE" in v for v in ev["violations"]))

    def test_30_wrong_type_independent_injection_context_structured_fail(self) -> None:
        ev = _eval(_make_clean_7cli_obs(), inj=["not", "a", "dict"])
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("INVALID_EXPECTED_FAULT_INJECTION_TYPE" in v for v in ev["violations"]))

    def test_31_duplicate_bootstrap_prefix_rejected(self) -> None:
        obs = _make_clean_7cli_obs(with_bootstrap_prefix=True)
        # Prepend a SECOND bootstrap prefix!
        obs["1_v3_apply"]["fault_path_trace"]["captured_call_frames"] = (
            list(v327.ALLOWED_PROBE_BOOTSTRAP_PREFIXES[0]) + obs["1_v3_apply"]["fault_path_trace"]["captured_call_frames"]
        )
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("1_v3_apply:TRACE_DUPLICATE_CALL_FRAME" in v for v in ev["violations"]))

    def test_32_mismatched_subcommand_and_bool_as_int_exit_code_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["1_v3_apply"]["actual_exit_code"] = True
        obs["6_exec_routereg"]["fault_path_trace"]["invoked_subcommand"] = "place"
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("1_v3_apply:EXIT_CODE_MISMATCH" in v for v in ev["violations"]))
        self.assertTrue(any("6_exec_routereg:TRACE_SUBCOMMAND_MISMATCH" in v for v in ev["violations"]))

    def test_33_mutated_ledger_or_target_sha256_vs_independent_context_rejected(self) -> None:
        obs = _make_clean_7cli_obs()
        obs["3_pe_apply"]["ledger_sha256_after"] = "9" * 64
        obs["5_exec_editsch"]["target_sha256_after"] = "8" * 64
        ev = _eval(obs)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("3_pe_apply:LEDGER_SHA256_MISMATCH_VS_INDEPENDENT_CONTEXT" in v for v in ev["violations"]))
        self.assertTrue(any("5_exec_editsch:TARGET_SHA256_MISMATCH_VS_INDEPENDENT_CONTEXT" in v for v in ev["violations"]))

    # --- Platform / dependency / genuine live execution tests (34-36) ---
    def test_34_wrong_dependency_fingerprint_or_wrong_os(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", override_expected_fingerprint="0" * 64, skip_positive_controls=True)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("FAIL", 1, False))
            self.assertFalse(rep["checks"]["DEPENDENCY_FINGERPRINT_WSL2_KICAD909"]["pass"])
        else:
            rep = v327.run_verification(profile="posix_kicad9")
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("BLOCKED", 3, False))

    def test_35_simulated_missing_pcbnew_on_posix_returns_partial_rc2(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", simulate_missing_pcbnew=True, skip_positive_controls=True)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("PARTIAL", 2, False))

    def test_36_real_native_platform_genuine_pass_rc0(self) -> None:
        rep = v327.run_verification(profile="auto")
        self.assertEqual(rep["overall_status"], "PASS", f"Expected PASS: {rep}")
        self.assertEqual(rep["exit_code"], 0)
        self.assertTrue(rep["all_checks_passed"])
        self.assertTrue(rep["checks"]["AUTHORITATIVE_7CLI_CONTRACT_INTEGRITY"]["pass"])
        if os.name == "posix":
            neg = rep["checks"]["ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING"]
            self.assertTrue(neg["pass"], f"Negative binding failed: {neg}")
            self.assertTrue(neg["independent_fault_injection_verified"])
            self.assertTrue(neg["verify_on_disk_enabled"])
            self.assertEqual(neg["unique_contract_cli_count"], 7)
            self.assertEqual(neg["unique_observed_cli_count"], 7)
            self.assertTrue(all(
                v["fault_path_verified"] and v["exact_call_chain_verified"] and v["independent_injection_bound"]
                for v in neg["per_cli"].values()
            ))
            self.assertTrue(rep["checks"]["ALL_7_KICAD9_CLIS_POSITIVE_CONTROL"]["pass"])
            self.assertTrue(rep["checks"]["WRONG_PERMISSION_DISTINCT_ERROR_COUNTEREXAMPLE"]["pass"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
