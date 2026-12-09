#!/usr/bin/env python3
"""
IC01-R1-Q-01 / QQ2: Live Reproduction of R1P-GPT-QA-01 and R1P-GPT-QA-02
against the PINNED R1-P evaluator (`0a916174`: engineering/qa/ic01_r1p/offline_v327_verify_kit/verify_v327_offline.py).
READ-ONLY on R1-P! Only imports and executes pure evaluator + inspects raw contract hash.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

R1P_KIT = Path(r"D:\AI-AR眼镜\产品设计\AI眼镜\_qa02_worktree\engineering\qa\ic01_r1p\offline_v327_verify_kit")
OUT_JSON = Path(r"C:\Users\Admin（无密码）\AppData\Local\Temp\zyd_ic01_r1_q_verify\qq2_repro_r1p_bugs.json")

sys.path.insert(0, str(R1P_KIT))
import verify_v327_offline as r1p_v3  # noqa: E402


def git_blob_sha1(data: bytes) -> str:
    hdr = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(hdr + data).hexdigest()


def main() -> int:
    contract_path = R1P_KIT / "FROZEN_7CLI_CONTRACT.json"
    raw = contract_path.read_bytes()
    frozen = json.loads(raw.decode("utf-8"))
    v3_sha = hashlib.sha256((R1P_KIT / "verify_v327_offline.py").read_bytes()).hexdigest()
    v3_blob = git_blob_sha1((R1P_KIT / "verify_v327_offline.py").read_bytes())

    # 1) Reproduce R1P-GPT-QA-01:
    #    Case 1A: 7 duplicate entries of "1_v3_apply" in contract + ONLY 1 observation {"1_v3_apply": ...}
    dup_contract = copy.deepcopy(frozen)
    first_spec = copy.deepcopy(frozen["clis"][0])
    dup_contract["clis"] = [copy.deepcopy(first_spec) for _ in range(7)]
    single_obs = {
        "1_v3_apply": {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "zero_output_files": True,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
    }
    repro_qa01_dup7_1obs = r1p_v3.evaluate_7cli_negative_binding(dup_contract, single_obs)

    #    Case 1B: Tampered contract replacing all 7 cli_ids with fake dummy IDs + matching fake obs
    fake_contract = copy.deepcopy(frozen)
    fake_obs = {}
    for idx in range(7):
        fid = f"fake_cli_{idx+1}"
        fake_contract["clis"][idx]["cli_id"] = fid
        fake_contract["clis"][idx]["script"] = "nonexistent/fake.py"
        fake_contract["clis"][idx]["expected_negative_failure_code"] = "ANY_FAKE_CODE"
        fake_obs[fid] = {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "ANY_FAKE_CODE",
            "zero_output_files": True,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
    repro_qa01_tampered_contract = r1p_v3.evaluate_7cli_negative_binding(fake_contract, fake_obs)

    # 2) Reproduce R1P-GPT-QA-02:
    #    Case 2A: All 7 CLIs have WRONG observed_fault_path (and/or omitted fault_path_trace)
    wrong_fp_obs = {
        c["cli_id"]: {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "observed_fault_path": "UNRELATED_SHORTCIRCUIT_PATH_NOT_CHECKPOINT_BARRIER",
            "zero_output_files": True,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
        for c in frozen["clis"]
    }
    repro_qa02_wrong_fault_path = r1p_v3.evaluate_7cli_negative_binding(frozen, wrong_fp_obs)

    #    Case 2B: No observed_fault_path field at all (yet R1-P output still echoes expected_fault_path!)
    missing_fp_obs = {
        c["cli_id"]: {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "zero_output_files": True,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }
        for c in frozen["clis"]
    }
    repro_qa02_missing_fault_path = r1p_v3.evaluate_7cli_negative_binding(frozen, missing_fp_obs)

    out = {
        "pinned_r1p_commit": "0a916174ff429af057d86a3bc305a58a90b847d8",
        "pinned_r1p_verifier": {
            "path": "engineering/qa/ic01_r1p/offline_v327_verify_kit/verify_v327_offline.py",
            "sha256": v3_sha,
            "git_blob_sha1": v3_blob,
        },
        "authoritative_frozen_7cli_contract": {
            "path": "engineering/qa/ic01_r1p/offline_v327_verify_kit/FROZEN_7CLI_CONTRACT.json",
            "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob_sha1": git_blob_sha1(raw),
            "cli_ids": [c["cli_id"] for c in frozen["clis"]],
        },
        "R1P_GPT_QA_01_reproductions": {
            "case_1a_7_duplicate_1_v3_apply_plus_1_obs": {
                "r1p_v3_result_status": repro_qa01_dup7_1obs["status"],
                "r1p_v3_result_pass": repro_qa01_dup7_1obs["pass"],
                "r1p_v3_cli_count_reported": repro_qa01_dup7_1obs["cli_count"],
                "r1p_v3_unique_per_cli_keys": list(repro_qa01_dup7_1obs["per_cli"].keys()),
                "bug_reproduced": (repro_qa01_dup7_1obs["status"] == "PASS" and repro_qa01_dup7_1obs["pass"] is True and len(repro_qa01_dup7_1obs["per_cli"]) == 1),
                "raw_result": repro_qa01_dup7_1obs,
            },
            "case_1b_tampered_fake_7_clis_no_external_digest_check": {
                "r1p_v3_result_status": repro_qa01_tampered_contract["status"],
                "r1p_v3_result_pass": repro_qa01_tampered_contract["pass"],
                "bug_reproduced": (repro_qa01_tampered_contract["status"] == "PASS" and repro_qa01_tampered_contract["pass"] is True),
                "raw_result": repro_qa01_tampered_contract,
            },
        },
        "R1P_GPT_QA_02_reproductions": {
            "case_2a_wrong_observed_fault_path_falsely_passes": {
                "r1p_v3_result_status": repro_qa02_wrong_fault_path["status"],
                "r1p_v3_result_pass": repro_qa02_wrong_fault_path["pass"],
                "echoed_expected_fault_path_on_1_v3_apply": repro_qa02_wrong_fault_path["per_cli"]["1_v3_apply"]["expected_fault_path"],
                "bug_reproduced": (repro_qa02_wrong_fault_path["status"] == "PASS" and repro_qa02_wrong_fault_path["pass"] is True),
                "raw_result": repro_qa02_wrong_fault_path,
            },
            "case_2b_missing_observed_fault_path_falsely_passes": {
                "r1p_v3_result_status": repro_qa02_missing_fault_path["status"],
                "r1p_v3_result_pass": repro_qa02_missing_fault_path["pass"],
                "bug_reproduced": (repro_qa02_missing_fault_path["status"] == "PASS" and repro_qa02_missing_fault_path["pass"] is True),
            },
        },
    }
    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("R1P-GPT-QA-01 Case 1A (7 dupes + 1 obs) reproduced:", out["R1P_GPT_QA_01_reproductions"]["case_1a_7_duplicate_1_v3_apply_plus_1_obs"]["bug_reproduced"])
    print("R1P-GPT-QA-01 Case 1B (tampered fake 7 CLIs) reproduced:", out["R1P_GPT_QA_01_reproductions"]["case_1b_tampered_fake_7_clis_no_external_digest_check"]["bug_reproduced"])
    print("R1P-GPT-QA-02 Case 2A (wrong observed_fault_path) reproduced:", out["R1P_GPT_QA_02_reproductions"]["case_2a_wrong_observed_fault_path_falsely_passes"]["bug_reproduced"])
    print("R1P-GPT-QA-02 Case 2B (missing observed_fault_path) reproduced:", out["R1P_GPT_QA_02_reproductions"]["case_2b_missing_observed_fault_path_falsely_passes"]["bug_reproduced"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
