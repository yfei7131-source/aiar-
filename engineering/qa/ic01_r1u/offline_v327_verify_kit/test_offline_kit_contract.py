#!/usr/bin/env python3
"""
IC01-R1-U-01 Contract v5.1 Regression Suite (54 Tests)
Closes R1T-GPT-QA-01 (CE-U1/CE-U2) & R1T-GPT-QA-02 (CE-U3),
retaining ALL 12 prior Central CEs (R1S CE-T1..T3, R1R CE-01..04, R1Q CE-01..05),
concurrency, rollback, restart continuity, mode separation, semantic cross-binding,
and native platform enforcement.
"""
from __future__ import annotations

import concurrent.futures
import copy
import hashlib
import json
import os
import secrets
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, Tuple

KIT_DIR = Path(__file__).resolve().parent
if str(KIT_DIR) not in sys.path:
    sys.path.insert(0, str(KIT_DIR))
TOOLS_DIR = KIT_DIR / "runtime/engineering/eda/EDA-03/tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import halo_trust_core as htc  # noqa: E402
import verify_v327_offline as v327  # noqa: E402

_CONTRACT_BYTES = (KIT_DIR / "FROZEN_7CLI_CONTRACT.json").read_bytes()
_CONTRACT = json.loads(_CONTRACT_BYTES.decode("utf-8"))
_CONTRACT_SHA = hashlib.sha256(_CONTRACT_BYTES).hexdigest()
_CONTRACT_BLOB = v327.git_blob_sha1_bytes(_CONTRACT_BYTES)

_MOCK_PCB_SHA = "e" * 64
_MOCK_SCH_SHA = "f" * 64


def _build_real_semantic_files_on_disk(tdp: Path) -> Tuple[Path, Path, Path, str, str, str, str]:
    ld, cd = tdp / "ld", tdp / "cd"
    ld.mkdir(parents=True, exist_ok=True)
    cd.mkdir(parents=True, exist_ok=True)
    led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
    rl = htc.ReplayLedger(led, isolated_test_mode=True)
    rl.record_consumed("TEST-CAP-SEM00", f"nonce_{secrets.token_hex(4)}", "1" * 64, "apply_patch", _MOCK_PCB_SHA, f"tx_sem_{secrets.token_hex(4)}")
    htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
    led_sha, cp_sha = v327.sha256_file(led), v327.sha256_file(cp)
    b_doc = htc._build_durability_proof_doc(
        target_basename=cp.name,
        phase="PROOF_COMMIT_DIR_FSYNC_PENDING",
        prev_file_sha256=cp_sha,
        target_file_sha256=cp_sha,
        target_bytes=cp.stat().st_size,
        file_fsync_confirmed=True,
        dir_fsync_confirmed=True,
        platform_dir_fsync_supported=True,
    )
    bar = htc.durability_barrier_path_for(cp)
    bar.write_text(json.dumps(b_doc, indent=2) + "\n", encoding="utf-8")
    return led, cp, bar, led_sha, cp_sha, v327.sha256_file(bar), str(b_doc["commit_id"])


def _make_signed_semantic_bundle(
    tdp: Path,
    *,
    auth: v327.TrustedHarnessAuthority | None = None,
    subdir: str = "sem",
    run_tx_id: str | None = None,
) -> Tuple[v327.TrustedHarnessAuthority, Dict[str, Any], Dict[str, Any], Dict[str, Dict[str, Any]]]:
    if auth is None:
        auth = v327.TrustedHarnessAuthority.initialize_isolated(tdp / f"auth_{secrets.token_hex(4)}")
    tv = auth.export_public_verifier()
    led, cp, bar, led_sha, cp_sha, bar_sha, cid_val = _build_real_semantic_files_on_disk(tdp / subdir)
    tx = run_tx_id or f"r1u_tx_{secrets.token_hex(8)}"
    tgt_map = {cid: (_MOCK_SCH_SHA if cid == "5_exec_editsch" else _MOCK_PCB_SHA) for cid in v327.AUTHORITATIVE_7CLI_SPECS}
    inj = auth.issue_signed_injection_context(
        run_tx_id=tx,
        checkpoint_path=str(cp),
        checkpoint_sha256=cp_sha,
        ledger_path=str(led),
        ledger_sha256=led_sha,
        barrier_path=str(bar),
        barrier_sha256=bar_sha,
        barrier_commit_id=cid_val,
        target_sha256_by_cli=tgt_map,
    )
    nonce = inj["run_nonce"]
    obs: Dict[str, Dict[str, Any]] = {}
    for cid, spec in v327.AUTHORITATIVE_7CLI_SPECS.items():
        frames = list(v327.ALLOWED_PROBE_BOOTSTRAP_PREFIXES[0]) + list(spec["exact_legal_call_chain"])
        obs[cid] = {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "observed_fault_path": spec["expected_fault_path"],
            "fault_path_trace": {
                "run_tx_id": tx,
                "run_nonce": nonce,
                "invoked_script_relpath": spec["script"],
                "invoked_subcommand": spec["subcommand"],
                "injected_checkpoint_path": str(cp),
                "injected_barrier_path": str(bar),
                "injected_barrier_sha256": bar_sha,
                "injected_barrier_commit_id": cid_val,
                "barrier_exists_before_and_after": True,
                "observed_exception_checkpoint_path": str(cp),
                "stdout_checkpoint_path": str(cp),
                "stdout_audit_checkpoint_sha256": cp_sha,
                "observed_exception_commit_id": cid_val,
                "observed_durability_state": "PROOF_COMMIT_DIR_FSYNC_PENDING",
                "captured_call_frames": frames,
            },
            "zero_output_files": True,
            "target_sha256_after": tgt_map[cid],
            "ledger_sha256_after": led_sha,
            "checkpoint_sha256_after": cp_sha,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
    return auth, tv, inj, obs


def _make_synthetic_nonexistent_bundle(
    tdp: Path,
    *,
    auth: v327.TrustedHarnessAuthority | None = None,
) -> Tuple[v327.TrustedHarnessAuthority, Dict[str, Any], Dict[str, Any], Dict[str, Dict[str, Any]]]:
    if auth is None:
        auth = v327.TrustedHarnessAuthority.initialize_isolated(tdp / f"auth_syn_{secrets.token_hex(4)}")
    tv = auth.export_public_verifier()
    cp = str(tdp / "nonexistent/ledger_checkpoint.jsonl")
    led = str(tdp / "nonexistent/replay_ledger.json")
    bar = f"{cp}.durability.committing"
    cp_sha, led_sha, bar_sha = "a" * 64, "b" * 64, "c" * 64
    cid_val = "d" * 32
    tx = f"r1u_syn_{secrets.token_hex(8)}"
    tgt_map = {cid: (_MOCK_SCH_SHA if cid == "5_exec_editsch" else _MOCK_PCB_SHA) for cid in v327.AUTHORITATIVE_7CLI_SPECS}
    inj = auth.issue_signed_injection_context(
        run_tx_id=tx,
        checkpoint_path=cp,
        checkpoint_sha256=cp_sha,
        ledger_path=led,
        ledger_sha256=led_sha,
        barrier_path=bar,
        barrier_sha256=bar_sha,
        barrier_commit_id=cid_val,
        target_sha256_by_cli=tgt_map,
    )
    nonce = inj["run_nonce"]
    obs: Dict[str, Dict[str, Any]] = {}
    for cid, spec in v327.AUTHORITATIVE_7CLI_SPECS.items():
        frames = list(v327.ALLOWED_PROBE_BOOTSTRAP_PREFIXES[0]) + list(spec["exact_legal_call_chain"])
        obs[cid] = {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "observed_fault_path": spec["expected_fault_path"],
            "fault_path_trace": {
                "run_tx_id": tx,
                "run_nonce": nonce,
                "invoked_script_relpath": spec["script"],
                "invoked_subcommand": spec["subcommand"],
                "injected_checkpoint_path": cp,
                "injected_barrier_path": bar,
                "injected_barrier_sha256": bar_sha,
                "injected_barrier_commit_id": cid_val,
                "barrier_exists_before_and_after": True,
                "observed_exception_checkpoint_path": cp,
                "stdout_checkpoint_path": cp,
                "stdout_audit_checkpoint_sha256": cp_sha,
                "observed_exception_commit_id": cid_val,
                "observed_durability_state": "PROOF_COMMIT_DIR_FSYNC_PENDING",
                "captured_call_frames": frames,
            },
            "zero_output_files": True,
            "target_sha256_after": tgt_map[cid],
            "ledger_sha256_after": led_sha,
            "checkpoint_sha256_after": cp_sha,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
    return auth, tv, inj, obs


def _eval(
    obs: Any,
    inj: Any,
    auth: Any,
    *,
    contract: Any = _CONTRACT,
    c_sha: Any = _CONTRACT_SHA,
    c_blob: Any = _CONTRACT_BLOB,
    **kw: Any,
) -> Dict[str, Any]:
    return v327.evaluate_7cli_negative_binding(
        contract,
        obs,
        contract_sha256=c_sha,
        contract_git_blob=c_blob,
        expected_fault_injection=inj,
        trusted_authority=auth,
        **kw,
    )


class TestOfflineKitContractV51(unittest.TestCase):
    # --- 01..17: Core Contract, Exit Codes, Uniqueness & Frozen 7-CLI Baseline ---
    def test_01_contract_version_is_5_1(self) -> None:
        self.assertEqual(v327.CONTRACT_VERSION, "5.1")

    def test_02_exit_code_contract_constants(self) -> None:
        self.assertEqual(v327.EXIT_CODES, {"PASS": 0, "FAIL": 1, "PARTIAL": 2, "BLOCKED": 3})

    def test_03_missing_pass_field_never_defaults_true(self) -> None:
        v = v327.evaluate_verification_contract("windows_ntfs", {"DIGEST_AND_STATIC_INTEGRITY": {"status": "PASS"}}, ["DIGEST_AND_STATIC_INTEGRITY"])
        self.assertEqual(v["overall_status"], "FAIL")
        self.assertEqual(v["exit_code"], 1)

    def test_04_missing_required_check_fails(self) -> None:
        v = v327.evaluate_verification_contract("windows_ntfs", {}, ["DIGEST_AND_STATIC_INTEGRITY"])
        self.assertEqual(v["overall_status"], "FAIL")
        self.assertEqual(v["exit_code"], 1)

    def test_05_not_run_required_check_yields_partial_rc2(self) -> None:
        v = v327.evaluate_verification_contract(
            "posix_kicad9",
            {"DIGEST_AND_STATIC_INTEGRITY": {"status": "PASS", "pass": True}, "ALL_7_KICAD9_CLIS_POSITIVE_CONTROL": {"status": "NOT_RUN", "pass": False}},
            ["DIGEST_AND_STATIC_INTEGRITY", "ALL_7_KICAD9_CLIS_POSITIVE_CONTROL"],
        )
        self.assertEqual(v["overall_status"], "PARTIAL")
        self.assertEqual(v["exit_code"], 2)

    def test_06_blocked_required_check_yields_blocked_rc3(self) -> None:
        v = v327.evaluate_verification_contract(
            "windows_ntfs",
            {"PROOF_04_windows_ntfs_isolated_and_prod_block": {"status": "BLOCKED", "pass": False}},
            ["PROOF_04_windows_ntfs_isolated_and_prod_block"],
        )
        self.assertEqual(v["overall_status"], "BLOCKED")
        self.assertEqual(v["exit_code"], 3)

    def test_07_fail_overrides_partial_and_blocked(self) -> None:
        v = v327.evaluate_verification_contract(
            "posix_kicad9",
            {"A": {"status": "FAIL", "pass": False}, "B": {"status": "NOT_RUN", "pass": False}, "C": {"status": "BLOCKED", "pass": False}},
            ["A", "B", "C"],
        )
        self.assertEqual(v["overall_status"], "FAIL")
        self.assertEqual(v["exit_code"], 1)

    def test_08_authoritative_frozen_7cli_contract_byte_identical(self) -> None:
        res = v327.verify_authoritative_7cli_contract(_CONTRACT_BYTES, _CONTRACT)
        self.assertEqual(res["status"], "PASS")
        self.assertEqual(res["actual_sha256"], "aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c")
        self.assertEqual(res["actual_git_blob"], "0b8a98580c17cb885f47c154d0d6bb1fbe1807cd")

    def test_09_tampered_frozen_contract_rejected(self) -> None:
        bad = _CONTRACT_BYTES + b" "
        res = v327.verify_authoritative_7cli_contract(bad, _CONTRACT)
        self.assertEqual(res["status"], "FAIL")

    def test_10_missing_contract_bytes_blocked(self) -> None:
        res = v327.verify_authoritative_7cli_contract(None, None)
        self.assertEqual(res["status"], "BLOCKED")

    def test_11_duplicate_cli_in_contract_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            bad_c = copy.deepcopy(_CONTRACT)
            bad_c["clis"][1] = copy.deepcopy(bad_c["clis"][0])
            r = _eval(obs, inj, auth, contract=bad_c)
            self.assertEqual(r["status"], "FAIL")
            self.assertTrue(any("DUPLICATE_CLI_ID_IN_CONTRACT" in v for v in r["violations"]))

    def test_12_unknown_extra_cli_in_observations_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["8_rogue_cli"] = copy.deepcopy(obs["1_v3_apply"])
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    def test_13_missing_one_cli_observation_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            del obs["7_sipi_router"]
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    def test_14_wrong_contract_sha256_or_blob_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            r = _eval(obs, inj, auth, c_sha="0" * 64, c_blob="0" * 40)
            self.assertEqual(r["status"], "FAIL")

    def test_15_wrong_failure_code_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["1_v3_apply"]["actual_failure_code"] = "OPERATION_NOT_AUTHORIZED"
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    def test_16_non_zero_output_or_mutated_ledger_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["4_exec_place"]["zero_output_files"] = False
            obs["5_exec_editsch"]["ledger_sha256_unchanged"] = False
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    def test_17_cross_cli_inconsistent_run_tx_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["2_v2_apply"]["fault_path_trace"]["run_tx_id"] = "stale_tx_other_run"
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    # --- 18..22: Retained Old 5 R1-R Central Counterexamples ---
    def test_18_old_r1r_ce01_missing_subcommand_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["1_v3_apply"]["fault_path_trace"]["invoked_subcommand"] = None
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    def test_19_old_r1r_ce02_unrelated_checkpoint_path_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["3_pe_apply"]["fault_path_trace"]["observed_exception_checkpoint_path"] = "/tmp/unrelated_cp.jsonl"
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    def test_20_old_r1r_ce03_missing_checkpoint_path_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["4_exec_place"]["fault_path_trace"]["observed_exception_checkpoint_path"] = None
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    def test_21_old_r1r_ce04_reversed_call_stack_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["5_exec_editsch"]["fault_path_trace"]["captured_call_frames"].reverse()
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    def test_22_old_r1r_ce05_unhashable_call_stack_structured_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["6_exec_routereg"]["fault_path_trace"]["captured_call_frames"] = [{"bad": "dict"}, ["nested"]]
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    # --- 23..26: Retained Old 4 R1-S Central Counterexamples ---
    def test_23_old_r1s_ce01_duplicated_legal_frame_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            fr = obs["1_v3_apply"]["fault_path_trace"]["captured_call_frames"]
            fr.insert(5, fr[5])
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")
            self.assertTrue(any("TRACE_DUPLICATE_CALL_FRAME" in v for v in r["violations"]))

    def test_24_old_r1s_ce02_inserted_unrelated_frame_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            fr = obs["2_v2_apply"]["fault_path_trace"]["captured_call_frames"]
            fr.insert(5, "evil_module.fake_frame")
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")
            self.assertTrue(any("TRACE_UNRELATED_OR_UNEXPECTED_FRAME" in v for v in r["violations"]))

    def test_25_old_r1s_ce03_missing_injection_context_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, _, obs = _make_signed_semantic_bundle(Path(td))
            r = _eval(obs, None, auth)
            self.assertEqual(r["status"], "FAIL")

    def test_26_old_r1s_ce04_missing_context_plus_tmp_forged_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, _, obs = _make_signed_semantic_bundle(Path(td))
            for o in obs.values():
                o["fault_path_trace"]["injected_checkpoint_path"] = "/tmp/forged"
                o["fault_path_trace"]["observed_exception_checkpoint_path"] = "/tmp/forged"
                o["fault_path_trace"]["injected_barrier_path"] = "/tmp/forged.durability.committing"
            r = _eval(obs, None, auth)
            self.assertEqual(r["status"], "FAIL")

    # --- 27..29: Retained Old 3 R1-T Central Counterexamples ---
    def test_27_old_r1t_ce_t1_arbitrary_injection_source_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            inj_bad = copy.deepcopy(inj)
            inj_bad["injection_source"] = "arbitrary_untrusted_caller_string"
            r = _eval(obs, inj_bad, auth)
            self.assertEqual(r["status"], "FAIL")
            self.assertTrue(any("EXPECTED_FAULT_INJECTION_UNTRUSTED_SOURCE" in v for v in r["violations"]))

    def test_28_old_r1t_ce_t2_full_transaction_and_7cli_replay_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            r1 = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth)
            r2 = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth)
            self.assertEqual(r1["status"], "PASS")
            self.assertEqual(r2["status"], "FAIL")
            self.assertIn("FRESH_RUN_EVIDENCE_REPLAY_REJECTED", r2["violations"])

    def test_29_old_r1t_ce_t3_garbage_ledger_and_checkpoint_rejected_semantically(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            auth = v327.TrustedHarnessAuthority.initialize_isolated(tdp / "auth_g")
            gdir = tdp / "garbage"; gdir.mkdir()
            gled, gcp = gdir / "replay_ledger.json", gdir / "ledger_checkpoint.jsonl"
            gbar = gdir / "ledger_checkpoint.jsonl.durability.committing"
            gled.write_text("GARBAGE_LEDGER\n", encoding="utf-8")
            gcp.write_text("GARBAGE_CHECKPOINT\n", encoding="utf-8")
            gcid = secrets.token_hex(16)
            gbar.write_text(json.dumps({"commit_id": gcid, "phase": "PROOF_COMMIT_DIR_FSYNC_PENDING"}) + "\n", encoding="utf-8")
            tgt_map = {cid: (_MOCK_SCH_SHA if cid == "5_exec_editsch" else _MOCK_PCB_SHA) for cid in v327.AUTHORITATIVE_7CLI_SPECS}
            inj = auth.issue_signed_injection_context(
                run_tx_id=f"tx_g_{secrets.token_hex(6)}",
                checkpoint_path=str(gcp), checkpoint_sha256=v327.sha256_file(gcp),
                ledger_path=str(gled), ledger_sha256=v327.sha256_file(gled),
                barrier_path=str(gbar), barrier_sha256=v327.sha256_file(gbar),
                barrier_commit_id=gcid, target_sha256_by_cli=tgt_map,
            )
            obs = {}
            for cid, spec in v327.AUTHORITATIVE_7CLI_SPECS.items():
                obs[cid] = {
                    "actual_exit_code": 3, "json_parsed": True,
                    "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
                    "observed_fault_path": spec["expected_fault_path"],
                    "fault_path_trace": {
                        "run_tx_id": inj["run_tx_id"], "run_nonce": inj["run_nonce"],
                        "invoked_script_relpath": spec["script"], "invoked_subcommand": spec["subcommand"],
                        "injected_checkpoint_path": str(gcp), "injected_barrier_path": str(gbar),
                        "injected_barrier_sha256": inj["barrier_sha256"], "injected_barrier_commit_id": gcid,
                        "barrier_exists_before_and_after": True,
                        "observed_exception_checkpoint_path": str(gcp), "stdout_checkpoint_path": str(gcp),
                        "stdout_audit_checkpoint_sha256": inj["checkpoint_sha256"],
                        "observed_exception_commit_id": gcid, "observed_durability_state": "PROOF_COMMIT_DIR_FSYNC_PENDING",
                        "captured_call_frames": list(v327.ALLOWED_PROBE_BOOTSTRAP_PREFIXES[0]) + list(spec["exact_legal_call_chain"]),
                    },
                    "zero_output_files": True, "target_sha256_after": tgt_map[cid],
                    "ledger_sha256_after": inj["ledger_sha256"], "checkpoint_sha256_after": inj["checkpoint_sha256"],
                    "target_sha256_unchanged": True, "ledger_sha256_unchanged": True, "checkpoint_sha256_unchanged": True,
                }
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")
            self.assertFalse(r["on_disk_semantics"]["semantic_verified"])
            self.assertFalse(r["replay_guard_consumed"])

    # --- 30..32: NEW IC01-R1-U Central Counterexamples (CE-U1, CE-U2, CE-U3) ---
    def test_30_new_ce_u1_switch_replay_store_A_to_B_and_cross_authority_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            auth_a, _, inj, obs = _make_signed_semantic_bundle(tdp)
            auth_b = v327.TrustedHarnessAuthority.initialize_isolated(tdp / "auth_b")

            r1 = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth_a)
            self.assertEqual(r1["status"], "PASS")
            self.assertTrue(r1["fresh_execution_attested"])
            self.assertTrue(r1["on_disk_semantics"]["semantic_verified"])

            r2_same = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth_a)
            self.assertEqual(r2_same["status"], "FAIL")
            self.assertIn("FRESH_RUN_EVIDENCE_REPLAY_REJECTED", r2_same["violations"])

            # Attempt 1: Caller tries to switch replay_guard_store_path to Store B!
            r3_override = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth_a, replay_guard_store_path=tdp / "store_B.json")
            self.assertEqual(r3_override["status"], "FAIL")
            self.assertIn("CALLER_REPLAY_STORE_OVERRIDE_FORBIDDEN", r3_override["violations"])
            self.assertFalse(r3_override["fresh_execution_attested"])

            # Attempt 2: Caller tries to submit Authority A's context to Authority B!
            r4_cross_auth = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth_b)
            self.assertEqual(r4_cross_auth["status"], "FAIL")
            self.assertIn("EXPECTED_FAULT_INJECTION_AUTHORITY_ID_MISMATCH", r4_cross_auth["violations"])
            self.assertFalse(r4_cross_auth["fresh_execution_attested"])

    def test_31_new_ce_u2_delete_replay_store_or_anchor_and_replay_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            auth, _, inj, obs = _make_signed_semantic_bundle(tdp)
            r1 = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth)
            self.assertEqual(r1["status"], "PASS")

            # Delete store file -> default call MUST fail closed (never auto-reinit!)
            backup_store = auth.store_path.read_bytes()
            auth.store_path.unlink()
            r_del_store = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth)
            self.assertEqual(r_del_store["status"], "FAIL")
            self.assertIn("REPLAY_GUARD_STORE_MISSING_OR_DELETED_FAIL_CLOSED", r_del_store["violations"])
            self.assertFalse(r_del_store["fresh_execution_attested"])

            # Restore store but delete companion continuity anchor -> MUST fail closed!
            auth.store_path.write_bytes(backup_store)
            auth.anchor_path.unlink()
            r_del_anchor = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth)
            self.assertEqual(r_del_anchor["status"], "FAIL")
            self.assertIn("CONTINUITY_ANCHOR_MISSING_OR_DELETED_FAIL_CLOSED", r_del_anchor["violations"])
            self.assertFalse(r_del_anchor["fresh_execution_attested"])

    def test_32_new_ce_u3_verify_on_disk_false_in_fresh_mode_structurally_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            auth, _, inj, obs = _make_synthetic_nonexistent_bundle(tdp)
            # Explicit verify_on_disk=False in FRESH_RUN_ATTESTATION -> structurally rejected!
            r_false = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth, verify_on_disk=False)
            self.assertEqual(r_false["status"], "FAIL")
            self.assertFalse(r_false["pass"])
            self.assertFalse(r_false["fresh_execution_attested"])
            self.assertFalse(r_false["on_disk_semantics"]["semantic_verified"])
            self.assertFalse(r_false["replay_guard_consumed"])
            self.assertIn("FRESH_RUN_MANDATORY_ON_DISK_SEMANTIC_VERIFICATION_CANNOT_BE_DISABLED", r_false["violations"])

            # Default arguments (verify_on_disk defaults to True!) on nonexistent files -> FAIL!
            r_default = _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth)
            self.assertEqual(r_default["status"], "FAIL")
            self.assertFalse(r_default["fresh_execution_attested"])
            self.assertFalse(r_default["on_disk_semantics"]["semantic_verified"])
            self.assertIn("ON_DISK_CHECKPOINT_FILE_NOT_FOUND", r_default["violations"])

    # --- 33..54: Lifecycle, Restart Continuity, Rollback, Concurrency & Native Enforcement ---
    def test_33_missing_trusted_authority_returns_blocked_no_self_attestation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            r = _eval(obs, inj, None)
            self.assertEqual(r["status"], "BLOCKED")
            self.assertFalse(r["fresh_execution_attested"])

    def test_34_public_verifier_dict_alone_cannot_attest_fresh_run(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _, tv, inj, obs = _make_signed_semantic_bundle(Path(td))
            r = _eval(obs, inj, None, trusted_verifier=tv)
            self.assertEqual(r["status"], "BLOCKED")
            self.assertFalse(r["fresh_execution_attested"])

    def test_35_refuse_unauthorized_reinit_over_existing_store(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth = v327.TrustedHarnessAuthority.initialize_isolated(Path(td) / "st")
            with self.assertRaises(v327.AuthorityContinuityError):
                auth._store.initialize_genesis(
                    authority_id=auth.authority_id,
                    trust_root_id=auth.trust_root_id,
                    store_genesis_id="f" * 32,
                    sign_fn=auth._sign_bytes,
                )

    def test_36_restart_continuity_preserves_replay_history_and_allows_new_fresh_run(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            sdir = tdp / "persist_auth"
            auth1 = v327.TrustedHarnessAuthority.initialize_isolated(sdir)
            _, _, inj1, obs1 = _make_signed_semantic_bundle(tdp, auth=auth1, subdir="sem_1")
            r1 = _eval(copy.deepcopy(obs1), copy.deepcopy(inj1), auth1)
            self.assertEqual(r1["status"], "PASS")
            self.assertEqual(r1["authority_replay_seq"], 1)

            # Simulate process restart
            auth_resumed = v327.TrustedHarnessAuthority.resume_isolated(
                sdir, authority_id=auth1.authority_id, expected_store_genesis_id=auth1.store_genesis_id, expected_min_seq=1
            )
            # Replaying pre-restart run 1 MUST FAIL!
            r1_replay = _eval(copy.deepcopy(obs1), copy.deepcopy(inj1), auth_resumed)
            self.assertEqual(r1_replay["status"], "FAIL")
            self.assertIn("FRESH_RUN_EVIDENCE_REPLAY_REJECTED", r1_replay["violations"])

            # Submitting genuinely NEW fresh run 2 MUST PASS with seq=2!
            _, _, inj2, obs2 = _make_signed_semantic_bundle(tdp, auth=auth_resumed, subdir="sem_2")
            r2 = _eval(copy.deepcopy(obs2), copy.deepcopy(inj2), auth_resumed)
            self.assertEqual(r2["status"], "PASS")
            self.assertEqual(r2["authority_replay_seq"], 2)

    def test_37_single_file_store_rollback_detected_in_memory_and_on_restart(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            sdir = tdp / "rb_auth"
            auth = v327.TrustedHarnessAuthority.initialize_isolated(sdir)
            genesis_snapshot = auth.store_path.read_bytes()

            _, _, inj1, obs1 = _make_signed_semantic_bundle(tdp, auth=auth, subdir="sem_1")
            self.assertEqual(_eval(copy.deepcopy(obs1), copy.deepcopy(inj1), auth)["status"], "PASS")

            # Attacker rolls back store_path to genesis snapshot (seq=0) while anchor is at seq=1!
            auth.store_path.write_bytes(genesis_snapshot)
            r_rb = _eval(copy.deepcopy(obs1), copy.deepcopy(inj1), auth)
            self.assertEqual(r_rb["status"], "FAIL")
            self.assertIn("REPLAY_GUARD_STORE_ROLLBACK_OR_ANCHOR_DIVERGENCE_FAIL_CLOSED", r_rb["violations"])

            # Restart also fails closed on single-file rollback!
            with self.assertRaises(v327.AuthorityContinuityError):
                v327.TrustedHarnessAuthority.resume_isolated(sdir, authority_id=auth.authority_id)

    def test_38_companion_continuity_anchor_tampering_or_rollback_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            auth = v327.TrustedHarnessAuthority.initialize_isolated(tdp / "anc_auth")
            anc_genesis = auth.anchor_path.read_bytes()
            _, _, inj1, obs1 = _make_signed_semantic_bundle(tdp, auth=auth, subdir="sem_1")
            self.assertEqual(_eval(copy.deepcopy(obs1), copy.deepcopy(inj1), auth)["status"], "PASS")

            # Roll back companion anchor to seq=0 while store is seq=1 -> fail closed!
            auth.anchor_path.write_bytes(anc_genesis)
            _, _, inj2, obs2 = _make_signed_semantic_bundle(tdp, auth=auth, subdir="sem_2")
            r = _eval(obs2, inj2, auth)
            self.assertEqual(r["status"], "FAIL")
            self.assertIn("REPLAY_GUARD_STORE_ROLLBACK_OR_ANCHOR_DIVERGENCE_FAIL_CLOSED", r["violations"])

    def test_39_relocated_authority_state_directory_rejected_on_restart(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            sdir1 = tdp / "dir_orig"
            sdir2 = tdp / "dir_copied"
            auth = v327.TrustedHarnessAuthority.initialize_isolated(sdir1)
            shutil.copytree(sdir1, sdir2)
            with self.assertRaises(v327.AuthorityContinuityError):
                v327.TrustedHarnessAuthority.resume_isolated(sdir2, authority_id=auth.authority_id)

    def test_40_restart_below_supervisor_expected_min_seq_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            sdir = tdp / "minseq_auth"
            auth = v327.TrustedHarnessAuthority.initialize_isolated(sdir)
            with self.assertRaises(v327.AuthorityContinuityError):
                v327.TrustedHarnessAuthority.resume_isolated(sdir, authority_id=auth.authority_id, expected_min_seq=1)

    def test_41_two_independent_fresh_transactions_on_same_authority_both_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            auth = v327.TrustedHarnessAuthority.initialize_isolated(tdp / "two_tx")
            _, _, inj1, obs1 = _make_signed_semantic_bundle(tdp, auth=auth, subdir="sem_a")
            _, _, inj2, obs2 = _make_signed_semantic_bundle(tdp, auth=auth, subdir="sem_b")
            r1 = _eval(obs1, inj1, auth)
            r2 = _eval(obs2, inj2, auth)
            self.assertEqual(r1["status"], "PASS")
            self.assertEqual(r2["status"], "PASS")
            self.assertEqual(r1["authority_replay_seq"], 1)
            self.assertEqual(r2["authority_replay_seq"], 2)

    def test_42_concurrent_8_threads_same_fresh_bundle_exactly_one_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            auth, _, inj, obs = _make_signed_semantic_bundle(tdp)

            def _worker(_: int) -> str:
                return _eval(copy.deepcopy(obs), copy.deepcopy(inj), auth)["status"]

            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
                results = list(ex.map(_worker, range(8)))
            self.assertEqual(results.count("PASS"), 1)
            self.assertEqual(results.count("FAIL"), 7)

    def test_43_corrupted_replay_guard_store_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            auth.store_path.write_text("{CORRUPT_JSON!!!", encoding="utf-8")
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")
            self.assertTrue(any("REPLAY_GUARD_STORE_CORRUPTED_FAIL_CLOSED" in v for v in r["violations"]))

    def test_44_tampered_replay_store_signature_or_chain_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            doc = json.loads(auth.store_path.read_text(encoding="utf-8"))
            doc["entries"][0]["authority_signature_ed25519_hex"] = "0" * 128
            auth.store_path.write_text(json.dumps(doc), encoding="utf-8")
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")
            self.assertTrue(any("REPLAY_GUARD_STORE_ENTRY_SIGNATURE_INVALID" in v for v in r["violations"]))

    def test_45_rogue_untrusted_ed25519_key_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            auth_legit = v327.TrustedHarnessAuthority.initialize_isolated(tdp / "legit")
            _, _, inj_rogue, obs_rogue = _make_signed_semantic_bundle(tdp, subdir="sem_rogue")
            r = _eval(obs_rogue, inj_rogue, auth_legit)
            self.assertEqual(r["status"], "FAIL")
            self.assertIn("INJECTION_CONTEXT_SIGNATURE_INVALID_OR_UNTRUSTED", r["violations"])

    def test_46_missing_or_mismatched_run_nonce_in_trace_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["1_v3_apply"]["fault_path_trace"]["run_nonce"] = "0" * 32
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")
            self.assertTrue(any("TRACE_RUN_NONCE_MISMATCH" in v for v in r["violations"]))

    def test_47_historical_archive_readonly_allows_repeat_reads_never_attests_fresh_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            auth, tv, inj, obs = _make_signed_semantic_bundle(tdp)
            r1 = v327.evaluate_7cli_negative_binding(
                _CONTRACT, copy.deepcopy(obs),
                contract_sha256=_CONTRACT_SHA, contract_git_blob=_CONTRACT_BLOB,
                expected_fault_injection=copy.deepcopy(inj),
                trusted_verifier=tv,
                evaluation_mode=v327.MODE_HISTORICAL_ARCHIVE_READONLY,
                verify_on_disk=False,
            )
            r2 = v327.evaluate_7cli_negative_binding(
                _CONTRACT, copy.deepcopy(obs),
                contract_sha256=_CONTRACT_SHA, contract_git_blob=_CONTRACT_BLOB,
                expected_fault_injection=copy.deepcopy(inj),
                trusted_verifier=tv,
                evaluation_mode=v327.MODE_HISTORICAL_ARCHIVE_READONLY,
                verify_on_disk=False,
            )
            for r in (r1, r2):
                self.assertEqual(r["status"], "ARCHIVE_READONLY_VERIFIED")
                self.assertTrue(r["archive_integrity_valid"])
                self.assertFalse(r["pass"])
                self.assertFalse(r["fresh_execution_attested"])
                self.assertFalse(r["replay_guard_consumed"])
            # Store seq remains 0 (untouched!)
            self.assertEqual(auth.last_known_seq, 0)

    def test_48_real_semantic_halo_ledger_checkpoint_barrier_on_disk_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "PASS")
            self.assertTrue(r["pass"])
            self.assertTrue(r["fresh_execution_attested"])
            self.assertTrue(r["on_disk_semantics"]["semantic_verified"])
            self.assertEqual(r["on_disk_semantics"]["live_enforcement_exit_code"], 3)
            self.assertFalse(r["threat_model_boundary"]["claims_local_hash_chain_resists_privileged_host_root_rollback"])

    def test_49_valid_ledger_paired_with_mismatched_other_checkpoint_rejected_semantically(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            led_a, _, _, lsha_a, _, _, _ = _build_real_semantic_files_on_disk(tdp / "a")
            _, cp_b, bar_b, _, csha_b, bsha_b, cid_b = _build_real_semantic_files_on_disk(tdp / "b")
            auth = v327.TrustedHarnessAuthority.initialize_isolated(tdp / "auth_mm")
            tgt_map = {cid: (_MOCK_SCH_SHA if cid == "5_exec_editsch" else _MOCK_PCB_SHA) for cid in v327.AUTHORITATIVE_7CLI_SPECS}
            inj = auth.issue_signed_injection_context(
                run_tx_id=f"tx_mm_{secrets.token_hex(6)}",
                checkpoint_path=str(cp_b), checkpoint_sha256=csha_b,
                ledger_path=str(led_a), ledger_sha256=lsha_a,
                barrier_path=str(bar_b), barrier_sha256=bsha_b,
                barrier_commit_id=cid_b, target_sha256_by_cli=tgt_map,
            )
            obs = {}
            for cid, spec in v327.AUTHORITATIVE_7CLI_SPECS.items():
                obs[cid] = {
                    "actual_exit_code": 3, "json_parsed": True,
                    "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
                    "observed_fault_path": spec["expected_fault_path"],
                    "fault_path_trace": {
                        "run_tx_id": inj["run_tx_id"], "run_nonce": inj["run_nonce"],
                        "invoked_script_relpath": spec["script"], "invoked_subcommand": spec["subcommand"],
                        "injected_checkpoint_path": str(cp_b), "injected_barrier_path": str(bar_b),
                        "injected_barrier_sha256": bsha_b, "injected_barrier_commit_id": cid_b,
                        "barrier_exists_before_and_after": True,
                        "observed_exception_checkpoint_path": str(cp_b), "stdout_checkpoint_path": str(cp_b),
                        "stdout_audit_checkpoint_sha256": csha_b,
                        "observed_exception_commit_id": cid_b, "observed_durability_state": "PROOF_COMMIT_DIR_FSYNC_PENDING",
                        "captured_call_frames": list(v327.ALLOWED_PROBE_BOOTSTRAP_PREFIXES[0]) + list(spec["exact_legal_call_chain"]),
                    },
                    "zero_output_files": True, "target_sha256_after": tgt_map[cid],
                    "ledger_sha256_after": lsha_a, "checkpoint_sha256_after": csha_b,
                    "target_sha256_unchanged": True, "ledger_sha256_unchanged": True, "checkpoint_sha256_unchanged": True,
                }
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")
            self.assertIn("ON_DISK_CHECKPOINT_LEDGER_SHA256_BINDING_MISMATCH", r["violations"])
            self.assertFalse(r["replay_guard_consumed"])

    def test_50_invalid_evaluation_mode_and_wrong_types_structured_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            r_mode = _eval(obs, inj, auth, evaluation_mode="BOGUS_MODE")
            self.assertEqual(r_mode["status"], "FAIL")
            r_type = _eval(["not_a_dict"], ["not_a_dict"], auth)
            self.assertEqual(r_type["status"], "FAIL")

    def test_51_bool_as_int_exit_code_and_mutated_target_hash_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            auth, _, inj, obs = _make_signed_semantic_bundle(Path(td))
            obs["1_v3_apply"]["actual_exit_code"] = True
            obs["7_sipi_router"]["target_sha256_after"] = "0" * 64
            r = _eval(obs, inj, auth)
            self.assertEqual(r["status"], "FAIL")

    def test_52_wrong_dependency_fingerprint_or_wrong_os(self) -> None:
        if os.name == "nt":
            rep = v327.run_verification(profile="posix_kicad9", skip_positive_controls=True)
            self.assertEqual(rep["overall_status"], "BLOCKED")
            self.assertEqual(rep["exit_code"], 3)
        else:
            rep = v327.run_verification(profile="windows_ntfs", skip_positive_controls=True)
            self.assertEqual(rep["overall_status"], "BLOCKED")
            self.assertEqual(rep["exit_code"], 3)

    def test_53_simulated_missing_pcbnew_on_posix_returns_partial_rc2(self) -> None:
        if os.name != "posix":
            return
        rep = v327.run_verification(profile="posix_kicad9", simulate_missing_pcbnew=True, skip_positive_controls=True)
        self.assertEqual(rep["overall_status"], "PARTIAL")
        self.assertEqual(rep["exit_code"], 2)

    def test_54_real_native_platform_genuine_pass_rc0(self) -> None:
        prof = "windows_ntfs" if os.name == "nt" else "posix_kicad9"
        rep = v327.run_verification(profile=prof)
        self.assertEqual(rep["overall_status"], "PASS")
        self.assertEqual(rep["exit_code"], 0)
        self.assertEqual(rep["contract_version"], "5.1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
