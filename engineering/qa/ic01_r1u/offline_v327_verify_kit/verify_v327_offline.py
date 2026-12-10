#!/usr/bin/env python3
"""
Self-Contained Offline Minimal Verifier for HALO EDA Executor v3.2.7 (`374018b7`)
=================================================================================
Contract Version: 5.1
Closes: R1T-GPT-QA-01 (linked to R1S-GPT-QA-01):
          - CE-U1: Caller switching replay_guard_store_path from Ledger A to Ledger B ->
            TrustedHarnessAuthority exclusively owns a single canonical replay store
            path + signed Genesis ID + companion signed Continuity Anchor + in-memory
            monotonic watermark; caller path override is structurally rejected
            (CALLER_REPLAY_STORE_OVERRIDE_FORBIDDEN) and cross-authority/cross-path
            replays fail cryptographic genesis/path-hash verification.
          - CE-U2: Deleting replay store and replaying under default args ->
            explicit authorized isolated bootstrap (initialize_isolated) writes signed
            Genesis + Anchor; fresh attestation ALWAYS enforces require_existing=True,
            verifies full Ed25519 store signatures, companion anchor continuity, and
            rollback/restart monotonicity; missing/deleted/rolled-back/corrupted state
            fails closed.
        R1T-GPT-QA-02 (linked to R1S-GPT-QA-02):
          - CE-U3: Default verify_on_disk=False producing fresh_execution_attested=True
            with semantic_verified=False -> verify_on_disk defaults to True AND in
            FRESH_RUN_ATTESTATION mode verify_on_disk=False is structurally rejected
            (FRESH_RUN_MANDATORY_ON_DISK_SEMANTIC_VERIFICATION_CANNOT_BE_DISABLED).
            Full halo_trust_core semantic verification MUST succeed (semantic_verified=True)
            BEFORE atomic replay-store consumption.
Retains: ALL 12 prior CEs (R1S CE-T1..T3, R1R CE-01..04, R1Q CE-01..05),
         R1P-GPT-QA-01/02, R1O-GPT-QA-01, R1N-GPT-QA-01.

EXIT-CODE CONTRACT: PASS=0 / FAIL=1 / PARTIAL=2 / BLOCKED=3.
NEVER modifies the 10 governed v3.2.7 runtime modules, their hashes, or bundle.
NEVER touches production keys or production ledgers.
"""
from __future__ import annotations

import argparse
import contextlib
import errno
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Tuple

try:
    import fcntl  # type: ignore
except ImportError:  # Windows
    fcntl = None  # type: ignore

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

KIT_ROOT = Path(__file__).resolve().parent
RUNTIME_ROOT = KIT_ROOT / "runtime"
TOOLS_DIR = RUNTIME_ROOT / "engineering/eda/EDA-03/tools"
FIXTURES_DIR = KIT_ROOT / "fixtures"
MANIFEST_PATH = KIT_ROOT / "EXPECTED_DIGESTS_AND_DEPS.json"
FROZEN_7CLI_PATH = KIT_ROOT / "FROZEN_7CLI_CONTRACT.json"

CONTRACT_VERSION = "5.1"

AUTHORITATIVE_FROZEN_7CLI_SOURCE_COMMIT = "0a916174ff429af057d86a3bc305a58a90b847d8"
AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB = "0b8a98580c17cb885f47c154d0d6bb1fbe1807cd"
AUTHORITATIVE_FROZEN_7CLI_SHA256 = "aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c"

TRUSTED_INJECTION_SOURCE_ALLOWLIST = "ISOLATED_QA_HARNESS_SIGNED_CONTEXT"
TRUSTED_VERIFIER_SCHEMA = "zyd_halo_qa_trusted_verifier_v2"
TRUSTED_VERIFIER_ROLE = "ISOLATED_QA_HARNESS_TRUST_ROOT"
SIGNED_INJECTION_SCHEMA = "zyd_halo_qa_signed_fault_injection_v2"
REPLAY_GUARD_SCHEMA = "zyd_halo_qa_replay_guard_v2"
CONTINUITY_ANCHOR_SCHEMA = "zyd_halo_qa_continuity_anchor_v1"
AUTHORITY_STATE_SCHEMA = "zyd_halo_qa_isolated_authority_state_v1"

MODE_FRESH_RUN_ATTESTATION = "FRESH_RUN_ATTESTATION"
MODE_HISTORICAL_ARCHIVE_READONLY = "HISTORICAL_ARCHIVE_READONLY"

BARRIER_SUFFIX = ".durability.committing"
ENFORCEMENT_VERIFY_FRAME = "halo_trust_core._verify_against_checkpoint"
ENFORCEMENT_LOAD_FRAME = "halo_trust_core._load_and_verify_external_checkpoint_full"

ALLOWED_PROBE_BOOTSTRAP_PREFIXES: Tuple[Tuple[str, ...], ...] = (
    (
        "<string>.<module>",
        "<frozen runpy>.run_path",
        "<frozen runpy>._run_module_code",
        "<frozen runpy>._run_code",
    ),
    (
        "<string>.<module>",
        "runpy.run_path",
        "runpy._run_module_code",
        "runpy._run_code",
    ),
)

_TRUST_CORE_TAIL = [
    "halo_trust_core.verify_signed_authorization_bundle",
    "halo_trust_core.preflight_check",
    "halo_trust_core.validate_and_load",
    "halo_trust_core._validate_and_load_locked",
    ENFORCEMENT_VERIFY_FRAME,
    ENFORCEMENT_LOAD_FRAME,
]

AUTHORITATIVE_7CLI_SPECS: Dict[str, Dict[str, Any]] = {
    "1_v3_apply": {
        "script": "engineering/eda/EDA-03/tools/halo_patch_engine_v3.py",
        "subcommand": "apply",
        "authorized_operation": "apply_patch",
        "expected_negative_exit_code": 3,
        "expected_negative_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
        "expected_fault_path": "halo_patch_engine_v3.apply -> halo_trust_core.ReplayLedger._verify_against_checkpoint",
        "exact_legal_call_chain": [
            "halo_patch_engine_v3.<module>",
            "halo_patch_engine_v3.main",
            "halo_patch_engine_v3.apply_patch_v3",
            "halo_patch_engine_v3.verify_signed_patch_authorization",
        ] + _TRUST_CORE_TAIL,
    },
    "2_v2_apply": {
        "script": "engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py",
        "subcommand": "apply",
        "authorized_operation": "apply_patch",
        "expected_negative_exit_code": 3,
        "expected_negative_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
        "expected_fault_path": "apply_halo_v2_patch.apply -> halo_patch_engine_v3 -> halo_trust_core.ReplayLedger._verify_against_checkpoint",
        "exact_legal_call_chain": [
            "apply_halo_v2_patch.<module>",
            "halo_patch_engine_v3.main",
            "halo_patch_engine_v3.apply_patch_v3",
            "halo_patch_engine_v3.verify_signed_patch_authorization",
        ] + _TRUST_CORE_TAIL,
    },
    "3_pe_apply": {
        "script": "engineering/eda/tools/patch_engine.py",
        "subcommand": "apply",
        "authorized_operation": "apply_patch",
        "expected_negative_exit_code": 3,
        "expected_negative_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
        "expected_fault_path": "patch_engine.apply -> halo_patch_engine_v3 -> halo_trust_core.ReplayLedger._verify_against_checkpoint",
        "exact_legal_call_chain": [
            "patch_engine.<module>",
            "patch_engine.main",
            "patch_engine.apply_patch",
            "halo_patch_engine_v3.apply_patch_v3",
            "halo_patch_engine_v3.verify_signed_patch_authorization",
        ] + _TRUST_CORE_TAIL,
    },
    "4_exec_place": {
        "script": "engineering/eda/tools/halo_eda_exec.py",
        "subcommand": "place",
        "authorized_operation": "place_footprint",
        "expected_negative_exit_code": 3,
        "expected_negative_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
        "expected_fault_path": "halo_eda_exec.place -> halo_unified_mutations -> halo_trust_core.ReplayLedger._verify_against_checkpoint",
        "exact_legal_call_chain": [
            "halo_eda_exec.<module>",
            "halo_eda_exec.main",
            "halo_eda_exec.cmd_place",
            "halo_unified_mutations.governed_place_footprint_v320",
            "halo_unified_mutations._verify_common_preflight",
        ] + _TRUST_CORE_TAIL,
    },
    "5_exec_editsch": {
        "script": "engineering/eda/tools/halo_eda_exec.py",
        "subcommand": "edit-sch",
        "authorized_operation": "edit_schematic",
        "expected_negative_exit_code": 3,
        "expected_negative_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
        "expected_fault_path": "halo_eda_exec.edit-sch -> halo_unified_mutations -> halo_trust_core.ReplayLedger._verify_against_checkpoint",
        "exact_legal_call_chain": [
            "halo_eda_exec.<module>",
            "halo_eda_exec.main",
            "halo_eda_exec.cmd_edit_sch",
            "halo_unified_mutations.governed_edit_schematic_v320",
            "halo_unified_mutations._verify_common_preflight",
        ] + _TRUST_CORE_TAIL,
    },
    "6_exec_routereg": {
        "script": "engineering/eda/tools/halo_eda_exec.py",
        "subcommand": "route-region",
        "authorized_operation": "route_region",
        "expected_negative_exit_code": 3,
        "expected_negative_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
        "expected_fault_path": "halo_eda_exec.route-region -> halo_unified_mutations -> halo_trust_core.ReplayLedger._verify_against_checkpoint",
        "exact_legal_call_chain": [
            "halo_eda_exec.<module>",
            "halo_eda_exec.main",
            "halo_eda_exec.cmd_route_region",
            "halo_unified_mutations.governed_route_region_v320",
            "halo_unified_mutations._verify_common_preflight",
        ] + _TRUST_CORE_TAIL,
    },
    "7_sipi_router": {
        "script": "engineering/eda/EDA-03/tools/halo_v3_sipi_router.py",
        "subcommand": "main",
        "authorized_operation": "route_region",
        "expected_negative_exit_code": 3,
        "expected_negative_failure_code": "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
        "expected_fault_path": "halo_v3_sipi_router.run_halo_v3_sipi -> halo_trust_core.ReplayLedger._verify_against_checkpoint",
        "exact_legal_call_chain": [
            "halo_v3_sipi_router.<module>",
            "halo_v3_sipi_router.main",
            "halo_v3_sipi_router.run_halo_v3_sipi",
        ] + _TRUST_CORE_TAIL,
    },
}

EXIT_CODES = {
    "PASS": 0,
    "FAIL": 1,
    "PARTIAL": 2,
    "BLOCKED": 3,
}

REQUIRED_CHECKS_BY_PROFILE: Dict[str, List[str]] = {
    "posix_kicad9": [
        "DIGEST_AND_STATIC_INTEGRITY",
        "AUTHORITATIVE_7CLI_CONTRACT_INTEGRITY",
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
        "AUTHORITATIVE_7CLI_CONTRACT_INTEGRITY",
        "PROOF_04_windows_ntfs_isolated_and_prod_block",
    ],
}

_READONLY_TRACE_PROBE = r"""
import json, runpy, sys, traceback
from pathlib import Path

tools_dir = sys.argv[1]
script_path = sys.argv[2]
cli_args = sys.argv[3:]

sys.path.insert(0, tools_dir)
import halo_trust_core as htc

captured = []
_orig_init = htc.ReplayLedgerError.__init__

def _trace_init(self, failure_code, exit_code=htc.EXIT_BLOCKED, detail=None):
    st = traceback.extract_stack()[:-1]
    frames = []
    for fr in st:
        stem = Path(fr.filename).stem
        frames.append(f"{stem}.{fr.name}")
    captured.append({
        "failure_code": failure_code,
        "exit_code": exit_code,
        "detail": detail if isinstance(detail, dict) else None,
        "frames": frames,
    })
    return _orig_init(self, failure_code, exit_code, detail)

htc.ReplayLedgerError.__init__ = _trace_init
sys.path.insert(0, str(Path(script_path).resolve().parent))
sys.argv = [script_path] + cli_args
rc = 0
try:
    runpy.run_path(script_path, run_name="__main__")
except SystemExit as exc:
    rc = exc.code if isinstance(exc.code, int) else 1
print(
    "__HALO_QA_TRACE_JSON__:" + json.dumps({"probe_rc": rc, "probe_argv": list(sys.argv), "events": captured}, default=str),
    file=sys.stderr,
)
"""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def git_blob_sha1_bytes(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _is_nonempty_str(val: Any) -> bool:
    return type(val) is str and bool(val.strip())


def _is_valid_sha256_hex(val: Any) -> bool:
    return type(val) is str and len(val) == 64 and all(c in "0123456789abcdef" for c in val)


def _is_valid_hex(val: Any, min_len: int) -> bool:
    return type(val) is str and len(val) >= min_len and len(val) % 2 == 0 and all(c in "0123456789abcdef" for c in val)


def _normalize_path_str(val: Any) -> str | None:
    if type(val) is not str:
        return None
    s = val.strip()
    if not s or "\x00" in s:
        return None
    return os.path.normpath(s.replace("\\", "/")).replace("\\", "/")


# =============================================================================
# PILLAR A & B: AUTHORITY-OWNED UNIQUE REPLAY STORE & CONTINUITY LIFECYCLE
#               (Closes R1T-GPT-QA-01 CE-U1/CE-U2 + R1S-GPT-QA-01 CE-T1/CE-T2)
# =============================================================================
class AuthorityContinuityError(RuntimeError):
    """Raised fail-closed when authority initialization or restart continuity fails."""


def _canonical_path_sha256(p: Path) -> str:
    norm = _normalize_path_str(str(p.resolve()))
    assert norm is not None
    return sha256_bytes(norm.encode("utf-8"))


def _atomic_write_json_bytes(target_path: Path, payload: bytes) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(f".{target_path.name}.tmp.{os.getpid()}.{secrets.token_hex(4)}")
    with open(tmp_path, "wb") as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, target_path)
    if os.name == "posix":
        dir_fd = os.open(str(target_path.parent), os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)


class IsolatedRunReplayStore:
    """
    Authority-owned, Ed25519-authenticated, fail-closed, OS-locked, hash-chained
    anti-replay store paired with a companion signed Continuity Anchor.
    - NEVER auto-initializes during fresh-run consumption (require_existing is ALWAYS True).
    - NEVER touches production ledgers or production keys!
    """

    def __init__(self, store_path: Path, anchor_path: Path) -> None:
        self.store_path = Path(store_path).resolve()
        self.anchor_path = Path(anchor_path).resolve()
        self.lock_path = self.store_path.with_name(self.store_path.name + ".lock")
        self.canonical_store_path_sha256 = _canonical_path_sha256(self.store_path)

    @contextlib.contextmanager
    def _exclusive_lock(self, timeout_s: float = 10.0) -> Iterator[None]:
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        if fcntl is not None:
            lf = open(self.lock_path, "a+", encoding="utf-8")
            try:
                fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
                yield
            finally:
                try:
                    fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
                finally:
                    lf.close()
        else:
            deadline = time.monotonic() + timeout_s
            fd = None
            while True:
                try:
                    fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
                    break
                except FileExistsError:
                    if time.monotonic() > deadline:
                        raise TimeoutError(f"REPLAY_GUARD_LOCK_TIMEOUT:{self.lock_path}")
                    time.sleep(0.005)
            try:
                yield
            finally:
                if fd is not None:
                    os.close(fd)
                try:
                    self.lock_path.unlink()
                except FileNotFoundError:
                    pass

    def _verify_store_and_anchor_unlocked(
        self,
        *,
        authority_id: str,
        trust_root_id: str,
        store_genesis_id: str,
        pub_key: Ed25519PublicKey,
        min_expected_seq: int = 0,
        last_known_seq: int | None = None,
        last_known_chain_head: str | None = None,
    ) -> Tuple[bool, List[str], List[Dict[str, Any]], int, str]:
        if not self.store_path.is_file():
            return False, ["REPLAY_GUARD_STORE_MISSING_OR_DELETED_FAIL_CLOSED"], [], -1, "0" * 64
        if not self.anchor_path.is_file():
            return False, ["CONTINUITY_ANCHOR_MISSING_OR_DELETED_FAIL_CLOSED"], [], -1, "0" * 64

        try:
            raw_store = self.store_path.read_bytes()
            if not raw_store.strip():
                return False, ["REPLAY_GUARD_STORE_EMPTY_FAIL_CLOSED"], [], -1, "0" * 64
            doc = json.loads(raw_store.decode("utf-8"))
        except Exception as exc:
            return False, [f"REPLAY_GUARD_STORE_CORRUPTED_FAIL_CLOSED:{type(exc).__name__}"], [], -1, "0" * 64

        if type(doc) is not dict or doc.get("schema") != REPLAY_GUARD_SCHEMA or type(doc.get("entries")) is not list:
            return False, ["REPLAY_GUARD_STORE_INVALID_SCHEMA_FAIL_CLOSED"], [], -1, "0" * 64
        if doc.get("authority_id") != authority_id or doc.get("trust_root_id") != trust_root_id:
            return False, ["REPLAY_GUARD_STORE_AUTHORITY_MISMATCH_FAIL_CLOSED"], [], -1, "0" * 64
        if doc.get("store_genesis_id") != store_genesis_id:
            return False, ["REPLAY_GUARD_STORE_GENESIS_MISMATCH_FAIL_CLOSED"], [], -1, "0" * 64
        if doc.get("canonical_store_path_sha256") != self.canonical_store_path_sha256:
            return False, ["REPLAY_GUARD_STORE_CANONICAL_PATH_MISMATCH_FAIL_CLOSED"], [], -1, "0" * 64

        entries = doc["entries"]
        if len(entries) < 1:
            return False, ["REPLAY_GUARD_STORE_MISSING_GENESIS_ENTRY_FAIL_CLOSED"], [], -1, "0" * 64

        prev_hash = "0" * 64
        for idx, ent in enumerate(entries):
            if type(ent) is not dict:
                return False, [f"REPLAY_GUARD_STORE_ENTRY_MALFORMED:idx={idx}"], [], -1, prev_hash
            if ent.get("seq") != idx:
                return False, [f"REPLAY_GUARD_STORE_SEQ_DISCONTINUITY:idx={idx},seq={ent.get('seq')!r}"], [], -1, prev_hash
            if idx == 0 and ent.get("kind") != "GENESIS":
                return False, ["REPLAY_GUARD_STORE_FIRST_ENTRY_NOT_GENESIS"], [], -1, prev_hash
            if idx > 0 and ent.get("kind") != "FRESH_RUN_CONSUMED":
                return False, [f"REPLAY_GUARD_STORE_INVALID_ENTRY_KIND:idx={idx}"], [], -1, prev_hash
            if ent.get("authority_id") != authority_id or ent.get("trust_root_id") != trust_root_id:
                return False, [f"REPLAY_GUARD_STORE_ENTRY_AUTHORITY_MISMATCH:idx={idx}"], [], -1, prev_hash
            if ent.get("store_genesis_id") != store_genesis_id:
                return False, [f"REPLAY_GUARD_STORE_ENTRY_GENESIS_MISMATCH:idx={idx}"], [], -1, prev_hash
            if ent.get("canonical_store_path_sha256") != self.canonical_store_path_sha256:
                return False, [f"REPLAY_GUARD_STORE_ENTRY_PATH_HASH_MISMATCH:idx={idx}"], [], -1, prev_hash
            if ent.get("prev_entry_sha256") != prev_hash:
                return False, [f"REPLAY_GUARD_STORE_CHAIN_BROKEN:idx={idx}"], [], -1, prev_hash
            body = {k: v for k, v in ent.items() if k not in ("entry_sha256", "authority_signature_ed25519_hex")}
            canon = canonical_json_bytes(body)
            exp_h = sha256_bytes(canon)
            if ent.get("entry_sha256") != exp_h:
                return False, [f"REPLAY_GUARD_STORE_ENTRY_HASH_MISMATCH:idx={idx}"], [], -1, prev_hash
            sig_hex = ent.get("authority_signature_ed25519_hex")
            if not _is_valid_hex(sig_hex, 128) or len(str(sig_hex)) != 128:
                return False, [f"REPLAY_GUARD_STORE_ENTRY_SIGNATURE_MISSING:idx={idx}"], [], -1, prev_hash
            try:
                pub_key.verify(bytes.fromhex(sig_hex), canon)
            except (InvalidSignature, ValueError):
                return False, [f"REPLAY_GUARD_STORE_ENTRY_SIGNATURE_INVALID:idx={idx}"], [], -1, prev_hash
            prev_hash = exp_h

        disk_seq = len(entries) - 1
        if doc.get("chain_head_sha256") != prev_hash or doc.get("latest_seq") != disk_seq:
            return False, ["REPLAY_GUARD_STORE_CHAIN_HEAD_OR_SEQ_MISMATCH_FAIL_CLOSED"], [], -1, prev_hash

        # Verify companion signed Continuity Anchor
        try:
            raw_anchor = self.anchor_path.read_bytes()
            if not raw_anchor.strip():
                return False, ["CONTINUITY_ANCHOR_EMPTY_FAIL_CLOSED"], [], -1, prev_hash
            anchor = json.loads(raw_anchor.decode("utf-8"))
        except Exception as exc:
            return False, [f"CONTINUITY_ANCHOR_CORRUPTED_FAIL_CLOSED:{type(exc).__name__}"], [], -1, prev_hash

        if type(anchor) is not dict or anchor.get("schema") != CONTINUITY_ANCHOR_SCHEMA:
            return False, ["CONTINUITY_ANCHOR_INVALID_SCHEMA_FAIL_CLOSED"], [], -1, prev_hash
        anchor_body = {k: v for k, v in anchor.items() if k != "authority_signature_ed25519_hex"}
        anchor_sig = anchor.get("authority_signature_ed25519_hex")
        if not _is_valid_hex(anchor_sig, 128) or len(str(anchor_sig)) != 128:
            return False, ["CONTINUITY_ANCHOR_SIGNATURE_MISSING_FAIL_CLOSED"], [], -1, prev_hash
        try:
            pub_key.verify(bytes.fromhex(anchor_sig), canonical_json_bytes(anchor_body))
        except (InvalidSignature, ValueError):
            return False, ["CONTINUITY_ANCHOR_SIGNATURE_INVALID_FAIL_CLOSED"], [], -1, prev_hash

        if (
            anchor.get("authority_id") != authority_id
            or anchor.get("trust_root_id") != trust_root_id
            or anchor.get("store_genesis_id") != store_genesis_id
            or anchor.get("canonical_store_path_sha256") != self.canonical_store_path_sha256
        ):
            return False, ["CONTINUITY_ANCHOR_BINDING_MISMATCH_FAIL_CLOSED"], [], -1, prev_hash

        if anchor.get("latest_seq") != disk_seq or anchor.get("chain_head_sha256") != prev_hash:
            return False, ["REPLAY_GUARD_STORE_ROLLBACK_OR_ANCHOR_DIVERGENCE_FAIL_CLOSED"], [], -1, prev_hash

        if disk_seq < min_expected_seq:
            return False, [f"REPLAY_GUARD_STORE_ROLLBACK_BELOW_MIN_SEQ:disk={disk_seq},min={min_expected_seq}"], [], -1, prev_hash

        if last_known_seq is not None:
            if disk_seq < last_known_seq:
                return False, [f"REPLAY_GUARD_STORE_ROLLBACK_VS_AUTHORITY_MEMORY:disk={disk_seq},mem={last_known_seq}"], [], -1, prev_hash
            if disk_seq == last_known_seq and last_known_chain_head is not None and prev_hash != last_known_chain_head:
                return False, ["REPLAY_GUARD_STORE_FORK_OR_REPLACE_VS_AUTHORITY_MEMORY"], [], -1, prev_hash

        return True, [], entries, disk_seq, prev_hash

    def initialize_genesis(
        self,
        *,
        authority_id: str,
        trust_root_id: str,
        store_genesis_id: str,
        sign_fn: Callable[[bytes], str],
    ) -> Tuple[int, str]:
        with self._exclusive_lock():
            if self.store_path.exists() or self.anchor_path.exists():
                raise AuthorityContinuityError("REFUSING_TO_OVERWRITE_EXISTING_AUTHORITY_REPLAY_STORE")
            body = {
                "seq": 0,
                "kind": "GENESIS",
                "authority_id": authority_id,
                "trust_root_id": trust_root_id,
                "store_genesis_id": store_genesis_id,
                "canonical_store_path_sha256": self.canonical_store_path_sha256,
                "prev_entry_sha256": "0" * 64,
            }
            canon = canonical_json_bytes(body)
            ent_sha = sha256_bytes(canon)
            entry = dict(body)
            entry["entry_sha256"] = ent_sha
            entry["authority_signature_ed25519_hex"] = sign_fn(canon)
            self._save_store_and_anchor_unlocked(
                authority_id=authority_id,
                trust_root_id=trust_root_id,
                store_genesis_id=store_genesis_id,
                entries=[entry],
                latest_seq=0,
                chain_head=ent_sha,
                sign_fn=sign_fn,
            )
            return 0, ent_sha

    def _save_store_and_anchor_unlocked(
        self,
        *,
        authority_id: str,
        trust_root_id: str,
        store_genesis_id: str,
        entries: List[Dict[str, Any]],
        latest_seq: int,
        chain_head: str,
        sign_fn: Callable[[bytes], str],
    ) -> None:
        doc = {
            "schema": REPLAY_GUARD_SCHEMA,
            "authority_id": authority_id,
            "trust_root_id": trust_root_id,
            "store_genesis_id": store_genesis_id,
            "canonical_store_path_sha256": self.canonical_store_path_sha256,
            "entry_count": len(entries),
            "latest_seq": latest_seq,
            "chain_head_sha256": chain_head,
            "entries": entries,
        }
        anchor_body = {
            "schema": CONTINUITY_ANCHOR_SCHEMA,
            "authority_id": authority_id,
            "trust_root_id": trust_root_id,
            "store_genesis_id": store_genesis_id,
            "canonical_store_path_sha256": self.canonical_store_path_sha256,
            "latest_seq": latest_seq,
            "chain_head_sha256": chain_head,
        }
        anchor_doc = dict(anchor_body)
        anchor_doc["authority_signature_ed25519_hex"] = sign_fn(canonical_json_bytes(anchor_body))
        _atomic_write_json_bytes(self.store_path, (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        _atomic_write_json_bytes(self.anchor_path, (json.dumps(anchor_doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))

    def consume_fresh_once(
        self,
        *,
        authority_id: str,
        trust_root_id: str,
        store_genesis_id: str,
        pub_key: Ed25519PublicKey,
        sign_fn: Callable[[bytes], str],
        run_tx_id: str,
        run_nonce: str,
        barrier_commit_id: str,
        context_sha256: str,
        last_known_seq: int,
        last_known_chain_head: str,
    ) -> Tuple[bool, List[str], int, str]:
        try:
            with self._exclusive_lock():
                ok, errs, entries, disk_seq, prev_hash = self._verify_store_and_anchor_unlocked(
                    authority_id=authority_id,
                    trust_root_id=trust_root_id,
                    store_genesis_id=store_genesis_id,
                    pub_key=pub_key,
                    min_expected_seq=0,
                    last_known_seq=last_known_seq,
                    last_known_chain_head=last_known_chain_head,
                )
                if not ok:
                    return False, errs, last_known_seq, last_known_chain_head
                for ent in entries[1:]:
                    if (
                        ent.get("run_tx_id") == run_tx_id
                        or ent.get("run_nonce") == run_nonce
                        or ent.get("barrier_commit_id") == barrier_commit_id
                        or ent.get("context_sha256") == context_sha256
                    ):
                        return False, ["FRESH_RUN_EVIDENCE_REPLAY_REJECTED"], disk_seq, prev_hash
                next_seq = disk_seq + 1
                body = {
                    "seq": next_seq,
                    "kind": "FRESH_RUN_CONSUMED",
                    "authority_id": authority_id,
                    "trust_root_id": trust_root_id,
                    "store_genesis_id": store_genesis_id,
                    "canonical_store_path_sha256": self.canonical_store_path_sha256,
                    "run_tx_id": run_tx_id,
                    "run_nonce": run_nonce,
                    "barrier_commit_id": barrier_commit_id,
                    "context_sha256": context_sha256,
                    "prev_entry_sha256": prev_hash,
                }
                canon = canonical_json_bytes(body)
                ent_sha = sha256_bytes(canon)
                full_entry = dict(body)
                full_entry["entry_sha256"] = ent_sha
                full_entry["authority_signature_ed25519_hex"] = sign_fn(canon)
                entries.append(full_entry)
                self._save_store_and_anchor_unlocked(
                    authority_id=authority_id,
                    trust_root_id=trust_root_id,
                    store_genesis_id=store_genesis_id,
                    entries=entries,
                    latest_seq=next_seq,
                    chain_head=ent_sha,
                    sign_fn=sign_fn,
                )
                return True, [], next_seq, ent_sha
        except Exception as exc:
            return False, [f"REPLAY_GUARD_STORE_IO_ERROR_FAIL_CLOSED:{type(exc).__name__}:{exc}"], last_known_seq, last_known_chain_head


class TrustedHarnessAuthority:
    """
    Isolated QA execution authority that cryptographically and structurally owns:
      1. Ephemeral isolated Ed25519 keypair + unique authority_id / trust_root_id
      2. A SINGLE canonical anti-replay store path + signed store_genesis_id
      3. A companion Ed25519-signed Continuity Anchor + in-process monotonic watermark
    NEVER touches production trust roots, production keys, or production ledgers.

    Explicit Threat-Model Boundary:
      - Within the isolated QA runner process and local filesystem, prevents caller store
        switching (CE-U1), store deletion/auto-reinit replay (CE-U2), arbitrary root
        replacement, unauthorized re-initialization, path relocation, and single-file rollback.
      - Does NOT claim local hash chains or local files alone resist a privileged host/OS
        root adversary performing simultaneous snapshot rollback of store + anchor + memory;
        host-independent anti-rollback requires an external INFRA trust root (BLOCKED).
    """

    THREAT_MODEL_BOUNDARY: Dict[str, Any] = {
        "scope": "ISOLATED_QA_PROCESS_AND_FILESYSTEM_ONLY",
        "prevents_caller_store_switch": True,
        "prevents_delete_and_auto_reinit": True,
        "prevents_unauthenticated_root_swap": True,
        "prevents_single_file_rollback_and_relocation": True,
        "claims_local_hash_chain_resists_privileged_host_root_rollback": False,
        "production_host_independent_anti_rollback_requires_infra": "BLOCKED",
    }

    def __init__(
        self,
        *,
        _authorized_token: str,
        priv_key: Ed25519PrivateKey,
        state_dir: Path,
        authority_id: str,
        store_genesis_id: str,
        store: IsolatedRunReplayStore,
        authority_state_path: Path,
        last_known_seq: int,
        last_known_chain_head: str,
    ) -> None:
        if _authorized_token != "__INTERNAL_INITIALIZE_OR_RESUME_ONLY__":
            raise AuthorityContinuityError("USE_TrustedHarnessAuthority_initialize_isolated_OR_resume_isolated")
        self._priv = priv_key
        self._pub = priv_key.public_key()
        self._pub_raw = self._pub.public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.public_key_hex = self._pub_raw.hex()
        self.trust_root_id = sha256_bytes(self._pub_raw)[:16]
        self.authority_id = authority_id
        self.store_genesis_id = store_genesis_id
        self.state_dir = state_dir.resolve()
        self._store = store
        self.store_path = store.store_path
        self.anchor_path = store.anchor_path
        self.authority_state_path = authority_state_path.resolve()
        self.canonical_store_path_sha256 = store.canonical_store_path_sha256
        self._mem_lock = threading.Lock()
        self._last_known_seq = last_known_seq
        self._last_known_chain_head = last_known_chain_head

    def _sign_bytes(self, data: bytes) -> str:
        return self._priv.sign(data).hex()

    @classmethod
    def initialize_isolated(cls, state_dir: Path | str) -> "TrustedHarnessAuthority":
        """Explicit authorized isolated initialization of a unique authority + replay store + continuity anchor."""
        sdir = Path(state_dir).resolve()
        sdir.mkdir(parents=True, exist_ok=True)
        priv = Ed25519PrivateKey.generate()
        pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        tr_id = sha256_bytes(pub_raw)[:16]
        authority_id = f"qa_auth_{tr_id}"
        store_genesis_id = secrets.token_hex(16)
        store_path = (sdir / f"{authority_id}.replay_guard.json").resolve()
        anchor_path = (sdir / f"{authority_id}.continuity.anchor.json").resolve()
        auth_state_path = (sdir / f"{authority_id}.authority_state.json").resolve()
        if store_path.exists() or anchor_path.exists() or auth_state_path.exists():
            raise AuthorityContinuityError("ISOLATED_AUTHORITY_ALREADY_EXISTS_REFUSING_REINIT")

        store = IsolatedRunReplayStore(store_path, anchor_path)
        seq, head = store.initialize_genesis(
            authority_id=authority_id,
            trust_root_id=tr_id,
            store_genesis_id=store_genesis_id,
            sign_fn=lambda b: priv.sign(b).hex(),
        )
        priv_raw_hex = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()).hex()
        state_doc = {
            "schema": AUTHORITY_STATE_SCHEMA,
            "isolated_test_only_never_production": True,
            "authority_id": authority_id,
            "trust_root_id": tr_id,
            "public_key_hex": pub_raw.hex(),
            "isolated_ephemeral_priv_hex": priv_raw_hex,
            "store_genesis_id": store_genesis_id,
            "canonical_store_path": _normalize_path_str(str(store_path)),
            "canonical_store_path_sha256": store.canonical_store_path_sha256,
            "continuity_anchor_path": _normalize_path_str(str(anchor_path)),
        }
        _atomic_write_json_bytes(auth_state_path, (json.dumps(state_doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        return cls(
            _authorized_token="__INTERNAL_INITIALIZE_OR_RESUME_ONLY__",
            priv_key=priv,
            state_dir=sdir,
            authority_id=authority_id,
            store_genesis_id=store_genesis_id,
            store=store,
            authority_state_path=auth_state_path,
            last_known_seq=seq,
            last_known_chain_head=head,
        )

    @classmethod
    def resume_isolated(
        cls,
        state_dir: Path | str,
        *,
        authority_id: str,
        expected_store_genesis_id: str | None = None,
        expected_min_seq: int = 0,
    ) -> "TrustedHarnessAuthority":
        """Restart continuity verification: fails closed on missing, corrupted, relocated, or rolled-back state."""
        sdir = Path(state_dir).resolve()
        auth_state_path = (sdir / f"{authority_id}.authority_state.json").resolve()
        store_path = (sdir / f"{authority_id}.replay_guard.json").resolve()
        anchor_path = (sdir / f"{authority_id}.continuity.anchor.json").resolve()
        if not auth_state_path.is_file():
            raise AuthorityContinuityError("AUTHORITY_STATE_MISSING_ON_RESTART")
        try:
            st = json.loads(auth_state_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise AuthorityContinuityError(f"AUTHORITY_STATE_CORRUPTED_ON_RESTART:{type(exc).__name__}") from exc
        if type(st) is not dict or st.get("schema") != AUTHORITY_STATE_SCHEMA:
            raise AuthorityContinuityError("AUTHORITY_STATE_INVALID_SCHEMA")
        if st.get("authority_id") != authority_id:
            raise AuthorityContinuityError("AUTHORITY_ID_MISMATCH_ON_RESTART")
        try:
            priv = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(str(st.get("isolated_ephemeral_priv_hex"))))
        except Exception as exc:
            raise AuthorityContinuityError("AUTHORITY_KEY_INVALID_ON_RESTART") from exc
        pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        tr_id = sha256_bytes(pub_raw)[:16]
        if tr_id != st.get("trust_root_id") or f"qa_auth_{tr_id}" != authority_id:
            raise AuthorityContinuityError("AUTHORITY_KEY_DERIVATION_MISMATCH_ON_RESTART")
        genesis_id = str(st.get("store_genesis_id") or "")
        if expected_store_genesis_id is not None and genesis_id != expected_store_genesis_id:
            raise AuthorityContinuityError("AUTHORITY_GENESIS_MISMATCH_ON_RESTART")

        store = IsolatedRunReplayStore(store_path, anchor_path)
        if st.get("canonical_store_path_sha256") != store.canonical_store_path_sha256:
            raise AuthorityContinuityError("AUTHORITY_STORE_RELOCATED_ON_RESTART")

        with store._exclusive_lock():
            ok, errs, _, disk_seq, head = store._verify_store_and_anchor_unlocked(
                authority_id=authority_id,
                trust_root_id=tr_id,
                store_genesis_id=genesis_id,
                pub_key=priv.public_key(),
                min_expected_seq=expected_min_seq,
            )
            if not ok:
                raise AuthorityContinuityError("RESTART_CONTINUITY_FAILED:" + ";".join(errs))

        return cls(
            _authorized_token="__INTERNAL_INITIALIZE_OR_RESUME_ONLY__",
            priv_key=priv,
            state_dir=sdir,
            authority_id=authority_id,
            store_genesis_id=genesis_id,
            store=store,
            authority_state_path=auth_state_path,
            last_known_seq=disk_seq,
            last_known_chain_head=head,
        )

    @property
    def last_known_seq(self) -> int:
        with self._mem_lock:
            return self._last_known_seq

    def export_public_verifier(self) -> Dict[str, Any]:
        body = {
            "schema": TRUSTED_VERIFIER_SCHEMA,
            "authority_role": TRUSTED_VERIFIER_ROLE,
            "authority_id": self.authority_id,
            "trust_root_id": self.trust_root_id,
            "public_key_hex": self.public_key_hex,
            "store_genesis_id": self.store_genesis_id,
            "canonical_store_path": _normalize_path_str(str(self.store_path)),
            "canonical_store_path_sha256": self.canonical_store_path_sha256,
            "continuity_anchor_path": _normalize_path_str(str(self.anchor_path)),
        }
        out = dict(body)
        out["verifier_signature_ed25519_hex"] = self._sign_bytes(canonical_json_bytes(body))
        return out

    def issue_signed_injection_context(
        self,
        *,
        run_tx_id: str,
        checkpoint_path: str,
        checkpoint_sha256: str,
        ledger_path: str,
        ledger_sha256: str,
        barrier_path: str,
        barrier_sha256: str,
        barrier_commit_id: str,
        target_sha256_by_cli: Dict[str, str],
        run_nonce: str | None = None,
    ) -> Dict[str, Any]:
        nonce = run_nonce if run_nonce is not None else secrets.token_hex(16)
        payload = {
            "schema": SIGNED_INJECTION_SCHEMA,
            "injection_source": TRUSTED_INJECTION_SOURCE_ALLOWLIST,
            "authority_id": self.authority_id,
            "issued_by_trust_root_id": self.trust_root_id,
            "store_genesis_id": self.store_genesis_id,
            "canonical_store_path_sha256": self.canonical_store_path_sha256,
            "run_tx_id": run_tx_id,
            "run_nonce": nonce,
            "checkpoint_path": checkpoint_path,
            "checkpoint_sha256": checkpoint_sha256,
            "ledger_path": ledger_path,
            "ledger_sha256": ledger_sha256,
            "barrier_path": barrier_path,
            "barrier_sha256": barrier_sha256,
            "barrier_commit_id": barrier_commit_id,
            "target_sha256_by_cli": dict(target_sha256_by_cli),
        }
        canon = canonical_json_bytes(payload)
        sig_hex = self._sign_bytes(canon)
        out = dict(payload)
        out["context_sha256"] = sha256_bytes(canon)
        out["signature_ed25519_hex"] = sig_hex
        return out

    def consume_fresh_run_once(
        self,
        *,
        run_tx_id: str,
        run_nonce: str,
        barrier_commit_id: str,
        context_sha256: str,
    ) -> Tuple[bool, List[str], int]:
        with self._mem_lock:
            ok, errs, new_seq, new_head = self._store.consume_fresh_once(
                authority_id=self.authority_id,
                trust_root_id=self.trust_root_id,
                store_genesis_id=self.store_genesis_id,
                pub_key=self._pub,
                sign_fn=self._sign_bytes,
                run_tx_id=run_tx_id,
                run_nonce=run_nonce,
                barrier_commit_id=barrier_commit_id,
                context_sha256=context_sha256,
                last_known_seq=self._last_known_seq,
                last_known_chain_head=self._last_known_chain_head,
            )
            if ok:
                self._last_known_seq = new_seq
                self._last_known_chain_head = new_head
            return ok, errs, self._last_known_seq


def _validate_trusted_verifier(trusted_verifier: Any) -> Tuple[bool, List[str], Ed25519PublicKey | None, Dict[str, str]]:
    if trusted_verifier is None:
        return False, ["MISSING_INDEPENDENT_TRUSTED_VERIFIER_BLOCKED"], None, {}
    if type(trusted_verifier) is not dict:
        return False, [f"INVALID_TRUSTED_VERIFIER_TYPE:{type(trusted_verifier).__name__}"], None, {}
    if trusted_verifier.get("schema") != TRUSTED_VERIFIER_SCHEMA:
        return False, ["INVALID_TRUSTED_VERIFIER_SCHEMA"], None, {}
    if trusted_verifier.get("authority_role") != TRUSTED_VERIFIER_ROLE:
        return False, ["INVALID_TRUSTED_VERIFIER_ROLE"], None, {}
    pub_hex = trusted_verifier.get("public_key_hex")
    tr_id = trusted_verifier.get("trust_root_id")
    auth_id = trusted_verifier.get("authority_id")
    gen_id = trusted_verifier.get("store_genesis_id")
    cpath_sha = trusted_verifier.get("canonical_store_path_sha256")
    sig_hex = trusted_verifier.get("verifier_signature_ed25519_hex")
    if not _is_valid_hex(pub_hex, 64) or len(str(pub_hex)) != 64:
        return False, ["INVALID_TRUSTED_VERIFIER_PUBLIC_KEY_HEX"], None, {}
    try:
        pub_raw = bytes.fromhex(pub_hex)
        pub_key = Ed25519PublicKey.from_public_bytes(pub_raw)
    except Exception:
        return False, ["INVALID_TRUSTED_VERIFIER_ED25519_BYTES"], None, {}
    expected_id = sha256_bytes(pub_raw)[:16]
    if tr_id != expected_id or auth_id != f"qa_auth_{expected_id}":
        return False, ["TRUSTED_VERIFIER_ID_MISMATCH"], None, {}
    if not _is_valid_hex(gen_id, 32) or not _is_valid_sha256_hex(cpath_sha):
        return False, ["TRUSTED_VERIFIER_STORE_BINDING_INVALID"], None, {}
    if not _is_valid_hex(sig_hex, 128) or len(str(sig_hex)) != 128:
        return False, ["TRUSTED_VERIFIER_SIGNATURE_MISSING"], None, {}
    body = {k: v for k, v in trusted_verifier.items() if k != "verifier_signature_ed25519_hex"}
    try:
        pub_key.verify(bytes.fromhex(sig_hex), canonical_json_bytes(body))
    except (InvalidSignature, ValueError):
        return False, ["TRUSTED_VERIFIER_SIGNATURE_INVALID"], None, {}
    return True, [], pub_key, {
        "authority_id": str(auth_id),
        "trust_root_id": expected_id,
        "store_genesis_id": str(gen_id),
        "canonical_store_path_sha256": str(cpath_sha),
    }


# =============================================================================
# CALL-CHAIN & STDOUT PARSING HELPERS (Retained from v4.2)
# =============================================================================
def validate_call_frames_list(captured_frames: Any) -> Tuple[bool, List[str], List[str]]:
    if type(captured_frames) is not list:
        return False, [], [f"TRACE_INVALID_CALL_FRAMES_TYPE:{type(captured_frames).__name__}"]
    if len(captured_frames) < 2:
        return False, [], ["TRACE_MISSING_OR_TOO_SHORT_CALL_FRAMES"]
    errs: List[str] = []
    clean: List[str] = []
    for idx, fr in enumerate(captured_frames):
        if type(fr) is not str:
            errs.append(f"TRACE_INVALID_CALL_FRAME_ELEMENT_TYPE:idx={idx},type={type(fr).__name__}")
            continue
        s = fr.strip()
        if not s or "." not in s or s.startswith(".") or s.endswith("."):
            errs.append(f"TRACE_MALFORMED_CALL_FRAME:idx={idx}")
            continue
        clean.append(s)
    return len(errs) == 0, clean, errs


def strip_allowed_probe_bootstrap_prefix(frames: List[str]) -> List[str]:
    for prefix in ALLOWED_PROBE_BOOTSTRAP_PREFIXES:
        plen = len(prefix)
        if len(frames) >= plen and tuple(frames[:plen]) == prefix:
            return frames[plen:]
    return list(frames)


def validate_exact_legal_call_chain(
    captured_frames: Any,
    exact_legal_chain: List[str],
) -> Tuple[bool, List[str], List[str]]:
    ok_list, all_frames, list_errs = validate_call_frames_list(captured_frames)
    if not ok_list:
        return False, list_errs, []

    errs: List[str] = []
    seen_all: set[str] = set()
    for fr in all_frames:
        if fr in seen_all:
            errs.append(f"TRACE_DUPLICATE_CALL_FRAME:{fr}")
        seen_all.add(fr)

    governed = strip_allowed_probe_bootstrap_prefix(all_frames)
    allowed_set = set(exact_legal_chain)
    for fr in governed:
        if fr not in allowed_set:
            errs.append(f"TRACE_UNRELATED_OR_UNEXPECTED_FRAME:{fr}")

    if not governed or governed[-1] != ENFORCEMENT_LOAD_FRAME:
        errs.append(f"TRACE_TERMINAL_FRAME_NOT_CHECKPOINT_ENFORCEMENT:actual={governed[-1] if governed else None}")

    gov_set = set(governed)
    for req_fr in exact_legal_chain:
        if req_fr not in gov_set:
            errs.append(f"TRACE_MISSING_LEGAL_FRAME:{req_fr}")

    if governed != exact_legal_chain:
        errs.append(
            f"TRACE_EXACT_CALL_CHAIN_MISMATCH:expected_len={len(exact_legal_chain)},actual_len={len(governed)}"
        )
    return len(errs) == 0, errs, governed


def expect_rl_err(htc: Any, fn: Callable[[], Any]) -> Tuple[str | None, int, Dict[str, Any]]:
    try:
        r = fn()
        return None, 0, {"return": r}
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code, dict(exc.detail or {})
    except Exception as exc:  # pragma: no cover - defensive
        return f"UNEXPECTED:{type(exc).__name__}:{exc}", -1, {}


def parse_structured_json_stdout(stdout_text: str) -> Tuple[bool, Dict[str, Any] | None, str | None]:
    if type(stdout_text) is not str:
        return False, None, "NON_STRING_STDOUT"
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


def extract_stdout_barrier_detail(obj: Dict[str, Any] | None) -> Dict[str, Any]:
    if not isinstance(obj, dict):
        return {}
    det = obj.get("auth_error_detail")
    if not isinstance(det, dict):
        det = obj.get("detail")
    ar = obj.get("audit_record") if isinstance(obj.get("audit_record"), dict) else {}
    if not isinstance(det, dict):
        rr = ar.get("rejection_reason")
        if isinstance(rr, dict) and isinstance(rr.get("detail"), dict):
            det = rr["detail"].get("auth_error_detail") or rr["detail"]
    if not isinstance(det, dict):
        det = {}
    proof = det.get("proof") if isinstance(det.get("proof"), dict) else {}
    return {
        "checkpoint_path": det.get("checkpoint_path"),
        "durability_state": det.get("durability_state"),
        "commit_id": proof.get("commit_id"),
        "audit_checkpoint_sha256": ar.get("replay_checkpoint_sha256"),
    }


def extract_actual_subcommand_from_argv(probe_argv: Any) -> str | None:
    if type(probe_argv) is not list or len(probe_argv) < 2:
        return None
    first_arg = probe_argv[1]
    if type(first_arg) is not str or not first_arg.strip():
        return None
    if first_arg.startswith("-"):
        return "main"
    return first_arg.strip()


def synthesize_observed_fault_path(
    invoked_script_relpath: Any,
    invoked_subcommand: Any,
    captured_frames: Any,
) -> str:
    if not _is_nonempty_str(invoked_script_relpath):
        return "INVALID_SCRIPT_RELPATH"
    if not _is_nonempty_str(invoked_subcommand):
        return "MISSING_OR_INVALID_SUBCOMMAND"

    entry_mod = Path(invoked_script_relpath).stem
    matched_spec: Dict[str, Any] | None = None
    for spec in AUTHORITATIVE_7CLI_SPECS.values():
        if Path(spec["script"]).stem == entry_mod and spec["subcommand"] == invoked_subcommand:
            matched_spec = spec
            break
    if matched_spec is None:
        return f"UNRECOGNIZED_SCRIPT_SUBCOMMAND_PAIR:{entry_mod}.{invoked_subcommand}"

    ok_chain, chain_errs, _ = validate_exact_legal_call_chain(
        captured_frames, matched_spec["exact_legal_call_chain"]
    )
    if not ok_chain:
        return "INVALID_EXACT_CALL_CHAIN:" + ";".join(chain_errs)

    if entry_mod == "halo_patch_engine_v3":
        return f"halo_patch_engine_v3.{invoked_subcommand} -> halo_trust_core.ReplayLedger._verify_against_checkpoint"
    if entry_mod == "apply_halo_v2_patch":
        return f"apply_halo_v2_patch.{invoked_subcommand} -> halo_patch_engine_v3 -> halo_trust_core.ReplayLedger._verify_against_checkpoint"
    if entry_mod == "patch_engine":
        return f"patch_engine.{invoked_subcommand} -> halo_patch_engine_v3 -> halo_trust_core.ReplayLedger._verify_against_checkpoint"
    if entry_mod == "halo_eda_exec":
        return f"halo_eda_exec.{invoked_subcommand} -> halo_unified_mutations -> halo_trust_core.ReplayLedger._verify_against_checkpoint"
    if entry_mod == "halo_v3_sipi_router":
        return "halo_v3_sipi_router.run_halo_v3_sipi -> halo_trust_core.ReplayLedger._verify_against_checkpoint"
    return f"UNRECOGNIZED_ENTRY_MODULE:{entry_mod}"


def run_readonly_barrier_trace_probe(
    script_path: Path,
    cli_args: List[str],
    env: Dict[str, str],
) -> Dict[str, Any]:
    rr = subprocess.run(
        [sys.executable, "-c", _READONLY_TRACE_PROBE, str(TOOLS_DIR), str(script_path)] + cli_args,
        capture_output=True,
        text=True,
        env=env,
    )
    marker = "__HALO_QA_TRACE_JSON__:"
    for line in reversed(rr.stderr.splitlines()):
        if line.startswith(marker):
            try:
                payload = json.loads(line[len(marker):])
                events = payload.get("events") or []
                probe_argv = payload.get("probe_argv") or []
                for ev in events:
                    if ev.get("failure_code") == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED":
                        det = ev.get("detail") or {}
                        proof = det.get("proof") if isinstance(det.get("proof"), dict) else {}
                        return {
                            "probe_parsed": True,
                            "probe_rc": payload.get("probe_rc"),
                            "probe_argv": probe_argv,
                            "exception_failure_code": ev.get("failure_code"),
                            "exception_checkpoint_path": det.get("checkpoint_path"),
                            "exception_durability_state": det.get("durability_state"),
                            "exception_commit_id": proof.get("commit_id"),
                            "captured_call_frames": ev.get("frames") or [],
                        }
                return {
                    "probe_parsed": True,
                    "probe_rc": payload.get("probe_rc"),
                    "probe_argv": probe_argv,
                    "exception_failure_code": events[0].get("failure_code") if events else None,
                    "exception_checkpoint_path": None,
                    "exception_durability_state": None,
                    "exception_commit_id": None,
                    "captured_call_frames": events[0].get("frames", []) if events else [],
                }
            except Exception as exc:
                return {"probe_parsed": False, "probe_error": str(exc), "probe_argv": [], "captured_call_frames": []}
    return {"probe_parsed": False, "probe_error": "NO_TRACE_MARKER_IN_STDERR", "probe_argv": [], "captured_call_frames": []}


def verify_authoritative_7cli_contract(
    raw_bytes: bytes | None,
    parsed_contract: Any,
) -> Dict[str, Any]:
    violations: List[str] = []
    if raw_bytes is None or type(raw_bytes) is not bytes:
        return {
            "status": "BLOCKED",
            "pass": False,
            "violations": ["CONTRACT_FILE_MISSING"],
            "authoritative_sha256": AUTHORITATIVE_FROZEN_7CLI_SHA256,
            "authoritative_git_blob": AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB,
        }
    actual_sha = sha256_bytes(raw_bytes)
    actual_blob = git_blob_sha1_bytes(raw_bytes)
    if actual_sha != AUTHORITATIVE_FROZEN_7CLI_SHA256:
        violations.append(f"CONTRACT_SHA256_MISMATCH:expected={AUTHORITATIVE_FROZEN_7CLI_SHA256},actual={actual_sha}")
    if actual_blob != AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB:
        violations.append(f"CONTRACT_GIT_BLOB_MISMATCH:expected={AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB},actual={actual_blob}")

    if type(parsed_contract) is not dict or type(parsed_contract.get("clis")) is not list:
        violations.append("CONTRACT_CLIS_NOT_A_LIST")
    else:
        clis = parsed_contract["clis"]
        seen: set[str] = set()
        for spec in clis:
            if type(spec) is not dict or not _is_nonempty_str(spec.get("cli_id")):
                violations.append("CONTRACT_CLI_ENTRY_MALFORMED")
                continue
            cid = spec["cli_id"]
            if cid in seen:
                violations.append(f"DUPLICATE_CLI_ID_IN_CONTRACT:{cid}")
            seen.add(cid)
            if cid not in AUTHORITATIVE_7CLI_SPECS:
                violations.append(f"UNKNOWN_CLI_ID_IN_CONTRACT:{cid}")
                continue
            auth = AUTHORITATIVE_7CLI_SPECS[cid]
            for fld in ("script", "subcommand", "authorized_operation", "expected_negative_exit_code", "expected_negative_failure_code", "expected_fault_path"):
                if spec.get(fld) != auth[fld]:
                    violations.append(f"CONTRACT_SPEC_MISMATCH:{cid}:{fld}")
        for req_cid in AUTHORITATIVE_7CLI_SPECS:
            if req_cid not in seen:
                violations.append(f"MISSING_AUTHORITATIVE_CLI_IN_CONTRACT:{req_cid}")

    ok = len(violations) == 0
    return {
        "status": "PASS" if ok else "FAIL",
        "pass": ok,
        "authoritative_source_commit": AUTHORITATIVE_FROZEN_7CLI_SOURCE_COMMIT,
        "authoritative_sha256": AUTHORITATIVE_FROZEN_7CLI_SHA256,
        "actual_sha256": actual_sha,
        "authoritative_git_blob": AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB,
        "actual_git_blob": actual_blob,
        "unique_authoritative_cli_count": len(AUTHORITATIVE_7CLI_SPECS),
        "violations": violations,
    }


# =============================================================================
# PILLAR C: REAL HALO_TRUST_CORE SEMANTIC VERIFICATION ON DISK (CE-T3)
# =============================================================================
def _load_halo_trust_core_readonly() -> Any:
    if str(TOOLS_DIR) not in sys.path:
        sys.path.insert(0, str(TOOLS_DIR))
    import halo_trust_core as htc  # noqa: E402
    return htc


def _verify_on_disk_ledger_checkpoint_barrier_semantics(
    raw_led: Path,
    raw_cp: Path,
    raw_bar: Path,
    *,
    expected_led_sha: str,
    expected_cp_sha: str,
    expected_bar_sha: str,
    expected_commit_id: str,
) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Full semantic verification using the untouched fixed halo_trust_core v3.2.7 module
    (Closes R1S-GPT-QA-02 CE-T3):
      - Raw existence & SHA-256 match alone is NEVER sufficient!
      - Verifies halo_replay_ledger_v4 schema, hash-chain, sequence, durability proof, zero pending WAL
      - Verifies halo_replay_checkpoint_v1 JSONL schema, hash-chain, and exact cross-binding to
        ledger_id, ledger_file_sha256, ledger_chain_tip_sha256, ledger_sequence_number
      - Verifies halo_durability_proof_v1 barrier schema, target_basename, target_file_sha256, target_bytes, commit_id
      - Verifies live load_and_verify_external_checkpoint() actually fails closed with
        REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED (rc=3) matching commit_id!
    """
    errs: List[str] = []
    summary: Dict[str, Any] = {"semantic_verified": False}

    # 1) File existence + raw SHA-256
    if not raw_cp.is_file():
        errs.append("ON_DISK_CHECKPOINT_FILE_NOT_FOUND")
    elif sha256_file(raw_cp) != expected_cp_sha:
        errs.append("ON_DISK_CHECKPOINT_SHA256_MISMATCH")

    if not raw_led.is_file():
        errs.append("ON_DISK_LEDGER_FILE_NOT_FOUND")
    elif sha256_file(raw_led) != expected_led_sha:
        errs.append("ON_DISK_LEDGER_SHA256_MISMATCH")

    if not raw_bar.is_file():
        errs.append("ON_DISK_BARRIER_FILE_NOT_FOUND")
    elif sha256_file(raw_bar) != expected_bar_sha:
        errs.append("ON_DISK_BARRIER_SHA256_MISMATCH")

    if errs:
        return False, errs, summary

    htc = _load_halo_trust_core_readonly()

    # 2) Ledger full semantic validation via halo_trust_core.ReplayLedger
    led_obj: Dict[str, Any] | None = None
    try:
        rl = htc.ReplayLedger(raw_led, isolated_test_mode=True)
        led_obj = rl.validate_and_load()
    except htc.ReplayLedgerError as exc:
        errs.append(f"ON_DISK_LEDGER_SEMANTIC_INVALID:{exc.failure_code}")
    except Exception as exc:
        errs.append(f"ON_DISK_LEDGER_SEMANTIC_EXCEPTION:{type(exc).__name__}")

    if led_obj is not None:
        if led_obj.get("schema") != "halo_replay_ledger_v4":
            errs.append(f"ON_DISK_LEDGER_UNEXPECTED_SCHEMA:{led_obj.get('schema')}")
        if led_obj.get("ledger_file_sha256") != expected_led_sha:
            errs.append("ON_DISK_LEDGER_SEMANTIC_SHA256_MISMATCH")
        if not isinstance(led_obj.get("sequence_number"), int) or led_obj["sequence_number"] < 1:
            errs.append("ON_DISK_LEDGER_EMPTY_OR_INVALID_SEQUENCE")
        if led_obj.get("pending_commits"):
            errs.append("ON_DISK_LEDGER_HAS_UNCERTAIN_PENDING_COMMITS")
        summary["ledger_id"] = led_obj.get("ledger_id")
        summary["ledger_sequence_number"] = led_obj.get("sequence_number")
        summary["ledger_chain_tip_sha256"] = led_obj.get("chain_tip_sha256")

    # 3) Checkpoint JSONL full semantic validation & cross-binding to ledger
    cp_latest: Dict[str, Any] | None = None
    try:
        recs, cp_latest, cp_sha_live = htc._load_and_verify_external_checkpoint_full(
            raw_cp, isolated_test_mode=True, require_durability_proof=False
        )
        if len(recs) < 1:
            errs.append("ON_DISK_CHECKPOINT_EMPTY_RECORDS")
        if cp_sha_live != expected_cp_sha:
            errs.append("ON_DISK_CHECKPOINT_SEMANTIC_SHA256_MISMATCH")
    except htc.ReplayLedgerError as exc:
        errs.append(f"ON_DISK_CHECKPOINT_SEMANTIC_INVALID:{exc.failure_code}")
    except Exception as exc:
        errs.append(f"ON_DISK_CHECKPOINT_SEMANTIC_EXCEPTION:{type(exc).__name__}")

    if cp_latest is not None:
        if cp_latest.get("schema") != "halo_replay_checkpoint_v1":
            errs.append(f"ON_DISK_CHECKPOINT_UNEXPECTED_SCHEMA:{cp_latest.get('schema')}")
        if cp_latest.get("ledger_file_sha256") != expected_led_sha:
            errs.append("ON_DISK_CHECKPOINT_LEDGER_SHA256_BINDING_MISMATCH")
        if led_obj is not None:
            if cp_latest.get("ledger_id") != led_obj.get("ledger_id"):
                errs.append("ON_DISK_CHECKPOINT_LEDGER_ID_BINDING_MISMATCH")
            if cp_latest.get("ledger_chain_tip_sha256") != led_obj.get("chain_tip_sha256"):
                errs.append("ON_DISK_CHECKPOINT_CHAIN_TIP_BINDING_MISMATCH")
            if cp_latest.get("ledger_sequence_number") != led_obj.get("sequence_number"):
                errs.append("ON_DISK_CHECKPOINT_SEQUENCE_BINDING_MISMATCH")
        summary["checkpoint_seq"] = cp_latest.get("checkpoint_seq")
        summary["checkpoint_entry_sha256"] = cp_latest.get("checkpoint_entry_sha256")

    # 4) Barrier JSON full semantic validation & binding to checkpoint bytes/hash/commit_id
    try:
        bdoc = json.loads(raw_bar.read_text(encoding="utf-8"))
        if type(bdoc) is not dict:
            errs.append("ON_DISK_BARRIER_NOT_JSON_OBJECT")
        else:
            if bdoc.get("schema") != "halo_durability_proof_v1":
                errs.append(f"ON_DISK_BARRIER_INVALID_SCHEMA:{bdoc.get('schema')}")
            if bdoc.get("target_basename") != raw_cp.name:
                errs.append("ON_DISK_BARRIER_TARGET_BASENAME_MISMATCH")
            if bdoc.get("phase") != "PROOF_COMMIT_DIR_FSYNC_PENDING":
                errs.append(f"ON_DISK_BARRIER_INVALID_PHASE:{bdoc.get('phase')}")
            if bdoc.get("commit_id") != expected_commit_id:
                errs.append("ON_DISK_BARRIER_COMMIT_ID_MISMATCH")
            if bdoc.get("target_file_sha256") != expected_cp_sha:
                errs.append("ON_DISK_BARRIER_TARGET_FILE_SHA256_MISMATCH")
            if bdoc.get("target_bytes") != raw_cp.stat().st_size:
                errs.append("ON_DISK_BARRIER_TARGET_BYTES_MISMATCH")
    except Exception as exc:
        errs.append(f"ON_DISK_BARRIER_JSON_UNPARSEABLE:{type(exc).__name__}")

    # 5) Live fail-closed check via halo_trust_core.load_and_verify_external_checkpoint()
    if not errs:
        fc_live, rc_live, det_live = expect_rl_err(
            htc, lambda: htc.load_and_verify_external_checkpoint(raw_cp, isolated_test_mode=True)
        )
        proof_live = det_live.get("proof") if isinstance(det_live.get("proof"), dict) else {}
        if fc_live != "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" or rc_live != 3:
            errs.append(f"ON_DISK_LIVE_BARRIER_ENFORCEMENT_FAILED:fc={fc_live},rc={rc_live}")
        elif proof_live.get("commit_id") != expected_commit_id:
            errs.append("ON_DISK_LIVE_BARRIER_COMMIT_ID_MISMATCH")
        summary["live_enforcement_failure_code"] = fc_live
        summary["live_enforcement_exit_code"] = rc_live

    summary["semantic_verified"] = len(errs) == 0
    return len(errs) == 0, errs, summary


def _validate_signed_fault_injection_context(
    expected_fault_injection: Any,
    trusted_verifier: Any,
    *,
    verify_on_disk: bool = True,
) -> Tuple[bool, bool, List[str], Dict[str, Any]]:
    """
    Returns (ok, is_blocked, errs, parsed).
    - If trusted_verifier is missing/unusable -> is_blocked=True (BLOCKED, zero self-attestation!).
    - Verifies Ed25519 signature over canonical payload + exact allowlisted injection_source +
      authority_id + store_genesis_id + canonical_store_path_sha256 + run_nonce +
      all path/hash bindings + full halo_trust_core on-disk semantics (mandatory in FRESH mode).
    """
    ok_tv, tv_errs, pub_key, tv_meta = _validate_trusted_verifier(trusted_verifier)
    if not ok_tv or pub_key is None or not tv_meta:
        return False, True, tv_errs, {}

    tr_id = tv_meta["trust_root_id"]
    auth_id = tv_meta["authority_id"]
    gen_id = tv_meta["store_genesis_id"]
    cpath_sha = tv_meta["canonical_store_path_sha256"]

    errs: List[str] = []
    if expected_fault_injection is None:
        return False, False, ["MISSING_INDEPENDENT_FAULT_INJECTION_CONTEXT"], {}
    if type(expected_fault_injection) is not dict:
        return False, False, [f"INVALID_EXPECTED_FAULT_INJECTION_TYPE:{type(expected_fault_injection).__name__}"], {}

    if expected_fault_injection.get("schema") != SIGNED_INJECTION_SCHEMA:
        errs.append(f"EXPECTED_FAULT_INJECTION_INVALID_SCHEMA:{expected_fault_injection.get('schema')!r}")

    # EXACT allowlist (NEVER a blacklist — kills CE-T1!)
    inj_src = expected_fault_injection.get("injection_source")
    if inj_src != TRUSTED_INJECTION_SOURCE_ALLOWLIST:
        errs.append(f"EXPECTED_FAULT_INJECTION_UNTRUSTED_SOURCE:{inj_src!r}")

    if expected_fault_injection.get("authority_id") != auth_id:
        errs.append("EXPECTED_FAULT_INJECTION_AUTHORITY_ID_MISMATCH")
    if expected_fault_injection.get("issued_by_trust_root_id") != tr_id:
        errs.append("EXPECTED_FAULT_INJECTION_TRUST_ROOT_ID_MISMATCH")
    if expected_fault_injection.get("store_genesis_id") != gen_id:
        errs.append("EXPECTED_FAULT_INJECTION_STORE_GENESIS_ID_MISMATCH")
    if expected_fault_injection.get("canonical_store_path_sha256") != cpath_sha:
        errs.append("EXPECTED_FAULT_INJECTION_STORE_PATH_HASH_MISMATCH")

    # Verify Ed25519 signature over canonical payload BEFORE trusting ANY field!
    sig_hex = expected_fault_injection.get("signature_ed25519_hex")
    ctx_sha_claimed = expected_fault_injection.get("context_sha256")
    signed_payload = {
        k: v
        for k, v in expected_fault_injection.items()
        if k not in ("signature_ed25519_hex", "context_sha256")
    }
    try:
        canon = canonical_json_bytes(signed_payload)
        computed_ctx_sha = sha256_bytes(canon)
    except Exception:
        return False, False, ["EXPECTED_FAULT_INJECTION_NON_SERIALIZABLE"], {}

    if ctx_sha_claimed != computed_ctx_sha:
        errs.append("EXPECTED_FAULT_INJECTION_CONTEXT_SHA256_MISMATCH")

    if not _is_valid_hex(sig_hex, 128) or len(str(sig_hex)) != 128:
        errs.append("INJECTION_CONTEXT_SIGNATURE_MISSING_OR_MALFORMED")
    else:
        try:
            pub_key.verify(bytes.fromhex(sig_hex), canon)
        except (InvalidSignature, ValueError):
            errs.append("INJECTION_CONTEXT_SIGNATURE_INVALID_OR_UNTRUSTED")

    run_tx_id = expected_fault_injection.get("run_tx_id")
    run_nonce = expected_fault_injection.get("run_nonce")
    if not _is_nonempty_str(run_tx_id) or len(str(run_tx_id).strip()) < 8:
        errs.append("EXPECTED_FAULT_INJECTION_MISSING_OR_SHORT_RUN_TX_ID")
    if not _is_valid_hex(run_nonce, 32):
        errs.append("EXPECTED_FAULT_INJECTION_MISSING_OR_INVALID_RUN_NONCE")

    cp_norm = _normalize_path_str(expected_fault_injection.get("checkpoint_path"))
    led_norm = _normalize_path_str(expected_fault_injection.get("ledger_path"))
    bar_norm = _normalize_path_str(expected_fault_injection.get("barrier_path"))
    cp_sha = expected_fault_injection.get("checkpoint_sha256")
    led_sha = expected_fault_injection.get("ledger_sha256")
    bar_sha = expected_fault_injection.get("barrier_sha256")
    commit_id = expected_fault_injection.get("barrier_commit_id")

    if cp_norm is None:
        errs.append("EXPECTED_FAULT_INJECTION_MISSING_CHECKPOINT_PATH")
    if led_norm is None:
        errs.append("EXPECTED_FAULT_INJECTION_MISSING_LEDGER_PATH")
    if bar_norm is None or not bar_norm.endswith(BARRIER_SUFFIX):
        errs.append("EXPECTED_FAULT_INJECTION_INVALID_BARRIER_PATH")
    elif cp_norm is not None and bar_norm != f"{cp_norm}{BARRIER_SUFFIX}":
        errs.append("EXPECTED_FAULT_INJECTION_CHECKPOINT_BARRIER_MISMATCH")

    if not _is_valid_sha256_hex(cp_sha):
        errs.append("EXPECTED_FAULT_INJECTION_INVALID_CHECKPOINT_SHA256")
    if not _is_valid_sha256_hex(led_sha):
        errs.append("EXPECTED_FAULT_INJECTION_INVALID_LEDGER_SHA256")
    if not _is_valid_sha256_hex(bar_sha):
        errs.append("EXPECTED_FAULT_INJECTION_INVALID_BARRIER_SHA256")
    if not _is_nonempty_str(commit_id) or len(str(commit_id).strip()) < 16:
        errs.append("EXPECTED_FAULT_INJECTION_INVALID_COMMIT_ID")

    tgt_map = expected_fault_injection.get("target_sha256_by_cli")
    if type(tgt_map) is not dict or set(tgt_map.keys()) != set(AUTHORITATIVE_7CLI_SPECS.keys()):
        errs.append("EXPECTED_FAULT_INJECTION_MISSING_OR_INCOMPLETE_TARGET_SHA256_MAP")
    else:
        for k, v in tgt_map.items():
            if not _is_valid_sha256_hex(v):
                errs.append(f"EXPECTED_FAULT_INJECTION_INVALID_TARGET_SHA256:{k}")

    sem_summary: Dict[str, Any] = {"semantic_verified": False}
    if verify_on_disk and not errs:
        sem_ok, sem_errs, sem_summary = _verify_on_disk_ledger_checkpoint_barrier_semantics(
            Path(str(expected_fault_injection["ledger_path"])),
            Path(str(expected_fault_injection["checkpoint_path"])),
            Path(str(expected_fault_injection["barrier_path"])),
            expected_led_sha=str(led_sha),
            expected_cp_sha=str(cp_sha),
            expected_bar_sha=str(bar_sha),
            expected_commit_id=str(commit_id),
        )
        if not sem_ok:
            errs.extend(sem_errs)

    parsed = {
        "authority_id": auth_id,
        "trust_root_id": tr_id,
        "store_genesis_id": gen_id,
        "canonical_store_path_sha256": cpath_sha,
        "injection_source": inj_src,
        "run_tx_id": run_tx_id,
        "run_nonce": run_nonce,
        "context_sha256": computed_ctx_sha,
        "checkpoint_path": cp_norm,
        "ledger_path": led_norm,
        "barrier_path": bar_norm,
        "checkpoint_sha256": cp_sha,
        "ledger_sha256": led_sha,
        "barrier_sha256": bar_sha,
        "barrier_commit_id": commit_id,
        "target_sha256_by_cli": tgt_map if type(tgt_map) is dict else {},
        "on_disk_semantics": sem_summary,
    }
    return len(errs) == 0, False, errs, parsed


def evaluate_7cli_negative_binding(
    frozen_contract: Any,
    observed_by_cli: Any,
    *,
    contract_sha256: Any = None,
    contract_git_blob: Any = None,
    expected_fault_injection: Any = None,
    trusted_authority: TrustedHarnessAuthority | None = None,
    trusted_verifier: Any = None,
    replay_guard_store_path: Path | str | None = None,
    evaluation_mode: str = MODE_FRESH_RUN_ATTESTATION,
    verify_on_disk: bool = True,
) -> Dict[str, Any]:
    """
    Contract v5.1 evaluator closing:
      - R1T-GPT-QA-01 (CE-U1 unique authority-owned replay store & rejection of caller
                       path switching; CE-U2 mandatory pre-initialized signed Genesis +
                       Anchor + rollback/deletion/restart continuity fail-closed)
      - R1T-GPT-QA-02 (CE-U3 mandatory verify_on_disk=True and full halo_trust_core
                       semantic_verified=True BEFORE atomic fresh-run consumption)
      - Plus ALL 12 prior CEs (R1S/R1R/R1Q/R1P/R1O/R1N).
    """
    violations: List[str] = []
    per_cli_verdict: Dict[str, Dict[str, Any]] = {}

    # 0) Mode check
    if evaluation_mode not in (MODE_FRESH_RUN_ATTESTATION, MODE_HISTORICAL_ARCHIVE_READONLY):
        return {
            "status": "FAIL",
            "pass": False,
            "attestation_mode": str(evaluation_mode),
            "fresh_execution_attested": False,
            "replay_guard_consumed": False,
            "on_disk_semantics": {"semantic_verified": False},
            "violations": [f"INVALID_EVALUATION_MODE:{evaluation_mode!r}"],
            "per_cli": {},
        }

    # 1) Authority ownership & mandatory fresh-run preconditions
    effective_verifier: Any = trusted_verifier
    if evaluation_mode == MODE_FRESH_RUN_ATTESTATION:
        if not isinstance(trusted_authority, TrustedHarnessAuthority):
            return {
                "status": "BLOCKED",
                "pass": False,
                "attestation_mode": evaluation_mode,
                "fresh_execution_attested": False,
                "replay_guard_consumed": False,
                "trusted_verifier_verified": False,
                "on_disk_semantics": {"semantic_verified": False},
                "violations": ["MISSING_OR_INVALID_TRUSTED_HARNESS_AUTHORITY_BLOCKED"],
                "per_cli": {},
            }
        auth_verifier = trusted_authority.export_public_verifier()
        if trusted_verifier is not None and trusted_verifier != auth_verifier:
            violations.append("CALLER_TRUSTED_VERIFIER_MISMATCH_VS_AUTHORITY")
        effective_verifier = auth_verifier

        # CE-U3 closure: Fresh-run attestation NEVER permits disabling on-disk semantic verification!
        if verify_on_disk is not True:
            return {
                "status": "FAIL",
                "pass": False,
                "attestation_mode": evaluation_mode,
                "fresh_execution_attested": False,
                "replay_guard_consumed": False,
                "trusted_verifier_verified": True,
                "authority_id": trusted_authority.authority_id,
                "store_genesis_id": trusted_authority.store_genesis_id,
                "verify_on_disk_enabled": False,
                "on_disk_semantics": {"semantic_verified": False},
                "violations": ["FRESH_RUN_MANDATORY_ON_DISK_SEMANTIC_VERIFICATION_CANNOT_BE_DISABLED"],
                "per_cli": {},
            }

        # CE-U1 closure: Caller CANNOT switch or override the authority's unique canonical replay store!
        if replay_guard_store_path is not None:
            try:
                override_sha = _canonical_path_sha256(Path(str(replay_guard_store_path)))
            except Exception:
                override_sha = ""
            if override_sha != trusted_authority.canonical_store_path_sha256:
                return {
                    "status": "FAIL",
                    "pass": False,
                    "attestation_mode": evaluation_mode,
                    "fresh_execution_attested": False,
                    "replay_guard_consumed": False,
                    "trusted_verifier_verified": True,
                    "authority_id": trusted_authority.authority_id,
                    "store_genesis_id": trusted_authority.store_genesis_id,
                    "verify_on_disk_enabled": True,
                    "on_disk_semantics": {"semantic_verified": False},
                    "violations": ["CALLER_REPLAY_STORE_OVERRIDE_FORBIDDEN"],
                    "per_cli": {},
                }
    else:
        if effective_verifier is None and isinstance(trusted_authority, TrustedHarnessAuthority):
            effective_verifier = trusted_authority.export_public_verifier()

    # 1b) Independent Trusted Verifier + Signed Fault-Injection Context + Mandatory Semantics (CE-T1, CE-T3, CE-U3)
    effective_verify_on_disk = True if evaluation_mode == MODE_FRESH_RUN_ATTESTATION else (verify_on_disk is True)
    ind_ok, tv_blocked, ind_errs, ind = _validate_signed_fault_injection_context(
        expected_fault_injection, effective_verifier, verify_on_disk=effective_verify_on_disk
    )
    if tv_blocked:
        return {
            "status": "BLOCKED",
            "pass": False,
            "attestation_mode": evaluation_mode,
            "fresh_execution_attested": False,
            "replay_guard_consumed": False,
            "trusted_verifier_verified": False,
            "on_disk_semantics": {"semantic_verified": False},
            "violations": ind_errs,
            "per_cli": {},
        }
    if not ind_ok:
        violations.extend(ind_errs)

    # 2) External authoritative contract digest binding
    if type(contract_sha256) is not str or contract_sha256 != AUTHORITATIVE_FROZEN_7CLI_SHA256:
        violations.append(
            f"CONTRACT_SHA256_MISMATCH_OR_MISSING:expected={AUTHORITATIVE_FROZEN_7CLI_SHA256},actual={contract_sha256!r}"
        )
    if type(contract_git_blob) is not str or contract_git_blob != AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB:
        violations.append(
            f"CONTRACT_GIT_BLOB_MISMATCH_OR_MISSING:expected={AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB},actual={contract_git_blob!r}"
        )

    # 3) Contract CLI uniqueness & exact authoritative set
    raw_clis = frozen_contract.get("clis") if type(frozen_contract) is dict else None
    if type(raw_clis) is not list:
        violations.append("CONTRACT_CLIS_NOT_A_LIST")
        raw_clis = []

    seen_contract_ids: List[str] = []
    contract_by_id: Dict[str, Dict[str, Any]] = {}
    for spec in raw_clis:
        if type(spec) is not dict or not _is_nonempty_str(spec.get("cli_id")):
            violations.append("CONTRACT_CLI_ENTRY_MALFORMED")
            continue
        cid = spec["cli_id"]
        if cid in contract_by_id:
            violations.append(f"DUPLICATE_CLI_ID_IN_CONTRACT:{cid}")
        else:
            contract_by_id[cid] = spec
        seen_contract_ids.append(cid)
        if cid not in AUTHORITATIVE_7CLI_SPECS:
            violations.append(f"UNKNOWN_CLI_ID_IN_CONTRACT:{cid}")
        else:
            auth = AUTHORITATIVE_7CLI_SPECS[cid]
            for fld in ("script", "subcommand", "authorized_operation", "expected_negative_exit_code", "expected_negative_failure_code", "expected_fault_path"):
                if spec.get(fld) != auth[fld]:
                    violations.append(f"CONTRACT_SPEC_TAMPERED:{cid}:{fld}")

    for auth_cid in AUTHORITATIVE_7CLI_SPECS:
        if auth_cid not in contract_by_id:
            violations.append(f"MISSING_AUTHORITATIVE_CLI_IN_CONTRACT:{auth_cid}")

    # 4) Observations completeness & unknown/extra rejection
    if type(observed_by_cli) is not dict:
        violations.append(f"OBSERVED_BY_CLI_NOT_A_DICT:{type(observed_by_cli).__name__}")
        observed_by_cli = {}

    for obs_cid in sorted(observed_by_cli.keys(), key=lambda x: str(x)):
        if type(obs_cid) is not str or obs_cid not in AUTHORITATIVE_7CLI_SPECS:
            violations.append(f"UNKNOWN_OR_EXTRA_CLI_IN_OBSERVATIONS:{obs_cid!r}")

    cross_cli_bindings: set[Tuple[str, str, str, str, str, str]] = set()

    # 5) Strict per-CLI checks
    for cid, auth in AUTHORITATIVE_7CLI_SPECS.items():
        exp_rc = int(auth["expected_negative_exit_code"])
        exp_fc = str(auth["expected_negative_failure_code"])
        exp_fp = str(auth["expected_fault_path"])
        exp_sub = str(auth["subcommand"])
        obs = observed_by_cli.get(cid)
        if type(obs) is not dict:
            violations.append(f"{cid}:MISSING_OR_INVALID_OBSERVATION")
            per_cli_verdict[cid] = {
                "pass": False,
                "expected_fault_path": exp_fp,
                "observed_fault_path": None,
                "fault_path_verified": False,
                "exact_call_chain_verified": False,
                "independent_injection_bound": False,
                "reasons": ["MISSING_OR_INVALID_OBSERVATION"],
            }
            continue

        cli_errs: List[str] = []
        actual_rc = obs.get("actual_exit_code")
        if type(actual_rc) is not int or actual_rc != exp_rc:
            cli_errs.append(f"EXIT_CODE_MISMATCH:expected={exp_rc},actual={actual_rc!r}")
        if obs.get("json_parsed") is not True:
            cli_errs.append("JSON_NOT_PARSED")
        actual_fc = obs.get("actual_failure_code")
        if type(actual_fc) is not str or actual_fc != exp_fc:
            cli_errs.append(f"FAILURE_CODE_MISMATCH:expected={exp_fc},actual={actual_fc!r}")
        if obs.get("zero_output_files") is not True:
            cli_errs.append("NON_ZERO_OUTPUT_CREATED")
        if obs.get("target_sha256_unchanged") is not True:
            cli_errs.append("TARGET_HASH_MUTATED")
        if obs.get("ledger_sha256_unchanged") is not True:
            cli_errs.append("LEDGER_HASH_MUTATED")
        if obs.get("checkpoint_sha256_unchanged") is not True:
            cli_errs.append("CHECKPOINT_HASH_MUTATED")

        if ind_ok:
            if obs.get("target_sha256_after") != ind["target_sha256_by_cli"].get(cid):
                cli_errs.append("TARGET_SHA256_MISMATCH_VS_INDEPENDENT_CONTEXT")
            if obs.get("ledger_sha256_after") != ind["ledger_sha256"]:
                cli_errs.append("LEDGER_SHA256_MISMATCH_VS_INDEPENDENT_CONTEXT")
            if obs.get("checkpoint_sha256_after") != ind["checkpoint_sha256"]:
                cli_errs.append("CHECKPOINT_SHA256_MISMATCH_VS_INDEPENDENT_CONTEXT")

        obs_fp = obs.get("observed_fault_path")
        if not _is_nonempty_str(obs_fp):
            cli_errs.append("MISSING_OBSERVED_FAULT_PATH")
        elif obs_fp != exp_fp:
            cli_errs.append(f"FAULT_PATH_MISMATCH:expected={exp_fp},observed={obs_fp}")

        trace = obs.get("fault_path_trace")
        exact_chain_ok = False
        checkpoint_bound_ok = False
        subcommand_bound_ok = False
        ind_bound_ok = False

        if type(trace) is not dict:
            cli_errs.append(f"MISSING_OR_INVALID_FAULT_PATH_TRACE:{type(trace).__name__}")
        else:
            inv_script = trace.get("invoked_script_relpath")
            if type(inv_script) is not str or inv_script != auth["script"]:
                cli_errs.append(f"TRACE_SCRIPT_MISMATCH:expected={auth['script']},actual={inv_script!r}")

            inv_sub = trace.get("invoked_subcommand")
            if not _is_nonempty_str(inv_sub):
                cli_errs.append("TRACE_MISSING_OR_INVALID_SUBCOMMAND")
            elif inv_sub != exp_sub:
                cli_errs.append(f"TRACE_SUBCOMMAND_MISMATCH:expected={exp_sub},actual={inv_sub!r}")
            else:
                subcommand_bound_ok = True

            if trace.get("barrier_exists_before_and_after") is not True:
                cli_errs.append("TRACE_BARRIER_PRESENCE_UNVERIFIED")

            inj_barrier_norm = _normalize_path_str(trace.get("injected_barrier_path"))
            inj_barrier_sha = trace.get("injected_barrier_sha256")
            if inj_barrier_norm is None or not inj_barrier_norm.endswith(BARRIER_SUFFIX):
                cli_errs.append(f"TRACE_MISSING_OR_INVALID_BARRIER_PATH:actual={trace.get('injected_barrier_path')!r}")
            if not _is_valid_sha256_hex(inj_barrier_sha):
                cli_errs.append("TRACE_INVALID_BARRIER_SHA256")

            inj_cid = trace.get("injected_barrier_commit_id")
            obs_cid_ev = trace.get("observed_exception_commit_id")
            if not _is_nonempty_str(inj_cid) or len(str(inj_cid)) < 16 or type(obs_cid_ev) is not str or obs_cid_ev != inj_cid:
                cli_errs.append(f"TRACE_BARRIER_COMMIT_ID_MISMATCH:injected={inj_cid!r},observed={obs_cid_ev!r}")

            if trace.get("observed_durability_state") != "PROOF_COMMIT_DIR_FSYNC_PENDING":
                cli_errs.append(f"TRACE_DURABILITY_STATE_MISMATCH:actual={trace.get('observed_durability_state')!r}")

            obs_cp_norm = _normalize_path_str(trace.get("observed_exception_checkpoint_path"))
            cp_errs_before = len(cli_errs)
            if obs_cp_norm is None:
                cli_errs.append("TRACE_MISSING_OR_INVALID_OBSERVED_CHECKPOINT_PATH")
            elif inj_barrier_norm is not None and inj_barrier_norm.endswith(BARRIER_SUFFIX):
                expected_cp_from_barrier = inj_barrier_norm[:-len(BARRIER_SUFFIX)]
                if obs_cp_norm != expected_cp_from_barrier:
                    cli_errs.append(
                        f"TRACE_CHECKPOINT_PATH_MISMATCH_VS_BARRIER:barrier_cp={expected_cp_from_barrier},observed_cp={obs_cp_norm}"
                    )

            if "injected_checkpoint_path" in trace:
                inj_cp_norm = _normalize_path_str(trace.get("injected_checkpoint_path"))
                if inj_cp_norm is None:
                    cli_errs.append("TRACE_INVALID_INJECTED_CHECKPOINT_PATH")
                elif obs_cp_norm is not None and inj_cp_norm != obs_cp_norm:
                    cli_errs.append(f"TRACE_INJECTED_VS_OBSERVED_CHECKPOINT_MISMATCH:injected={inj_cp_norm},observed={obs_cp_norm}")

            if trace.get("stdout_checkpoint_path") is not None:
                std_cp_norm = _normalize_path_str(trace.get("stdout_checkpoint_path"))
                if std_cp_norm is None or (obs_cp_norm is not None and std_cp_norm != obs_cp_norm):
                    cli_errs.append(f"TRACE_STDOUT_CHECKPOINT_MISMATCH:stdout={trace.get('stdout_checkpoint_path')!r},observed={obs_cp_norm}")

            # Binding to cryptographically signed independent fault-injection context + run_nonce!
            ind_errs_before = len(cli_errs)
            if not ind_ok:
                cli_errs.append("INDEPENDENT_FAULT_INJECTION_CONTEXT_UNVERIFIED")
            else:
                if trace.get("run_tx_id") != ind["run_tx_id"]:
                    cli_errs.append(f"TRACE_RUN_TX_ID_MISMATCH_OR_REPLAY:expected={ind['run_tx_id']},actual={trace.get('run_tx_id')!r}")
                if trace.get("run_nonce") != ind["run_nonce"]:
                    cli_errs.append("TRACE_RUN_NONCE_MISMATCH")
                if obs_cp_norm != ind["checkpoint_path"]:
                    cli_errs.append(f"TRACE_CHECKPOINT_MISMATCH_VS_INDEPENDENT_INJECTION:expected={ind['checkpoint_path']},observed={obs_cp_norm}")
                if inj_barrier_norm != ind["barrier_path"]:
                    cli_errs.append(f"TRACE_BARRIER_PATH_MISMATCH_VS_INDEPENDENT_INJECTION:expected={ind['barrier_path']},actual={inj_barrier_norm}")
                if inj_barrier_sha != ind["barrier_sha256"]:
                    cli_errs.append("TRACE_BARRIER_SHA256_MISMATCH_VS_INDEPENDENT_INJECTION")
                if inj_cid != ind["barrier_commit_id"] or obs_cid_ev != ind["barrier_commit_id"]:
                    cli_errs.append("TRACE_COMMIT_ID_MISMATCH_VS_INDEPENDENT_INJECTION")
                if trace.get("stdout_audit_checkpoint_sha256") is not None and trace.get("stdout_audit_checkpoint_sha256") != ind["checkpoint_sha256"]:
                    cli_errs.append("TRACE_STDOUT_AUDIT_CHECKPOINT_SHA256_MISMATCH")

            ind_bound_ok = ind_ok and (len(cli_errs) == ind_errs_before)
            checkpoint_bound_ok = (len(cli_errs) == cp_errs_before and obs_cp_norm is not None and inj_barrier_norm is not None)
            if checkpoint_bound_ok and ind_bound_ok and _is_valid_sha256_hex(inj_barrier_sha) and _is_nonempty_str(inj_cid):
                cross_cli_bindings.add((
                    str(trace.get("run_tx_id")),
                    str(trace.get("run_nonce")),
                    obs_cp_norm,
                    inj_barrier_norm,
                    str(inj_barrier_sha),
                    str(inj_cid),
                ))

            frames = trace.get("captured_call_frames")
            ok_chain, chain_errs, _ = validate_exact_legal_call_chain(frames, auth["exact_legal_call_chain"])
            if not ok_chain:
                cli_errs.extend(chain_errs)
            else:
                exact_chain_ok = True
                re_derived = synthesize_observed_fault_path(inv_script, inv_sub, frames)
                if re_derived != obs_fp:
                    cli_errs.append(f"TRACE_DERIVED_PATH_INCONSISTENT:derived={re_derived},claimed={obs_fp}")

        fault_path_ok = (
            exact_chain_ok
            and checkpoint_bound_ok
            and subcommand_bound_ok
            and ind_bound_ok
            and not any(
                e.startswith(("MISSING_OBSERVED_FAULT_PATH", "FAULT_PATH_MISMATCH", "MISSING_OR_INVALID_FAULT_PATH_TRACE", "TRACE_", "INDEPENDENT_"))
                for e in cli_errs
            )
        )
        if cli_errs:
            violations.extend([f"{cid}:{e}" for e in cli_errs])
        per_cli_verdict[cid] = {
            "pass": len(cli_errs) == 0,
            "expected_exit_code": exp_rc,
            "actual_exit_code": actual_rc,
            "expected_failure_code": exp_fc,
            "actual_failure_code": actual_fc,
            "expected_fault_path": exp_fp,
            "observed_fault_path": obs_fp if _is_nonempty_str(obs_fp) else None,
            "fault_path_verified": fault_path_ok,
            "subcommand_verified": subcommand_bound_ok,
            "checkpoint_path_verified": checkpoint_bound_ok,
            "exact_call_chain_verified": exact_chain_ok,
            "independent_injection_bound": ind_bound_ok,
            "trace_summary": {
                "run_tx_id": trace.get("run_tx_id") if type(trace) is dict else None,
                "run_nonce": trace.get("run_nonce") if type(trace) is dict else None,
                "invoked_script_relpath": trace.get("invoked_script_relpath") if type(trace) is dict else None,
                "invoked_subcommand": trace.get("invoked_subcommand") if type(trace) is dict else None,
                "observed_exception_checkpoint_path": trace.get("observed_exception_checkpoint_path") if type(trace) is dict else None,
                "injected_barrier_path": trace.get("injected_barrier_path") if type(trace) is dict else None,
                "injected_barrier_commit_id": trace.get("injected_barrier_commit_id") if type(trace) is dict else None,
                "observed_exception_commit_id": trace.get("observed_exception_commit_id") if type(trace) is dict else None,
                "observed_durability_state": trace.get("observed_durability_state") if type(trace) is dict else None,
                "exact_call_chain_confirmed": exact_chain_ok,
            },
            "reasons": cli_errs,
        }

    if len(cross_cli_bindings) > 1:
        violations.append(f"CROSS_CLI_INCONSISTENT_FAULT_INJECTION_BINDING:distinct_count={len(cross_cli_bindings)}")

    core_ok = (
        len(violations) == 0
        and ind_ok
        and len(seen_contract_ids) == 7
        and len(contract_by_id) == 7
        and len(observed_by_cli) == 7
        and set(contract_by_id.keys()) == set(AUTHORITATIVE_7CLI_SPECS.keys())
        and set(observed_by_cli.keys()) == set(AUTHORITATIVE_7CLI_SPECS.keys())
        and len(cross_cli_bindings) == 1
    )

    # 6) Mode-specific finalization: FRESH_RUN_ATTESTATION (atomic anti-replay) vs HISTORICAL_ARCHIVE_READONLY
    replay_consumed = False
    if evaluation_mode == MODE_HISTORICAL_ARCHIVE_READONLY:
        # Lawful offline re-reading of archived signed evidence: NEVER claims fresh execution!
        return {
            "status": "ARCHIVE_READONLY_VERIFIED" if core_ok else "FAIL",
            "pass": False,  # NEVER passes fresh-run attestation!
            "archive_integrity_valid": core_ok,
            "attestation_mode": MODE_HISTORICAL_ARCHIVE_READONLY,
            "fresh_execution_attested": False,
            "replay_guard_consumed": False,
            "trusted_verifier_verified": True,
            "independent_fault_injection_verified": ind_ok,
            "on_disk_semantics": ind.get("on_disk_semantics", {"semantic_verified": False}),
            "cli_count": len(seen_contract_ids),
            "unique_contract_cli_count": len(contract_by_id),
            "unique_observed_cli_count": len(observed_by_cli),
            "authoritative_contract_sha256_verified": type(contract_sha256) is str and contract_sha256 == AUTHORITATIVE_FROZEN_7CLI_SHA256,
            "authoritative_contract_git_blob_verified": type(contract_git_blob) is str and contract_git_blob == AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB,
            "verify_on_disk_enabled": verify_on_disk,
            "violations": violations,
            "per_cli": per_cli_verdict,
        }

    # MODE_FRESH_RUN_ATTESTATION: full on-disk semantic verification MUST succeed BEFORE atomic consumption!
    assert isinstance(trusted_authority, TrustedHarnessAuthority)
    sem_dict = ind.get("on_disk_semantics", {"semantic_verified": False})
    semantic_ok = sem_dict.get("semantic_verified") is True
    if core_ok and not semantic_ok:
        violations.append("FRESH_RUN_ON_DISK_SEMANTIC_VERIFICATION_INCOMPLETE")

    authority_replay_seq = trusted_authority.last_known_seq
    if core_ok and semantic_ok:
        c_ok, c_errs, authority_replay_seq = trusted_authority.consume_fresh_run_once(
            run_tx_id=str(ind["run_tx_id"]),
            run_nonce=str(ind["run_nonce"]),
            barrier_commit_id=str(ind["barrier_commit_id"]),
            context_sha256=str(ind["context_sha256"]),
        )
        if not c_ok:
            violations.extend(c_errs)
        else:
            replay_consumed = True

    fresh_ok = core_ok and semantic_ok and replay_consumed and len(violations) == 0
    return {
        "status": "PASS" if fresh_ok else "FAIL",
        "pass": fresh_ok,
        "attestation_mode": MODE_FRESH_RUN_ATTESTATION,
        "fresh_execution_attested": fresh_ok,
        "replay_guard_consumed": replay_consumed,
        "trusted_verifier_verified": True,
        "authority_id": trusted_authority.authority_id,
        "store_genesis_id": trusted_authority.store_genesis_id,
        "authority_replay_seq": authority_replay_seq,
        "threat_model_boundary": TrustedHarnessAuthority.THREAT_MODEL_BOUNDARY,
        "independent_fault_injection_verified": ind_ok,
        "on_disk_semantics": sem_dict,
        "cli_count": len(seen_contract_ids),
        "unique_contract_cli_count": len(contract_by_id),
        "unique_observed_cli_count": len(observed_by_cli),
        "authoritative_contract_sha256_verified": type(contract_sha256) is str and contract_sha256 == AUTHORITATIVE_FROZEN_7CLI_SHA256,
        "authoritative_contract_git_blob_verified": type(contract_git_blob) is str and contract_git_blob == AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB,
        "verify_on_disk_enabled": True,
        "violations": violations,
        "per_cli": per_cli_verdict,
    }


def evaluate_verification_contract(
    profile: Any,
    checks: Any,
    required_checks: List[str] | None = None,
) -> Dict[str, Any]:
    """Pure strict contract evaluator (PASS=0 / FAIL=1 / PARTIAL=2 / BLOCKED=3); total type safety."""
    if type(profile) is not str:
        return {"overall_status": "FAIL", "exit_code": EXIT_CODES["FAIL"], "all_checks_passed": False, "reasons": ["INVALID_PROFILE_TYPE"]}
    if required_checks is None:
        if profile not in REQUIRED_CHECKS_BY_PROFILE:
            return {
                "overall_status": "BLOCKED",
                "exit_code": EXIT_CODES["BLOCKED"],
                "all_checks_passed": False,
                "reasons": [f"UNKNOWN_PROFILE:{profile}"],
            }
        required_checks = REQUIRED_CHECKS_BY_PROFILE[profile]
    if type(checks) is not dict:
        return {"overall_status": "FAIL", "exit_code": EXIT_CODES["FAIL"], "all_checks_passed": False, "reasons": ["INVALID_CHECKS_TYPE"]}

    fail_reasons: List[str] = []
    blocked_reasons: List[str] = []
    not_run_reasons: List[str] = []

    for req in required_checks:
        if req not in checks or type(checks[req]) is not dict:
            fail_reasons.append(f"MISSING_REQUIRED_CHECK:{req}")
            continue
        item = checks[req]
        if "pass" not in item or type(item["pass"]) is not bool:
            fail_reasons.append(f"MISSING_OR_NONBOOL_PASS_FIELD:{req}")
            continue
        if "status" not in item or type(item["status"]) is not str:
            fail_reasons.append(f"MISSING_OR_NONSTR_STATUS_FIELD:{req}")
            continue
        st, ok = item["status"], item["pass"]
        if st == "PASS":
            if ok is not True:
                fail_reasons.append(f"INCONSISTENT_PASS_STATUS_WITH_FALSE:{req}")
            if item.get("attestation_mode") == MODE_HISTORICAL_ARCHIVE_READONLY or item.get("fresh_execution_attested") is False:
                fail_reasons.append(f"ARCHIVE_READONLY_CANNOT_CLAIM_FRESH_PASS:{req}")
        elif st == "FAIL":
            fail_reasons.append(f"CHECK_FAILED:{req}")
        elif st == "BLOCKED":
            blocked_reasons.append(f"CHECK_BLOCKED:{req}")
        elif st == "NOT_RUN":
            not_run_reasons.append(f"CHECK_NOT_RUN:{req}")
        elif st == "ARCHIVE_READONLY_VERIFIED":
            fail_reasons.append(f"ARCHIVE_READONLY_NOT_FRESH_ATTESTATION:{req}")
        else:
            fail_reasons.append(f"UNKNOWN_CHECK_STATUS:{req}:{st}")

    for k, item in checks.items():
        if k not in required_checks and type(item) is dict and item.get("status") == "FAIL":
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
    frozen_7cli_path_override: Path | None = None,
) -> Dict[str, Any]:
    t0 = time.time()
    resolved_profile = ("posix_kicad9" if os.name == "posix" else "windows_ntfs") if profile == "auto" else profile
    required_checks = list(REQUIRED_CHECKS_BY_PROFILE.get(resolved_profile, []))
    checks: Dict[str, Any] = {}
    active_7cli_path = frozen_7cli_path_override if frozen_7cli_path_override is not None else FROZEN_7CLI_PATH

    if not MANIFEST_PATH.is_file() or not active_7cli_path.is_file():
        checks["DIGEST_AND_STATIC_INTEGRITY"] = {
            "status": "BLOCKED",
            "pass": False,
            "reason": "EXPECTED_DIGESTS_AND_DEPS.json or FROZEN_7CLI_CONTRACT.json missing",
        }
        checks["AUTHORITATIVE_7CLI_CONTRACT_INTEGRITY"] = verify_authoritative_7cli_contract(None, None)
        verdict = evaluate_verification_contract(resolved_profile, checks, required_checks)
        return {"kit": "ZYD_HALO_V327_OFFLINE_MINIMAL_VERIFIER", "contract_version": CONTRACT_VERSION, "profile": resolved_profile, "checks": checks, **verdict, "elapsed_s": round(time.time() - t0, 2)}

    expected = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    frozen_7cli_raw = active_7cli_path.read_bytes()
    frozen_7cli = json.loads(frozen_7cli_raw.decode("utf-8"))
    frozen_7cli_sha256 = sha256_bytes(frozen_7cli_raw)
    frozen_7cli_git_blob = git_blob_sha1_bytes(frozen_7cli_raw)

    checks["AUTHORITATIVE_7CLI_CONTRACT_INTEGRITY"] = verify_authoritative_7cli_contract(frozen_7cli_raw, frozen_7cli)

    missing_mods = [rel for rel in expected["governed_runtime_module_sha256"] if not (RUNTIME_ROOT / rel).is_file()]
    if missing_mods:
        checks["DIGEST_AND_STATIC_INTEGRITY"] = {"status": "BLOCKED", "pass": False, "reason": "missing_runtime_modules", "missing_modules": missing_mods}
        verdict = evaluate_verification_contract(resolved_profile, checks, required_checks)
        return {"kit": "ZYD_HALO_V327_OFFLINE_MINIMAL_VERIFIER", "contract_version": CONTRACT_VERSION, "profile": resolved_profile, "checks": checks, **verdict, "elapsed_s": round(time.time() - t0, 2)}

    sys.path.insert(0, str(TOOLS_DIR))
    sys.path.insert(0, str(FIXTURES_DIR))
    import halo_trust_core as htc  # noqa: E402

    # 1) Digest + static scan on the 10 governed 06 runtime modules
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
                if k not in ("DIGEST_AND_STATIC_INTEGRITY", "AUTHORITATIVE_7CLI_CONTRACT_INTEGRITY"):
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

            # 7-CLI Negative Binding (Cryptographic Provenance + Anti-Replay + Full Semantic Verification) + Positive Controls
            if not pcbnew_available:
                for k in ("ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING", "ALL_7_KICAD9_CLIS_POSITIVE_CONTROL", "WRONG_PERMISSION_DISTINCT_ERROR_COUNTEREXAMPLE"):
                    checks[k] = {"status": "NOT_RUN", "pass": False, "reason": "pcbnew_unavailable"}
            else:
                import pcbnew  # noqa: F401
                import halo_patch_engine_v3 as hp3  # noqa: E402
                import test_crypto_fixtures as tcf  # noqa: E402

                with tempfile.TemporaryDirectory(prefix="off_v327_7cli_v50_") as td:
                    tdp = Path(td)
                    hw_iso = tdp / "hw_root"
                    shutil.copytree(FIXTURES_DIR / "minimal_r2_hw", hw_iso)
                    kproj = hw_iso / "kicad_project"
                    target_pcb = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
                    target_sch = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_sch"
                    orig_pcb_sha = sha256_file(target_pcb)
                    orig_sch_sha = sha256_file(target_sch)

                    b_add = pcbnew.LoadBoard(str(target_pcb))
                    z = pcbnew.ZONE(b_add)
                    z.SetNet(b_add.FindNet("GND"))
                    z.SetLayer(b_add.GetLayerID("In4.Cu"))
                    z.SetZoneName("OFFLINE_V50_ADD")
                    o = z.Outline(); o.NewOutline()
                    for px, py in [(0.5, 0.5), (10.0, 0.5), (10.0, 5.0), (0.5, 5.0)]:
                        o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
                    b_add.Add(z)
                    after_p = tdp / "after.kicad_pcb"
                    pcbnew.SaveBoard(str(after_p), b_add)
                    patch_p = tdp / "valid_patch.json"
                    hp3.export_patch_v3(target_pcb, after_p, patch_p, "OFFLINE_V50", explicit_lib_root=hw_iso, snapshot_version="OFFLINE")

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

                    # A) NEGATIVE FAULT-INJECTION WITH AUTHORITY-OWNED UNIQUE REPLAY STORE + MANDATORY SEMANTICS
                    harness_auth = TrustedHarnessAuthority.initialize_isolated(tdp / "qa_authority_state")
                    trusted_verifier = harness_auth.export_public_verifier()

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
                    barrier_path = htc.durability_barrier_path_for(cp_n)
                    barrier_path.write_text(json.dumps(b_doc, indent=2) + "\n", encoding="utf-8")
                    barrier_sha_pre = sha256_file(barrier_path)
                    injected_commit_id = str(b_doc["commit_id"])
                    run_tx_id = f"r1t_v50_{uuid.uuid4().hex[:16]}"

                    signed_fault_injection = harness_auth.issue_signed_injection_context(
                        run_tx_id=run_tx_id,
                        checkpoint_path=str(cp_n),
                        checkpoint_sha256=cp_n_pre,
                        ledger_path=str(led_n),
                        ledger_sha256=led_n_pre,
                        barrier_path=str(barrier_path),
                        barrier_sha256=barrier_sha_pre,
                        barrier_commit_id=injected_commit_id,
                        target_sha256_by_cli={cid: orig_t_sha for cid, _, _, _, _, _, orig_t_sha in cli_defs},
                    )
                    run_nonce = signed_fault_injection["run_nonce"]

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
                        cli_args = mk_args(neg_ap, neg_tbp, neg_out / ofn) + neg_common
                        barrier_pre = barrier_path.is_file()
                        rr = subprocess.run([sys.executable, str(sc)] + cli_args, capture_output=True, text=True, env=env)
                        barrier_post = barrier_path.is_file() and sha256_file(barrier_path) == barrier_sha_pre
                        ok_j, obj_j, j_err = parse_structured_json_stdout(rr.stdout)
                        stdout_det = extract_stdout_barrier_detail(obj_j)
                        probe = run_readonly_barrier_trace_probe(sc, cli_args, env)
                        script_rel = sc.relative_to(RUNTIME_ROOT).as_posix()
                        actual_subcmd = extract_actual_subcommand_from_argv(probe.get("probe_argv"))
                        frames = probe.get("captured_call_frames") or []
                        derived_fp = synthesize_observed_fault_path(script_rel, actual_subcmd, frames)
                        obs_commit_id = stdout_det.get("commit_id") or probe.get("exception_commit_id")
                        obs_dur_state = stdout_det.get("durability_state") or probe.get("exception_durability_state")
                        obs_cp_path = stdout_det.get("checkpoint_path") or probe.get("exception_checkpoint_path")
                        tgt_after = sha256_file(tgt_f)
                        led_after = sha256_file(led_n)
                        cp_after = sha256_file(cp_n)
                        observed_neg[cid] = {
                            "actual_exit_code": rr.returncode,
                            "json_parsed": ok_j,
                            "json_parse_error": j_err,
                            "actual_failure_code": obj_j.get("failure_code") if obj_j else None,
                            "observed_fault_path": derived_fp,
                            "fault_path_trace": {
                                "run_tx_id": run_tx_id,
                                "run_nonce": run_nonce,
                                "invoked_script_relpath": script_rel,
                                "invoked_subcommand": actual_subcmd,
                                "injected_checkpoint_path": str(cp_n),
                                "injected_barrier_path": str(barrier_path),
                                "injected_barrier_sha256": barrier_sha_pre,
                                "injected_barrier_commit_id": injected_commit_id,
                                "barrier_exists_before_and_after": barrier_pre and barrier_post,
                                "observed_exception_checkpoint_path": obs_cp_path,
                                "stdout_checkpoint_path": stdout_det.get("checkpoint_path"),
                                "stdout_audit_checkpoint_sha256": stdout_det.get("audit_checkpoint_sha256"),
                                "observed_exception_commit_id": obs_commit_id,
                                "observed_durability_state": obs_dur_state,
                                "stdout_commit_id_present": stdout_det.get("commit_id") is not None,
                                "probe_parsed": probe.get("probe_parsed"),
                                "captured_call_frames": frames,
                            },
                            "zero_output_files": len(list(neg_out.iterdir())) == 0,
                            "target_sha256_after": tgt_after,
                            "ledger_sha256_after": led_after,
                            "checkpoint_sha256_after": cp_after,
                            "target_sha256_unchanged": tgt_after == orig_t_sha,
                            "ledger_sha256_unchanged": led_after == led_n_pre,
                            "checkpoint_sha256_unchanged": cp_after == cp_n_pre,
                        }
                    neg_eval = evaluate_7cli_negative_binding(
                        frozen_7cli,
                        observed_neg,
                        contract_sha256=frozen_7cli_sha256,
                        contract_git_blob=frozen_7cli_git_blob,
                        expected_fault_injection=signed_fault_injection,
                        trusted_authority=harness_auth,
                        evaluation_mode=MODE_FRESH_RUN_ATTESTATION,
                        verify_on_disk=True,
                    )
                    neg_eval["frozen_contract_sha256"] = frozen_7cli_sha256
                    neg_eval["frozen_contract_git_blob"] = frozen_7cli_git_blob
                    neg_eval["trusted_verifier_public_id"] = trusted_verifier["trust_root_id"]
                    checks["ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING"] = neg_eval

                    # B) WRONG-PERMISSION LIVE COUNTEREXAMPLE
                    wp_out = tdp / "wp_out"; wp_out.mkdir()
                    ld_w, cd_w = tdp / "ld_wp", tdp / "cd_wp"; ld_w.mkdir(); cd_w.mkdir()
                    led_w, cp_w = ld_w / "replay_ledger.json", cd_w / "ledger_checkpoint.jsonl"
                    rl_w = htc.ReplayLedger(led_w, isolated_test_mode=True)
                    rl_w.record_consumed("TEST-CAP-WP00", "nonce_wp_00", "1" * 64, "apply_patch", orig_pcb_sha, "tx_wp_00")
                    htc.append_external_checkpoint_record(led_w, cp_w, isolated_test_mode=True)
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

                    # C) FAULT-FREE LEGITIMATE POSITIVE CONTROLS FOR ALL 7 UNIQUE CLIs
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
                            "status": "PASS" if (all_pos_ok and len(pos_per_cli) == 7) else "FAIL",
                            "pass": all_pos_ok and len(pos_per_cli) == 7,
                            "unique_cli_count": len(pos_per_cli),
                            "all_7_passed_rc0": all_pos_ok and len(pos_per_cli) == 7,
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
        "contract_version": CONTRACT_VERSION,
        "fixes_defects": [
            "R1N-GPT-QA-01", "R1O-GPT-QA-01",
            "R1P-GPT-QA-01", "R1P-GPT-QA-02",
            "R1Q-GPT-QA-01", "R1Q-GPT-QA-02", "R1Q-GPT-QA-03",
            "R1R-GPT-QA-01", "R1R-GPT-QA-02",
            "R1S-GPT-QA-01", "R1S-GPT-QA-02",
            "R1T-GPT-QA-01", "R1T-GPT-QA-02",
        ],
        "profile": resolved_profile,
        "required_checks": required_checks,
        "exit_code_contract": EXIT_CODES,
        "authoritative_frozen_7cli_source_commit": AUTHORITATIVE_FROZEN_7CLI_SOURCE_COMMIT,
        "authoritative_frozen_7cli_git_blob": AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB,
        "authoritative_frozen_7cli_sha256": AUTHORITATIVE_FROZEN_7CLI_SHA256,
        "frozen_7cli_contract_sha256": frozen_7cli_sha256,
        "frozen_7cli_contract_git_blob": frozen_7cli_git_blob,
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
    ap = argparse.ArgumentParser(description="Strict-contract v5.1 offline verifier for HALO EDA v3.2.7")
    ap.add_argument("--profile", choices=("auto", "posix_kicad9", "windows_ntfs"), default="auto")
    args = ap.parse_args(argv)
    report = run_verification(profile=args.profile)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
