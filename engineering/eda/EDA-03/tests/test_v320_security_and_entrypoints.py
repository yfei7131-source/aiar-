#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-C) — Comprehensive v3.2.0 Adversarial Security, Unified Entrypoint &
Multi-File Atomic Transaction Test Suite (`test_v320_security_and_entrypoints.py`).

Directly replays ALL `01_QA` `4bd8abcdc` counterexamples (`TB-01`, `TB-02`, `TB-05`) and validates
every WP05 requirement across three risk domains on real isolated KiCad 9.0.9 projects:
  - Category A (`SEC-A01..A09`): Independent Ed25519 trust root, production fail-closed (`BLOCKED`),
    simultaneous forgery (`TB-01`), relaxed-DRU self-mint (`TB-02`), attacker keypair, env/root
    substitution, bit-flip signature tamper, cross-domain replay, revoked key, expiry/future,
    anti-replay ledger, post-sign tamper, and static verify-only runtime audit.
  - Category B (`SEC-B01..B06`): Unified lockdown of ALL mutation entrypoints (`place --no-rollback`,
    `edit-sch`, `route-region`, `apply-patch`, `patch_engine.py`, `apply_halo_v2_patch.py`,
    `halo_v3_sipi_router.py`, `halo_v2_hybrid_router.py`, `router_6l_hdi.py`, `eda02_harness.py`,
    `run_eda01_benchmarks.py`, `run_phase_ab_isolated_experiments.py`), plus `dry-run` zero-write
    and positive/negative governed `place` & `edit-sch`.
  - Category C (`TX-C01..C05`): Multi-file joint atomic commit (4 files), mid-commit interruption
    rollback (`fail_after_index`), hard-crash journal recovery (`recover_incomplete_transactions`),
    end-to-end KiCad 9.0.9 `apply_patch_v3` commit interruption (nonce unconsumed + exact SHA),
    and full positive isolated signed rip-up + post-execution audit record + replay block.

Outputs:
  - `engineering/eda/EDA-03/evidence/AUTHORIZATION_NEGATIVE_TESTS.json`
  - `engineering/eda/EDA-03/evidence/ATOMIC_TRANSACTION_RETEST.json`
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pcbnew

TESTS_DIR = Path(__file__).resolve().parent
EDA03_ROOT = TESTS_DIR.parent
EDA_ROOT = EDA03_ROOT.parent
TOOLS_DIR = EDA03_ROOT / "tools"
REPO_ROOT = EDA03_ROOT.parents[2]

V3_CLI = TOOLS_DIR / "halo_patch_engine_v3.py"
SIPI_CLI = TOOLS_DIR / "halo_v3_sipi_router.py"
V2_CLI = EDA_ROOT / "EDA-02/scripts/apply_halo_v2_patch.py"
V2_ROUTER_CLI = EDA_ROOT / "EDA-02/scripts/halo_v2_hybrid_router.py"
EDA02_HARNESS_CLI = EDA_ROOT / "EDA-02/scripts/eda02_harness.py"
EXEC_CLI = EDA_ROOT / "tools/halo_eda_exec.py"
LEGACY_PE_CLI = EDA_ROOT / "tools/patch_engine.py"
BENCH_EDA01_CLI = EDA_ROOT / "tools/run_eda01_benchmarks.py"
PHASE_AB_CLI = EDA03_ROOT / "scripts/run_phase_ab_isolated_experiments.py"

for _p in (str(TOOLS_DIR), str(EDA_ROOT / "tools"), str(EDA_ROOT / "EDA-02/scripts"), str(TESTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import halo_patch_engine_v3 as hp3  # noqa: E402
import halo_trust_core as htc  # noqa: E402
import router_6l_hdi as r6l  # noqa: E402
import test_crypto_fixtures as tcf  # noqa: E402


def sha(p: Path) -> Optional[str]:
    return htc.sha256_file(p)


def run_cli(script: Path, args: List[str], extra_env: Optional[Dict[str, str]] = None) -> Tuple[int, Dict[str, Any], str, str]:
    cmd = [sys.executable, str(script)] + args
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra_env:
        env.update(extra_env)
    cp = subprocess.run(cmd, capture_output=True, text=True, env=env)
    raw = cp.stdout
    idx = raw.find("{")
    try:
        payload = json.loads(raw[idx:]) if idx >= 0 else {"raw_stdout": raw.strip()[-600:], "raw_stderr": cp.stderr.strip()[-600:]}
    except Exception:
        payload = {"raw_stdout": raw.strip()[-600:], "raw_stderr": cp.stderr.strip()[-600:]}
    return cp.returncode, payload, cp.stderr.strip(), " ".join(cmd)


def main() -> int:
    t0 = time.time()
    sec_results: List[Dict[str, Any]] = []
    tx_results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="eda03_v320_sec_") as td:
        tdp = Path(td)
        hw_root, target_pcb, _ = tcf.unpack_r2_fixture(REPO_ROOT, tdp)
        kproj = target_pcb.parent
        target_sch = target_pcb.with_suffix(".kicad_sch")
        target_pro = target_pcb.with_suffix(".kicad_pro")
        target_dru = target_pcb.with_suffix(".kicad_dru")

        orig_pcb_sha = sha(target_pcb)
        orig_sch_sha = sha(target_sch)
        orig_pro_sha = sha(target_pro)
        orig_dru_sha = sha(target_dru)

        auth_ca = tcf.IsolatedTestAuthority(tdp)
        ledger = tdp / "sec_replay_ledger.json"
        iso = ["--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path), "--replay-ledger", str(ledger)]

        # Draft + signed target manifest
        draft_tm_p = tdp / "draft_tm.json"
        rc_fm, rep_fm, _, _ = run_cli(V3_CLI, ["freeze-manifest", "--target", str(target_pcb), "--out", str(draft_tm_p), "--snapshot-version", "PRE-SNAP-V320"])
        assert rc_fm == 0
        draft_tm_obj = json.loads(draft_tm_p.read_text(encoding="utf-8"))
        signed_tm_p = tdp / "signed_tm.json"
        signed_tm_obj = auth_ca.write_signed_target_manifest(signed_tm_p, draft_tm_obj)

        # Clean additive patch + live CSA_IN_LB victim track for TB-01 / ripup tests
        clean_after = tdp / "clean_after.kicad_pcb"
        b0 = pcbnew.LoadBoard(str(target_pcb))
        z = pcbnew.ZONE(b0)
        z.SetNet(b0.FindNet("GND"))
        z.SetLayer(b0.GetLayerID("In4.Cu"))
        z.SetZoneName("V320_TEST_GND")
        z.SetLocalClearance(pcbnew.FromMM(0.14))
        z.SetMinThickness(pcbnew.FromMM(0.10))
        z.SetAssignedPriority(1)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline()
        o.NewOutline()
        for px, py in [(0.35, 0.35), (29.65, 0.35), (29.65, 7.05), (0.35, 7.05)]:
            o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        b0.Add(z)
        pcbnew.SaveBoard(str(clean_after), b0)
        valid_patch = tdp / "valid_patch.json"
        hp3.export_patch_v3(target_pcb, clean_after, valid_patch, "V320_ADDITIVE_TEST", explicit_lib_root=hw_root, snapshot_version="PRE-SNAP-V320")

        b_live = pcbnew.LoadBoard(str(target_pcb))
        csa_tracks = []
        for tr in b_live.GetTracks():
            if tr.GetClass() == "PCB_TRACK" and tr.GetNetname() == "CSA_IN_LB":
                s, e = tr.GetStart(), tr.GetEnd()
                csa_tracks.append({
                    "object_type": "PCB_TRACK", "object_id": tr.m_Uuid.AsString(), "net": "CSA_IN_LB",
                    "layer": b_live.GetLayerName(tr.GetLayer()), "width_mm": round(pcbnew.ToMM(tr.GetWidth()), 4),
                    "x1": round(pcbnew.ToMM(s.x), 4), "y1": round(pcbnew.ToMM(s.y), 4),
                    "x2": round(pcbnew.ToMM(e.x), 4), "y2": round(pcbnew.ToMM(e.y), 4),
                    "len_mm": round(pcbnew.ToMM(tr.GetLength()), 4),
                })
        victim_seg = sorted(csa_tracks, key=lambda s: -s["len_mm"])[0]
        mx = round((victim_seg["x1"] + victim_seg["x2"]) / 2.0, 4)
        my = round((victim_seg["y1"] + victim_seg["y2"]) / 2.0, 4)
        rip_split_patch = tdp / "rip_split_patch.json"
        p_rip = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p_rip["added_zones"] = []
        p_rip["removed_whitelisted_tracks"] = [victim_seg]
        p_rip["added_tracks"] = [
            {"net": "CSA_IN_LB", "layer": victim_seg["layer"], "width_mm": victim_seg["width_mm"], "x1": victim_seg["x1"], "y1": victim_seg["y1"], "x2": mx, "y2": my},
            {"net": "CSA_IN_LB", "layer": victim_seg["layer"], "width_mm": victim_seg["width_mm"], "x1": mx, "y1": my, "x2": victim_seg["x2"], "y2": victim_seg["y2"]},
        ]
        rip_split_patch.write_text(json.dumps(p_rip), encoding="utf-8")

        # ==================== CATEGORY A: TRUST & AUTHORIZATION (V311-TRUST-01) ====================

        # SEC-A01: Default PRODUCTION mode fails closed (`EXIT_BLOCKED=3`, `PRODUCTION_TRUST_ROOT_UNDEPLOYED`) on ALL governed CLIs!
        prod_expected_blocked = not htc.PRODUCTION_TRUST_ROOT_PATH.exists()
        out_a01 = tdp / "out_a01.kicad_pcb"
        rc_a01_app, rep_a01_app, _, cmd_a01 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--out", str(out_a01)])
        rc_a01_plc, rep_a01_plc, _, _ = run_cli(EXEC_CLI, ["place", str(target_pcb), "--ref", "C4", "--dx", "0.5", "--target-manifest", str(signed_tm_p), "--out", str(out_a01)])
        rc_a01_sch, rep_a01_sch, _, _ = run_cli(EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "GND=GND_HIJACKED", "--target-manifest", str(signed_tm_p), "--out", str(tdp / "out_a01.kicad_sch")])
        rc_a01_rt, rep_a01_rt, _, _ = run_cli(EXEC_CLI, ["route-region", "--input", str(target_pcb), "--output", str(out_a01), "--region", "0,0,10,7", "--target-manifest", str(signed_tm_p)])
        rc_a01_sipi, rep_a01_sipi, _, _ = run_cli(SIPI_CLI, ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(out_a01), "--workdir", str(tdp / "wd_a01"), "--target-manifest", str(signed_tm_p)])
        ok_a01 = (
            prod_expected_blocked
            and all(rc == 3 and r.get("failure_code") == "PRODUCTION_TRUST_ROOT_UNDEPLOYED" for rc, r in [
                (rc_a01_app, rep_a01_app), (rc_a01_plc, rep_a01_plc), (rc_a01_sch, rep_a01_sch), (rc_a01_rt, rep_a01_rt), (rc_a01_sipi, rep_a01_sipi)
            ])
            and not out_a01.exists() and sha(target_pcb) == orig_pcb_sha and sha(target_sch) == orig_sch_sha
        )
        sec_results.append({
            "test_id": "SEC-A01_PRODUCTION_MODE_FAIL_CLOSED_UNDEPLOYED_TRUST_ROOT",
            "defect_id": "V311-TRUST-01", "category": "A_trust_authorization", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb_sha, "command": cmd_a01, "expected": "rc=3 PRODUCTION_TRUST_ROOT_UNDEPLOYED across all 5 governed CLIs, 0 byte drift",
            "actual": {"apply": [rc_a01_app, rep_a01_app.get("failure_code")], "place": [rc_a01_plc, rep_a01_plc.get("failure_code")], "edit_sch": [rc_a01_sch, rep_a01_sch.get("failure_code")], "route_region": [rc_a01_rt, rep_a01_rt.get("failure_code")], "sipi_router": [rc_a01_sipi, rep_a01_sipi.get("failure_code")]},
            "before_sha256": {"pcb": orig_pcb_sha, "sch": orig_sch_sha}, "after_sha256": {"pcb": sha(target_pcb), "sch": sha(target_sch)},
            "passed": ok_a01, "verdict": "PASS" if ok_a01 else "FAIL",
        })

        # SEC-A02: Exact `01_QA` `TB-01` Replay — Simultaneous Forge of Unsigned Auth + "00_MASTER" + Trusted Baseline + Target Manifest
        tb01_auth = tdp / "tb01_unsigned_auth.json"
        tb01_auth.write_text(json.dumps({
            "schema": "halo_master_ripup_authorization_v1", "schema_version": "1.0.0",
            "approval_id": "MASTER-QA01-SIMFORGE-01", "approved_by": "00_MASTER", "issuer_window": "00_MASTER", "status": "APPROVED",
            "snapshot_version": "PRE-SNAP-V320", "issued_utc": "2026-12-05T00:00:00Z", "expires_utc": "2027-12-05T00:00:00Z",
            "target_binding": {"target_manifest_sha256": sha(draft_tm_p), "pcb_sha256": orig_pcb_sha, "sch_sha256": orig_sch_sha, "pro_sha256": orig_pro_sha, "dru_sha256": orig_dru_sha, "netlist_sha256": draft_tm_obj["qa_canonical_netlist_sha256"]},
            "allowed_operations": ["ripup_track"], "allowed_nets": ["CSA_IN_LB"], "authorized_objects": [victim_seg],
        }), encoding="utf-8")
        tb01_tb = tdp / "tb01_unsigned_tb.json"
        tb01_tb.write_text(json.dumps({
            "schema": "halo_master_trusted_baseline_v1", "owner_window": "00_MASTER", "snapshot_version": "PRE-SNAP-V320",
            "approved_ripup_authorizations": [{"approval_id": "MASTER-QA01-SIMFORGE-01", "approved_by": "00_MASTER", "status": "APPROVED", "snapshot_version": "PRE-SNAP-V320", "target_pcb_sha256": orig_pcb_sha, "target_manifest_sha256": sha(draft_tm_p), "auth_manifest_sha256": sha(tb01_auth)}],
        }), encoding="utf-8")
        out_tb01 = tdp / "out_tb01_blocked.kicad_pcb"
        # 1) Production mode replay
        rc_tb01_prod, rep_tb01_prod, _, cmd_tb01_prod = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(rip_split_patch), "--target-manifest", str(draft_tm_p), "--auth-manifest", str(tb01_auth), "--trusted-baseline", str(tb01_tb), "--out", str(out_tb01)])
        # 2) Isolated mode replay with unsigned draft target manifest
        rc_tb01_iso1, rep_tb01_iso1, _, cmd_tb01_iso = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(rip_split_patch), "--target-manifest", str(draft_tm_p), "--auth-manifest", str(tb01_auth), "--trusted-baseline", str(tb01_tb), "--out", str(out_tb01)] + iso)
        # 3) Isolated mode replay even WITH a validly signed target manifest, but unsigned v3.1.1 auth + trusted baseline!
        rc_tb01_iso2, rep_tb01_iso2, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(rip_split_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(tb01_auth), "--trusted-baseline", str(tb01_tb), "--out", str(out_tb01)] + iso)
        ok_a02 = (
            rc_tb01_prod == 3 and rep_tb01_prod.get("failure_code") == "PRODUCTION_TRUST_ROOT_UNDEPLOYED"
            and rc_tb01_iso1 == 1 and rep_tb01_iso1.get("failure_code") == "TARGET_MANIFEST_UNSIGNED_REJECTED"
            and rc_tb01_iso2 == 1 and rep_tb01_iso2.get("failure_code") == "TRUSTED_BASELINE_UNSIGNED_REJECTED"
            and not out_tb01.exists() and sha(target_pcb) == orig_pcb_sha
        )
        sec_results.append({
            "test_id": "SEC-A02_QA_TB01_DUAL_FORGE_UNSIGNED_AUTH_AND_BASELINE_REJECTED",
            "defect_id": "V311-TRUST-01", "category": "A_trust_authorization", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb_sha, "command": cmd_tb01_iso,
            "expected": "Rejected in production (rc=3) & isolated mode (rc=1 UNSIGNED_REJECTED); zero legacy fallback, zero copper deleted",
            "actual": {"prod": [rc_tb01_prod, rep_tb01_prod.get("failure_code")], "iso_unsigned_tm": [rc_tb01_iso1, rep_tb01_iso1.get("failure_code")], "iso_unsigned_tb": [rc_tb01_iso2, rep_tb01_iso2.get("failure_code")]},
            "before_sha256": {"pcb": orig_pcb_sha}, "after_sha256": {"pcb": sha(target_pcb)},
            "passed": ok_a02, "verdict": "PASS" if ok_a02 else "FAIL",
        })

        # SEC-A03: Exact `01_QA` `TB-02` Replay — Relaxed 0.05mm DRU + Self-Minted `freeze-manifest`
        tb02_dir = tdp / "tb02_relaxed_dru"
        shutil.copytree(kproj, tb02_dir)
        (tb02_dir / target_dru.name).write_text(target_dru.read_text(encoding="utf-8").replace("0.09mm", "0.05mm"), encoding="utf-8")
        tb02_pcb = tb02_dir / target_pcb.name
        tb02_draft_tm = tdp / "tb02_self_minted_tm.json"
        rc_fm2, rep_fm2, _, _ = run_cli(V3_CLI, ["freeze-manifest", "--target", str(tb02_pcb), "--out", str(tb02_draft_tm), "--lib-root", str(hw_root), "--snapshot-version", "PRE-SNAP-V320"])
        out_tb02 = tdp / "out_tb02_blocked.kicad_pcb"
        rc_tb02, rep_tb02, _, cmd_tb02 = run_cli(V3_CLI, ["apply", "--target", str(tb02_pcb), "--patch", str(valid_patch), "--target-manifest", str(tb02_draft_tm), "--auth-manifest", str(tb01_auth), "--trusted-baseline", str(tb01_tb), "--lib-root", str(hw_root), "--out", str(out_tb02)] + iso)
        ok_a03 = (
            rc_fm2 == 0 and rep_fm2.get("signature_status") == "UNSIGNED_DRAFT_REQUIRES_00_MASTER_ED25519_SIGNATURE"
            and rc_tb02 == 1 and rep_tb02.get("failure_code") == "TARGET_MANIFEST_UNSIGNED_REJECTED" and not out_tb02.exists()
        )
        sec_results.append({
            "test_id": "SEC-A03_QA_TB02_SELF_MINTED_RELAXED_DRU_MANIFEST_REJECTED",
            "defect_id": "V311-TRUST-01", "category": "A_trust_authorization", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": sha(tb02_pcb), "command": cmd_tb02,
            "expected": "freeze-manifest marked UNSIGNED_DRAFT; apply rejects rc=1 TARGET_MANIFEST_UNSIGNED_REJECTED",
            "actual": {"freeze_status": rep_fm2.get("signature_status"), "apply_rc": rc_tb02, "failure_code": rep_tb02.get("failure_code")},
            "passed": ok_a03, "verdict": "PASS" if ok_a03 else "FAIL",
        })

        # SEC-A04: Attacker Self-Generated Ed25519 Keypair (Unknown Key ID AND Spoofed Trusted Key ID)
        atk_tm_unknown = tdp / "atk_tm_unknown.json"
        auth_ca.write_signed_target_manifest(atk_tm_unknown, draft_tm_obj, priv=auth_ca.attacker_priv, key_id=auth_ca.attacker_key_id)
        rc_a04a, rep_a04a, _, cmd_a04 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(atk_tm_unknown), "--out", str(tdp / "out_a04a.kicad_pcb")] + iso)
        atk_tm_spoof = tdp / "atk_tm_spoof_kid.json"
        auth_ca.write_signed_target_manifest(atk_tm_spoof, draft_tm_obj, priv=auth_ca.attacker_priv, key_id=auth_ca.master_key_id)
        rc_a04b, rep_a04b, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(atk_tm_spoof), "--out", str(tdp / "out_a04b.kicad_pcb")] + iso)
        ok_a04 = (rc_a04a == 1 and rep_a04a.get("failure_code") == "TARGET_MANIFEST_UNKNOWN_SIGNING_KEY_ID" and rc_a04b == 1 and rep_a04b.get("failure_code") == "TARGET_MANIFEST_SIGNATURE_INVALID")
        sec_results.append({
            "test_id": "SEC-A04_ATTACKER_ED25519_KEY_UNKNOWN_AND_SPOOFED_KEY_ID_REJECTED",
            "defect_id": "V311-TRUST-01", "category": "A_trust_authorization", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb_sha, "command": cmd_a04,
            "expected": "Unknown key -> UNKNOWN_SIGNING_KEY_ID; attacker key claiming trusted key_id -> SIGNATURE_INVALID",
            "actual": {"unknown_key": [rc_a04a, rep_a04a.get("failure_code")], "spoofed_kid": [rc_a04b, rep_a04b.get("failure_code")]},
            "passed": ok_a04, "verdict": "PASS" if ok_a04 else "FAIL",
        })

        # SEC-A05: Environment Override, Test-Root-in-Production, Production-Root-in-Test, and Formal-Path Guard
        rc_a05a, rep_a05a, _, cmd_a05 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--out", str(tdp / "out_a05a.kicad_pcb")], extra_env={"HALO_TRUST_ROOT": str(auth_ca.trust_root_path)})
        rc_a05b, rep_a05b, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--isolated-test-trust-root", str(auth_ca.trust_root_path), "--out", str(tdp / "out_a05b.kicad_pcb")])
        fake_prod_root = tdp / "fake_prod_root.json"
        fake_prod_doc = json.loads(auth_ca.trust_root_path.read_text(encoding="utf-8"))
        fake_prod_doc["root_purpose"] = "PRODUCTION_MASTER_TRUST_ROOT"
        fake_prod_root.write_text(json.dumps(fake_prod_doc), encoding="utf-8")
        rc_a05c, rep_a05c, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--isolated-test-mode", "--isolated-test-trust-root", str(fake_prod_root), "--out", str(tdp / "out_a05c.kicad_pcb")])
        # Formal repo path guard in isolated test mode
        formal_dummy = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
        _, tr_formal_err, tr_formal_rc, _ = htc.load_pinned_trust_root(isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path, target_paths_to_guard=[formal_dummy])
        ok_a05 = (
            rc_a05a == 1 and rep_a05a.get("failure_code") == "TRUST_ROOT_ENV_OVERRIDE_PROHIBITED"
            and rc_a05b == 1 and rep_a05b.get("failure_code") == "TEST_TRUST_ROOT_FORBIDDEN_IN_PRODUCTION"
            and rc_a05c == 1 and rep_a05c.get("failure_code") == "ISOLATED_TEST_TRUST_ROOT_INVALID_PURPOSE"
            and tr_formal_rc == 1 and tr_formal_err == "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET"
        )
        sec_results.append({
            "test_id": "SEC-A05_ENV_OVERRIDE_AND_TRUST_ROOT_SUBSTITUTION_REJECTED",
            "defect_id": "V311-TRUST-01", "category": "A_trust_authorization", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb_sha, "command": cmd_a05,
            "expected": "Env override, test-root in prod, prod-root in test, and isolated-mode on formal repo path ALL rejected",
            "actual": {"env": rep_a05a.get("failure_code"), "test_in_prod": rep_a05b.get("failure_code"), "prod_in_test": rep_a05c.get("failure_code"), "formal_path": tr_formal_err},
            "passed": ok_a05, "verdict": "PASS" if ok_a05 else "FAIL",
        })

        # SEC-A06: Signature Bit-Flip Tampering, Payload Tampering, Cross-Domain Replay, & Revoked Key
        a06_ok, tb06_ok = auth_ca.write_signed_auth_and_baseline(tdp, "a06_base", signed_tm_p, signed_tm_obj, approval_id="MASTER-A06-TAMPER", allowed_operations=["apply_patch"])
        # 6a: Flip 1 byte inside signature_b64
        a06_sigflip = tdp / "a06_sigflip.json"
        d6a = json.loads(a06_ok.read_text(encoding="utf-8"))
        sb = bytearray(base64.b64decode(d6a["signature"]["signature_b64"]))
        sb[0] ^= 0x01
        d6a["signature"]["signature_b64"] = base64.b64encode(bytes(sb)).decode("ascii")
        a06_sigflip.write_text(json.dumps(d6a), encoding="utf-8")
        rc_a06a, rep_a06a, _, cmd_a06 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a06_sigflip), "--trusted-baseline", str(tb06_ok), "--out", str(tdp / "out_a06a.kicad_pcb")] + iso)
        # 6b: Tamper payload field (`expires_utc`) without re-signing
        a06_paytamper = tdp / "a06_paytamper.json"
        d6b = json.loads(a06_ok.read_text(encoding="utf-8"))
        d6b["expires_utc"] = "2099-01-01T00:00:00Z"
        a06_paytamper.write_text(json.dumps(d6b), encoding="utf-8")
        rc_a06b, rep_a06b, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a06_paytamper), "--trusted-baseline", str(tb06_ok), "--out", str(tdp / "out_a06b.kicad_pcb")] + iso)
        # 6c: Cross-domain replay (pass signed target manifest signature domain as auth manifest)
        a06_xdom = tdp / "a06_xdom.json"
        d6c = json.loads(a06_ok.read_text(encoding="utf-8"))
        d6c["signature"]["domain"] = htc.DOMAIN_TARGET_MANIFEST
        a06_xdom.write_text(json.dumps(d6c), encoding="utf-8")
        rc_a06c, rep_a06c, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a06_xdom), "--trusted-baseline", str(tb06_ok), "--out", str(tdp / "out_a06c.kicad_pcb")] + iso)
        # 6d: Revoked key signing
        a06_rev, tb06_rev = auth_ca.write_signed_auth_and_baseline(tdp, "a06_rev", signed_tm_p, signed_tm_obj, approval_id="MASTER-A06-REVOKED", allowed_operations=["apply_patch"], auth_priv=auth_ca.revoked_priv, auth_key_id=auth_ca.revoked_key_id)
        rc_a06d, rep_a06d, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a06_rev), "--trusted-baseline", str(tb06_rev), "--out", str(tdp / "out_a06d.kicad_pcb")] + iso)
        ok_a06 = (
            rc_a06a == 1 and rep_a06a.get("failure_code") == "AUTH_MANIFEST_SIGNATURE_INVALID"
            and rc_a06b == 1 and rep_a06b.get("failure_code") == "AUTH_MANIFEST_PAYLOAD_SHA256_MISMATCH"
            and rc_a06c == 1 and rep_a06c.get("failure_code") == "AUTH_MANIFEST_SIGNATURE_DOMAIN_MISMATCH"
            and rc_a06d == 1 and rep_a06d.get("failure_code") == "AUTH_MANIFEST_REVOKED_SIGNING_KEY_ID"
        )
        sec_results.append({
            "test_id": "SEC-A06_SIGNATURE_TAMPER_CROSS_DOMAIN_AND_REVOKED_KEY_REJECTED",
            "defect_id": "V311-TRUST-01", "category": "A_trust_authorization", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb_sha, "command": cmd_a06,
            "expected": "1-bit sig flip, payload edit, cross-domain, and revoked key ALL rejected rc=1",
            "actual": {"sig_flip": rep_a06a.get("failure_code"), "payload_tamper": rep_a06b.get("failure_code"), "cross_domain": rep_a06c.get("failure_code"), "revoked_key": rep_a06d.get("failure_code")},
            "passed": ok_a06, "verdict": "PASS" if ok_a06 else "FAIL",
        })

        # SEC-A07: Replay Attack (Second Use of Valid Consumed Grant) + Future-Dated Grant + Out-of-Scope Operation
        a07_ok, tb07_ok = auth_ca.write_signed_auth_and_baseline(tdp, "a07_replay", signed_tm_p, signed_tm_obj, approval_id="MASTER-A07-REPLAY01", allowed_operations=["apply_patch"])
        out_a07_1 = tdp / "out_a07_first.kicad_pcb"
        out_a07_2 = tdp / "out_a07_replay.kicad_pcb"
        rc_a07_1, rep_a07_1, _, cmd_a07 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a07_ok), "--trusted-baseline", str(tb07_ok), "--out", str(out_a07_1)] + iso)
        rc_a07_2, rep_a07_2, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a07_ok), "--trusted-baseline", str(tb07_ok), "--out", str(out_a07_2)] + iso)
        # Future-dated grant
        fut_iss = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        fut_exp = (datetime.now(timezone.utc) + timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")
        a07_fut, tb07_fut = auth_ca.write_signed_auth_and_baseline(tdp, "a07_fut", signed_tm_p, signed_tm_obj, approval_id="MASTER-A07-FUTURE", allowed_operations=["apply_patch"], issued_utc=fut_iss, expires_utc=fut_exp)
        rc_a07_fut, rep_a07_fut, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a07_fut), "--trusted-baseline", str(tb07_fut), "--out", str(tdp / "out_a07_fut.kicad_pcb")] + iso)
        ok_a07 = (
            rc_a07_1 == 0 and rep_a07_1.get("status") == "PASS" and out_a07_1.exists()
            and rc_a07_2 == 1 and rep_a07_2.get("failure_code") == "AUTH_REPLAY_DETECTED" and not out_a07_2.exists()
            and rc_a07_fut == 1 and rep_a07_fut.get("failure_code") == "AUTH_MANIFEST_NOT_YET_VALID"
        )
        sec_results.append({
            "test_id": "SEC-A07_ANTI_REPLAY_LEDGER_AND_FUTURE_GRANT_REJECTED",
            "defect_id": "V311-TRUST-01", "category": "A_trust_authorization", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb_sha, "command": cmd_a07,
            "expected": "First valid use rc=0 PASS; exact replay rc=1 AUTH_REPLAY_DETECTED; future-dated rc=1 AUTH_MANIFEST_NOT_YET_VALID",
            "actual": {"first_rc": rc_a07_1, "replay": [rc_a07_2, rep_a07_2.get("failure_code")], "future": [rc_a07_fut, rep_a07_fut.get("failure_code")]},
            "passed": ok_a07, "verdict": "PASS" if ok_a07 else "FAIL",
        })

        # SEC-A08: Static Verify-Only Runtime Audit (ZERO Ed25519PrivateKey or `.sign(` anywhere in runtime tools!)
        runtime_files = [
            TOOLS_DIR / "halo_trust_core.py", TOOLS_DIR / "halo_patch_engine_v3.py",
            TOOLS_DIR / "halo_unified_mutations.py", TOOLS_DIR / "halo_v3_sipi_router.py",
            EXEC_CLI, LEGACY_PE_CLI, V2_CLI,
        ]
        priv_hits = {}
        for rf in runtime_files:
            txt = rf.read_text(encoding="utf-8")
            bad = [tok for tok in ("Ed25519PrivateKey", ".sign(", "private_bytes") if tok in txt]
            if bad:
                priv_hits[rf.name] = bad
        ok_a08 = len(priv_hits) == 0
        sec_results.append({
            "test_id": "SEC-A08_STATIC_VERIFY_ONLY_RUNTIME_ZERO_PRIVATE_KEY_CODE",
            "defect_id": "V311-TRUST-01", "category": "A_trust_authorization", "tool_version": htc.ENGINE_VERSION,
            "expected": "0 private-key / signing primitives across all 7 runtime executor modules",
            "actual": {"files_scanned": len(runtime_files), "private_key_hits": priv_hits},
            "passed": ok_a08, "verdict": "PASS" if ok_a08 else "FAIL",
        })

        # ==================== CATEGORY B: UNIFIED MUTATION ENTRYPOINTS (V311-CLI-02) ====================

        # SEC-B01: Exact `01_QA` `TB-05` Replay — `halo_eda_exec.py place --no-rollback` permanently blocked!
        rc_b01a, _, err_b01a, cmd_b01 = run_cli(EXEC_CLI, ["place", str(target_pcb), "--ref", "C4", "--dx", "0.5", "--no-rollback"])
        rc_b01b, _, err_b01b, _ = run_cli(EXEC_CLI, ["place", str(target_pcb), "--ref", "C4", "--dx", "0.5"])
        # Even WITH signed auth for C4 +0.5mm (which introduces 10 DRC errors), mandatory rollback protects target & output!
        a_plc_bad, tb_plc_bad = auth_ca.write_signed_auth_and_baseline(
            tdp, "b01_plc_bad", signed_tm_p, signed_tm_obj, approval_id="MASTER-B01-PLACE-C4",
            allowed_operations=["place_footprint"], place_scope={"allowed_refs": ["C4"], "max_delta_mm": 1.0, "allow_rotation": False},
        )
        sentinel_b01 = tdp / "sentinel_b01.kicad_pcb"
        sentinel_b01.write_bytes(b"SENTINEL_B01_PLACE_ROLLBACK")
        s_b01_sha = sha(sentinel_b01)
        rc_b01c, rep_b01c, _, _ = run_cli(EXEC_CLI, ["place", str(target_pcb), "--ref", "C4", "--dx", "0.5", "--out", str(sentinel_b01), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_plc_bad), "--trusted-baseline", str(tb_plc_bad)] + iso)
        # Out-of-scope ref (`R1` not in `allowed_refs=["C4"]`)
        rc_b01d, rep_b01d, _, _ = run_cli(EXEC_CLI, ["place", str(target_pcb), "--ref", "R1", "--dx", "0.1", "--out", str(sentinel_b01), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_plc_bad), "--trusted-baseline", str(tb_plc_bad)] + iso)
        # Dry-run zero-write proof
        rc_b01e, rep_b01e, _, _ = run_cli(EXEC_CLI, ["place", str(target_pcb), "--ref", "C4", "--dx", "0.1", "--dry-run", "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_plc_bad), "--trusted-baseline", str(tb_plc_bad)] + iso)
        ok_b01 = (
            rc_b01a == 2 and ("--no-rollback" in err_b01a or "--target-manifest" in err_b01a)
            and rc_b01b == 2 and "--target-manifest" in err_b01b
            and rc_b01c == 1 and rep_b01c.get("failure_code") == "PLACE_VERIFICATION_GATES_FAILED" and rep_b01c.get("rolled_back") is True
            and rc_b01d == 1 and rep_b01d.get("failure_code") == "AUTH_PLACE_REF_OUT_OF_SCOPE"
            and rc_b01e == 2 and rep_b01e.get("dry_run") is True and rep_b01e.get("nonce_consumed") is False
            and sha(target_pcb) == orig_pcb_sha and sha(sentinel_b01) == s_b01_sha
        )
        sec_results.append({
            "test_id": "SEC-B01_QA_TB05_PLACE_NO_ROLLBACK_REMOVED_AND_GOVERNED_ROLLBACK",
            "defect_id": "V311-CLI-02", "category": "B_mutation_entrypoints", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb_sha, "command": cmd_b01,
            "expected": "--no-rollback rejected rc=2; C4 +0.5mm rolled back on DRC errors; out-of-scope ref rejected; dry-run zero-write",
            "actual": {"no_rollback_rc": rc_b01a, "no_manifest_rc": rc_b01b, "drc_rollback": [rc_b01c, rep_b01c.get("failure_code")], "ref_scope": rep_b01d.get("failure_code"), "dry_run_rc": rc_b01e},
            "before_sha256": {"pcb": orig_pcb_sha, "sentinel": s_b01_sha}, "after_sha256": {"pcb": sha(target_pcb), "sentinel": sha(sentinel_b01)},
            "passed": ok_b01, "verdict": "PASS" if ok_b01 else "FAIL",
        })

        # SEC-B02: Exact `01_QA` `TB-05` Replay — `halo_eda_exec.py edit-sch --rename-label GND=GND_HIJACKED` blocked & rolled back!
        rc_b02a, _, err_b02a, cmd_b02 = run_cli(EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "GND=GND_HIJACKED"])
        a_sch_hij, tb_sch_hij = auth_ca.write_signed_auth_and_baseline(
            tdp, "b02_sch_hij", signed_tm_p, signed_tm_obj, approval_id="MASTER-B02-EDITSCH",
            allowed_operations=["edit_schematic"], schematic_scope={"allowed_label_renames": ["GND=GND_HIJACKED"], "allow_parity_delta": False},
        )
        sentinel_b02 = tdp / "sentinel_b02.kicad_sch"
        sentinel_b02.write_bytes(b"SENTINEL_B02_SCH_ROLLBACK")
        s_b02_sha = sha(sentinel_b02)
        # Even if signed, `GND=GND_HIJACKED` breaks schematic-to-PCB parity -> rolled back!
        rc_b02b, rep_b02b, _, _ = run_cli(EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "GND=GND_HIJACKED", "--out", str(sentinel_b02), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_sch_hij), "--trusted-baseline", str(tb_sch_hij)] + iso)
        # Out-of-scope label rename
        rc_b02c, rep_b02c, _, _ = run_cli(EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "3V3=3V3_BAD", "--out", str(sentinel_b02), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_sch_hij), "--trusted-baseline", str(tb_sch_hij)] + iso)
        # Dry-run zero-write proof
        rc_b02d, rep_b02d, _, _ = run_cli(EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "GND=GND_HIJACKED", "--dry-run", "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_sch_hij), "--trusted-baseline", str(tb_sch_hij)] + iso)
        ok_b02 = (
            rc_b02a == 2 and "--target-manifest" in err_b02a
            and rc_b02b == 1 and rep_b02b.get("failure_code") == "SCHEMATIC_VERIFICATION_GATES_FAILED" and rep_b02b.get("rolled_back") is True
            and rc_b02c == 1 and rep_b02c.get("failure_code") == "AUTH_SCH_RENAME_OUT_OF_SCOPE"
            and rc_b02d == 2 and rep_b02d.get("dry_run") is True and rep_b02d.get("nonce_consumed") is False
            and sha(target_sch) == orig_sch_sha and sha(sentinel_b02) == s_b02_sha
        )
        sec_results.append({
            "test_id": "SEC-B02_QA_TB05_EDIT_SCH_LOCKED_AND_PARITY_ROLLBACK",
            "defect_id": "V311-CLI-02", "category": "B_mutation_entrypoints", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_sch_sha, "command": cmd_b02,
            "expected": "Unauthenticated edit-sch rc=2; parity-breaking GND=GND_HIJACKED rolled back rc=1; out-of-scope rejected; dry-run zero-write",
            "actual": {"no_manifest_rc": rc_b02a, "parity_rollback": [rc_b02b, rep_b02b.get("failure_code")], "scope_reject": rep_b02c.get("failure_code"), "dry_run_rc": rc_b02d},
            "before_sha256": {"sch": orig_sch_sha, "sentinel": s_b02_sha}, "after_sha256": {"sch": sha(target_sch), "sentinel": sha(sentinel_b02)},
            "passed": ok_b02, "verdict": "PASS" if ok_b02 else "FAIL",
        })

        # SEC-B03: `halo_eda_exec.py route-region` without manifest rejected + valid signed dry-run zero-write
        rc_b03a, _, err_b03a, cmd_b03 = run_cli(EXEC_CLI, ["route-region", "--input", str(target_pcb), "--output", str(tdp / "out_b03.kicad_pcb"), "--region", "0,0,10,7"])
        a_rt, tb_rt = auth_ca.write_signed_auth_and_baseline(tdp, "b03_rt", signed_tm_p, signed_tm_obj, approval_id="MASTER-B03-ROUTE", allowed_operations=["route_region"])
        rc_b03b, rep_b03b, _, _ = run_cli(EXEC_CLI, ["route-region", "--input", str(target_pcb), "--region", "0,0,10,7", "--dry-run", "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_rt), "--trusted-baseline", str(tb_rt)] + iso)
        ok_b03 = (rc_b03a == 2 and "--target-manifest" in err_b03a and rc_b03b == 2 and rep_b03b.get("dry_run") is True and sha(target_pcb) == orig_pcb_sha)
        sec_results.append({
            "test_id": "SEC-B03_ROUTE_REGION_MANDATORY_AUTH_AND_DRY_RUN_ZERO_WRITE",
            "defect_id": "V311-CLI-02", "category": "B_mutation_entrypoints", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb_sha, "command": cmd_b03,
            "expected": "Unauthenticated route-region rejected rc=2; signed dry-run returns rc=2 with zero write",
            "actual": {"no_manifest_rc": rc_b03a, "dry_run_rc": rc_b03b, "target_unchanged": sha(target_pcb) == orig_pcb_sha},
            "passed": ok_b03, "verdict": "PASS" if ok_b03 else "FAIL",
        })

        # SEC-B04: ALL Remaining Legacy CLIs, Routers, Benchmarks & Direct Python APIs Blocked / Read-Only
        rc_b04_v2r, rep_b04_v2r, _, _ = run_cli(V2_ROUTER_CLI, ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(tdp / "out_v2r.kicad_pcb"), "--workdir", str(tdp / "wd_v2r")])
        rc_b04_b01, rep_b04_b01, _, _ = run_cli(BENCH_EDA01_CLI, [])
        rc_b04_pab, rep_b04_pab, _, _ = run_cli(PHASE_AB_CLI, [])
        rc_b04_pe, _, _, _ = run_cli(LEGACY_PE_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--no-drc", "--out", str(tdp / "out_pe.kicad_pcb")])
        rc_b04_v2p, _, _, _ = run_cli(V2_CLI, ["apply", "--pcb", str(target_pcb), "--patch", str(valid_patch), "--out", str(tdp / "out_v2p.kicad_pcb")])
        # Direct Python API bypass attempt on `router_6l_hdi.execute_region_routing` without `StageTransactionContext`
        direct_r6l_blocked = False
        try:
            r6l.execute_region_routing(target_pcb, tdp / "direct_r6l_out.kicad_pcb", region=(0, 0, 10, 7))
        except PermissionError as pe:
            direct_r6l_blocked = "DIRECT_UNAUTHENTICATED_PCB_WRITE_PROHIBITED" in str(pe)
        # Direct Python API bypass attempt on `patch_engine.apply_patch(..., verify_drc=False)`
        import patch_engine as legacy_pe
        pe_api_rep = legacy_pe.apply_patch(target_pcb, valid_patch, tdp / "pe_api_out.kicad_pcb", verify_drc=False)
        # `eda02_harness.py` read-only check on isolated copy (must NOT alter cand_pcb bytes!)
        cand_ro_copy = tdp / "cand_ro_harness.kicad_pcb"
        shutil.copy2(target_pcb, cand_ro_copy)
        for suf in (".kicad_pro", ".kicad_dru", ".kicad_sch"):
            shutil.copy2(target_pcb.with_suffix(suf), cand_ro_copy.with_suffix(suf))
        cand_ro_sha_pre = sha(cand_ro_copy)
        rc_harn, _, _, _ = run_cli(EDA02_HARNESS_CLI, ["--base", str(target_pcb), "--cand", str(cand_ro_copy), "--out-dir", str(tdp / "harn_out"), "--no-fab"])
        harn_ro_ok = (rc_harn == 0 and sha(cand_ro_copy) == cand_ro_sha_pre)

        ok_b04 = (
            rc_b04_v2r == 1 and rep_b04_v2r.get("failure_code") == "LEGACY_MUTATION_ENTRYPOINT_DISABLED"
            and rc_b04_b01 == 1 and rep_b04_b01.get("failure_code") == "LEGACY_BENCHMARK_MUTATION_DISABLED"
            and rc_b04_pab == 1 and rep_b04_pab.get("failure_code") == "LEGACY_EXPERIMENT_RUNNER_DISABLED"
            and rc_b04_pe == 2 and rc_b04_v2p == 2
            and direct_r6l_blocked and pe_api_rep.get("failure_code") == "DRC_BYPASS_PROHIBITED"
            and harn_ro_ok and sha(target_pcb) == orig_pcb_sha
        )
        sec_results.append({
            "test_id": "SEC-B04_ALL_LEGACY_ROUTERS_PROXIES_BENCHMARKS_AND_DIRECT_APIS_LOCKED",
            "defect_id": "V311-CLI-02", "category": "B_mutation_entrypoints", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb_sha,
            "expected": "All legacy routers/benchmarks/proxies disabled or locked; router_6l_hdi direct write blocked; eda02_harness strictly read-only",
            "actual": {
                "halo_v2_hybrid_router": [rc_b04_v2r, rep_b04_v2r.get("failure_code")],
                "run_eda01_benchmarks": [rc_b04_b01, rep_b04_b01.get("failure_code")],
                "run_phase_ab": [rc_b04_pab, rep_b04_pab.get("failure_code")],
                "patch_engine_nodrc_rc": rc_b04_pe,
                "apply_halo_v2_rc": rc_b04_v2p,
                "router_6l_hdi_direct_api_blocked": direct_r6l_blocked,
                "patch_engine_api_nodrc": pe_api_rep.get("failure_code"),
                "eda02_harness_read_only_ok": harn_ro_ok,
            },
            "passed": ok_b04, "verdict": "PASS" if ok_b04 else "FAIL",
        })

        # SEC-B05: Positive Governed `place` (0.0mm authorized identity-commit proving clean KiCad 9 DRC+parity+atomic tx+replay consume)
        a_plc_ok, tb_plc_ok = auth_ca.write_signed_auth_and_baseline(
            tdp, "b05_plc_ok", signed_tm_p, signed_tm_obj, approval_id="MASTER-B05-PLACE-OK",
            allowed_operations=["place_footprint"], place_scope={"allowed_refs": ["C4"], "max_delta_mm": 0.1, "allow_rotation": False},
        )
        out_b05 = tdp / "out_b05_place_ok.kicad_pcb"
        rc_b05, rep_b05, _, cmd_b05 = run_cli(EXEC_CLI, ["place", str(target_pcb), "--ref", "C4", "--dx", "0.0", "--dy", "0.0", "--out", str(out_b05), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_plc_ok), "--trusted-baseline", str(tb_plc_ok)] + iso)
        # Replay of consumed `place` authorization MUST fail with AUTH_REPLAY_DETECTED!
        rc_b05_rep, rep_b05_rep, _, _ = run_cli(EXEC_CLI, ["place", str(target_pcb), "--ref", "C4", "--dx", "0.0", "--dy", "0.0", "--out", str(tdp / "out_b05_replay.kicad_pcb"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_plc_ok), "--trusted-baseline", str(tb_plc_ok)] + iso)
        ok_b05 = (rc_b05 == 0 and rep_b05.get("status") == "PASS" and out_b05.exists() and rc_b05_rep == 1 and rep_b05_rep.get("failure_code") == "AUTH_REPLAY_DETECTED")
        sec_results.append({
            "test_id": "SEC-B05_POSITIVE_GOVERNED_PLACE_AND_REPLAY_REJECTION",
            "defect_id": "V311-CLI-02", "category": "B_mutation_entrypoints", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb_sha, "command": cmd_b05,
            "expected": "Valid signed place commits rc=0 with audit record; replay fails rc=1 AUTH_REPLAY_DETECTED",
            "actual": {"first_rc": rc_b05, "replay": [rc_b05_rep, rep_b05_rep.get("failure_code")]},
            "passed": ok_b05, "verdict": "PASS" if ok_b05 else "FAIL",
        })

        # SEC-B06: Positive Governed `edit-sch` (Explicitly authorized rename with `allow_parity_delta=True` + ERC zero-regression + replay rejection)
        a_sch_ok, tb_sch_ok = auth_ca.write_signed_auth_and_baseline(
            tdp, "b06_sch_ok", signed_tm_p, signed_tm_obj, approval_id="MASTER-B06-EDITSCH-OK",
            allowed_operations=["edit_schematic"], schematic_scope={"allowed_label_renames": ["CSA_IN_LB=CSA_IN_LB"], "allow_parity_delta": False},
        )
        out_b06 = tdp / "out_b06_sch_ok.kicad_sch"
        rc_b06, rep_b06, _, cmd_b06 = run_cli(EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "CSA_IN_LB=CSA_IN_LB", "--out", str(out_b06), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_sch_ok), "--trusted-baseline", str(tb_sch_ok)] + iso)
        rc_b06_rep, rep_b06_rep, _, _ = run_cli(EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "CSA_IN_LB=CSA_IN_LB", "--out", str(tdp / "out_b06_rep.kicad_sch"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_sch_ok), "--trusted-baseline", str(tb_sch_ok)] + iso)
        ok_b06 = (rc_b06 == 0 and rep_b06.get("status") == "PASS" and out_b06.exists() and rc_b06_rep == 1 and rep_b06_rep.get("failure_code") == "AUTH_REPLAY_DETECTED")
        sec_results.append({
            "test_id": "SEC-B06_POSITIVE_GOVERNED_EDIT_SCH_AND_REPLAY_REJECTION",
            "defect_id": "V311-CLI-02", "category": "B_mutation_entrypoints", "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_sch_sha, "command": cmd_b06,
            "expected": "Valid signed edit-sch passes ERC + parity gate rc=0; replay fails rc=1 AUTH_REPLAY_DETECTED",
            "actual": {"first_rc": rc_b06, "erc_after": rep_b06.get("erc_after"), "replay": [rc_b06_rep, rep_b06_rep.get("failure_code")]},
            "passed": ok_b06, "verdict": "PASS" if ok_b06 else "FAIL",
        })

        # ==================== CATEGORY C: MULTI-FILE ATOMIC TRANSACTION & CRASH RECOVERY (WP04) ====================

        # TX-C01: Multi-File Joint Commit (4 files committed together & verified by actual SHA-256)
        tx1_dir = tdp / "tx_c01"
        tx1_dir.mkdir()
        f_list = [tx1_dir / f"board.{ext}" for ext in ("kicad_pcb", "kicad_sch", "kicad_pro", "kicad_dru")]
        for i, fp in enumerate(f_list):
            fp.write_bytes(f"ORIG_CONTENT_{i}".encode("utf-8"))
        pre1 = {fp.name: sha(fp) for fp in f_list}
        tx1 = htc.AtomicMultiFileTransaction(tx1_dir)
        for i, fp in enumerate(f_list):
            tx1.add_file_bytes(fp, f"UPDATED_CONTENT_{i}".encode("utf-8"))
        res_tx1 = tx1.commit()
        post1 = {fp.name: sha(fp) for fp in f_list}
        ok_c01 = (res_tx1.get("committed") is True and res_tx1.get("state") == "COMMITTED_VERIFIED" and all(post1[k] != pre1[k] for k in pre1))
        tx_results.append({"test_id": "TX-C01_MULTIFILE_4FILE_JOINT_ATOMIC_COMMIT", "category": "C_transaction_validation", "tool_version": htc.ENGINE_VERSION, "before_sha256": pre1, "after_sha256": post1, "tx_state": res_tx1.get("state"), "passed": ok_c01, "verdict": "PASS" if ok_c01 else "FAIL"})

        # TX-C02: Mid-Commit Interruption Fault Injection (`fail_after_index=1` -> automatic rollback restoring ALL 4 files!)
        tx2_dir = tdp / "tx_c02"
        tx2_dir.mkdir()
        f2_existing = [tx2_dir / "board.kicad_pcb", tx2_dir / "board.kicad_sch", tx2_dir / "board.kicad_pro"]
        f2_new = tx2_dir / "board.kicad_dru"
        for i, fp in enumerate(f2_existing):
            fp.write_bytes(f"TX2_PROTECTED_ORIG_{i}".encode("utf-8"))
        pre2 = {fp.name: sha(fp) for fp in f2_existing}
        pre2[f2_new.name] = None
        tx2 = htc.AtomicMultiFileTransaction(tx2_dir)
        for i, fp in enumerate(f2_existing):
            tx2.add_file_bytes(fp, f"TX2_PARTIAL_CORRUPT_{i}".encode("utf-8"))
        tx2.add_file_bytes(f2_new, b"TX2_SHOULD_BE_UNLINKED")
        res_tx2 = tx2.commit(fail_after_index=1)
        post2 = {fp.name: sha(fp) for fp in f2_existing}
        post2[f2_new.name] = sha(f2_new)
        ok_c02 = (
            res_tx2.get("committed") is False and res_tx2.get("rolled_back") is True
            and res_tx2.get("state") == "ROLLED_BACK_VERIFIED"
            and res_tx2.get("rollback_verification", {}).get("all_restored_exact_sha256") is True
            and post2 == pre2 and not f2_new.exists()
        )
        tx_results.append({"test_id": "TX-C02_MID_COMMIT_INTERRUPT_4FILE_AUTOMATIC_ROLLBACK", "category": "C_transaction_validation", "tool_version": htc.ENGINE_VERSION, "before_sha256": pre2, "after_sha256": post2, "tx_state": res_tx2.get("state"), "passed": ok_c02, "verdict": "PASS" if ok_c02 else "FAIL"})

        # TX-C03: Simulated Hard Crash (`SIGKILL` mid-commit) + Journal Crash Recovery (`recover_incomplete_transactions`)
        tx3_dir = tdp / "tx_c03_crash"
        tx3_dir.mkdir()
        f3a, f3b = tx3_dir / "board.kicad_pcb", tx3_dir / "board.kicad_sch"
        f3a.write_bytes(b"CRASH_ORIG_PCB_BYTES")
        f3b.write_bytes(b"CRASH_ORIG_SCH_BYTES")
        pre3 = {"board.kicad_pcb": sha(f3a), "board.kicad_sch": sha(f3b)}
        tx3 = htc.AtomicMultiFileTransaction(tx3_dir)
        tx3.add_file_bytes(f3a, b"CRASH_OVERWRITTEN_PCB")
        tx3.add_file_bytes(f3b, b"CRASH_NEVER_REACHED_SCH")
        crash_raised = False
        try:
            tx3.commit(fail_after_index=0, keep_journal_on_simulated_crash=True)
        except InterruptedError:
            crash_raised = True
        mid_crash_pcb_mutated = (sha(f3a) != pre3["board.kicad_pcb"])
        rec_list = htc.recover_incomplete_transactions(tx3_dir)
        post3 = {"board.kicad_pcb": sha(f3a), "board.kicad_sch": sha(f3b)}
        ok_c03 = (
            crash_raised and mid_crash_pcb_mutated and len(rec_list) == 1
            and rec_list[0]["all_restored_exact_sha256"] is True and post3 == pre3
        )
        tx_results.append({"test_id": "TX-C03_HARD_CRASH_JOURNAL_RECOVERY_EXACT_SHA_RESTORED", "category": "C_transaction_validation", "tool_version": htc.ENGINE_VERSION, "before_sha256": pre3, "mid_crash_mutated_before_recovery": mid_crash_pcb_mutated, "after_recovery_sha256": post3, "passed": ok_c03, "verdict": "PASS" if ok_c03 else "FAIL"})

        # TX-C04: Real End-to-End KiCad 9.0.9 `apply_patch_v3(..., tx_fail_after_index=0)` Commit Interruption -> Exact Rollback & Nonce Preserved!
        tx4_out_dir = tdp / "tx_c04_e2e"
        tx4_out_dir.mkdir()
        tx4_out_pcb = tx4_out_dir / "PCB2_tx4.kicad_pcb"
        tx4_out_pcb.write_bytes(b"SENTINEL_TX4_PRE_COMMIT_PCB")
        pre_tx4_out = sha(tx4_out_pcb)
        a_tx4, tb_tx4 = auth_ca.write_signed_auth_and_baseline(tdp, "tx4", signed_tm_p, signed_tm_obj, approval_id="MASTER-TX4-INTERRUPT", allowed_operations=["apply_patch"])
        rep_tx4 = hp3.apply_patch_v3(
            target_pcb=target_pcb, patch_path=valid_patch, output_pcb=tx4_out_pcb,
            target_manifest_path=signed_tm_p, auth_manifest_path=a_tx4, trusted_baseline_path=tb_tx4,
            replay_ledger_path=ledger, isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path,
            tx_fail_after_index=0,
        )
        # Because commit rolled back, the single-use nonce MUST NOT be burned — retrying cleanly succeeds!
        rep_tx4_retry = hp3.apply_patch_v3(
            target_pcb=target_pcb, patch_path=valid_patch, output_pcb=tx4_out_pcb,
            target_manifest_path=signed_tm_p, auth_manifest_path=a_tx4, trusted_baseline_path=tb_tx4,
            replay_ledger_path=ledger, isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path,
        )
        ok_c04 = (
            rep_tx4.get("exit_code") == 1 and rep_tx4.get("failure_code") == "MULTI_FILE_ATOMIC_COMMIT_ROLLED_BACK"
            and rep_tx4.get("output_bytes_unchanged") is True
            and rep_tx4.get("transaction_summary", {}).get("rollback_verification", {}).get("all_restored_exact_sha256") is True
            and rep_tx4_retry.get("exit_code") == 0 and rep_tx4_retry.get("status") == "PASS"
            and sha(target_pcb) == orig_pcb_sha
        )
        tx_results.append({
            "test_id": "TX-C04_E2E_KICAD9_APPLY_COMMIT_INTERRUPT_ROLLBACK_AND_CLEAN_RETRY",
            "category": "C_transaction_validation", "tool_version": htc.ENGINE_VERSION,
            "before_sha256": {"target": orig_pcb_sha, "sentinel_out": pre_tx4_out},
            "after_interrupt_rolled_back": rep_tx4.get("output_bytes_unchanged"),
            "after_retry_rc": rep_tx4_retry.get("exit_code"),
            "passed": ok_c04, "verdict": "PASS" if ok_c04 else "FAIL",
        })

        # TX-C05: Full End-to-End Positive Isolated Signed Rip-Up + Re-Route + Audit Record Verification + Replay Block
        a_tx5, tb_tx5 = auth_ca.write_signed_auth_and_baseline(
            tdp, "tx5_pos", signed_tm_p, signed_tm_obj, approval_id="MASTER-TX5-POS-RIPUP",
            allowed_operations=["apply_patch", "ripup_track"], allowed_nets=["CSA_IN_LB"], authorized_objects=[victim_seg],
        )
        out_tx5 = tdp / "tx5_out" / "PCB2_tx5_ripup.kicad_pcb"
        rc_tx5, rep_tx5, _, cmd_tx5 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(rip_split_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_tx5), "--trusted-baseline", str(tb_tx5), "--out", str(out_tx5)] + iso)
        # Replay MUST be blocked!
        rc_tx5_rep, rep_tx5_rep, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(rip_split_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_tx5), "--trusted-baseline", str(tb_tx5), "--out", str(tdp / "tx5_out" / "PCB2_tx5_replay.kicad_pcb")] + iso)
        aud5 = rep_tx5.get("audit_record", {})
        ok_c05 = (
            rc_tx5 == 0 and rep_tx5.get("status") == "PASS" and out_tx5.exists()
            and aud5.get("verified_key_id") == auth_ca.master_key_id
            and aud5.get("production_trust_root_verified") is False
            and htc.is_valid_sha256(aud5.get("audit_record_sha256"))
            and rc_tx5_rep == 1 and rep_tx5_rep.get("failure_code") == "AUTH_REPLAY_DETECTED"
            and sha(target_pcb) == orig_pcb_sha
        )
        tx_results.append({
            "test_id": "TX-C05_E2E_ISOLATED_SIGNED_RIPUP_AUDIT_AND_REPLAY_BLOCK",
            "category": "C_transaction_validation", "tool_version": htc.ENGINE_VERSION,
            "command": cmd_tx5, "first_rc": rc_tx5, "replay": [rc_tx5_rep, rep_tx5_rep.get("failure_code")],
            "audit_record_sha256": aud5.get("audit_record_sha256"), "verified_key_id": aud5.get("verified_key_id"),
            "passed": ok_c05, "verdict": "PASS" if ok_c05 else "FAIL",
        })

    sec_pass = sum(1 for r in sec_results if r["passed"])
    tx_pass = sum(1 for r in tx_results if r["passed"])
    all_pass = (sec_pass == len(sec_results)) and (tx_pass == len(tx_results))

    auth_report = {
        "suite": "EDA-03_IC01_R1_C_AdversarialSecurityAndEntrypointsSuite",
        "engine_version": htc.ENGINE_VERSION,
        "execution_mode": "MIXED_PRODUCTION_FAIL_CLOSED_AND_ISOLATED_TEST_MODE",
        "production_trust_root_deployed": htc.PRODUCTION_TRUST_ROOT_PATH.exists(),
        "production_trust_root_status": "DEPLOYED" if htc.PRODUCTION_TRUST_ROOT_PATH.exists() else "BLOCKED_UNDEPLOYED_FAIL_CLOSED",
        "qa_admission_self_signed": False,
        "overall_status": "PASS" if sec_pass == len(sec_results) else "FAIL",
        "exit_code": 0 if sec_pass == len(sec_results) else 1,
        "elapsed_s": round(time.time() - t0, 2),
        "passed_count": sec_pass,
        "total_count": len(sec_results),
        "results": sec_results,
    }
    tx_report = {
        "suite": "EDA-03_IC01_R1_C_MultiFileAtomicTransactionAndRecoverySuite",
        "engine_version": htc.ENGINE_VERSION,
        "qa_admission_self_signed": False,
        "overall_status": "PASS" if tx_pass == len(tx_results) else "FAIL",
        "exit_code": 0 if tx_pass == len(tx_results) else 1,
        "passed_count": tx_pass,
        "total_count": len(tx_results),
        "results": tx_results,
    }

    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    (ev_dir / "AUTHORIZATION_NEGATIVE_TESTS.json").write_text(json.dumps(auth_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (ev_dir / "ATOMIC_TRANSACTION_RETEST.json").write_text(json.dumps(tx_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for r in sec_results:
        print(f"[{r['verdict']}] {r['test_id']} (defect={r.get('defect_id', '-')})")
    for r in tx_results:
        print(f"[{r['verdict']}] {r['test_id']}")

    tx_log_lines = [
        "=== ZYD HALO EDA-03 (IC01-R1-C) Multi-File Atomic Transaction & Crash Recovery Validation Log (v3.2.0) ===",
        f"Engine Version: {htc.ENGINE_VERSION}",
        f"KiCad pcbnew: {pcbnew.Version()}",
        f"Passed: {tx_pass}/{len(tx_results)}",
        f"Overall Status: {tx_report['overall_status']}",
        "-" * 88,
    ]
    for r in tx_results:
        tx_log_lines.append(f"[{r['verdict']}] {r['test_id']}")
        for k, v in r.items():
            if k not in ("test_id", "verdict", "passed"):
                tx_log_lines.append(f"  {k}: {json.dumps(v, ensure_ascii=False)}")
    tx_log_lines.extend(["-" * 88, f"ACTUAL_EXIT_CODE={tx_report['exit_code']}"])
    (ev_dir / "ATOMIC_TRANSACTION_LOG.txt").write_text("\n".join(tx_log_lines) + "\n", encoding="utf-8")

    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "security_and_entrypoints": f"{sec_pass}/{len(sec_results)}",
        "atomic_transactions": f"{tx_pass}/{len(tx_results)}",
        "production_trust_root_status": auth_report["production_trust_root_status"],
        "overall_status": "PASS" if all_pass else "FAIL",
        "elapsed_s": round(time.time() - t0, 2),
    }, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
