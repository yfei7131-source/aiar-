#!/usr/bin/env python3
"""
Contract v5.0 Regression Tests (45 Tests)
Closes:
  - R1S-GPT-QA-01:
      * CE-T1: Arbitrary caller injection_source / untrusted key / forged signature -> FAIL;
               missing trusted_verifier -> BLOCKED (no self-attestation!)
      * CE-T2: Identical complete transaction + 7-CLI bundle replayed twice -> 1st PASS, 2nd FAIL
      * Concurrent 8-thread race on identical fresh bundle -> exactly 1 PASS, 7 FAIL
      * Corrupted / empty / broken-chain / missing-after-restart replay store -> fail-closed FAIL
      * HISTORICAL_ARCHIVE_READONLY allows lawful repeated offline review with
        fresh_execution_attested=False and NEVER passes evaluate_verification_contract()
  - R1S-GPT-QA-02:
      * CE-T3: Garbage ledger/checkpoint with matching SHA-256 + verify_on_disk=True -> FAIL
      * Valid ledger + mismatched checkpoint (different ledger_id/sha) -> FAIL
      * Real semantically valid halo_replay_ledger_v4 + halo_replay_checkpoint_v1 + barrier -> PASS
Retains:
  - ALL 5 old R1-R CEs (R1Q-GPT-QA-01..03)
  - ALL 4 old R1-S CEs (R1R-GPT-QA-01..02)
  - ALL R1P / R1O / R1N contract & counterexample tests
  - Real native platform genuine run -> PASS (rc=0)
"""
from __future__ import annotations

import concurrent.futures
import copy
import json
import os
import secrets
import sys
import tempfile
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT_DIR))
sys.path.insert(0, str(KIT_DIR / "runtime/engineering/eda/EDA-03/tools"))
import verify_v327_offline as v327  # noqa: E402
import halo_trust_core as htc  # noqa: E402

CONTRACT_BYTES = (KIT_DIR / "FROZEN_7CLI_CONTRACT.json").read_bytes()
FROZEN_7CLI = json.loads(CONTRACT_BYTES.decode("utf-8"))
CONTRACT_SHA256 = v327.sha256_bytes(CONTRACT_BYTES)
CONTRACT_GIT_BLOB = v327.git_blob_sha1_bytes(CONTRACT_BYTES)

_MOCK_PCB_SHA = "d" * 64
_MOCK_SCH_SHA = "e" * 64
_TARGET_MAP = {
    cid: (_MOCK_SCH_SHA if cid == "5_exec_editsch" else _MOCK_PCB_SHA)
    for cid in v327.AUTHORITATIVE_7CLI_SPECS
}


def _make_signed_bundle(
    authority: v327.TrustedHarnessAuthority | None = None,
    *,
    cp: str = "/tmp/mock/ledger_checkpoint.jsonl",
    led: str = "/tmp/mock/replay_ledger.json",
    cp_sha: str = "b" * 64,
    led_sha: str = "c" * 64,
    bar_sha: str = "a" * 64,
    commit_id: str | None = None,
    run_tx_id: str | None = None,
    with_bootstrap_prefix: bool = True,
) -> tuple[v327.TrustedHarnessAuthority, dict, dict, dict]:
    auth = authority if authority is not None else v327.TrustedHarnessAuthority()
    tv = auth.export_public_verifier()
    cid_val = commit_id if commit_id is not None else secrets.token_hex(16)
    tx_val = run_tx_id if run_tx_id is not None else f"r1t_tx_{secrets.token_hex(6)}"
    bar = f"{cp}.durability.committing"
    inj = auth.issue_signed_injection_context(
        run_tx_id=tx_val,
        checkpoint_path=cp,
        checkpoint_sha256=cp_sha,
        ledger_path=led,
        ledger_sha256=led_sha,
        barrier_path=bar,
        barrier_sha256=bar_sha,
        barrier_commit_id=cid_val,
        target_sha256_by_cli=_TARGET_MAP,
    )
    prefix = list(v327.ALLOWED_PROBE_BOOTSTRAP_PREFIXES[0]) if with_bootstrap_prefix else []
    obs = {}
    for c in FROZEN_7CLI["clis"]:
        k = c["cli_id"]
        fr = prefix + list(v327.AUTHORITATIVE_7CLI_SPECS[k]["exact_legal_call_chain"])
        obs[k] = {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "observed_fault_path": v327.synthesize_observed_fault_path(c["script"], c["subcommand"], fr),
            "fault_path_trace": {
                "run_tx_id": tx_val,
                "run_nonce": inj["run_nonce"],
                "invoked_script_relpath": c["script"],
                "invoked_subcommand": c["subcommand"],
                "injected_checkpoint_path": cp,
                "injected_barrier_path": bar,
                "injected_barrier_sha256": bar_sha,
                "injected_barrier_commit_id": cid_val,
                "barrier_exists_before_and_after": True,
                "observed_exception_checkpoint_path": cp,
                "stdout_checkpoint_path": cp if k != "7_sipi_router" else None,
                "stdout_audit_checkpoint_sha256": cp_sha if k != "7_sipi_router" else None,
                "observed_exception_commit_id": cid_val,
                "observed_durability_state": "PROOF_COMMIT_DIR_FSYNC_PENDING",
                "captured_call_frames": fr,
            },
            "zero_output_files": True,
            "target_sha256_after": _TARGET_MAP[k],
            "ledger_sha256_after": led_sha,
            "checkpoint_sha256_after": cp_sha,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
    return auth, tv, inj, obs


def _build_real_semantic_files_on_disk(tdp: Path) -> tuple[Path, Path, Path, str, str, str, str]:
    ld, cd = tdp / "ld", tdp / "cd"
    ld.mkdir(parents=True, exist_ok=True)
    cd.mkdir(parents=True, exist_ok=True)
    led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
    rl = htc.ReplayLedger(led, isolated_test_mode=True)
    rl.record_consumed("TEST-CAP-SEM00", f"nonce_{secrets.token_hex(4)}", "1" * 64, "apply_patch", _MOCK_PCB_SHA, "tx_sem_00")
    htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
    led_sha, cp_sha = v327.sha256_file(led), v327.sha256_file(cp)
    b_doc = htc._build_durability_proof_doc(
        target_basename=cp.name, phase="PROOF_COMMIT_DIR_FSYNC_PENDING",
        prev_file_sha256=cp_sha, target_file_sha256=cp_sha, target_bytes=cp.stat().st_size,
        file_fsync_confirmed=True, dir_fsync_confirmed=True, platform_dir_fsync_supported=True,
    )
    bar = htc.durability_barrier_path_for(cp)
    bar.write_text(json.dumps(b_doc, indent=2) + "\n", encoding="utf-8")
    return led, cp, bar, led_sha, cp_sha, v327.sha256_file(bar), str(b_doc["commit_id"])


class TestOfflineKitContractV50(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory(prefix="v50_ut_")
        self.store = Path(self._td.name) / "replay_guard.json"

    def tearDown(self) -> None:
        self._td.cleanup()

    def _eval(self, obs, *, tv, inj, contract=None, sha=CONTRACT_SHA256, blob=CONTRACT_GIT_BLOB, store="DEFAULT", mode=v327.MODE_FRESH_RUN_ATTESTATION, on_disk=False, req_exist=False):
        return v327.evaluate_7cli_negative_binding(
            FROZEN_7CLI if contract is None else contract,
            obs,
            contract_sha256=sha,
            contract_git_blob=blob,
            expected_fault_injection=inj,
            trusted_verifier=tv,
            replay_guard_store_path=self.store if store == "DEFAULT" else store,
            evaluation_mode=mode,
            verify_on_disk=on_disk,
            require_existing_replay_store=req_exist,
        )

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

    # --- R1O-GPT-QA-01 tests (5-9) ---
    def test_05_rc3_with_wrong_failure_code_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["4_exec_place"]["actual_failure_code"] = "REPLAY_LEDGER_MISSING_BLOCKED"
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))

    def test_06_rc3_with_unparsed_json_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["7_sipi_router"]["json_parsed"] = False
        obs["7_sipi_router"]["actual_failure_code"] = None
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))

    def test_07_wrong_auth_or_permission_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["1_v3_apply"]["actual_exit_code"] = 1
        obs["1_v3_apply"]["actual_failure_code"] = "AUTH_OPERATION_NOT_ALLOWED"
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))

    def test_08_no_fault_injected_rc0_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["2_v2_apply"]["actual_exit_code"] = 0
        obs["2_v2_apply"]["actual_failure_code"] = None
        obs["2_v2_apply"]["zero_output_files"] = False
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))

    def test_09_clean_signed_fresh_bundle_passes(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual((ev["status"], ev["pass"], ev["fresh_execution_attested"], ev["replay_guard_consumed"]), ("PASS", True, True, True))

    # --- R1P-GPT-QA-01 & R1P-GPT-QA-02 tests (10-17) ---
    def test_10_r1p_duplicate_clis_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        dup = copy.deepcopy(FROZEN_7CLI); dup["clis"] = [copy.deepcopy(FROZEN_7CLI["clis"][0]) for _ in range(7)]
        ev = self._eval({"1_v3_apply": obs["1_v3_apply"]}, tv=tv, inj=inj, contract=dup)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))

    def test_11_r1p_unknown_extra_cli_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["8_rogue"] = copy.deepcopy(obs["1_v3_apply"])
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))

    def test_12_r1p_tampered_contract_digest_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        ev = self._eval(obs, tv=tv, inj=inj, sha="0" * 64)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))

    def test_13_r1p_live_tampered_contract_file_fails_rc1(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v50_tamp_") as td:
            bp = Path(td) / "BAD.json"
            bd = copy.deepcopy(FROZEN_7CLI); bd["clis"] = [copy.deepcopy(FROZEN_7CLI["clis"][0]) for _ in range(7)]
            bp.write_text(json.dumps(bd), encoding="utf-8")
            rep = v327.run_verification(profile="auto", skip_positive_controls=True, frozen_7cli_path_override=bp)
            self.assertEqual((rep["overall_status"], rep["exit_code"]), ("FAIL", 1))

    def test_14_r1p_wrong_observed_fault_path_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["3_pe_apply"]["observed_fault_path"] = "WRONG_PATH"
        self.assertEqual(self._eval(obs, tv=tv, inj=inj)["status"], "FAIL")

    def test_15_r1p_missing_observed_fault_path_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        del obs["5_exec_editsch"]["observed_fault_path"]
        self.assertEqual(self._eval(obs, tv=tv, inj=inj)["status"], "FAIL")

    def test_16_r1p_mismatched_commit_id_or_missing_trace_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["6_exec_routereg"]["fault_path_trace"]["observed_exception_commit_id"] = "deadbeef" * 4
        self.assertEqual(self._eval(obs, tv=tv, inj=inj)["status"], "FAIL")

    def test_17_r1p_forged_path_contradicting_frames_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["2_v2_apply"]["fault_path_trace"]["captured_call_frames"] = ["apply_halo_v2_patch.<module>", "halo_trust_core.unrelated"]
        self.assertEqual(self._eval(obs, tv=tv, inj=inj)["status"], "FAIL")

    # --- R1Q-GPT-QA-01..03 (Old 5 CEs, 18-22) ---
    def test_18_old_r1r_ce01_missing_subcommand_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        del obs["4_exec_place"]["fault_path_trace"]["invoked_subcommand"]
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual(ev["status"], "FAIL")
        self.assertTrue(any("TRACE_MISSING_OR_INVALID_SUBCOMMAND" in v for v in ev["violations"]))

    def test_19_old_r1r_ce02_unrelated_checkpoint_path_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["1_v3_apply"]["fault_path_trace"]["observed_exception_checkpoint_path"] = "/tmp/unrelated/cp.jsonl"
        self.assertEqual(self._eval(obs, tv=tv, inj=inj)["status"], "FAIL")

    def test_20_old_r1r_ce03_missing_checkpoint_path_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        del obs["2_v2_apply"]["fault_path_trace"]["observed_exception_checkpoint_path"]
        self.assertEqual(self._eval(obs, tv=tv, inj=inj)["status"], "FAIL")

    def test_21_old_r1r_ce04_reversed_call_stack_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["3_pe_apply"]["fault_path_trace"]["captured_call_frames"] = list(reversed(obs["3_pe_apply"]["fault_path_trace"]["captured_call_frames"]))
        self.assertEqual(self._eval(obs, tv=tv, inj=inj)["status"], "FAIL")

    def test_22_old_r1r_ce05_unhashable_call_stack_structured_fail(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["5_exec_editsch"]["fault_path_trace"]["captured_call_frames"] = [{"dict": 1}, ["list"]]
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual(ev["status"], "FAIL")
        self.assertTrue(any("TRACE_INVALID_CALL_FRAME_ELEMENT_TYPE" in v for v in ev["violations"]))

    # --- R1R-GPT-QA-01..02 (Old 4 CEs, 23-26) ---
    def test_23_old_r1s_ce01_duplicated_legal_frame_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle(with_bootstrap_prefix=False)
        obs["1_v3_apply"]["fault_path_trace"]["captured_call_frames"].insert(2, "halo_patch_engine_v3.apply_patch_v3")
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual(ev["status"], "FAIL")
        self.assertTrue(any("TRACE_DUPLICATE_CALL_FRAME" in v for v in ev["violations"]))

    def test_24_old_r1s_ce02_inserted_unrelated_frame_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle(with_bootstrap_prefix=False)
        obs["4_exec_place"]["fault_path_trace"]["captured_call_frames"].insert(2, "evil.spoof")
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual(ev["status"], "FAIL")
        self.assertTrue(any("TRACE_UNRELATED_OR_UNEXPECTED_FRAME" in v for v in ev["violations"]))

    def test_25_old_r1s_ce03_missing_injection_context_rejected(self) -> None:
        _, tv, _, obs = _make_signed_bundle()
        ev = self._eval(obs, tv=tv, inj=None)
        self.assertEqual(ev["status"], "FAIL")
        self.assertTrue(any("MISSING_INDEPENDENT_FAULT_INJECTION_CONTEXT" in v for v in ev["violations"]))

    def test_26_old_r1s_ce04_missing_context_plus_tmp_forged_rejected(self) -> None:
        _, tv, _, obs = _make_signed_bundle()
        for k in obs:
            obs[k]["fault_path_trace"]["observed_exception_checkpoint_path"] = "/tmp/forged/cp.jsonl"
            obs[k]["fault_path_trace"]["injected_barrier_path"] = "/tmp/forged/cp.jsonl.durability.committing"
        ev = self._eval(obs, tv=tv, inj=None)
        self.assertEqual(ev["status"], "FAIL")

    # --- NEW THREE CENTRAL COUNTEREXAMPLES R1S-GPT-QA-01..02 (27-29) ---
    def test_27_new_ce_t1_arbitrary_injection_source_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        bad_inj = copy.deepcopy(inj)
        bad_inj["injection_source"] = "attacker_arbitrary_untrusted_string"
        ev = self._eval(obs, tv=tv, inj=bad_inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("EXPECTED_FAULT_INJECTION_UNTRUSTED_SOURCE" in v for v in ev["violations"]))
        self.assertTrue(any("INJECTION_CONTEXT_SIGNATURE_INVALID_OR_UNTRUSTED" in v or "CONTEXT_SHA256_MISMATCH" in v for v in ev["violations"]))

    def test_28_new_ce_t2_full_transaction_and_7cli_replay_rejected_on_second_submit(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        ev1 = self._eval(copy.deepcopy(obs), tv=tv, inj=copy.deepcopy(inj))
        self.assertEqual((ev1["status"], ev1["pass"], ev1["fresh_execution_attested"]), ("PASS", True, True))
        # Exact same complete bundle replayed verbatim -> MUST FAIL!
        ev2 = self._eval(copy.deepcopy(obs), tv=tv, inj=copy.deepcopy(inj))
        self.assertEqual((ev2["status"], ev2["pass"], ev2["fresh_execution_attested"]), ("FAIL", False, False))
        self.assertTrue(any("FRESH_RUN_EVIDENCE_REPLAY_REJECTED" in v for v in ev2["violations"]))

    def test_29_new_ce_t3_garbage_ledger_and_checkpoint_with_real_sha_and_verify_on_disk_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v50_cet3_") as td:
            tdp = Path(td)
            bad_led = tdp / "replay_ledger.json"
            bad_cp = tdp / "ledger_checkpoint.jsonl"
            bad_bar = tdp / "ledger_checkpoint.jsonl.durability.committing"
            bad_led.write_text("NOT_A_VALID_LEDGER_GARBAGE\n", encoding="utf-8")
            bad_cp.write_text("NOT_A_VALID_CHECKPOINT_GARBAGE\n", encoding="utf-8")
            cid_val = secrets.token_hex(16)
            bad_bar.write_text(json.dumps({"commit_id": cid_val, "phase": "PROOF_COMMIT_DIR_FSYNC_PENDING"}) + "\n", encoding="utf-8")
            _, tv, inj, obs = _make_signed_bundle(
                cp=str(bad_cp), led=str(bad_led),
                cp_sha=v327.sha256_file(bad_cp), led_sha=v327.sha256_file(bad_led),
                bar_sha=v327.sha256_file(bad_bar), commit_id=cid_val,
            )
            ev = self._eval(obs, tv=tv, inj=inj, on_disk=True)
            self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
            self.assertTrue(any("ON_DISK_LEDGER_SEMANTIC_INVALID" in v for v in ev["violations"]))
            self.assertTrue(any("ON_DISK_CHECKPOINT_SEMANTIC_INVALID" in v for v in ev["violations"]))

    # --- ADDITIONAL T1/T2 TRUST, CONCURRENCY, FAIL-CLOSED & SEMANTIC COUNTEREXAMPLES (30-42) ---
    def test_30_missing_trusted_verifier_returns_blocked_no_self_attestation(self) -> None:
        _, _, inj, obs = _make_signed_bundle()
        ev = self._eval(obs, tv=None, inj=inj)
        self.assertEqual((ev["status"], ev["pass"], ev["fresh_execution_attested"]), ("BLOCKED", False, False))
        self.assertTrue(any("MISSING_INDEPENDENT_TRUSTED_VERIFIER_BLOCKED" in v for v in ev["violations"]))

    def test_31_missing_replay_guard_store_in_fresh_mode_returns_blocked(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        ev = self._eval(obs, tv=tv, inj=inj, store=None)
        self.assertEqual((ev["status"], ev["pass"]), ("BLOCKED", False))
        self.assertTrue(any("MISSING_ISOLATED_REPLAY_GUARD_STORE_BLOCKED" in v for v in ev["violations"]))

    def test_32_signed_by_rogue_untrusted_ed25519_key_rejected(self) -> None:
        legit_auth = v327.TrustedHarnessAuthority()
        rogue_auth = v327.TrustedHarnessAuthority()
        _, _, rogue_inj, obs = _make_signed_bundle(authority=rogue_auth)
        ev = self._eval(obs, tv=legit_auth.export_public_verifier(), inj=rogue_inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("INJECTION_CONTEXT_SIGNATURE_INVALID_OR_UNTRUSTED" in v for v in ev["violations"]))

    def test_33_missing_or_mismatched_run_nonce_in_trace_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["6_exec_routereg"]["fault_path_trace"]["run_nonce"] = "0" * 32
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("6_exec_routereg:TRACE_RUN_NONCE_MISMATCH" in v for v in ev["violations"]))

    def test_34_concurrent_8_threads_same_fresh_bundle_exactly_one_passes(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()

        def _submit(_: int) -> str:
            r = self._eval(copy.deepcopy(obs), tv=tv, inj=copy.deepcopy(inj))
            return r["status"]

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(_submit, range(8)))
        self.assertEqual(statuses.count("PASS"), 1, f"Expected exactly 1 PASS, got {statuses}")
        self.assertEqual(statuses.count("FAIL"), 7, f"Expected 7 FAIL replays, got {statuses}")

    def test_35_corrupted_replay_guard_store_fails_closed(self) -> None:
        self.store.write_text("{CORRUPTED_JSON", encoding="utf-8")
        _, tv, inj, obs = _make_signed_bundle()
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("REPLAY_GUARD_STORE_CORRUPTED_FAIL_CLOSED" in v for v in ev["violations"]))

    def test_36_broken_replay_store_hash_chain_fails_closed(self) -> None:
        _, tv1, inj1, obs1 = _make_signed_bundle()
        self.assertEqual(self._eval(obs1, tv=tv1, inj=inj1)["status"], "PASS")
        doc = json.loads(self.store.read_text(encoding="utf-8"))
        doc["entries"][0]["run_tx_id"] = "tampered_tx_id"
        self.store.write_text(json.dumps(doc), encoding="utf-8")
        _, tv2, inj2, obs2 = _make_signed_bundle()
        ev2 = self._eval(obs2, tv=tv2, inj=inj2)
        self.assertEqual((ev2["status"], ev2["pass"]), ("FAIL", False))
        self.assertTrue(any("REPLAY_GUARD_STORE_ENTRY_HASH_MISMATCH" in v for v in ev2["violations"]))

    def test_37_missing_replay_store_when_require_existing_fails_closed(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        ev = self._eval(obs, tv=tv, inj=inj, req_exist=True)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        self.assertTrue(any("REPLAY_GUARD_STORE_MISSING_FAIL_CLOSED" in v for v in ev["violations"]))

    def test_38_historical_archive_readonly_allows_repeat_reads_but_never_attests_fresh_pass(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        r1 = self._eval(copy.deepcopy(obs), tv=tv, inj=copy.deepcopy(inj), store=None, mode=v327.MODE_HISTORICAL_ARCHIVE_READONLY)
        r2 = self._eval(copy.deepcopy(obs), tv=tv, inj=copy.deepcopy(inj), store=None, mode=v327.MODE_HISTORICAL_ARCHIVE_READONLY)
        self.assertEqual((r1["status"], r1["archive_integrity_valid"], r1["fresh_execution_attested"], r1["pass"]), ("ARCHIVE_READONLY_VERIFIED", True, False, False))
        self.assertEqual((r2["status"], r2["archive_integrity_valid"], r2["fresh_execution_attested"], r2["pass"]), ("ARCHIVE_READONLY_VERIFIED", True, False, False))
        # Feeding archive-readonly result into evaluate_verification_contract MUST FAIL (rc=1)!
        checks = {k: {"status": "PASS", "pass": True} for k in v327.REQUIRED_CHECKS_BY_PROFILE["posix_kicad9"]}
        checks["ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING"] = r1
        verdict = v327.evaluate_verification_contract("posix_kicad9", checks)
        self.assertEqual((verdict["overall_status"], verdict["exit_code"], verdict["all_checks_passed"]), ("FAIL", 1, False))

    def test_39_real_semantic_halo_ledger_checkpoint_barrier_on_disk_passes(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v50_sem_ok_") as td:
            led, cp, bar, lsha, csha, bsha, cid_val = _build_real_semantic_files_on_disk(Path(td))
            _, tv, inj, obs = _make_signed_bundle(
                cp=str(cp), led=str(led), cp_sha=csha, led_sha=lsha, bar_sha=bsha, commit_id=cid_val
            )
            ev = self._eval(obs, tv=tv, inj=inj, on_disk=True)
            self.assertEqual((ev["status"], ev["pass"], ev["on_disk_semantics"]["semantic_verified"]), ("PASS", True, True))

    def test_40_valid_ledger_paired_with_mismatched_other_checkpoint_rejected_semantically(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v50_sem_mis_") as td:
            tdp = Path(td)
            led1, _, _, lsha1, _, _, _ = _build_real_semantic_files_on_disk(tdp / "a")
            _, cp2, bar2, _, csha2, bsha2, cid2 = _build_real_semantic_files_on_disk(tdp / "b")
            # Pair valid ledger from run A with valid checkpoint+barrier from run B!
            _, tv, inj, obs = _make_signed_bundle(
                cp=str(cp2), led=str(led1), cp_sha=csha2, led_sha=lsha1, bar_sha=bsha2, commit_id=cid2
            )
            ev = self._eval(obs, tv=tv, inj=inj, on_disk=True)
            self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
            self.assertTrue(any("ON_DISK_CHECKPOINT_LEDGER_SHA256_BINDING_MISMATCH" in v for v in ev["violations"]))

    def test_41_invalid_evaluation_mode_and_wrong_types_structured_fail(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        ev = self._eval(obs, tv=tv, inj=inj, mode="UNKNOWN_MODE")
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))
        ev2 = self._eval(obs, tv="not_a_dict", inj=inj)
        self.assertEqual((ev2["status"], ev2["pass"]), ("BLOCKED", False))

    def test_42_bool_as_int_exit_code_and_mutated_target_hash_rejected(self) -> None:
        _, tv, inj, obs = _make_signed_bundle()
        obs["1_v3_apply"]["actual_exit_code"] = True
        obs["5_exec_editsch"]["target_sha256_after"] = "9" * 64
        ev = self._eval(obs, tv=tv, inj=inj)
        self.assertEqual((ev["status"], ev["pass"]), ("FAIL", False))

    # --- Platform / dependency / genuine live execution tests (43-45) ---
    def test_43_wrong_dependency_fingerprint_or_wrong_os(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", override_expected_fingerprint="0" * 64, skip_positive_controls=True)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("FAIL", 1, False))
        else:
            rep = v327.run_verification(profile="posix_kicad9")
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("BLOCKED", 3, False))

    def test_44_simulated_missing_pcbnew_on_posix_returns_partial_rc2(self) -> None:
        if os.name == "posix":
            rep = v327.run_verification(profile="posix_kicad9", simulate_missing_pcbnew=True, skip_positive_controls=True)
            self.assertEqual((rep["overall_status"], rep["exit_code"], rep["all_checks_passed"]), ("PARTIAL", 2, False))

    def test_45_real_native_platform_genuine_pass_rc0(self) -> None:
        rep = v327.run_verification(profile="auto")
        self.assertEqual(rep["overall_status"], "PASS", f"Expected PASS: {rep}")
        self.assertEqual(rep["exit_code"], 0)
        self.assertTrue(rep["all_checks_passed"])
        if os.name == "posix":
            neg = rep["checks"]["ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING"]
            self.assertTrue(neg["pass"], f"Negative binding failed: {neg}")
            self.assertTrue(neg["fresh_execution_attested"])
            self.assertTrue(neg["replay_guard_consumed"])
            self.assertTrue(neg["trusted_verifier_verified"])
            self.assertTrue(neg["on_disk_semantics"]["semantic_verified"])
            self.assertTrue(rep["checks"]["ALL_7_KICAD9_CLIS_POSITIVE_CONTROL"]["pass"])
            self.assertTrue(rep["checks"]["WRONG_PERMISSION_DISTINCT_ERROR_COUNTEREXAMPLE"]["pass"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
