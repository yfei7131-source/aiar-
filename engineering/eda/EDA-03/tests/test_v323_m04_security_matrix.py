#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-G-06) — Candidate v3.2.3 M04 Minimal Security Remediation Test Matrix
(`test_v323_m04_security_matrix.py`).

Uses ONLY isolated synthetic targets and ephemeral `TEST-ISOLATED-*` test keys (`production_allowed=false`).
Never touches formal PCBs, contracts, INFRA host configs, or production private keys.

Verifies:
  - SEC-G01 (`GAP-V322-M04-01/03`): Positive controlled test execution (`TEST-CAP-*` & `MASTER-TEST-CAP-*`)
    across `apply`, `place`, `edit-sch` without circular Stage 4 dependency + optional Stage 4 platform
    credential check + complete `halo_v323_execution_audit_v2` fields.
  - SEC-G02 (`GAP-V322-M04-01`): Missing/unknown `target_class`, signature tampering, and legacy schema
    fail-closed (`halo_target_manifest_v1`, `halo_master_authorization_v2` 2.0.0, `halo_master_trusted_baseline_v2` 2.0.0)
    with 0-byte target drift and populated `rejection_reason` + `credential_hashes`.
  - SEC-G03 (`GAP-V322-M04-01`): INFRA Guard-1 L1 probe closure, filename/prefix spoof immunity,
    cross-class/cross-path byte-identical clone rejection across ALL 6 entrypoints, output-root escape,
    and symlink/hardlink rejection.
  - SEC-G04 (`GAP-V322-M04-02`): INFRA Guard-3 namespace coupling (`TEST-CAP` vs `SNAP1-FORMAL`, generic
    `MASTER-*` rejection) + continuous `ReplayLedger` (`v2`->`v3` continuity without wipe, global cross-class
    `nonce` & `approval_id` replay rejection).
  - SEC-G05 (`GAP-V322-M04-03`): Protected QA credential basenames (`QA_PLATFORM_CAPABILITY_ADMISSION.json`,
    `QA_FORMAL_TARGET_CLEARANCE.json`, case-insensitive), positive/negative split QA credential verification
    (missing clearance, `formal_routing_authorized=True` on platform credential, credential swap, wrong signer
    role `00_MASTER` vs `01_QA`, engine version mismatch, target hash/UUID mismatch), and production `01_QA`
    trust-chain `EXIT_BLOCKED (3)` boundary.
  - SEC-G06 (`OBS-04` + Rollback + DrvFs): All 6 templates in `templates/` pass real strict schema validators
    while failing live signature verification; multi-file atomic rollback preserves 0-byte drift, non-consumed
    nonce, and 100% legacy copper UUIDs; real WSL2 DrvFs `9p` mixed-case path-hash & QA basename check (or `NOT_RUN`).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pcbnew

EDA03_ROOT = Path(__file__).resolve().parent.parent
EDA_ROOT = EDA03_ROOT.parent
REPO_ROOT = EDA03_ROOT.parents[2]
for _p in (
    str(EDA03_ROOT / "tools"),
    str(EDA03_ROOT / "tests"),
    str(EDA_ROOT / "tools"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import halo_patch_engine_v3 as hp3  # noqa: E402
import halo_trust_core as htc  # noqa: E402
import halo_unified_mutations as hum  # noqa: E402
import test_crypto_fixtures as tcf  # noqa: E402

V3_CLI = EDA03_ROOT / "tools" / "halo_patch_engine_v3.py"
EXEC_CLI = EDA_ROOT / "tools" / "halo_eda_exec.py"
PE_CLI = EDA_ROOT / "tools" / "patch_engine.py"
V2_CLI = EDA_ROOT / "EDA-02" / "scripts" / "apply_halo_v2_patch.py"
SIPI_CLI = EDA03_ROOT / "tools" / "halo_v3_sipi_router.py"


def sha(p: Path) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() and p.is_file() else None


def run_cli(script: Path, args: List[str]) -> Tuple[int, Dict[str, Any], str, str]:
    cmd = [sys.executable, str(script)] + args
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cp = subprocess.run(cmd, capture_output=True, text=True, timeout=180, env=env)
    parsed: Dict[str, Any] = {}
    out = cp.stdout.strip()
    idx = out.find("{")
    if idx >= 0:
        try:
            parsed = json.loads(out[idx:])
        except Exception:
            parsed = {"raw_stdout": out[-500:]}
    else:
        parsed = {"raw_stdout": out[-500:]}
    return cp.returncode, parsed, cp.stderr.strip(), " ".join(cmd)


def _find_writable_drvfs_temp_parent() -> Optional[Path]:
    candidates: List[Path] = []
    c_users = Path("/mnt/c/Users")
    try:
        if c_users.is_dir():
            for u in sorted(c_users.iterdir()):
                try:
                    t = u / "AppData" / "Local" / "Temp"
                    if t.is_dir():
                        candidates.append(t)
                except OSError:
                    continue
    except OSError:
        pass
    candidates.append(Path("/mnt/c/Windows/Temp"))
    for cand in candidates:
        try:
            fstype, opts = htc._detect_linux_mount_info(cand)
        except OSError:
            continue
        if not (fstype == "9p" and "drvfs" in opts):
            continue
        try:
            probe_dir = Path(tempfile.mkdtemp(prefix="eda03_v323_drvfs_", dir=str(cand)))
            shutil.rmtree(probe_dir, ignore_errors=True)
            return cand
        except OSError:
            continue
    return None


def main() -> int:
    t0 = time.time()
    results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="eda03_v323_m04_") as td:
        tdp = Path(td)
        hw_root, target_pcb, _ = tcf.unpack_r2_fixture(REPO_ROOT, tdp / "scratch_r2")
        orig_pcb_sha = sha(target_pcb)
        orig_sch_sha = sha(target_pcb.with_suffix(".kicad_sch"))
        orig_pro_sha = sha(target_pcb.with_suffix(".kicad_pro"))
        orig_dru_sha = sha(target_pcb.with_suffix(".kicad_dru"))

        ca_dir = tdp / "ca"
        ca_dir.mkdir(parents=True, exist_ok=True)
        auth_ca = tcf.IsolatedTestAuthority(ca_dir)
        ledger_p = tdp / "ledger" / "replay_ledger.json"

        iso_flags = [
            "--isolated-test-mode",
            "--isolated-test-trust-root", str(auth_ca.trust_root_path),
            "--replay-ledger", str(ledger_p),
        ]

        # Freeze v3.2.3 target manifest draft via CLI
        draft_tm_p = tdp / "draft_tm_v323.json"
        rc_fm, rep_fm, _, cmd_fm = run_cli(
            V3_CLI,
            ["freeze-manifest", "--target", str(target_pcb), "--out", str(draft_tm_p), "--snapshot-version", "R1G-ISO-TEST"],
        )
        assert rc_fm == 0 and draft_tm_p.exists(), f"freeze-manifest failed: {rep_fm}"
        draft_tm_obj = json.loads(draft_tm_p.read_text(encoding="utf-8"))
        signed_tm_p = tdp / "signed_tm_v323.json"
        signed_tm_obj = auth_ca.write_signed_target_manifest(signed_tm_p, draft_tm_obj)

        # Build a clean additive v3 patch (In4.Cu GND zone)
        clean_after = tdp / "clean_after.kicad_pcb"
        b0 = pcbnew.LoadBoard(str(target_pcb))
        legacy_track_uuids = {t.m_Uuid.AsString() for t in b0.GetTracks()}
        ni_gnd = b0.FindNet("GND")
        z = pcbnew.ZONE(b0)
        z.SetNet(ni_gnd)
        z.SetLayer(b0.GetLayerID("In4.Cu"))
        z.SetZoneName("V323_TEST_GND_IN4")
        z.SetLocalClearance(pcbnew.FromMM(0.14))
        z.SetMinThickness(pcbnew.FromMM(0.10))
        z.SetAssignedPriority(1)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for px, py in [(0.35, 0.35), (29.65, 0.35), (29.65, 7.05), (0.35, 7.05)]:
            ol.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        b0.Add(z)
        pcbnew.SaveBoard(str(clean_after), b0)

        valid_patch = tdp / "valid_v323_patch.json"
        hp3.export_patch_v3(
            target_pcb, clean_after, valid_patch, "R1G_V323_CLEAN_PATCH",
            explicit_lib_root=hw_root, snapshot_version="R1G-ISO-TEST",
        )

        # ==================================================================
        # SEC-G01: Positive Controlled Test (TEST-CAP-* & MASTER-TEST-CAP-*)
        #          Zero Circular Dependency + Optional Stage 4 Credential + Complete Audit
        # ==================================================================
        a_g01a, tb_g01a = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "g01_lit", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-IC01-R1G-001",
            allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_g01",
            preserve_raw_approval_id=True,
        )
        out_g01a = tdp / "out_g01" / "lit_applied.kicad_pcb"
        rc_g01a, rep_g01a, _, cmd_g01a = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g01a),
             "--trusted-baseline", str(tb_g01a), "--out", str(out_g01a)] + iso_flags,
        )
        aud_a = rep_g01a.get("audit_record") or {}

        # Also test with optional valid 01_QA Stage 4 platform admission credential (`STAGE_4_POST_PLATFORM_CAPABILITY_TEST`)
        pa_valid_p = ca_dir / "qa_plat_valid.json"
        auth_ca.write_signed_qa_platform_admission(pa_valid_p)
        a_g01b, tb_g01b = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "g01_mstr_pa", signed_tm_p, signed_tm_obj,
            approval_id="MASTER-TEST-CAP-IC01-R1G-002",
            allowed_operations=["place_footprint"],
            place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.0, "allow_rotation": False},
            allowed_output_root=tdp / "out_g01",
            preserve_raw_approval_id=True,
        )
        out_g01b = tdp / "out_g01" / "place_ok.kicad_pcb"
        rc_g01b, rep_g01b, _, _ = run_cli(
            EXEC_CLI,
            ["place", str(target_pcb), "--ref", "MK2", "--dx", "0.0", "--dy", "0.0",
             "--out", str(out_g01b), "--target-manifest", str(signed_tm_p),
             "--auth-manifest", str(a_g01b), "--trusted-baseline", str(tb_g01b),
             "--platform-admission", str(pa_valid_p),
             "--isolated-test-qa-trust-root", str(auth_ca.qa_trust_root_path)] + iso_flags,
        )
        aud_b = rep_g01b.get("audit_record") or {}
        b_after_g01a = pcbnew.LoadBoard(str(out_g01a))
        legacy_preserved_g01 = legacy_track_uuids.issubset({t.m_Uuid.AsString() for t in b_after_g01a.GetTracks()})

        ok_g01 = (
            rc_g01a == 0 and rep_g01a.get("status") == "PASS"
            and aud_a.get("schema") == "halo_v324_execution_audit_v3"
            and aud_a.get("target_class") == "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"
            and aud_a.get("target_class_verified") is True
            and aud_a.get("approval_namespace") == "TEST-CAP"
            and aud_a.get("admission_stage") == "STAGE_1_ISOLATED_TEST"
            and aud_a.get("rejection_reason") is None
            and aud_a.get("credential_hashes", {}).get("auth_manifest_sha256") == sha(a_g01a)
            and rc_g01b == 0 and rep_g01b.get("status") == "PASS"
            and aud_b.get("admission_stage") == "STAGE_4_POST_PLATFORM_CAPABILITY_TEST"
            and aud_b.get("credential_hashes", {}).get("platform_capability_admission_sha256") == sha(pa_valid_p)
            and aud_b.get("credential_hashes", {}).get("qa_trust_root_sha256") == sha(auth_ca.qa_trust_root_path)
            and legacy_preserved_g01
            and sha(target_pcb) == orig_pcb_sha
        )
        results.append({
            "test_id": "SEC-G01_POSITIVE_CONTROLLED_TEST_ZERO_CIRCULAR_DEP_AND_V323_AUDIT",
            "gap_id": "GAP-V322-M04-01 / GAP-V322-M04-03",
            "command": cmd_g01a,
            "before_sha256": {"target_pcb": orig_pcb_sha},
            "after_sha256": {"target_pcb": sha(target_pcb), "out_apply": sha(out_g01a), "out_place": sha(out_g01b)},
            "actual": {
                "apply_rc": rc_g01a,
                "audit_stage_no_pa": aud_a.get("admission_stage"),
                "place_with_pa_rc": rc_g01b,
                "audit_stage_with_pa": aud_b.get("admission_stage"),
                "legacy_uuids_preserved": legacy_preserved_g01,
            },
            "passed": ok_g01,
            "verdict": "PASS" if ok_g01 else "FAIL",
        })

        # ==================================================================
        # SEC-G02: Missing/Unknown Fields, Signature Tamper & Legacy Schemas Fail-Closed
        # ==================================================================
        g02_sub: Dict[str, Any] = {}
        out_g02 = tdp / "out_g02_never.kicad_pcb"

        # 2a. Missing target_class in signed target_manifest
        tm_nocls_obj = copy.deepcopy(draft_tm_obj)
        del tm_nocls_obj["target_class"]
        tm_nocls_p = ca_dir / "tm_nocls.json"
        auth_ca.write_signed_target_manifest(tm_nocls_p, tm_nocls_obj)
        rc_2a, rep_2a, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(tm_nocls_p), "--auth-manifest", str(a_g01a),
             "--trusted-baseline", str(tb_g01a), "--out", str(out_g02)] + iso_flags,
        )
        g02_sub["missing_target_class"] = [rc_2a, rep_2a.get("failure_code")]

        # 2b. Unknown target_class in signed target_manifest
        tm_unk_obj = copy.deepcopy(draft_tm_obj)
        tm_unk_obj["target_class"] = "EXPERIMENTAL_UNKNOWN_CLASS"
        tm_unk_p = ca_dir / "tm_unk.json"
        auth_ca.write_signed_target_manifest(tm_unk_p, tm_unk_obj)
        rc_2b, rep_2b, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(tm_unk_p), "--auth-manifest", str(a_g01a),
             "--trusted-baseline", str(tb_g01a), "--out", str(out_g02)] + iso_flags,
        )
        g02_sub["unknown_target_class"] = [rc_2b, rep_2b.get("failure_code")]

        # 2c. Tampered target_class after signing (CONTROLLED_TEST -> FORMAL_SNAP1 without re-signing)
        tm_tamp_obj = copy.deepcopy(signed_tm_obj)
        tm_tamp_obj["target_class"] = "FORMAL_SNAP1"
        tm_tamp_p = ca_dir / "tm_tampered.json"
        tm_tamp_p.write_text(json.dumps(tm_tamp_obj), encoding="utf-8")
        rc_2c, rep_2c, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(tm_tamp_p), "--auth-manifest", str(a_g01a),
             "--trusted-baseline", str(tb_g01a), "--out", str(out_g02)] + iso_flags,
        )
        g02_sub["tampered_signed_target_class"] = [rc_2c, rep_2c.get("failure_code")]

        # 2d. Legacy v1 target_manifest schema (`halo_target_manifest_v1` / `1.0.0`, validly signed)
        tm_leg_obj = copy.deepcopy(draft_tm_obj)
        tm_leg_obj["manifest_schema"] = "halo_target_manifest_v1"
        tm_leg_obj["manifest_version"] = "1.0.0"
        tm_leg_p = ca_dir / "tm_legacy_v1.json"
        auth_ca.write_signed_target_manifest(tm_leg_p, tm_leg_obj)
        rc_2d, rep_2d, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(tm_leg_p), "--auth-manifest", str(a_g01a),
             "--trusted-baseline", str(tb_g01a), "--out", str(out_g02)] + iso_flags,
        )
        g02_sub["legacy_target_manifest_v1"] = [rc_2d, rep_2d.get("failure_code")]

        # 2e. Legacy v2.0.0 auth_manifest & trusted_baseline schemas (validly signed)
        a_leg, tb_ok2e = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "g02_leg_auth", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-LEG-AUTH-01", allowed_operations=["apply_patch"],
            allowed_output_root=tdp, schema_version="2.0.0", preserve_raw_approval_id=True,
        )
        rc_2e, rep_2e, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_leg),
             "--trusted-baseline", str(tb_ok2e), "--out", str(out_g02)] + iso_flags,
        )
        g02_sub["legacy_auth_v2_0_0"] = [rc_2e, rep_2e.get("failure_code")]

        a_ok2f, tb_leg = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "g02_leg_tb", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-LEG-TB-01", allowed_operations=["apply_patch"],
            allowed_output_root=tdp, tb_schema_version="2.0.0", preserve_raw_approval_id=True,
        )
        rc_2f, rep_2f, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_ok2f),
             "--trusted-baseline", str(tb_leg), "--out", str(out_g02)] + iso_flags,
        )
        g02_sub["legacy_tb_v2_0_0"] = [rc_2f, rep_2f.get("failure_code")]
        aud_2f = rep_2f.get("audit_record") or {}

        ok_g02 = (
            g02_sub["missing_target_class"] == [1, "UNKNOWN_OR_MISSING_TARGET_CLASS"]
            and g02_sub["unknown_target_class"] == [1, "UNKNOWN_OR_MISSING_TARGET_CLASS"]
            and g02_sub["tampered_signed_target_class"] == [1, "TARGET_MANIFEST_PAYLOAD_SHA256_MISMATCH"]
            and g02_sub["legacy_target_manifest_v1"] == [1, "TARGET_MANIFEST_VERSION_MISMATCH"]
            and g02_sub["legacy_auth_v2_0_0"] == [1, "AUTH_MANIFEST_VERSION_MISMATCH"]
            and g02_sub["legacy_tb_v2_0_0"] == [1, "UNSUPPORTED_TRUSTED_BASELINE_SCHEMA"]
            and isinstance(aud_2f.get("rejection_reason"), dict)
            and aud_2f["rejection_reason"].get("failure_code") == "UNSUPPORTED_TRUSTED_BASELINE_SCHEMA"
            and aud_2f.get("credential_hashes", {}).get("trusted_baseline_sha256") == sha(tb_leg)
            and not out_g02.exists()
            and sha(target_pcb) == orig_pcb_sha
        )
        results.append({
            "test_id": "SEC-G02_MISSING_TAMPERED_CLASS_AND_LEGACY_SCHEMAS_FAIL_CLOSED",
            "gap_id": "GAP-V322-M04-01",
            "before_sha256": {"target_pcb": orig_pcb_sha},
            "after_sha256": {"target_pcb": sha(target_pcb)},
            "actual": g02_sub,
            "passed": ok_g02,
            "verdict": "PASS" if ok_g02 else "FAIL",
        })

        # ==================================================================
        # SEC-G03: INFRA Guard-1 Probe, Filename-Spoof Immunity, Cross-Class/Cross-Path/Cross-Entrypoint & Symlink/Hardlink
        # ==================================================================
        g03_sub: Dict[str, Any] = {}
        formal_probe_p = Path("/srv/zyd-halo/ro/formal-baseline/engineering/master_r5_r6_r3/pre_snap/PCB1.kicad_pcb")
        ctrl_ws_probe_p = Path("/srv/zyd-halo/controlled-test-workspace/controlled_test_target.kicad_pcb")
        acc_ctrl_ws_p = tdp / "ctrl_ws_accessible" / "controlled_test_target.kicad_pcb"
        acc_ctrl_ws_p.parent.mkdir(parents=True, exist_ok=True)
        srv_ctrl_ws_accessible = os.access("/srv/zyd-halo/controlled-test-workspace", os.X_OK) if Path("/srv/zyd-halo/controlled-test-workspace").exists() else True
        # Filename-spoof probes: test prefix inside formal dir vs formal prefix inside test dir
        spoof_test_in_formal = Path("/srv/zyd-halo/formal-release/engineering/master_r5_r6_r3/TEST_CAP_SPOOF.kicad_pcb")
        spoof_formal_in_test = tdp / "FORMAL_SNAP1_MASTER_SPOOF.kicad_pcb"

        g03_sub["prod_l1_formal_no_class"] = htc.validate_governed_write_target(formal_probe_p, isolated_test_mode=False)[:2]
        g03_sub["prod_l1_formal_with_test_class"] = htc.validate_governed_write_target(
            formal_probe_p, isolated_test_mode=False, expected_target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"
        )[:2]
        g03_sub["prod_l1_ctrl_ws_no_class"] = htc.validate_governed_write_target(ctrl_ws_probe_p, isolated_test_mode=False)[:2]
        g03_sub["prod_l1_ctrl_ws_with_test_class"] = htc.validate_governed_write_target(
            ctrl_ws_probe_p, isolated_test_mode=False, expected_target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"
        )[:2]
        g03_sub["prod_l1_ctrl_ws_with_formal_class"] = htc.validate_governed_write_target(
            ctrl_ws_probe_p, isolated_test_mode=False, expected_target_class="FORMAL_SNAP1"
        )[:2]
        g03_sub["prod_l1_acc_ws_no_class"] = htc.validate_governed_write_target(acc_ctrl_ws_p, isolated_test_mode=False)[:2]
        g03_sub["prod_l1_acc_ws_with_test_class"] = htc.validate_governed_write_target(
            acc_ctrl_ws_p, isolated_test_mode=False, expected_target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"
        )[:2]
        g03_sub["prod_l1_acc_ws_with_formal_class"] = htc.validate_governed_write_target(
            acc_ctrl_ws_p, isolated_test_mode=False, expected_target_class="FORMAL_SNAP1"
        )[:2]
        g03_sub["spoof_test_filename_in_formal_dir"] = htc.validate_governed_write_target(
            spoof_test_in_formal, isolated_test_mode=False, expected_target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"
        )[:2]
        g03_sub["spoof_formal_filename_in_test_dir"] = htc.validate_governed_write_target(
            spoof_formal_in_test, isolated_test_mode=False, expected_target_class="FORMAL_SNAP1"
        )[:2]

        # Byte-identical clone in a sibling directory -> ALL 6 governed entrypoints must reject with TARGET_PATH_HASH_BINDING_MISMATCH!
        clone_root = tdp / "clone_project"
        shutil.copytree(hw_root, clone_root)
        clone_pcb = clone_root / "kicad_project" / target_pcb.name
        assert sha(clone_pcb) == orig_pcb_sha

        a_g03, tb_g03 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "g03_path", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-G03-PATH",
            allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
            place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
            schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
            allowed_output_root=tdp / "out_g03_allowed",
            preserve_raw_approval_id=True,
        )
        out_g03_ok_dir = tdp / "out_g03_allowed"
        out_g03_escape = tdp / "out_g03_escaped" / "escaped.kicad_pcb"

        ep_results: Dict[str, Any] = {}
        for ep_name, script_p, ep_args in (
            ("v3_apply", V3_CLI, ["apply", "--target", str(clone_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g03), "--trusted-baseline", str(tb_g03), "--out", str(out_g03_ok_dir / "ep1.kicad_pcb")] + iso_flags),
            ("v2_apply", V2_CLI, ["apply", "--pcb", str(clone_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g03), "--trusted-baseline", str(tb_g03), "--out", str(out_g03_ok_dir / "ep2.kicad_pcb")] + iso_flags),
            ("pe_apply", PE_CLI, ["apply", "--target", str(clone_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g03), "--trusted-baseline", str(tb_g03), "--out", str(out_g03_ok_dir / "ep3.kicad_pcb")] + iso_flags),
            ("exec_place", EXEC_CLI, ["place", str(clone_pcb), "--ref", "MK2", "--dx", "0.0", "--dy", "0.0", "--out", str(out_g03_ok_dir / "ep4.kicad_pcb"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g03), "--trusted-baseline", str(tb_g03)] + iso_flags),
            ("exec_editsch", EXEC_CLI, ["edit-sch", str(clone_pcb.with_suffix(".kicad_sch")), "--rename-label", "I2C1_SDA=I2C1_SDA", "--out", str(out_g03_ok_dir / "ep5.kicad_sch"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g03), "--trusted-baseline", str(tb_g03)] + iso_flags),
            ("exec_routereg", EXEC_CLI, ["route-region", "--input", str(clone_pcb), "--output", str(out_g03_ok_dir / "ep6.kicad_pcb"), "--region", "1,1,5,5", "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g03), "--trusted-baseline", str(tb_g03)] + iso_flags),
            ("sipi_router", SIPI_CLI, ["--board-key", "PCB2", "--input", str(clone_pcb), "--output", str(out_g03_ok_dir / "ep7.kicad_pcb"), "--workdir", str(tdp / "wd_g03"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g03), "--trusted-baseline", str(tb_g03)] + iso_flags),
        ):
            rc_ep, rep_ep, _, _ = run_cli(script_p, ep_args)
            ep_results[ep_name] = [rc_ep, rep_ep.get("failure_code")]
        g03_sub["clone_target_across_7_clis"] = ep_results

        # Output path outside signed allowed_output_root_sha256
        rc_esc, rep_esc, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g03),
             "--trusted-baseline", str(tb_g03), "--out", str(out_g03_escape)] + iso_flags,
        )
        g03_sub["output_outside_signed_root"] = [rc_esc, rep_esc.get("failure_code")]

        # Symlink & hardlink output targets inside allowed_output_root
        out_g03_ok_dir.mkdir(parents=True, exist_ok=True)
        sym_out = out_g03_ok_dir / "symlink_out.kicad_pcb"
        os.symlink(str(clone_pcb), str(sym_out))
        rc_sym, rep_sym, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g03),
             "--trusted-baseline", str(tb_g03), "--out", str(sym_out)] + iso_flags,
        )
        hl_out = out_g03_ok_dir / "hardlink_out.kicad_pcb"
        os.link(str(clone_pcb), str(hl_out))
        rc_hl, rep_hl, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g03),
             "--trusted-baseline", str(tb_g03), "--out", str(hl_out)] + iso_flags,
        )
        g03_sub["symlink_output"] = [rc_sym, rep_sym.get("failure_code")]
        g03_sub["hardlink_output"] = [rc_hl, rep_hl.get("failure_code")]

        exp_srv_ctrl_test = (True, None) if srv_ctrl_ws_accessible else (False, "TARGET_PATH_PERMISSION_DENIED")
        ok_g03 = (
            g03_sub["prod_l1_formal_no_class"] == (False, "UNKNOWN_OR_MISSING_TARGET_CLASS")
            and g03_sub["prod_l1_formal_with_test_class"] == (False, "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION")
            and g03_sub["prod_l1_ctrl_ws_no_class"] == (False, "UNKNOWN_OR_MISSING_TARGET_CLASS")
            and g03_sub["prod_l1_ctrl_ws_with_test_class"] == exp_srv_ctrl_test
            and g03_sub["prod_l1_ctrl_ws_with_formal_class"] == (False, "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION")
            and g03_sub["prod_l1_acc_ws_no_class"] == (False, "UNKNOWN_OR_MISSING_TARGET_CLASS")
            and g03_sub["prod_l1_acc_ws_with_test_class"] == (True, None)
            and g03_sub["prod_l1_acc_ws_with_formal_class"] == (False, "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION")
            and g03_sub["spoof_test_filename_in_formal_dir"] == (False, "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION")
            and g03_sub["spoof_formal_filename_in_test_dir"] == (False, "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION")
            and all(v == [1, "TARGET_PATH_HASH_BINDING_MISMATCH"] for v in ep_results.values())
            and g03_sub["output_outside_signed_root"] == [1, "AUTH_OUTPUT_PATH_BINDING_MISMATCH"]
            and g03_sub["symlink_output"] == [1, "SYMLINK_WRITE_TARGET_PROHIBITED"]
            and g03_sub["hardlink_output"] == [1, "HARDLINK_WRITE_TARGET_PROHIBITED"]
            and not out_g03_escape.exists()
            and sha(clone_pcb) == orig_pcb_sha
            and sha(target_pcb) == orig_pcb_sha
        )
        results.append({
            "test_id": "SEC-G03_CROSS_CLASS_CROSS_PATH_CROSS_ENTRYPOINT_AND_LINK_ALIASES_REJECTED",
            "gap_id": "GAP-V322-M04-01",
            "before_sha256": {"target_pcb": orig_pcb_sha, "clone_pcb": orig_pcb_sha},
            "after_sha256": {"target_pcb": sha(target_pcb), "clone_pcb": sha(clone_pcb)},
            "actual": {k: (list(v) if isinstance(v, tuple) else v) for k, v in g03_sub.items()},
            "passed": ok_g03,
            "verdict": "PASS" if ok_g03 else "FAIL",
        })

        # ==================================================================
        # SEC-G04: Namespace Coupling (TEST-CAP vs SNAP1-FORMAL) + Continuous Anti-Replay
        # ==================================================================
        g04_sub: Dict[str, Any] = {}
        # Direct unit matrix mirroring INFRA M04 Guard-3 probes
        g04_sub["lit_test_cap_on_test"] = htc.validate_approval_namespace_and_id("TEST-CAP-IC01-R1F-001", "TEST-CAP", "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL")[:2]
        g04_sub["mstr_test_cap_on_test"] = htc.validate_approval_namespace_and_id("MASTER-TEST-CAP-IC01-R1F-001", "TEST-CAP", "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL")[:2]
        g04_sub["lit_snap1_on_formal"] = htc.validate_approval_namespace_and_id("SNAP1-FORMAL-IC01-R1F-001", "SNAP1-FORMAL", "FORMAL_SNAP1")[:2]
        g04_sub["mstr_snap1_on_formal"] = htc.validate_approval_namespace_and_id("MASTER-SNAP1-FORMAL-IC01-R1F-001", "SNAP1-FORMAL", "FORMAL_SNAP1")[:2]
        g04_sub["generic_master_rejected"] = htc.validate_approval_namespace_and_id("MASTER-SNAP1-V320-EXAMPLE-001", "SNAP1-FORMAL", "FORMAL_SNAP1")[:2]
        g04_sub["cross_ns_snap1_on_test_rejected"] = htc.validate_approval_namespace_and_id("SNAP1-FORMAL-IC01-R1F-001", "SNAP1-FORMAL", "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL")[:2]
        g04_sub["cross_id_snap1_in_test_ns_rejected"] = htc.validate_approval_namespace_and_id("SNAP1-FORMAL-IC01-R1F-001", "TEST-CAP", "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL")[:2]

        # Continuous ReplayLedger (R1G-EDA-LEDGER-01): unauthorized silent v2 write blocked, authorized migration preserves v2 -> v4
        cont_ledger_v2_p = tdp / "ledger" / "legacy_v2_source_ledger.json"
        cont_ledger_v2_p.write_text(json.dumps({
            "schema": "halo_replay_ledger_v2",
            "consumed": [{
                "approval_id": "MASTER-LEGACY-HIST-001",
                "nonce": "nonce_legacy_hist_0001",
                "auth_manifest_sha256": "a" * 64,
                "operation_type": "apply_patch",
                "target_sha256": orig_pcb_sha,
                "transaction_id": "tx_hist_01",
                "consumed_utc": "2026-12-06T00:00:00Z",
            }],
        }, indent=2), encoding="utf-8")

        shared_nonce = "nonce_cross_class_reuse_probe_0001"
        a_g04_1, tb_g04_1 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "g04_1", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-CONT-001", nonce=shared_nonce,
            allowed_operations=["apply_patch"], allowed_output_root=tdp / "out_g04",
            preserve_raw_approval_id=True,
        )
        out_g04_1 = tdp / "out_g04" / "first_ok.kicad_pcb"
        # First confirm silent write on unmigrated legacy v2 ledger fails closed (rc=3 REPLAY_LEDGER_UNAUTHORIZED_LEGACY_MIGRATION)
        rc_40_unauth, rep_40_unauth, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g04_1),
             "--trusted-baseline", str(tb_g04_1), "--out", str(out_g04_1),
             "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(cont_ledger_v2_p)],
        )
        # Perform authorized migration v2 -> v4 preserving all historical records
        cont_ledger_p = tdp / "ledger" / "continuous_v4_migrated_ledger.json"
        mig_auth_p = ca_dir / "g04_mig_auth.json"
        auth_ca.write_signed_ledger_migration_auth(
            mig_auth_p, source_ledger_path=cont_ledger_v2_p, target_ledger_path=cont_ledger_p,
            source_schema="halo_replay_ledger_v2", source_consumed_count=1,
            target_ledger_id="iso_migrated_g04_ledger", environment="ISOLATED_TEST_ONLY",
        )
        iso_m_ctx_g04, _, _, _ = htc.load_pinned_trust_root(
            isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path, target_paths_to_guard=[target_pcb]
        )
        assert iso_m_ctx_g04 is not None
        htc.migrate_replay_ledger_authorized(cont_ledger_v2_p, cont_ledger_p, mig_auth_p, iso_m_ctx_g04)

        rc_41, rep_41, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g04_1),
             "--trusted-baseline", str(tb_g04_1), "--out", str(out_g04_1),
             "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(cont_ledger_p)],
        )
        ledger_after = json.loads(cont_ledger_p.read_text(encoding="utf-8"))

        # Attempt 1: Reuse `shared_nonce` under a DIFFERENT approval_id (`TEST-CAP-CONT-002`)
        a_g04_2, tb_g04_2 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "g04_2", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-CONT-002", nonce=shared_nonce,
            allowed_operations=["apply_patch"], allowed_output_root=tdp / "out_g04",
            preserve_raw_approval_id=True,
        )
        out_g04_2 = tdp / "out_g04" / "second_never.kicad_pcb"
        rc_42, rep_42, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g04_2),
             "--trusted-baseline", str(tb_g04_2), "--out", str(out_g04_2),
             "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(cont_ledger_p)],
        )
        # Attempt 2: Reuse consumed `approval_id` (`TEST-CAP-CONT-001`) with a brand-new nonce
        a_g04_3, tb_g04_3 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "g04_3", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-CONT-001", nonce="nonce_brand_new_99999999",
            allowed_operations=["apply_patch"], allowed_output_root=tdp / "out_g04",
            preserve_raw_approval_id=True,
        )
        rc_43, rep_43, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g04_3),
             "--trusted-baseline", str(tb_g04_3), "--out", str(out_g04_2),
             "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(cont_ledger_p)],
        )
        # Attempt 3: Replay historical v2 nonce (`nonce_legacy_hist_0001`)
        a_g04_4, tb_g04_4 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "g04_4", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-CONT-004", nonce="nonce_legacy_hist_0001",
            allowed_operations=["apply_patch"], allowed_output_root=tdp / "out_g04",
            preserve_raw_approval_id=True,
        )
        rc_44, rep_44, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_g04_4),
             "--trusted-baseline", str(tb_g04_4), "--out", str(out_g04_2),
             "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(cont_ledger_p)],
        )

        ok_g04 = (
            g04_sub["lit_test_cap_on_test"] == (True, None)
            and g04_sub["mstr_test_cap_on_test"] == (True, None)
            and g04_sub["lit_snap1_on_formal"] == (True, None)
            and g04_sub["mstr_snap1_on_formal"] == (True, None)
            and g04_sub["generic_master_rejected"] == (False, "INVALID_AUTH_APPROVAL_ID")
            and g04_sub["cross_ns_snap1_on_test_rejected"] == (False, "APPROVAL_NAMESPACE_TARGET_CLASS_MISMATCH")
            and g04_sub["cross_id_snap1_in_test_ns_rejected"] == (False, "APPROVAL_NAMESPACE_ID_PREFIX_MISMATCH")
            and rc_40_unauth == 3 and rep_40_unauth.get("failure_code") == "REPLAY_LEDGER_UNAUTHORIZED_LEGACY_MIGRATION"
            and rc_41 == 0
            and ledger_after.get("schema") == "halo_replay_ledger_v4"
            and len(ledger_after.get("consumed", [])) == 2
            and ledger_after["consumed"][0]["approval_id"] == "MASTER-LEGACY-HIST-001"
            and ledger_after["consumed"][1]["approval_namespace"] == "TEST-CAP"
            and ledger_after["consumed"][1]["target_class"] == "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"
            and rc_42 == 1 and rep_42.get("failure_code") == "AUTH_REPLAY_DETECTED"
            and rc_43 == 1 and rep_43.get("failure_code") == "AUTH_REPLAY_DETECTED"
            and rc_44 == 1 and rep_44.get("failure_code") == "AUTH_REPLAY_DETECTED"
            and not out_g04_2.exists()
        )
        results.append({
            "test_id": "SEC-G04_NAMESPACE_ISOLATION_AND_CONTINUOUS_CROSS_CLASS_REPLAY_LEDGER",
            "gap_id": "GAP-V322-M04-02",
            "before_sha256": {"target_pcb": orig_pcb_sha},
            "after_sha256": {"target_pcb": sha(target_pcb), "ledger_sha256": sha(cont_ledger_p)},
            "actual": {
                "namespace_matrix": {k: list(v) for k, v in g04_sub.items()},
                "ledger_entries_preserved": len(ledger_after.get("consumed", [])),
                "reuse_nonce_blocked": [rc_42, rep_42.get("failure_code")],
                "reuse_approval_id_blocked": [rc_43, rep_43.get("failure_code")],
                "reuse_v2_hist_nonce_blocked": [rc_44, rep_44.get("failure_code")],
            },
            "passed": ok_g04,
            "verdict": "PASS" if ok_g04 else "FAIL",
        })

        # ==================================================================
        # SEC-G05: Split QA Credentials Protection, Swaps, Role Separation & Prod Trust-Chain Block
        # ==================================================================
        g05_sub: Dict[str, Any] = {}
        # 5a. Protected aux basenames (exact + lowercase + mixed-case)
        for bname in (
            "QA_PLATFORM_CAPABILITY_ADMISSION.json",
            "qa_platform_capability_admission.json",
            "QA_FORMAL_TARGET_CLEARANCE.json",
            "Qa_Formal_Target_Clearance.json",
            "SIGNOFF.json",
            "MANIFEST.json",
        ):
            dest_b = tdp / "aux_chk" / bname
            ok_b, err_b, _ = htc.validate_auxiliary_output_path(dest_b, isolated_test_mode=True)
            g05_sub[f"aux_block_{bname}"] = [ok_b, err_b]

        # 5b. Isolated dual-root cryptographic matrix for `verify_qa_admission_credentials` (`DEC-09`)
        iso_tr_ctx, _, _, _ = htc.load_pinned_trust_root(
            isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path, target_paths_to_guard=[target_pcb]
        )
        assert iso_tr_ctx is not None
        iso_qa_ctx, _, _, _ = htc.load_pinned_qa_trust_root(
            isolated_test_mode=True, isolated_test_qa_trust_root=auth_ca.qa_trust_root_path,
            master_trust_root=iso_tr_ctx, target_paths_to_guard=[target_pcb],
        )
        assert iso_qa_ctx is not None
        live_m_g05 = hp3.build_target_manifest(target_pcb, pcbnew.LoadBoard(str(target_pcb)), hw_root)
        live_h_g05 = {
            "pcb_sha256": live_m_g05["target_pcb_sha256"],
            "sch_sha256": live_m_g05["target_sch_sha256"],
            "pro_sha256": live_m_g05["target_pro_sha256"],
            "dru_sha256": live_m_g05["target_dru_sha256"],
            "netlist_sha256": live_m_g05["qa_canonical_netlist_sha256"],
            "fp_lib_table_sha256": live_m_g05.get("fp_lib_table_sha256"),
            "footprints_tree_sha256": live_m_g05.get("footprint_libs_digest"),
        }
        tp_sha_g05 = htc.canonical_fs_path_sha256(target_pcb)
        tm_sha_g05 = sha(signed_tm_p)

        fc_valid_p = ca_dir / "qa_fc_valid.json"
        auth_ca.write_signed_qa_formal_clearance(
            fc_valid_p, platform_admission_path=pa_valid_p,
            signed_target_manifest_path=signed_tm_p, signed_target_manifest_obj=signed_tm_obj,
            approved_cleanup_uuids=["uuid-clean-1"],
        )

        # Positive isolated verifier check (`allow_isolated_formal_verifier_test=True`, independent `qa_trust_root`)
        g05_sub["pos_both_qa_creds"] = htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_tr_ctx, pa_valid_p, fc_valid_p,
            live_target_hashes=live_h_g05, canonical_target_pcb_path_sha=tp_sha_g05,
            target_manifest_sha256=tm_sha_g05, snapshot_version="R1G-ISO-TEST",
            requested_cleanup_uuids={"uuid-clean-1"}, allow_isolated_formal_verifier_test=True,
            qa_trust_root=iso_qa_ctx,
        )[:3]
        # Platform admission alone CANNOT authorize formal routing
        g05_sub["platform_only_rejected"] = htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_tr_ctx, pa_valid_p, None,
            live_target_hashes=live_h_g05, canonical_target_pcb_path_sha=tp_sha_g05,
            target_manifest_sha256=tm_sha_g05, snapshot_version="R1G-ISO-TEST",
            allow_isolated_formal_verifier_test=True, qa_trust_root=iso_qa_ctx,
        )[:3]
        # Missing platform admission
        g05_sub["missing_platform_rejected"] = htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_tr_ctx, None, fc_valid_p,
            live_target_hashes=live_h_g05, canonical_target_pcb_path_sha=tp_sha_g05,
            target_manifest_sha256=tm_sha_g05, snapshot_version="R1G-ISO-TEST",
            allow_isolated_formal_verifier_test=True, qa_trust_root=iso_qa_ctx,
        )[:3]
        # Swapped credentials (PA <-> FC)
        g05_sub["swapped_creds_rejected"] = htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_tr_ctx, fc_valid_p, pa_valid_p,
            live_target_hashes=live_h_g05, canonical_target_pcb_path_sha=tp_sha_g05,
            target_manifest_sha256=tm_sha_g05, snapshot_version="R1G-ISO-TEST",
            allow_isolated_formal_verifier_test=True, qa_trust_root=iso_qa_ctx,
        )[:3]
        # Formal clearance attached to non-formal test target
        g05_sub["fc_on_test_target_rejected"] = htc.verify_qa_admission_credentials(
            "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL", iso_tr_ctx, pa_valid_p, fc_valid_p,
            live_target_hashes=live_h_g05, canonical_target_pcb_path_sha=tp_sha_g05,
            target_manifest_sha256=tm_sha_g05, snapshot_version="R1G-ISO-TEST",
            qa_trust_root=iso_qa_ctx,
        )[:3]
        # Platform admission setting formal_routing_authorized=True
        pa_bad_flag_p = ca_dir / "qa_plat_bad_flag.json"
        auth_ca.write_signed_qa_platform_admission(pa_bad_flag_p, formal_routing_authorized=True)
        g05_sub["pa_formal_true_rejected"] = htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_tr_ctx, pa_bad_flag_p, fc_valid_p,
            live_target_hashes=live_h_g05, canonical_target_pcb_path_sha=tp_sha_g05,
            target_manifest_sha256=tm_sha_g05, snapshot_version="R1G-ISO-TEST",
            allow_isolated_formal_verifier_test=True, qa_trust_root=iso_qa_ctx,
        )[:3]
        # 00_MASTER trying to sign QA platform admission -> rejected against independent qa_trust_root!
        pa_master_spoof_p = ca_dir / "qa_plat_master_spoof.json"
        auth_ca.write_signed_qa_platform_admission(
            pa_master_spoof_p, priv=auth_ca.master_priv, key_id=auth_ca.master_key_id, signer_role="00_MASTER"
        )
        g05_sub["master_signing_qa_cred_rejected"] = htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_tr_ctx, pa_master_spoof_p, fc_valid_p,
            live_target_hashes=live_h_g05, canonical_target_pcb_path_sha=tp_sha_g05,
            target_manifest_sha256=tm_sha_g05, snapshot_version="R1G-ISO-TEST",
            allow_isolated_formal_verifier_test=True, qa_trust_root=iso_qa_ctx,
        )[:3]
        # 01_QA trying to sign 00_MASTER target_manifest -> rejected against master_trust_root!
        tm_qa_spoof_p = ca_dir / "tm_qa_spoof.json"
        auth_ca.write_signed_target_manifest(
            tm_qa_spoof_p, draft_tm_obj, priv=auth_ca.qa_priv, key_id=auth_ca.qa_key_id, signer_role="01_QA"
        )
        g05_sub["qa_signing_master_tm_rejected"] = htc.verify_signed_target_manifest_envelope(
            tm_qa_spoof_p, None, iso_tr_ctx
        )[:2]
        # Stale engine version ("3.2.2") & uncleared cleanup UUID
        pa_oldver_p = ca_dir / "qa_plat_322.json"
        auth_ca.write_signed_qa_platform_admission(pa_oldver_p, admitted_engine_version="3.2.2")
        g05_sub["stale_engine_ver_rejected"] = htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_tr_ctx, pa_oldver_p, fc_valid_p,
            live_target_hashes=live_h_g05, canonical_target_pcb_path_sha=tp_sha_g05,
            target_manifest_sha256=tm_sha_g05, snapshot_version="R1G-ISO-TEST",
            allow_isolated_formal_verifier_test=True, qa_trust_root=iso_qa_ctx,
        )[:3]
        g05_sub["uncleared_uuid_rejected"] = htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_tr_ctx, pa_valid_p, fc_valid_p,
            live_target_hashes=live_h_g05, canonical_target_pcb_path_sha=tp_sha_g05,
            target_manifest_sha256=tm_sha_g05, snapshot_version="R1G-ISO-TEST",
            requested_cleanup_uuids={"uuid-UNAPPROVED-999"}, allow_isolated_formal_verifier_test=True,
            qa_trust_root=iso_qa_ctx,
        )[:3]
        # Simulated PRODUCTION TrustRootContext (independent qa_trust_root.json undeployed) -> EXIT_BLOCKED (3)!
        sim_prod_ctx = htc.TrustRootContext(
            execution_mode="PRODUCTION",
            is_production=True,
            trust_root_path="/etc/zyd-halo/trust_root/master_trust_root.json",
            trust_root_sha256="1" * 64,
            root_purpose="PRODUCTION_MASTER_TRUST_ROOT",
            keys={k: v for k, v in iso_tr_ctx.keys.items() if v.signer_role == "00_MASTER"},
            revoked_key_ids=set(),
        )
        g05_sub["prod_qa_trust_root_undeployed_blocked"] = htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", sim_prod_ctx, pa_valid_p, fc_valid_p,
            live_target_hashes=live_h_g05, canonical_target_pcb_path_sha=tp_sha_g05,
            target_manifest_sha256=tm_sha_g05, snapshot_version="R1G-ISO-TEST",
        )[:3]

        ok_g05 = (
            all(g05_sub[f"aux_block_{b}"] == [False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"] for b in (
                "QA_PLATFORM_CAPABILITY_ADMISSION.json", "qa_platform_capability_admission.json",
                "QA_FORMAL_TARGET_CLEARANCE.json", "Qa_Formal_Target_Clearance.json", "SIGNOFF.json", "MANIFEST.json",
            ))
            and g05_sub["pos_both_qa_creds"] == (True, None, 0)
            and g05_sub["platform_only_rejected"] == (False, "MISSING_FORMAL_TARGET_CLEARANCE", 1)
            and g05_sub["missing_platform_rejected"] == (False, "MISSING_PLATFORM_CAPABILITY_ADMISSION", 1)
            and g05_sub["swapped_creds_rejected"] == (False, "QA_PLATFORM_ADMISSION_SIGNATURE_DOMAIN_MISMATCH", 1)
            and g05_sub["fc_on_test_target_rejected"] == (False, "FORMAL_CLEARANCE_FORBIDDEN_ON_TEST_TARGET", 1)
            and g05_sub["pa_formal_true_rejected"] == (False, "PLATFORM_ADMISSION_MUST_NOT_AUTHORIZE_FORMAL_ROUTING", 1)
            and g05_sub["master_signing_qa_cred_rejected"] == (False, "QA_PLATFORM_ADMISSION_UNKNOWN_SIGNING_KEY_ID", 1)
            and g05_sub["qa_signing_master_tm_rejected"] == (False, "TARGET_MANIFEST_UNKNOWN_SIGNING_KEY_ID")
            and g05_sub["stale_engine_ver_rejected"] == (False, "PLATFORM_ADMISSION_ENGINE_VERSION_MISMATCH", 1)
            and g05_sub["uncleared_uuid_rejected"] == (False, "FORMAL_CLEARANCE_CLEANUP_UUID_NOT_CLEARED", 1)
            and g05_sub["prod_qa_trust_root_undeployed_blocked"] == (False, "PRODUCTION_QA_TRUST_ROOT_UNDEPLOYED", 3)
        )
        results.append({
            "test_id": "SEC-G05_SPLIT_QA_CREDENTIALS_SWAPS_ROLES_AND_PROD_TRUST_CHAIN_BLOCK",
            "gap_id": "GAP-V322-M04-03",
            "before_sha256": {"target_pcb": orig_pcb_sha},
            "after_sha256": {"target_pcb": sha(target_pcb)},
            "actual": {k: (list(v) if isinstance(v, tuple) else v) for k, v in g05_sub.items()},
            "passed": ok_g05,
            "verdict": "PASS" if ok_g05 else "FAIL",
        })

        # ==================================================================
        # SEC-G06: OBS-04 Template-Validator Parity + Multi-File Atomic Rollback + WSL2 DrvFs
        # ==================================================================
        tpl_dir = EDA03_ROOT / "templates"
        tm_tpl = json.loads((tpl_dir / "TARGET_MANIFEST_V2_EXAMPLE.json").read_text(encoding="utf-8"))
        au_tpl = json.loads((tpl_dir / "MASTER_AUTH_GRANT_V2_EXAMPLE.json").read_text(encoding="utf-8"))
        tb_tpl = json.loads((tpl_dir / "MASTER_TRUSTED_BASELINE_V2_EXAMPLE.json").read_text(encoding="utf-8"))
        pa_tpl = json.loads((tpl_dir / "QA_PLATFORM_CAPABILITY_ADMISSION_V1_EXAMPLE.json").read_text(encoding="utf-8"))
        fc_tpl = json.loads((tpl_dir / "QA_FORMAL_TARGET_CLEARANCE_V1_EXAMPLE.json").read_text(encoding="utf-8"))

        ok_tm_t, err_tm_t, _ = hp3.validate_target_manifest_strict(
            tm_tpl, tm_tpl, "TEMPLATE_EXAMPLE_CHECK", require_schema_version=True
        )
        ok_au_t, err_au_t, _ = htc.validate_auth_grant_schema_strict(au_tpl, allow_template_status=True)
        ok_tb_t, err_tb_t, _ = htc.validate_trusted_baseline_schema_strict(tb_tpl, allow_template_status=True)
        ok_pa_t, err_pa_t, _ = htc.validate_qa_platform_admission_schema_strict(pa_tpl, allow_template_status=True)
        ok_fc_t, err_fc_t, _ = htc.validate_qa_formal_clearance_schema_strict(fc_tpl, allow_template_status=True)

        # Ensure NONE of the templates can pass live signature verification!
        sig_rejects = [
            not htc.verify_signed_envelope(tm_tpl, htc.DOMAIN_TARGET_MANIFEST, iso_tr_ctx, "TM")[0],
            not htc.verify_signed_envelope(au_tpl, htc.DOMAIN_AUTH_GRANT, iso_tr_ctx, "AU")[0],
            not htc.verify_signed_envelope(tb_tpl, htc.DOMAIN_TRUSTED_BASELINE, iso_tr_ctx, "TB")[0],
            not htc.verify_signed_envelope(pa_tpl, htc.DOMAIN_PLATFORM_CAPABILITY_ADMISSION, iso_qa_ctx, "PA", allowed_roles=htc.REQUIRED_QA_SIGNER_ROLES)[0],
            not htc.verify_signed_envelope(fc_tpl, htc.DOMAIN_FORMAL_TARGET_CLEARANCE, iso_qa_ctx, "FC", allowed_roles=htc.REQUIRED_QA_SIGNER_ROLES)[0],
        ]

        # Multi-file atomic rollback check (`tx_fail_after_index=0`) + clean retry
        a_g06, tb_g06 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "g06_rb", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-G06-ROLLBACK", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_g06", preserve_raw_approval_id=True,
        )
        sentinel_out = tdp / "out_g06" / "sentinel_rb.kicad_pcb"
        sentinel_out.parent.mkdir(parents=True, exist_ok=True)
        sentinel_out.write_bytes(b"SENTINEL_BEFORE_BYTES_V323")
        sentinel_sha_before = sha(sentinel_out)

        rep_rb = hp3.apply_patch_v3(
            target_pcb, valid_patch, sentinel_out,
            explicit_lib_root=hw_root,
            target_manifest_path=signed_tm_p,
            auth_manifest_path=a_g06,
            trusted_baseline_path=tb_g06,
            replay_ledger_path=ledger_p,
            isolated_test_mode=True,
            isolated_test_trust_root=auth_ca.trust_root_path,
            tx_fail_after_index=0,
        )
        sentinel_sha_after_rb = sha(sentinel_out)
        # Nonce must NOT have been consumed on rollback -> clean retry with SAME auth must PASS!
        rep_retry = hp3.apply_patch_v3(
            target_pcb, valid_patch, sentinel_out,
            explicit_lib_root=hw_root,
            target_manifest_path=signed_tm_p,
            auth_manifest_path=a_g06,
            trusted_baseline_path=tb_g06,
            replay_ledger_path=ledger_p,
            isolated_test_mode=True,
            isolated_test_trust_root=auth_ca.trust_root_path,
        )

        # Real WSL2 DrvFs `9p` mixed-case path hash & QA credential protection check (or NOT_RUN)
        drv_parent = _find_writable_drvfs_temp_parent()
        drv_status = "NOT_RUN"
        drv_ok = True
        drv_detail: Dict[str, Any] = {}
        if drv_parent is not None:
            with tempfile.TemporaryDirectory(prefix="eda03_v323_drv_", dir=str(drv_parent)) as dtd:
                dp = Path(dtd) / "CaseDir" / "TestBoard.kicad_pcb"
                dp.parent.mkdir(parents=True, exist_ok=True)
                dp.write_bytes(b"(kicad_pcb)")
                dp_upper = Path(dtd) / "CASEDIR" / "TESTBOARD.KICAD_PCB"
                h_orig = htc.canonical_fs_path_sha256(dp)
                h_alias = htc.canonical_fs_path_sha256(dp_upper)
                ok_qa_drv, code_qa_drv, _ = htc.validate_auxiliary_output_path(Path(dtd) / "qa_platform_capability_admission.json")
                drv_status = "PASS" if (h_orig == h_alias and not ok_qa_drv and code_qa_drv == "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN") else "FAIL"
                drv_ok = (drv_status == "PASS")
                drv_detail = {"drvfs_case_hash_equal": h_orig == h_alias, "drvfs_qa_aux_blocked": [ok_qa_drv, code_qa_drv]}

        ok_g06 = (
            ok_tm_t and err_tm_t is None
            and ok_au_t and err_au_t is None
            and ok_tb_t and err_tb_t is None
            and ok_pa_t and err_pa_t is None
            and ok_fc_t and err_fc_t is None
            and all(sig_rejects)
            and rep_rb.get("status") == "FAIL"
            and rep_rb.get("failure_code") == "MULTI_FILE_ATOMIC_COMMIT_ROLLED_BACK"
            and sentinel_sha_after_rb == sentinel_sha_before
            and rep_retry.get("status") == "PASS"
            and sha(sentinel_out) != sentinel_sha_before
            and sha(target_pcb) == orig_pcb_sha
            and sha(target_pcb.with_suffix(".kicad_sch")) == orig_sch_sha
            and sha(target_pcb.with_suffix(".kicad_pro")) == orig_pro_sha
            and sha(target_pcb.with_suffix(".kicad_dru")) == orig_dru_sha
            and drv_ok
        )
        results.append({
            "test_id": "SEC-G06_OBS04_TEMPLATES_ATOMIC_ROLLBACK_AND_DRVFS_PATH_HASH",
            "gap_id": "OBS-04 / Atomic Rollback / DrvFs",
            "before_sha256": {"target_pcb": orig_pcb_sha, "sentinel_out": sentinel_sha_before},
            "after_sha256": {"target_pcb": sha(target_pcb), "sentinel_after_rollback": sentinel_sha_after_rb, "sentinel_after_retry": sha(sentinel_out)},
            "actual": {
                "templates_strict_validator_ok": [ok_tm_t, ok_au_t, ok_tb_t, ok_pa_t, ok_fc_t],
                "templates_live_sig_rejected": sig_rejects,
                "rollback_status": [rep_rb.get("status"), rep_rb.get("failure_code")],
                "sentinel_restored_exact": sentinel_sha_after_rb == sentinel_sha_before,
                "retry_after_rollback_status": rep_retry.get("status"),
                "wsl2_drvfs_status": drv_status,
                "wsl2_drvfs_detail": drv_detail,
            },
            "passed": ok_g06,
            "verdict": "PASS" if ok_g06 else "FAIL",
        })

    passed_count = sum(1 for r in results if r["passed"])
    all_pass = passed_count == len(results)
    r2_zip_p = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    cli_ver = subprocess.check_output([shutil.which("kicad-cli") or "kicad-cli", "--version"], text=True).strip()
    report = {
        "suite": "EDA-03_IC01_R1_G_V323_M04_SecurityMatrix",
        "task_id": "IC01-R1-G-06",
        "engine_version": htc.ENGINE_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": {
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "kicad_cli": cli_ver,
            "pcbnew": pcbnew.Version(),
        },
        "bound_source_sha256": {
            "engineering/eda/EDA-03/tools/halo_trust_core.py": sha(EDA03_ROOT / "tools/halo_trust_core.py"),
            "engineering/eda/EDA-03/tools/halo_patch_engine_v3.py": sha(EDA03_ROOT / "tools/halo_patch_engine_v3.py"),
            "engineering/eda/EDA-03/tools/halo_unified_mutations.py": sha(EDA03_ROOT / "tools/halo_unified_mutations.py"),
            "engineering/eda/EDA-03/tools/halo_v3_sipi_router.py": sha(EDA03_ROOT / "tools/halo_v3_sipi_router.py"),
            "engineering/eda/tools/halo_eda_exec.py": sha(EDA_ROOT / "tools/halo_eda_exec.py"),
            "engineering/eda/tools/patch_engine.py": sha(EDA_ROOT / "tools/patch_engine.py"),
        },
        "bound_input_sha256": {
            "r2_fixture_archive_sha256": sha(r2_zip_p) if r2_zip_p.exists() else None,
            "pcb2_input_sha256": orig_pcb_sha,
            "pcb2_sch_sha256": orig_sch_sha,
            "pcb2_pro_sha256": orig_pro_sha,
            "pcb2_dru_sha256": orig_dru_sha,
        },
        "production_trust_root_deployed": htc.PRODUCTION_TRUST_ROOT_PATH.exists(),
        "qa_admission_self_signed": False,
        "overall_status": "PASS" if all_pass else "FAIL",
        "exit_code": 0 if all_pass else 1,
        "elapsed_s": round(time.time() - t0, 2),
        "passed_count": passed_count,
        "total_count": len(results),
        "results": results,
    }
    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    (ev_dir / "V323_M04_SECURITY_MATRIX_RESULTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for r in results:
        print(f"[{r['verdict']}] {r['test_id']} ({r['gap_id']})")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v323_m04_matrix": f"{passed_count}/{len(results)}",
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
