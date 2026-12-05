#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-C) — Verify-Only Cryptographic Trust Core, Replay Protection &
Multi-File Write-Ahead Atomic Transaction Manager (`halo_trust_core.py` v3.2.0).

Closes `V311-TRUST-01` (independent cryptographic trust root) and underpins unified mutation
governance for `V311-CLI-02`:
  1. VERIFY-ONLY Ed25519 CRYPTOGRAPHY:
       - Imports ONLY `Ed25519PublicKey` / `load_pem_public_key` (ZERO private-key or signing
         capabilities exist anywhere in the executor runtime).
       - Verifies detached/enveloped domain-separated Ed25519 signatures over canonical JSON
         for `--target-manifest`, `--auth-manifest`, and `--trusted-baseline`.
       - NEVER falls back to v3.1.1 unsigned plain-JSON string matching.
  2. STRICT PRODUCTION vs ISOLATED TEST MODE SEPARATION:
       - Default `PRODUCTION` mode pins the OS-protected, root-owned, non-executor-writable
         path `/etc/zyd-halo/trust_root/master_trust_root.json`.
       - Cannot be overridden via CLI flags, environment variables, writable repo configs, or
         patch payloads. Rejects `TEST-ISOLATED-*` keys in production.
       - If the production trust root is not deployed by an independent administrator, formal
         execution fails closed with `EXIT_BLOCKED (3)` (`PRODUCTION_TRUST_ROOT_UNDEPLOYED`).
       - `ISOLATED_TEST` mode requires explicit `--isolated-test-mode --isolated-test-trust-root`,
         accepts ONLY keys tagged `ISOLATED_TEST_ONLY_NOT_PRODUCTION` (`TEST-ISOLATED-*`),
         REFUSES to operate on formal repository hardware paths, and stamps every report with
         `production_trust_root_verified = false` & `qa_admission_self_signed = false`.
  3. REPLAY PROTECTION:
       - Enforces unique cryptographic `nonce` + `(approval_id, nonce)` / `auth_sha256` tracking
         in a lock-protected persistent replay ledger.
  4. MULTI-FILE WRITE-AHEAD JOURNALED ATOMIC TRANSACTION (`AtomicMultiFileTransaction`):
       - Supports multi-file joint updates (e.g. `.kicad_pcb` + `.kicad_sch` + sidecars) with
         fsynced staging, backups, persistent `PREPARED`/`COMMITTING` journal, mid-commit
         failure rollback, hard-crash recovery (`recover_incomplete_transactions`), and actual
         on-disk before/after SHA-256 verification on EVERY file.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

try:
    import fcntl
except ImportError:  # pragma: no cover (non-POSIX fallback)
    fcntl = None  # type: ignore[assignment]

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ENGINE_VERSION = "3.2.0"

# Hardcoded, non-overridable OS-protected production trust root (owned by root, mode 0444/0644, non-writable by executor)
PRODUCTION_TRUST_ROOT_DIR = Path("/etc/zyd-halo/trust_root")
PRODUCTION_TRUST_ROOT_PATH = PRODUCTION_TRUST_ROOT_DIR / "master_trust_root.json"
DEFAULT_PRODUCTION_REPLAY_LEDGER = Path("/var/lib/zyd-halo/replay_ledger.json")

# Domain separation tags (prevent cross-artifact signature replay)
DOMAIN_TARGET_MANIFEST = "ZYD-HALO-V320-TARGET-MANIFEST-V1"
DOMAIN_AUTH_GRANT = "ZYD-HALO-V320-AUTH-GRANT-V1"
DOMAIN_TRUSTED_BASELINE = "ZYD-HALO-V320-TRUSTED-BASELINE-V1"

SUPPORTED_TRUST_ROOT_SCHEMAS = {"halo_trust_root_v2"}
SUPPORTED_AUTH_GRANT_SCHEMAS = {"halo_master_authorization_v2"}
SUPPORTED_AUTH_GRANT_VERSIONS = {"2.0.0"}
SUPPORTED_TRUSTED_BASELINE_V2_SCHEMAS = {"halo_master_trusted_baseline_v2"}
SUPPORTED_TRUSTED_BASELINE_V2_VERSIONS = {"2.0.0"}

SUPPORTED_MUTATION_OPERATIONS = {
    "apply_patch",
    "ripup_track",
    "ripup_via",
    "ripup_arc",
    "place_footprint",
    "edit_schematic",
    "route_region",
}

ALLOWED_SIGNER_ROLES = {"00_MASTER", "CENTRAL_SECURITY_ADMIN"}
FORBIDDEN_APPROVAL_TOKENS = ("NONE", "PENDING", "UNAPPROVED", "FORGED", "SELF", "AUTO", "DUMMY", "BYPASS", "SPOOF")
APPROVAL_ID_RE = re.compile(r"^MASTER-[A-Z0-9][A-Z0-9_-]{3,63}$")
NONCE_RE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

# Environment variables that an attacker might try to inject to weaken trust root verification
FORBIDDEN_OVERRIDE_ENV_VARS = (
    "HALO_TRUST_ROOT",
    "HALO_TRUST_ROOT_PATH",
    "HALO_MASTER_PUBKEY",
    "HALO_SKIP_SIGNATURE",
    "HALO_BYPASS_AUTH",
    "HALO_ALLOW_TEST_KEY_IN_PROD",
    "HALO_DISABLE_REPLAY_CHECK",
    "HALO_ALLOW_LEGACY_AUTH",
)

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_NOT_RUN = 2
EXIT_BLOCKED = 3
EXIT_CLI_ERR = 10

REPO_ROOT_GUESS = Path(__file__).resolve().parents[4]
FORMAL_PROTECTED_SUBDIRS = (
    "research",
    "hardware",
    "contracts",
    "mechanical",
    "firmware",
    "sourcing",
    "01_hardware_kicad",
    "engineering/eda/EDA-02/baseline_locked",
)


def is_valid_sha256(val: Any) -> bool:
    return isinstance(val, str) and bool(HEX64_RE.fullmatch(val.strip().lower()))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(p: Path) -> Optional[str]:
    if not p.exists() or not p.is_file():
        return None
    return sha256_bytes(p.read_bytes())


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def parse_iso_utc(ts: Any) -> Optional[datetime]:
    if not isinstance(ts, str) or not ts.strip():
        return None
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            return None
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _fsync_file(p: Path) -> None:
    try:
        with p.open("rb") as f:
            os.fsync(f.fileno())
    except OSError:
        pass


def _fsync_dir(d: Path) -> None:
    if os.name == "nt":
        return
    try:
        fd = os.open(str(d), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def is_formal_protected_path(target_path: Path) -> bool:
    """Returns True if `target_path` resides inside any formal protected repository directory."""
    try:
        res = target_path.resolve()
    except OSError:
        return True
    for sub in FORMAL_PROTECTED_SUBDIRS:
        base = (REPO_ROOT_GUESS / sub).resolve()
        try:
            res.relative_to(base)
            return True
        except ValueError:
            continue
    return False


@dataclass(frozen=True)
class TrustedKeyEntry:
    key_id: str
    signer_role: str
    public_key: Ed25519PublicKey
    public_key_sha256: str
    production_allowed: bool
    not_before_utc: Optional[datetime]
    not_after_utc: Optional[datetime]


@dataclass(frozen=True)
class TrustRootContext:
    execution_mode: str  # "PRODUCTION" or "ISOLATED_TEST_MODE_NOT_PRODUCTION_ADMISSION"
    is_production: bool
    trust_root_path: str
    trust_root_sha256: str
    root_purpose: str
    keys: Dict[str, TrustedKeyEntry]
    revoked_key_ids: Set[str]
    pinned_git_commit: Optional[str] = None


def _load_ed25519_pubkey(entry: Dict[str, Any]) -> Tuple[Ed25519PublicKey, str]:
    if "public_key_pem" in entry and isinstance(entry["public_key_pem"], str):
        pem_bytes = entry["public_key_pem"].encode("utf-8")
        pub = serialization.load_pem_public_key(pem_bytes)
        if not isinstance(pub, Ed25519PublicKey):
            raise ValueError("Only Ed25519 public keys are supported.")
        raw = pub.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        return pub, sha256_bytes(raw)
    if "public_key_b64" in entry and isinstance(entry["public_key_b64"], str):
        raw = base64.b64decode(entry["public_key_b64"].strip(), validate=True)
        if len(raw) != 32:
            raise ValueError(f"Invalid Ed25519 raw public key length: {len(raw)}")
        return Ed25519PublicKey.from_public_bytes(raw), sha256_bytes(raw)
    raise ValueError("Key entry must provide `public_key_pem` or `public_key_b64`.")


def load_pinned_trust_root(
    isolated_test_mode: bool = False,
    isolated_test_trust_root: Optional[Path] = None,
    target_paths_to_guard: Sequence[Path] = (),
) -> Tuple[Optional[TrustRootContext], Optional[str], int, Dict[str, Any]]:
    """
    Loads and strictly validates the cryptographic trust root.

    - In default PRODUCTION mode:
        * Rejects any forbidden override environment variable or test trust root argument.
        * Reads ONLY the OS-protected, root-owned, non-executor-writable `/etc/zyd-halo/trust_root/master_trust_root.json`.
        * Fails closed (`EXIT_BLOCKED=3`, `PRODUCTION_TRUST_ROOT_UNDEPLOYED`) if not deployed.
        * Rejects any key tagged `TEST-ISOLATED-*` or `production_allowed=false`.
    - In explicit ISOLATED_TEST mode:
        * Refuses to run against any formal protected repository path.
        * Requires `root_purpose == "ISOLATED_TEST_ONLY_NOT_PRODUCTION"` and `TEST-ISOLATED-*` keys ONLY.
    """
    # 1. Check forbidden environment override attempts unconditionally
    bad_env = [k for k in FORBIDDEN_OVERRIDE_ENV_VARS if os.environ.get(k)]
    if bad_env:
        return None, "TRUST_ROOT_ENV_OVERRIDE_PROHIBITED", EXIT_FAIL, {
            "forbidden_env_vars_set": bad_env,
            "detail": "Environment variables may never override or weaken HALO v3.2.0 trust verification.",
        }

    if not isolated_test_mode:
        if isolated_test_trust_root is not None:
            return None, "TEST_TRUST_ROOT_FORBIDDEN_IN_PRODUCTION", EXIT_FAIL, {
                "detail": "--isolated-test-trust-root cannot be supplied without explicit --isolated-test-mode."
            }
        root_path = PRODUCTION_TRUST_ROOT_PATH
        if not root_path.exists():
            return None, "PRODUCTION_TRUST_ROOT_UNDEPLOYED", EXIT_BLOCKED, {
                "expected_production_trust_root": str(root_path),
                "production_trust_root_deployed": False,
                "detail": (
                    "Production Ed25519 trust root is not deployed at OS-protected path "
                    f"{root_path}. Formal mode fails closed (BLOCKED). Independent 00_MASTER / "
                    "Central Admin deployment is required; see TRUST_ROOT_DEPLOYMENT_GUIDE.md."
                ),
            }
        # Anti-symlink & OS permission check on POSIX
        if root_path.is_symlink():
            return None, "PRODUCTION_TRUST_ROOT_SYMLINK_FORBIDDEN", EXIT_BLOCKED, {"path": str(root_path)}
        try:
            res_p = root_path.resolve(strict=True)
            res_p.relative_to(PRODUCTION_TRUST_ROOT_DIR.resolve())
        except Exception:
            return None, "PRODUCTION_TRUST_ROOT_PATH_ESCAPE", EXIT_BLOCKED, {"path": str(root_path)}

        if os.name == "posix":
            st = root_path.stat()
            parent_st = root_path.parent.stat()
            # Must be owned by root (uid 0) and non-writable by group/others; executor process must not hold write access unless root
            if st.st_uid != 0 or parent_st.st_uid != 0:
                return None, "PRODUCTION_TRUST_ROOT_NOT_ADMIN_OWNED", EXIT_BLOCKED, {
                    "file_uid": st.st_uid, "dir_uid": parent_st.st_uid, "required_uid": 0
                }
            if (st.st_mode & (stat.S_IWGRP | stat.S_IWOTH)) != 0 or (parent_st.st_mode & (stat.S_IWGRP | stat.S_IWOTH)) != 0:
                return None, "PRODUCTION_TRUST_ROOT_WRITABLE_PERMISSIONS", EXIT_BLOCKED, {
                    "file_mode": oct(st.st_mode), "dir_mode": oct(parent_st.st_mode)
                }
            if os.geteuid() != 0 and (os.access(root_path, os.W_OK) or os.access(root_path.parent, os.W_OK)):
                return None, "PRODUCTION_TRUST_ROOT_WRITABLE_BY_EXECUTOR", EXIT_BLOCKED, {"path": str(root_path)}
    else:
        if isolated_test_trust_root is None:
            return None, "MISSING_ISOLATED_TEST_TRUST_ROOT", EXIT_FAIL, {
                "detail": "--isolated-test-mode requires explicit --isolated-test-trust-root <path>."
            }
        if not isolated_test_trust_root.exists():
            return None, "ISOLATED_TEST_TRUST_ROOT_NOT_FOUND", EXIT_FAIL, {"path": str(isolated_test_trust_root)}
        for tp in target_paths_to_guard:
            if tp is not None and is_formal_protected_path(tp):
                return None, "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET", EXIT_FAIL, {
                    "protected_target": str(tp),
                    "detail": "Isolated test trust roots are strictly prohibited from operating on formal repository targets.",
                }
        root_path = isolated_test_trust_root

    try:
        raw_bytes = root_path.read_bytes()
        root_sha = sha256_bytes(raw_bytes)
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        return None, "INVALID_TRUST_ROOT_JSON", EXIT_BLOCKED if not isolated_test_mode else EXIT_FAIL, {"error": str(exc)}

    if not isinstance(data, dict) or data.get("schema") not in SUPPORTED_TRUST_ROOT_SCHEMAS:
        return None, "UNSUPPORTED_TRUST_ROOT_SCHEMA", EXIT_FAIL, {"actual": data.get("schema") if isinstance(data, dict) else None}

    root_purpose = str(data.get("root_purpose") or "")
    if not isolated_test_mode:
        if root_purpose != "PRODUCTION_MASTER_TRUST_ROOT" or data.get("deployment_status") != "DEPLOYED":
            return None, "PRODUCTION_TRUST_ROOT_INVALID_PURPOSE", EXIT_BLOCKED, {
                "root_purpose": root_purpose, "deployment_status": data.get("deployment_status")
            }
    else:
        if root_purpose != "ISOLATED_TEST_ONLY_NOT_PRODUCTION":
            return None, "ISOLATED_TEST_TRUST_ROOT_INVALID_PURPOSE", EXIT_FAIL, {
                "expected": "ISOLATED_TEST_ONLY_NOT_PRODUCTION", "actual": root_purpose
            }

    raw_keys = data.get("keys")
    if not isinstance(raw_keys, list) or not raw_keys:
        return None, "TRUST_ROOT_NO_KEYS", EXIT_BLOCKED if not isolated_test_mode else EXIT_FAIL, {}

    keys_map: Dict[str, TrustedKeyEntry] = {}
    revoked: Set[str] = {str(k) for k in data.get("revoked_key_ids", []) if isinstance(k, str)}
    for ent in raw_keys:
        if not isinstance(ent, dict):
            return None, "TRUST_ROOT_MALFORMED_KEY", EXIT_FAIL, {}
        kid = str(ent.get("key_id") or "").strip()
        role = str(ent.get("signer_role") or "").strip()
        prod_ok = bool(ent.get("production_allowed", False))
        if not kid or role not in ALLOWED_SIGNER_ROLES:
            return None, "TRUST_ROOT_INVALID_KEY_METADATA", EXIT_FAIL, {"key_id": kid, "signer_role": role}
        if not isolated_test_mode:
            if not prod_ok or kid.upper().startswith("TEST"):
                return None, "TEST_KEY_REJECTED_IN_PRODUCTION", EXIT_BLOCKED, {"key_id": kid}
        else:
            if prod_ok or not kid.startswith("TEST-ISOLATED-"):
                return None, "PRODUCTION_KEY_FORBIDDEN_IN_ISOLATED_TEST", EXIT_FAIL, {"key_id": kid}
        try:
            pub, pub_sha = _load_ed25519_pubkey(ent)
        except Exception as exc:
            return None, "TRUST_ROOT_INVALID_PUBLIC_KEY", EXIT_FAIL, {"key_id": kid, "error": str(exc)}
        nb = parse_iso_utc(ent.get("not_before_utc")) if ent.get("not_before_utc") else None
        na = parse_iso_utc(ent.get("not_after_utc")) if ent.get("not_after_utc") else None
        keys_map[kid] = TrustedKeyEntry(
            key_id=kid,
            signer_role=role,
            public_key=pub,
            public_key_sha256=pub_sha,
            production_allowed=prod_ok,
            not_before_utc=nb,
            not_after_utc=na,
        )

    ctx = TrustRootContext(
        execution_mode="PRODUCTION" if not isolated_test_mode else "ISOLATED_TEST_MODE_NOT_PRODUCTION_ADMISSION",
        is_production=not isolated_test_mode,
        trust_root_path=str(root_path.resolve()),
        trust_root_sha256=root_sha,
        root_purpose=root_purpose,
        keys=keys_map,
        revoked_key_ids=revoked,
        pinned_git_commit=data.get("pinned_git_commit"),
    )
    return ctx, None, EXIT_PASS, {}


def verify_signed_envelope(
    obj: Dict[str, Any],
    expected_domain: str,
    trust_root: TrustRootContext,
    artifact_label: str,
    allowed_roles: Set[str] = ALLOWED_SIGNER_ROLES,
    now_utc: Optional[datetime] = None,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Verifies a domain-separated Ed25519 signature envelope over canonical JSON payload.
    NEVER falls back to unsigned JSON.
    """
    if not isinstance(obj, dict):
        return False, f"{artifact_label}_NOT_A_DICT", {}
    sig = obj.get("signature")
    if not isinstance(sig, dict):
        return False, f"{artifact_label}_UNSIGNED_REJECTED", {
            "detail": f"{artifact_label} missing cryptographic `signature` block (unsigned v3.1.1 artifacts are rejected in v3.2.0)."
        }

    alg = str(sig.get("algorithm") or "")
    dom = str(sig.get("domain") or "")
    kid = str(sig.get("key_id") or "").strip()
    role = str(sig.get("signer_role") or "").strip()
    sig_b64 = sig.get("signature_b64")
    claimed_psha = sig.get("payload_sha256")
    signed_dt = parse_iso_utc(sig.get("signed_utc"))

    if alg != "Ed25519":
        return False, f"{artifact_label}_UNSUPPORTED_SIGNATURE_ALG", {"expected": "Ed25519", "actual": alg}
    if dom != expected_domain:
        return False, f"{artifact_label}_SIGNATURE_DOMAIN_MISMATCH", {"expected": expected_domain, "actual": dom}
    if not kid or kid not in trust_root.keys:
        return False, f"{artifact_label}_UNKNOWN_SIGNING_KEY_ID", {"key_id": kid}
    if kid in trust_root.revoked_key_ids:
        return False, f"{artifact_label}_REVOKED_SIGNING_KEY_ID", {"key_id": kid}

    k_entry = trust_root.keys[kid]
    if k_entry.signer_role not in allowed_roles or role != k_entry.signer_role:
        return False, f"{artifact_label}_SIGNER_ROLE_MISMATCH", {
            "key_role": k_entry.signer_role, "claimed_role": role, "allowed": sorted(allowed_roles)
        }
    if signed_dt is None:
        return False, f"{artifact_label}_MISSING_SIGNED_UTC", {}

    now = now_utc or datetime.now(timezone.utc)
    if k_entry.not_before_utc and now < k_entry.not_before_utc:
        return False, f"{artifact_label}_KEY_NOT_YET_VALID", {"key_id": kid}
    if k_entry.not_after_utc and now >= k_entry.not_after_utc:
        return False, f"{artifact_label}_KEY_EXPIRED", {"key_id": kid}

    # Build canonical payload without signature field
    payload = {k: v for k, v in obj.items() if k != "signature"}
    canon = canonical_json_bytes(payload)
    actual_psha = sha256_bytes(canon)
    if not is_valid_sha256(claimed_psha) or claimed_psha.lower() != actual_psha.lower():
        return False, f"{artifact_label}_PAYLOAD_SHA256_MISMATCH", {
            "claimed": claimed_psha, "actual": actual_psha
        }

    if not isinstance(sig_b64, str) or not sig_b64.strip():
        return False, f"{artifact_label}_SIGNATURE_INVALID", {"detail": "Empty signature_b64"}
    try:
        sig_bytes = base64.b64decode(sig_b64.strip(), validate=True)
        if len(sig_bytes) != 64:
            return False, f"{artifact_label}_SIGNATURE_INVALID", {"detail": f"Invalid Ed25519 signature length {len(sig_bytes)}"}
        msg = f"{expected_domain}\n".encode("utf-8") + canon
        k_entry.public_key.verify(sig_bytes, msg)
    except (InvalidSignature, ValueError) as exc:
        return False, f"{artifact_label}_SIGNATURE_INVALID", {"key_id": kid, "error": str(exc)}

    return True, None, {
        "key_id": kid,
        "signer_role": k_entry.signer_role,
        "public_key_sha256": k_entry.public_key_sha256,
        "payload_sha256": actual_psha,
        "signed_utc": sig.get("signed_utc"),
        "trust_root_sha256": trust_root.trust_root_sha256,
    }


def verify_signed_target_manifest_envelope(
    target_manifest_path: Optional[Path],
    patch_path: Optional[Path],
    trust_root: TrustRootContext,
) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]], Dict[str, Any]]:
    """Reads and cryptographically verifies an external `--target-manifest` against `trust_root`."""
    if target_manifest_path is None:
        return False, "MISSING_TARGET_MANIFEST", None, {"detail": "External signed --target-manifest is mandatory."}
    if not target_manifest_path.exists():
        return False, "TARGET_MANIFEST_NOT_FOUND", None, {"path": str(target_manifest_path)}
    if patch_path is not None and target_manifest_path.resolve() == patch_path.resolve():
        return False, "SELF_REFERENTIAL_TARGET_MANIFEST", None, {}
    try:
        raw = target_manifest_path.read_bytes()
        if not raw.strip():
            return False, "EMPTY_TARGET_MANIFEST", None, {"path": str(target_manifest_path)}
        obj = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        return False, "INVALID_TARGET_MANIFEST_JSON", None, {"error": str(exc)}
    if not isinstance(obj, dict) or len(obj) == 0:
        return False, "MISSING_OR_EMPTY_EXTERNAL_TARGET_MANIFEST", None, {}

    ok_sig, err_sig, sig_meta = verify_signed_envelope(
        obj, DOMAIN_TARGET_MANIFEST, trust_root, "TARGET_MANIFEST"
    )
    if not ok_sig:
        return False, err_sig, None, sig_meta

    sig_meta["target_manifest_sha256"] = sha256_bytes(raw)
    return True, None, obj, sig_meta


def verify_signed_authorization_bundle(
    auth_manifest_path: Optional[Path],
    trusted_baseline_path: Optional[Path],
    target_manifest_path: Optional[Path],
    target_manifest_obj: Dict[str, Any],
    trust_root: TrustRootContext,
    required_operations: Set[str],
    live_target_hashes: Dict[str, Any],
    patch_path: Optional[Path] = None,
    replay_ledger_path: Optional[Path] = None,
    now_utc: Optional[datetime] = None,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Unified v3.2.0 cryptographic authorization verifier used by ALL governed mutation entrypoints
    (`apply`, `place`, `edit-sch`, `route-region`, `halo_v3_sipi_router`).

    Verifies:
      1. Distinct non-self-referential files (`--auth-manifest`, `--trusted-baseline`, `--target-manifest`, `--patch`).
      2. Ed25519 signature of `--trusted-baseline` against pinned `trust_root`.
      3. Ed25519 signature of `--auth-manifest` against pinned `trust_root`.
      4. Strict schema/version, `project_id == "ZYD_HALO"`, `approval_id`, `nonce`, `issued_utc <= now < expires_utc`.
      5. Cryptographic binding of `auth_manifest_sha256` & `target_manifest_sha256` inside `--trusted-baseline`.
      6. Snapshot version & optional git commit binding.
      7. Full target engineering hash bindings (PCB, SCH, PRO, DRU, netlist, fp-lib-table, footprints_tree, target_manifest).
      8. Required operation subset check (`required_operations <= allowed_operations`).
      9. Anti-replay ledger check (`(approval_id, nonce)` and `auth_manifest_sha256` never previously consumed).
    """
    if auth_manifest_path is None:
        return False, "MISSING_EXTERNAL_AUTH_MANIFEST", {"detail": "All formal mutations require Ed25519-signed --auth-manifest."}
    if not auth_manifest_path.exists():
        return False, "EXTERNAL_AUTH_MANIFEST_NOT_FOUND", {"path": str(auth_manifest_path)}
    if trusted_baseline_path is None:
        return False, "MISSING_TRUSTED_BASELINE", {"detail": "All formal mutations require Ed25519-signed --trusted-baseline."}
    if not trusted_baseline_path.exists():
        return False, "TRUSTED_BASELINE_NOT_FOUND", {"path": str(trusted_baseline_path)}

    a_res = auth_manifest_path.resolve()
    b_res = trusted_baseline_path.resolve()
    if a_res == b_res:
        return False, "SELF_REFERENTIAL_TRUSTED_BASELINE", {}
    if patch_path is not None and a_res == patch_path.resolve():
        return False, "SELF_REFERENTIAL_AUTH_MANIFEST", {}
    if patch_path is not None and b_res == patch_path.resolve():
        return False, "SELF_REFERENTIAL_TRUSTED_BASELINE", {}
    if target_manifest_path is not None and a_res == target_manifest_path.resolve():
        return False, "SELF_REFERENTIAL_AUTH_MANIFEST", {}
    if target_manifest_path is not None and b_res == target_manifest_path.resolve():
        return False, "SELF_REFERENTIAL_TRUSTED_BASELINE", {}

    try:
        auth_raw = auth_manifest_path.read_bytes()
        auth_sha = sha256_bytes(auth_raw)
        auth = json.loads(auth_raw.decode("utf-8"))
    except Exception as exc:
        return False, "INVALID_AUTH_MANIFEST_JSON", {"error": str(exc)}

    try:
        base_raw = trusted_baseline_path.read_bytes()
        base_sha = sha256_bytes(base_raw)
        tbase = json.loads(base_raw.decode("utf-8"))
    except Exception as exc:
        return False, "INVALID_TRUSTED_BASELINE_JSON", {"error": str(exc)}

    now = now_utc or datetime.now(timezone.utc)

    # 1. Verify Ed25519 signature on `--trusted-baseline`
    ok_tb_sig, err_tb_sig, tb_sig_meta = verify_signed_envelope(
        tbase, DOMAIN_TRUSTED_BASELINE, trust_root, "TRUSTED_BASELINE", now_utc=now
    )
    if not ok_tb_sig:
        return False, err_tb_sig, tb_sig_meta

    # 2. Verify Ed25519 signature on `--auth-manifest`
    ok_au_sig, err_au_sig, au_sig_meta = verify_signed_envelope(
        auth, DOMAIN_AUTH_GRANT, trust_root, "AUTH_MANIFEST", now_utc=now
    )
    if not ok_au_sig:
        return False, err_au_sig, au_sig_meta

    # 3. Validate trusted baseline schema & owner
    if tbase.get("schema") not in SUPPORTED_TRUSTED_BASELINE_V2_SCHEMAS or tbase.get("schema_version") not in SUPPORTED_TRUSTED_BASELINE_V2_VERSIONS:
        return False, "UNSUPPORTED_TRUSTED_BASELINE_SCHEMA", {"schema": tbase.get("schema"), "schema_version": tbase.get("schema_version")}
    if str(tbase.get("owner_window") or "") not in ALLOWED_SIGNER_ROLES:
        return False, "UNTRUSTED_BASELINE_ISSUER", {"actual": tbase.get("owner_window")}
    tb_entries = tbase.get("approved_authorizations")
    if not isinstance(tb_entries, list) or not tb_entries:
        return False, "TRUSTED_BASELINE_NO_APPROVED_AUTH", {}

    # 4. Validate auth grant schema, project identity, approval_id, nonce, status, and validity window
    if auth.get("schema") not in SUPPORTED_AUTH_GRANT_SCHEMAS or auth.get("schema_version") not in SUPPORTED_AUTH_GRANT_VERSIONS:
        return False, "AUTH_MANIFEST_VERSION_MISMATCH", {"schema": auth.get("schema"), "schema_version": auth.get("schema_version")}
    if str(auth.get("project_id") or "") != "ZYD_HALO":
        return False, "AUTH_PROJECT_IDENTITY_MISMATCH", {"actual": auth.get("project_id")}

    approved_by = str(auth.get("approved_by") or "")
    issuer_win = str(auth.get("issuer_window") or "")
    status = str(auth.get("status") or "")
    approval_id = str(auth.get("approval_id") or "")
    nonce = str(auth.get("nonce") or "").strip()

    if approved_by not in ALLOWED_SIGNER_ROLES or issuer_win not in ALLOWED_SIGNER_ROLES or status != "APPROVED":
        return False, "UNTRUSTED_OR_UNAPPROVED_AUTH_MANIFEST", {"approved_by": approved_by, "issuer_window": issuer_win, "status": status}
    if not APPROVAL_ID_RE.fullmatch(approval_id) or any(tok in approval_id.upper() for tok in FORBIDDEN_APPROVAL_TOKENS):
        return False, "INVALID_AUTH_APPROVAL_ID", {"approval_id": approval_id}
    if not NONCE_RE.fullmatch(nonce):
        return False, "MISSING_OR_INVALID_AUTH_NONCE", {"nonce": nonce}

    iss_dt = parse_iso_utc(auth.get("issued_utc"))
    exp_dt = parse_iso_utc(auth.get("expires_utc"))
    if iss_dt is None or exp_dt is None:
        return False, "MISSING_OR_INVALID_AUTH_EXPIRY", {"issued_utc": auth.get("issued_utc"), "expires_utc": auth.get("expires_utc")}
    if now < iss_dt:
        return False, "AUTH_MANIFEST_NOT_YET_VALID", {"issued_utc": auth.get("issued_utc"), "now_utc": now.isoformat()}
    if exp_dt <= now:
        return False, "AUTH_MANIFEST_EXPIRED", {"expires_utc": auth.get("expires_utc"), "now_utc": now.isoformat()}

    # 5. Verify auth & target manifest cryptographic binding inside signed `--trusted-baseline`
    tm_sha = sha256_file(target_manifest_path) if target_manifest_path else None
    matched_tb = None
    for ent in tb_entries:
        if not isinstance(ent, dict):
            continue
        if (
            is_valid_sha256(ent.get("auth_manifest_sha256"))
            and ent["auth_manifest_sha256"].lower() == auth_sha.lower()
            and str(ent.get("approval_id") or "") == approval_id
            and str(ent.get("nonce") or "") == nonce
            and str(ent.get("approved_by") or "") in ALLOWED_SIGNER_ROLES
            and str(ent.get("status") or "") == "APPROVED"
        ):
            matched_tb = ent
            break
    if matched_tb is None:
        return False, "AUTH_NOT_BOUND_IN_TRUSTED_BASELINE", {
            "auth_manifest_sha256": auth_sha, "approval_id": approval_id, "nonce": nonce, "trusted_baseline_sha256": base_sha
        }

    # Verify snapshot version alignment across Trusted Baseline <-> Auth Grant <-> Target Manifest
    auth_snap = str(auth.get("snapshot_version") or "")
    tb_snap = str(matched_tb.get("snapshot_version") or tbase.get("snapshot_version") or "")
    tm_snap = str(target_manifest_obj.get("snapshot_version") or "")
    if not auth_snap or not tb_snap or not tm_snap or not (auth_snap == tb_snap == tm_snap):
        return False, "AUTH_SNAPSHOT_VERSION_MISMATCH", {
            "auth_snapshot": auth_snap, "trusted_baseline_snapshot": tb_snap, "target_manifest_snapshot": tm_snap
        }

    # Verify trusted baseline target_manifest_sha256 & target_pcb_sha256
    if tm_sha is not None:
        tb_tm_sha = matched_tb.get("target_manifest_sha256")
        if not is_valid_sha256(tb_tm_sha) or tb_tm_sha.lower() != tm_sha.lower():
            return False, "TRUSTED_BASELINE_TARGET_MANIFEST_SHA_MISMATCH", {"expected": tb_tm_sha, "actual": tm_sha}
    if live_target_hashes.get("pcb_sha256"):
        tb_pcb_sha = matched_tb.get("target_pcb_sha256")
        if not is_valid_sha256(tb_pcb_sha) or tb_pcb_sha.lower() != str(live_target_hashes["pcb_sha256"]).lower():
            return False, "TRUSTED_BASELINE_TARGET_PCB_MISMATCH", {"expected": tb_pcb_sha, "actual": live_target_hashes.get("pcb_sha256")}

    # 6. Verify Auth Grant target engineering bindings (PCB, SCH, PRO, DRU, netlist, libs, target_manifest)
    tbind = auth.get("target_binding")
    if not isinstance(tbind, dict):
        return False, "AUTH_MISSING_TARGET_BINDING", {}
    for field_name, live_val in live_target_hashes.items():
        if live_val is None:
            continue
        bv = tbind.get(field_name)
        if not is_valid_sha256(bv) or bv.lower() != str(live_val).lower():
            return False, "AUTH_TARGET_BINDING_MISMATCH", {"field": field_name, "expected": bv, "actual": live_val}
    if tm_sha is not None:
        if not is_valid_sha256(tbind.get("target_manifest_sha256")) or tbind["target_manifest_sha256"].lower() != tm_sha.lower():
            return False, "AUTH_TARGET_MANIFEST_SHA_MISMATCH", {"expected": tbind.get("target_manifest_sha256"), "actual": tm_sha}

    # Optional git commit binding check if declared in auth
    if auth.get("target_git_commit"):
        if str(target_manifest_obj.get("target_git_commit") or "") != str(auth["target_git_commit"]):
            return False, "AUTH_TARGET_GIT_COMMIT_MISMATCH", {
                "auth_commit": auth.get("target_git_commit"), "manifest_commit": target_manifest_obj.get("target_git_commit")
            }

    # 7. Verify allowed_operations covers required_operations
    allowed_ops = auth.get("allowed_operations")
    if not isinstance(allowed_ops, list) or not allowed_ops or not set(allowed_ops).issubset(SUPPORTED_MUTATION_OPERATIONS):
        return False, "AUTH_INVALID_ALLOWED_OPERATIONS", {"allowed_operations": allowed_ops}
    allowed_ops_set = set(allowed_ops)
    missing_ops = sorted(required_operations - allowed_ops_set)
    if missing_ops:
        return False, "AUTH_OPERATION_OUT_OF_SCOPE", {"missing_operations": missing_ops, "allowed_operations": sorted(allowed_ops_set)}

    # 8. Replay protection check
    ledger = ReplayLedger(replay_ledger_path or DEFAULT_PRODUCTION_REPLAY_LEDGER)
    if ledger.is_replayed(approval_id, nonce, auth_sha):
        return False, "AUTH_REPLAY_DETECTED", {
            "approval_id": approval_id, "nonce": nonce, "auth_manifest_sha256": auth_sha, "replay_ledger": str(ledger.path)
        }

    return True, None, {
        "auth_obj": auth,
        "approval_id": approval_id,
        "nonce": nonce,
        "approved_by": approved_by,
        "snapshot_version": auth_snap,
        "expires_utc": auth.get("expires_utc"),
        "auth_manifest_sha256": auth_sha,
        "trusted_baseline_sha256": base_sha,
        "target_manifest_sha256": tm_sha,
        "allowed_operations": sorted(allowed_ops_set),
        "auth_signature_meta": au_sig_meta,
        "trusted_baseline_signature_meta": tb_sig_meta,
        "replay_ledger_path": str(ledger.path),
    }


class ReplayLedger:
    """Lock-protected persistent anti-replay nonce ledger."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _read_entries(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("consumed"), list):
                return data["consumed"]
        except Exception:
            pass
        return []

    def is_replayed(self, approval_id: str, nonce: str, auth_sha256: str) -> bool:
        for ent in self._read_entries():
            if not isinstance(ent, dict):
                continue
            if ent.get("nonce") == nonce and ent.get("approval_id") == approval_id:
                return True
            if ent.get("auth_manifest_sha256") == auth_sha256:
                return True
        return False

    def record_consumed(
        self,
        approval_id: str,
        nonce: str,
        auth_sha256: str,
        operation_type: str,
        target_sha256: str,
        transaction_id: str,
    ) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.path.with_suffix(self.path.suffix + ".lock")
        with lock_path.open("a+b") as lf:
            if fcntl is not None:
                fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            try:
                entries = self._read_entries()
                if any(
                    (e.get("nonce") == nonce and e.get("approval_id") == approval_id)
                    or e.get("auth_manifest_sha256") == auth_sha256
                    for e in entries if isinstance(e, dict)
                ):
                    raise RuntimeError(f"AUTH_REPLAY_DETECTED during atomic consume: {approval_id}/{nonce}")
                entries.append({
                    "approval_id": approval_id,
                    "nonce": nonce,
                    "auth_manifest_sha256": auth_sha256,
                    "operation_type": operation_type,
                    "target_sha256": target_sha256,
                    "transaction_id": transaction_id,
                    "consumed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                })
                payload = json.dumps({"schema": "halo_replay_ledger_v2", "consumed": entries}, indent=2).encode("utf-8")
                tmp = self.path.parent / f".{self.path.name}.tmp_{os.getpid()}_{uuid.uuid4().hex[:8]}"
                tmp.write_bytes(payload)
                _fsync_file(tmp)
                os.replace(tmp, self.path)
                _fsync_dir(self.path.parent)
            finally:
                if fcntl is not None:
                    fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


@dataclass
class _TxFileItem:
    dest: Path
    source_bytes: bytes
    pre_existed: bool
    pre_sha256: Optional[str]
    new_sha256: str
    stage_path: Path
    backup_path: Optional[Path]


class AtomicMultiFileTransaction:
    """
    Write-Ahead Journaled Multi-File Atomic Transaction Manager.
    Ensures ALL participating files either commit cleanly together with post-commit SHA-256 verification
    OR roll back completely to their exact pre-commit bytes (verified by actual on-disk SHA-256).
    Also supports post-crash recovery from persisted `.halo_tx_journal_*.json` files.
    """

    def __init__(self, journal_dir: Path, tx_id: Optional[str] = None) -> None:
        self.tx_id = tx_id or f"tx_{uuid.uuid4().hex[:12]}"
        self.journal_dir = journal_dir.resolve()
        self.journal_dir.mkdir(parents=True, exist_ok=True)
        self.journal_path = self.journal_dir / f".halo_tx_journal_{self.tx_id}.json"
        self._items: List[_TxFileItem] = []

    def add_file_bytes(self, dest: Path, data: bytes) -> None:
        dest_r = dest.resolve()
        dest_r.parent.mkdir(parents=True, exist_ok=True)
        pre_existed = dest_r.exists()
        pre_sha = sha256_file(dest_r) if pre_existed else None
        new_sha = sha256_bytes(data)
        idx = len(self._items)
        stage_p = dest_r.parent / f".{dest_r.name}.halo_stage_{self.tx_id}_{idx}"
        bak_p = (dest_r.parent / f".{dest_r.name}.halo_bak_{self.tx_id}_{idx}") if pre_existed else None
        self._items.append(_TxFileItem(dest_r, data, pre_existed, pre_sha, new_sha, stage_p, bak_p))

    def add_file_from_path(self, dest: Path, src: Path) -> None:
        self.add_file_bytes(dest, src.read_bytes())

    def _write_journal(self, state: str, error: Optional[str] = None) -> None:
        doc = {
            "schema": "halo_multifile_tx_journal_v1",
            "tx_id": self.tx_id,
            "state": state,
            "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "error": error,
            "files": [
                {
                    "dest": str(it.dest),
                    "pre_existed": it.pre_existed,
                    "pre_sha256": it.pre_sha256,
                    "new_sha256": it.new_sha256,
                    "stage_path": str(it.stage_path),
                    "backup_path": str(it.backup_path) if it.backup_path else None,
                }
                for it in self._items
            ],
        }
        tmp = self.journal_path.with_suffix(".json.tmp")
        tmp.write_bytes(json.dumps(doc, indent=2).encode("utf-8"))
        _fsync_file(tmp)
        os.replace(tmp, self.journal_path)
        _fsync_dir(self.journal_dir)

    def commit(self, fail_after_index: Optional[int] = None, keep_journal_on_simulated_crash: bool = False) -> Dict[str, Any]:
        """
        Executes two-phase journaled commit.
        - `fail_after_index`: optional deterministic fault-injection hook for interruption tests
          (raises InterruptedError right after committing file #`fail_after_index`).
        - `keep_journal_on_simulated_crash`: if True with `fail_after_index`, leaves journal in `COMMITTING`
          state WITHOUT rolling back immediately so `recover_incomplete_transactions()` can be tested independently!
        """
        if not self._items:
            return {"tx_id": self.tx_id, "state": "NOOP", "files": {}}

        # Phase 1: Stage & backup with fsync
        for it in self._items:
            it.stage_path.write_bytes(it.source_bytes)
            _fsync_file(it.stage_path)
            if it.pre_existed and it.backup_path is not None:
                shutil.copy2(it.dest, it.backup_path)
                _fsync_file(it.backup_path)
        self._write_journal("PREPARED")

        # Phase 2: Commit with automatic rollback on ANY failure
        self._write_journal("COMMITTING")
        try:
            for idx, it in enumerate(self._items):
                os.replace(it.stage_path, it.dest)
                _fsync_dir(it.dest.parent)
                if fail_after_index is not None and idx == fail_after_index:
                    raise InterruptedError(f"SIMULATED_MID_COMMIT_INTERRUPT_AFTER_FILE_{idx}")
            # Verify actual on-disk SHA-256 of EVERY committed file
            post_hashes: Dict[str, Optional[str]] = {}
            for it in self._items:
                act = sha256_file(it.dest)
                if act != it.new_sha256:
                    raise IOError(f"POST_COMMIT_SHA_MISMATCH on {it.dest}: expected {it.new_sha256}, actual {act}")
                post_hashes[str(it.dest)] = act
        except BaseException as exc:
            if keep_journal_on_simulated_crash:
                raise
            rb_report = self._rollback_items(str(exc))
            return {
                "tx_id": self.tx_id,
                "state": "ROLLED_BACK_VERIFIED" if rb_report["all_restored_exact_sha256"] else "ROLLBACK_INCOMPLETE",
                "committed": False,
                "rolled_back": True,
                "error": f"{type(exc).__name__}: {exc}",
                "rollback_verification": rb_report,
            }

        # Phase 3: Cleanup backups & journal
        for it in self._items:
            if it.backup_path and it.backup_path.exists():
                it.backup_path.unlink(missing_ok=True)
        self._write_journal("COMMITTED_VERIFIED")
        self.journal_path.unlink(missing_ok=True)
        return {
            "tx_id": self.tx_id,
            "state": "COMMITTED_VERIFIED",
            "committed": True,
            "rolled_back": False,
            "files_before_sha256": {str(it.dest): it.pre_sha256 for it in self._items},
            "files_after_sha256": post_hashes,
        }

    def _rollback_items(self, reason: str) -> Dict[str, Any]:
        verifications: List[Dict[str, Any]] = []
        all_ok = True
        for it in reversed(self._items):
            if it.pre_existed and it.backup_path is not None and it.backup_path.exists():
                os.replace(it.backup_path, it.dest)
                _fsync_dir(it.dest.parent)
            elif not it.pre_existed and it.dest.exists():
                it.dest.unlink(missing_ok=True)
                _fsync_dir(it.dest.parent)
            if it.stage_path.exists():
                it.stage_path.unlink(missing_ok=True)
            actual_after = sha256_file(it.dest)
            exact_ok = (actual_after == it.pre_sha256)
            if not exact_ok:
                all_ok = False
            verifications.append({
                "dest": str(it.dest),
                "pre_sha256": it.pre_sha256,
                "post_rollback_sha256": actual_after,
                "exact_match": exact_ok,
            })
        self._write_journal("ROLLED_BACK_VERIFIED" if all_ok else "ROLLBACK_FAILED", error=reason)
        if all_ok:
            self.journal_path.unlink(missing_ok=True)
        return {"all_restored_exact_sha256": all_ok, "files": verifications}


def recover_incomplete_transactions(journal_dir: Path) -> List[Dict[str, Any]]:
    """
    Deterministic crash-recovery routine: scans `journal_dir` for any unfinalized `.halo_tx_journal_*.json`
    in `PREPARED` or `COMMITTING` state and restores every file to its exact pre-commit SHA-256.
    """
    recovered: List[Dict[str, Any]] = []
    for jp in sorted(journal_dir.glob(".halo_tx_journal_*.json")):
        doc = json.loads(jp.read_text(encoding="utf-8"))
        if doc.get("state") not in ("PREPARED", "COMMITTING"):
            continue
        files_rep = []
        all_ok = True
        for f in reversed(doc.get("files", [])):
            dest = Path(f["dest"])
            stage_p = Path(f["stage_path"])
            bak_p = Path(f["backup_path"]) if f.get("backup_path") else None
            pre_existed = bool(f.get("pre_existed"))
            pre_sha = f.get("pre_sha256")
            if pre_existed and bak_p and bak_p.exists():
                os.replace(bak_p, dest)
                _fsync_dir(dest.parent)
            elif not pre_existed and dest.exists():
                dest.unlink(missing_ok=True)
                _fsync_dir(dest.parent)
            if stage_p.exists():
                stage_p.unlink(missing_ok=True)
            act_sha = sha256_file(dest)
            exact_ok = (act_sha == pre_sha)
            if not exact_ok:
                all_ok = False
            files_rep.append({
                "dest": str(dest),
                "pre_sha256": pre_sha,
                "post_recovery_sha256": act_sha,
                "exact_match": exact_ok,
            })
        if all_ok:
            jp.unlink(missing_ok=True)
        recovered.append({
            "tx_id": doc.get("tx_id"),
            "previous_state": doc.get("state"),
            "all_restored_exact_sha256": all_ok,
            "files": files_rep,
        })
    return recovered


class StageTransactionContext:
    """
    In-process capability token minted ONLY after `v3.2.0` trust verification succeeds,
    allowing low-level routing helpers (`router_6l_hdi.py`) to write ONLY inside an isolated staging directory.
    """

    def __init__(self, stage_dir: Path, approval_id: str, operation: str) -> None:
        self._stage_dir = stage_dir.resolve()
        self.approval_id = approval_id
        self.operation = operation

    def assert_path_in_stage(self, target: Path) -> None:
        res = target.resolve()
        try:
            res.relative_to(self._stage_dir)
        except ValueError as exc:
            raise PermissionError(
                f"DIRECT_UNAUTHENTICATED_PCB_WRITE_PROHIBITED: {res} is outside verified isolated stage {self._stage_dir}"
            ) from exc


def build_post_execution_audit_record(
    operation_type: str,
    trust_root: Optional[TrustRootContext],
    auth_info: Optional[Dict[str, Any]],
    target_files_before: Dict[str, Optional[str]],
    target_files_after: Dict[str, Optional[str]],
    status: str,
    exit_code: int,
    transaction_summary: Optional[Dict[str, Any]] = None,
    failure_code: Optional[str] = None,
) -> Dict[str, Any]:
    rec: Dict[str, Any] = {
        "schema": "halo_v320_execution_audit_v1",
        "engine_version": ENGINE_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "operation_type": operation_type,
        "status": status,
        "exit_code": exit_code,
        "failure_code": failure_code,
        "execution_mode": trust_root.execution_mode if trust_root else "PRODUCTION",
        "production_trust_root_verified": bool(trust_root and trust_root.is_production),
        "qa_admission_self_signed": False,
        "trust_root_sha256": trust_root.trust_root_sha256 if trust_root else None,
        "approval_id": (auth_info or {}).get("approval_id"),
        "nonce": (auth_info or {}).get("nonce"),
        "verified_key_id": ((auth_info or {}).get("auth_signature_meta") or {}).get("key_id"),
        "verified_signer_role": ((auth_info or {}).get("auth_signature_meta") or {}).get("signer_role"),
        "auth_manifest_sha256": (auth_info or {}).get("auth_manifest_sha256"),
        "trusted_baseline_sha256": (auth_info or {}).get("trusted_baseline_sha256"),
        "target_manifest_sha256": (auth_info or {}).get("target_manifest_sha256"),
        "target_files_before_sha256": target_files_before,
        "target_files_after_sha256": target_files_after,
        "transaction_summary": transaction_summary,
    }
    rec["audit_record_sha256"] = sha256_bytes(canonical_json_bytes(rec))
    return rec
