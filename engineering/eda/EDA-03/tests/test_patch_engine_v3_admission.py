#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-C) — Historical 22-Case Native KiCad 9.0.9 Regression Suite (Migrated to v3.2.0).

Preserves ALL 22 historical test cases (`T1..T22`, zero weakened assertions) while migrating positive
test fixtures from the deprecated v3.1.1 unsigned JSON format to `ISOLATED_TEST_ONLY` Ed25519 signed
fixtures (`test_crypto_fixtures.py`). Original v3.1.1 results are preserved read-only at
`evidence/v311_2f10094_historical_22_results.json`.

GOVERNANCE NOTE: Passing this suite in `--isolated-test-mode` is engineering regression evidence ONLY —
`production_trust_root_verified = false`, `qa_admission_self_signed = false`.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter as _Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pcbnew

TESTS_DIR = Path(__file__).resolve().parent
EDA03_ROOT = TESTS_DIR.parent
EDA_ROOT = EDA03_ROOT.parent
TOOLS_DIR = EDA03_ROOT / "tools"
V2_CLI = EDA_ROOT / "EDA-02" / "scripts" / "apply_halo_v2_patch.py"
V3_CLI = TOOLS_DIR / "halo_patch_engine_v3.py"
LEGACY_PE_CLI = EDA_ROOT / "tools" / "patch_engine.py"
LEGACY_EXEC_CLI = EDA_ROOT / "tools" / "halo_eda_exec.py"
REPO_ROOT = EDA03_ROOT.parents[2]

QA02_PCB1_CANONICAL_NETLIST_SHA256 = "3e478a9e3cc01282dd0c26bb3d659804edc4d2c05ea83f463298d40889b76691"

for _p in (str(TOOLS_DIR), str(TESTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import halo_patch_engine_v3 as hp3  # noqa: E402
import halo_trust_core as htc  # noqa: E402
import test_crypto_fixtures as tcf  # noqa: E402


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_cli(script: Path, args: List[str]) -> Tuple[int, Dict[str, Any], str, str]:
    cmd = [sys.executable, str(script)] + args
    cp = subprocess.run(cmd, capture_output=True, text=True)
    raw = cp.stdout
    idx = raw.find("{")
    try:
        payload = json.loads(raw[idx:]) if idx >= 0 else {"raw_stdout": raw.strip(), "raw_stderr": cp.stderr.strip()}
    except Exception:
        payload = {"raw_stdout": raw.strip(), "raw_stderr": cp.stderr.strip()}
    return cp.returncode, payload, cp.stderr.strip(), " ".join(cmd)


def main() -> int:
    t0_all = time.time()
    results: List[Dict[str, Any]] = []
    cli_info = hp3.probe_kicad_cli()

    with tempfile.TemporaryDirectory(prefix="eda03_v320_reg22_") as td:
        tdp = Path(td)
        hw_root, target_pcb, pcb1_target = tcf.unpack_r2_fixture(REPO_ROOT, tdp)
        kproj = target_pcb.parent
        orig_target_sha = sha256_file(target_pcb)

        # Ephemeral IN-MEMORY isolated test Ed25519 authority (NEVER a production key!)
        auth_ca = tcf.IsolatedTestAuthority(tdp)
        replay_ledger = tdp / "reg22_replay_ledger.json"
        iso_flags = [
            "--isolated-test-mode",
            "--isolated-test-trust-root", str(auth_ca.trust_root_path),
            "--replay-ledger", str(replay_ledger),
        ]

        # 1. Freeze unsigned draft manifest via CLI, then sign via IsolatedTestAuthority
        draft_manifest_p = tdp / "PCB2_draft_target_manifest.json"
        rc_fm, rep_fm, _, _ = run_cli(
            V3_CLI,
            ["freeze-manifest", "--target", str(target_pcb), "--out", str(draft_manifest_p), "--snapshot-version", "PRE-SNAP-TEST"],
        )
        assert rc_fm == 0 and draft_manifest_p.exists()
        assert rep_fm.get("signature_status") == "UNSIGNED_DRAFT_REQUIRES_00_MASTER_ED25519_SIGNATURE"
        draft_manifest_obj = json.loads(draft_manifest_p.read_text(encoding="utf-8"))

        ext_manifest_p = tdp / "PCB2_signed_target_manifest.json"
        ext_manifest_obj = auth_ca.write_signed_target_manifest(ext_manifest_p, draft_manifest_obj)

        # Build clean additive v3 patch (In4.Cu GND zone)
        clean_after = tdp / "PCB2_clean_after.kicad_pcb"
        b = pcbnew.LoadBoard(str(target_pcb))
        ni_gnd = b.FindNet("GND")
        z = pcbnew.ZONE(b)
        z.SetNet(ni_gnd)
        z.SetLayer(b.GetLayerID("In4.Cu"))
        z.SetZoneName("TEST_GND_IN4")
        z.SetLocalClearance(pcbnew.FromMM(0.14))
        z.SetMinThickness(pcbnew.FromMM(0.10))
        z.SetAssignedPriority(1)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline()
        o.NewOutline()
        for px, py in [(0.35, 0.35), (29.65, 0.35), (29.65, 7.05), (0.35, 7.05)]:
            o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        b.Add(z)
        pcbnew.SaveBoard(str(clean_after), b)

        valid_patch = tdp / "valid_v3_patch.json"
        hp3.export_patch_v3(
            target_pcb, clean_after, valid_patch, "QA_ADMISSION_CLEAN_TEST",
            explicit_lib_root=hw_root, snapshot_version="PRE-SNAP-TEST",
        )

        def _mint_apply_auth(tag: str) -> Tuple[Path, Path]:
            return auth_ca.write_signed_auth_and_baseline(
                tdp, tag, ext_manifest_p, ext_manifest_obj,
                approval_id=f"MASTER-REG22-{tag.upper()}",
                allowed_operations=["apply_patch"],
            )

        # ==================== REUSED BASELINE SUITE (T1..T13) ====================

        # T1: Unified CLI `--pcb` + `--dry-run` + signed manifest/auth via `apply_halo_v2_patch.py`
        a1, tb1 = _mint_apply_auth("t1")
        rc1, rep1, _, cmd1 = run_cli(
            V2_CLI,
            ["apply", "--pcb", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a1), "--trusted-baseline", str(tb1), "--dry-run"] + iso_flags,
        )
        ok1 = (
            rc1 == 2 and rep1.get("status") == "NOT_RUN" and rep1.get("manifest_verified") is True
            and rep1.get("qa_admission_self_signed") is False and rep1.get("nonce_consumed") is False
            and rep1["baseline_drc"]["warnings"] == 59 and sha256_file(target_pcb) == orig_target_sha
        )
        results.append({"test_id": "T1_CLI_PCB_ALIAS_DRY_RUN", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "input_sha256": orig_target_sha, "passed": ok1, "exit_code": rc1, "observed": rep1.get("status"), "target_sha_after": sha256_file(target_pcb)})

        # T2: Positive atomic apply via `--target` + signed manifest/auth/baseline
        a2, tb2 = _mint_apply_auth("t2")
        out_clean = tdp / "out_ok" / "PCB2_patched.kicad_pcb"
        rc2, rep2, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a2), "--trusted-baseline", str(tb2), "--out", str(out_clean)] + iso_flags,
        )
        ok2 = (
            rc2 == 0 and rep2.get("status") == "PASS" and rep2.get("qa_admission_self_signed") is False
            and rep2.get("production_trust_root_verified") is False and rep2.get("target_bytes_unchanged") is True
            and out_clean.exists() and rep2["hashes"]["cand_pre_refill_sha256"] != rep2["hashes"]["cand_post_refill_sha256"]
            and rep2["drc_after_err_short_warn_unconn"][0] == 0 and rep2["drc_after_err_short_warn_unconn"][2] == 59
            and rep2["drc_after_err_short_warn_unconn"][3] <= 72
            and rep2["drc_normalized_diff"]["delta_by_bucket"]["exclusion"]["delta"] == 0
            and rep2["drc_normalized_diff"]["delta_by_bucket"]["warning"]["new_instances"] == 0
            and rep2["drc_normalized_diff"]["per_net_unconnected_regressed"] == {}
            and len(rep2.get("net_ledger", [])) >= 1 and rep2.get("transaction_summary", {}).get("committed") is True
        )
        results.append({"test_id": "T2_POSITIVE_ATOMIC_APPLY", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "input_sha256": orig_target_sha, "passed": ok2, "exit_code": rc2, "drc_before": rep2.get("drc_before_err_short_warn_unconn"), "drc_after": rep2.get("drc_after_err_short_warn_unconn"), "output_sha256": sha256_file(out_clean) if out_clean.exists() else None})

        # T3: Tampered target `.kicad_pcb` SHA-256 (with sentinel output byte check)
        tampered_dir = tdp / "tampered_pcb"
        shutil.copytree(kproj, tampered_dir)
        t_pcb = tampered_dir / target_pcb.name
        t_pcb.write_bytes(t_pcb.read_bytes() + b"\n")
        t_pcb_sha_before = sha256_file(t_pcb)
        sentinel_t3 = tdp / "sentinel_t3.kicad_pcb"
        sentinel_t3.write_bytes(b"SENTINEL_T3_DO_NOT_OVERWRITE")
        s3_sha = sha256_file(sentinel_t3)
        a3, tb3 = _mint_apply_auth("t3")
        rc3, rep3, _, _ = run_cli(
            V3_CLI,
            ["apply", "--pcb", str(t_pcb), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a3), "--trusted-baseline", str(tb3), "--out", str(sentinel_t3), "--lib-root", str(hw_root)] + iso_flags,
        )
        ok3 = (rc3 == 1 and rep3.get("failure_code") == "TARGET_PCB_SHA256_MISMATCH" and sha256_file(t_pcb) == t_pcb_sha_before and sha256_file(sentinel_t3) == s3_sha)
        results.append({"test_id": "T3_TAMPERED_PCB_SHA_REJECTED", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok3, "exit_code": rc3, "failure_code": rep3.get("failure_code")})

        # T4: Tampered `.kicad_sch` SHA-256
        tampered_sch_dir = tdp / "tampered_sch"
        shutil.copytree(kproj, tampered_sch_dir)
        (tampered_sch_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").write_bytes((tampered_sch_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").read_bytes() + b"\n")
        out_t4 = tdp / "out_t4.kicad_pcb"
        rc4, rep4, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(tampered_sch_dir / target_pcb.name), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a3), "--trusted-baseline", str(tb3), "--out", str(out_t4), "--lib-root", str(hw_root)] + iso_flags,
        )
        ok4 = (rc4 == 1 and rep4.get("failure_code") == "TARGET_MANIFEST_MISMATCH" and not out_t4.exists())
        results.append({"test_id": "T4_TAMPERED_SCH_SHA_REJECTED", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok4, "exit_code": rc4, "failure_code": rep4.get("failure_code")})

        # T5: Missing `.kicad_sch` -> explicit `BLOCKED` (exit_code=3)
        missing_sch_dir = tdp / "missing_sch"
        shutil.copytree(kproj, missing_sch_dir)
        (missing_sch_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").unlink()
        out_t5 = tdp / "out_t5.kicad_pcb"
        rc5, rep5, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(missing_sch_dir / target_pcb.name), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a3), "--trusted-baseline", str(tb3), "--out", str(out_t5), "--lib-root", str(hw_root)] + iso_flags,
        )
        ok5 = (rc5 == 3 and rep5.get("status") == "BLOCKED" and rep5.get("failure_code") == "MISSING_SCHEMATIC_PARITY_BLOCKED" and not out_t5.exists())
        results.append({"test_id": "T5_MISSING_SCH_EXPLICIT_BLOCKED", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok5, "exit_code": rc5, "failure_code": rep5.get("failure_code")})

        # T6: Tampered `.kicad_dru` rule relaxation
        tampered_dru_dir = tdp / "tampered_dru"
        shutil.copytree(kproj, tampered_dru_dir)
        dru_f = tampered_dru_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_dru"
        dru_f.write_text(dru_f.read_text(encoding="utf-8").replace("0.09mm", "0.05mm"), encoding="utf-8")
        out_t6 = tdp / "out_t6.kicad_pcb"
        rc6, rep6, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(tampered_dru_dir / target_pcb.name), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a3), "--trusted-baseline", str(tb3), "--out", str(out_t6), "--lib-root", str(hw_root)] + iso_flags,
        )
        ok6 = (rc6 == 1 and rep6.get("failure_code") == "TARGET_MANIFEST_MISMATCH" and not out_t6.exists())
        results.append({"test_id": "T6_TAMPERED_DRU_REJECTED", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok6, "exit_code": rc6, "failure_code": rep6.get("failure_code")})

        # T7: Injected DRC error / short -> atomic rollback
        bad_err_patch = tdp / "bad_err_patch.json"
        pd7 = json.loads(valid_patch.read_text(encoding="utf-8"))
        pd7["added_tracks"].append({"net": "GND", "layer": "F.Cu", "width_mm": 0.04, "x1": 0.02, "y1": 0.02, "x2": 2.0, "y2": 0.02})
        bad_err_patch.write_text(json.dumps(pd7), encoding="utf-8")
        out_t7 = tdp / "out_t7.kicad_pcb"
        a7, tb7 = _mint_apply_auth("t7")
        rc7, rep7, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(bad_err_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a7), "--trusted-baseline", str(tb7), "--out", str(out_t7)] + iso_flags,
        )
        ok7 = (rc7 == 1 and rep7.get("rolled_back") is True and any("GATE2_NEW_DRC_ERRORS" in g for g in rep7.get("failed_gates", [])) and not out_t7.exists())
        results.append({"test_id": "T7_INJECTED_DRC_ERROR_ROLLED_BACK", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok7, "exit_code": rc7, "failed_gates": rep7.get("failed_gates")})

        # T8: Injected new DRC warning (floating `track_dangling` stub) -> atomic rollback
        bad_warn_patch = tdp / "bad_warn_patch.json"
        pd8 = json.loads(valid_patch.read_text(encoding="utf-8"))
        pd8["added_zones"] = []
        pd8["added_tracks"] = [{"net": "3V3", "layer": "In2.Cu", "width_mm": 0.12, "x1": 14.0, "y1": 3.5, "x2": 15.5, "y2": 3.5}]
        bad_warn_patch.write_text(json.dumps(pd8), encoding="utf-8")
        out_t8 = tdp / "out_t8.kicad_pcb"
        a8, tb8 = _mint_apply_auth("t8")
        rc8, rep8, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(bad_warn_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a8), "--trusted-baseline", str(tb8), "--out", str(out_t8)] + iso_flags,
        )
        ok8 = (rc8 == 1 and rep8.get("rolled_back") is True and any("GATE3_NEW_DRC_WARNINGS" in g for g in rep8.get("failed_gates", [])) and not out_t8.exists())
        results.append({"test_id": "T8_INJECTED_NEW_WARNING_ROLLED_BACK", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok8, "exit_code": rc8, "failed_gates": rep8.get("failed_gates")})

        # T9: Unauthorized rip-up (no auth) & unauthorized blind/buried via -> immediate rejection
        unauth_rip_patch = tdp / "unauth_rip.json"
        pd9 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd9["removed_whitelisted_tracks"] = [{"net": "3V3", "layer": "F.Cu", "width_mm": 0.2, "x1": 1.0, "y1": 1.0, "x2": 2.0, "y2": 1.0}]
        unauth_rip_patch.write_text(json.dumps(pd9), encoding="utf-8")
        rc9a, rep9a, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(unauth_rip_patch), "--target-manifest", str(ext_manifest_p), "--out", str(tdp / "out_9a.kicad_pcb")] + iso_flags,
        )
        unauth_bb_patch = tdp / "unauth_bb.json"
        pd9b = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd9b["added_vias"] = [{"net": "GND", "via_type": int(pcbnew.VIATYPE_BLIND_BURIED), "top_layer": "F.Cu", "bot_layer": "In1.Cu", "x": 15.0, "y": 3.5, "diameter_mm": 0.35, "drill_mm": 0.20}]
        unauth_bb_patch.write_text(json.dumps(pd9b), encoding="utf-8")
        rc9b, rep9b, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(unauth_bb_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a8), "--trusted-baseline", str(tb8), "--out", str(tdp / "out_9b.kicad_pcb")] + iso_flags,
        )
        ok9 = (rc9a == 1 and rep9a.get("failure_code") == "MISSING_EXTERNAL_AUTH_MANIFEST" and rc9b == 1 and rep9b.get("failure_code") == "UNAUTHORIZED_BLIND_BURIED_VIA")
        results.append({"test_id": "T9_UNAUTHORIZED_RIPUP_AND_BBVIA_REJECTED", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok9, "ripup_code": rep9a.get("failure_code"), "bbvia_code": rep9b.get("failure_code")})

        # Collect live tracks with exact KiCad UUIDs on PCB2
        b_orig = pcbnew.LoadBoard(str(target_pcb))
        net_tracks_live: Dict[str, List[Dict[str, Any]]] = {}
        for tr in b_orig.GetTracks():
            if tr.GetClass() == "PCB_TRACK":
                nn = tr.GetNetname()
                if nn:
                    s, e = tr.GetStart(), tr.GetEnd()
                    net_tracks_live.setdefault(nn, []).append({
                        "object_type": "PCB_TRACK",
                        "object_id": tr.m_Uuid.AsString(),
                        "net": nn,
                        "layer": b_orig.GetLayerName(tr.GetLayer()),
                        "width_mm": round(pcbnew.ToMM(tr.GetWidth()), 4),
                        "x1": round(pcbnew.ToMM(s.x), 4),
                        "y1": round(pcbnew.ToMM(s.y), 4),
                        "x2": round(pcbnew.ToMM(e.x), 4),
                        "y2": round(pcbnew.ToMM(e.y), 4),
                        "len_mm": round(pcbnew.ToMM(tr.GetLength()), 4),
                    })
        sig_nets = [n for n in net_tracks_live if n not in ("GND", "VSYS", "VBUS_5V", "3V3")]
        victim_net = sorted(sig_nets, key=lambda k: -len(net_tracks_live[k]))[0]
        victim_objs = net_tracks_live[victim_net]

        # T10: Signed isolated rip-up causing unconnected regression -> GATE4 rollback
        auth10, tb10 = auth_ca.write_signed_auth_and_baseline(
            tdp, "t10", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T10-RIPUP-REGRESS",
            allowed_operations=["apply_patch", "ripup_track"],
            allowed_nets=[victim_net],
            authorized_objects=victim_objs,
        )
        reg_patch = tdp / "unconn_regress_patch.json"
        pd10 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd10["added_zones"] = []
        pd10["added_tracks"] = []
        pd10["removed_whitelisted_tracks"] = victim_objs
        reg_patch.write_text(json.dumps(pd10), encoding="utf-8")
        out_t10 = tdp / "out_t10.kicad_pcb"
        rc10, rep10, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(reg_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth10), "--trusted-baseline", str(tb10), "--out", str(out_t10)] + iso_flags,
        )
        ok10 = (
            rc10 == 1 and rep10.get("rolled_back") is True
            and any("GATE4_UNCONNECTED_REGRESSION" in g for g in rep10.get("failed_gates", []))
            and any("GATE4_PER_NET_UNCONNECTED_REGRESSION" in g for g in rep10.get("failed_gates", []))
            and not out_t10.exists()
        )
        results.append({"test_id": "T10_UNCONNECTED_REGRESSION_ROLLED_BACK", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok10, "exit_code": rc10, "victim_net": victim_net, "failed_gates": rep10.get("failed_gates")})

        # T11: Candidate `verify` detects footprint move, pad-net mutation, AND forbidden `008004` passive
        cand_mut = tdp / "PCB2_mutated_fp_net_008004.kicad_pcb"
        bm = pcbnew.LoadBoard(str(target_pcb))
        fps = sorted(bm.GetFootprints(), key=lambda f: f.GetReference())
        p0 = fps[0].GetPosition()
        fps[0].SetPosition(pcbnew.VECTOR2I(p0.x + pcbnew.FromMM(0.5), p0.y))
        fps[1].SetValue("100nF_008004_FORBIDDEN")
        alt_net = bm.FindNet("3V3")
        for pad in fps[2].Pads():
            if pad.GetNetname() != "3V3":
                pad.SetNet(alt_net)
                break
        pcbnew.SaveBoard(str(cand_mut), bm)
        rc11, rep11, _, _ = run_cli(V3_CLI, ["verify", "--base", str(target_pcb), "--candidate", str(cand_mut), "--lib-root", str(hw_root)])
        fg11 = rep11.get("failed_gates", [])
        ok11 = (
            rc11 == 1
            and any("GATE6_RULES_FOOTPRINTS_KEEPOUTS_OR_LAYERS_CHANGED" in g for g in fg11)
            and any("GATE7_NETLIST_PARITY_CHANGED" in g and "qa_nl_ok=False" in g for g in fg11)
            and any("GATE8_FORBIDDEN_008004_PASSIVE" in g for g in fg11)
        )
        results.append({"test_id": "T11_FP_MOVE_PADNET_AND_008004_DETECTED", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok11, "exit_code": rc11, "failed_gates": fg11})

        # T12: Bit-for-bit `01_QA` canonical `netlist_sha256` alignment on PCB1 + `--whitelist-nets` enforcement
        b_pcb1 = pcbnew.LoadBoard(str(pcb1_target))
        pcb1_manifest = hp3.build_target_manifest(pcb1_target, b_pcb1, explicit_lib_root=hw_root)
        qa_hash_match = pcb1_manifest["qa_admission_target_hashes"]["netlist_sha256"] == QA02_PCB1_CANONICAL_NETLIST_SHA256
        out_t12 = tdp / "out_t12.kicad_pcb"
        wl_patch = tdp / "wl_out_patch.json"
        pd12 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd12["added_tracks"] = [{"net": "GND", "layer": "In4.Cu", "width_mm": 0.20, "x1": 14.0, "y1": 3.5, "x2": 15.0, "y2": 3.5}]
        wl_patch.write_text(json.dumps(pd12), encoding="utf-8")
        a12, tb12 = _mint_apply_auth("t12")
        rc12, rep12, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(wl_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a12), "--trusted-baseline", str(tb12), "--out", str(out_t12), "--whitelist-nets", "3V3"] + iso_flags,
        )
        ok12 = (qa_hash_match and rc12 == 1 and rep12.get("rolled_back") is True and any("GATE5_UNAUTHORIZED_COPPER_MUTATION" in g and "out_wl=['GND']" in g for g in rep12.get("failed_gates", [])) and not out_t12.exists())
        results.append({"test_id": "T12_QA02_CANONICAL_HASH_AND_WHITELIST_GATE", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok12, "pcb1_qa02_netlist_sha_exact_match": qa_hash_match, "whitelist_exit_code": rc12})

        # T13: Strict SI/PI thin-power daisy-chain guard + 05_SCM via-in-pad & 0.40mm ring guard
        thin_pwr_patch = tdp / "thin_pwr_patch.json"
        pd13a = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd13a["added_tracks"] = [{"net": "GND", "layer": "In4.Cu", "width_mm": 0.10, "x1": 10.0, "y1": 3.5, "x2": 13.5, "y2": 3.5}]
        thin_pwr_patch.write_text(json.dumps(pd13a), encoding="utf-8")
        out_t13a = tdp / "out_t13a.kicad_pcb"
        a13a, tb13a = _mint_apply_auth("t13a")
        rc13a, rep13a, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(thin_pwr_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a13a), "--trusted-baseline", str(tb13a), "--out", str(out_t13a), "--strict-sipi"] + iso_flags,
        )
        smd_gnd_xy = None
        for fp in b_orig.GetFootprints():
            for pad in fp.Pads():
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and pad.GetNetname() == "GND":
                    pos = pad.GetPosition()
                    smd_gnd_xy = (round(pcbnew.ToMM(pos.x), 4), round(pcbnew.ToMM(pos.y), 4))
                    break
            if smd_gnd_xy:
                break
        vip_patch = tdp / "vip_patch.json"
        pd13b = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd13b["added_vias"] = [{"net": "GND", "via_type": int(pcbnew.VIATYPE_THROUGH), "top_layer": "F.Cu", "bot_layer": "B.Cu", "x": smd_gnd_xy[0], "y": smd_gnd_xy[1], "diameter_mm": 0.35, "drill_mm": 0.20}]
        vip_patch.write_text(json.dumps(pd13b), encoding="utf-8")
        out_t13b = tdp / "out_t13b.kicad_pcb"
        a13b, tb13b = _mint_apply_auth("t13b")
        rc13b, rep13b, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(vip_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a13b), "--trusted-baseline", str(tb13b), "--out", str(out_t13b), "--enforce-process-rules"] + iso_flags,
        )
        ok13 = (
            rc13a == 1 and any("GATE8_THIN_POWER_DAISY_CHAIN" in g for g in rep13a.get("failed_gates", [])) and not out_t13a.exists()
            and rc13b == 1 and any("GATE8_NEW_VIA_IN_PAD_FORBIDDEN" in g for g in rep13b.get("failed_gates", []))
            and any("GATE8_VIA_BELOW_PROCESS_MIN" in g for g in rep13b.get("failed_gates", [])) and not out_t13b.exists()
        )
        results.append({"test_id": "T13_STRICT_SIPI_AND_SCM_PROCESS_GUARDS", "category": "baseline_regression", "tool_version": htc.ENGINE_VERSION, "passed": ok13, "thin_rc": rc13a, "vip_rc": rc13b})

        # ==================== P0-01 COUNTEREXAMPLES (T14..T16) ====================

        out_t14 = tdp / "out_t14.kicad_pcb"
        rc14a, _, err14a, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--out", str(out_t14)] + iso_flags)
        empty_m = tdp / "empty_manifest.json"
        empty_m.write_text("{}", encoding="utf-8")
        rc14b, rep14b, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(empty_m), "--out", str(out_t14)] + iso_flags)
        blank_m = tdp / "blank_manifest.json"
        blank_m.write_text("   \n", encoding="utf-8")
        rc14c, rep14c, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(blank_m), "--out", str(out_t14)] + iso_flags)
        rc14d, rep14d, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(valid_patch), "--out", str(out_t14)] + iso_flags)
        rep14e = hp3.apply_patch_v3(target_pcb, valid_patch, out_t14, target_manifest_path=None, isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path)
        ok14 = (
            rc14a != 0 and "--target-manifest" in err14a
            and rc14b == 1 and rep14b.get("failure_code") == "MISSING_OR_EMPTY_EXTERNAL_TARGET_MANIFEST"
            and rc14c == 1 and rep14c.get("failure_code") == "EMPTY_TARGET_MANIFEST"
            and rc14d == 1 and rep14d.get("failure_code") == "SELF_REFERENTIAL_TARGET_MANIFEST"
            and rep14e.get("exit_code") == 1 and rep14e.get("failure_code") == "MISSING_TARGET_MANIFEST"
            and not out_t14.exists() and sha256_file(target_pcb) == orig_target_sha
        )
        results.append({"test_id": "T14_P0_01_MISSING_EMPTY_SELFREF_AND_API_DEFAULT_MANIFEST_REJECTED", "category": "P0_01_security", "defect_id": "P0-01 / V3-DEF-02", "tool_version": htc.ENGINE_VERSION, "passed": ok14, "subchecks": {"cli_missing_flag_rc": rc14a, "empty_json_code": rep14b.get("failure_code"), "blank_file_code": rep14c.get("failure_code"), "self_ref_code": rep14d.get("failure_code"), "python_api_none_code": rep14e.get("failure_code")}})

        # T15: Incomplete manifest, invalid SHA format, version mismatch (signed so strict schema validator runs), AND QA-V3-ADV-02
        inc_m = tdp / "incomplete_manifest.json"
        m_inc = copy.deepcopy(draft_manifest_obj)
        del m_inc["target_dru_sha256"]
        auth_ca.write_signed_target_manifest(inc_m, m_inc)
        rc15a, rep15a, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(inc_m), "--out", str(tdp / "out_15a.kicad_pcb")] + iso_flags)

        badsha_m = tdp / "badsha_manifest.json"
        m_bsha = copy.deepcopy(draft_manifest_obj)
        m_bsha["target_sch_sha256"] = "not-a-valid-64-hex-sha"
        auth_ca.write_signed_target_manifest(badsha_m, m_bsha)
        rc15b, rep15b, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(badsha_m), "--out", str(tdp / "out_15b.kicad_pcb")] + iso_flags)

        badver_m = tdp / "badver_manifest.json"
        m_bver = copy.deepcopy(draft_manifest_obj)
        m_bver["manifest_version"] = "0.9.0-stale"
        auth_ca.write_signed_target_manifest(badver_m, m_bver)
        rc15c, rep15c, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(badver_m), "--out", str(tdp / "out_15c.kicad_pcb")] + iso_flags)

        adv2_dir = tdp / "adv2_tampered_both"
        shutil.copytree(kproj, adv2_dir)
        (adv2_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_dru").write_text((adv2_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_dru").read_text(encoding="utf-8").replace("0.09mm", "0.05mm"), encoding="utf-8")
        (adv2_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").write_bytes((adv2_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").read_bytes() + b"\n")
        patch_no_tm = tdp / "patch_omitting_target_manifest.json"
        p_notm = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        del p_notm["target_manifest"]
        patch_no_tm.write_text(json.dumps(p_notm), encoding="utf-8")
        out_15d = tdp / "out_15d.kicad_pcb"
        rc15d, rep15d, _, _ = run_cli(V3_CLI, ["apply", "--target", str(adv2_dir / target_pcb.name), "--patch", str(patch_no_tm), "--target-manifest", str(ext_manifest_p), "--out", str(out_15d), "--lib-root", str(hw_root)] + iso_flags)
        out_15e = tdp / "out_15e.kicad_pcb"
        rc15e, rep15e, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(patch_no_tm), "--target-manifest", str(ext_manifest_p), "--out", str(out_15e)] + iso_flags)
        ok15 = (
            rc15a == 1 and rep15a.get("failure_code") == "INCOMPLETE_TARGET_MANIFEST"
            and rc15b == 1 and rep15b.get("failure_code") == "INVALID_TARGET_MANIFEST_SHA"
            and rc15c == 1 and rep15c.get("failure_code") == "TARGET_MANIFEST_VERSION_MISMATCH"
            and rc15d == 1 and rep15d.get("failure_code") == "TARGET_MANIFEST_MISMATCH" and not out_15d.exists()
            and rc15e == 1 and rep15e.get("failure_code") == "PATCH_MISSING_OR_EMPTY_PATCH_TARGET_MANIFEST" and not out_15e.exists()
        )
        results.append({"test_id": "T15_P0_01_INCOMPLETE_BADSHA_VERSION_AND_QA_ADV02_EXPLOIT_BLOCKED", "category": "P0_01_security", "defect_id": "P0-01 / V3-DEF-02", "tool_version": htc.ENGINE_VERSION, "passed": ok15, "subchecks": {"incomplete": rep15a.get("failure_code"), "bad_sha": rep15b.get("failure_code"), "bad_version": rep15c.get("failure_code"), "qa_adv02_tampered_both": rep15d.get("failure_code"), "patch_missing_tm_clean_board": rep15e.get("failure_code")}})

        # T16: Protected library tree missing + ALL alternative CLI entrypoints locked down
        nolib_root = tdp / "nolib_stage"
        shutil.copytree(kproj, nolib_root / "kicad_project")
        if (hw_root / "symbols").exists():
            shutil.copytree(hw_root / "symbols", nolib_root / "symbols")
        out_16a = tdp / "out_16a.kicad_pcb"
        rc16a, rep16a, _, _ = run_cli(V3_CLI, ["apply", "--target", str(nolib_root / "kicad_project" / target_pcb.name), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_16a), "--lib-root", str(nolib_root)] + iso_flags)
        rc16b, _, _, _ = run_cli(V2_CLI, ["apply", "--pcb", str(target_pcb), "--patch", str(valid_patch), "--out", str(tdp / "out_16b.kicad_pcb")])
        rc16c, _, _, _ = run_cli(LEGACY_PE_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--no-drc", "--out", str(tdp / "out_16c.kicad_pcb")])
        rc16d, _, _, _ = run_cli(LEGACY_EXEC_CLI, ["apply-patch", "--target", str(target_pcb), "--patch", str(valid_patch), "--no-drc", "--out", str(tdp / "out_16d.kicad_pcb")])
        rc16e, _, _, _ = run_cli(TOOLS_DIR / "halo_v3_sipi_router.py", ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(tdp / "out_16e.kicad_pcb"), "--workdir", str(tdp / "wd_16e")])
        ok16 = (
            rc16a == 1 and rep16a.get("failure_code") == "TARGET_MANIFEST_MISMATCH" and not out_16a.exists()
            and rc16b != 0 and rc16c != 0 and rc16d != 0 and rc16e != 0
        )
        results.append({"test_id": "T16_P0_01_PROTECTED_LIBS_AND_ALL_ALT_CLI_BYPASSES_BLOCKED", "category": "P0_01_security", "defect_id": "P0-01 / V3-DEF-02", "tool_version": htc.ENGINE_VERSION, "passed": ok16, "subchecks": {"missing_footprints_code": rep16a.get("failure_code"), "v2_cli_rc": rc16b, "legacy_pe_rc": rc16c, "legacy_exec_rc": rc16d, "sipi_router_cli_rc": rc16e}})

        # ==================== P0-02 & V3-DEF-01A (T17..T19) ====================

        gnd_victim = net_tracks_live["GND"][0]
        forged_patch = tdp / "forged_patch.json"
        pf17 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pf17["authorized_ripup_whitelist"] = {"approval_id": "FORGED_SELF_APPROVAL_999", "approved_by": "00_MASTER", "authorized_tracks": []}
        pf17["removed_whitelisted_tracks"] = [gnd_victim]
        forged_patch.write_text(json.dumps(pf17), encoding="utf-8")

        sentinel_17 = tdp / "sentinel_t17.kicad_pcb"
        sentinel_17.write_bytes(b"SENTINEL_T17_PROTECTED")
        s17_sha = sha256_file(sentinel_17)

        rc17a, rep17a, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--out", str(sentinel_17)] + iso_flags)
        auth17_good, tb17_corrupt = auth_ca.write_signed_auth_and_baseline(
            tdp, "t17_corrupt", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T17-GND-TEST", allowed_operations=["apply_patch", "ripup_track"],
            allowed_nets=["GND"], authorized_objects=[gnd_victim], corrupt_tb_auth_sha=True,
        )
        rc17b, rep17b, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth17_good), "--out", str(sentinel_17)] + iso_flags)
        rc17c, rep17c, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth17_good), "--trusted-baseline", str(tb17_corrupt), "--out", str(sentinel_17)] + iso_flags)
        auth17_self, tb17_self = auth_ca.write_signed_auth_and_baseline(
            tdp, "t17_self", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T17-SELF-06", allowed_operations=["apply_patch", "ripup_track"],
            allowed_nets=["GND"], authorized_objects=[gnd_victim],
            approved_by="06_EDA", issuer_window="06_EDA", tb_owner_window="06_EDA",
        )
        rc17d, rep17d, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth17_self), "--trusted-baseline", str(tb17_self), "--out", str(sentinel_17)] + iso_flags)
        ok17 = (
            rc17a == 1 and rep17a.get("failure_code") == "MISSING_EXTERNAL_AUTH_MANIFEST"
            and rc17b == 1 and rep17b.get("failure_code") == "MISSING_TRUSTED_BASELINE"
            and rc17c == 1 and rep17c.get("failure_code") == "AUTH_NOT_BOUND_IN_TRUSTED_BASELINE"
            and rc17d == 1 and rep17d.get("failure_code") == "UNTRUSTED_BASELINE_ISSUER"
            and sha256_file(sentinel_17) == s17_sha and sha256_file(target_pcb) == orig_target_sha
        )
        results.append({"test_id": "T17_P0_02_FORGED_SELF_APPROVAL_AND_UNBOUND_AUTH_REJECTED", "category": "P0_02_security", "defect_id": "P0-02 / V3-DEF-01B", "tool_version": htc.ENGINE_VERSION, "passed": ok17, "subchecks": {"patch_forged_no_ext_auth": rep17a.get("failure_code"), "missing_trusted_baseline": rep17b.get("failure_code"), "tampered_auth_sha_vs_tb": rep17c.get("failure_code"), "self_issued_06_eda_auth": rep17d.get("failure_code")}})

        # T18: Expired, stale snapshot, op out of scope, net out of scope, object mismatch, UUID mismatch
        auth18a, tb18a = auth_ca.write_signed_auth_and_baseline(tdp, "t18a_exp", ext_manifest_p, ext_manifest_obj, approval_id="MASTER-T18A-EXPIRED", allowed_operations=["apply_patch", "ripup_track"], allowed_nets=["GND"], authorized_objects=[gnd_victim], expires_utc="2020-01-01T00:00:00Z", issued_utc="2019-01-01T00:00:00Z")
        rc18a, rep18a, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18a), "--trusted-baseline", str(tb18a), "--out", str(tdp / "out_18a.kicad_pcb")] + iso_flags)

        auth18b, tb18b = auth_ca.write_signed_auth_and_baseline(tdp, "t18b_snap", ext_manifest_p, ext_manifest_obj, approval_id="MASTER-T18B-STALE", allowed_operations=["apply_patch", "ripup_track"], allowed_nets=["GND"], authorized_objects=[gnd_victim], snapshot_version="SNAP-0-STALE")
        rc18b, rep18b, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18b), "--trusted-baseline", str(tb18b), "--out", str(tdp / "out_18b.kicad_pcb")] + iso_flags)

        live_via_obj = None
        for v in b_orig.GetTracks():
            if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND":
                p = v.GetPosition()
                live_via_obj = {"object_type": "PCB_VIA", "object_id": v.m_Uuid.AsString(), "net": "GND", "via_type": int(v.GetViaType()), "top_layer": b_orig.GetLayerName(v.TopLayer()), "bot_layer": b_orig.GetLayerName(v.BottomLayer()), "x": round(pcbnew.ToMM(p.x), 4), "y": round(pcbnew.ToMM(p.y), 4), "diameter_mm": round(pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)), 4), "drill_mm": round(pcbnew.ToMM(v.GetDrill()), 4)}
                break
        via_rip_patch = tdp / "via_rip_patch.json"
        p18c = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p18c["removed_whitelisted_vias"] = [live_via_obj]
        via_rip_patch.write_text(json.dumps(p18c), encoding="utf-8")
        auth18c, tb18c = auth_ca.write_signed_auth_and_baseline(tdp, "t18c_op", ext_manifest_p, ext_manifest_obj, approval_id="MASTER-T18C-TRACKONLY", allowed_operations=["apply_patch", "ripup_track"], allowed_nets=["GND"], authorized_objects=[gnd_victim])
        rc18c, rep18c, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(via_rip_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18c), "--trusted-baseline", str(tb18c), "--out", str(tdp / "out_18c.kicad_pcb")] + iso_flags)

        auth18d, tb18d = auth_ca.write_signed_auth_and_baseline(tdp, "t18d_net", ext_manifest_p, ext_manifest_obj, approval_id="MASTER-T18D-NETSCOPE", allowed_operations=["apply_patch", "ripup_track"], allowed_nets=[victim_net], authorized_objects=[victim_objs[0]])
        rc18d, rep18d, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18d), "--trusted-baseline", str(tb18d), "--out", str(tdp / "out_18d.kicad_pcb")] + iso_flags)

        gnd_other = net_tracks_live["GND"][1]
        obj_mismatch_patch = tdp / "obj_mismatch_patch.json"
        p18e = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p18e["removed_whitelisted_tracks"] = [gnd_other]
        obj_mismatch_patch.write_text(json.dumps(p18e), encoding="utf-8")
        auth18e, tb18e = auth_ca.write_signed_auth_and_baseline(tdp, "t18e_obj", ext_manifest_p, ext_manifest_obj, approval_id="MASTER-T18E-OBJMATCH", allowed_operations=["apply_patch", "ripup_track"], allowed_nets=["GND"], authorized_objects=[gnd_victim])
        rc18e, rep18e, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(obj_mismatch_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18e), "--trusted-baseline", str(tb18e), "--out", str(tdp / "out_18e.kicad_pcb")] + iso_flags)

        bad_uid_victim = copy.deepcopy(gnd_victim)
        bad_uid_victim["object_id"] = "00000000-0000-0000-0000-00000000dead"
        bad_uid_patch = tdp / "bad_uid_patch.json"
        p18f = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p18f["removed_whitelisted_tracks"] = [bad_uid_victim]
        bad_uid_patch.write_text(json.dumps(p18f), encoding="utf-8")
        rc18f, rep18f, _, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(bad_uid_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18e), "--trusted-baseline", str(tb18e), "--out", str(tdp / "out_18f.kicad_pcb")] + iso_flags)

        ok18 = (
            rc18a == 1 and rep18a.get("failure_code") == "AUTH_MANIFEST_EXPIRED"
            and rc18b == 1 and rep18b.get("failure_code") == "AUTH_SNAPSHOT_VERSION_MISMATCH"
            and rc18c == 1 and rep18c.get("failure_code") == "AUTH_OPERATION_OUT_OF_SCOPE"
            and rc18d == 1 and rep18d.get("failure_code") == "AUTH_NET_OUT_OF_SCOPE"
            and rc18e == 1 and rep18e.get("failure_code") in ("AUTH_OBJECT_MISMATCH", "AUTH_OBJECT_ID_MISMATCH")
            and rc18f == 1 and rep18f.get("failure_code") == "AUTH_OBJECT_ID_MISMATCH"
        )
        results.append({"test_id": "T18_P0_02_EXPIRED_STALE_OUTOFSCOPE_AND_OBJECT_MISMATCH_REJECTED", "category": "P0_02_security", "defect_id": "P0-02 / V3-DEF-01B", "tool_version": htc.ENGINE_VERSION, "passed": ok18, "subchecks": {"expired": rep18a.get("failure_code"), "stale_snapshot": rep18b.get("failure_code"), "op_out_of_scope": rep18c.get("failure_code"), "net_out_of_scope": rep18d.get("failure_code"), "object_mismatch": rep18e.get("failure_code"), "object_id_uuid_mismatch": rep18f.get("failure_code")}})

        # T19: POSITIVE KiCad 9.0.9 Ed25519-signed authorized rip-up + 2-segment split + native save/reload
        target_seg = sorted(victim_objs, key=lambda s: -s["len_mm"])[0]
        mx = round((target_seg["x1"] + target_seg["x2"]) / 2.0, 4)
        my = round((target_seg["y1"] + target_seg["y2"]) / 2.0, 4)
        auth19, tb19 = auth_ca.write_signed_auth_and_baseline(
            tdp, "t19_pos", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T19-POS-RIPUP",
            allowed_operations=["apply_patch", "ripup_track"],
            allowed_nets=[victim_net],
            authorized_objects=[target_seg],
        )
        pos_rip_patch = tdp / "pos_rip_patch.json"
        p19 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p19["added_zones"] = []
        p19["removed_whitelisted_tracks"] = [target_seg]
        p19["added_tracks"] = [
            {"net": victim_net, "layer": target_seg["layer"], "width_mm": target_seg["width_mm"], "x1": target_seg["x1"], "y1": target_seg["y1"], "x2": mx, "y2": my},
            {"net": victim_net, "layer": target_seg["layer"], "width_mm": target_seg["width_mm"], "x1": mx, "y1": my, "x2": target_seg["x2"], "y2": target_seg["y2"]},
        ]
        pos_rip_patch.write_text(json.dumps(p19), encoding="utf-8")
        out_t19 = tdp / "out_t19_pos_ripup.kicad_pcb"
        rc19, rep19, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(pos_rip_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth19), "--trusted-baseline", str(tb19), "--out", str(out_t19)] + iso_flags,
        )
        reloaded_ok = False
        if out_t19.exists():
            b_rel = pcbnew.LoadBoard(str(out_t19))
            rel_tks = {hp3.track_key(b_rel, t) for t in b_rel.GetTracks() if t.GetClass() == "PCB_TRACK"}
            reloaded_ok = (hp3._norm_track_dict(target_seg) not in rel_tks) and (hp3._norm_track_dict(p19["added_tracks"][0]) in rel_tks) and (hp3._norm_track_dict(p19["added_tracks"][1]) in rel_tks)
        ok19 = (
            rc19 == 0 and rep19.get("status") == "PASS" and rep19.get("external_auth_verified") is True
            and rep19.get("applied", {}).get("whitelisted_tracks_removed") == 1
            and rep19.get("applied", {}).get("tracks") == 2
            and rep19.get("applied", {}).get("unauthorized_copper_mutated_count") == 0
            and rep19.get("drc_after_err_short_warn_unconn") == [0, 0, 59, 72]
            and rep19.get("drc_normalized_diff", {}).get("per_net_unconnected_regressed") == {}
            and reloaded_ok and sha256_file(target_pcb) == orig_target_sha
        )
        results.append({"test_id": "T19_V3_DEF_01A_POSITIVE_AUTHORIZED_RIPUP_REROUTE_AND_NATIVE_SAVE", "category": "P0_02_and_V3_DEF_01A", "defect_id": "V3-DEF-01A / P0-02", "tool_version": htc.ENGINE_VERSION, "passed": ok19, "exit_code": rc19, "reloaded_copper_verified": reloaded_ok, "drc_after": rep19.get("drc_after_err_short_warn_unconn"), "approval_id": (rep19.get("external_auth_summary") or {}).get("approval_id")})

        # ==================== V3-DEF-03, V3-DEF-04 & SI/PI / ROLLBACK (T20..T22) ====================

        auth20, tb20 = auth_ca.write_signed_auth_and_baseline(
            tdp, "t20_pernet", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T20-PERNET", allowed_operations=["apply_patch", "ripup_track"],
            allowed_nets=[victim_net], authorized_objects=[target_seg],
        )
        pernet_patch = tdp / "pernet_mask_patch.json"
        p20 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p20["removed_whitelisted_tracks"] = [target_seg]
        pernet_patch.write_text(json.dumps(p20), encoding="utf-8")
        sentinel_20 = tdp / "sentinel_t20.kicad_pcb"
        sentinel_20.write_bytes(b"SENTINEL_T20_BYTE_ROLLBACK")
        s20_sha = sha256_file(sentinel_20)
        rc20, rep20, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(pernet_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth20), "--trusted-baseline", str(tb20), "--out", str(sentinel_20)] + iso_flags,
        )
        per_net_reg = rep20.get("drc_normalized_diff", {}).get("per_net_unconnected_regressed", {})
        _b_empty = {k: _Counter() for k in ("short", "rule_error", "warning", "exclusion", "unconnected", "schematic_parity")}
        _d0_mask = {"normalized_buckets": {**_b_empty, "unconnected": _Counter({f"u{i}": 1 for i in range(72)})}, "unconnected_by_net": {"GND": 25, victim_net: 0}}
        _d1_mask = {"normalized_buckets": {**_b_empty, "unconnected": _Counter({f"u{i}": 1 for i in range(70)})}, "unconnected_by_net": {"GND": 22, victim_net: 1}}
        _ev_mask = hp3._evaluate_8gates(b_orig, b_orig, _d0_mask, _d1_mask, _Counter(), _Counter(), _Counter(), True, True, hp3.load_process_rules_from_manifest(None))
        _mask_caught = (victim_net in _ev_mask["per_net_unconnected_regressed"] and any("GATE4_PER_NET_UNCONNECTED_REGRESSION" in g for g in _ev_mask["failed_gates"]) and not any(g.startswith("GATE4_UNCONNECTED_REGRESSION:") for g in _ev_mask["failed_gates"]))
        ok20 = (rc20 == 1 and rep20.get("rolled_back") is True and victim_net in per_net_reg and any("GATE4_PER_NET_UNCONNECTED_REGRESSION" in g for g in rep20.get("failed_gates", [])) and _mask_caught and sha256_file(sentinel_20) == s20_sha)
        results.append({"test_id": "T20_V3_DEF_03_PER_NET_UNCONNECTED_REGRESSION_AND_FINGERPRINT_DIFF", "category": "V3_DEF_03_regression", "defect_id": "V3-DEF-03", "tool_version": htc.ENGINE_VERSION, "passed": ok20, "exit_code": rc20, "per_net_unconnected_regressed": per_net_reg, "total_drop_masking_caught": _mask_caught, "failed_gates": rep20.get("failed_gates")})

        # T21: Keepout rule-area mutation, copper layer change, PCB_ARC deletion, & zone deletion on export
        cand_ko = tdp / "PCB2_mutated_keepout_layers.kicad_pcb"
        bk = pcbnew.LoadBoard(str(target_pcb))
        kz = pcbnew.ZONE(bk)
        kz.SetIsRuleArea(True)
        kz.SetDoNotAllowTracks(True)
        kz.SetLayer(bk.GetLayerID("F.Cu"))
        ko = kz.Outline()
        ko.NewOutline()
        for px, py in [(2.0, 2.0), (4.0, 2.0), (4.0, 4.0), (2.0, 4.0)]:
            ko.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        bk.Add(kz)
        bk.SetCopperLayerCount(4)
        pcbnew.SaveBoard(str(cand_ko), bk)
        rc21a, rep21a, _, _ = run_cli(V3_CLI, ["verify", "--base", str(target_pcb), "--candidate", str(cand_ko), "--lib-root", str(hw_root)])
        fg21a = rep21a.get("failed_gates", [])
        ko_cu_caught = rc21a == 1 and any("GATE6_RULES_FOOTPRINTS_KEEPOUTS_OR_LAYERS_CHANGED" in g and "keepout=True" in g and "cu_layers=True" in g for g in fg21a)

        exp_zdel_rejected = False
        try:
            hp3.export_patch_v3(clean_after, target_pcb, tdp / "should_fail_zdel.json", "ZDEL_TEST", explicit_lib_root=hw_root)
        except ValueError as ve:
            exp_zdel_rejected = "copper zone deleted" in str(ve).lower()

        base_arc_dir = tdp / "arc_test_proj"
        shutil.copytree(kproj, base_arc_dir)
        base_arc_pcb = base_arc_dir / target_pcb.name
        ba = pcbnew.LoadBoard(str(base_arc_pcb))
        arc = pcbnew.PCB_ARC(ba)
        arc.SetNet(ba.FindNet("GND"))
        arc.SetLayer(ba.GetLayerID("In4.Cu"))
        arc.SetWidth(pcbnew.FromMM(0.20))
        arc.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(14.0), pcbnew.FromMM(3.0)))
        arc.SetMid(pcbnew.VECTOR2I(pcbnew.FromMM(14.5), pcbnew.FromMM(3.2)))
        arc.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(15.0), pcbnew.FromMM(3.0)))
        ba.Add(arc)
        pcbnew.SaveBoard(str(base_arc_pcb), ba)
        base_arc_pcb.with_suffix(".kicad_pro").write_bytes((kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pro").read_bytes())
        base_arc_pcb.with_suffix(".kicad_dru").write_bytes((kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_dru").read_bytes())
        rc21c, rep21c, _, _ = run_cli(V3_CLI, ["verify", "--base", str(base_arc_pcb), "--candidate", str(target_pcb), "--lib-root", str(hw_root)])
        arc_del_caught = rc21c == 1 and any("GATE5_UNAUTHORIZED_COPPER_MUTATION:mut=1" in g for g in rep21c.get("failed_gates", []))
        ok21 = ko_cu_caught and exp_zdel_rejected and arc_del_caught
        results.append({"test_id": "T21_V3_DEF_04_KEEPOUT_COPPER_LAYERS_ARC_AND_ZONE_DELETE_GUARD", "category": "V3_DEF_04_invariants", "defect_id": "V3-DEF-04", "tool_version": htc.ENGINE_VERSION, "passed": ok21, "subchecks": {"keepout_and_layers_gates": fg21a, "export_deleted_zone_rejected": exp_zdel_rejected, "arc_deleted_gates": rep21c.get("failed_gates")}})

        # T22: Blind outer F.Cu full pour rejected under `--strict-sipi` + byte-level sentinel rollback proof
        outer_pour_patch = tdp / "outer_pour_patch.json"
        p22 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p22["added_zones"] = [{
            "name": "FORBIDDEN_OUTER_FCU_FULL_POUR", "net": "GND", "layer": "F.Cu",
            "clearance_mm": 0.14, "min_thickness_mm": 0.10, "priority": 0,
            "pad_connection": "thermal", "island_removal": "always",
            "polygon_mm": [[0.35, 0.35], [29.65, 0.35], [29.65, 7.05], [0.35, 7.05]],
        }]
        outer_pour_patch.write_text(json.dumps(p22), encoding="utf-8")
        sentinel_22 = tdp / "sentinel_t22.kicad_pcb"
        sentinel_22.write_bytes(b"SENTINEL_T22_EXACT_BYTES_MUST_SURVIVE")
        s22_sha = sha256_file(sentinel_22)
        a22, tb22 = _mint_apply_auth("t22")
        rc22, rep22, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(outer_pour_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(a22), "--trusted-baseline", str(tb22), "--out", str(sentinel_22), "--strict-sipi"] + iso_flags,
        )
        ok22 = (
            rc22 == 1 and rep22.get("rolled_back") is True
            and any("GATE8_BLIND_OUTER_FULL_POUR" in g for g in rep22.get("failed_gates", []))
            and sha256_file(sentinel_22) == s22_sha and sha256_file(target_pcb) == orig_target_sha
        )
        results.append({"test_id": "T22_SIPI_BLIND_OUTER_POUR_BLOCKED_AND_SENTINEL_BYTE_ROLLBACK", "category": "sipi_and_rollback", "tool_version": htc.ENGINE_VERSION, "passed": ok22, "exit_code": rc22, "failed_gates": rep22.get("failed_gates"), "sentinel_bytes_identical": sha256_file(sentinel_22) == s22_sha, "target_bytes_identical": sha256_file(target_pcb) == orig_target_sha})

    passed_n = sum(1 for r in results if r["passed"])
    summary = {
        "suite": "EDA-03_IC01_R1_C_Historical22_NativeKiCad9_RegressionSuite",
        "engine_version": htc.ENGINE_VERSION,
        "execution_mode": "ISOLATED_TEST_MODE_NOT_PRODUCTION_ADMISSION",
        "production_trust_root_verified": False,
        "qa_admission_self_signed": False,
        "requires_independent_01_qa_signoff": True,
        "fixture_migration_note": "Positive fixtures migrated from deprecated v3.1.1 unsigned JSON to ephemeral ISOLATED_TEST_ONLY Ed25519 keys; zero security assertions weakened. Historical v3.1.1 results preserved in evidence/v311_2f10094_historical_22_results.json.",
        "kicad_cli_info": cli_info,
        "overall_status": "PASS" if passed_n == len(results) else "FAIL",
        "exit_code": 0 if passed_n == len(results) else 1,
        "elapsed_s": round(time.time() - t0_all, 2),
        "passed_count": passed_n,
        "total_count": len(results),
        "baseline_regression_passed": f"{sum(1 for r in results[:13] if r['passed'])}/13",
        "p0_and_v3_security_passed": f"{sum(1 for r in results[13:] if r['passed'])}/9",
        "results": results,
    }
    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    for fname in ("NATIVE_REGRESSION_RESULTS.json", "CLI_SECURITY_TEST_RESULTS.json", "phase_a_patch_engine_v3_qa_admission.json"):
        (ev_dir / fname).write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if passed_n == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
