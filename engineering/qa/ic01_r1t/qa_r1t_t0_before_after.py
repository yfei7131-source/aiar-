#!/usr/bin/env python3
"""
IC01-R1-T-01 / T0: Live Before-vs-After Comparison of CE-T1, CE-T2, CE-T3 + Normal Control
  - BEFORE: Pinned R1-S v4.2 evaluator (436d6822, blob 723aad63) — READ-ONLY
  - AFTER:  R1-T Contract v5.0 evaluator (engineering/qa/ic01_r1t/offline_v327_verify_kit/verify_v327_offline.py)
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import secrets
import tempfile
from pathlib import Path
from typing import Any, Dict

HERE = Path(__file__).resolve().parent
R1T_KIT = HERE / "offline_v327_verify_kit"
R1S_KIT = HERE.parent / "ic01_r1s/offline_v327_verify_kit"


def load_module_from(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(f"blob {len(b)}\0".encode("ascii") + b).hexdigest()


def run_comparison() -> Dict[str, Any]:
    v50_path = R1T_KIT / "verify_v327_offline.py"
    v50 = load_module_from("v327_v50_after", v50_path)
    t50 = load_module_from("test_v50_helpers", R1T_KIT / "test_offline_kit_contract.py")
    c_bytes = (R1T_KIT / "FROZEN_7CLI_CONTRACT.json").read_bytes()
    frozen = json.loads(c_bytes.decode("utf-8"))
    c_sha = hashlib.sha256(c_bytes).hexdigest()
    c_blob = git_blob_sha1(c_bytes)

    v42 = None
    v42_meta = None
    if (R1S_KIT / "verify_v327_offline.py").is_file():
        bp = R1S_KIT / "verify_v327_offline.py"
        bb = bp.read_bytes()
        v42 = load_module_from("v327_v42_before", bp)
        v42_meta = {
            "path": "engineering/qa/ic01_r1s/offline_v327_verify_kit/verify_v327_offline.py",
            "git_blob_sha1": git_blob_sha1(bb),
            "sha256": hashlib.sha256(bb).hexdigest(),
        }

    ab = v50_path.read_bytes()
    cases: Dict[str, Any] = {}

    with tempfile.TemporaryDirectory(prefix="r1t_t0_ba_") as td:
        tdp = Path(td)

        # NORMAL CONTROL (real semantically valid on-disk files + signed context + fresh store)
        led_ok, cp_ok, bar_ok, lsha_ok, csha_ok, bsha_ok, cid_ok = t50._build_real_semantic_files_on_disk(tdp / "ctrl")
        _, tv_ok, inj_ok, obs_ok = t50._make_signed_bundle(
            cp=str(cp_ok), led=str(led_ok), cp_sha=csha_ok, led_sha=lsha_ok, bar_sha=bsha_ok, commit_id=cid_ok
        )
        store_ctrl = tdp / "store_ctrl.json"
        b_ctrl = v42.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs_ok), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj_ok), verify_on_disk=True) if v42 else None
        a_ctrl = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs_ok), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj_ok), trusted_verifier=tv_ok, replay_guard_store_path=store_ctrl, verify_on_disk=True)
        cases["NORMAL_CONTROL"] = {
            "defect_id": "NORMAL",
            "mutation": "Semantically valid halo_replay_ledger_v4 + halo_replay_checkpoint_v1 + barrier + Ed25519 signed context + fresh replay store",
            "expected_secure_status": "PASS",
            "before_r1s_v42": {"status": b_ctrl["status"], "pass": b_ctrl["pass"]} if b_ctrl else None,
            "after_r1t_v50": {"status": a_ctrl["status"], "pass": a_ctrl["pass"], "fresh_execution_attested": a_ctrl["fresh_execution_attested"], "semantic_verified": a_ctrl["on_disk_semantics"]["semantic_verified"]},
            "after_verified": a_ctrl["status"] == "PASS" and a_ctrl["pass"] is True and a_ctrl["fresh_execution_attested"] is True,
        }

        # CE-T1 (R1S-GPT-QA-01): Arbitrary injection_source string
        _, tv1, inj1, obs1 = t50._make_signed_bundle()
        inj1_bad = copy.deepcopy(inj1)
        inj1_bad["injection_source"] = "attacker_arbitrary_untrusted_string"
        store1 = tdp / "store_t1.json"
        b_t1 = v42.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs1), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj1_bad)) if v42 else None
        a_t1 = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs1), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj1_bad), trusted_verifier=tv1, replay_guard_store_path=store1)
        cases["CE-T1"] = {
            "defect_id": "R1S-GPT-QA-01",
            "mutation": "Arbitrary caller injection_source='attacker_arbitrary_untrusted_string'",
            "expected_secure_status": "FAIL",
            "before_r1s_v42": {"status": b_t1["status"], "pass": b_t1["pass"]} if b_t1 else None,
            "before_bug_reproduced": (b_t1["status"] == "PASS") if b_t1 else None,
            "after_r1t_v50": {"status": a_t1["status"], "pass": a_t1["pass"], "violations": a_t1["violations"]},
            "after_verified": a_t1["status"] == "FAIL" and a_t1["pass"] is False,
        }

        # CE-T2 (R1S-GPT-QA-01): Identical complete transaction + 7-CLI bundle replayed twice
        _, tv2, inj2, obs2 = t50._make_signed_bundle()
        store2 = tdp / "store_t2.json"
        if v42:
            b_t2_1 = v42.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs2), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj2))
            b_t2_2 = v42.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs2), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj2))
            b_t2 = {"first_status": b_t2_1["status"], "second_status": b_t2_2["status"]}
        else:
            b_t2 = None
        a_t2_1 = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs2), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj2), trusted_verifier=tv2, replay_guard_store_path=store2)
        a_t2_2 = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs2), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj2), trusted_verifier=tv2, replay_guard_store_path=store2)
        cases["CE-T2"] = {
            "defect_id": "R1S-GPT-QA-01",
            "mutation": "Complete signed transaction + 7-CLI observations submitted twice verbatim in FRESH_RUN_ATTESTATION mode",
            "expected_secure_status": "1st PASS, 2nd FAIL (FRESH_RUN_EVIDENCE_REPLAY_REJECTED)",
            "before_r1s_v42": b_t2,
            "before_bug_reproduced": (b_t2["first_status"] == "PASS" and b_t2["second_status"] == "PASS") if b_t2 else None,
            "after_r1t_v50": {"first_status": a_t2_1["status"], "second_status": a_t2_2["status"], "second_violations": a_t2_2["violations"]},
            "after_verified": a_t2_1["status"] == "PASS" and a_t2_2["status"] == "FAIL",
        }

        # CE-T3 (R1S-GPT-QA-02): Garbage ledger & checkpoint files on disk with matching SHA-256 + verify_on_disk=True
        gdir = tdp / "garbage"; gdir.mkdir()
        gled = gdir / "replay_ledger.json"
        gcp = gdir / "ledger_checkpoint.jsonl"
        gbar = gdir / "ledger_checkpoint.jsonl.durability.committing"
        gled.write_text("NOT_A_VALID_LEDGER_GARBAGE\n", encoding="utf-8")
        gcp.write_text("NOT_A_VALID_CHECKPOINT_GARBAGE\n", encoding="utf-8")
        gcid = secrets.token_hex(16)
        gbar.write_text(json.dumps({"commit_id": gcid, "phase": "PROOF_COMMIT_DIR_FSYNC_PENDING"}) + "\n", encoding="utf-8")
        _, tv3, inj3, obs3 = t50._make_signed_bundle(
            cp=str(gcp), led=str(gled),
            cp_sha=v50.sha256_file(gcp), led_sha=v50.sha256_file(gled),
            bar_sha=v50.sha256_file(gbar), commit_id=gcid,
        )
        store3 = tdp / "store_t3.json"
        b_t3 = v42.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs3), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj3), verify_on_disk=True) if v42 else None
        a_t3 = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs3), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj3), trusted_verifier=tv3, replay_guard_store_path=store3, verify_on_disk=True)
        cases["CE-T3"] = {
            "defect_id": "R1S-GPT-QA-02",
            "mutation": "Garbage non-JSON ledger & checkpoint files on disk with real matching SHA-256s + verify_on_disk=True",
            "expected_secure_status": "FAIL (halo_trust_core semantic verification rejects garbage ledger & checkpoint)",
            "before_r1s_v42": {"status": b_t3["status"], "pass": b_t3["pass"]} if b_t3 else None,
            "before_bug_reproduced": (b_t3["status"] == "PASS") if b_t3 else None,
            "after_r1t_v50": {"status": a_t3["status"], "pass": a_t3["pass"], "violations": a_t3["violations"]},
            "after_verified": a_t3["status"] == "FAIL" and a_t3["pass"] is False,
        }

    return {
        "comparison": "IC01_R1_T_01_T0_BEFORE_VS_AFTER_CE_T1_T3",
        "before_r1s_v42_evaluator": v42_meta,
        "after_r1t_v50_evaluator": {
            "path": "engineering/qa/ic01_r1t/offline_v327_verify_kit/verify_v327_offline.py",
            "contract_version": v50.CONTRACT_VERSION,
            "git_blob_sha1": git_blob_sha1(ab),
            "sha256": hashlib.sha256(ab).hexdigest(),
        },
        "authoritative_frozen_7cli_contract": {"sha256": c_sha, "git_blob_sha1": c_blob},
        "all_3_before_reproduced": (
            all(cases[f"CE-T{i}"]["before_bug_reproduced"] for i in range(1, 4))
            if v42 is not None else None
        ),
        "all_4_after_verified": all(v["after_verified"] for v in cases.values()),
        "cases": cases,
    }


if __name__ == "__main__":
    print(json.dumps(run_comparison(), indent=2, ensure_ascii=False))
