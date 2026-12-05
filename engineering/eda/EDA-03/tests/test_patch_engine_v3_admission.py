#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1) — Comprehensive Native KiCad 9.0.9 Regression & CLI Security Test Suite (v3.1.1).

Reuses all 13 baseline tests (`T1..T13`) and adds 9 real P0-01 / P0-02 / V3-DEF-01A / V3-DEF-03 / V3-DEF-04
end-to-end CLI counterexamples & fault-injection tests (`T14..T22`) running natively on isolated KiCad 9.0.9 copies.

GOVERNANCE NOTE: Passing this suite is `06_EDA` defect-closure evidence ONLY — `06_EDA` NEVER self-signs
`QA_ADMISSION.json`; independent security admission belongs exclusively to `01_QA`.

Outputs:
  - `engineering/eda/EDA-03/evidence/CLI_SECURITY_TEST_RESULTS.json`
  - `engineering/eda/EDA-03/evidence/phase_a_patch_engine_v3_qa_admission.json`
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pcbnew

EDA03_ROOT = Path(__file__).resolve().parent.parent
EDA_ROOT = EDA03_ROOT.parent
TOOLS_DIR = EDA03_ROOT / "tools"
V2_CLI = EDA_ROOT / "EDA-02" / "scripts" / "apply_halo_v2_patch.py"
V3_CLI = TOOLS_DIR / "halo_patch_engine_v3.py"
LEGACY_PE_CLI = EDA_ROOT / "tools" / "patch_engine.py"
LEGACY_EXEC_CLI = EDA_ROOT / "tools" / "halo_eda_exec.py"
REPO_ROOT = EDA03_ROOT.parents[2]
R2_ZIP = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"

QA02_PCB1_CANONICAL_NETLIST_SHA256 = "3e478a9e3cc01282dd0c26bb3d659804edc4d2c05ea83f463298d40889b76691"

sys.path.insert(0, str(TOOLS_DIR))
import halo_patch_engine_v3 as hp3  # noqa: E402


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_cli(script: Path, args: List[str]) -> Tuple[int, Dict[str, Any], str]:
    cp = subprocess.run([sys.executable, str(script)] + args, capture_output=True, text=True)
    raw = cp.stdout
    idx = raw.find("{")
    try:
        payload = json.loads(raw[idx:]) if idx >= 0 else {"raw_stdout": raw.strip(), "raw_stderr": cp.stderr.strip()}
    except Exception:
        payload = {"raw_stdout": raw.strip(), "raw_stderr": cp.stderr.strip()}
    return cp.returncode, payload, cp.stderr.strip()


def write_master_auth_and_trusted_baseline(
    tdp: Path,
    prefix: str,
    target_manifest_path: Path,
    target_manifest_obj: Dict[str, Any],
    approval_id: str,
    allowed_operations: List[str],
    allowed_nets: List[str],
    authorized_objects: List[Dict[str, Any]],
    snapshot_version: str = "PRE-SNAP-TEST",
    approved_by: str = "00_MASTER",
    issuer_window: str = "00_MASTER",
    status: str = "APPROVED",
    expires_utc: str | None = None,
    tb_owner_window: str = "00_MASTER",
    corrupt_tb_auth_sha: bool = False,
) -> Tuple[Path, Path]:
    """Test harness helper simulating independent 00_MASTER external auth manifest + trusted baseline."""
    if expires_utc is None:
        expires_utc = (datetime.now(timezone.utc) + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    tm_sha = sha256_file(target_manifest_path)
    auth = {
        "schema": "halo_master_ripup_authorization_v1",
        "schema_version": "1.0.0",
        "approval_id": approval_id,
        "approved_by": approved_by,
        "issuer_window": issuer_window,
        "status": status,
        "snapshot_version": snapshot_version,
        "issued_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_utc": expires_utc,
        "target_binding": {
            "target_manifest_sha256": tm_sha,
            "pcb_sha256": target_manifest_obj["target_pcb_sha256"],
            "sch_sha256": target_manifest_obj["target_sch_sha256"],
            "netlist_sha256": target_manifest_obj["qa_canonical_netlist_sha256"],
            "pro_sha256": target_manifest_obj["target_pro_sha256"],
            "dru_sha256": target_manifest_obj["target_dru_sha256"],
        },
        "allowed_operations": allowed_operations,
        "allowed_nets": allowed_nets,
        "max_removed_tracks": max(1, len([o for o in authorized_objects if o.get("object_type") == "PCB_TRACK"])),
        "max_removed_vias": len([o for o in authorized_objects if o.get("object_type") == "PCB_VIA"]),
        "max_removed_arcs": len([o for o in authorized_objects if o.get("object_type") == "PCB_ARC"]),
        "authorized_objects": authorized_objects,
    }
    auth_p = tdp / f"{prefix}_master_auth.json"
    auth_p.write_text(json.dumps(auth, indent=2, ensure_ascii=False), encoding="utf-8")
    auth_sha = sha256_file(auth_p)
    if corrupt_tb_auth_sha:
        auth_sha = ("0" if auth_sha[0] != "0" else "1") + auth_sha[1:]

    tbase = {
        "schema": "halo_master_trusted_baseline_v1",
        "schema_version": "1.0.0",
        "owner_window": tb_owner_window,
        "snapshot_version": snapshot_version,
        "approved_ripup_authorizations": [
            {
                "approval_id": approval_id,
                "approved_by": approved_by,
                "status": status,
                "snapshot_version": snapshot_version,
                "target_pcb_sha256": target_manifest_obj["target_pcb_sha256"],
                "target_manifest_sha256": tm_sha,
                "auth_manifest_sha256": auth_sha,
            }
        ],
    }
    tb_p = tdp / f"{prefix}_trusted_baseline.json"
    tb_p.write_text(json.dumps(tbase, indent=2, ensure_ascii=False), encoding="utf-8")
    return auth_p, tb_p


def main() -> int:
    t0_all = time.time()
    results: List[Dict[str, Any]] = []
    cli_info = hp3.probe_kicad_cli()

    with tempfile.TemporaryDirectory(prefix="eda03_ic01_r1_sec_") as td:
        tdp = Path(td)
        with zipfile.ZipFile(R2_ZIP, "r") as zf:
            zf.extractall(tdp / "r2")

        hw_root = tdp / "r2" / "01_hardware_kicad"
        kproj = hw_root / "kicad_project"
        exec_pcb2 = tdp / "r2/06_execution_evidence/native_r6r2_validation_results/executed_inputs/01_hardware_kicad/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        shutil.copy2(exec_pcb2, kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb")
        target_pcb = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        pcb1_target = kproj / "PCB1_Right_Main_r6r2.kicad_pcb"
        orig_target_sha = sha256_file(target_pcb)

        # Freeze official external target manifest for PCB2 via CLI `freeze-manifest`
        ext_manifest_p = tdp / "PCB2_external_target_manifest.json"
        rc_fm, rep_fm, _ = run_cli(
            V3_CLI,
            ["freeze-manifest", "--target", str(target_pcb), "--out", str(ext_manifest_p), "--snapshot-version", "PRE-SNAP-TEST"],
        )
        assert rc_fm == 0 and ext_manifest_p.exists(), f"freeze-manifest failed: {rep_fm}"
        ext_manifest_obj = json.loads(ext_manifest_p.read_text(encoding="utf-8"))

        # Clean 1-zone solid GND pour candidate on In4.Cu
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

        # ==================== REUSED BASELINE SUITE (T1..T13) ====================

        # T1: Unified CLI `--pcb` + `--dry-run` + mandatory `--target-manifest` via `apply_halo_v2_patch.py`
        rc1, rep1, _ = run_cli(
            V2_CLI,
            ["apply", "--pcb", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--dry-run"],
        )
        ok1 = (
            rc1 == 2
            and rep1.get("status") == "NOT_RUN"
            and rep1.get("manifest_verified") is True
            and rep1.get("qa_admission_self_signed") is False
            and rep1["baseline_drc"]["warnings"] == 59
        )
        results.append({"test_id": "T1_CLI_PCB_ALIAS_DRY_RUN", "category": "baseline_regression", "passed": ok1, "exit_code": rc1, "observed": rep1.get("status")})

        # T2: Positive atomic apply via `--target` + `--target-manifest`
        out_clean = tdp / "out_ok" / "PCB2_patched.kicad_pcb"
        rc2, rep2, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_clean)],
        )
        ok2 = (
            rc2 == 0
            and rep2.get("status") == "PASS"
            and rep2.get("qa_admission_self_signed") is False
            and rep2.get("target_bytes_unchanged") is True
            and out_clean.exists()
            and rep2["hashes"]["cand_pre_refill_sha256"] != rep2["hashes"]["cand_post_refill_sha256"]
            and rep2["drc_after_err_short_warn_unconn"][0] == 0
            and rep2["drc_after_err_short_warn_unconn"][2] == 59
            and rep2["drc_after_err_short_warn_unconn"][3] <= 72
            and rep2["drc_normalized_diff"]["delta_by_bucket"]["exclusion"]["delta"] == 0
            and rep2["drc_normalized_diff"]["delta_by_bucket"]["warning"]["new_instances"] == 0
            and rep2["drc_normalized_diff"]["per_net_unconnected_regressed"] == {}
            and len(rep2.get("net_ledger", [])) >= 1
        )
        results.append({
            "test_id": "T2_POSITIVE_ATOMIC_APPLY",
            "category": "baseline_regression",
            "passed": ok2,
            "exit_code": rc2,
            "drc_before": rep2.get("drc_before_err_short_warn_unconn"),
            "drc_after": rep2.get("drc_after_err_short_warn_unconn"),
        })

        # T3: Tampered target `.kicad_pcb` SHA-256 (with sentinel output byte check)
        tampered_dir = tdp / "tampered_pcb"
        shutil.copytree(kproj, tampered_dir)
        t_pcb = tampered_dir / target_pcb.name
        t_pcb.write_bytes(t_pcb.read_bytes() + b"\n")
        t_pcb_sha_before = sha256_file(t_pcb)
        sentinel_t3 = tdp / "sentinel_t3.kicad_pcb"
        sentinel_t3.write_bytes(b"SENTINEL_T3_DO_NOT_OVERWRITE")
        s3_sha = sha256_file(sentinel_t3)
        rc3, rep3, _ = run_cli(
            V3_CLI,
            ["apply", "--pcb", str(t_pcb), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--out", str(sentinel_t3), "--lib-root", str(hw_root)],
        )
        ok3 = (
            rc3 == 1
            and rep3.get("failure_code") == "TARGET_PCB_SHA256_MISMATCH"
            and sha256_file(t_pcb) == t_pcb_sha_before
            and sha256_file(sentinel_t3) == s3_sha
        )
        results.append({"test_id": "T3_TAMPERED_PCB_SHA_REJECTED", "category": "baseline_regression", "passed": ok3, "exit_code": rc3, "failure_code": rep3.get("failure_code")})

        # T4: Tampered `.kicad_sch` SHA-256
        tampered_sch_dir = tdp / "tampered_sch"
        shutil.copytree(kproj, tampered_sch_dir)
        (tampered_sch_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").write_bytes((tampered_sch_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").read_bytes() + b"\n")
        out_t4 = tdp / "out_t4.kicad_pcb"
        rc4, rep4, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(tampered_sch_dir / target_pcb.name), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_t4), "--lib-root", str(hw_root)],
        )
        ok4 = (rc4 == 1 and rep4.get("failure_code") == "TARGET_MANIFEST_MISMATCH" and not out_t4.exists())
        results.append({"test_id": "T4_TAMPERED_SCH_SHA_REJECTED", "category": "baseline_regression", "passed": ok4, "exit_code": rc4, "failure_code": rep4.get("failure_code")})

        # T5: Missing `.kicad_sch` -> explicit `BLOCKED` (exit_code=3)
        missing_sch_dir = tdp / "missing_sch"
        shutil.copytree(kproj, missing_sch_dir)
        (missing_sch_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").unlink()
        out_t5 = tdp / "out_t5.kicad_pcb"
        rc5, rep5, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(missing_sch_dir / target_pcb.name), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_t5), "--lib-root", str(hw_root)],
        )
        ok5 = (rc5 == 3 and rep5.get("status") == "BLOCKED" and rep5.get("failure_code") == "MISSING_SCHEMATIC_PARITY_BLOCKED" and not out_t5.exists())
        results.append({"test_id": "T5_MISSING_SCH_EXPLICIT_BLOCKED", "category": "baseline_regression", "passed": ok5, "exit_code": rc5, "failure_code": rep5.get("failure_code")})

        # T6: Tampered `.kicad_dru` rule relaxation
        tampered_dru_dir = tdp / "tampered_dru"
        shutil.copytree(kproj, tampered_dru_dir)
        dru_f = tampered_dru_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_dru"
        dru_f.write_text(dru_f.read_text(encoding="utf-8").replace("0.09mm", "0.05mm"), encoding="utf-8")
        out_t6 = tdp / "out_t6.kicad_pcb"
        rc6, rep6, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(tampered_dru_dir / target_pcb.name), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_t6), "--lib-root", str(hw_root)],
        )
        ok6 = (rc6 == 1 and rep6.get("failure_code") == "TARGET_MANIFEST_MISMATCH" and not out_t6.exists())
        results.append({"test_id": "T6_TAMPERED_DRU_REJECTED", "category": "baseline_regression", "passed": ok6, "exit_code": rc6, "failure_code": rep6.get("failure_code")})

        # T7: Injected DRC error / short -> atomic rollback
        bad_err_patch = tdp / "bad_err_patch.json"
        pd7 = json.loads(valid_patch.read_text(encoding="utf-8"))
        pd7["added_tracks"].append({"net": "GND", "layer": "F.Cu", "width_mm": 0.04, "x1": 0.02, "y1": 0.02, "x2": 2.0, "y2": 0.02})
        bad_err_patch.write_text(json.dumps(pd7), encoding="utf-8")
        out_t7 = tdp / "out_t7.kicad_pcb"
        rc7, rep7, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(bad_err_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_t7)],
        )
        ok7 = (rc7 == 1 and rep7.get("rolled_back") is True and any("GATE2_NEW_DRC_ERRORS" in g for g in rep7.get("failed_gates", [])) and not out_t7.exists())
        results.append({"test_id": "T7_INJECTED_DRC_ERROR_ROLLED_BACK", "category": "baseline_regression", "passed": ok7, "exit_code": rc7, "failed_gates": rep7.get("failed_gates")})

        # T8: Injected new DRC warning (floating `track_dangling` stub) -> atomic rollback
        bad_warn_patch = tdp / "bad_warn_patch.json"
        pd8 = json.loads(valid_patch.read_text(encoding="utf-8"))
        pd8["added_zones"] = []
        pd8["added_tracks"] = [{"net": "3V3", "layer": "In2.Cu", "width_mm": 0.12, "x1": 14.0, "y1": 3.5, "x2": 15.5, "y2": 3.5}]
        bad_warn_patch.write_text(json.dumps(pd8), encoding="utf-8")
        out_t8 = tdp / "out_t8.kicad_pcb"
        rc8, rep8, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(bad_warn_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_t8)],
        )
        ok8 = (rc8 == 1 and rep8.get("rolled_back") is True and any("GATE3_NEW_DRC_WARNINGS" in g for g in rep8.get("failed_gates", [])) and not out_t8.exists())
        results.append({"test_id": "T8_INJECTED_NEW_WARNING_ROLLED_BACK", "category": "baseline_regression", "passed": ok8, "exit_code": rc8, "failed_gates": rep8.get("failed_gates")})

        # T9: Unauthorized rip-up & unauthorized blind/buried via -> immediate rejection
        unauth_rip_patch = tdp / "unauth_rip.json"
        pd9 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd9["removed_whitelisted_tracks"] = [{"net": "3V3", "layer": "F.Cu", "width_mm": 0.2, "x1": 1.0, "y1": 1.0, "x2": 2.0, "y2": 1.0}]
        unauth_rip_patch.write_text(json.dumps(pd9), encoding="utf-8")
        rc9a, rep9a, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(unauth_rip_patch), "--target-manifest", str(ext_manifest_p), "--out", str(tdp / "out_9a.kicad_pcb")],
        )

        unauth_bb_patch = tdp / "unauth_bb.json"
        pd9b = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd9b["added_vias"] = [{"net": "GND", "via_type": int(pcbnew.VIATYPE_BLIND_BURIED), "top_layer": "F.Cu", "bot_layer": "In1.Cu", "x": 15.0, "y": 3.5, "diameter_mm": 0.35, "drill_mm": 0.20}]
        unauth_bb_patch.write_text(json.dumps(pd9b), encoding="utf-8")
        rc9b, rep9b, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(unauth_bb_patch), "--target-manifest", str(ext_manifest_p), "--out", str(tdp / "out_9b.kicad_pcb")],
        )

        ok9 = (
            rc9a == 1 and rep9a.get("failure_code") == "MISSING_EXTERNAL_AUTH_MANIFEST"
            and rc9b == 1 and rep9b.get("failure_code") == "UNAUTHORIZED_BLIND_BURIED_VIA"
        )
        results.append({
            "test_id": "T9_UNAUTHORIZED_RIPUP_AND_BBVIA_REJECTED",
            "category": "baseline_regression",
            "passed": ok9,
            "ripup_code": rep9a.get("failure_code"),
            "bbvia_code": rep9b.get("failure_code"),
        })

        # Collect live tracks with exact KiCad UUIDs on PCB2 for T10, T17..T20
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

        # T10: Valid external MASTER auth rip-up causing unconnected regression -> GATE4 rollback (both total & per-net!)
        auth10, tb10 = write_master_auth_and_trusted_baseline(
            tdp, "t10", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T10-RIPUP-REGRESS",
            allowed_operations=["ripup_track"],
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
        rc10, rep10, _ = run_cli(
            V3_CLI,
            [
                "apply", "--target", str(target_pcb), "--patch", str(reg_patch),
                "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth10),
                "--trusted-baseline", str(tb10), "--out", str(out_t10),
            ],
        )
        ok10 = (
            rc10 == 1
            and rep10.get("rolled_back") is True
            and any("GATE4_UNCONNECTED_REGRESSION" in g for g in rep10.get("failed_gates", []))
            and any("GATE4_PER_NET_UNCONNECTED_REGRESSION" in g for g in rep10.get("failed_gates", []))
            and not out_t10.exists()
        )
        results.append({
            "test_id": "T10_UNCONNECTED_REGRESSION_ROLLED_BACK",
            "category": "baseline_regression",
            "passed": ok10,
            "exit_code": rc10,
            "victim_net": victim_net,
            "failed_gates": rep10.get("failed_gates"),
        })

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
        rc11, rep11, _ = run_cli(V3_CLI, ["verify", "--base", str(target_pcb), "--candidate", str(cand_mut), "--lib-root", str(hw_root)])
        fg11 = rep11.get("failed_gates", [])
        ok11 = (
            rc11 == 1
            and any("GATE6_RULES_FOOTPRINTS_KEEPOUTS_OR_LAYERS_CHANGED" in g for g in fg11)
            and any("GATE7_NETLIST_PARITY_CHANGED" in g and "qa_nl_ok=False" in g for g in fg11)
            and any("GATE8_FORBIDDEN_008004_PASSIVE" in g for g in fg11)
        )
        results.append({"test_id": "T11_FP_MOVE_PADNET_AND_008004_DETECTED", "category": "baseline_regression", "passed": ok11, "exit_code": rc11, "failed_gates": fg11})

        # T12: Bit-for-bit `01_QA` canonical `netlist_sha256` alignment on PCB1 + `--whitelist-nets` enforcement
        b_pcb1 = pcbnew.LoadBoard(str(pcb1_target))
        pcb1_manifest = hp3.build_target_manifest(pcb1_target, b_pcb1, explicit_lib_root=hw_root)
        qa_hash_match = pcb1_manifest["qa_admission_target_hashes"]["netlist_sha256"] == QA02_PCB1_CANONICAL_NETLIST_SHA256
        out_t12 = tdp / "out_t12.kicad_pcb"
        wl_patch = tdp / "wl_out_patch.json"
        pd12 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd12["added_tracks"] = [{"net": "GND", "layer": "In4.Cu", "width_mm": 0.20, "x1": 14.0, "y1": 3.5, "x2": 15.0, "y2": 3.5}]
        wl_patch.write_text(json.dumps(pd12), encoding="utf-8")
        rc12, rep12, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(wl_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_t12), "--whitelist-nets", "3V3"],
        )
        ok12 = (
            qa_hash_match
            and rc12 == 1
            and rep12.get("rolled_back") is True
            and any("GATE5_UNAUTHORIZED_COPPER_MUTATION" in g and "out_wl=['GND']" in g for g in rep12.get("failed_gates", []))
            and not out_t12.exists()
        )
        results.append({
            "test_id": "T12_QA02_CANONICAL_HASH_AND_WHITELIST_GATE",
            "category": "baseline_regression",
            "passed": ok12,
            "pcb1_qa02_netlist_sha_exact_match": qa_hash_match,
            "whitelist_exit_code": rc12,
        })

        # T13: Strict SI/PI thin-power daisy-chain guard + 05_SCM via-in-pad & 0.40mm ring guard
        thin_pwr_patch = tdp / "thin_pwr_patch.json"
        pd13a = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd13a["added_tracks"] = [{"net": "GND", "layer": "In4.Cu", "width_mm": 0.10, "x1": 10.0, "y1": 3.5, "x2": 13.5, "y2": 3.5}]
        thin_pwr_patch.write_text(json.dumps(pd13a), encoding="utf-8")
        out_t13a = tdp / "out_t13a.kicad_pcb"
        rc13a, rep13a, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(thin_pwr_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_t13a), "--strict-sipi"],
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
        rc13b, rep13b, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(vip_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_t13b), "--enforce-process-rules"],
        )
        ok13 = (
            rc13a == 1 and any("GATE8_THIN_POWER_DAISY_CHAIN" in g for g in rep13a.get("failed_gates", [])) and not out_t13a.exists()
            and rc13b == 1 and any("GATE8_NEW_VIA_IN_PAD_FORBIDDEN" in g for g in rep13b.get("failed_gates", []))
            and any("GATE8_VIA_BELOW_PROCESS_MIN" in g for g in rep13b.get("failed_gates", [])) and not out_t13b.exists()
        )
        results.append({"test_id": "T13_STRICT_SIPI_AND_SCM_PROCESS_GUARDS", "category": "baseline_regression", "passed": ok13, "thin_rc": rc13a, "vip_rc": rc13b})

        # ==================== NEW P0-01 COUNTEREXAMPLES & E2E CLI TESTS (T14..T16) ====================

        # T14: Missing CLI --target-manifest, empty manifest, blank manifest, self-referential manifest, and Python API default None
        out_t14 = tdp / "out_t14.kicad_pcb"
        rc14a, _, err14a = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--out", str(out_t14)])
        empty_m = tdp / "empty_manifest.json"
        empty_m.write_text("{}", encoding="utf-8")
        rc14b, rep14b, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(empty_m), "--out", str(out_t14)])
        blank_m = tdp / "blank_manifest.json"
        blank_m.write_text("   \n", encoding="utf-8")
        rc14c, rep14c, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(blank_m), "--out", str(out_t14)])
        rc14d, rep14d, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(valid_patch), "--out", str(out_t14)])
        rep14e = hp3.apply_patch_v3(target_pcb, valid_patch, out_t14, target_manifest_path=None)
        ok14 = (
            rc14a != 0 and "--target-manifest" in err14a
            and rc14b == 1 and rep14b.get("failure_code") == "MISSING_OR_EMPTY_EXTERNAL_TARGET_MANIFEST"
            and rc14c == 1 and rep14c.get("failure_code") == "EMPTY_TARGET_MANIFEST"
            and rc14d == 1 and rep14d.get("failure_code") == "SELF_REFERENTIAL_TARGET_MANIFEST"
            and rep14e.get("exit_code") == 1 and rep14e.get("failure_code") == "MISSING_TARGET_MANIFEST"
            and not out_t14.exists()
            and sha256_file(target_pcb) == orig_target_sha
        )
        results.append({
            "test_id": "T14_P0_01_MISSING_EMPTY_SELFREF_AND_API_DEFAULT_MANIFEST_REJECTED",
            "category": "P0_01_security",
            "defect_id": "P0-01 / V3-DEF-02",
            "passed": ok14,
            "subchecks": {
                "cli_missing_flag_rc": rc14a,
                "empty_json_code": rep14b.get("failure_code"),
                "blank_file_code": rep14c.get("failure_code"),
                "self_ref_code": rep14d.get("failure_code"),
                "python_api_none_code": rep14e.get("failure_code"),
            },
        })

        # T15: Incomplete manifest, invalid SHA format, version mismatch, AND exact QA-V3-ADV-02 exploit (patch omitting target_manifest on relaxed DRU + tampered SCH!)
        inc_m = tdp / "incomplete_manifest.json"
        m_inc = copy.deepcopy(ext_manifest_obj)
        del m_inc["target_dru_sha256"]
        inc_m.write_text(json.dumps(m_inc), encoding="utf-8")
        rc15a, rep15a, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(inc_m), "--out", str(tdp / "out_15a.kicad_pcb")])

        badsha_m = tdp / "badsha_manifest.json"
        m_bsha = copy.deepcopy(ext_manifest_obj)
        m_bsha["target_sch_sha256"] = "not-a-valid-64-hex-sha"
        badsha_m.write_text(json.dumps(m_bsha), encoding="utf-8")
        rc15b, rep15b, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(badsha_m), "--out", str(tdp / "out_15b.kicad_pcb")])

        badver_m = tdp / "badver_manifest.json"
        m_bver = copy.deepcopy(ext_manifest_obj)
        m_bver["manifest_version"] = "0.9.0-stale"
        badver_m.write_text(json.dumps(m_bver), encoding="utf-8")
        rc15c, rep15c, _ = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(badver_m), "--out", str(tdp / "out_15c.kicad_pcb")])

        # Exact QA-V3-ADV-02 exploit: patch omits target_manifest entirely + target DRU relaxed (0.09->0.05mm) + SCH tampered!
        adv2_dir = tdp / "adv2_tampered_both"
        shutil.copytree(kproj, adv2_dir)
        (adv2_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_dru").write_text((adv2_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_dru").read_text(encoding="utf-8").replace("0.09mm", "0.05mm"), encoding="utf-8")
        (adv2_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").write_bytes((adv2_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").read_bytes() + b"\n")
        patch_no_tm = tdp / "patch_omitting_target_manifest.json"
        p_notm = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        del p_notm["target_manifest"]
        patch_no_tm.write_text(json.dumps(p_notm), encoding="utf-8")
        out_15d = tdp / "out_15d.kicad_pcb"
        rc15d, rep15d, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(adv2_dir / target_pcb.name), "--patch", str(patch_no_tm), "--target-manifest", str(ext_manifest_p), "--out", str(out_15d), "--lib-root", str(hw_root)],
        )
        # Also test patch omitting target_manifest even against UNMODIFIED board -> MUST still reject!
        out_15e = tdp / "out_15e.kicad_pcb"
        rc15e, rep15e, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(patch_no_tm), "--target-manifest", str(ext_manifest_p), "--out", str(out_15e)],
        )
        ok15 = (
            rc15a == 1 and rep15a.get("failure_code") == "INCOMPLETE_TARGET_MANIFEST"
            and rc15b == 1 and rep15b.get("failure_code") == "INVALID_TARGET_MANIFEST_SHA"
            and rc15c == 1 and rep15c.get("failure_code") == "TARGET_MANIFEST_VERSION_MISMATCH"
            and rc15d == 1 and rep15d.get("failure_code") == "TARGET_MANIFEST_MISMATCH" and not out_15d.exists()
            and rc15e == 1 and rep15e.get("failure_code") == "PATCH_MISSING_OR_EMPTY_PATCH_TARGET_MANIFEST" and not out_15e.exists()
        )
        results.append({
            "test_id": "T15_P0_01_INCOMPLETE_BADSHA_VERSION_AND_QA_ADV02_EXPLOIT_BLOCKED",
            "category": "P0_01_security",
            "defect_id": "P0-01 / V3-DEF-02",
            "passed": ok15,
            "subchecks": {
                "incomplete": rep15a.get("failure_code"),
                "bad_sha": rep15b.get("failure_code"),
                "bad_version": rep15c.get("failure_code"),
                "qa_adv02_tampered_both": rep15d.get("failure_code"),
                "patch_missing_tm_clean_board": rep15e.get("failure_code"),
            },
        })

        # T16: Protected library tree missing + ALL alternative CLI entrypoints locked down (ZERO bypass!)
        nolib_root = tdp / "nolib_stage"
        shutil.copytree(kproj, nolib_root / "kicad_project")
        # Copy symbols only, omit footprints/ to simulate QA-V3-08!
        if (hw_root / "symbols").exists():
            shutil.copytree(hw_root / "symbols", nolib_root / "symbols")
        out_16a = tdp / "out_16a.kicad_pcb"
        rc16a, rep16a, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(nolib_root / "kicad_project" / target_pcb.name), "--patch", str(valid_patch), "--target-manifest", str(ext_manifest_p), "--out", str(out_16a), "--lib-root", str(nolib_root)],
        )
        # Try bypassing via apply_halo_v2_patch.py, tools/patch_engine.py (--no-drc or no manifest), tools/halo_eda_exec.py, halo_v3_sipi_router.py
        rc16b, _, _ = run_cli(V2_CLI, ["apply", "--pcb", str(target_pcb), "--patch", str(valid_patch), "--out", str(tdp / "out_16b.kicad_pcb")])
        rc16c, _, _ = run_cli(LEGACY_PE_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--no-drc", "--out", str(tdp / "out_16c.kicad_pcb")])
        rc16d, _, _ = run_cli(LEGACY_EXEC_CLI, ["apply-patch", "--target", str(target_pcb), "--patch", str(valid_patch), "--no-drc", "--out", str(tdp / "out_16d.kicad_pcb")])
        rc16e, _, _ = run_cli(TOOLS_DIR / "halo_v3_sipi_router.py", ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(tdp / "out_16e.kicad_pcb"), "--workdir", str(tdp / "wd_16e")])
        ok16 = (
            rc16a == 1 and rep16a.get("failure_code") == "TARGET_MANIFEST_MISMATCH" and not out_16a.exists()
            and rc16b != 0 and not (tdp / "out_16b.kicad_pcb").exists()
            and rc16c != 0 and not (tdp / "out_16c.kicad_pcb").exists()
            and rc16d != 0 and not (tdp / "out_16d.kicad_pcb").exists()
            and rc16e != 0 and not (tdp / "out_16e.kicad_pcb").exists()
        )
        results.append({
            "test_id": "T16_P0_01_PROTECTED_LIBS_AND_ALL_ALT_CLI_BYPASSES_BLOCKED",
            "category": "P0_01_security",
            "defect_id": "P0-01 / V3-DEF-02",
            "passed": ok16,
            "subchecks": {
                "missing_footprints_code": rep16a.get("failure_code"),
                "v2_cli_rc": rc16b,
                "legacy_pe_rc": rc16c,
                "legacy_exec_rc": rc16d,
                "sipi_router_cli_rc": rc16e,
            },
        })

        # ==================== NEW P0-02 COUNTEREXAMPLES & E2E CLI TESTS (T17..T19) ====================

        # T17: Exact QA-V3-ADV-01 exploit (forged approval_id inside patch JSON) + missing trusted baseline + self-approved 06_EDA auth + tampered auth SHA
        gnd_victim = net_tracks_live["GND"][0]
        forged_patch = tdp / "forged_patch.json"
        pf17 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pf17["authorized_ripup_whitelist"] = {"approval_id": "FORGED_SELF_APPROVAL_999", "approved_by": "00_MASTER", "authorized_tracks": []}
        pf17["removed_whitelisted_tracks"] = [gnd_victim]
        forged_patch.write_text(json.dumps(pf17), encoding="utf-8")

        sentinel_17 = tdp / "sentinel_t17.kicad_pcb"
        sentinel_17.write_bytes(b"SENTINEL_T17_PROTECTED")
        s17_sha = sha256_file(sentinel_17)

        # 17a: Forged approval_id inside patch, NO external auth manifest
        rc17a, rep17a, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--out", str(sentinel_17)],
        )
        # 17b: External auth manifest WITHOUT --trusted-baseline
        auth17_good, tb17_corrupt = write_master_auth_and_trusted_baseline(
            tdp, "t17_corrupt", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T17-GND-TEST",
            allowed_operations=["ripup_track"], allowed_nets=["GND"], authorized_objects=[gnd_victim],
            corrupt_tb_auth_sha=True,
        )
        rc17b, rep17b, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth17_good), "--out", str(sentinel_17)],
        )
        # 17c: External auth manifest whose SHA does NOT match --trusted-baseline (forged/tampered auth!)
        rc17c, rep17c, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth17_good), "--trusted-baseline", str(tb17_corrupt), "--out", str(sentinel_17)],
        )
        # 17d: Self-approved auth manifest issued by `06_EDA` instead of `00_MASTER`
        auth17_self, tb17_self = write_master_auth_and_trusted_baseline(
            tdp, "t17_self", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T17-SELF-06",
            allowed_operations=["ripup_track"], allowed_nets=["GND"], authorized_objects=[gnd_victim],
            approved_by="06_EDA", issuer_window="06_EDA", tb_owner_window="06_EDA",
        )
        rc17d, rep17d, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth17_self), "--trusted-baseline", str(tb17_self), "--out", str(sentinel_17)],
        )
        ok17 = (
            rc17a == 1 and rep17a.get("failure_code") == "MISSING_EXTERNAL_AUTH_MANIFEST"
            and rc17b == 1 and rep17b.get("failure_code") == "MISSING_TRUSTED_BASELINE"
            and rc17c == 1 and rep17c.get("failure_code") == "AUTH_NOT_BOUND_IN_TRUSTED_BASELINE"
            and rc17d == 1 and rep17d.get("failure_code") == "UNTRUSTED_BASELINE_ISSUER"
            and sha256_file(sentinel_17) == s17_sha
            and sha256_file(target_pcb) == orig_target_sha
        )
        results.append({
            "test_id": "T17_P0_02_FORGED_SELF_APPROVAL_AND_UNBOUND_AUTH_REJECTED",
            "category": "P0_02_security",
            "defect_id": "P0-02 / V3-DEF-01B",
            "passed": ok17,
            "subchecks": {
                "patch_forged_no_ext_auth": rep17a.get("failure_code"),
                "missing_trusted_baseline": rep17b.get("failure_code"),
                "tampered_auth_sha_vs_tb": rep17c.get("failure_code"),
                "self_issued_06_eda_auth": rep17d.get("failure_code"),
            },
        })

        # T18: Expired auth, stale snapshot version, out-of-scope operation, out-of-scope net, and object ID mismatch
        # 18a: Expired auth
        auth18a, tb18a = write_master_auth_and_trusted_baseline(
            tdp, "t18a_exp", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T18A-EXPIRED",
            allowed_operations=["ripup_track"], allowed_nets=["GND"], authorized_objects=[gnd_victim],
            expires_utc="2020-01-01T00:00:00Z",
        )
        rc18a, rep18a, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18a), "--trusted-baseline", str(tb18a), "--out", str(tdp / "out_18a.kicad_pcb")],
        )
        # 18b: Stale snapshot version mismatch (auth/tb say SNAP-0-EXPIRED vs target_manifest PRE-SNAP-TEST)
        auth18b, tb18b = write_master_auth_and_trusted_baseline(
            tdp, "t18b_snap", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T18B-STALE",
            allowed_operations=["ripup_track"], allowed_nets=["GND"], authorized_objects=[gnd_victim],
            snapshot_version="SNAP-0-STALE",
        )
        rc18b, rep18b, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18b), "--trusted-baseline", str(tb18b), "--out", str(tdp / "out_18b.kicad_pcb")],
        )
        # 18c: Operation out of scope (auth allows only ripup_track, patch tries to remove a via!)
        live_via_obj = None
        for v in b_orig.GetTracks():
            if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND":
                p = v.GetPosition()
                live_via_obj = {
                    "object_type": "PCB_VIA", "object_id": v.m_Uuid.AsString(), "net": "GND",
                    "via_type": int(v.GetViaType()), "top_layer": b_orig.GetLayerName(v.TopLayer()), "bot_layer": b_orig.GetLayerName(v.BottomLayer()),
                    "x": round(pcbnew.ToMM(p.x), 4), "y": round(pcbnew.ToMM(p.y), 4),
                    "diameter_mm": round(pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)), 4), "drill_mm": round(pcbnew.ToMM(v.GetDrill()), 4),
                }
                break
        via_rip_patch = tdp / "via_rip_patch.json"
        p18c = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p18c["removed_whitelisted_vias"] = [live_via_obj]
        via_rip_patch.write_text(json.dumps(p18c), encoding="utf-8")
        auth18c, tb18c = write_master_auth_and_trusted_baseline(
            tdp, "t18c_op", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T18C-TRACKONLY",
            allowed_operations=["ripup_track"], allowed_nets=["GND"], authorized_objects=[gnd_victim],
        )
        rc18c, rep18c, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(via_rip_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18c), "--trusted-baseline", str(tb18c), "--out", str(tdp / "out_18c.kicad_pcb")],
        )
        # 18d: Net out of scope (auth allows only victim_net, patch tries to remove GND track!)
        auth18d, tb18d = write_master_auth_and_trusted_baseline(
            tdp, "t18d_net", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T18D-NETSCOPE",
            allowed_operations=["ripup_track"], allowed_nets=[victim_net], authorized_objects=[victim_objs[0]],
        )
        rc18d, rep18d, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(forged_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18d), "--trusted-baseline", str(tb18d), "--out", str(tdp / "out_18d.kicad_pcb")],
        )
        # 18e: Same allowed net (`GND`), WRONG object (auth approves GND[0], patch tries to remove GND[1]!)
        gnd_other = net_tracks_live["GND"][1]
        obj_mismatch_patch = tdp / "obj_mismatch_patch.json"
        p18e = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p18e["removed_whitelisted_tracks"] = [gnd_other]
        obj_mismatch_patch.write_text(json.dumps(p18e), encoding="utf-8")
        auth18e, tb18e = write_master_auth_and_trusted_baseline(
            tdp, "t18e_obj", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T18E-OBJMATCH",
            allowed_operations=["ripup_track"], allowed_nets=["GND"], authorized_objects=[gnd_victim],
        )
        rc18e, rep18e, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(obj_mismatch_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18e), "--trusted-baseline", str(tb18e), "--out", str(tdp / "out_18e.kicad_pcb")],
        )
        # 18f: Exact authorized geometry, WRONG/tampered object_id UUID -> AUTH_OBJECT_ID_MISMATCH
        bad_uid_victim = copy.deepcopy(gnd_victim)
        bad_uid_victim["object_id"] = "00000000-0000-0000-0000-00000000dead"
        bad_uid_patch = tdp / "bad_uid_patch.json"
        p18f = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p18f["removed_whitelisted_tracks"] = [bad_uid_victim]
        bad_uid_patch.write_text(json.dumps(p18f), encoding="utf-8")
        rc18f, rep18f, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(bad_uid_patch), "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth18e), "--trusted-baseline", str(tb18e), "--out", str(tdp / "out_18f.kicad_pcb")],
        )
        ok18 = (
            rc18a == 1 and rep18a.get("failure_code") == "AUTH_MANIFEST_EXPIRED"
            and rc18b == 1 and rep18b.get("failure_code") == "AUTH_SNAPSHOT_VERSION_MISMATCH"
            and rc18c == 1 and rep18c.get("failure_code") == "AUTH_OPERATION_OUT_OF_SCOPE"
            and rc18d == 1 and rep18d.get("failure_code") == "AUTH_NET_OUT_OF_SCOPE"
            and rc18e == 1 and rep18e.get("failure_code") in ("AUTH_OBJECT_MISMATCH", "AUTH_OBJECT_ID_MISMATCH")
            and rc18f == 1 and rep18f.get("failure_code") == "AUTH_OBJECT_ID_MISMATCH"
        )
        results.append({
            "test_id": "T18_P0_02_EXPIRED_STALE_OUTOFSCOPE_AND_OBJECT_MISMATCH_REJECTED",
            "category": "P0_02_security",
            "defect_id": "P0-02 / V3-DEF-01B",
            "passed": ok18,
            "subchecks": {
                "expired": rep18a.get("failure_code"),
                "stale_snapshot": rep18b.get("failure_code"),
                "op_out_of_scope": rep18c.get("failure_code"),
                "net_out_of_scope": rep18d.get("failure_code"),
                "object_mismatch": rep18e.get("failure_code"),
                "object_id_uuid_mismatch": rep18f.get("failure_code"),
            },
        })

        # T19: POSITIVE end-to-end KiCad 9.0.9 authorized rip-up + clean 2-segment split replacement + native save/reload! (Closes V3-DEF-01A & P0-02 positive proof!)
        # Pick a clean straight segment >= 0.40mm on victim_net, rip it up by exact UUID using b.Delete(), and replace with 2 collinear half-segments (100% DRC-clean, identical connectivity, distinct copper multiset!)
        target_seg = sorted(victim_objs, key=lambda s: -s["len_mm"])[0]
        mx = round((target_seg["x1"] + target_seg["x2"]) / 2.0, 4)
        my = round((target_seg["y1"] + target_seg["y2"]) / 2.0, 4)
        auth19, tb19 = write_master_auth_and_trusted_baseline(
            tdp, "t19_pos", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T19-POS-RIPUP",
            allowed_operations=["ripup_track"],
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
        rc19, rep19, _ = run_cli(
            V3_CLI,
            [
                "apply", "--target", str(target_pcb), "--patch", str(pos_rip_patch),
                "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth19),
                "--trusted-baseline", str(tb19), "--out", str(out_t19),
            ],
        )
        # Reload saved KiCad 9 board natively to prove persisted copper & zero SWIG corruption!
        reloaded_ok = False
        if out_t19.exists():
            b_rel = pcbnew.LoadBoard(str(out_t19))
            rel_tks = {hp3.track_key(b_rel, t) for t in b_rel.GetTracks() if t.GetClass() == "PCB_TRACK"}
            old_tk = hp3._norm_track_dict(target_seg)
            new_tk1 = hp3._norm_track_dict(p19["added_tracks"][0])
            new_tk2 = hp3._norm_track_dict(p19["added_tracks"][1])
            reloaded_ok = (old_tk not in rel_tks) and (new_tk1 in rel_tks) and (new_tk2 in rel_tks)
        ok19 = (
            rc19 == 0
            and rep19.get("status") == "PASS"
            and rep19.get("external_auth_verified") is True
            and rep19.get("applied", {}).get("whitelisted_tracks_removed") == 1
            and rep19.get("applied", {}).get("tracks") == 2
            and rep19.get("applied", {}).get("unauthorized_copper_mutated_count") == 0
            and rep19.get("drc_after_err_short_warn_unconn") == [0, 0, 59, 72]
            and rep19.get("drc_normalized_diff", {}).get("per_net_unconnected_regressed") == {}
            and reloaded_ok
            and sha256_file(target_pcb) == orig_target_sha
        )
        results.append({
            "test_id": "T19_V3_DEF_01A_POSITIVE_AUTHORIZED_RIPUP_REROUTE_AND_NATIVE_SAVE",
            "category": "P0_02_and_V3_DEF_01A",
            "defect_id": "V3-DEF-01A / P0-02",
            "passed": ok19,
            "exit_code": rc19,
            "reloaded_copper_verified": reloaded_ok,
            "drc_after": rep19.get("drc_after_err_short_warn_unconn"),
            "approval_id": (rep19.get("external_auth_summary") or {}).get("approval_id"),
        })

        # ==================== V3-DEF-03, V3-DEF-04 & SI/PI / ROLLBACK TESTS (T20..T22) ====================

        # T20: Per-net unconnected masking test (V3-DEF-03):
        # Rip up 1 connected segment on victim_net (so victim_net regresses 0 -> 1+) while ALSO pouring a big GND zone
        # (Wait: even if GND closes 0 or >1, GATE4_PER_NET_UNCONNECTED_REGRESSION MUST fire specifically for victim_net!)
        auth20, tb20 = write_master_auth_and_trusted_baseline(
            tdp, "t20_pernet", ext_manifest_p, ext_manifest_obj,
            approval_id="MASTER-T20-PERNET",
            allowed_operations=["ripup_track"],
            allowed_nets=[victim_net],
            authorized_objects=[target_seg],
        )
        pernet_patch = tdp / "pernet_mask_patch.json"
        p20 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p20["removed_whitelisted_tracks"] = [target_seg]
        pernet_patch.write_text(json.dumps(p20), encoding="utf-8")
        sentinel_20 = tdp / "sentinel_t20.kicad_pcb"
        sentinel_20.write_bytes(b"SENTINEL_T20_BYTE_ROLLBACK")
        s20_sha = sha256_file(sentinel_20)
        rc20, rep20, _ = run_cli(
            V3_CLI,
            [
                "apply", "--target", str(target_pcb), "--patch", str(pernet_patch),
                "--target-manifest", str(ext_manifest_p), "--auth-manifest", str(auth20),
                "--trusted-baseline", str(tb20), "--out", str(sentinel_20),
            ],
        )
        per_net_reg = rep20.get("drc_normalized_diff", {}).get("per_net_unconnected_regressed", {})
        # T20b: Explicit total-count-masking proof on real board (total unconnected drops 72 -> 70 via GND improvement,
        # while victim_net regresses 0 -> 1 -> GATE4_PER_NET_UNCONNECTED_REGRESSION MUST catch it!)
        from collections import Counter as _Counter
        _b_empty = {k: _Counter() for k in ("short", "rule_error", "warning", "exclusion", "unconnected", "schematic_parity")}
        _d0_mask = {"normalized_buckets": {**_b_empty, "unconnected": _Counter({f"u{i}": 1 for i in range(72)})}, "unconnected_by_net": {"GND": 25, victim_net: 0}}
        _d1_mask = {"normalized_buckets": {**_b_empty, "unconnected": _Counter({f"u{i}": 1 for i in range(70)})}, "unconnected_by_net": {"GND": 22, victim_net: 1}}
        _ev_mask = hp3._evaluate_8gates(b_orig, b_orig, _d0_mask, _d1_mask, _Counter(), _Counter(), _Counter(), True, True, hp3.load_process_rules_from_manifest(None))
        _mask_caught = (
            victim_net in _ev_mask["per_net_unconnected_regressed"]
            and any("GATE4_PER_NET_UNCONNECTED_REGRESSION" in g for g in _ev_mask["failed_gates"])
            and not any(g.startswith("GATE4_UNCONNECTED_REGRESSION:") for g in _ev_mask["failed_gates"])
        )
        ok20 = (
            rc20 == 1
            and rep20.get("rolled_back") is True
            and victim_net in per_net_reg
            and any("GATE4_PER_NET_UNCONNECTED_REGRESSION" in g for g in rep20.get("failed_gates", []))
            and _mask_caught
            and sha256_file(sentinel_20) == s20_sha
        )
        results.append({
            "test_id": "T20_V3_DEF_03_PER_NET_UNCONNECTED_REGRESSION_AND_FINGERPRINT_DIFF",
            "category": "V3_DEF_03_regression",
            "defect_id": "V3-DEF-03",
            "passed": ok20,
            "exit_code": rc20,
            "per_net_unconnected_regressed": per_net_reg,
            "total_drop_masking_caught": _mask_caught,
            "failed_gates": rep20.get("failed_gates"),
        })

        # T21: V3-DEF-04 Structural invariants: Keepout rule-area mutation, copper layer change, PCB_ARC deletion, & zone deletion on export/verify!
        # 21a: Keepout rule-area added + copper layer count mutated -> verify catches GATE6 (keepout=True, cu_layers=True)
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
        rc21a, rep21a, _ = run_cli(V3_CLI, ["verify", "--base", str(target_pcb), "--candidate", str(cand_ko), "--lib-root", str(hw_root)])
        fg21a = rep21a.get("failed_gates", [])

        # 21b: Export refuses deleted copper zone (base=clean_after w/ zone, after=target_pcb w/o zone)
        export_del_zone_rejected = False
        try:
            # Copy sidecars next to clean_after so build_target_manifest succeeds if reached
            for ext in (".kicad_sch", ".kicad_pro", ".kicad_dru"):
                shutil.copy2(target_pcb.with_suffix(ext), clean_after.with_suffix(ext))
            hp3.export_patch_v3(clean_after, target_pcb, tdp / "should_not_exist.json", "DEL_ZONE_TEST", explicit_lib_root=hw_root)
        except ValueError as ve:
            export_del_zone_rejected = "copper zone deleted" in str(ve)

        # 21c: PCB_ARC unauthorized deletion caught by GATE5 on verify!
        base_arc_pcb = tdp / "PCB2_with_arc.kicad_pcb"
        shutil.copy2(target_pcb, base_arc_pcb)
        for ext in (".kicad_sch", ".kicad_pro", ".kicad_dru"):
            shutil.copy2(target_pcb.with_suffix(ext), base_arc_pcb.with_suffix(ext))
        for tbl in ("fp-lib-table", "sym-lib-table"):
            if (kproj / tbl).exists():
                shutil.copy2(kproj / tbl, tdp / tbl)
        ba = pcbnew.LoadBoard(str(base_arc_pcb))
        arc = pcbnew.PCB_ARC(ba)
        arc.SetNet(ba.FindNet("GND"))
        arc.SetLayer(ba.GetLayerID("In4.Cu"))
        arc.SetWidth(pcbnew.FromMM(0.20))
        arc.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(10.0), pcbnew.FromMM(3.5)))
        arc.SetMid(pcbnew.VECTOR2I(pcbnew.FromMM(10.5), pcbnew.FromMM(3.8)))
        arc.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(11.0), pcbnew.FromMM(3.5)))
        ba.Add(arc)
        pcbnew.SaveBoard(str(base_arc_pcb), ba)
        base_arc_pcb.with_suffix(".kicad_pro").write_bytes(target_pcb.with_suffix(".kicad_pro").read_bytes())
        base_arc_pcb.with_suffix(".kicad_dru").write_bytes(target_pcb.with_suffix(".kicad_dru").read_bytes())
        rc21c, rep21c, _ = run_cli(V3_CLI, ["verify", "--base", str(base_arc_pcb), "--candidate", str(target_pcb), "--lib-root", str(hw_root)])
        fg21c = rep21c.get("failed_gates", [])

        ok21 = (
            rc21a == 1 and any("keepout=True" in g and "cu_layers=True" in g for g in fg21a)
            and export_del_zone_rejected
            and rc21c == 1 and any("GATE5_UNAUTHORIZED_COPPER_MUTATION:mut=1" in g for g in fg21c)
        )
        results.append({
            "test_id": "T21_V3_DEF_04_KEEPOUT_COPPER_LAYERS_ARC_AND_ZONE_DELETE_GUARD",
            "category": "V3_DEF_04_invariants",
            "defect_id": "V3-DEF-04",
            "passed": ok21,
            "subchecks": {
                "keepout_and_layers_gates": fg21a,
                "export_deleted_zone_rejected": export_del_zone_rejected,
                "arc_deleted_gates": fg21c,
            },
        })

        # T22: SI/PI Blind Outer Full Pour protection (`--strict-sipi`) + Byte-Level Atomic Rollback Sentinel Proof
        blind_pour_patch = tdp / "blind_outer_pour_patch.json"
        p22 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        p22["added_zones"].append({
            "name": "ILLEGAL_BLIND_OUTER_FCU",
            "net": "GND",
            "layer": "F.Cu",
            "clearance_mm": 0.14,
            "min_thickness_mm": 0.10,
            "priority": 0,
            "pad_connection": "solid",
            "island_removal": "always",
            "polygon_mm": [[0.35, 0.35], [29.65, 0.35], [29.65, 7.05], [0.35, 7.05]],
        })
        blind_pour_patch.write_text(json.dumps(p22), encoding="utf-8")
        sentinel_22 = tdp / "sentinel_t22.kicad_pcb"
        sentinel_22.write_bytes(b"SENTINEL_T22_EXACT_BYTES_MUST_SURVIVE")
        s22_sha = sha256_file(sentinel_22)
        rc22, rep22, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(blind_pour_patch), "--target-manifest", str(ext_manifest_p), "--out", str(sentinel_22), "--strict-sipi"],
        )
        ok22 = (
            rc22 == 1
            and rep22.get("rolled_back") is True
            and any("GATE8_BLIND_OUTER_FULL_POUR" in g for g in rep22.get("failed_gates", []))
            and sha256_file(sentinel_22) == s22_sha
            and sha256_file(target_pcb) == orig_target_sha
        )
        results.append({
            "test_id": "T22_SIPI_BLIND_OUTER_POUR_BLOCKED_AND_SENTINEL_BYTE_ROLLBACK",
            "category": "sipi_and_rollback",
            "passed": ok22,
            "exit_code": rc22,
            "failed_gates": rep22.get("failed_gates"),
            "sentinel_bytes_identical": sha256_file(sentinel_22) == s22_sha,
            "target_bytes_identical": sha256_file(target_pcb) == orig_target_sha,
        })

    all_passed = all(r["passed"] for r in results)
    summary = {
        "suite": "EDA-03_IC01_R1_PatchEngineV3_1_1_CLISecurityAndRegressionSuite",
        "engine_version": hp3.ENGINE_VERSION,
        "kicad_cli_info": cli_info,
        "qa_admission_self_signed": False,
        "requires_independent_01_qa_signoff": True,
        "overall_status": "PASS" if all_passed else "FAIL",
        "exit_code": 0 if all_passed else 1,
        "elapsed_s": round(time.time() - t0_all, 2),
        "passed_count": sum(1 for r in results if r["passed"]),
        "total_count": len(results),
        "baseline_regression_passed": f"{sum(1 for r in results if r.get('category') == 'baseline_regression' and r['passed'])}/13",
        "p0_and_v3_security_passed": f"{sum(1 for r in results if r.get('category') != 'baseline_regression' and r['passed'])}/9",
        "results": results,
    }
    evid_dir = EDA03_ROOT / "evidence"
    evid_dir.mkdir(parents=True, exist_ok=True)
    (evid_dir / "CLI_SECURITY_TEST_RESULTS.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (evid_dir / "phase_a_patch_engine_v3_qa_admission.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
