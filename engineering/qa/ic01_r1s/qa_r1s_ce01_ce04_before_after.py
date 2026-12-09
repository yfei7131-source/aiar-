#!/usr/bin/env python3
"""
IC01-R1-S-01: Live Before-vs-After Verification of Central Counterexamples CE-01..CE-04
Runs the EXACT SAME 4 Central Counterexamples + Normal Control on:
  - BEFORE: Pinned R1-R v4.1 evaluator (7115e0c3, blob 160c1fdd) — READ-ONLY
  - AFTER:  R1-S Contract v4.2 evaluator (engineering/qa/ic01_r1s/offline_v327_verify_kit/verify_v327_offline.py)
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any, Dict

HERE = Path(__file__).resolve().parent
R1S_KIT = HERE / "offline_v327_verify_kit"
R1R_KIT = HERE.parent / "ic01_r1r/offline_v327_verify_kit"


def load_module_from(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(f"blob {len(b)}\0".encode("ascii") + b).hexdigest()


def build_cases(v_after: Any, frozen: Dict[str, Any]) -> Dict[str, Any]:
    run_tx = "r1s_v42_ba_tx_0001"
    cp = "/tmp/mock/ledger_checkpoint.jsonl"
    led = "/tmp/mock/replay_ledger.json"
    bar = f"{cp}.durability.committing"
    cp_sha = "b" * 64
    led_sha = "c" * 64
    bsha = "a" * 64
    cid = "0123456789abcdef0123456789abcdef"
    pcb_sha = "d" * 64
    sch_sha = "e" * 64
    ind_inj = {
        "injection_source": "independent_harness_barrier_injection",
        "run_tx_id": run_tx,
        "checkpoint_path": cp,
        "checkpoint_sha256": cp_sha,
        "ledger_path": led,
        "ledger_sha256": led_sha,
        "barrier_path": bar,
        "barrier_sha256": bsha,
        "barrier_commit_id": cid,
        "target_sha256_by_cli": {
            k: (sch_sha if k == "5_exec_editsch" else pcb_sha)
            for k in v_after.AUTHORITATIVE_7CLI_SPECS
        },
    }
    clean: Dict[str, Any] = {}
    for c in frozen["clis"]:
        k = c["cli_id"]
        fr = list(v_after.ALLOWED_PROBE_BOOTSTRAP_PREFIXES[0]) + list(v_after.AUTHORITATIVE_7CLI_SPECS[k]["exact_legal_call_chain"])
        tgt_sha = sch_sha if k == "5_exec_editsch" else pcb_sha
        clean[k] = {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "observed_fault_path": v_after.synthesize_observed_fault_path(c["script"], c["subcommand"], fr),
            "fault_path_trace": {
                "run_tx_id": run_tx,
                "invoked_script_relpath": c["script"],
                "invoked_subcommand": c["subcommand"],
                "injected_checkpoint_path": cp,
                "injected_barrier_path": bar,
                "injected_barrier_sha256": bsha,
                "injected_barrier_commit_id": cid,
                "barrier_exists_before_and_after": True,
                "observed_exception_checkpoint_path": cp,
                "stdout_checkpoint_path": cp if k != "7_sipi_router" else None,
                "stdout_audit_checkpoint_sha256": cp_sha if k != "7_sipi_router" else None,
                "observed_exception_commit_id": cid,
                "observed_durability_state": "PROOF_COMMIT_DIR_FSYNC_PENDING",
                "captured_call_frames": fr,
            },
            "zero_output_files": True,
            "target_sha256_after": tgt_sha,
            "ledger_sha256_after": led_sha,
            "checkpoint_sha256_after": cp_sha,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }

    # CE-01: Duplicated legal call frames
    ce01 = copy.deepcopy(clean)
    fr1 = list(v_after.AUTHORITATIVE_7CLI_SPECS["1_v3_apply"]["exact_legal_call_chain"])
    fr1.insert(2, "halo_patch_engine_v3.apply_patch_v3")
    ce01["1_v3_apply"]["fault_path_trace"]["captured_call_frames"] = fr1

    # CE-02: Inserted unrelated frame
    ce02 = copy.deepcopy(clean)
    fr4 = list(v_after.AUTHORITATIVE_7CLI_SPECS["4_exec_place"]["exact_legal_call_chain"])
    fr4.insert(2, "unrelated_attacker_module.spoofed_wrapper")
    ce02["4_exec_place"]["fault_path_trace"]["captured_call_frames"] = fr4

    # CE-03: Missing independent expected_fault_injection
    ce03 = copy.deepcopy(clean)

    # CE-04: Missing context + all 7 CLIs checkpoint/barrier coherently replaced with /tmp/forged
    ce04 = copy.deepcopy(clean)
    fcp = "/tmp/forged/ledger_checkpoint.jsonl"
    fbar = f"{fcp}.durability.committing"
    for k in ce04:
        tr = ce04[k]["fault_path_trace"]
        tr["injected_checkpoint_path"] = fcp
        tr["injected_barrier_path"] = fbar
        tr["observed_exception_checkpoint_path"] = fcp
        if tr.get("stdout_checkpoint_path") is not None:
            tr["stdout_checkpoint_path"] = fcp

    return {
        "NORMAL_CONTROL": ("NORMAL", "Valid 7-CLI observations with independent fault-injection context", "PASS", clean, ind_inj),
        "CE-01": ("R1R-GPT-QA-01", "Duplicate legal call frame in 1_v3_apply captured_call_frames", "FAIL", ce01, ind_inj),
        "CE-02": ("R1R-GPT-QA-01", "Insert unrelated call frame in 4_exec_place captured_call_frames", "FAIL", ce02, ind_inj),
        "CE-03": ("R1R-GPT-QA-02", "Omit expected_fault_injection (None)", "FAIL", ce03, None),
        "CE-04": ("R1R-GPT-QA-02", "Omit expected_fault_injection AND replace all 7 CLIs checkpoint/barrier with /tmp/forged", "FAIL", ce04, None),
    }


def eval_safe(mod: Any, frozen: Dict[str, Any], obs: Dict[str, Any], c_sha: str, c_blob: str, inj: Any) -> Dict[str, Any]:
    try:
        r = mod.evaluate_7cli_negative_binding(
            frozen, obs, contract_sha256=c_sha, contract_git_blob=c_blob, expected_fault_injection=inj
        )
        return {"status": r["status"], "pass": r["pass"], "violations": r["violations"], "exception": None}
    except Exception as exc:
        return {"status": "EXCEPTION", "pass": False, "violations": [], "exception": f"{type(exc).__name__}: {exc}"}


def run_comparison() -> Dict[str, Any]:
    v_after_path = R1S_KIT / "verify_v327_offline.py"
    v_after = load_module_from("v327_after_v42", v_after_path)
    c_bytes = (R1S_KIT / "FROZEN_7CLI_CONTRACT.json").read_bytes()
    frozen = json.loads(c_bytes.decode("utf-8"))
    c_sha = hashlib.sha256(c_bytes).hexdigest()
    c_blob = git_blob_sha1(c_bytes)

    v_before = None
    v_before_meta = None
    if (R1R_KIT / "verify_v327_offline.py").is_file():
        bp = R1R_KIT / "verify_v327_offline.py"
        bb = bp.read_bytes()
        v_before = load_module_from("v327_before_v41", bp)
        v_before_meta = {
            "path": "engineering/qa/ic01_r1r/offline_v327_verify_kit/verify_v327_offline.py",
            "git_blob_sha1": git_blob_sha1(bb),
            "sha256": hashlib.sha256(bb).hexdigest(),
        }

    ab = v_after_path.read_bytes()
    cases = build_cases(v_after, frozen)
    results: Dict[str, Any] = {}
    for name, (defect_id, desc, exp, obs, inj) in cases.items():
        after_res = eval_safe(v_after, frozen, obs, c_sha, c_blob, inj)
        before_res = eval_safe(v_before, frozen, obs, c_sha, c_blob, inj) if v_before is not None else None
        after_ok = (after_res["status"] == exp and after_res["exception"] is None)
        before_repro = None
        if before_res is not None:
            before_repro = (before_res["status"] == "PASS")
        results[name] = {
            "defect_id": defect_id,
            "mutation": desc,
            "expected_secure_status": exp,
            "before_r1r_v41": before_res,
            "before_bug_reproduced": before_repro,
            "after_r1s_v42": after_res,
            "after_remediation_verified": after_ok,
        }

    return {
        "comparison": "IC01_R1_S_01_CE01_CE04_BEFORE_VS_AFTER",
        "before_r1r_evaluator": v_before_meta,
        "after_r1s_evaluator": {
            "path": "engineering/qa/ic01_r1s/offline_v327_verify_kit/verify_v327_offline.py",
            "contract_version": v_after.CONTRACT_VERSION,
            "git_blob_sha1": git_blob_sha1(ab),
            "sha256": hashlib.sha256(ab).hexdigest(),
        },
        "authoritative_frozen_7cli_contract": {"sha256": c_sha, "git_blob_sha1": c_blob},
        "all_4_before_reproduced": (
            all(results[f"CE-0{i}"]["before_bug_reproduced"] for i in range(1, 5))
            if v_before is not None else None
        ),
        "all_5_after_verified": all(v["after_remediation_verified"] for v in results.values()),
        "cases": results,
    }


if __name__ == "__main__":
    print(json.dumps(run_comparison(), indent=2, ensure_ascii=False))
