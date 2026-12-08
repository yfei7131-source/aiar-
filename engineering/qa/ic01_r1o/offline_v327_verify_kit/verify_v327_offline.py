#!/usr/bin/env python3
"""
Self-Contained Offline Minimal Verifier for HALO EDA Executor v3.2.7 (`374018b7`)
=================================================================================
Contract Version: 2.0 (Fixes R1N-GPT-QA-01)

STRICT STATUS & EXIT-CODE CONTRACT (ZERO default-True aggregation):
  - PASS    (rc=0, all_checks_passed=True):  Every required check for the active
    profile is explicitly present with status=="PASS" AND pass is True, all 10
    governed runtime module SHA-256s and bundle SHA-256 match, os.ftruncate==0,
    private-key primitives==0, and on posix_kicad9 profile the exact WSL2
    KiCad 9.0.9 dependency fingerprint matches.
  - FAIL    (rc=1, all_checks_passed=False): Any required check failed, missing
    required check result, missing boolean `pass` or `status` field, module or
    bundle SHA-256 mismatch, or dependency fingerprint mismatch.
  - PARTIAL (rc=2, all_checks_passed=False): Zero failures and zero blocks, but
    at least one required check is NOT_RUN (e.g., missing `pcbnew` on POSIX).
  - BLOCKED (rc=3, all_checks_passed=False): Required runtime module, fixture,
    or platform prerequisite is missing/blocked.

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
        "ALL_7_KICAD9_CLIS_BARRIER_BLOCK",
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


def evaluate_verification_contract(
    profile: str,
    checks: Dict[str, Any],
    required_checks: List[str] | None = None,
) -> Dict[str, Any]:
    """
    Pure, deterministic contract evaluator.
    BANS default-True aggregation: every required check MUST exist, MUST have
    explicit boolean `pass` AND `status`, and MUST satisfy status=="PASS" and
    pass is True for overall PASS (rc=0).
    """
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
        st = item["status"]
        ok = item["pass"]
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

    # Also fail if any non-required extra check explicitly failed
    for k, item in checks.items():
        if k in required_checks:
            continue
        if isinstance(item, dict) and item.get("status") == "FAIL":
            fail_reasons.append(f"EXTRA_CHECK_FAILED:{k}")

    if fail_reasons:
        return {
            "overall_status": "FAIL",
            "exit_code": EXIT_CODES["FAIL"],
            "all_checks_passed": False,
            "reasons": fail_reasons + blocked_reasons + not_run_reasons,
        }
    if blocked_reasons:
        return {
            "overall_status": "BLOCKED",
            "exit_code": EXIT_CODES["BLOCKED"],
            "all_checks_passed": False,
            "reasons": blocked_reasons + not_run_reasons,
        }
    if not_run_reasons:
        return {
            "overall_status": "PARTIAL",
            "exit_code": EXIT_CODES["PARTIAL"],
            "all_checks_passed": False,
            "reasons": not_run_reasons,
        }
    return {
        "overall_status": "PASS",
        "exit_code": EXIT_CODES["PASS"],
        "all_checks_passed": True,
        "reasons": [],
    }


def run_verification(
    profile: str = "auto",
    simulate_missing_pcbnew: bool = False,
    override_expected_fingerprint: str | None = None,
) -> Dict[str, Any]:
    t0 = time.time()
    resolved_profile = (
        ("posix_kicad9" if os.name == "posix" else "windows_ntfs")
        if profile == "auto"
        else profile
    )
    required_checks = REQUIRED_CHECKS_BY_PROFILE.get(resolved_profile, [])
    checks: Dict[str, Any] = {}

    if not MANIFEST_PATH.is_file():
        checks["DIGEST_AND_STATIC_INTEGRITY"] = {
            "status": "BLOCKED",
            "pass": False,
            "reason": "EXPECTED_DIGESTS_AND_DEPS.json missing",
        }
        verdict = evaluate_verification_contract(resolved_profile, checks, required_checks)
        return {
            "kit": "ZYD_HALO_V327_OFFLINE_MINIMAL_VERIFIER",
            "contract_version": "2.0",
            "profile": resolved_profile,
            "os_name": os.name,
            "platform": platform.platform(),
            "python": platform.python_version(),
            "checks": checks,
            **verdict,
            "elapsed_s": round(time.time() - t0, 2),
        }

    expected = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    # Verify all 10 runtime modules exist before importing
    missing_mods = [
        rel for rel in expected["governed_runtime_module_sha256"]
        if not (RUNTIME_ROOT / rel).is_file()
    ]
    if missing_mods:
        checks["DIGEST_AND_STATIC_INTEGRITY"] = {
            "status": "BLOCKED",
            "pass": False,
            "reason": "missing_runtime_modules",
            "missing_modules": missing_mods,
        }
        verdict = evaluate_verification_contract(resolved_profile, checks, required_checks)
        return {
            "kit": "ZYD_HALO_V327_OFFLINE_MINIMAL_VERIFIER",
            "contract_version": "2.0",
            "profile": resolved_profile,
            "os_name": os.name,
            "platform": platform.platform(),
            "python": platform.python_version(),
            "checks": checks,
            **verdict,
            "elapsed_s": round(time.time() - t0, 2),
        }

    sys.path.insert(0, str(TOOLS_DIR))
    sys.path.insert(0, str(FIXTURES_DIR))
    import halo_trust_core as htc  # noqa: E402

    # 1) Digest + static scan of all 10 governed runtime modules
    mod_results: Dict[str, Dict[str, Any]] = {}
    all_10_match = True
    ftruncate_calls = 0
    priv_hits: Dict[str, List[str]] = {}
    priv_re = re.compile(r"Ed25519PrivateKey|load_pem_private_key|generate_private_key")

    for rel, exp_sha in expected["governed_runtime_module_sha256"].items():
        fp = RUNTIME_ROOT / rel
        act_sha = sha256_file(fp)
        ok = act_sha == exp_sha
        if not ok:
            all_10_match = False
        mod_results[rel] = {"match": ok, "expected": exp_sha, "actual": act_sha}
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
        dep_fp = hashlib.sha256(
            json.dumps(dep_manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
    else:
        dep_fp = live_digests["dependency_fingerprint_sha256"]

    expected_dep_fp = (
        override_expected_fingerprint
        if override_expected_fingerprint is not None
        else expected["dependency_fingerprint_sha256_wsl2_kicad909"]
    )
    dep_match = dep_fp == expected_dep_fp

    integrity_ok = (
        all_10_match
        and bundle_match
        and ftruncate_calls == 0
        and len(priv_hits) == 0
        and htc.ENGINE_VERSION == expected["engine_version"]
    )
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

    real_replace = os.replace
    real_fsync = os.fsync

    if resolved_profile == "posix_kicad9":
        if os.name != "posix":
            checks["DEPENDENCY_FINGERPRINT_WSL2_KICAD909"] = {
                "status": "BLOCKED",
                "pass": False,
                "reason": f"posix_kicad9_profile_requires_posix_os_got_{os.name}",
            }
            for k in (
                "PROOF_01_step5_barrier_fail_closed_and_recover",
                "PROOF_02_stacked_replace_cleanup_eio",
                "PROOF_03_mutual_pending_and_sync_pending",
                "ALL_7_KICAD9_CLIS_BARRIER_BLOCK",
            ):
                checks[k] = {"status": "BLOCKED", "pass": False, "reason": "wrong_os_for_posix_profile"}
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
                    "status": "NOT_RUN",
                    "pass": False,
                    "reason": "pcbnew_unavailable_cannot_verify_wsl2_kicad909_fingerprint",
                    "dependency_manifest": dep_manifest,
                    "dependency_fingerprint_expected": expected_dep_fp,
                    "dependency_fingerprint_actual": dep_fp,
                }
            else:
                checks["DEPENDENCY_FINGERPRINT_WSL2_KICAD909"] = {
                    "status": "PASS" if dep_match else "FAIL",
                    "pass": dep_match,
                    "dependency_manifest": dep_manifest,
                    "dependency_fingerprint_expected": expected_dep_fp,
                    "dependency_fingerprint_actual": dep_fp,
                }

            # PROOF-01: Step-5 barrier fail-closed & recovery
            with tempfile.TemporaryDirectory(prefix="off_v327_p1_") as td:
                tdp = Path(td)
                ld, cd = tdp / "ld", tdp / "cd"
                ld.mkdir()
                cd.mkdir()
                led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
                rl = htc.ReplayLedger(led, isolated_test_mode=True)
                rl.record_consumed("OFF-1A", "nonce_off_1a", "1" * 64, "apply_patch", "a" * 64, "tx_off_1a")
                htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                rl.record_consumed("OFF-1B", "nonce_off_1b", "2" * 64, "apply_patch", "a" * 64, "tx_off_1b")
                cd_st = os.stat(str(cd))
                cd_id = (cd_st.st_dev, cd_st.st_ino)
                dcnt = [0]

                def _fail_s5(fd: int):
                    st = os.fstat(fd)
                    if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == cd_id:
                        dcnt[0] += 1
                        if dcnt[0] == 3:
                            raise OSError(errno.EIO, "OFFLINE_S5_EIO")
                    return real_fsync(fd)

                os.fsync = _fail_s5
                try:
                    e1, rc1, _ = expect_rl_err(
                        htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                    )
                finally:
                    os.fsync = real_fsync
                load_pre = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
                rec_e, rec_rc, _ = expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
                load_post = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
                p1_ok = (rc1 == 3 and load_pre[1] == 3 and rec_rc == 0 and load_post[1] == 0)
                checks["PROOF_01_step5_barrier_fail_closed_and_recover"] = {
                    "status": "PASS" if p1_ok else "FAIL",
                    "pass": p1_ok,
                    "inject_err": e1,
                    "rc_inject": rc1,
                    "load_pre": load_pre,
                    "recover_rc": rec_rc,
                    "load_post": load_post,
                }

            # PROOF-02: Stacked replace + cleanup EIO -> rc=3 -> recover rc=0
            with tempfile.TemporaryDirectory(prefix="off_v327_p2_") as td:
                tdp = Path(td)
                ld, cd = tdp / "ld", tdp / "cd"
                ld.mkdir()
                cd.mkdir()
                led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
                rl = htc.ReplayLedger(led, isolated_test_mode=True)
                rl.record_consumed("OFF-2A", "nonce_off_2a", "1" * 64, "apply_patch", "a" * 64, "tx_off_2a")
                htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                rl.record_consumed("OFF-2B", "nonce_off_2b", "2" * 64, "apply_patch", "a" * 64, "tx_off_2b")
                hit = [0]

                def _fail_r2(s, d, *a, **k):
                    if str(d).endswith(cp.name) or str(d).endswith(".durability.json"):
                        hit[0] += 1
                        if hit[0] >= 2:
                            raise OSError(errno.EIO, f"OFFLINE_STACKED_EIO_{hit[0]}")
                    return real_replace(s, d, *a, **k)

                os.replace = _fail_r2
                try:
                    e2, rc2, det2 = expect_rl_err(
                        htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                    )
                finally:
                    os.replace = real_replace
                rec2_e, rec2_rc, _ = expect_rl_err(
                    htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)
                )
                p2_ok = (rc2 == 3 and det2.get("failure_stage") == "PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED" and rec2_rc == 0)
                checks["PROOF_02_stacked_replace_cleanup_eio"] = {
                    "status": "PASS" if p2_ok else "FAIL",
                    "pass": p2_ok,
                    "err": [e2, rc2, det2.get("failure_stage")],
                    "recover_rc": rec2_rc,
                }

            # PROOF-03: Mutual pending ledger & checkpoint -> cp blocked rc=3, ledger recovers SYNC_PENDING
            with tempfile.TemporaryDirectory(prefix="off_v327_p3_") as td:
                tdp = Path(td)
                ld, cd = tdp / "ld", tdp / "cd"
                ld.mkdir()
                cd.mkdir()
                led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
                rl = htc.ReplayLedger(led, isolated_test_mode=True)
                rl.record_consumed("OFF-3A", "nonce_off_3a", "1" * 64, "apply_patch", "a" * 64, "tx_off_3a")
                htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                rl.record_consumed("OFF-3B", "nonce_off_3b", "2" * 64, "apply_patch", "a" * 64, "tx_off_3b")
                for p in (led, cp):
                    pp = htc.durability_proof_path_for(p)
                    d = json.loads(pp.read_text(encoding="utf-8"))
                    d["phase"] = "PENDING_REPLACE_AND_DIR_FSYNC"
                    d["dir_fsync_confirmed"] = False
                    pp.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
                cp_blk = list(expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))[:2])
                rl_cp = htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp)
                lrec = htc.recover_replay_ledger_crash_state(rl_cp)
                p3_ok = (cp_blk[1] == 3 and lrec.get("sync_status") == "SYNC_PENDING" and lrec.get("checkpoint_seal_required") is True)
                checks["PROOF_03_mutual_pending_and_sync_pending"] = {
                    "status": "PASS" if p3_ok else "FAIL",
                    "pass": p3_ok,
                    "cp_blocked": cp_blk,
                    "ledger_recover_sync_status": lrec.get("sync_status"),
                }

            # ALL 7 real KiCad 9.0.9 CLI entrypoints rejecting untrusted barrier state
            if not pcbnew_available:
                checks["ALL_7_KICAD9_CLIS_BARRIER_BLOCK"] = {
                    "status": "NOT_RUN",
                    "pass": False,
                    "reason": "pcbnew_unavailable_7_kicad_cli_checks_not_run",
                }
            else:
                import pcbnew  # noqa: F401
                import halo_patch_engine_v3 as hp3  # noqa: E402
                import test_crypto_fixtures as tcf  # noqa: E402

                with tempfile.TemporaryDirectory(prefix="off_v327_7cli_") as td:
                    tdp = Path(td)
                    hw_src = FIXTURES_DIR / "minimal_r2_hw"
                    hw_iso = tdp / "hw_root"
                    shutil.copytree(hw_src, hw_iso)
                    kproj_iso = hw_iso / "kicad_project"
                    target_pcb = kproj_iso / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
                    target_sch = kproj_iso / "PCB2_Left_Sub_30mm_r6r2.kicad_sch"
                    orig_sha = sha256_file(target_pcb)
                    ca_dir = tdp / "ca"
                    ca_dir.mkdir()
                    auth_ca = tcf.IsolatedTestAuthority(ca_dir)
                    ld, cd = tdp / "ld", tdp / "cd"
                    ld.mkdir()
                    cd.mkdir()
                    led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
                    rl = htc.ReplayLedger(led, isolated_test_mode=True)
                    rl.record_consumed("CLI-1", "nonce_cli_1", "1" * 64, "apply_patch", orig_sha, "tx_cli_1")
                    htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                    cp_sha = sha256_file(cp)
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
                    htc.durability_barrier_path_for(cp).write_text(json.dumps(b_doc, indent=2) + "\n", encoding="utf-8")
                    eda_root = RUNTIME_ROOT / "engineering/eda"
                    V3_CLI = TOOLS_DIR / "halo_patch_engine_v3.py"
                    V2_CLI = eda_root / "EDA-02/scripts/apply_halo_v2_patch.py"
                    PE_CLI = eda_root / "tools/patch_engine.py"
                    EXEC_CLI = eda_root / "tools/halo_eda_exec.py"
                    SIPI_CLI = TOOLS_DIR / "halo_v3_sipi_router.py"
                    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
                    draft_tm = ca_dir / "draft_tm.json"
                    subprocess.run(
                        [
                            sys.executable, str(V3_CLI), "freeze-manifest",
                            "--target", str(target_pcb), "--out", str(draft_tm),
                            "--snapshot-version", "OFFLINE", "--target-class", htc.TARGET_CLASS_CONTROLLED_TEST,
                        ],
                        check=True, capture_output=True, env=env,
                    )
                    tm_p = ca_dir / "tm.json"
                    tm_obj = auth_ca.write_signed_target_manifest(tm_p, json.loads(draft_tm.read_text(encoding="utf-8")))
                    out_dir = tdp / "out"
                    out_dir.mkdir()
                    auth_p, tb_p = auth_ca.write_signed_auth_and_baseline(
                        ca_dir, "off7", tm_p, tm_obj, approval_id="TEST-CAP-OFF7",
                        allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
                        place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
                        schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
                        allowed_output_root=out_dir, preserve_raw_approval_id=True,
                    )
                    b_add = pcbnew.LoadBoard(str(target_pcb))
                    z = pcbnew.ZONE(b_add)
                    z.SetNet(b_add.FindNet("GND"))
                    z.SetLayer(b_add.GetLayerID("In4.Cu"))
                    z.SetZoneName("OFFLINE_ADD")
                    o = z.Outline()
                    o.NewOutline()
                    for px, py in [(0.5, 0.5), (10.0, 0.5), (10.0, 5.0), (0.5, 5.0)]:
                        o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
                    b_add.Add(z)
                    after_p = tdp / "after.kicad_pcb"
                    pcbnew.SaveBoard(str(after_p), b_add)
                    patch_p = ca_dir / "valid_patch.json"
                    hp3.export_patch_v3(target_pcb, after_p, patch_p, "OFFLINE_TEST", explicit_lib_root=hw_iso, snapshot_version="OFFLINE")
                    common = [
                        "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
                        "--replay-ledger", str(led), "--replay-checkpoint", str(cp),
                    ]
                    specs = [
                        ("1_v3_apply", V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(patch_p), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p), "--out", str(out_dir / "e1.kicad_pcb")] + common),
                        ("2_v2_apply", V2_CLI, ["apply", "--pcb", str(target_pcb), "--patch", str(patch_p), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p), "--out", str(out_dir / "e2.kicad_pcb")] + common),
                        ("3_pe_apply", PE_CLI, ["apply", "--target", str(target_pcb), "--patch", str(patch_p), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p), "--out", str(out_dir / "e3.kicad_pcb")] + common),
                        ("4_exec_place", EXEC_CLI, ["place", str(target_pcb), "--ref", "MK2", "--dx", "0.0", "--dy", "0.0", "--out", str(out_dir / "e4.kicad_pcb"), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p)] + common),
                        ("5_exec_editsch", EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "I2C1_SDA=I2C1_SDA", "--out", str(out_dir / "e5.kicad_sch"), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p)] + common),
                        ("6_exec_routereg", EXEC_CLI, ["route-region", "--input", str(target_pcb), "--output", str(out_dir / "e6.kicad_pcb"), "--region", "1,1,5,5", "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p)] + common),
                        ("7_sipi_router", SIPI_CLI, ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(out_dir / "e7.kicad_pcb"), "--workdir", str(tdp / "wd7"), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p)] + common),
                    ]
                    rcs, fcodes = {}, {}
                    for nm, sc, ag in specs:
                        rr = subprocess.run([sys.executable, str(sc)] + ag, capture_output=True, text=True, env=env)
                        rcs[nm] = rr.returncode
                        try:
                            fcodes[nm] = json.loads(rr.stdout.strip()).get("failure_code")
                        except Exception:
                            fcodes[nm] = rr.stdout.strip()[-120:]
                    c7_ok = (all(rc == 3 for rc in rcs.values()) and len(list(out_dir.iterdir())) == 0 and sha256_file(target_pcb) == orig_sha)
                    checks["ALL_7_KICAD9_CLIS_BARRIER_BLOCK"] = {
                        "status": "PASS" if c7_ok else "FAIL",
                        "pass": c7_ok,
                        "exit_codes": rcs,
                        "failure_codes": fcodes,
                        "zero_byte_target_write": sha256_file(target_pcb) == orig_sha and len(list(out_dir.iterdir())) == 0,
                    }

    elif resolved_profile == "windows_ntfs":
        if os.name != "nt":
            checks["PROOF_04_windows_ntfs_isolated_and_prod_block"] = {
                "status": "BLOCKED",
                "pass": False,
                "reason": f"windows_ntfs_profile_requires_nt_os_got_{os.name}",
            }
        else:
            with tempfile.TemporaryDirectory(prefix="off_v327_win_") as td:
                tdp = Path(td)
                ld, cd = tdp / "ld", tdp / "cd"
                ld.mkdir()
                cd.mkdir()
                led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
                rl = htc.ReplayLedger(led, isolated_test_mode=True)
                rl.record_consumed("W-1", "nonce_w_1", "1" * 64, "apply_patch", "a" * 64, "tx_w_1")
                htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                rl.record_consumed("W-2", "nonce_w_2", "2" * 64, "apply_patch", "a" * 64, "tx_w_2")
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
                rec_e, rec_rc, _ = expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
                prod_blk = list(expect_rl_err(htc, lambda: htc.ReplayLedger(led, isolated_test_mode=False).validate_and_load())[:2])
                p4_ok = (rcw == 3 and phase == "PENDING_REPLACE_AND_DIR_FSYNC" and load_pre[1] == 3 and rec_rc == 0 and prod_blk[1] == 3)
                checks["PROOF_04_windows_ntfs_isolated_and_prod_block"] = {
                    "status": "PASS" if p4_ok else "FAIL",
                    "pass": p4_ok,
                    "phase": phase,
                    "load_pre": load_pre,
                    "recover_rc": rec_rc,
                    "prod_block": prod_blk,
                }
            checks["POSIX_WSL2_KICAD909_CHECKS_OUT_OF_PROFILE"] = {
                "status": "NOT_RUN",
                "pass": False,
                "reason": "windows_ntfs_profile_only_posix_kicad9_must_run_on_wsl2",
            }

    verdict = evaluate_verification_contract(resolved_profile, checks, required_checks)
    return {
        "kit": "ZYD_HALO_V327_OFFLINE_MINIMAL_VERIFIER",
        "contract_version": "2.0",
        "profile": resolved_profile,
        "required_checks": required_checks,
        "exit_code_contract": EXIT_CODES,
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
    ap = argparse.ArgumentParser(description="Strict-contract offline verifier for HALO EDA v3.2.7")
    ap.add_argument("--profile", choices=("auto", "posix_kicad9", "windows_ntfs"), default="auto")
    args = ap.parse_args(argv)
    report = run_verification(profile=args.profile)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
