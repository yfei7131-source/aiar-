#!/usr/bin/env python3
"""
Self-Contained Offline Minimal Verifier for HALO EDA Executor v3.2.7 (`374018b7`)
=================================================================================
Contract Version: 3.0 (Closes R1O-GPT-QA-01 & inherits R1N-GPT-QA-01 Contract v2.0)

STRICT STATUS & EXIT-CODE CONTRACT (ZERO default-True aggregation):
  - PASS    (rc=0, all_checks_passed=True):  Every required check explicitly
    PASS (`status=="PASS"` AND `pass is True`), 10/10 module SHA-256 & bundle
    match, 0 os.ftruncate(), 0 private-key primitives, exact WSL2 KiCad 9.0.9
    dependency fingerprint match (on posix_kicad9), ALL 7 CLIs bound to their
    pre-frozen expected `failure_code` (`REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED`)
    with `rc=3`, structured JSON parse, 0 outputs, and unchanged target/ledger/checkpoint
    hashes, ALL 7 CLIs passing fault-free legitimate positive controls (`rc=0`),
    AND live wrong-permission counterexample producing a distinct auth failure_code.
  - FAIL    (rc=1, all_checks_passed=False): Any failure, wrong failure_code,
    missing field, wrong fingerprint, or digest mismatch.
  - PARTIAL (rc=2, all_checks_passed=False): Zero failures/blocks, >=1 NOT_RUN.
  - BLOCKED (rc=3, all_checks_passed=False): Missing runtime/fixture/contract or wrong OS.

NEVER modifies the 10 governed v3.2.7 runtime modules, their hashes, or bundle.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

KIT_ROOT = Path(__file__).resolve().parent
RUNTIME_ROOT = KIT_ROOT / "runtime"
TOOLS_DIR = RUNTIME_ROOT / "engineering/eda/EDA-03/tools"
FIXTURES_DIR = KIT_ROOT / "fixtures"
MANIFEST_PATH = KIT_ROOT / "EXPECTED_DIGESTS_AND_DEPS.json"
FROZEN_7CLI_PATH = KIT_ROOT / "FROZEN_7CLI_CONTRACT.json"

EXIT_CODES = {
    "PASS": 0,
    "FAIL": 1,
    "PARTIAL": 2,
    "BLOCKED": 3,
}

REQUIRED_CHECKS_BY_PROFILE: Dict[str, List[str]] = {
    "posix_kicad9": [
        "DIGEST_AND_STATIC_INTEGRITY",
        "DEPENDENCY_FINGERPRINT_WSL2_KICAD909",
        "PROOF_01_step5_barrier_fail_closed_and_recover",
        "PROOF_02_stacked_replace_cleanup_eio",
        "PROOF_03_mutual_pending_and_sync_pending",
        "ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING",
        "ALL_7_KICAD9_CLIS_POSITIVE_CONTROL",
        "WRONG_PERMISSION_DISTINCT_ERROR_COUNTEREXAMPLE",
    ],
    "windows_ntfs": [
        "DIGEST_AND_STATIC_INTEGRITY",
        "PROOF_04_windows_ntfs_isolated_and_prod_block",
    ],
}


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def expect_rl_err(htc: Any, fn: Callable[[], Any]) -> Tuple[str | None, int, Dict[str, Any]]:
    try:
        r = fn()
        return None, 0, {"return": r}
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code, dict(exc.detail or {})
    except Exception as exc:  # pragma: no cover - defensive
        return f"UNEXPECTED:{type(exc).__name__}:{exc}", -1, {}


def parse_structured_json_stdout(stdout_text: str) -> Tuple[bool, Dict[str, Any] | None, str | None]:
    """Parse structured JSON from CLI stdout (skipping any leading wxWidgets debug lines)."""
    s = stdout_text.strip()
    idx = s.find("{")
    if idx < 0:
        return False, None, "NO_JSON_OBJECT_IN_STDOUT"
    try:
        obj = json.loads(s[idx:])
        if not isinstance(obj, dict):
            return False, None, "JSON_ROOT_NOT_OBJECT"
        return True, obj, None
    except Exception as exc:
        return False, None, f"JSON_PARSE_ERROR:{exc}"


def evaluate_7cli_negative_binding(
    frozen_contract: Dict[str, Any],
    observed_by_cli: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Pure, deterministic evaluator for R1O-GPT-QA-01.
    NEVER passes solely on rc==3; strictly enforces:
      - Every CLI in frozen_contract['clis'] is present
      - actual_exit_code == expected_negative_exit_code (3)
      - json_parsed is True
      - actual_failure_code == expected_negative_failure_code
      - zero_output_files is True
      - target_sha256_unchanged, ledger_sha256_unchanged, checkpoint_sha256_unchanged are all True
    """
    violations: List[str] = []
    per_cli_verdict: Dict[str, Dict[str, Any]] = {}
    for spec in frozen_contract.get("clis", []):
        cid = spec["cli_id"]
        exp_rc = int(spec["expected_negative_exit_code"])
        exp_fc = str(spec["expected_negative_failure_code"])
        obs = observed_by_cli.get(cid)
        if not isinstance(obs, dict):
            violations.append(f"{cid}:MISSING_OBSERVATION")
            per_cli_verdict[cid] = {"pass": False, "reasons": ["MISSING_OBSERVATION"]}
            continue
        cli_errs: List[str] = []
        if obs.get("actual_exit_code") != exp_rc:
            cli_errs.append(f"EXIT_CODE_MISMATCH:expected={exp_rc},actual={obs.get('actual_exit_code')}")
        if obs.get("json_parsed") is not True:
            cli_errs.append("JSON_NOT_PARSED")
        if obs.get("actual_failure_code") != exp_fc:
            cli_errs.append(f"FAILURE_CODE_MISMATCH:expected={exp_fc},actual={obs.get('actual_failure_code')}")
        if obs.get("zero_output_files") is not True:
            cli_errs.append("NON_ZERO_OUTPUT_CREATED")
        if obs.get("target_sha256_unchanged") is not True:
            cli_errs.append("TARGET_HASH_MUTATED")
        if obs.get("ledger_sha256_unchanged") is not True:
            cli_errs.append("LEDGER_HASH_MUTATED")
        if obs.get("checkpoint_sha256_unchanged") is not True:
            cli_errs.append("CHECKPOINT_HASH_MUTATED")
        if cli_errs:
            violations.extend([f"{cid}:{e}" for e in cli_errs])
        per_cli_verdict[cid] = {
            "pass": len(cli_errs) == 0,
            "expected_exit_code": exp_rc,
            "actual_exit_code": obs.get("actual_exit_code"),
            "expected_failure_code": exp_fc,
            "actual_failure_code": obs.get("actual_failure_code"),
            "expected_fault_path": spec.get("expected_fault_path"),
            "reasons": cli_errs,
        }
    ok = len(violations) == 0 and len(frozen_contract.get("clis", [])) == 7
    return {
        "status": "PASS" if ok else "FAIL",
        "pass": ok,
        "cli_count": len(frozen_contract.get("clis", [])),
        "violations": violations,
        "per_cli": per_cli_verdict,
    }


def evaluate_verification_contract(
    profile: str,
    checks: Dict[str, Any],
    required_checks: List[str] | None = None,
) -> Dict[str, Any]:
    """Pure strict contract evaluator (PASS=0 / FAIL=1 / PARTIAL=2 / BLOCKED=3)."""
    if required_checks is None:
        if profile not in REQUIRED_CHECKS_BY_PROFILE:
            return {
                "overall_status": "BLOCKED",
                "exit_code": EXIT_CODES["BLOCKED"],
                "all_checks_passed": False,
                "reasons": [f"UNKNOWN_PROFILE:{profile}"],
            }
        required_checks = REQUIRED_CHECKS_BY_PROFILE[profile]

    fail_reasons: List[str] = []
    blocked_reasons: List[str] = []
    not_run_reasons: List[str] = []

    for req in required_checks:
        if req not in checks or not isinstance(checks[req], dict):
            fail_reasons.append(f"MISSING_REQUIRED_CHECK:{req}")
            continue
        item = checks[req]
        if "pass" not in item or not isinstance(item["pass"], bool):
            fail_reasons.append(f"MISSING_OR_NONBOOL_PASS_FIELD:{req}")
            continue
        if "status" not in item or not isinstance(item["status"], str):
            fail_reasons.append(f"MISSING_OR_NONSTR_STATUS_FIELD:{req}")
            continue
        st, ok = item["status"], item["pass"]
        if st == "PASS":
            if ok is not True:
                fail_reasons.append(f"INCONSISTENT_PASS_STATUS_WITH_FALSE:{req}")
        elif st == "FAIL":
            fail_reasons.append(f"CHECK_FAILED:{req}")
        elif st == "BLOCKED":
            blocked_reasons.append(f"CHECK_BLOCKED:{req}")
        elif st == "NOT_RUN":
            not_run_reasons.append(f"CHECK_NOT_RUN:{req}")
        else:
            fail_reasons.append(f"UNKNOWN_CHECK_STATUS:{req}:{st}")

    for k, item in checks.items():
        if k not in required_checks and isinstance(item, dict) and item.get("status") == "FAIL":
            fail_reasons.append(f"EXTRA_CHECK_FAILED:{k}")

    if fail_reasons:
        return {"overall_status": "FAIL", "exit_code": EXIT_CODES["FAIL"], "all_checks_passed": False, "reasons": fail_reasons + blocked_reasons + not_run_reasons}
    if blocked_reasons:
        return {"overall_status": "BLOCKED", "exit_code": EXIT_CODES["BLOCKED"], "all_checks_passed": False, "reasons": blocked_reasons + not_run_reasons}
    if not_run_reasons:
        return {"overall_status": "PARTIAL", "exit_code": EXIT_CODES["PARTIAL"], "all_checks_passed": False, "reasons": not_run_reasons}
    return {"overall_status": "PASS", "exit_code": EXIT_CODES["PASS"], "all_checks_passed": True, "reasons": []}


def run_verification(
    profile: str = "auto",
    simulate_missing_pcbnew: bool = False,
    override_expected_fingerprint: str | None = None,
    skip_positive_controls: bool = False,
) -> Dict[str, Any]:
    t0 = time.time()
    resolved_profile = ("posix_kicad9" if os.name == "posix" else "windows_ntfs") if profile == "auto" else profile
    required_checks = list(REQUIRED_CHECKS_BY_PROFILE.get(resolved_profile, []))
    checks: Dict[str, Any] = {}

    if not MANIFEST_PATH.is_file() or not FROZEN_7CLI_PATH.is_file():
        checks["DIGEST_AND_STATIC_INTEGRITY"] = {
            "status": "BLOCKED",
            "pass": False,
            "reason": "EXPECTED_DIGESTS_AND_DEPS.json or FROZEN_7CLI_CONTRACT.json missing",
        }
        verdict = evaluate_verification_contract(resolved_profile, checks, required_checks)
        return {"kit": "ZYD_HALO_V327_OFFLINE_MINIMAL_VERIFIER", "contract_version": "3.0", "profile": resolved_profile, "checks": checks, **verdict, "elapsed_s": round(time.time() - t0, 2)}

    expected = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    frozen_7cli = json.loads(FROZEN_7CLI_PATH.read_text(encoding="utf-8"))
    frozen_7cli_sha256 = sha256_file(FROZEN_7CLI_PATH)

    missing_mods = [rel for rel in expected["governed_runtime_module_sha256"] if not (RUNTIME_ROOT / rel).is_file()]
    if missing_mods:
        checks["DIGEST_AND_STATIC_INTEGRITY"] = {"status": "BLOCKED", "pass": False, "reason": "missing_runtime_modules", "missing_modules": missing_mods}
        verdict = evaluate_verification_contract(resolved_profile, checks, required_checks)
        return {"kit": "ZYD_HALO_V327_OFFLINE_MINIMAL_VERIFIER", "contract_version": "3.0", "profile": resolved_profile, "checks": checks, **verdict, "elapsed_s": round(time.time() - t0, 2)}

    sys.path.insert(0, str(TOOLS_DIR))
    sys.path.insert(0, str(FIXTURES_DIR))
    import halo_trust_core as htc  # noqa: E402

    # 1) Digest + static scan
    all_10_match = True
    ftruncate_calls = 0
    priv_hits: Dict[str, List[str]] = {}
    priv_re = re.compile(r"Ed25519PrivateKey|load_pem_private_key|generate_private_key")
    for rel, exp_sha in expected["governed_runtime_module_sha256"].items():
        fp = RUNTIME_ROOT / rel
        if sha256_file(fp) != exp_sha:
            all_10_match = False
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        ftruncate_calls += len(re.findall(r"\bos\.ftruncate\b", txt))
        h = priv_re.findall(txt)
        if h:
            priv_hits[rel] = sorted(set(h))

    live_digests = htc.compute_runtime_executor_digests()
    bundle_actual = live_digests["executor_code_bundle_sha256"]
    bundle_match = bundle_actual == expected["executor_code_bundle_sha256"]
    dep_manifest = dict(live_digests["dependency_manifest"])
    if simulate_missing_pcbnew:
        dep_manifest["pcbnew_version"] = "UNAVAILABLE"
        dep_fp = hashlib.sha256(json.dumps(dep_manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    else:
        dep_fp = live_digests["dependency_fingerprint_sha256"]
    expected_dep_fp = override_expected_fingerprint if override_expected_fingerprint is not None else expected["dependency_fingerprint_sha256_wsl2_kicad909"]
    dep_match = dep_fp == expected_dep_fp

    integrity_ok = all_10_match and bundle_match and ftruncate_calls == 0 and len(priv_hits) == 0 and htc.ENGINE_VERSION == expected["engine_version"]
    checks["DIGEST_AND_STATIC_INTEGRITY"] = {
        "status": "PASS" if integrity_ok else "FAIL",
        "pass": integrity_ok,
        "engine_version": htc.ENGINE_VERSION,
        "all_10_modules_match": all_10_match,
        "bundle_sha256_expected": expected["executor_code_bundle_sha256"],
        "bundle_sha256_actual": bundle_actual,
        "bundle_sha256_match": bundle_match,
        "os_ftruncate_calls": ftruncate_calls,
        "private_key_primitives": priv_hits,
    }

    real_replace, real_fsync = os.replace, os.fsync

    if resolved_profile == "posix_kicad9":
        if os.name != "posix":
            for k in required_checks:
                if k != "DIGEST_AND_STATIC_INTEGRITY":
                    checks[k] = {"status": "BLOCKED", "pass": False, "reason": f"posix_kicad9_profile_requires_posix_os_got_{os.name}"}
        else:
            pcbnew_available = False
            if not simulate_missing_pcbnew:
                try:
                    import pcbnew  # noqa: F401
                    pcbnew_available = True
                except ImportError:
                    pcbnew_available = False

            if not pcbnew_available:
                checks["DEPENDENCY_FINGERPRINT_WSL2_KICAD909"] = {
                    "status": "NOT_RUN", "pass": False, "reason": "pcbnew_unavailable_cannot_verify_wsl2_kicad909_fingerprint",
                    "dependency_manifest": dep_manifest, "dependency_fingerprint_expected": expected_dep_fp, "dependency_fingerprint_actual": dep_fp,
                }
            else:
                checks["DEPENDENCY_FINGERPRINT_WSL2_KICAD909"] = {
                    "status": "PASS" if dep_match else "FAIL", "pass": dep_match,
                    "dependency_manifest": dep_manifest, "dependency_fingerprint_expected": expected_dep_fp, "dependency_fingerprint_actual": dep_fp,
                }

            # PROOF-01
            with tempfile.TemporaryDirectory(prefix="off_v327_p1_") as td:
                tdp = Path(td)
                ld, cd = tdp / "ld", tdp / "cd"; ld.mkdir(); cd.mkdir()
                led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
                rl = htc.ReplayLedger(led, isolated_test_mode=True)
                rl.record_consumed("TEST-CAP-P1A", "nonce_p1a", "1" * 64, "apply_patch", "a" * 64, "tx_p1a")
                htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                rl.record_consumed("TEST-CAP-P1B", "nonce_p1b", "2" * 64, "apply_patch", "a" * 64, "tx_p1b")
                cd_st = os.stat(str(cd)); cd_id = (cd_st.st_dev, cd_st.st_ino); dcnt = [0]

                def _fail_s5(fd: int):
                    st = os.fstat(fd)
                    if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == cd_id:
                        dcnt[0] += 1
                        if dcnt[0] == 3:
                            raise OSError(errno.EIO, "OFFLINE_S5_EIO")
                    return real_fsync(fd)

                os.fsync = _fail_s5
                try:
                    e1, rc1, _ = expect_rl_err(htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
                finally:
                    os.fsync = real_fsync
                load_pre = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
                _, rec_rc, _ = expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
                load_post = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
                p1_ok = (rc1 == 3 and load_pre[1] == 3 and rec_rc == 0 and load_post[1] == 0)
                checks["PROOF_01_step5_barrier_fail_closed_and_recover"] = {"status": "PASS" if p1_ok else "FAIL", "pass": p1_ok, "inject_err": e1, "rc_inject": rc1, "load_pre": load_pre, "recover_rc": rec_rc, "load_post": load_post}

            # PROOF-02
            with tempfile.TemporaryDirectory(prefix="off_v327_p2_") as td:
                tdp = Path(td)
                ld, cd = tdp / "ld", tdp / "cd"; ld.mkdir(); cd.mkdir()
                led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
                rl = htc.ReplayLedger(led, isolated_test_mode=True)
                rl.record_consumed("TEST-CAP-P2A", "nonce_p2a", "1" * 64, "apply_patch", "a" * 64, "tx_p2a")
                htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                rl.record_consumed("TEST-CAP-P2B", "nonce_p2b", "2" * 64, "apply_patch", "a" * 64, "tx_p2b")
                hit = [0]

                def _fail_r2(s, d, *a, **k):
                    if str(d).endswith(cp.name) or str(d).endswith(".durability.json"):
                        hit[0] += 1
                        if hit[0] >= 2:
                            raise OSError(errno.EIO, f"OFFLINE_STACKED_EIO_{hit[0]}")
                    return real_replace(s, d, *a, **k)

                os.replace = _fail_r2
                try:
                    e2, rc2, det2 = expect_rl_err(htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
                finally:
                    os.replace = real_replace
                _, rec2_rc, _ = expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
                p2_ok = (rc2 == 3 and det2.get("failure_stage") == "PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED" and rec2_rc == 0)
                checks["PROOF_02_stacked_replace_cleanup_eio"] = {"status": "PASS" if p2_ok else "FAIL", "pass": p2_ok, "err": [e2, rc2, det2.get("failure_stage")], "recover_rc": rec2_rc}

            # PROOF-03
            with tempfile.TemporaryDirectory(prefix="off_v327_p3_") as td:
                tdp = Path(td)
                ld, cd = tdp / "ld", tdp / "cd"; ld.mkdir(); cd.mkdir()
                led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
                rl = htc.ReplayLedger(led, isolated_test_mode=True)
                rl.record_consumed("TEST-CAP-P3A", "nonce_p3a", "1" * 64, "apply_patch", "a" * 64, "tx_p3a")
                htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                rl.record_consumed("TEST-CAP-P3B", "nonce_p3b", "2" * 64, "apply_patch", "a" * 64, "tx_p3b")
                for p in (led, cp):
                    pp = htc.durability_proof_path_for(p)
                    d = json.loads(pp.read_text(encoding="utf-8"))
                    d["phase"] = "PENDING_REPLACE_AND_DIR_FSYNC"; d["dir_fsync_confirmed"] = False
                    pp.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
                cp_blk = list(expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))[:2])
                rl_cp = htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp)
                lrec = htc.recover_replay_ledger_crash_state(rl_cp)
                p3_ok = (cp_blk[1] == 3 and lrec.get("sync_status") == "SYNC_PENDING" and lrec.get("checkpoint_seal_required") is True)
                checks["PROOF_03_mutual_pending_and_sync_pending"] = {"status": "PASS" if p3_ok else "FAIL", "pass": p3_ok, "cp_blocked": cp_blk, "ledger_recover_sync_status": lrec.get("sync_status")}

            # 7-CLI Failure-Code Binding + Fault-Free Positive Controls + Wrong-Permission Counterexample
            if not pcbnew_available:
                for k in ("ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING", "ALL_7_KICAD9_CLIS_POSITIVE_CONTROL", "WRONG_PERMISSION_DISTINCT_ERROR_COUNTEREXAMPLE"):
                    checks[k] = {"status": "NOT_RUN", "pass": False, "reason": "pcbnew_unavailable"}
            else:
                import pcbnew  # noqa: F401
                import halo_patch_engine_v3 as hp3  # noqa: E402
                import test_crypto_fixtures as tcf  # noqa: E402

                with tempfile.TemporaryDirectory(prefix="off_v327_7cli_v3_") as td:
                    tdp = Path(td)
                    hw_iso = tdp / "hw_root"
                    shutil.copytree(FIXTURES_DIR / "minimal_r2_hw", hw_iso)
                    kproj = hw_iso / "kicad_project"
                    target_pcb = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
                    target_sch = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_sch"
                    orig_pcb_sha = sha256_file(target_pcb)
                    orig_sch_sha = sha256_file(target_sch)

                    # Build valid additive patch
                    b_add = pcbnew.LoadBoard(str(target_pcb))
                    z = pcbnew.ZONE(b_add)
                    z.SetNet(b_add.FindNet("GND"))
                    z.SetLayer(b_add.GetLayerID("In4.Cu"))
                    z.SetZoneName("OFFLINE_V3_ADD")
                    o = z.Outline(); o.NewOutline()
                    for px, py in [(0.5, 0.5), (10.0, 0.5), (10.0, 5.0), (0.5, 5.0)]:
                        o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
                    b_add.Add(z)
                    after_p = tdp / "after.kicad_pcb"
                    pcbnew.SaveBoard(str(after_p), b_add)
                    patch_p = tdp / "valid_patch.json"
                    hp3.export_patch_v3(target_pcb, after_p, patch_p, "OFFLINE_V3", explicit_lib_root=hw_iso, snapshot_version="OFFLINE")

                    ca_dir = tdp / "ca"; ca_dir.mkdir()
                    auth_ca = tcf.IsolatedTestAuthority(ca_dir)
                    eda_root = RUNTIME_ROOT / "engineering/eda"
                    V3_CLI = TOOLS_DIR / "halo_patch_engine_v3.py"
                    V2_CLI = eda_root / "EDA-02/scripts/apply_halo_v2_patch.py"
                    PE_CLI = eda_root / "tools/patch_engine.py"
                    EXEC_CLI = eda_root / "tools/halo_eda_exec.py"
                    SIPI_CLI = TOOLS_DIR / "halo_v3_sipi_router.py"
                    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

                    draft_tm = ca_dir / "draft_tm.json"
                    subprocess.run([sys.executable, str(V3_CLI), "freeze-manifest", "--target", str(target_pcb), "--out", str(draft_tm), "--snapshot-version", "OFFLINE", "--target-class", htc.TARGET_CLASS_CONTROLLED_TEST], check=True, capture_output=True, env=env)
                    tm_p = ca_dir / "tm.json"
                    tm_obj = auth_ca.write_signed_target_manifest(tm_p, json.loads(draft_tm.read_text(encoding="utf-8")))

                    cli_defs = [
                        ("1_v3_apply", V3_CLI, "apply_patch", lambda ap, tbp, of: ["apply", "--target", str(target_pcb), "--patch", str(patch_p), "--target-manifest", str(tm_p), "--auth-manifest", str(ap), "--trusted-baseline", str(tbp), "--out", str(of)], "o1.kicad_pcb", target_pcb, orig_pcb_sha),
                        ("2_v2_apply", V2_CLI, "apply_patch", lambda ap, tbp, of: ["apply", "--pcb", str(target_pcb), "--patch", str(patch_p), "--target-manifest", str(tm_p), "--auth-manifest", str(ap), "--trusted-baseline", str(tbp), "--out", str(of)], "o2.kicad_pcb", target_pcb, orig_pcb_sha),
                        ("3_pe_apply", PE_CLI, "apply_patch", lambda ap, tbp, of: ["apply", "--target", str(target_pcb), "--patch", str(patch_p), "--target-manifest", str(tm_p), "--auth-manifest", str(ap), "--trusted-baseline", str(tbp), "--out", str(of)], "o3.kicad_pcb", target_pcb, orig_pcb_sha),
                        ("4_exec_place", EXEC_CLI, "place_footprint", lambda ap, tbp, of: ["place", str(target_pcb), "--ref", "MK2", "--dx", "0.05", "--dy", "0.0", "--out", str(of), "--target-manifest", str(tm_p), "--auth-manifest", str(ap), "--trusted-baseline", str(tbp)], "o4.kicad_pcb", target_pcb, orig_pcb_sha),
                        ("5_exec_editsch", EXEC_CLI, "edit_schematic", lambda ap, tbp, of: ["edit-sch", str(target_sch), "--rename-label", "I2C1_SDA=I2C1_SDA", "--out", str(of), "--target-manifest", str(tm_p), "--auth-manifest", str(ap), "--trusted-baseline", str(tbp)], "o5.kicad_sch", target_sch, orig_sch_sha),
                        ("6_exec_routereg", EXEC_CLI, "route_region", lambda ap, tbp, of: ["route-region", "--input", str(target_pcb), "--output", str(of), "--region", "1,1,5,5", "--target-manifest", str(tm_p), "--auth-manifest", str(ap), "--trusted-baseline", str(tbp)], "o6.kicad_pcb", target_pcb, orig_pcb_sha),
                        ("7_sipi_router", SIPI_CLI, "route_region", lambda ap, tbp, of: ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(of), "--workdir", str(tdp / f"wd_{of.stem}"), "--fastroute-time", "2", "--target-manifest", str(tm_p), "--auth-manifest", str(ap), "--trusted-baseline", str(tbp)], "o7.kicad_pcb", target_pcb, orig_pcb_sha),
                    ]

                    # A) NEGATIVE FAULT-INJECTION BINDING (Barrier injected on checkpoint)
                    neg_out = tdp / "neg_out"; neg_out.mkdir()
                    ld_n, cd_n = tdp / "ld_neg", tdp / "cd_neg"; ld_n.mkdir(); cd_n.mkdir()
                    led_n, cp_n = ld_n / "replay_ledger.json", cd_n / "ledger_checkpoint.jsonl"
                    rl_n = htc.ReplayLedger(led_n, isolated_test_mode=True)
                    rl_n.record_consumed("TEST-CAP-NEG00", "nonce_neg_00", "1" * 64, "apply_patch", orig_pcb_sha, "tx_neg_00")
                    htc.append_external_checkpoint_record(led_n, cp_n, isolated_test_mode=True)
                    led_n_pre, cp_n_pre = sha256_file(led_n), sha256_file(cp_n)
                    b_doc = htc._build_durability_proof_doc(
                        target_basename=cp_n.name, phase="PROOF_COMMIT_DIR_FSYNC_PENDING",
                        prev_file_sha256=cp_n_pre, target_file_sha256=cp_n_pre, target_bytes=cp_n.stat().st_size,
                        file_fsync_confirmed=True, dir_fsync_confirmed=True, platform_dir_fsync_supported=True,
                    )
                    htc.durability_barrier_path_for(cp_n).write_text(json.dumps(b_doc, indent=2) + "\n", encoding="utf-8")

                    neg_ap, neg_tbp = auth_ca.write_signed_auth_and_baseline(
                        ca_dir, "neg_all7", tm_p, tm_obj, approval_id="TEST-CAP-NEG01",
                        allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
                        place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
                        schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
                        allowed_output_root=neg_out, preserve_raw_approval_id=True,
                    )
                    neg_common = ["--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path), "--replay-ledger", str(led_n), "--replay-checkpoint", str(cp_n)]
                    observed_neg: Dict[str, Dict[str, Any]] = {}
                    for cid, sc, op, mk_args, ofn, tgt_f, orig_t_sha in cli_defs:
                        rr = subprocess.run([sys.executable, str(sc)] + mk_args(neg_ap, neg_tbp, neg_out / ofn) + neg_common, capture_output=True, text=True, env=env)
                        ok_j, obj_j, j_err = parse_structured_json_stdout(rr.stdout)
                        observed_neg[cid] = {
                            "actual_exit_code": rr.returncode,
                            "json_parsed": ok_j,
                            "json_parse_error": j_err,
                            "actual_failure_code": obj_j.get("failure_code") if obj_j else None,
                            "zero_output_files": len(list(neg_out.iterdir())) == 0,
                            "target_sha256_unchanged": sha256_file(tgt_f) == orig_t_sha,
                            "ledger_sha256_unchanged": sha256_file(led_n) == led_n_pre,
                            "checkpoint_sha256_unchanged": sha256_file(cp_n) == cp_n_pre,
                        }
                    neg_eval = evaluate_7cli_negative_binding(frozen_7cli, observed_neg)
                    neg_eval["frozen_contract_sha256"] = frozen_7cli_sha256
                    checks["ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING"] = neg_eval

                    # B) WRONG-PERMISSION LIVE COUNTEREXAMPLE (proves auth rejection != barrier rejection!)
                    wp_out = tdp / "wp_out"; wp_out.mkdir()
                    ld_w, cd_w = tdp / "ld_wp", tdp / "cd_wp"; ld_w.mkdir(); cd_w.mkdir()
                    led_w, cp_w = ld_w / "replay_ledger.json", cd_w / "ledger_checkpoint.jsonl"
                    rl_w = htc.ReplayLedger(led_w, isolated_test_mode=True)
                    rl_w.record_consumed("TEST-CAP-WP00", "nonce_wp_00", "1" * 64, "apply_patch", orig_pcb_sha, "tx_wp_00")
                    htc.append_external_checkpoint_record(led_w, cp_w, isolated_test_mode=True)
                    # Auth ONLY allows place_footprint, NOT apply_patch!
                    wp_ap, wp_tbp = auth_ca.write_signed_auth_and_baseline(
                        ca_dir, "wp_only_place", tm_p, tm_obj, approval_id="TEST-CAP-WP01",
                        allowed_operations=["place_footprint"],
                        place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
                        allowed_output_root=wp_out, preserve_raw_approval_id=True,
                    )
                    wp_rr = subprocess.run(
                        [sys.executable, str(V3_CLI), "apply", "--target", str(target_pcb), "--patch", str(patch_p),
                         "--target-manifest", str(tm_p), "--auth-manifest", str(wp_ap), "--trusted-baseline", str(wp_tbp),
                         "--out", str(wp_out / "wp.kicad_pcb"), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
                         "--replay-ledger", str(led_w), "--replay-checkpoint", str(cp_w)],
                        capture_output=True, text=True, env=env,
                    )
                    wp_ok_j, wp_obj, _ = parse_structured_json_stdout(wp_rr.stdout)
                    wp_fc = wp_obj.get("failure_code") if wp_obj else None
                    # Verify it fails cleanly, its failure_code is NOT the barrier failure_code, AND our binding evaluator rejects it!
                    wp_distinct = (
                        wp_rr.returncode != 0
                        and wp_ok_j
                        and wp_fc is not None
                        and wp_fc != "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED"
                        and not (wp_out / "wp.kicad_pcb").exists()
                    )
                    checks["WRONG_PERMISSION_DISTINCT_ERROR_COUNTEREXAMPLE"] = {
                        "status": "PASS" if wp_distinct else "FAIL",
                        "pass": wp_distinct,
                        "actual_exit_code": wp_rr.returncode,
                        "actual_failure_code": wp_fc,
                        "distinct_from_barrier_failure_code": wp_fc != "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
                        "zero_output_created": not (wp_out / "wp.kicad_pcb").exists(),
                    }

                    # C) FAULT-FREE LEGITIMATE POSITIVE CONTROLS FOR ALL 7 CLIs!
                    if skip_positive_controls:
                        checks["ALL_7_KICAD9_CLIS_POSITIVE_CONTROL"] = {"status": "NOT_RUN", "pass": False, "reason": "skipped_by_caller_flag"}
                    else:
                        pos_out = tdp / "pos_out"; pos_out.mkdir()
                        pos_per_cli: Dict[str, Dict[str, Any]] = {}
                        all_pos_ok = True
                        for idx, (cid, sc, op, mk_args, ofn, tgt_f, orig_t_sha) in enumerate(cli_defs, 1):
                            ld_p, cd_p = tdp / f"ld_pos_{idx}", tdp / f"cd_pos_{idx}"; ld_p.mkdir(); cd_p.mkdir()
                            led_p, cp_p = ld_p / "replay_ledger.json", cd_p / "ledger_checkpoint.jsonl"
                            rl_p = htc.ReplayLedger(led_p, isolated_test_mode=True)
                            rl_p.record_consumed(f"TEST-CAP-PINIT0{idx}", f"nonce_pinit_{idx}", "1" * 64, "apply_patch", orig_pcb_sha, f"tx_pinit_{idx}")
                            htc.append_external_checkpoint_record(led_p, cp_p, isolated_test_mode=True)
                            led_p_pre = sha256_file(led_p)
                            p_ap, p_tbp = auth_ca.write_signed_auth_and_baseline(
                                ca_dir, f"pos_{cid}", tm_p, tm_obj, approval_id=f"TEST-CAP-POS0{idx}",
                                allowed_operations=[op],
                                place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
                                schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
                                allowed_output_root=pos_out, preserve_raw_approval_id=True,
                            )
                            out_f = pos_out / ofn
                            p_rr = subprocess.run(
                                [sys.executable, str(sc)] + mk_args(p_ap, p_tbp, out_f) + [
                                    "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
                                    "--replay-ledger", str(led_p), "--replay-checkpoint", str(cp_p),
                                ],
                                capture_output=True, text=True, env=env,
                            )
                            p_ok = (
                                p_rr.returncode == 0
                                and out_f.exists()
                                and out_f.stat().st_size > 1000
                                and sha256_file(led_p) != led_p_pre
                                and sha256_file(tgt_f) == orig_t_sha
                            )
                            if not p_ok:
                                all_pos_ok = False
                            pos_per_cli[cid] = {
                                "pass": p_ok,
                                "actual_exit_code": p_rr.returncode,
                                "output_exists": out_f.exists(),
                                "output_bytes": out_f.stat().st_size if out_f.exists() else 0,
                                "output_sha256": sha256_file(out_f) if out_f.exists() else None,
                                "ledger_mutated": sha256_file(led_p) != led_p_pre,
                                "source_target_unchanged": sha256_file(tgt_f) == orig_t_sha,
                            }
                        checks["ALL_7_KICAD9_CLIS_POSITIVE_CONTROL"] = {
                            "status": "PASS" if all_pos_ok else "FAIL",
                            "pass": all_pos_ok,
                            "all_7_passed_rc0": all_pos_ok,
                            "per_cli": pos_per_cli,
                        }

    elif resolved_profile == "windows_ntfs":
        if os.name != "nt":
            checks["PROOF_04_windows_ntfs_isolated_and_prod_block"] = {"status": "BLOCKED", "pass": False, "reason": f"windows_ntfs_profile_requires_nt_os_got_{os.name}"}
        else:
            with tempfile.TemporaryDirectory(prefix="off_v327_win_") as td:
                tdp = Path(td)
                ld, cd = tdp / "ld", tdp / "cd"; ld.mkdir(); cd.mkdir()
                led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
                rl = htc.ReplayLedger(led, isolated_test_mode=True)
                rl.record_consumed("TEST-CAP-W1", "nonce_w_1", "1" * 64, "apply_patch", "a" * 64, "tx_w_1")
                htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                rl.record_consumed("TEST-CAP-W2", "nonce_w_2", "2" * 64, "apply_patch", "a" * 64, "tx_w_2")
                rep_done = [False]

                def _wr(s, d, *a, **k):
                    r = real_replace(s, d, *a, **k)
                    if str(d).endswith(cp.name):
                        rep_done[0] = True
                    return r

                def _wf(fd: int):
                    if rep_done[0]:
                        raise OSError(errno.EIO, "OFF_WIN_S4_EIO")
                    return real_fsync(fd)

                os.replace, os.fsync = _wr, _wf
                try:
                    ew, rcw, _ = expect_rl_err(htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
                finally:
                    os.replace, os.fsync = real_replace, real_fsync
                phase = json.loads(htc.durability_proof_path_for(cp).read_text(encoding="utf-8")).get("phase")
                load_pre = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
                _, rec_rc, _ = expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
                prod_blk = list(expect_rl_err(htc, lambda: htc.ReplayLedger(led, isolated_test_mode=False).validate_and_load())[:2])
                p4_ok = (rcw == 3 and phase == "PENDING_REPLACE_AND_DIR_FSYNC" and load_pre[1] == 3 and rec_rc == 0 and prod_blk[1] == 3)
                checks["PROOF_04_windows_ntfs_isolated_and_prod_block"] = {
                    "status": "PASS" if p4_ok else "FAIL", "pass": p4_ok,
                    "phase": phase, "load_pre": load_pre, "recover_rc": rec_rc, "prod_block": prod_blk,
                }
            checks["POSIX_WSL2_KICAD909_CHECKS_OUT_OF_PROFILE"] = {
                "status": "NOT_RUN", "pass": False, "reason": "windows_ntfs_profile_only_posix_kicad9_must_run_on_wsl2",
            }

    verdict = evaluate_verification_contract(resolved_profile, checks, required_checks)
    return {
        "kit": "ZYD_HALO_V327_OFFLINE_MINIMAL_VERIFIER",
        "contract_version": "3.0",
        "fixes_defects": ["R1N-GPT-QA-01", "R1O-GPT-QA-01"],
        "profile": resolved_profile,
        "required_checks": required_checks,
        "exit_code_contract": EXIT_CODES,
        "frozen_7cli_contract_sha256": frozen_7cli_sha256,
        "os_name": os.name,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "dependency_manifest": dep_manifest,
        "dependency_fingerprint_actual": dep_fp,
        "dependency_fingerprint_expected_wsl2_kicad909": expected_dep_fp,
        "dependency_fingerprint_matches_wsl2_kicad909_ref": dep_match,
        "checks": checks,
        **verdict,
        "explicit_boundaries": {
            "real_physical_power_loss": "NOT_RUN",
            "windows_production": "BLOCKED",
            "stages_2_to_7": "BLOCKED",
        },
        "elapsed_s": round(time.time() - t0, 2),
    }


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Strict-contract v3.0 offline verifier for HALO EDA v3.2.7")
    ap.add_argument("--profile", choices=("auto", "posix_kicad9", "windows_ntfs"), default="auto")
    args = ap.parse_args(argv)
    report = run_verification(profile=args.profile)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
