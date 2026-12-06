#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-G) — ISOLATED TEST-ONLY Ed25519 Key & Fixture Helper (`test_crypto_fixtures.py` v3.2.3).

CRITICAL GOVERNANCE NOTICE:
  - THIS MODULE IS STRICTLY FOR ISOLATED AUTOMATED TESTING ONLY (`tests/`).
  - It generates EPHEMERAL in-memory Ed25519 test keys prefixed `TEST-ISOLATED-*` with
    `production_allowed = false` and `root_purpose = "ISOLATED_TEST_ONLY_NOT_PRODUCTION"`.
  - NO private keys are ever persisted to git or delivery packages.
  - Keys generated here are HARD-REJECTED by `HALO EDA Executor v3.2.3` in `PRODUCTION` mode.
  - `TEST-ISOLATED-QA01-ED25519-03` exists ONLY to exercise isolated positive/negative cryptographic
    verification of split QA credentials; `06_EDA` NEVER self-signs formal QA admission.
"""
from __future__ import annotations

import base64
import copy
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
    Ephemeral IN-MEMORY Ed25519 keypairs + test trust root for isolated testing ONLY.
    NEVER persisted as a production trust root; every key is stamped `TEST-ISOLATED-*` and `production_allowed=false`.
    """

    def __init__(self, tmp_dir: Path) -> None:
        self.tmp_dir = tmp_dir
        self.master_priv = Ed25519PrivateKey.generate()
        self.revoked_priv = Ed25519PrivateKey.generate()
        self.qa_priv = Ed25519PrivateKey.generate()
        self.qa_revoked_priv = Ed25519PrivateKey.generate()
        self.attacker_priv = Ed25519PrivateKey.generate()

        self.master_key_id = "TEST-ISOLATED-MASTER-ED25519-01"
        self.revoked_key_id = "TEST-ISOLATED-REVOKED-ED25519-02"
        self.qa_key_id = "TEST-ISOLATED-QA01-ED25519-03"
        self.qa_revoked_key_id = "TEST-ISOLATED-QA01-REVOKED-04"
        self.attacker_key_id = "TEST-ISOLATED-ATTACKER-UNTRUSTED-99"

        self.trust_root_path = tmp_dir / "isolated_test_trust_root.json"
        self.qa_trust_root_path = tmp_dir / "isolated_test_qa_trust_root.json"
        self._write_trust_root(self.trust_root_path)
        self._write_qa_trust_root(self.qa_trust_root_path)

    @staticmethod
    def _pub_b64(priv: Ed25519PrivateKey) -> str:
        raw = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        return base64.b64encode(raw).decode("ascii")

    def _write_trust_root(self, path: Path) -> None:
        doc = {
            "_notice": "ISOLATED TEST MASTER TRUST ROOT ONLY — NEVER DEPLOY AS PRODUCTION TRUST ROOT.",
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
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    def _write_qa_trust_root(self, path: Path) -> None:
        doc = {
            "_notice": "ISOLATED TEST QA TRUST ROOT ONLY (DEC-09) — NEVER DEPLOY AS PRODUCTION QA TRUST ROOT.",
            "schema": "halo_qa_trust_root_v1",
            "schema_version": "1.0.0",
            "root_purpose": "ISOLATED_TEST_QA_ONLY_NOT_PRODUCTION",
            "deployment_status": "ISOLATED_TEST_EPHEMERAL",
            "revoked_key_ids": [self.qa_revoked_key_id],
            "keys": [
                {
                    "key_id": self.qa_key_id,
                    "signer_role": "01_QA",
                    "algorithm": "Ed25519",
                    "production_allowed": False,
                    "public_key_b64": self._pub_b64(self.qa_priv),
                    "not_before_utc": "2025-01-01T00:00:00Z",
                    "not_after_utc": "2030-01-01T00:00:00Z",
                },
                {
                    "key_id": self.qa_revoked_key_id,
                    "signer_role": "01_QA",
                    "algorithm": "Ed25519",
                    "production_allowed": False,
                    "public_key_b64": self._pub_b64(self.qa_revoked_priv),
                    "not_before_utc": "2025-01-01T00:00:00Z",
                    "not_after_utc": "2030-01-01T00:00:00Z",
                },
            ],
        }
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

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
        signer_role: str = "00_MASTER",
    ) -> Dict[str, Any]:
        signed = self.sign_envelope(
            unsigned_manifest_obj, htc.DOMAIN_TARGET_MANIFEST,
            priv=priv, key_id=key_id, signer_role=signer_role,
        )
        out_path.write_text(json.dumps(signed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return signed

    @staticmethod
    def _normalize_test_approval_id(raw_id: str, target_class: str, preserve_raw: bool) -> str:
        if preserve_raw:
            return raw_id
        if any(tok in raw_id.upper() for tok in htc.FORBIDDEN_APPROVAL_TOKENS):
            return raw_id
        if target_class == htc.TARGET_CLASS_CONTROLLED_TEST:
            if htc.TEST_CAP_APPROVAL_ID_RE.fullmatch(raw_id):
                return raw_id
            if raw_id.startswith("MASTER-"):
                return "MASTER-TEST-CAP-" + raw_id[len("MASTER-"):]
            return f"TEST-CAP-{raw_id}"
        if target_class == htc.TARGET_CLASS_FORMAL_SNAP1:
            if htc.SNAP1_FORMAL_APPROVAL_ID_RE.fullmatch(raw_id):
                return raw_id
            if raw_id.startswith("MASTER-"):
                return "MASTER-SNAP1-FORMAL-" + raw_id[len("MASTER-"):]
            return f"SNAP1-FORMAL-{raw_id}"
        return raw_id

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
        target_class: Optional[str] = None,
        approval_namespace: Optional[str] = None,
        tb_target_class: Optional[str] = None,
        tb_approval_namespace: Optional[str] = None,
        allowed_output_root: Optional[Path] = None,
        canonical_output_path: Optional[Path] = None,
        override_canonical_target_pcb_sha: Optional[str] = None,
        preserve_raw_approval_id: bool = False,
        schema_version: str = "2.1.0",
        tb_schema_version: str = "2.1.0",
    ) -> Tuple[Path, Path]:
        now = datetime.now(timezone.utc)
        iss = issued_utc or (now - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        exp = expires_utc or (now + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
        snap = snapshot_version or str(signed_target_manifest_obj.get("snapshot_version") or "PRE-SNAP-TEST")
        use_nonce = nonce or f"nonce_{uuid.uuid4().hex}"
        tm_sha = htc.sha256_file(signed_target_manifest_path)

        eff_tclass = target_class if target_class is not None else str(
            signed_target_manifest_obj.get("target_class") or htc.TARGET_CLASS_CONTROLLED_TEST
        )
        eff_ns = approval_namespace if approval_namespace is not None else htc.TARGET_CLASS_TO_NAMESPACE.get(
            eff_tclass, htc.NAMESPACE_TEST_CAP
        )
        eff_aid = self._normalize_test_approval_id(approval_id, eff_tclass, preserve_raw_approval_id)

        eff_out_root = allowed_output_root
        if eff_out_root is None and canonical_output_path is None:
            eff_out_root = out_dir.parent if out_dir.name == "scratch_ca" else out_dir

        tpb = signed_target_manifest_obj.get("target_path_binding") or {}
        tp_sha = override_canonical_target_pcb_sha or tpb.get("canonical_target_pcb_path_sha256") or ("0" * 64)

        tbind: Dict[str, Any] = {
            "target_class": eff_tclass,
            "pcb_sha256": signed_target_manifest_obj["target_pcb_sha256"],
            "sch_sha256": signed_target_manifest_obj["target_sch_sha256"],
            "pro_sha256": signed_target_manifest_obj["target_pro_sha256"],
            "dru_sha256": signed_target_manifest_obj["target_dru_sha256"],
            "netlist_sha256": signed_target_manifest_obj["qa_canonical_netlist_sha256"],
            "fp_lib_table_sha256": signed_target_manifest_obj.get("fp_lib_table_sha256"),
            "footprints_tree_sha256": signed_target_manifest_obj.get("footprint_libs_digest"),
            "target_manifest_sha256": tm_sha,
            "canonical_target_pcb_path_sha256": tp_sha,
        }
        if eff_out_root is not None:
            tbind["allowed_output_root_sha256"] = htc.canonical_fs_path_sha256(eff_out_root)
        if canonical_output_path is not None:
            tbind["canonical_output_path_sha256"] = htc.canonical_fs_path_sha256(canonical_output_path)

        auth_payload: Dict[str, Any] = {
            "schema": "halo_master_authorization_v2",
            "schema_version": schema_version,
            "project_id": "ZYD_HALO",
            "target_class": eff_tclass,
            "approval_namespace": eff_ns,
            "approval_id": eff_aid,
            "nonce": use_nonce,
            "status": "APPROVED",
            "issuer_window": issuer_window,
            "approved_by": approved_by,
            "issued_utc": iss,
            "expires_utc": exp,
            "snapshot_version": snap,
            "target_binding": tbind,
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
            signer_role=approved_by if approved_by in (htc.ALLOWED_SIGNER_ROLES | htc.REQUIRED_QA_SIGNER_ROLES) else "00_MASTER",
        )
        auth_p = out_dir / f"{prefix}_auth_v2.json"
        auth_p.write_text(json.dumps(signed_auth, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        auth_sha = htc.sha256_file(auth_p)

        tb_payload = {
            "schema": "halo_master_trusted_baseline_v2",
            "schema_version": tb_schema_version,
            "owner_window": tb_owner_window,
            "snapshot_version": snap,
            "approved_authorizations": [
                {
                    "target_class": tb_target_class if tb_target_class is not None else eff_tclass,
                    "approval_namespace": tb_approval_namespace if tb_approval_namespace is not None else eff_ns,
                    "approval_id": eff_aid,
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
            signer_role=tb_owner_window if tb_owner_window in (htc.ALLOWED_SIGNER_ROLES | htc.REQUIRED_QA_SIGNER_ROLES) else "00_MASTER",
        )
        tb_p = out_dir / f"{prefix}_trusted_baseline_v2.json"
        tb_p.write_text(json.dumps(signed_tb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return auth_p, tb_p

    def write_signed_qa_platform_admission(
        self,
        out_path: Path,
        *,
        admitted_engine_version: str = htc.ENGINE_VERSION,
        pinned_master_trust_root_sha256: Optional[str] = None,
        pinned_qa_trust_root_sha256: Optional[str] = None,
        executor_code_bundle_sha256: Optional[str] = None,
        dependency_fingerprint_sha256: Optional[str] = None,
        evidence_report_sha256: Optional[str] = None,
        formal_routing_authorized: bool = False,
        schema_version: str = "1.1.0",
        priv: Optional[Ed25519PrivateKey] = None,
        key_id: Optional[str] = None,
        signer_role: str = "01_QA",
        issuer_role: str = "01_QA",
        domain: str = htc.DOMAIN_PLATFORM_CAPABILITY_ADMISSION,
        expires_utc: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        digs = htc.compute_runtime_executor_digests()
        mtr_sha = pinned_master_trust_root_sha256 or htc.sha256_file(self.trust_root_path)
        qtr_sha = pinned_qa_trust_root_sha256 or htc.sha256_file(self.qa_trust_root_path)
        payload = {
            "_test_only_notice": "EPHEMERAL ISOLATED TEST FIXTURE — NOT A REAL 01_QA CREDENTIAL",
            "schema": "halo_qa_platform_capability_admission_v1",
            "schema_version": schema_version,
            "credential_type": "QA_PLATFORM_CAPABILITY_ADMISSION",
            "credential_id": f"TEST-QA-PLAT-{uuid.uuid4().hex[:8].upper()}",
            "admission_stage": "STAGE_4_PLATFORM_CAPABILITY",
            "issuer_role": issuer_role,
            "status": "ADMITTED",
            "formal_routing_authorized": formal_routing_authorized,
            "admitted_engine_version": admitted_engine_version,
            "executor_code_bundle_sha256": executor_code_bundle_sha256 or digs["executor_code_bundle_sha256"],
            "dependency_fingerprint_sha256": dependency_fingerprint_sha256 or digs["dependency_fingerprint_sha256"],
            "pinned_master_trust_root_sha256": mtr_sha,
            "pinned_qa_trust_root_sha256": qtr_sha,
            "controlled_test_evidence": {
                "evidence_report_sha256": evidence_report_sha256 or ("a" * 64),
                "tested_target_class": htc.TARGET_CLASS_CONTROLLED_TEST,
                "controlled_test_passed": True,
                "replay_ledger_continuity_verified": True,
            },
            "issued_utc": (now - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "expires_utc": expires_utc or (now + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        signed = self.sign_envelope(
            payload, domain,
            priv=priv or self.qa_priv,
            key_id=key_id or self.qa_key_id,
            signer_role=signer_role,
        )
        out_path.write_text(json.dumps(signed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return signed

    def write_signed_qa_formal_clearance(
        self,
        out_path: Path,
        *,
        platform_admission_path: Path,
        signed_target_manifest_path: Path,
        signed_target_manifest_obj: Dict[str, Any],
        admitted_engine_version: str = htc.ENGINE_VERSION,
        pinned_master_trust_root_sha256: Optional[str] = None,
        pinned_qa_trust_root_sha256: Optional[str] = None,
        executor_code_bundle_sha256: Optional[str] = None,
        dependency_fingerprint_sha256: Optional[str] = None,
        canonical_target_pcb_path_sha256: Optional[str] = None,
        approved_cleanup_uuids: Optional[List[str]] = None,
        schema_version: str = "1.1.0",
        priv: Optional[Ed25519PrivateKey] = None,
        key_id: Optional[str] = None,
        signer_role: str = "01_QA",
        issuer_role: str = "01_QA",
        domain: str = htc.DOMAIN_FORMAL_TARGET_CLEARANCE,
        expires_utc: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        digs = htc.compute_runtime_executor_digests()
        pa_sha = htc.sha256_file(platform_admission_path)
        tm_sha = htc.sha256_file(signed_target_manifest_path)
        mtr_sha = pinned_master_trust_root_sha256 or htc.sha256_file(self.trust_root_path)
        qtr_sha = pinned_qa_trust_root_sha256 or htc.sha256_file(self.qa_trust_root_path)
        tpb = signed_target_manifest_obj.get("target_path_binding") or {}
        c_p_sha = canonical_target_pcb_path_sha256 or tpb.get("canonical_target_pcb_path_sha256") or ("0" * 64)
        payload = {
            "_test_only_notice": "EPHEMERAL ISOLATED TEST FIXTURE — NOT A REAL 01_QA CREDENTIAL",
            "schema": "halo_qa_formal_target_clearance_v1",
            "schema_version": schema_version,
            "credential_type": "QA_FORMAL_TARGET_CLEARANCE",
            "credential_id": f"TEST-QA-CLR-{uuid.uuid4().hex[:8].upper()}",
            "admission_stage": "STAGE_6_FORMAL_TARGET_CLEARANCE",
            "target_class": htc.TARGET_CLASS_FORMAL_SNAP1,
            "issuer_role": issuer_role,
            "status": "CLEARED",
            "formal_routing_authorized": True,
            "admitted_engine_version": admitted_engine_version,
            "executor_code_bundle_sha256": executor_code_bundle_sha256 or digs["executor_code_bundle_sha256"],
            "dependency_fingerprint_sha256": dependency_fingerprint_sha256 or digs["dependency_fingerprint_sha256"],
            "pinned_master_trust_root_sha256": mtr_sha,
            "pinned_qa_trust_root_sha256": qtr_sha,
            "platform_admission_sha256": pa_sha,
            "snapshot_version": str(signed_target_manifest_obj.get("snapshot_version") or "SNAP-1-TEST"),
            "canonical_target_pcb_path_sha256": c_p_sha,
            "target_hashes": {
                "pcb_sha256": signed_target_manifest_obj["target_pcb_sha256"],
                "sch_sha256": signed_target_manifest_obj["target_sch_sha256"],
                "pro_sha256": signed_target_manifest_obj["target_pro_sha256"],
                "dru_sha256": signed_target_manifest_obj["target_dru_sha256"],
                "netlist_sha256": signed_target_manifest_obj["qa_canonical_netlist_sha256"],
                "fp_lib_table_sha256": signed_target_manifest_obj.get("fp_lib_table_sha256"),
                "footprints_tree_sha256": signed_target_manifest_obj.get("footprint_libs_digest"),
                "target_manifest_sha256": tm_sha,
            },
            "approved_cleanup_uuids": approved_cleanup_uuids or [],
            "issued_utc": (now - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "expires_utc": expires_utc or (now + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        signed = self.sign_envelope(
            payload, domain,
            priv=priv or self.qa_priv,
            key_id=key_id or self.qa_key_id,
            signer_role=signer_role,
        )
        out_path.write_text(json.dumps(signed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return signed

    def write_signed_ledger_bootstrap_auth(
        self,
        out_path: Path,
        *,
        ledger_path: Path,
        ledger_id: str,
        environment: str = "ISOLATED_TEST_ONLY",
        priv: Optional[Ed25519PrivateKey] = None,
        key_id: Optional[str] = None,
        signer_role: str = "00_MASTER",
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        payload = {
            "_test_only_notice": "EPHEMERAL ISOLATED TEST FIXTURE — NOT A PRODUCTION LEDGER BOOTSTRAP GRANT",
            "schema": "halo_ledger_bootstrap_authorization_v1",
            "schema_version": "1.0.0",
            "status": "APPROVED",
            "environment": environment,
            "ledger_id": ledger_id,
            "canonical_ledger_path_sha256": htc.canonical_fs_path_sha256(ledger_path),
            "issued_utc": (now - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "expires_utc": (now + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        signed = self.sign_envelope(
            payload, htc.DOMAIN_LEDGER_BOOTSTRAP_AUTH,
            priv=priv or self.master_priv, key_id=key_id or self.master_key_id, signer_role=signer_role,
        )
        out_path.write_text(json.dumps(signed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return signed

    def write_signed_ledger_migration_auth(
        self,
        out_path: Path,
        *,
        source_ledger_path: Path,
        target_ledger_path: Path,
        source_schema: str,
        source_consumed_count: int,
        target_ledger_id: str,
        environment: str = "ISOLATED_TEST_ONLY",
        priv: Optional[Ed25519PrivateKey] = None,
        key_id: Optional[str] = None,
        signer_role: str = "00_MASTER",
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        payload = {
            "_test_only_notice": "EPHEMERAL ISOLATED TEST FIXTURE — NOT A PRODUCTION LEDGER MIGRATION GRANT",
            "schema": "halo_ledger_migration_authorization_v1",
            "schema_version": "1.0.0",
            "status": "APPROVED",
            "environment": environment,
            "source_schema": source_schema,
            "source_ledger_sha256": htc.sha256_file(source_ledger_path),
            "source_consumed_count": source_consumed_count,
            "target_ledger_id": target_ledger_id,
            "canonical_target_ledger_path_sha256": htc.canonical_fs_path_sha256(target_ledger_path),
            "issued_utc": (now - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "expires_utc": (now + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        signed = self.sign_envelope(
            payload, htc.DOMAIN_LEDGER_MIGRATION_AUTH,
            priv=priv or self.master_priv, key_id=key_id or self.master_key_id, signer_role=signer_role,
        )
        out_path.write_text(json.dumps(signed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return signed
