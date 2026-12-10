#!/usr/bin/env python3
"""
IC01-R1-U-01 / U0: Live Before-vs-After Comparison of CE-U1, CE-U2, CE-U3 + Normal & Archive Controls
  - BEFORE: Pinned R1-T v5.0 evaluator (eab549f7, blob d65ae30e) — READ-ONLY
  - AFTER:  R1-U Contract v5.1 evaluator (engineering/qa/ic01_r1u/offline_v327_verify_kit/verify_v327_offline.py)
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Tuple

HERE = Path(__file__).resolve().parent
R1U_KIT = HERE / "offline_v327_verify_kit"
R1T_KIT = HERE.parent / "ic01_r1t/offline_v327_verify_kit"


def load_kit_pair(prefix: str, kit_dir: Path) -> Tuple[Any, Any]:
    saved_mod = sys.modules.pop("verify_v327_offline", None)
    sys.path.insert(0, str(kit_dir))
    try:
        t_spec = importlib.util.spec_from_file_location(f"{prefix}_test", str(kit_dir / "test_offline_kit_contract.py"))
        assert t_spec and t_spec.loader
        t_mod = importlib.util.module_from_spec(t_spec)
        t_spec.loader.exec_module(t_mod)
        v_mod = t_mod.v327
    finally:
        sys.path.remove(str(kit_dir))
        sys.modules.pop("verify_v327_offline", None)
        if saved_mod is not None:
            sys.modules["verify_v327_offline"] = saved_mod
    return v_mod, t_mod


def git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(f"blob {len(b)}\0".encode("ascii") + b).hexdigest()


def run_comparison() -> Dict[str, Any]:
    v51_path = R1U_KIT / "verify_v327_offline.py"
    v51, t51 = load_kit_pair("r1u_v51", R1U_KIT)
    c_bytes = (R1U_KIT / "FROZEN_7CLI_CONTRACT.json").read_bytes()
    frozen = json.loads(c_bytes.decode("utf-8"))
    c_sha = hashlib.sha256(c_bytes).hexdigest()
    c_blob = git_blob_sha1(c_bytes)

    v50 = None
    t50 = None
    v50_meta = None
    if (R1T_KIT / "verify_v327_offline.py").is_file():
        bp = R1T_KIT / "verify_v327_offline.py"
        bb = bp.read_bytes()
        v50, t50 = load_kit_pair("r1t_v50", R1T_KIT)
        v50_meta = {
            "path": "engineering/qa/ic01_r1t/offline_v327_verify_kit/verify_v327_offline.py",
            "git_blob_sha1": git_blob_sha1(bb),
            "sha256": hashlib.sha256(bb).hexdigest(),
        }

    ab = v51_path.read_bytes()
    cases: Dict[str, Any] = {}

    with tempfile.TemporaryDirectory(prefix="r1u_u0_ba_") as td:
        tdp = Path(td)

        # NORMAL CONTROL
        auth_ok, _, inj_ok, obs_ok = t51._make_signed_semantic_bundle(tdp, subdir="ctrl")
        a_ctrl = v51.evaluate_7cli_negative_binding(
            frozen, copy.deepcopy(obs_ok), contract_sha256=c_sha, contract_git_blob=c_blob,
            expected_fault_injection=copy.deepcopy(inj_ok), trusted_authority=auth_ok,
        )
        cases["NORMAL_CONTROL"] = {
            "defect_id": "NORMAL",
            "mutation": "Authority-owned unique store + semantically valid halo_trust_core files on disk + mandatory verify_on_disk=True",
            "expected_secure_status": "PASS",
            "after_r1u_v51": {
                "status": a_ctrl["status"],
                "pass": a_ctrl["pass"],
                "fresh_execution_attested": a_ctrl["fresh_execution_attested"],
                "semantic_verified": a_ctrl["on_disk_semantics"]["semantic_verified"],
                "authority_replay_seq": a_ctrl["authority_replay_seq"],
            },
            "after_verified": (
                a_ctrl["status"] == "PASS"
                and a_ctrl["pass"] is True
                and a_ctrl["fresh_execution_attested"] is True
                and a_ctrl["on_disk_semantics"]["semantic_verified"] is True
            ),
        }

        # CE-U1: Store A 1st PASS -> Store A replay FAIL -> Switch to Store B (and cross-authority)
        b_u1 = None
        if v50 and t50:
            led0, cp0, bar0, lsha0, csha0, bsha0, cid0 = t50._build_real_semantic_files_on_disk(tdp / "b_u1")
            _, tv0, inj0, obs0 = t50._make_signed_bundle(cp=str(cp0), led=str(led0), cp_sha=csha0, led_sha=lsha0, bar_sha=bsha0, commit_id=cid0)
            sa, sb = tdp / "b_store_A.json", tdp / "b_store_B.json"
            ba1 = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs0), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj0), trusted_verifier=tv0, replay_guard_store_path=sa, verify_on_disk=True)
            ba2 = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs0), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj0), trusted_verifier=tv0, replay_guard_store_path=sa, verify_on_disk=True)
            bb1 = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs0), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj0), trusted_verifier=tv0, replay_guard_store_path=sb, verify_on_disk=True)
            b_u1 = {"store_A_first": ba1["status"], "store_A_replay": ba2["status"], "store_B_switch": bb1["status"]}

        auth_u1_a, _, inj_u1, obs_u1 = t51._make_signed_semantic_bundle(tdp, subdir="a_u1")
        auth_u1_b = v51.TrustedHarnessAuthority.initialize_isolated(tdp / "auth_u1_b")
        au1_1 = v51.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs_u1), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj_u1), trusted_authority=auth_u1_a)
        au1_2 = v51.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs_u1), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj_u1), trusted_authority=auth_u1_a)
        au1_switch = v51.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs_u1), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj_u1), trusted_authority=auth_u1_a, replay_guard_store_path=tdp / "forged_store_B.json")
        au1_cross = v51.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs_u1), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj_u1), trusted_authority=auth_u1_b)
        cases["CE-U1"] = {
            "defect_id": "R1T-GPT-QA-01",
            "mutation": "Same signed semantic bundle: Store A 1st PASS, Store A replay FAIL, then switch replay store to Store B (and cross-authority B)",
            "expected_secure_status": "1st PASS, replay FAIL, Store B override FAIL, cross-authority FAIL",
            "before_r1t_v50": b_u1,
            "before_bug_reproduced": (b_u1["store_A_first"] == "PASS" and b_u1["store_A_replay"] == "FAIL" and b_u1["store_B_switch"] == "PASS") if b_u1 else None,
            "after_r1u_v51": {
                "first_status": au1_1["status"],
                "replay_status": au1_2["status"],
                "store_B_override_status": au1_switch["status"],
                "store_B_override_violations": au1_switch["violations"],
                "cross_authority_status": au1_cross["status"],
                "cross_authority_violations": au1_cross["violations"][:4],
            },
            "after_verified": (au1_1["status"] == "PASS" and au1_2["status"] == "FAIL" and au1_switch["status"] == "FAIL" and au1_cross["status"] == "FAIL"),
        }

        # CE-U2: Delete replay store and replay under default args
        b_u2 = None
        if v50 and t50:
            sa.unlink()
            ba_del = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs0), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj0), trusted_verifier=tv0, replay_guard_store_path=sa, verify_on_disk=True)
            b_u2 = {"after_store_deleted_status": ba_del["status"], "fresh_execution_attested": ba_del["fresh_execution_attested"]}

        auth_u2, _, inj_u2, obs_u2 = t51._make_signed_semantic_bundle(tdp, subdir="a_u2")
        au2_1 = v51.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs_u2), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj_u2), trusted_authority=auth_u2)
        auth_u2.store_path.unlink()
        au2_del = v51.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs_u2), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj_u2), trusted_authority=auth_u2)
        cases["CE-U2"] = {
            "defect_id": "R1T-GPT-QA-01",
            "mutation": "Delete replay guard store after 1st PASS and replay identical signed bundle under default arguments",
            "expected_secure_status": "FAIL (REPLAY_GUARD_STORE_MISSING_OR_DELETED_FAIL_CLOSED)",
            "before_r1t_v50": b_u2,
            "before_bug_reproduced": (b_u2["after_store_deleted_status"] == "PASS") if b_u2 else None,
            "after_r1u_v51": {
                "first_status": au2_1["status"],
                "after_store_deleted_status": au2_del["status"],
                "after_store_deleted_violations": au2_del["violations"],
                "fresh_execution_attested": au2_del["fresh_execution_attested"],
            },
            "after_verified": (au2_1["status"] == "PASS" and au2_del["status"] == "FAIL" and au2_del["fresh_execution_attested"] is False),
        }

        # CE-U3: verify_on_disk=False with nonexistent synthetic disk files
        b_u3 = None
        if v50 and t50:
            _, tv3, inj3, obs3 = t50._make_signed_bundle()
            b3_f = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs3), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj3), trusted_verifier=tv3, replay_guard_store_path=tdp / "b_u3_f.json")
            b3_t = v50.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs3), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj3), trusted_verifier=tv3, replay_guard_store_path=tdp / "b_u3_t.json", verify_on_disk=True)
            b_u3 = {
                "default_verify_on_disk_false": {"status": b3_f["status"], "fresh_execution_attested": b3_f["fresh_execution_attested"], "semantic_verified": b3_f["on_disk_semantics"]["semantic_verified"]},
                "explicit_verify_on_disk_true": {"status": b3_t["status"]},
            }

        auth_u3, _, inj_u3, obs_u3 = t51._make_synthetic_nonexistent_bundle(tdp)
        au3_f = v51.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs_u3), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj_u3), trusted_authority=auth_u3, verify_on_disk=False)
        au3_def = v51.evaluate_7cli_negative_binding(frozen, copy.deepcopy(obs_u3), contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=copy.deepcopy(inj_u3), trusted_authority=auth_u3)
        cases["CE-U3"] = {
            "defect_id": "R1T-GPT-QA-02",
            "mutation": "Synthetic signed evidence without real on-disk ledger/checkpoint submitted with verify_on_disk=False and with default arguments",
            "expected_secure_status": "FAIL in BOTH verify_on_disk=False and default args (fresh_execution_attested=False, semantic_verified=False)",
            "before_r1t_v50": b_u3,
            "before_bug_reproduced": (
                b_u3["default_verify_on_disk_false"]["status"] == "PASS"
                and b_u3["default_verify_on_disk_false"]["fresh_execution_attested"] is True
                and b_u3["default_verify_on_disk_false"]["semantic_verified"] is False
                and b_u3["explicit_verify_on_disk_true"]["status"] == "FAIL"
            ) if b_u3 else None,
            "after_r1u_v51": {
                "explicit_verify_on_disk_false": {"status": au3_f["status"], "fresh_execution_attested": au3_f["fresh_execution_attested"], "semantic_verified": au3_f["on_disk_semantics"]["semantic_verified"], "violations": au3_f["violations"]},
                "default_args_verify_on_disk_true": {"status": au3_def["status"], "fresh_execution_attested": au3_def["fresh_execution_attested"], "semantic_verified": au3_def["on_disk_semantics"]["semantic_verified"], "violations": au3_def["violations"][:4]},
            },
            "after_verified": (au3_f["status"] == "FAIL" and au3_def["status"] == "FAIL" and not au3_f["fresh_execution_attested"] and not au3_def["fresh_execution_attested"]),
        }

        # ARCHIVE READ-ONLY CONTROL
        auth_arc, tv_arc, inj_arc, obs_arc = t51._make_signed_semantic_bundle(tdp, subdir="arc")
        a_arc = v51.evaluate_7cli_negative_binding(
            frozen, copy.deepcopy(obs_arc), contract_sha256=c_sha, contract_git_blob=c_blob,
            expected_fault_injection=copy.deepcopy(inj_arc), trusted_verifier=tv_arc,
            evaluation_mode=v51.MODE_HISTORICAL_ARCHIVE_READONLY, verify_on_disk=False,
        )
        cases["ARCHIVE_READONLY_CONTROL"] = {
            "defect_id": "ARCHIVE_SEPARATION",
            "mutation": "Lawful offline review in HISTORICAL_ARCHIVE_READONLY mode",
            "expected_secure_status": "ARCHIVE_READONLY_VERIFIED with pass=False, fresh_execution_attested=False, replay_guard_consumed=False",
            "after_r1u_v51": {
                "status": a_arc["status"],
                "pass": a_arc["pass"],
                "archive_integrity_valid": a_arc["archive_integrity_valid"],
                "fresh_execution_attested": a_arc["fresh_execution_attested"],
                "replay_guard_consumed": a_arc["replay_guard_consumed"],
            },
            "after_verified": (a_arc["status"] == "ARCHIVE_READONLY_VERIFIED" and a_arc["pass"] is False and a_arc["fresh_execution_attested"] is False and a_arc["replay_guard_consumed"] is False),
        }

    return {
        "comparison": "IC01_R1_U_01_U0_BEFORE_VS_AFTER_CE_U1_U3",
        "before_r1t_v50_evaluator": v50_meta,
        "after_r1u_v51_evaluator": {
            "path": "engineering/qa/ic01_r1u/offline_v327_verify_kit/verify_v327_offline.py",
            "contract_version": v51.CONTRACT_VERSION,
            "git_blob_sha1": git_blob_sha1(ab),
            "sha256": hashlib.sha256(ab).hexdigest(),
        },
        "authoritative_frozen_7cli_contract": {"sha256": c_sha, "git_blob_sha1": c_blob},
        "all_3_before_reproduced": (
            all(cases[f"CE-U{i}"]["before_bug_reproduced"] for i in range(1, 4))
            if v50 is not None else None
        ),
        "all_5_after_verified": all(v["after_verified"] for v in cases.values()),
        "cases": cases,
    }


if __name__ == "__main__":
    print(json.dumps(run_comparison(), indent=2, ensure_ascii=False))
