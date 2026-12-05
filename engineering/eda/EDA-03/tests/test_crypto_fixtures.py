#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-C) — ISOLATED TEST-ONLY Ed25519 Key & Fixture Helper (`test_crypto_fixtures.py`).

CRITICAL GOVERNANCE NOTICE:
  - THIS MODULE IS STRICTLY FOR ISOLATED AUTOMATED TESTING ONLY (`tests/`).
  - It generates EPHEMERAL in-memory Ed25519 test keys prefixed `TEST-ISOLATED-*` with
    `production_allowed = false` and `root_purpose = "ISOLATED_TEST_ONLY_NOT_PRODUCTION"`.
  - NO private keys are ever persisted to git or delivery packages.
  - Keys generated here are HARD-REJECTED by `HALO EDA Executor v3.2.0` in `PRODUCTION` mode.
  - Production signing MUST be performed exclusively by an independent `00_MASTER` / Central Admin
    holder whose public key is deployed to `/etc/zyd-halo/trust_root/master_trust_root.json`.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import shutil
import sys
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

EDA03_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = EDA03_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import halo_trust_core as htc  # noqa: E402


def locate_r2_fixture(repo_root: Path) -> Tuple[str, Path]:
    """
    Locates either the archived R2 MASTER ZIP (repo mode) OR an extracted read-only isolated fixture
    directory (unpacked delivery ZIP self-contained mode).
    """
    r2_zip = repo_root / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    if r2_zip.exists():
        return "zip", r2_zip
    # Check local unpacked ZIP isolated fixture next to `engineering/`
    candidates = [
        EDA03_ROOT.parents[2] / "isolated_test_fixture",
        EDA03_ROOT.parents[1] / "isolated_test_fixture",
        EDA03_ROOT / "isolated_test_fixture",
    ]
    for c in candidates:
        if (c / "01_hardware_kicad" / "kicad_project" / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb").exists():
            return "dir", c
    raise FileNotFoundError(
        "Neither archived R2 MASTER ZIP nor unpacked `isolated_test_fixture/01_hardware_kicad/` found."
    )


def unpack_r2_fixture(repo_root: Path, dest_dir: Path) -> Tuple[Path, Path, Path]:
    """
    Stages an isolated copy of R2 `PCB2_Left_Sub_30mm_r6r2` (Variant A `7bb422ea`) + `PCB1_Right_Main_r6r2`
    + `footprints/` + `symbols/` into `dest_dir` and returns `(hw_root, pcb2_target, pcb1_target)`.
    """
    kind, src = locate_r2_fixture(repo_root)
    if kind == "zip":
        with zipfile.ZipFile(src, "r") as zf:
            zf.extractall(dest_dir / "r2")
        hw_root = dest_dir / "r2/01_hardware_kicad"
        kproj = hw_root / "kicad_project"
        exec_pcb2 = dest_dir / "r2/06_execution_evidence/native_r6r2_validation_results/executed_inputs/01_hardware_kicad/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        pcb2_target = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        shutil.copy2(exec_pcb2, pcb2_target)
        pcb1_target = kproj / "PCB1_Right_Main_r6r2.kicad_pcb"
        return hw_root, pcb2_target, pcb1_target
    else:
        hw_root = dest_dir / "01_hardware_kicad"
        shutil.copytree(src / "01_hardware_kicad", hw_root)
        kproj = hw_root / "kicad_project"
        return hw_root, kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb", kproj / "PCB1_Right_Main_r6r2.kicad_pcb"


class IsolatedTestAuthority:
    """
    Ephemeral IN-MEMORY Ed25519 keypair + test trust root for isolated testing ONLY.
    NEVER persisted as a production trust root; every key is stamped `TEST-ISOLATED-*` and `production_allowed=false`.
    """

    def __init__(self, tmp_dir: Path) -> None:
        self.tmp_dir = tmp_dir
        self.master_priv = Ed25519PrivateKey.generate()
        self.revoked_priv = Ed25519PrivateKey.generate()
        self.attacker_priv = Ed25519PrivateKey.generate()

        self.master_key_id = "TEST-ISOLATED-MASTER-ED25519-01"
        self.revoked_key_id = "TEST-ISOLATED-REVOKED-ED25519-02"
        self.attacker_key_id = "TEST-ISOLATED-ATTACKER-UNTRUSTED-99"

        self.trust_root_path = tmp_dir / "isolated_test_trust_root.json"
        self._write_trust_root(self.trust_root_path)

    @staticmethod
    def _pub_b64(priv: Ed25519PrivateKey) -> str:
        raw = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        return base64.b64encode(raw).decode("ascii")

    def _write_trust_root(self, path: Path) -> None:
        doc = {
            "_notice": "ISOLATED TEST TRUST ROOT ONLY — NEVER DEPLOY AS PRODUCTION TRUST ROOT.",
            "schema": "halo_trust_root_v2",
            "schema_version": "2.0.0",
            "root_purpose": "ISOLATED_TEST_ONLY_NOT_PRODUCTION",
            "deployment_status": "ISOLATED_TEST_EPHEMERAL",
            "revoked_key_ids": [self.revoked_key_id],
            "keys": [
                {
                    "key_id": self.master_key_id,
                    "signer_role": "00_MASTER",
                    "algorithm": "Ed25519",
                    "production_allowed": False,
                    "public_key_b64": self._pub_b64(self.master_priv),
                    "not_before_utc": "2025-01-01T00:00:00Z",
                    "not_after_utc": "2030-01-01T00:00:00Z",
                },
                {
                    "key_id": self.revoked_key_id,
                    "signer_role": "00_MASTER",
                    "algorithm": "Ed25519",
                    "production_allowed": False,
                    "public_key_b64": self._pub_b64(self.revoked_priv),
                    "not_before_utc": "2025-01-01T00:00:00Z",
                    "not_after_utc": "2030-01-01T00:00:00Z",
                },
            ],
        }
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")

    def sign_envelope(
        self,
        payload: Dict[str, Any],
        domain: str,
        priv: Optional[Ed25519PrivateKey] = None,
        key_id: Optional[str] = None,
        signer_role: str = "00_MASTER",
        signed_utc: Optional[str] = None,
    ) -> Dict[str, Any]:
        use_priv = priv or self.master_priv
        use_kid = key_id or self.master_key_id
        clean = {k: v for k, v in copy.deepcopy(payload).items() if k != "signature"}
        canon = htc.canonical_json_bytes(clean)
        psha = htc.sha256_bytes(canon)
        msg = f"{domain}\n".encode("utf-8") + canon
        sig_bytes = use_priv.sign(msg)
        clean["signature"] = {
            "algorithm": "Ed25519",
            "domain": domain,
            "key_id": use_kid,
            "signer_role": signer_role,
            "signed_utc": signed_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "payload_sha256": psha,
            "signature_b64": base64.b64encode(sig_bytes).decode("ascii"),
        }
        return clean

    def write_signed_target_manifest(
        self,
        out_path: Path,
        unsigned_manifest_obj: Dict[str, Any],
        priv: Optional[Ed25519PrivateKey] = None,
        key_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        signed = self.sign_envelope(unsigned_manifest_obj, htc.DOMAIN_TARGET_MANIFEST, priv=priv, key_id=key_id)
        out_path.write_text(json.dumps(signed, indent=2, ensure_ascii=False), encoding="utf-8")
        return signed

    def write_signed_auth_and_baseline(
        self,
        out_dir: Path,
        prefix: str,
        signed_target_manifest_path: Path,
        signed_target_manifest_obj: Dict[str, Any],
        approval_id: str,
        allowed_operations: List[str],
        allowed_nets: Optional[List[str]] = None,
        authorized_objects: Optional[List[Dict[str, Any]]] = None,
        place_scope: Optional[Dict[str, Any]] = None,
        schematic_scope: Optional[Dict[str, Any]] = None,
        expires_utc: Optional[str] = None,
        issued_utc: Optional[str] = None,
        snapshot_version: Optional[str] = None,
        nonce: Optional[str] = None,
        approved_by: str = "00_MASTER",
        issuer_window: str = "00_MASTER",
        tb_owner_window: str = "00_MASTER",
        corrupt_tb_auth_sha: bool = False,
        auth_priv: Optional[Ed25519PrivateKey] = None,
        auth_key_id: Optional[str] = None,
        tb_priv: Optional[Ed25519PrivateKey] = None,
        tb_key_id: Optional[str] = None,
        max_removed_tracks: Optional[int] = None,
        target_git_commit: Optional[str] = None,
    ) -> Tuple[Path, Path]:
        now = datetime.now(timezone.utc)
        iss = issued_utc or (now - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        exp = expires_utc or (now + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
        snap = snapshot_version or str(signed_target_manifest_obj.get("snapshot_version") or "PRE-SNAP-TEST")
        use_nonce = nonce or f"nonce_{uuid.uuid4().hex}"
        tm_sha = htc.sha256_file(signed_target_manifest_path)

        auth_payload: Dict[str, Any] = {
            "schema": "halo_master_authorization_v2",
            "schema_version": "2.0.0",
            "project_id": "ZYD_HALO",
            "approval_id": approval_id,
            "nonce": use_nonce,
            "status": "APPROVED",
            "issuer_window": issuer_window,
            "approved_by": approved_by,
            "issued_utc": iss,
            "expires_utc": exp,
            "snapshot_version": snap,
            "target_binding": {
                "pcb_sha256": signed_target_manifest_obj["target_pcb_sha256"],
                "sch_sha256": signed_target_manifest_obj["target_sch_sha256"],
                "pro_sha256": signed_target_manifest_obj["target_pro_sha256"],
                "dru_sha256": signed_target_manifest_obj["target_dru_sha256"],
                "netlist_sha256": signed_target_manifest_obj["qa_canonical_netlist_sha256"],
                "fp_lib_table_sha256": signed_target_manifest_obj.get("fp_lib_table_sha256"),
                "footprints_tree_sha256": signed_target_manifest_obj.get("footprint_libs_digest"),
                "target_manifest_sha256": tm_sha,
            },
            "allowed_operations": allowed_operations,
        }
        if target_git_commit is not None:
            auth_payload["target_git_commit"] = target_git_commit
        if allowed_nets is not None:
            auth_payload["allowed_nets"] = allowed_nets
        if authorized_objects is not None:
            auth_payload["authorized_objects"] = authorized_objects
        if place_scope is not None:
            auth_payload["place_scope"] = place_scope
        if schematic_scope is not None:
            auth_payload["schematic_scope"] = schematic_scope
        if max_removed_tracks is not None:
            auth_payload["max_removed_tracks"] = max_removed_tracks

        signed_auth = self.sign_envelope(
            auth_payload,
            htc.DOMAIN_AUTH_GRANT,
            priv=auth_priv or self.master_priv,
            key_id=auth_key_id or self.master_key_id,
            signer_role=approved_by if approved_by in htc.ALLOWED_SIGNER_ROLES else "00_MASTER",
        )
        auth_p = out_dir / f"{prefix}_auth_v2.json"
        auth_p.write_text(json.dumps(signed_auth, indent=2, ensure_ascii=False), encoding="utf-8")
        auth_sha = htc.sha256_file(auth_p)

        tb_payload = {
            "schema": "halo_master_trusted_baseline_v2",
            "schema_version": "2.0.0",
            "owner_window": tb_owner_window,
            "snapshot_version": snap,
            "approved_authorizations": [
                {
                    "approval_id": approval_id,
                    "nonce": use_nonce,
                    "approved_by": approved_by,
                    "status": "APPROVED",
                    "snapshot_version": snap,
                    "target_pcb_sha256": signed_target_manifest_obj["target_pcb_sha256"],
                    "target_manifest_sha256": tm_sha,
                    "auth_manifest_sha256": ("0" * 64) if corrupt_tb_auth_sha else auth_sha,
                }
            ],
        }
        signed_tb = self.sign_envelope(
            tb_payload,
            htc.DOMAIN_TRUSTED_BASELINE,
            priv=tb_priv or self.master_priv,
            key_id=tb_key_id or self.master_key_id,
            signer_role=tb_owner_window if tb_owner_window in htc.ALLOWED_SIGNER_ROLES else "00_MASTER",
        )
        tb_p = out_dir / f"{prefix}_trusted_baseline_v2.json"
        tb_p.write_text(json.dumps(signed_tb, indent=2, ensure_ascii=False), encoding="utf-8")
        return auth_p, tb_p
