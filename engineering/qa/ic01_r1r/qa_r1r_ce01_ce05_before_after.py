#!/usr/bin/env python3
"""
IC01-R1-R-01: Live Before-vs-After Verification of Central Counterexamples CE-01..CE-05
Runs the EXACT SAME 5 Central Counterexamples + Normal Control on:
  - BEFORE: Pinned R1-Q evaluator (1dd66e51, blob 873d0f5d) — READ-ONLY
  - AFTER:  R1-R Contract v4.1 evaluator (engineering/qa/ic01_r1r/offline_v327_verify_kit/verify_v327_offline.py)
If run outside the full repo (e.g. from extracted ZIP), executes AFTER verification standalone
and gracefully reports BEFORE as pinned-evidence-inherited when R1-Q sibling dir is absent.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict

HERE = Path(__file__).resolve().parent
R1R_KIT = HERE / "offline_v327_verify_kit"
R1Q_KIT = HERE.parent / "ic01_r1q/offline_v327_verify_kit"


def load_module_from(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(f"blob {len(b)}\0".encode("ascii") + b).hexdigest()


def build_cases(v_after: Any, frozen: Dict[str, Any]) -> Dict[str, Any]:
    cp = "/tmp/mock/ledger_checkpoint.jsonl"
    bar = f"{cp}.durability.committing"
    bsha = "a" * 64
    cid = "0123456789abcdef0123456789abcdef"
    frames_map = {
        "1_v3_apply": ["halo_patch_engine_v3.main", "halo_patch_engine_v3.apply_patch_v3", "halo_trust_core._verify_against_checkpoint", "halo_trust_core._load_and_verify_external_checkpoint_full"],
        "2_v2_apply": ["apply_halo_v2_patch.main", "halo_patch_engine_v3.apply_patch_v3", "halo_trust_core._verify_against_checkpoint", "halo_trust_core._load_and_verify_external_checkpoint_full"],
        "3_pe_apply": ["patch_engine.main", "halo_patch_engine_v3.apply_patch_v3", "halo_trust_core._verify_against_checkpoint", "halo_trust_core._load_and_verify_external_checkpoint_full"],
        "4_exec_place": ["halo_eda_exec.main", "halo_unified_mutations.place_footprint_authorized", "halo_trust_core._verify_against_checkpoint", "halo_trust_core._load_and_verify_external_checkpoint_full"],
        "5_exec_editsch": ["halo_eda_exec.main", "halo_unified_mutations.edit_schematic_authorized", "halo_trust_core._verify_against_checkpoint", "halo_trust_core._load_and_verify_external_checkpoint_full"],
        "6_exec_routereg": ["halo_eda_exec.main", "halo_unified_mutations.route_region_authorized", "halo_trust_core._verify_against_checkpoint", "halo_trust_core._load_and_verify_external_checkpoint_full"],
        "7_sipi_router": ["halo_v3_sipi_router.main", "halo_v3_sipi_router.run_halo_v3_sipi", "halo_trust_core._verify_against_checkpoint", "halo_trust_core._load_and_verify_external_checkpoint_full"],
    }
    clean: Dict[str, Any] = {}
    for c in frozen["clis"]:
        k = c["cli_id"]
        fr = list(frames_map[k])
        clean[k] = {
            "actual_exit_code": 3,
            "json_parsed": True,
            "actual_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
            "observed_fault_path": v_after.synthesize_observed_fault_path(c["script"], c["subcommand"], fr),
            "fault_path_trace": {
                "invoked_script_relpath": c["script"],
                "invoked_subcommand": c["subcommand"],
                "injected_checkpoint_path": cp,
                "injected_barrier_path": bar,
                "injected_barrier_sha256": bsha,
                "injected_barrier_commit_id": cid,
                "barrier_exists_before_and_after": True,
                "observed_exception_checkpoint_path": cp,
                "stdout_checkpoint_path": cp if k != "7_sipi_router" else None,
                "observed_exception_commit_id": cid,
                "observed_durability_state": "PROOF_COMMIT_DIR_FSYNC_PENDING",
                "captured_call_frames": fr,
            },
            "zero_output_files": True,
            "target_sha256_unchanged": True,
            "ledger_sha256_unchanged": True,
            "checkpoint_sha256_unchanged": True,
        }

    ce01 = copy.deepcopy(clean); del ce01["4_exec_place"]["fault_path_trace"]["invoked_subcommand"]
    ce02 = copy.deepcopy(clean); ce02["1_v3_apply"]["fault_path_trace"]["observed_exception_checkpoint_path"] = "/tmp/unrelated_dir/other_checkpoint.jsonl"
    ce03 = copy.deepcopy(clean); del ce03["2_v2_apply"]["fault_path_trace"]["observed_exception_checkpoint_path"]
    ce04 = copy.deepcopy(clean); ce04["3_pe_apply"]["fault_path_trace"]["captured_call_frames"] = list(reversed(ce04["3_pe_apply"]["fault_path_trace"]["captured_call_frames"]))
    ce05 = copy.deepcopy(clean); ce05["5_exec_editsch"]["fault_path_trace"]["captured_call_frames"] = [{"unhashable": "dict"}, ["nested_list"]]
    return {
        "NORMAL_CONTROL": ("NORMAL", "Clean valid 7-CLI observations", "PASS", clean),
        "CE-01": ("R1Q-GPT-QA-01", "Delete fault_path_trace['invoked_subcommand'] on 4_exec_place", "FAIL", ce01),
        "CE-02": ("R1Q-GPT-QA-02", "Unrelated observed_exception_checkpoint_path on 1_v3_apply", "FAIL", ce02),
        "CE-03": ("R1Q-GPT-QA-02", "Delete observed_exception_checkpoint_path on 2_v2_apply", "FAIL", ce03),
        "CE-04": ("R1Q-GPT-QA-03", "Reverse captured_call_frames on 3_pe_apply", "FAIL", ce04),
        "CE-05": ("R1Q-GPT-QA-03", "Unhashable dict/list in captured_call_frames on 5_exec_editsch", "FAIL", ce05),
    }


def eval_safe(mod: Any, frozen: Dict[str, Any], obs: Dict[str, Any], c_sha: str, c_blob: str) -> Dict[str, Any]:
    try:
        r = mod.evaluate_7cli_negative_binding(frozen, obs, contract_sha256=c_sha, contract_git_blob=c_blob)
        return {"status": r["status"], "pass": r["pass"], "violations": r["violations"], "exception": None}
    except Exception as exc:
        return {"status": "EXCEPTION", "pass": False, "violations": [], "exception": f"{type(exc).__name__}: {exc}"}


def run_comparison() -> Dict[str, Any]:
    v_after_path = R1R_KIT / "verify_v327_offline.py"
    v_after = load_module_from("v327_after_v41", v_after_path)
    c_bytes = (R1R_KIT / "FROZEN_7CLI_CONTRACT.json").read_bytes()
    frozen = json.loads(c_bytes.decode("utf-8"))
    c_sha = hashlib.sha256(c_bytes).hexdigest()
    c_blob = git_blob_sha1(c_bytes)

    v_before = None
    v_before_meta = None
    if (R1Q_KIT / "verify_v327_offline.py").is_file():
        bp = R1Q_KIT / "verify_v327_offline.py"
        bb = bp.read_bytes()
        v_before = load_module_from("v327_before_r1q", bp)
        v_before_meta = {
            "path": "engineering/qa/ic01_r1q/offline_v327_verify_kit/verify_v327_offline.py",
            "git_blob_sha1": git_blob_sha1(bb),
            "sha256": hashlib.sha256(bb).hexdigest(),
        }

    ab = v_after_path.read_bytes()
    cases = build_cases(v_after, frozen)
    results: Dict[str, Any] = {}
    for name, (defect_id, desc, exp, obs) in cases.items():
        after_res = eval_safe(v_after, frozen, obs, c_sha, c_blob)
        before_res = eval_safe(v_before, frozen, obs, c_sha, c_blob) if v_before is not None else None
        after_ok = (after_res["status"] == exp and after_res["exception"] is None)
        before_repro = None
        if before_res is not None:
            if name == "NORMAL_CONTROL":
                before_repro = (before_res["status"] == "PASS")
            elif name == "CE-05":
                before_repro = (before_res["exception"] is not None and before_res["exception"].startswith("TypeError:"))
            else:
                before_repro = (before_res["status"] == "PASS")
        results[name] = {
            "defect_id": defect_id,
            "mutation": desc,
            "expected_secure_status": exp,
            "before_r1q_v40": before_res,
            "before_bug_reproduced": before_repro,
            "after_r1r_v41": after_res,
            "after_remediation_verified": after_ok,
        }

    return {
        "comparison": "IC01_R1_R_01_CE01_CE05_BEFORE_VS_AFTER",
        "before_r1q_evaluator": v_before_meta,
        "after_r1r_evaluator": {
            "path": "engineering/qa/ic01_r1r/offline_v327_verify_kit/verify_v327_offline.py",
            "contract_version": v_after.CONTRACT_VERSION,
            "git_blob_sha1": git_blob_sha1(ab),
            "sha256": hashlib.sha256(ab).hexdigest(),
        },
        "authoritative_frozen_7cli_contract": {
            "sha256": c_sha,
            "git_blob_sha1": c_blob,
        },
        "all_5_before_reproduced": (
            all(results[f"CE-0{i}"]["before_bug_reproduced"] for i in range(1, 6))
            if v_before is not None else None
        ),
        "all_6_after_verified": all(v["after_remediation_verified"] for v in results.values()),
        "cases": results,
    }


if __name__ == "__main__":
    print(json.dumps(run_comparison(), indent=2, ensure_ascii=False))
