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
import contextlib
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Set, Tuple

try:
    import fcntl
except ImportError:  # pragma: no cover (non-POSIX fallback)
    fcntl = None  # type: ignore[assignment]

try:
    import msvcrt
except ImportError:  # pragma: no cover (POSIX)
    msvcrt = None  # type: ignore[assignment]

import cryptography
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ENGINE_VERSION = "3.2.7"

# Hardcoded, non-overridable OS-protected production trust roots & ledger/checkpoint paths
PRODUCTION_TRUST_ROOT_DIR = Path("/etc/zyd-halo/trust_root")
PRODUCTION_TRUST_ROOT_PATH = PRODUCTION_TRUST_ROOT_DIR / "master_trust_root.json"
PRODUCTION_QA_TRUST_ROOT_PATH = PRODUCTION_TRUST_ROOT_DIR / "qa_trust_root.json"
DEFAULT_PRODUCTION_REPLAY_LEDGER = Path("/var/lib/zyd-halo/replay_ledger.json")
DEFAULT_PRODUCTION_REPLAY_CHECKPOINT = Path("/var/log/zyd-halo-audit/ledger_checkpoint.jsonl")

# Domain separation tags (prevent cross-artifact and cross-root signature replay)
DOMAIN_TARGET_MANIFEST = "ZYD-HALO-V320-TARGET-MANIFEST-V1"
DOMAIN_AUTH_GRANT = "ZYD-HALO-V320-AUTH-GRANT-V1"
DOMAIN_TRUSTED_BASELINE = "ZYD-HALO-V320-TRUSTED-BASELINE-V1"
DOMAIN_PLATFORM_CAPABILITY_ADMISSION = "ZYD-HALO-V324-QA-PLATFORM-ADMISSION-V1"
DOMAIN_FORMAL_TARGET_CLEARANCE = "ZYD-HALO-V324-QA-FORMAL-CLEARANCE-V1"
DOMAIN_LEDGER_BOOTSTRAP_AUTH = "ZYD-HALO-V324-LEDGER-BOOTSTRAP-V1"
DOMAIN_LEDGER_MIGRATION_AUTH = "ZYD-HALO-V324-LEDGER-MIGRATION-V1"

TARGET_CLASS_CONTROLLED_TEST = "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"
TARGET_CLASS_FORMAL_SNAP1 = "FORMAL_SNAP1"
SUPPORTED_TARGET_CLASSES = {TARGET_CLASS_CONTROLLED_TEST, TARGET_CLASS_FORMAL_SNAP1}

NAMESPACE_TEST_CAP = "TEST-CAP"
NAMESPACE_SNAP1_FORMAL = "SNAP1-FORMAL"
SUPPORTED_APPROVAL_NAMESPACES = {NAMESPACE_TEST_CAP, NAMESPACE_SNAP1_FORMAL}
TARGET_CLASS_TO_NAMESPACE = {
    TARGET_CLASS_CONTROLLED_TEST: NAMESPACE_TEST_CAP,
    TARGET_CLASS_FORMAL_SNAP1: NAMESPACE_SNAP1_FORMAL,
}

SUPPORTED_TRUST_ROOT_SCHEMAS = {"halo_trust_root_v2"}
SUPPORTED_QA_TRUST_ROOT_SCHEMAS = {"halo_qa_trust_root_v1"}
SUPPORTED_QA_TRUST_ROOT_VERSIONS = {"1.0.0"}
SUPPORTED_AUTH_GRANT_SCHEMAS = {"halo_master_authorization_v2"}
SUPPORTED_AUTH_GRANT_VERSIONS = {"2.1.0"}
SUPPORTED_TRUSTED_BASELINE_V2_SCHEMAS = {"halo_master_trusted_baseline_v2"}
SUPPORTED_TRUSTED_BASELINE_V2_VERSIONS = {"2.1.0"}
SUPPORTED_QA_PLATFORM_ADMISSION_SCHEMAS = {"halo_qa_platform_capability_admission_v1"}
SUPPORTED_QA_PLATFORM_ADMISSION_VERSIONS = {"1.1.0"}
SUPPORTED_QA_FORMAL_CLEARANCE_SCHEMAS = {"halo_qa_formal_target_clearance_v1"}
SUPPORTED_QA_FORMAL_CLEARANCE_VERSIONS = {"1.1.0"}

ACTIVE_REPLAY_LEDGER_SCHEMA = "halo_replay_ledger_v4"
ACTIVE_REPLAY_LEDGER_VERSION = "4.0.0"
LEGACY_REPLAY_LEDGER_SCHEMAS = {"halo_replay_ledger_v1", "halo_replay_ledger_v2", "halo_replay_ledger_v3"}
SUPPORTED_REPLAY_CHECKPOINT_SCHEMAS = {"halo_replay_checkpoint_v1"}
ACTIVE_REPLAY_CHECKPOINT_SCHEMA_VERSION = "1.1.0"
DURABILITY_PROOF_SCHEMA = "halo_durability_proof_v1"
DURABILITY_PROOF_VERSION = "1.1.0"
SUPPORTED_DURABILITY_PROOF_VERSIONS = {"1.0.0", "1.1.0"}
DURABILITY_PROOF_SUFFIX = ".durability.json"
DURABILITY_BARRIER_SUFFIX = ".durability.committing"
SUPPORTED_LEDGER_BOOTSTRAP_SCHEMAS = {"halo_ledger_bootstrap_authorization_v1"}
SUPPORTED_LEDGER_MIGRATION_SCHEMAS = {"halo_ledger_migration_authorization_v1"}

GOVERNED_EXECUTOR_MODULE_RELPATHS: Tuple[str, ...] = (
    "EDA-02/scripts/apply_halo_v2_patch.py",
    "EDA-02/scripts/halo_v2_hybrid_router.py",
    "EDA-03/tools/halo_patch_engine_v3.py",
    "EDA-03/tools/halo_trust_core.py",
    "EDA-03/tools/halo_unified_mutations.py",
    "EDA-03/tools/halo_v3_sipi_router.py",
    "EDA-03/tools/sipi_return_current_audit.py",
    "tools/halo_eda_exec.py",
    "tools/patch_engine.py",
    "tools/router_6l_hdi.py",
)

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
REQUIRED_QA_SIGNER_ROLES = {"01_QA"}
FORBIDDEN_APPROVAL_TOKENS = ("NONE", "PENDING", "UNAPPROVED", "FORGED", "SELF", "AUTO", "DUMMY", "BYPASS", "SPOOF")
TEST_CAP_APPROVAL_ID_RE = re.compile(r"^(?:MASTER-)?TEST-CAP-[A-Z0-9][A-Z0-9_-]{2,63}$")
SNAP1_FORMAL_APPROVAL_ID_RE = re.compile(r"^(?:MASTER-)?SNAP1-FORMAL-[A-Z0-9][A-Z0-9_-]{2,63}$")
APPROVAL_ID_RE = re.compile(r"^(?:MASTER-)?(?:TEST-CAP|SNAP1-FORMAL)-[A-Z0-9][A-Z0-9_-]{2,63}$")
NONCE_RE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

# Environment variables that an attacker might try to inject to weaken trust root verification
FORBIDDEN_OVERRIDE_ENV_VARS = (
    "HALO_TRUST_ROOT",
    "HALO_TRUST_ROOT_PATH",
    "HALO_MASTER_PUBKEY",
    "HALO_QA_TRUST_ROOT",
    "HALO_QA_TRUST_ROOT_PATH",
    "HALO_QA_PUBKEY",
    "HALO_REPLAY_CHECKPOINT",
    "HALO_REPLAY_CHECKPOINT_PATH",
    "HALO_DISABLE_CHECKPOINT",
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
    "engineering/master_r5_r6_r3",
    "engineering/qa",
    "engineering/fw",
    "engineering/me",
    "engineering/scm",
    "engineering/sw",
    "engineering/eda/EDA-02/baseline_locked",
)

# Non-EDA engineering subtrees protected across ANY repo/worktree/synthetic mirror
_NON_EDA_ENGINEERING_PREFIXES = ("master", "qa", "fw", "me", "scm", "sw")

# Extensions and filenames that auxiliary outputs (reports, freeze-manifest, patch export, replay ledgers)
# are NEVER allowed to overwrite.
PROTECTED_AUX_EXTENSIONS = {
    ".kicad_pcb",
    ".kicad_sch",
    ".kicad_pro",
    ".kicad_dru",
    ".kicad_sym",
    ".kicad_mod",
    ".kicad_prl",
    ".py",
}
PROTECTED_AUX_BASENAMES = {
    "BASELINE_LOCK.json",
    "SHA256SUMS.txt",
    "QA_ADMISSION.json",
    "QA_PLATFORM_CAPABILITY_ADMISSION.json",
    "QA_FORMAL_TARGET_CLEARANCE.json",
    "IC01_R1C_QA_ADMISSION.json",
    "IC01_R1C_EDA_V320_ADMISSION.json",
    "IC01_R1D_QA_ADMISSION.json",
    "IC01_R1D_M03_EDA_V321_SECURITY_AUDIT.json",
    "SIGNOFF.json",
    "MANIFEST.json",
    "DELIVERY_MANIFEST.json",
    "fp-lib-table",
    "sym-lib-table",
    "master_trust_root.json",
    "qa_trust_root.json",
    "ledger_checkpoint.jsonl",
    "replay_ledger.json.durability.json",
    "ledger_checkpoint.jsonl.durability.json",
    "replay_ledger.json.durability.committing",
    "ledger_checkpoint.jsonl.durability.committing",
}
_PROTECTED_AUX_BASENAMES_UPPER = {n.upper() for n in PROTECTED_AUX_BASENAMES}
UNSUPPORTED_TRUST_ROOT_FS_TYPES = {"9p", "drvfs", "vfat", "msdos", "ntfs", "ntfs3", "fuseblk", "cifs", "smb3", "smbfs", "exfat"}
_CASE_INSENSITIVE_FS_TYPES = {"drvfs", "vfat", "msdos", "ntfs", "ntfs3", "fuseblk", "cifs", "smb3", "smbfs", "exfat"}

# Module-private unforgeable capability state (Boundary 1 in-process defense-in-depth; V320-API-03)
_STAGE_CTX_CAPABILITY_SENTINEL = object()
_VERIFIED_AUTH_PROOFS: Dict[str, Dict[str, Any]] = {}
_ACTIVE_STAGE_CONTEXTS: Dict[str, "StageTransactionContext"] = {}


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


def _file_identity(p: Path) -> Optional[Tuple[int, int]]:
    """Returns OS inode identity `(st_dev, st_ino)` via lstat (no symlink follow), or None if absent."""
    try:
        st = os.lstat(str(p))
        return (int(st.st_dev), int(st.st_ino))
    except OSError:
        return None


def _dir_identity_from_fd(fd: int) -> Tuple[int, int]:
    st = os.fstat(fd)
    return (int(st.st_dev), int(st.st_ino))


def is_hardlinked_file(p: Path) -> bool:
    """Returns True if `p` exists as a regular file with hardlink count > 1."""
    try:
        st = os.lstat(str(p))
        return stat.S_ISREG(st.st_mode) and int(st.st_nlink) > 1
    except OSError:
        return False


def _inspect_symlink_and_access(p: Path, stop_at: Optional[Path] = None) -> Tuple[Optional[Path], Optional[Path]]:
    """
    Walks `p` and every ancestor up to `stop_at` (or filesystem root) via `os.lstat` (never following symlinks).
    Returns `(first_symlink_component, first_inaccessible_component)`.
    """
    abs_p = Path(os.path.abspath(str(p)))
    stop_abs: Optional[Path] = Path(os.path.abspath(str(stop_at))) if stop_at is not None else None
    cur = abs_p
    checked: Set[str] = set()
    first_inaccessible: Optional[Path] = None
    while True:
        s_cur = str(cur)
        if s_cur in checked:
            break
        checked.add(s_cur)
        if stop_abs is not None and cur == stop_abs:
            break
        try:
            st = os.lstat(s_cur)
            if stat.S_ISLNK(st.st_mode):
                return cur, first_inaccessible
        except (FileNotFoundError, NotADirectoryError):
            pass
        except OSError:
            if first_inaccessible is None:
                first_inaccessible = cur
        if cur.parent == cur:
            break
        cur = cur.parent
    return None, first_inaccessible


def has_symlink_component(p: Path, stop_at: Optional[Path] = None) -> Optional[Path]:
    """
    Checks `p` and EVERY ancestor component down to `stop_at` (or filesystem root) using lstat
    WITHOUT following symlinks. Returns the first symlink component encountered, or None.
    """
    abs_p = Path(os.path.abspath(str(p)))
    stop_abs: Optional[Path] = Path(os.path.abspath(str(stop_at))) if stop_at is not None else None
    cur = abs_p
    checked: Set[str] = set()
    while True:
        s_cur = str(cur)
        if s_cur in checked:
            break
        checked.add(s_cur)
        if stop_abs is not None and cur == stop_abs:
            break
        try:
            if cur.is_symlink():
                return cur
        except OSError:
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    return None


def _is_repo_root_dir(d: Path) -> bool:
    """Detects a Git repository or Git worktree root (`.git` dir OR file) or ZYD HALO repo root layout."""
    try:
        if not d.is_dir():
            return False
        if (d / ".git").exists():
            return True
        if (d / "contracts" / "BASELINE_LOCK.json").exists():
            return True
        if (d / "engineering").is_dir() and ((d / "contracts").is_dir() or (d / "research").is_dir()):
            return True
        if (d / "engineering" / "master_r5_r6_r3").is_dir():
            return True
    except OSError:
        return False
    return False


def _safe_exists(p: Path) -> bool:
    try:
        return p.exists()
    except OSError:
        return False


def _safe_is_dir(p: Path) -> bool:
    try:
        return p.is_dir()
    except OSError:
        return False


def find_enclosing_worktree_root(target_path: Path) -> Optional[Path]:
    """
    Walks BOTH the lexical absolute path AND the symlink-resolved realpath of `target_path`
    to find any enclosing Git repo, sibling Git worktree, or ZYD HALO project tree root.
    """
    candidates: List[Path] = []
    for raw in (os.path.abspath(str(target_path)), os.path.realpath(str(target_path))):
        p = Path(raw)
        if p not in candidates:
            candidates.append(p)
    tmp_root = Path(tempfile.gettempdir()).resolve()
    for start in candidates:
        cur = start if _safe_is_dir(start) else start.parent
        visited: Set[str] = set()
        while True:
            s = str(cur)
            if s in visited:
                break
            visited.add(s)
            if cur == tmp_root or cur.parent == cur:
                break
            if _is_repo_root_dir(cur):
                return cur
            cur = cur.parent
    return None


def _detect_linux_mount_info(path: Path) -> Tuple[Optional[str], str]:
    """Reads `/proc/mounts` on Linux to return `(fstype, mount_options)` for the mount backing `path`."""
    mounts = Path("/proc/mounts")
    if os.name != "posix" or not mounts.exists():
        return None, ""
    rp = os.path.realpath(str(path))
    best_mp = ""
    best_fs: Optional[str] = None
    best_opts = ""
    try:
        for ln in mounts.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = ln.split()
            if len(parts) < 4:
                continue
            mp, fstype, opts = parts[1], parts[2].lower(), parts[3].lower()
            if (rp == mp or rp.startswith(mp.rstrip("/") + "/") or mp == "/") and len(mp) >= len(best_mp):
                best_mp = mp
                best_fs = fstype
                best_opts = opts
    except OSError:
        return None, ""
    return best_fs, best_opts


def _deepest_existing_path(target_path: Path) -> Optional[Path]:
    """Walks upwards from `target_path` to find the deepest existing path on disk."""
    for raw in (os.path.realpath(str(target_path)), os.path.abspath(str(target_path))):
        cur = Path(raw)
        seen: Set[str] = set()
        while str(cur) not in seen:
            seen.add(str(cur))
            try:
                if cur.exists() or cur.is_symlink():
                    return cur
            except OSError:
                pass
            if cur.parent == cur:
                break
            cur = cur.parent
    return None


def is_path_on_case_insensitive_fs(target_path: Path) -> bool:
    """
    Determines whether `target_path` resides on a case-insensitive filesystem using REAL OS/kernel
    semantics (NEVER guessing blindly from path strings alone; closes `V321-FS-01`):
      1. On native Windows (`os.name == 'nt'`): NTFS/FAT/ReFS default case-insensitive -> True.
      2. On POSIX/Linux/WSL2:
         a. Direct VFS `os.path.samefile()` case-flip probe on the deepest existing path within the
            same mount device (`st_dev`) when it contains ASCII letters.
         b. Real kernel `/proc/mounts` filesystem type + mount options check (`drvfs`/`vfat`/`ntfs`/
            `cifs`/`exfat`, or `9p` with `aname=drvfs` / `case=off`).
      3. Native POSIX `ext4`/`xfs`/`tmpfs` -> False (preserves legitimate POSIX case-sensitive paths).
    """
    if os.name == "nt":
        return True
    probe = _deepest_existing_path(target_path)
    if probe is None:
        return False
    # Probe A: Direct kernel VFS case-flip samefile check (staying within same st_dev)
    cur = probe
    for _ in range(8):
        if cur.parent == cur:
            break
        name = cur.name
        if any(("a" <= ch <= "z") or ("A" <= ch <= "Z") for ch in name):
            try:
                st_cur = os.lstat(str(cur))
                st_par = os.lstat(str(cur.parent))
                if st_cur.st_dev == st_par.st_dev:
                    flipped = cur.parent / name.swapcase()
                    if flipped.exists() and os.path.samefile(str(cur), str(flipped)):
                        return True
                    # Same-dev ASCII-named entry did NOT fold -> check mount metadata before concluding
                    break
            except OSError:
                pass
        cur = cur.parent
    # Probe B: Real kernel `/proc/mounts` fstype & mount options
    fstype, opts = _detect_linux_mount_info(probe)
    if fstype in _CASE_INSENSITIVE_FS_TYPES:
        return True
    if fstype == "9p" and ("drvfs" in opts or "case=off" in opts):
        return True
    return False


def _same_fs_path(a: Path, b: Path, *, case_insensitive: Optional[bool] = None) -> bool:
    """Compares two paths using real OS `samefile` when both exist, else FS-semantic case comparison."""
    try:
        if a.exists() and b.exists():
            return os.path.samefile(str(a), str(b))
    except OSError:
        pass
    ra = os.path.realpath(str(a))
    rb = os.path.realpath(str(b))
    ci = case_insensitive if case_insensitive is not None else (
        is_path_on_case_insensitive_fs(a) or is_path_on_case_insensitive_fs(b)
    )
    return ra.lower() == rb.lower() if ci else ra == rb


def _is_relative_to_fs(
    child: Path,
    parent: Path,
    *,
    case_insensitive: Optional[bool] = None,
) -> Tuple[bool, Tuple[str, ...]]:
    """
    Checks whether `child` is contained within `parent` honoring REAL filesystem semantics:
    - Exact `Path.relative_to()` check first.
    - When on a case-insensitive FS (Windows NTFS or WSL2 DrvFs), performs case-folded part
      comparison AND verifies `os.path.samefile()` on the matching ancestor if both exist on disk.
    - On case-sensitive POSIX ext4, NEVER falsely collapses distinct-case directory names.
    """
    try:
        rel = child.relative_to(parent)
        return True, rel.parts
    except ValueError:
        pass

    ci = case_insensitive if case_insensitive is not None else (
        is_path_on_case_insensitive_fs(child) or is_path_on_case_insensitive_fs(parent)
    )
    if not ci:
        return False, ()

    c_parts = child.parts
    p_parts = parent.parts
    if len(c_parts) < len(p_parts):
        return False, ()
    if tuple(x.lower() for x in c_parts[: len(p_parts)]) != tuple(x.lower() for x in p_parts):
        return False, ()

    matched_anc = Path(*c_parts[: len(p_parts)])
    try:
        if matched_anc.exists() and parent.exists() and not os.path.samefile(str(matched_anc), str(parent)):
            return False, ()
    except OSError:
        pass
    return True, c_parts[len(p_parts):]


def _parts_match_formal_segment(parts: Tuple[str, ...], abs_path: Path, *, case_insensitive: bool = False) -> bool:
    norm = tuple(p.lower() if case_insensitive else p for p in parts)
    for i, seg in enumerate(norm):
        if seg == "engineering" and i + 1 < len(norm):
            nxt = norm[i + 1]
            if any(nxt.startswith(pref) for pref in _NON_EDA_ENGINEERING_PREFIXES):
                return True
            if nxt == "eda" and i + 3 < len(norm):
                if norm[i + 2].lower() == "eda-02" and norm[i + 3].lower() == "baseline_locked":
                    return True
        if seg == "contracts":
            # Protected when inside contracts/ with BASELINE_LOCK or sibling repo layout or direct relative contracts/
            contracts_dir = Path(*parts[: i + 1])
            if (
                _safe_exists(contracts_dir / "BASELINE_LOCK.json")
                or _safe_is_dir(contracts_dir.parent / "engineering")
                or _safe_exists(contracts_dir.parent / ".git")
                or abs_path.name.upper() == "BASELINE_LOCK.JSON"
                or i == 0
            ):
                return True
        if seg == "research":
            res_dir = Path(*parts[: i + 1])
            if (
                (i + 1 < len(norm) and norm[i + 1].upper().startswith("INT-"))
                or _safe_is_dir(res_dir.parent / "engineering")
                or _safe_exists(res_dir.parent / ".git")
                or i == 0
            ):
                return True
    return False


def is_formal_protected_path(target_path: Path) -> bool:
    """
    Returns True if `target_path` (either directly, via relative `..`, via symlinks, via mixed-case
    aliases on Windows NTFS / WSL2 DrvFs, or inside ANY sibling Git worktree / repository mirror)
    targets a formal protected hardware, governance, cross-window, or locked-baseline directory
    (`V320-PATH-01` + `V321-FS-01`).
    """
    try:
        lex_abs = Path(os.path.abspath(str(target_path)))
        real_abs = Path(os.path.realpath(str(target_path)))
    except OSError:
        return True

    ci = is_path_on_case_insensitive_fs(lex_abs) or is_path_on_case_insensitive_fs(real_abs)

    # 1. Check relative to REPO_ROOT_GUESS and any enclosing worktree (honoring real FS case semantics)
    repo_roots: List[Path] = []
    if _is_repo_root_dir(REPO_ROOT_GUESS):
        repo_roots.append(REPO_ROOT_GUESS.resolve())
    for cand in (lex_abs, real_abs):
        wt = find_enclosing_worktree_root(cand)
        if wt is not None:
            wt_r = wt.resolve()
            if not any(_same_fs_path(wt_r, existing, case_insensitive=ci) for existing in repo_roots):
                repo_roots.append(wt_r)

    for root in repo_roots:
        root_ci = ci or is_path_on_case_insensitive_fs(root)
        for cand in (lex_abs, real_abs):
            for sub in FORMAL_PROTECTED_SUBDIRS:
                base = (root / sub).resolve()
                ok_rel, _ = _is_relative_to_fs(cand, base, case_insensitive=root_ci)
                if ok_rel:
                    return True
            # Also catch ANY non-EDA engineering/<window> inside any detected repo/worktree
            eng_dir = (root / "engineering").resolve()
            ok_eng, rel_eng_parts = _is_relative_to_fs(cand, eng_dir, case_insensitive=root_ci)
            if ok_eng and rel_eng_parts and rel_eng_parts[0].lower() != "eda":
                return True

    # 2. Check normalized relative/absolute path segments directly (honoring real FS case semantics!)
    norm_raw = Path(os.path.normpath(str(target_path)))
    for p_check in (norm_raw, lex_abs, real_abs):
        if _parts_match_formal_segment(p_check.parts, p_check, case_insensitive=ci):
            return True

    return False


def validate_isolated_sandbox_path(target_path: Path) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    STRICT ALLOWLIST policy for `--isolated-test-mode`, `StageTransactionContext`, and `eda02_harness`:
    Permits operations ONLY on paths strictly inside the OS ephemeral tempdir (`tempfile.gettempdir()`),
    with ZERO symlink components beneath tempdir, ZERO hardlinks (`st_nlink > 1`), ZERO enclosing
    Git worktrees or repository roots, and NOT matching `is_formal_protected_path()` (`V320-PATH-01` + `V321-FS-01`).
    """
    tmp_root = Path(tempfile.gettempdir()).resolve()
    try:
        lex_abs = Path(os.path.abspath(str(target_path)))
        real_abs = Path(os.path.realpath(str(target_path)))
    except OSError as exc:
        return False, "INVALID_TARGET_PATH", {"path": str(target_path), "error": str(exc)}

    ci = is_path_on_case_insensitive_fs(lex_abs) or is_path_on_case_insensitive_fs(real_abs)

    # 1. Explicit formal protected path check first (preserves canonical error code for formal targets)
    if is_formal_protected_path(target_path):
        return False, "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET", {
            "protected_target": str(target_path),
            "resolved": str(real_abs),
            "detail": "Isolated test mode is strictly prohibited from operating on formal repository or sibling-worktree targets.",
        }

    # 2. Anti-symlink check on target and every component beneath tempdir
    sym = has_symlink_component(lex_abs, stop_at=tmp_root)
    if sym is not None:
        return False, "SYMLINK_WRITE_TARGET_PROHIBITED", {
            "target": str(target_path),
            "symlink_component": str(sym),
            "resolved": str(real_abs),
        }

    # 3. Anti-hardlink check
    if is_hardlinked_file(lex_abs) or is_hardlinked_file(real_abs):
        return False, "HARDLINK_WRITE_TARGET_PROHIBITED", {
            "target": str(target_path),
            "detail": "Hardlinked files (st_nlink > 1) are rejected to prevent aliased writes to protected inodes.",
        }

    # 4. Reject ANY enclosing Git repo or sibling worktree (even if created inside /tmp!)
    wt = find_enclosing_worktree_root(lex_abs) or find_enclosing_worktree_root(real_abs)
    if wt is not None:
        return False, "ISOLATED_TEST_MODE_INSIDE_GIT_WORKTREE_FORBIDDEN", {
            "target": str(target_path),
            "enclosing_worktree": str(wt),
            "detail": "Isolated test mode cannot target any path inside a Git repository or worktree.",
        }

    # 5. Strict tempdir ALLOWLIST check (FS case-aware on Windows NTFS / DrvFs)
    ok_tmp, rel_tmp_parts = _is_relative_to_fs(real_abs, tmp_root, case_insensitive=ci)
    if not ok_tmp or not rel_tmp_parts:
        return False, "ISOLATED_TEST_MODE_OUTSIDE_TEMP_SANDBOX", {
            "target": str(target_path),
            "resolved": str(real_abs),
            "required_sandbox_root": str(tmp_root),
            "detail": "Isolated test mode strictly allowlists paths inside the OS temporary sandbox outside all repositories.",
        }

    return True, None, {"sandbox_root": str(tmp_root), "resolved": str(real_abs)}


def _expand_protected_inputs(input_paths: Sequence[Optional[Path]]) -> Tuple[Set[str], Set[Tuple[int, int]]]:
    """Expands input paths and their KiCad sidecars into resolved path strings and OS inode identities."""
    path_set: Set[str] = set()
    ino_set: Set[Tuple[int, int]] = set()
    for p in input_paths:
        if p is None:
            continue
        cands = [p]
        if p.suffix.lower() in (".kicad_pcb", ".kicad_sch"):
            for suf in (".kicad_pcb", ".kicad_sch", ".kicad_pro", ".kicad_dru"):
                cands.append(p.with_suffix(suf))
        for c in cands:
            try:
                path_set.add(os.path.realpath(str(c)))
                path_set.add(os.path.abspath(str(c)))
            except OSError:
                pass
            fid = _file_identity(c)
            if fid is not None:
                ino_set.add(fid)
    return path_set, ino_set


def validate_auxiliary_output_path(
    dest_path: Path,
    *,
    input_paths: Sequence[Optional[Path]] = (),
    isolated_test_mode: bool = False,
    purpose: str = "auxiliary_output",
    is_directory: bool = False,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Centralized guard for ALL auxiliary outputs (`freeze-manifest --out`, `export --out`,
    `--report`, `--out-dir`, `--workdir`, `--replay-ledger`) closing `V320-PATH-02`.
    Enforces default-deny against formal protected paths, sibling worktrees, symlinks, hardlinks,
    protected hardware/governance artifacts, and collisions with read-only input baselines.
    """
    try:
        lex_abs = Path(os.path.abspath(str(dest_path)))
        real_abs = Path(os.path.realpath(str(dest_path)))
    except OSError as exc:
        return False, "INVALID_AUX_OUTPUT_PATH", {"path": str(dest_path), "purpose": purpose, "error": str(exc)}

    ci_aux = is_path_on_case_insensitive_fs(lex_abs) or is_path_on_case_insensitive_fs(real_abs)
    tmp_root = Path(tempfile.gettempdir()).resolve()
    stop_at = tmp_root if _is_relative_to_fs(lex_abs, tmp_root, case_insensitive=ci_aux)[0] else None
    sym = has_symlink_component(lex_abs, stop_at=stop_at)
    if sym is not None:
        return False, "SYMLINK_WRITE_TARGET_PROHIBITED", {
            "path": str(dest_path), "symlink_component": str(sym), "purpose": purpose
        }

    if is_formal_protected_path(dest_path):
        return False, "AUX_OUTPUT_FORMAL_PROTECTED_PATH_FORBIDDEN", {
            "path": str(dest_path),
            "resolved": str(real_abs),
            "purpose": purpose,
            "detail": "Auxiliary output cannot write to any formal protected repository or governance path.",
        }

    if not is_directory and (is_hardlinked_file(lex_abs) or is_hardlinked_file(real_abs)):
        return False, "HARDLINK_WRITE_TARGET_PROHIBITED", {
            "path": str(dest_path), "purpose": purpose
        }

    ci = is_path_on_case_insensitive_fs(lex_abs) or is_path_on_case_insensitive_fs(real_abs)
    wt = find_enclosing_worktree_root(lex_abs) or find_enclosing_worktree_root(real_abs)
    if wt is not None:
        wt_r = wt.resolve()
        own_root = REPO_ROOT_GUESS.resolve() if _is_repo_root_dir(REPO_ROOT_GUESS) else None
        if own_root is None or not _same_fs_path(wt_r, own_root, case_insensitive=ci):
            return False, "AUX_OUTPUT_SIBLING_WORKTREE_FORBIDDEN", {
                "path": str(dest_path), "enclosing_worktree": str(wt_r), "purpose": purpose
            }
        # Even inside own worktree, auxiliary outputs may ONLY target engineering/eda/ (never repo root or other dirs)
        eda_root = (own_root / "engineering" / "eda").resolve()
        ok_eda, _ = _is_relative_to_fs(real_abs, eda_root, case_insensitive=ci)
        if not ok_eda:
            return False, "AUX_OUTPUT_OUTSIDE_EDA_WORKTREE_FORBIDDEN", {
                "path": str(dest_path), "allowed_worktree_subtree": str(eda_root), "purpose": purpose
            }

    if not is_directory:
        # V321-FS-01: Protected governance/KiCad basenames are matched case-insensitively on ALL filesystems
        if lex_abs.name.upper() in _PROTECTED_AUX_BASENAMES_UPPER or real_abs.name.upper() in _PROTECTED_AUX_BASENAMES_UPPER:
            return False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN", {
                "path": str(dest_path), "filename": lex_abs.name, "purpose": purpose
            }
        if (
            lex_abs.name.lower().endswith(DURABILITY_PROOF_SUFFIX)
            or real_abs.name.lower().endswith(DURABILITY_PROOF_SUFFIX)
            or lex_abs.name.lower().endswith(DURABILITY_BARRIER_SUFFIX)
            or real_abs.name.lower().endswith(DURABILITY_BARRIER_SUFFIX)
        ):
            return False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN", {
                "path": str(dest_path), "filename": lex_abs.name, "purpose": purpose
            }
        if lex_abs.suffix.lower() in PROTECTED_AUX_EXTENSIONS or real_abs.suffix.lower() in PROTECTED_AUX_EXTENSIONS:
            return False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN", {
                "path": str(dest_path), "extension": lex_abs.suffix, "purpose": purpose
            }

    in_paths, in_inos = _expand_protected_inputs(input_paths)
    if ci:
        in_paths_ci = {p.lower() for p in in_paths}
        if str(lex_abs).lower() in in_paths_ci or str(real_abs).lower() in in_paths_ci:
            return False, "AUX_OUTPUT_OVERWRITES_INPUT_BASELINE_FORBIDDEN", {
                "path": str(dest_path), "purpose": purpose
            }
    elif str(lex_abs) in in_paths or str(real_abs) in in_paths:
        return False, "AUX_OUTPUT_OVERWRITES_INPUT_BASELINE_FORBIDDEN", {
            "path": str(dest_path), "purpose": purpose
        }
    dest_ino = _file_identity(lex_abs)
    if dest_ino is not None and dest_ino in in_inos:
        return False, "AUX_OUTPUT_OVERWRITES_INPUT_BASELINE_FORBIDDEN", {
            "path": str(dest_path), "inode_collision": True, "purpose": purpose
        }

    if isolated_test_mode:
        ok_iso, err_iso, det_iso = validate_isolated_sandbox_path(dest_path)
        if not ok_iso:
            return False, err_iso, {**det_iso, "purpose": purpose}

    return True, None, {"resolved": str(real_abs), "purpose": purpose}


class AtomicWriteStageError(OSError):
    """
    Structured durability failure error (`R1I-EDA-DIRFSYNC-01` v3.2.6 / `R1K-EDA-PROOF-01..04` v3.2.7)
    distinguishing every atomic write and proof-commit stage:
      - Stage A (clean pre-replace, `dest_mutated=False, proof_state_uncertain=False`):
        `PRE_REPLACE_FILE_FSYNC`, `PRE_REPLACE_INTENT_FAILED`, `PRE_REPLACE_REPLACE_FAILED`.
      - Stage A-uncertain (`dest_mutated=False, proof_state_uncertain=True`):
        `PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED` — target `os.replace` failed AND atomic restoration
        of prior proof also failed; valid `PENDING_REPLACE_AND_DIR_FSYNC` (carrying `prev_file_sha256`) stays
        intact on disk, exception is NOT swallowed, and locked recovery is required.
      - Stage B (post-replace unproven, `dest_mutated=True, proof_state_uncertain=True`):
        `POST_REPLACE_DIR_FSYNC_FAILED`, `POST_REPLACE_PROOF_TMP_WRITE_FAILED`,
        `POST_REPLACE_PROOF_FILE_FSYNC_FAILED`, `POST_REPLACE_PROOF_REPLACE_FAILED`,
        `POST_REPLACE_PROOF_DIR_FSYNC_FAILED`, `POST_REPLACE_PROOF_BARRIER_CLEAR_FAILED`,
        `POST_REPLACE_PROOF_COMMIT_FAILED`.
        NEVER uses destructive `ftruncate(0)` and NEVER trusts readable `DURABLY_COMMITTED` while
        `.durability.committing` barrier exists.
    """

    def __init__(
        self,
        stage: str,
        message: str,
        *,
        dest_mutated: bool,
        proof_state_uncertain: bool = False,
        cause: Optional[BaseException] = None,
    ) -> None:
        self.stage = stage
        self.dest_mutated = dest_mutated
        self.proof_state_uncertain = bool(proof_state_uncertain or dest_mutated)
        self.cause = cause
        err_no = getattr(cause, "errno", None)
        super().__init__(err_no, f"{stage}: {message}")


def durability_proof_path_for(target_path: Path) -> Path:
    abs_p = Path(os.path.abspath(str(target_path)))
    return abs_p.parent / f"{abs_p.name}{DURABILITY_PROOF_SUFFIX}"


def durability_barrier_path_for(target_path: Path) -> Path:
    abs_p = Path(os.path.abspath(str(target_path)))
    return abs_p.parent / f"{abs_p.name}{DURABILITY_BARRIER_SUFFIX}"


def _write_all_fd(fd: int, data: bytes) -> None:
    view = memoryview(data)
    written = 0
    while written < len(view):
        written += os.write(fd, view[written:])


def _build_durability_proof_doc(
    *,
    target_basename: str,
    phase: str,
    prev_file_sha256: Optional[str],
    target_file_sha256: str,
    target_bytes: int,
    file_fsync_confirmed: bool,
    dir_fsync_confirmed: bool,
    platform_dir_fsync_supported: bool,
    target_inode: Optional[Tuple[int, int]] = None,
    commit_id: Optional[str] = None,
    proof_file_fsync_confirmed: bool = False,
    proof_dir_fsync_confirmed: bool = False,
    windows_replace_semantics: Optional[str] = None,
) -> Dict[str, Any]:
    doc: Dict[str, Any] = {
        "schema": DURABILITY_PROOF_SCHEMA,
        "schema_version": DURABILITY_PROOF_VERSION,
        "target_basename": target_basename,
        "commit_id": commit_id or uuid.uuid4().hex,
        "phase": phase,
        "prev_file_sha256": prev_file_sha256,
        "target_file_sha256": target_file_sha256,
        "target_bytes": target_bytes,
        "file_fsync_confirmed": file_fsync_confirmed,
        "dir_fsync_confirmed": dir_fsync_confirmed,
        "proof_file_fsync_confirmed": proof_file_fsync_confirmed,
        "proof_dir_fsync_confirmed": proof_dir_fsync_confirmed,
        "platform_dir_fsync_supported": platform_dir_fsync_supported,
        "target_inode": list(target_inode) if target_inode is not None else None,
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if not platform_dir_fsync_supported:
        doc["isolated_windows_file_fsync_only"] = True
        doc["windows_replace_semantics"] = (
            windows_replace_semantics or "WIN32_MOVEFILEEX_REPLACE_EXISTING_NON_POSIX_NO_DIR_FSYNC"
        )
    return doc


def _assert_not_symlink_or_hardlink_in_dir_fd(dir_fd: int, name: str, full_path: Path) -> None:
    try:
        st_p = os.lstat(name, dir_fd=dir_fd)
    except FileNotFoundError:
        return
    if stat.S_ISLNK(st_p.st_mode):
        raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {full_path}")
    if stat.S_ISREG(st_p.st_mode) and int(st_p.st_nlink) > 1:
        raise PermissionError(f"HARDLINK_WRITE_TARGET_PROHIBITED: {full_path}")


def _stage_write_fsync_tmp_in_dir_fd(
    dir_fd: int,
    tmp_name: str,
    payload: bytes,
    *,
    write_stage: str,
    fsync_stage: str,
    dest_mutated: bool,
    proof_state_uncertain: bool,
) -> None:
    """Creates exclusive temp file in pinned `dir_fd`, writes all bytes, and executes mandatory `os.fsync(fd)`."""
    try:
        fd = os.open(tmp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dir_fd)
    except OSError as exc:
        raise AtomicWriteStageError(
            write_stage, str(exc), dest_mutated=dest_mutated, proof_state_uncertain=proof_state_uncertain, cause=exc
        ) from exc
    try:
        _write_all_fd(fd, payload)
    except BaseException as exc:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.unlink(tmp_name, dir_fd=dir_fd)
        except OSError:
            pass
        if isinstance(exc, OSError):
            raise AtomicWriteStageError(
                write_stage, str(exc), dest_mutated=dest_mutated, proof_state_uncertain=proof_state_uncertain, cause=exc
            ) from exc
        raise
    try:
        os.fsync(fd)
    except BaseException as exc:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.unlink(tmp_name, dir_fd=dir_fd)
        except OSError:
            pass
        if isinstance(exc, OSError):
            raise AtomicWriteStageError(
                fsync_stage, str(exc), dest_mutated=dest_mutated, proof_state_uncertain=proof_state_uncertain, cause=exc
            ) from exc
        raise
    os.close(fd)


def _stage_replace_proof_in_dir_fd(dir_fd: int, proof_name: str, payload: bytes) -> None:
    """Atomically stages and replaces `proof_name` inside pinned `dir_fd` (temp write + file fsync + replace; NO ftruncate)."""
    tmp_proof = f".{proof_name}.halo_aux_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    _stage_write_fsync_tmp_in_dir_fd(
        dir_fd,
        tmp_proof,
        payload,
        write_stage="PRE_REPLACE_INTENT_FAILED",
        fsync_stage="PRE_REPLACE_INTENT_FAILED",
        dest_mutated=False,
        proof_state_uncertain=False,
    )
    try:
        os.replace(tmp_proof, proof_name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
    except BaseException as exc:
        try:
            os.unlink(tmp_proof, dir_fd=dir_fd)
        except OSError:
            pass
        if isinstance(exc, OSError):
            raise AtomicWriteStageError("PRE_REPLACE_INTENT_FAILED", str(exc), dest_mutated=False, cause=exc) from exc
        raise


def _commit_proof_atomically_in_dir_fd(
    dir_fd: int,
    proof_name: str,
    barrier_name: str,
    proof_path: Path,
    barrier_path: Path,
    proof_payload: bytes,
    barrier_payload: bytes,
    *,
    dest_mutated: bool,
    stage_prefix: str = "POST_REPLACE",
) -> None:
    """
    Crash-safe, barrier-guarded atomic durability-proof commit (`R1K-EDA-PROOF-01` & `PROOF-02`, v3.2.7).
    ZERO destructive `ftruncate(0)`. Distinguishes EVERY stage explicitly:
      1. Temp proof write -> `PROOF_TMP_WRITE_FAILED` (existing proof untouched).
      2. Temp proof `os.fsync(fd)` -> `PROOF_FILE_FSYNC_FAILED` (existing proof untouched; NEVER 0 bytes or DURABLY_COMMITTED).
      3. Atomic barrier placement (`<target>.durability.committing` temp + fsync + replace + `os.fsync(dir_fd)`) ->
         ensures readers NEVER trust `DURABLY_COMMITTED` if step 5 `os.fsync(dir_fd)` fails!
      4. Atomic `os.replace(tmp_proof, proof_name, dir_fd)` -> `PROOF_REPLACE_FAILED`.
      5. Mandatory `os.fsync(dir_fd)` durably committing the replaced `proof_name` entry -> `PROOF_DIR_FSYNC_FAILED`
         (leaves `barrier_name` visibly on disk so readers & fresh subprocesses fail closed until recovery!).
      6. `os.unlink(barrier_name, dir_fd)` + `os.fsync(dir_fd)` -> confirms barrier clearance.
    """
    _assert_not_symlink_or_hardlink_in_dir_fd(dir_fd, proof_name, proof_path)
    _assert_not_symlink_or_hardlink_in_dir_fd(dir_fd, barrier_name, barrier_path)

    tmp_proof = f".{proof_name}.halo_aux_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    # Step 1 & 2: Temp proof write + regular-file fsync (NEVER touches live proof_name on failure!)
    _stage_write_fsync_tmp_in_dir_fd(
        dir_fd,
        tmp_proof,
        proof_payload,
        write_stage=f"{stage_prefix}_PROOF_TMP_WRITE_FAILED",
        fsync_stage=f"{stage_prefix}_PROOF_FILE_FSYNC_FAILED",
        dest_mutated=dest_mutated,
        proof_state_uncertain=True,
    )

    # Step 3: Place durable barrier BEFORE replacing proof_name so un-dir-fsynced DURABLY_COMMITTED is NEVER trusted!
    tmp_barrier = f".{barrier_name}.halo_aux_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    try:
        _stage_write_fsync_tmp_in_dir_fd(
            dir_fd,
            tmp_barrier,
            barrier_payload,
            write_stage=f"{stage_prefix}_PROOF_TMP_WRITE_FAILED",
            fsync_stage=f"{stage_prefix}_PROOF_FILE_FSYNC_FAILED",
            dest_mutated=dest_mutated,
            proof_state_uncertain=True,
        )
        try:
            os.replace(tmp_barrier, barrier_name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
        except OSError as exc:
            try:
                os.unlink(tmp_barrier, dir_fd=dir_fd)
            except OSError:
                pass
            raise AtomicWriteStageError(
                f"{stage_prefix}_PROOF_REPLACE_FAILED",
                str(exc),
                dest_mutated=dest_mutated,
                proof_state_uncertain=True,
                cause=exc,
            ) from exc
        try:
            os.fsync(dir_fd)
        except OSError as exc:
            raise AtomicWriteStageError(
                f"{stage_prefix}_PROOF_DIR_FSYNC_FAILED",
                str(exc),
                dest_mutated=dest_mutated,
                proof_state_uncertain=True,
                cause=exc,
            ) from exc
    except BaseException:
        try:
            os.unlink(tmp_proof, dir_fd=dir_fd)
        except OSError:
            pass
        raise

    # Step 4: Atomically replace proof_name (barrier_name is already durably on disk!)
    try:
        os.replace(tmp_proof, proof_name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
    except BaseException as exc:
        try:
            os.unlink(tmp_proof, dir_fd=dir_fd)
        except OSError:
            pass
        if isinstance(exc, OSError):
            raise AtomicWriteStageError(
                f"{stage_prefix}_PROOF_REPLACE_FAILED",
                str(exc),
                dest_mutated=dest_mutated,
                proof_state_uncertain=True,
                cause=exc,
            ) from exc
        raise

    # Step 5: Mandatory dir_fd fsync proving proof_name replacement is durable BEFORE removing barrier!
    try:
        os.fsync(dir_fd)
    except OSError as exc:
        raise AtomicWriteStageError(
            f"{stage_prefix}_PROOF_DIR_FSYNC_FAILED",
            str(exc),
            dest_mutated=dest_mutated,
            proof_state_uncertain=True,
            cause=exc,
        ) from exc

    # Step 6: Remove barrier & fsync dir_fd (proof_name is ALREADY durably synced by Step 5!)
    try:
        os.unlink(barrier_name, dir_fd=dir_fd)
    except OSError as exc:
        raise AtomicWriteStageError(
            f"{stage_prefix}_PROOF_BARRIER_CLEAR_FAILED",
            str(exc),
            dest_mutated=dest_mutated,
            proof_state_uncertain=True,
            cause=exc,
        ) from exc
    try:
        os.fsync(dir_fd)
    except OSError as exc:
        raise AtomicWriteStageError(
            f"{stage_prefix}_PROOF_DIR_FSYNC_FAILED",
            str(exc),
            dest_mutated=dest_mutated,
            proof_state_uncertain=True,
            cause=exc,
        ) from exc


def _commit_proof_atomically_windows(
    parent: Path,
    proof_path: Path,
    payload: bytes,
    *,
    dest_mutated: bool,
    stage_prefix: str = "POST_REPLACE",
) -> None:
    """
    Isolated-test-only Windows NTFS atomic proof commit (`R1K-EDA-PROOF-04`, v3.2.7):
    Uses temp file + `os.fsync(pfd)` (Win32 FlushFileBuffers) + `os.replace` (Win32 MoveFileExW
    MOVEFILE_REPLACE_EXISTING). ZERO in-place `ftruncate(0)`: if write, fsync, or replace fails,
    `tmp_pr` is unlinked and `proof_path` keeps its intact prior `PENDING_REPLACE_AND_DIR_FSYNC`
    record — NEVER leaving a trustable `DURABLY_COMMITTED` on disk.
    NOTE: Win32 MoveFileExW + file fsync is NOT equivalent to POSIX dir_fd fsync; Windows production
    remains unconditionally BLOCKED (rc=3).
    """
    if proof_path.is_symlink():
        raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {proof_path}")
    if is_hardlinked_file(proof_path):
        raise PermissionError(f"HARDLINK_WRITE_TARGET_PROHIBITED: {proof_path}")
    tmp_pr = parent / f".{proof_path.name}.halo_aux_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    try:
        pfd = os.open(str(tmp_pr), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o644)
    except OSError as exc:
        raise AtomicWriteStageError(
            f"{stage_prefix}_PROOF_TMP_WRITE_FAILED",
            str(exc),
            dest_mutated=dest_mutated,
            proof_state_uncertain=True,
            cause=exc,
        ) from exc
    try:
        _write_all_fd(pfd, payload)
    except BaseException as exc:
        try:
            os.close(pfd)
        except OSError:
            pass
        try:
            tmp_pr.unlink(missing_ok=True)
        except OSError:
            pass
        if isinstance(exc, OSError):
            raise AtomicWriteStageError(
                f"{stage_prefix}_PROOF_TMP_WRITE_FAILED",
                str(exc),
                dest_mutated=dest_mutated,
                proof_state_uncertain=True,
                cause=exc,
            ) from exc
        raise
    try:
        os.fsync(pfd)
    except BaseException as exc:
        try:
            os.close(pfd)
        except OSError:
            pass
        try:
            tmp_pr.unlink(missing_ok=True)
        except OSError:
            pass
        if isinstance(exc, OSError):
            raise AtomicWriteStageError(
                f"{stage_prefix}_PROOF_FILE_FSYNC_FAILED",
                str(exc),
                dest_mutated=dest_mutated,
                proof_state_uncertain=True,
                cause=exc,
            ) from exc
        raise
    os.close(pfd)
    try:
        os.replace(tmp_pr, proof_path)
    except BaseException as exc:
        try:
            tmp_pr.unlink(missing_ok=True)
        except OSError:
            pass
        if isinstance(exc, OSError):
            raise AtomicWriteStageError(
                f"{stage_prefix}_PROOF_REPLACE_FAILED",
                str(exc),
                dest_mutated=dest_mutated,
                proof_state_uncertain=True,
                cause=exc,
            ) from exc
        raise


def _atomic_write_bytes_no_follow(
    dest_path: Path,
    data: bytes,
    *,
    strict_dir_fsync: bool = False,
    track_durability_proof: bool = False,
) -> Dict[str, Any]:
    """
    Atomically writes `data` to `dest_path` using POSIX `dir_fd` + `O_DIRECTORY | O_NOFOLLOW` +
    `O_CREAT | O_EXCL | O_NOFOLLOW` + `os.replace(..., src_dir_fd, dst_dir_fd)` to prevent
    symlink/hardlink/directory-swap TOCTOU races between validation and write.

    When `track_durability_proof=True` (`R1I-EDA-DIRFSYNC-01` v3.2.6 + `R1K-EDA-PROOF-01..04` v3.2.7),
    enforces a crash-safe, barrier-guarded durability state machine backed by `<dest>.durability.json`
    and transient `<dest>.durability.committing` (ZERO destructive `ftruncate(0)`):
      - Stage 1a: temp data write + `os.fsync(data_fd)` (`PRE_REPLACE_FILE_FSYNC`).
      - Stage 1b: atomic `PENDING_REPLACE_AND_DIR_FSYNC` intent staging (`PRE_REPLACE_INTENT_FAILED`).
      - Stage 2: atomic `os.replace(tmp_data, dest)`:
          - On failure, verifies `dest` still holds `old_sha`, then atomically restores `prev_proof_raw`
            via temp + fsync + barrier + replace + dir_fsync.
          - If restore succeeds -> `PRE_REPLACE_REPLACE_FAILED` (`dest_mutated=False, proof_state_uncertain=False`).
          - If restore ALSO fails -> NEVER swallows OSError and NEVER truncates proof; preserves intact
            `PENDING_REPLACE_AND_DIR_FSYNC` (recording `prev_file_sha256=old_sha`) and raises
            `PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED` (`dest_mutated=False, proof_state_uncertain=True`).
      - Stage 3: mandatory `os.fsync(dir_fd)` (`POST_REPLACE_DIR_FSYNC_FAILED`).
      - Stage 4: atomic, barrier-guarded `DURABLY_COMMITTED` proof commit (`tmp_proof` write + file fsync +
        durable `.durability.committing` barrier + `os.replace` + `os.fsync(dir_fd)` + barrier unlink +
        `os.fsync(dir_fd)`). Any failure preserves recoverable state and NEVER leaves a trustable
        un-dir-fsynced `DURABLY_COMMITTED` proof.
    """
    dest_abs = Path(os.path.abspath(str(dest_path)))
    parent = dest_abs.parent
    parent.mkdir(parents=True, exist_ok=True)
    tmp_name = f".{dest_abs.name}.halo_aux_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    new_sha = sha256_bytes(data)
    proof_path = durability_proof_path_for(dest_abs)
    proof_name = proof_path.name
    barrier_path = durability_barrier_path_for(dest_abs)
    barrier_name = barrier_path.name
    commit_id = uuid.uuid4().hex

    if os.name == "posix":
        dir_fd = os.open(str(parent), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            pinned_dir = _dir_identity_from_fd(dir_fd)
            old_sha: Optional[str] = None
            old_bytes: Optional[int] = None
            old_inode: Optional[Tuple[int, int]] = None
            # Re-verify destination inside pinned dir_fd is not symlink or hardlink
            try:
                dst_st = os.lstat(dest_abs.name, dir_fd=dir_fd)
                if stat.S_ISLNK(dst_st.st_mode):
                    raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {dest_abs}")
                if stat.S_ISREG(dst_st.st_mode) and int(dst_st.st_nlink) > 1:
                    raise PermissionError(f"HARDLINK_WRITE_TARGET_PROHIBITED: {dest_abs}")
                if track_durability_proof:
                    old_inode = (int(dst_st.st_dev), int(dst_st.st_ino))
                    rfd = os.open(dest_abs.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dir_fd)
                    try:
                        chunks = []
                        while True:
                            ch = os.read(rfd, 65536)
                            if not ch:
                                break
                            chunks.append(ch)
                        old_raw = b"".join(chunks)
                    finally:
                        os.close(rfd)
                    old_sha = sha256_bytes(old_raw)
                    old_bytes = len(old_raw)
            except FileNotFoundError:
                pass

            prev_proof_raw: Optional[bytes] = None
            if track_durability_proof:
                _assert_not_symlink_or_hardlink_in_dir_fd(dir_fd, barrier_name, barrier_path)
                try:
                    pst = os.lstat(proof_name, dir_fd=dir_fd)
                    if stat.S_ISLNK(pst.st_mode):
                        raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {proof_path}")
                    if stat.S_ISREG(pst.st_mode) and int(pst.st_nlink) > 1:
                        raise PermissionError(f"HARDLINK_WRITE_TARGET_PROHIBITED: {proof_path}")
                    pfd_r = os.open(proof_name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dir_fd)
                    try:
                        pchunks = []
                        while True:
                            pch = os.read(pfd_r, 65536)
                            if not pch:
                                break
                            pchunks.append(pch)
                        prev_proof_raw = b"".join(pchunks)
                    finally:
                        os.close(pfd_r)
                except FileNotFoundError:
                    prev_proof_raw = None

            # Stage 1a: Stage temp payload + mandatory regular-file os.fsync(fd)
            fd = os.open(tmp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dir_fd)
            try:
                _write_all_fd(fd, data)
                os.fsync(fd)
            except BaseException as exc:
                try:
                    os.close(fd)
                except OSError:
                    pass
                try:
                    os.unlink(tmp_name, dir_fd=dir_fd)
                except OSError:
                    pass
                if track_durability_proof and isinstance(exc, OSError):
                    raise AtomicWriteStageError("PRE_REPLACE_FILE_FSYNC", str(exc), dest_mutated=False, cause=exc) from exc
                raise
            os.close(fd)

            # Verify parent directory identity did not change
            if _dir_identity_from_fd(dir_fd) != pinned_dir:
                try:
                    os.unlink(tmp_name, dir_fd=dir_fd)
                except OSError:
                    pass
                raise PermissionError(f"DIRECTORY_REPLACED_RACE_DETECTED: {parent}")

            # Stage 1b: Write durable PENDING_REPLACE_AND_DIR_FSYNC intent BEFORE os.replace(tmp_name, dest)
            if track_durability_proof:
                intent_doc = _build_durability_proof_doc(
                    target_basename=dest_abs.name,
                    phase="PENDING_REPLACE_AND_DIR_FSYNC",
                    prev_file_sha256=old_sha,
                    target_file_sha256=new_sha,
                    target_bytes=len(data),
                    file_fsync_confirmed=True,
                    dir_fsync_confirmed=False,
                    platform_dir_fsync_supported=True,
                    target_inode=None,
                    commit_id=commit_id,
                    proof_file_fsync_confirmed=True,
                    proof_dir_fsync_confirmed=False,
                )
                intent_bytes = (json.dumps(intent_doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
                try:
                    _stage_replace_proof_in_dir_fd(dir_fd, proof_name, intent_bytes)
                except BaseException as exc:
                    try:
                        os.unlink(tmp_name, dir_fd=dir_fd)
                    except OSError:
                        pass
                    if isinstance(exc, AtomicWriteStageError):
                        raise
                    if isinstance(exc, OSError):
                        raise AtomicWriteStageError("PRE_REPLACE_INTENT_FAILED", str(exc), dest_mutated=False, cause=exc) from exc
                    raise

            # Stage 2: Atomic os.replace(tmp_name -> dest_abs.name) inside pinned dir_fd
            try:
                os.replace(tmp_name, dest_abs.name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
            except BaseException as exc:
                try:
                    os.unlink(tmp_name, dir_fd=dir_fd)
                except OSError:
                    pass
                if track_durability_proof:
                    # Target was NOT replaced; restore previous DURABLY_COMMITTED proof ATOMICALLY (NO ftruncate(0)!)
                    # NEVER swallow restore/cleanup failures — preserve intact PENDING_REPLACE_AND_DIR_FSYNC and signal recovery!
                    try:
                        if old_sha is not None and prev_proof_raw is not None:
                            # Re-verify live dest bytes still match old_sha before restoring prior proof
                            rfd_chk = os.open(dest_abs.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dir_fd)
                            try:
                                chk_chunks = []
                                while True:
                                    cch = os.read(rfd_chk, 65536)
                                    if not cch:
                                        break
                                    chk_chunks.append(cch)
                                live_old_sha = sha256_bytes(b"".join(chk_chunks))
                            finally:
                                os.close(rfd_chk)
                            if live_old_sha != old_sha:
                                raise OSError(f"LIVE_TARGET_SHA_DRIFT_ON_ROLLBACK: expected={old_sha} actual={live_old_sha}")
                            restore_barrier_doc = _build_durability_proof_doc(
                                target_basename=dest_abs.name,
                                phase="PROOF_COMMIT_DIR_FSYNC_PENDING",
                                prev_file_sha256=old_sha,
                                target_file_sha256=old_sha,
                                target_bytes=int(old_bytes or 0),
                                file_fsync_confirmed=True,
                                dir_fsync_confirmed=False,
                                platform_dir_fsync_supported=True,
                                target_inode=old_inode,
                                commit_id=commit_id,
                                proof_file_fsync_confirmed=True,
                                proof_dir_fsync_confirmed=False,
                            )
                            restore_barrier_bytes = (
                                json.dumps(restore_barrier_doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
                            ).encode("utf-8")
                            _commit_proof_atomically_in_dir_fd(
                                dir_fd,
                                proof_name,
                                barrier_name,
                                proof_path,
                                barrier_path,
                                prev_proof_raw,
                                restore_barrier_bytes,
                                dest_mutated=False,
                                stage_prefix="PRE_REPLACE_CLEANUP",
                            )
                        elif old_sha is None:
                            try:
                                os.unlink(proof_name, dir_fd=dir_fd)
                            except FileNotFoundError:
                                pass
                            os.fsync(dir_fd)
                    except (AtomicWriteStageError, OSError) as restore_exc:
                        raise AtomicWriteStageError(
                            "PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED",
                            f"replace_failed={exc}; proof_restore_failed={restore_exc}",
                            dest_mutated=False,
                            proof_state_uncertain=True,
                            cause=restore_exc,
                        ) from restore_exc
                    if isinstance(exc, OSError):
                        raise AtomicWriteStageError(
                            "PRE_REPLACE_REPLACE_FAILED",
                            str(exc),
                            dest_mutated=False,
                            proof_state_uncertain=False,
                            cause=exc,
                        ) from exc
                raise

            # Stage 3: Mandatory directory os.fsync(dir_fd) (durably commits BOTH dest_abs.name AND proof_name!)
            if strict_dir_fsync or track_durability_proof:
                try:
                    os.fsync(dir_fd)
                except OSError as exc:
                    if track_durability_proof:
                        raise AtomicWriteStageError(
                            "POST_REPLACE_DIR_FSYNC_FAILED",
                            str(exc),
                            dest_mutated=True,
                            proof_state_uncertain=True,
                            cause=exc,
                        ) from exc
                    raise
            else:
                try:
                    os.fsync(dir_fd)
                except OSError:
                    pass

            # Stage 4: Atomic, barrier-guarded commit of DURABLY_COMMITTED proof (ZERO ftruncate(0)!)
            if track_durability_proof:
                new_st = os.lstat(dest_abs.name, dir_fd=dir_fd)
                new_inode = (int(new_st.st_dev), int(new_st.st_ino))
                committed_doc = _build_durability_proof_doc(
                    target_basename=dest_abs.name,
                    phase="DURABLY_COMMITTED",
                    prev_file_sha256=old_sha,
                    target_file_sha256=new_sha,
                    target_bytes=len(data),
                    file_fsync_confirmed=True,
                    dir_fsync_confirmed=True,
                    platform_dir_fsync_supported=True,
                    target_inode=new_inode,
                    commit_id=commit_id,
                    proof_file_fsync_confirmed=True,
                    proof_dir_fsync_confirmed=True,
                )
                committed_bytes = (json.dumps(committed_doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
                barrier_doc = _build_durability_proof_doc(
                    target_basename=dest_abs.name,
                    phase="PROOF_COMMIT_DIR_FSYNC_PENDING",
                    prev_file_sha256=old_sha,
                    target_file_sha256=new_sha,
                    target_bytes=len(data),
                    file_fsync_confirmed=True,
                    dir_fsync_confirmed=True,
                    platform_dir_fsync_supported=True,
                    target_inode=new_inode,
                    commit_id=commit_id,
                    proof_file_fsync_confirmed=True,
                    proof_dir_fsync_confirmed=False,
                )
                barrier_bytes = (json.dumps(barrier_doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
                _commit_proof_atomically_in_dir_fd(
                    dir_fd,
                    proof_name,
                    barrier_name,
                    proof_path,
                    barrier_path,
                    committed_bytes,
                    barrier_bytes,
                    dest_mutated=True,
                    stage_prefix="POST_REPLACE",
                )
                return committed_doc
            return {"phase": "WRITTEN", "target_file_sha256": new_sha, "target_bytes": len(data)}
        finally:
            os.close(dir_fd)
    else:
        if dest_abs.is_symlink():
            raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {dest_abs}")
        if is_hardlinked_file(dest_abs):
            raise PermissionError(f"HARDLINK_WRITE_TARGET_PROHIBITED: {dest_abs}")
        old_sha = sha256_file(dest_abs) if (track_durability_proof and dest_abs.exists()) else None
        prev_proof_raw = proof_path.read_bytes() if (track_durability_proof and proof_path.exists()) else None
        tmp_p = parent / tmp_name
        fd = os.open(str(tmp_p), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o644)
        try:
            _write_all_fd(fd, data)
            os.fsync(fd)
        except BaseException as exc:
            try:
                os.close(fd)
            except OSError:
                pass
            try:
                tmp_p.unlink(missing_ok=True)
            except OSError:
                pass
            if track_durability_proof and isinstance(exc, OSError):
                raise AtomicWriteStageError("PRE_REPLACE_FILE_FSYNC", str(exc), dest_mutated=False, cause=exc) from exc
            raise
        os.close(fd)

        if track_durability_proof:
            intent_doc = _build_durability_proof_doc(
                target_basename=dest_abs.name,
                phase="PENDING_REPLACE_AND_DIR_FSYNC",
                prev_file_sha256=old_sha,
                target_file_sha256=new_sha,
                target_bytes=len(data),
                file_fsync_confirmed=True,
                dir_fsync_confirmed=False,
                platform_dir_fsync_supported=False,
                commit_id=commit_id,
                proof_file_fsync_confirmed=True,
                proof_dir_fsync_confirmed=False,
            )
            intent_bytes = (json.dumps(intent_doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
            try:
                _commit_proof_atomically_windows(
                    parent, proof_path, intent_bytes, dest_mutated=False, stage_prefix="PRE_REPLACE_INTENT"
                )
            except BaseException as exc:
                try:
                    tmp_p.unlink(missing_ok=True)
                except OSError:
                    pass
                if isinstance(exc, OSError):
                    raise AtomicWriteStageError("PRE_REPLACE_INTENT_FAILED", str(exc), dest_mutated=False, cause=exc) from exc
                raise

        try:
            os.replace(tmp_p, dest_abs)
        except BaseException as exc:
            try:
                tmp_p.unlink(missing_ok=True)
            except OSError:
                pass
            if track_durability_proof:
                try:
                    if old_sha is not None and prev_proof_raw is not None:
                        if sha256_file(dest_abs) != old_sha:
                            raise OSError("LIVE_TARGET_SHA_DRIFT_ON_WINDOWS_ROLLBACK")
                        _commit_proof_atomically_windows(
                            parent,
                            proof_path,
                            prev_proof_raw,
                            dest_mutated=False,
                            stage_prefix="PRE_REPLACE_CLEANUP",
                        )
                    elif old_sha is None:
                        proof_path.unlink(missing_ok=True)
                except (AtomicWriteStageError, OSError) as restore_exc:
                    raise AtomicWriteStageError(
                        "PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED",
                        f"replace_failed={exc}; proof_restore_failed={restore_exc}",
                        dest_mutated=False,
                        proof_state_uncertain=True,
                        cause=restore_exc,
                    ) from restore_exc
                if isinstance(exc, OSError):
                    raise AtomicWriteStageError(
                        "PRE_REPLACE_REPLACE_FAILED",
                        str(exc),
                        dest_mutated=False,
                        proof_state_uncertain=False,
                        cause=exc,
                    ) from exc
            raise

        if track_durability_proof:
            # Windows isolated mode: atomic temp + fsync + replace (NEVER leaves DURABLY_COMMITTED on fsync EIO!)
            # Honestly marks platform_dir_fsync_supported=False; Windows production stays BLOCKED (rc=3)!
            committed_doc = _build_durability_proof_doc(
                target_basename=dest_abs.name,
                phase="DURABLY_COMMITTED",
                prev_file_sha256=old_sha,
                target_file_sha256=new_sha,
                target_bytes=len(data),
                file_fsync_confirmed=True,
                dir_fsync_confirmed=False,
                platform_dir_fsync_supported=False,
                commit_id=commit_id,
                proof_file_fsync_confirmed=True,
                proof_dir_fsync_confirmed=False,
            )
            committed_bytes = (json.dumps(committed_doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
            _commit_proof_atomically_windows(
                parent, proof_path, committed_bytes, dest_mutated=True, stage_prefix="POST_REPLACE"
            )
            return committed_doc
        return {"phase": "WRITTEN", "target_file_sha256": new_sha, "target_bytes": len(data)}


def _inspect_durability_proof(
    target_path: Path,
    raw_bytes: bytes,
    *,
    isolated_test_mode: bool = True,
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Inspects `<target_path>.durability.json` AND transient `<target_path>.durability.committing`
    barrier against `raw_bytes`.
    Returns `(is_durably_committed, state_code, parsed_doc_or_None)`.
    NEVER treats file readability, matching content, or an un-dir-fsynced `DURABLY_COMMITTED`
    proof (while `.durability.committing` barrier is present) as durability proof.
    """
    proof_p = durability_proof_path_for(target_path)
    barrier_p = durability_barrier_path_for(target_path)
    if proof_p.is_symlink() or barrier_p.is_symlink():
        return False, "PROOF_SYMLINK_FORBIDDEN", None
    if is_hardlinked_file(proof_p) or is_hardlinked_file(barrier_p):
        return False, "PROOF_HARDLINK_FORBIDDEN", None

    # Check Stage-4 barrier FIRST: if barrier exists, proof dir_fd fsync is UNCONFIRMED even if proof_p reads DURABLY_COMMITTED!
    if barrier_p.exists():
        try:
            braw = barrier_p.read_bytes()
            bdoc = json.loads(braw.decode("utf-8"))
        except Exception:
            return False, "PROOF_BARRIER_CORRUPT_OR_UNREADABLE", None
        if (
            not isinstance(bdoc, dict)
            or bdoc.get("schema") != DURABILITY_PROOF_SCHEMA
            or bdoc.get("schema_version") not in SUPPORTED_DURABILITY_PROOF_VERSIONS
            or bdoc.get("target_basename") != target_path.name
            or bdoc.get("phase") != "PROOF_COMMIT_DIR_FSYNC_PENDING"
        ):
            return False, "PROOF_BARRIER_INVALID_SCHEMA", None
        if proof_p.exists():
            try:
                pdoc_chk = json.loads(proof_p.read_bytes().decode("utf-8"))
                if not isinstance(pdoc_chk, dict) or pdoc_chk.get("schema") != DURABILITY_PROOF_SCHEMA:
                    return False, "PROOF_CORRUPT_OR_UNREADABLE", None
            except Exception:
                return False, "PROOF_CORRUPT_OR_UNREADABLE", None
        return False, "PROOF_COMMIT_DIR_FSYNC_PENDING", bdoc

    if not proof_p.exists():
        return False, "PROOF_MISSING", None
    try:
        praw = proof_p.read_bytes()
        doc = json.loads(praw.decode("utf-8"))
    except Exception:
        return False, "PROOF_CORRUPT_OR_UNREADABLE", None
    if (
        not isinstance(doc, dict)
        or doc.get("schema") != DURABILITY_PROOF_SCHEMA
        or doc.get("schema_version") not in SUPPORTED_DURABILITY_PROOF_VERSIONS
    ):
        return False, "PROOF_UNKNOWN_SCHEMA", None
    if doc.get("target_basename") != target_path.name:
        return False, "PROOF_BASENAME_MISMATCH", doc

    file_sha = sha256_bytes(raw_bytes)
    phase = doc.get("phase")
    if phase == "PENDING_REPLACE_AND_DIR_FSYNC":
        return False, "PENDING_REPLACE_AND_DIR_FSYNC", doc
    if phase == "PROOF_COMMIT_DIR_FSYNC_PENDING":
        return False, "PROOF_COMMIT_DIR_FSYNC_PENDING", doc
    if phase != "DURABLY_COMMITTED":
        return False, "PROOF_INVALID_PHASE", doc
    if doc.get("file_fsync_confirmed") is not True:
        return False, "PROOF_FILE_FSYNC_UNCONFIRMED", doc
    if doc.get("schema_version") == "1.1.0" and doc.get("proof_file_fsync_confirmed") is not True:
        return False, "PROOF_FILE_FSYNC_UNCONFIRMED", doc
    if str(doc.get("target_file_sha256") or "").lower() != file_sha.lower() or int(doc.get("target_bytes", -1)) != len(raw_bytes):
        return False, "PROOF_TARGET_HASH_MISMATCH", doc

    if os.name == "posix":
        if doc.get("platform_dir_fsync_supported") is not True or doc.get("dir_fsync_confirmed") is not True:
            return False, "PROOF_DIR_FSYNC_UNCONFIRMED", doc
        if doc.get("schema_version") == "1.1.0" and doc.get("proof_dir_fsync_confirmed") is not True:
            return False, "PROOF_DIR_FSYNC_UNCONFIRMED", doc
        return True, "DURABLY_COMMITTED", doc

    # Non-POSIX (Windows): production is blocked elsewhere; isolated mode requires explicit file-fsync proof
    if not isolated_test_mode:
        return False, "PLATFORM_DIR_FSYNC_UNSUPPORTED_PRODUCTION", doc
    if doc.get("isolated_windows_file_fsync_only") is True:
        return True, "DURABLY_COMMITTED_ISOLATED_WINDOWS_FILE_FSYNC_ONLY", doc
    return False, "PROOF_DIR_FSYNC_UNCONFIRMED", doc


def _complete_pending_durability_commit(
    target_path: Path,
    raw_bytes: bytes,
    *,
    prev_file_sha256: Optional[str],
    isolated_test_mode: bool,
) -> Dict[str, Any]:
    """
    Executes REAL persistence recovery under caller-held exclusive lock (`R1I-EDA-DIRFSYNC-01` /
    `R1K-EDA-PROOF-01..04`, v3.2.7):
      1. Re-verifies `target_path` inside pinned `dir_fd` matches `raw_bytes` (no symlink/hardlink/swap).
      2. Calls `os.fsync(file_fd)` on the live target file.
      3. Calls `os.fsync(dir_fd)` on the parent directory (mandatory on POSIX; production blocked on non-POSIX).
      4. ONLY AFTER BOTH succeed, atomically commits `DURABLY_COMMITTED` via `_commit_proof_atomically_in_dir_fd`
         (temp write + proof `os.fsync` + durable `.durability.committing` barrier + `os.replace` +
         `os.fsync(dir_fd)` + barrier unlink + `os.fsync(dir_fd)` — ZERO destructive `ftruncate(0)`!).
    """
    dest_abs = Path(os.path.abspath(str(target_path)))
    parent = dest_abs.parent
    proof_path = durability_proof_path_for(dest_abs)
    proof_name = proof_path.name
    barrier_path = durability_barrier_path_for(dest_abs)
    barrier_name = barrier_path.name
    file_sha = sha256_bytes(raw_bytes)
    commit_id = uuid.uuid4().hex

    if os.name == "posix":
        dir_fd = os.open(str(parent), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            dst_st = os.lstat(dest_abs.name, dir_fd=dir_fd)
            if stat.S_ISLNK(dst_st.st_mode):
                raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {dest_abs}")
            if stat.S_ISREG(dst_st.st_mode) and int(dst_st.st_nlink) > 1:
                raise PermissionError(f"HARDLINK_WRITE_TARGET_PROHIBITED: {dest_abs}")
            # Re-open target file without following symlinks, confirm bytes match & fsync file!
            tfd = os.open(dest_abs.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dir_fd)
            try:
                chunks = []
                while True:
                    ch = os.read(tfd, 65536)
                    if not ch:
                        break
                    chunks.append(ch)
                live_raw = b"".join(chunks)
                if sha256_bytes(live_raw) != file_sha:
                    raise AtomicWriteStageError("RECOVERY_CONCURRENT_MODIFICATION", "Target bytes drifted during durability recovery", dest_mutated=True)
                try:
                    os.fsync(tfd)
                except OSError as exc:
                    raise AtomicWriteStageError("POST_REPLACE_FILE_FSYNC_FAILED", str(exc), dest_mutated=True, cause=exc) from exc
            finally:
                os.close(tfd)

            _assert_not_symlink_or_hardlink_in_dir_fd(dir_fd, proof_name, proof_path)
            _assert_not_symlink_or_hardlink_in_dir_fd(dir_fd, barrier_name, barrier_path)

            # Mandatory directory os.fsync(dir_fd) proving durability of target_path directory entry!
            try:
                os.fsync(dir_fd)
            except OSError as exc:
                raise AtomicWriteStageError(
                    "POST_REPLACE_DIR_FSYNC_FAILED", str(exc), dest_mutated=True, proof_state_uncertain=True, cause=exc
                ) from exc

            new_inode = (int(dst_st.st_dev), int(dst_st.st_ino))
            committed_doc = _build_durability_proof_doc(
                target_basename=dest_abs.name,
                phase="DURABLY_COMMITTED",
                prev_file_sha256=prev_file_sha256,
                target_file_sha256=file_sha,
                target_bytes=len(raw_bytes),
                file_fsync_confirmed=True,
                dir_fsync_confirmed=True,
                platform_dir_fsync_supported=True,
                target_inode=new_inode,
                commit_id=commit_id,
                proof_file_fsync_confirmed=True,
                proof_dir_fsync_confirmed=True,
            )
            committed_bytes = (json.dumps(committed_doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
            barrier_doc = _build_durability_proof_doc(
                target_basename=dest_abs.name,
                phase="PROOF_COMMIT_DIR_FSYNC_PENDING",
                prev_file_sha256=prev_file_sha256,
                target_file_sha256=file_sha,
                target_bytes=len(raw_bytes),
                file_fsync_confirmed=True,
                dir_fsync_confirmed=True,
                platform_dir_fsync_supported=True,
                target_inode=new_inode,
                commit_id=commit_id,
                proof_file_fsync_confirmed=True,
                proof_dir_fsync_confirmed=False,
            )
            barrier_bytes = (json.dumps(barrier_doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
            _commit_proof_atomically_in_dir_fd(
                dir_fd,
                proof_name,
                barrier_name,
                proof_path,
                barrier_path,
                committed_bytes,
                barrier_bytes,
                dest_mutated=True,
                stage_prefix="POST_REPLACE",
            )
            return committed_doc
        finally:
            os.close(dir_fd)

    if not isolated_test_mode:
        raise AtomicWriteStageError("PLATFORM_DIR_FSYNC_UNSUPPORTED", "Production durability recovery requires POSIX dir_fd fsync", dest_mutated=True)
    # Isolated Windows recovery (atomic temp + fsync + replace; production blocked rc=3)
    # NOTE (Real Windows NTFS semantics): Win32 FlushFileBuffers() (invoked by os.fsync) requires
    # GENERIC_WRITE access ("r+b", non-truncating), whereas POSIX permits fsync() on O_RDONLY!
    with dest_abs.open("r+b") as tf:
        if sha256_bytes(tf.read()) != file_sha:
            raise AtomicWriteStageError("RECOVERY_CONCURRENT_MODIFICATION", "Target bytes drifted", dest_mutated=True)
        try:
            os.fsync(tf.fileno())
        except OSError as exc:
            raise AtomicWriteStageError("POST_REPLACE_FILE_FSYNC_FAILED", str(exc), dest_mutated=True, cause=exc) from exc
    committed_doc = _build_durability_proof_doc(
        target_basename=dest_abs.name,
        phase="DURABLY_COMMITTED",
        prev_file_sha256=prev_file_sha256,
        target_file_sha256=file_sha,
        target_bytes=len(raw_bytes),
        file_fsync_confirmed=True,
        dir_fsync_confirmed=False,
        platform_dir_fsync_supported=False,
        commit_id=commit_id,
        proof_file_fsync_confirmed=True,
        proof_dir_fsync_confirmed=False,
    )
    committed_bytes = (json.dumps(committed_doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    _commit_proof_atomically_windows(
        parent, proof_path, committed_bytes, dest_mutated=True, stage_prefix="POST_REPLACE"
    )
    return committed_doc


def safe_write_auxiliary_file(
    dest_path: Path,
    content: bytes | str,
    *,
    input_paths: Sequence[Optional[Path]] = (),
    isolated_test_mode: bool = False,
    purpose: str = "auxiliary_output",
) -> Path:
    """Validates auxiliary output path (`V320-PATH-02`) before creating dirs, then writes atomically."""
    ok, err, det = validate_auxiliary_output_path(
        dest_path, input_paths=input_paths, isolated_test_mode=isolated_test_mode, purpose=purpose, is_directory=False
    )
    if not ok:
        raise PermissionError(f"{err}: {json.dumps(det, ensure_ascii=False)}")
    raw = content.encode("utf-8") if isinstance(content, str) else content
    _atomic_write_bytes_no_follow(dest_path, raw)
    return dest_path


def canonical_fs_path_key(target_path: Path) -> Tuple[str, bool]:
    """
    Computes canonical filesystem path key using real OS symlink resolution and real FS case semantics.
    Never relies on filenames or prefixes for authorization; normalizes case on case-insensitive FS
    (Windows NTFS, WSL2 DrvFs 9p) while preserving exact byte case on POSIX ext4.
    """
    real_s = os.path.realpath(os.path.abspath(str(target_path)))
    ci = is_path_on_case_insensitive_fs(Path(real_s))
    norm_s = real_s.replace("\\", "/")
    if len(norm_s) > 1 and not (len(norm_s) == 3 and norm_s[1:3] == ":/"):
        norm_s = norm_s.rstrip("/")
    if ci:
        norm_s = norm_s.casefold()
    return norm_s, ci


def canonical_fs_path_sha256(target_path: Path) -> str:
    key, _ = canonical_fs_path_key(target_path)
    return sha256_bytes(key.encode("utf-8"))


def _is_broad_system_root(p: Path) -> bool:
    """Rejects overly broad OS/mount roots so output-root bindings must name a specific workspace."""
    key, _ = canonical_fs_path_key(p)
    tmp_key, _ = canonical_fs_path_key(Path(tempfile.gettempdir()))
    broad = {
        "/", "/tmp", "/var", "/var/tmp", "/srv", "/srv/zyd-halo",
        "/etc", "/home", "/root", "/mnt", "/mnt/c", "/mnt/d", tmp_key,
    }
    if key in broad:
        return True
    if len(key) == 3 and key[1:3] == ":/":
        return True
    if key.startswith("/mnt/") and key.count("/") <= 2:
        return True
    return False


def classify_governed_path_domain(target_path: Path) -> str:
    """
    Strictly partitions filesystem locations into mutually exclusive governed domains
    WITHOUT inspecting filenames or filename prefixes (`GAP-V322-M04-01`):
      - `CONTROL_PLANE_FORBIDDEN`: `/etc/zyd-halo` or `/var/lib/zyd-halo`
      - `CONFLICTING_TEMP_WORKTREE_FORBIDDEN`: Git repo/worktree or formal mirror inside tempdir
      - `FORMAL_RELEASE_DOMAIN`: formal protected paths, Git worktrees/repos, `/srv/zyd-halo/ro/*`, `/srv/zyd-halo/formal*`
      - `NON_FORMAL_TEST_DOMAIN`: isolated sandboxes & `/srv/zyd-halo/controlled-test-workspace` outside all formal/repo trees
    """
    try:
        lex_abs = Path(os.path.abspath(str(target_path)))
        real_abs = Path(os.path.realpath(str(target_path)))
    except OSError:
        return "CONTROL_PLANE_FORBIDDEN"

    key_real, ci = canonical_fs_path_key(real_abs)
    for cp_prefix in ("/etc/zyd-halo", "/var/lib/zyd-halo"):
        if key_real == cp_prefix or key_real.startswith(cp_prefix + "/"):
            return "CONTROL_PLANE_FORBIDDEN"

    tmp_roots = [Path(tempfile.gettempdir()).resolve()]
    if os.name == "posix":
        for extra_t in (Path("/tmp"), Path("/var/tmp"), Path("/srv/zyd-halo/controlled-test-workspace")):
            if extra_t not in tmp_roots:
                tmp_roots.append(extra_t)
    in_temp_or_test_ws = any(
        _is_relative_to_fs(real_abs, tr, case_insensitive=ci)[0] or _is_relative_to_fs(lex_abs, tr, case_insensitive=ci)[0]
        for tr in tmp_roots
    )

    is_formal = is_formal_protected_path(target_path)
    has_wt = (find_enclosing_worktree_root(lex_abs) is not None) or (find_enclosing_worktree_root(real_abs) is not None)
    in_srv_formal = (
        key_real == "/srv/zyd-halo/ro"
        or key_real.startswith("/srv/zyd-halo/ro/")
        or key_real == "/srv/zyd-halo/formal"
        or key_real.startswith("/srv/zyd-halo/formal/")
        or key_real.startswith("/srv/zyd-halo/formal-")
    )

    if is_formal or has_wt or in_srv_formal:
        if in_temp_or_test_ws:
            return "CONFLICTING_TEMP_WORKTREE_FORBIDDEN"
        return "FORMAL_RELEASE_DOMAIN"

    return "NON_FORMAL_TEST_DOMAIN"


def verify_output_path_against_binding(
    output_path: Optional[Path],
    target_binding: Dict[str, Any],
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Verifies signed output path binding (`canonical_output_path_sha256` and/or `allowed_output_root_sha256`).
    Ensures an authorization signed for one path/workspace cannot write to another path.
    """
    exact_sha = target_binding.get("canonical_output_path_sha256")
    root_sha = target_binding.get("allowed_output_root_sha256")
    has_exact = exact_sha is not None
    has_root = root_sha is not None
    if not has_exact and not has_root:
        return False, "AUTH_MISSING_OUTPUT_PATH_BINDING", {
            "detail": "target_binding must include signed allowed_output_root_sha256 and/or canonical_output_path_sha256."
        }
    if has_exact and not is_valid_sha256(exact_sha):
        return False, "AUTH_INVALID_OUTPUT_PATH_SHA256", {"canonical_output_path_sha256": exact_sha}
    if has_root and not is_valid_sha256(root_sha):
        return False, "AUTH_INVALID_OUTPUT_PATH_SHA256", {"allowed_output_root_sha256": root_sha}

    if output_path is None:
        return True, None, {"dry_run_no_output_path": True}

    real_out = Path(os.path.realpath(os.path.abspath(str(output_path))))
    out_sha = canonical_fs_path_sha256(real_out)
    if has_exact and out_sha.lower() != str(exact_sha).lower():
        return False, "AUTH_OUTPUT_PATH_BINDING_MISMATCH", {
            "expected_canonical_output_path_sha256": exact_sha,
            "actual_canonical_output_path_sha256": out_sha,
            "output_path": str(output_path),
        }

    if has_root:
        ci = is_path_on_case_insensitive_fs(real_out)
        matched_anc: Optional[Path] = None
        cur = real_out.parent
        visited: Set[str] = set()
        while str(cur) not in visited:
            visited.add(str(cur))
            if _is_broad_system_root(cur):
                break
            if canonical_fs_path_sha256(cur).lower() == str(root_sha).lower():
                if _is_relative_to_fs(real_out, cur, case_insensitive=ci)[0]:
                    matched_anc = cur
                    break
            if cur.parent == cur:
                break
            cur = cur.parent
        if matched_anc is None:
            return False, "AUTH_OUTPUT_PATH_BINDING_MISMATCH", {
                "expected_allowed_output_root_sha256": root_sha,
                "actual_output_parent_sha256": canonical_fs_path_sha256(real_out.parent),
                "output_path": str(output_path),
            }

    return True, None, {"output_path_sha256": out_sha}


def validate_replay_ledger_path(
    ledger_path: Path,
    *,
    input_paths: Sequence[Optional[Path]] = (),
    isolated_test_mode: bool = False,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Validates replay ledger path against formal overwrite, symlinks, hardlinks, and non-ledger config clobber.
    Corrupt JSON, 0-byte files, and unknown ledger schemas are passed cleanly to `ReplayLedger.validate_and_load()`
    (which ALWAYS fails closed without modifying a single byte), while existing unrelated non-ledger JSON files
    without a `schema` or `consumed` key fail closed as `REPLAY_LEDGER_NON_LEDGER_FILE_OVERWRITE_FORBIDDEN`.
    """
    ok, err, det = validate_auxiliary_output_path(
        ledger_path, input_paths=input_paths, isolated_test_mode=isolated_test_mode, purpose="replay_ledger"
    )
    if not ok:
        return False, err, det
    if ledger_path.exists():
        try:
            raw = ledger_path.read_bytes()
        except OSError:
            return True, None, det
        if raw.strip():
            try:
                obj = json.loads(raw.decode("utf-8"))
            except Exception:
                # Defer to ReplayLedger.validate_and_load() -> REPLAY_LEDGER_CORRUPT_JSON (fail closed, 0-byte drift)
                return True, None, det
            if isinstance(obj, dict) and ("schema" not in obj and "consumed" not in obj):
                return False, "REPLAY_LEDGER_NON_LEDGER_FILE_OVERWRITE_FORBIDDEN", {
                    "path": str(ledger_path),
                    "detail": "Refusing to overwrite an existing non-ledger JSON file as a replay ledger.",
                }
    return True, None, det


def validate_governed_write_target(
    target_path: Path,
    *,
    isolated_test_mode: bool,
    role: str = "target",
    control_inputs: Sequence[Optional[Path]] = (),
    expected_target_class: Optional[str] = None,
    require_target_class: bool = True,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Validates a governed hardware target/output path (`GAP-V322-M04-01`):
      - Rejects symlinks, hardlinks, control-input collisions, and sandbox escapes.
      - Enforces strict mutual exclusion between `CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` and `FORMAL_SNAP1`.
      - Fails closed in PRODUCTION mode whenever `expected_target_class` is missing or unknown.
    """
    try:
        lex_abs = Path(os.path.abspath(str(target_path)))
        real_abs = Path(os.path.realpath(str(target_path)))
    except OSError as exc:
        return False, "INVALID_TARGET_PATH", {"path": str(target_path), "role": role, "error": str(exc)}

    inaccessible_comp: Optional[Path] = None
    if isolated_test_mode:
        if expected_target_class is not None and expected_target_class != TARGET_CLASS_CONTROLLED_TEST:
            return False, "FORMAL_TARGET_CLASS_FORBIDDEN_IN_ISOLATED_TEST_MODE", {
                "path": str(target_path), "target_class": expected_target_class, "role": role
            }
        ok_iso, err_iso, det_iso = validate_isolated_sandbox_path(target_path)
        if not ok_iso:
            return False, err_iso, {**det_iso, "role": role}
    else:
        if (require_target_class or expected_target_class is not None) and expected_target_class not in SUPPORTED_TARGET_CLASSES:
            return False, "UNKNOWN_OR_MISSING_TARGET_CLASS", {
                "path": str(target_path),
                "expected_target_class": expected_target_class,
                "supported_target_classes": sorted(SUPPORTED_TARGET_CLASSES),
                "role": role,
            }
        tmp_root = Path(tempfile.gettempdir()).resolve()
        stop_at = tmp_root if str(lex_abs).startswith(str(tmp_root)) else None
        sym, inaccessible_comp = _inspect_symlink_and_access(lex_abs, stop_at=stop_at)
        if sym is not None:
            return False, "SYMLINK_WRITE_TARGET_PROHIBITED", {
                "path": str(target_path), "symlink_component": str(sym), "role": role
            }
        if is_hardlinked_file(lex_abs) or is_hardlinked_file(real_abs):
            return False, "HARDLINK_WRITE_TARGET_PROHIBITED", {"path": str(target_path), "role": role}

    # Ensure output PCB/SCH never collides with control manifests/patches/ledgers/QA credentials
    c_paths, c_inos = _expand_protected_inputs(control_inputs)
    ci_t = is_path_on_case_insensitive_fs(lex_abs) or is_path_on_case_insensitive_fs(real_abs)
    if ci_t:
        c_paths_ci = {p.lower() for p in c_paths}
        if str(lex_abs).lower() in c_paths_ci or str(real_abs).lower() in c_paths_ci:
            return False, "OUTPUT_COLLIDES_WITH_CONTROL_INPUT", {"path": str(target_path), "role": role}
    elif str(lex_abs) in c_paths or str(real_abs) in c_paths:
        return False, "OUTPUT_COLLIDES_WITH_CONTROL_INPUT", {"path": str(target_path), "role": role}
    t_ino = _file_identity(lex_abs)
    if t_ino is not None and t_ino in c_inos:
        return False, "OUTPUT_COLLIDES_WITH_CONTROL_INPUT", {"path": str(target_path), "role": role, "inode_collision": True}

    domain = classify_governed_path_domain(target_path)
    if domain in ("CONTROL_PLANE_FORBIDDEN", "CONFLICTING_TEMP_WORKTREE_FORBIDDEN"):
        return False, "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION", {
            "path": str(target_path), "resolved": str(real_abs), "path_domain": domain, "role": role
        }

    if require_target_class or expected_target_class is not None:
        if expected_target_class not in SUPPORTED_TARGET_CLASSES:
            return False, "UNKNOWN_OR_MISSING_TARGET_CLASS", {
                "path": str(target_path),
                "expected_target_class": expected_target_class,
                "supported_target_classes": sorted(SUPPORTED_TARGET_CLASSES),
                "role": role,
            }
        if expected_target_class == TARGET_CLASS_CONTROLLED_TEST and domain != "NON_FORMAL_TEST_DOMAIN":
            return False, "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION", {
                "path": str(target_path),
                "resolved": str(real_abs),
                "target_class": expected_target_class,
                "actual_path_domain": domain,
                "required_path_domain": "NON_FORMAL_TEST_DOMAIN",
                "role": role,
            }
        if expected_target_class == TARGET_CLASS_FORMAL_SNAP1:
            if domain != "FORMAL_RELEASE_DOMAIN":
                return False, "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION", {
                    "path": str(target_path),
                    "resolved": str(real_abs),
                    "target_class": expected_target_class,
                    "actual_path_domain": domain,
                    "required_path_domain": "FORMAL_RELEASE_DOMAIN",
                    "role": role,
                }
            key_r, _ = canonical_fs_path_key(real_abs)
            if role in ("output", "governed_output") and (key_r == "/srv/zyd-halo/ro" or key_r.startswith("/srv/zyd-halo/ro/")):
                return False, "FORMAL_OUTPUT_ON_READONLY_BASELINE_FORBIDDEN", {
                    "path": str(target_path), "resolved": str(real_abs), "role": role
                }

    if inaccessible_comp is not None:
        return False, "TARGET_PATH_PERMISSION_DENIED", {
            "path": str(target_path),
            "inaccessible_component": str(inaccessible_comp),
            "path_domain": domain,
            "role": role,
        }

    return True, None, {
        "resolved": str(real_abs),
        "role": role,
        "path_domain": domain,
        "target_class": expected_target_class,
    }


def _detect_linux_mount_fstype(path: Path) -> Optional[str]:
    """Reads `/proc/mounts` on Linux to detect filesystem type for `path` (e.g. ext4 vs 9p/drvfs)."""
    return _detect_linux_mount_info(path)[0]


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


def _probe_pcbnew_version() -> str:
    try:
        import pcbnew  # type: ignore
        return str(pcbnew.Version())
    except Exception:
        return "UNAVAILABLE"


def compute_runtime_executor_digests() -> Dict[str, Any]:
    """
    Computes deterministic live SHA-256 digests over ALL governed runtime executor Python modules
    and runtime dependency versions (`DEC-09`: binds QA credentials to actual code + dependencies,
    never merely a version string).
    """
    eda_root = Path(__file__).resolve().parents[2]
    module_hashes: Dict[str, str] = {}
    missing: List[str] = []
    for rel in GOVERNED_EXECUTOR_MODULE_RELPATHS:
        fp = eda_root / rel
        if not fp.exists() or not fp.is_file():
            missing.append(f"engineering/eda/{rel}")
            continue
        module_hashes[f"engineering/eda/{rel}"] = sha256_bytes(fp.read_bytes())
    if missing:
        raise RuntimeError(f"MISSING_GOVERNED_EXECUTOR_MODULES: {missing}")
    code_bundle_sha = sha256_bytes(canonical_json_bytes(module_hashes))
    dep_manifest = {
        "engine_version": ENGINE_VERSION,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "cryptography_version": str(getattr(cryptography, "__version__", "unknown")),
        "pcbnew_version": _probe_pcbnew_version(),
    }
    dep_sha = sha256_bytes(canonical_json_bytes(dep_manifest))
    return {
        "engine_version": ENGINE_VERSION,
        "executor_code_bundle_sha256": code_bundle_sha,
        "dependency_fingerprint_sha256": dep_sha,
        "module_sha256": module_hashes,
        "dependency_manifest": dep_manifest,
    }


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
            st = root_path.lstat()
            parent_st = root_path.parent.lstat()
            if stat.S_ISREG(st.st_mode) and int(st.st_nlink) > 1:
                return None, "PRODUCTION_TRUST_ROOT_HARDLINK_FORBIDDEN", EXIT_BLOCKED, {
                    "path": str(root_path), "nlink": int(st.st_nlink)
                }
            fstype = _detect_linux_mount_fstype(root_path)
            if fstype in UNSUPPORTED_TRUST_ROOT_FS_TYPES or str(res_p).startswith("/mnt/"):
                return None, "PRODUCTION_TRUST_ROOT_UNSUPPORTED_FS", EXIT_BLOCKED, {
                    "path": str(root_path), "fstype": fstype,
                    "detail": "Production trust root must reside on native POSIX filesystem, not DrvFs/9p/NTFS.",
                }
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
            if tp is None:
                continue
            ok_sb, err_sb, det_sb = validate_isolated_sandbox_path(tp)
            if not ok_sb:
                return None, err_sb or "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET", EXIT_FAIL, det_sb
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
        # DEC-09: master_trust_root accepts ONLY 00_MASTER / CENTRAL_SECURITY_ADMIN in ALL modes (01_QA strictly separated!)
        allowed_root_roles = ALLOWED_SIGNER_ROLES
        if not kid or role not in allowed_root_roles:
            return None, "TRUST_ROOT_INVALID_KEY_METADATA", EXIT_FAIL, {"key_id": kid, "signer_role": role}
        if not isolated_test_mode:
            if not prod_ok or kid.upper().startswith("TEST"):
                return None, "TEST_KEY_REJECTED_IN_PRODUCTION", EXIT_BLOCKED, {"key_id": kid}
        else:
            if prod_ok or not kid.startswith("TEST-ISOLATED-"):
                return None, "PRODUCTION_KEY_FORBIDDEN_IN_ISOLATED_TEST", EXIT_FAIL, {"key_id": kid}
        if kid in keys_map:
            return None, "TRUST_ROOT_DUPLICATE_KEY_ID", EXIT_FAIL, {"key_id": kid}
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


def verify_dual_trust_root_disjointness(
    master_trust_root: TrustRootContext,
    qa_trust_root: TrustRootContext,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Enforces DEC-09 strict cryptographic & role separation between `master_trust_root.json`
    (`00_MASTER`/`CENTRAL_SECURITY_ADMIN`) and `qa_trust_root.json` (`01_QA`):
      - Rejects identical files or OS inode aliases.
      - Rejects mixed production/isolated execution modes.
      - Rejects ANY role leakage across roots.
      - Rejects ANY shared `key_id` OR shared 32-byte Ed25519 public key entity (`public_key_sha256`).
    """
    m_p = Path(master_trust_root.trust_root_path)
    q_p = Path(qa_trust_root.trust_root_path)
    if _same_fs_path(m_p, q_p):
        return False, "MASTER_AND_QA_TRUST_ROOT_SAME_FILE_FORBIDDEN", {
            "master_trust_root": str(m_p), "qa_trust_root": str(q_p)
        }
    m_ino = _file_identity(m_p)
    q_ino = _file_identity(q_p)
    if m_ino is not None and q_ino is not None and m_ino == q_ino:
        return False, "MASTER_AND_QA_TRUST_ROOT_SAME_FILE_FORBIDDEN", {"inode_collision": True}
    if master_trust_root.is_production != qa_trust_root.is_production:
        return False, "TRUST_ROOT_EXECUTION_MODE_MISMATCH", {
            "master_is_production": master_trust_root.is_production,
            "qa_is_production": qa_trust_root.is_production,
        }
    if any(k.signer_role not in ALLOWED_SIGNER_ROLES for k in master_trust_root.keys.values()):
        return False, "DUAL_TRUST_ROOT_ROLE_SEPARATION_VIOLATION", {"root": "master_trust_root"}
    if any(k.signer_role not in REQUIRED_QA_SIGNER_ROLES for k in qa_trust_root.keys.values()):
        return False, "DUAL_TRUST_ROOT_ROLE_SEPARATION_VIOLATION", {"root": "qa_trust_root"}

    overlap_kids = sorted(set(master_trust_root.keys.keys()) & set(qa_trust_root.keys.keys()))
    if overlap_kids:
        return False, "DUAL_TRUST_ROOT_KEY_ID_REUSE_FORBIDDEN", {"overlapping_key_ids": overlap_kids}

    m_pubs = {k.public_key_sha256 for k in master_trust_root.keys.values()}
    q_pubs = {k.public_key_sha256 for k in qa_trust_root.keys.values()}
    overlap_pubs = sorted(m_pubs & q_pubs)
    if overlap_pubs:
        return False, "DUAL_TRUST_ROOT_PUBLIC_KEY_REUSE_FORBIDDEN", {
            "overlapping_public_key_sha256": overlap_pubs,
            "detail": "DEC-09 prohibits reusing the same Ed25519 public key entity across MASTER and 01_QA trust roots.",
        }
    return True, None, {
        "master_trust_root_sha256": master_trust_root.trust_root_sha256,
        "qa_trust_root_sha256": qa_trust_root.trust_root_sha256,
        "disjoint_verified": True,
    }


def load_pinned_qa_trust_root(
    isolated_test_mode: bool = False,
    isolated_test_qa_trust_root: Optional[Path] = None,
    master_trust_root: Optional[TrustRootContext] = None,
    target_paths_to_guard: Sequence[Path] = (),
) -> Tuple[Optional[TrustRootContext], Optional[str], int, Dict[str, Any]]:
    """
    Loads and strictly validates the independent `01_QA` trust root (`DEC-09`):
      - Production candidate path: `/etc/zyd-halo/trust_root/qa_trust_root.json`
        (root:root, strict 0444 read-only, single link `nlink=1`, non-symlink, native POSIX FS,
        non-writable by executor, no env/CLI override). Fails closed `EXIT_BLOCKED (3)` if undeployed.
      - Accepts ONLY `signer_role == "01_QA"` keys; rejects MASTER/CENTRAL_SECURITY_ADMIN keys.
      - When `master_trust_root` is provided, enforces `verify_dual_trust_root_disjointness()`.
    """
    bad_env = [k for k in FORBIDDEN_OVERRIDE_ENV_VARS if os.environ.get(k)]
    if bad_env:
        return None, "TRUST_ROOT_ENV_OVERRIDE_PROHIBITED", EXIT_FAIL, {
            "forbidden_env_vars_set": bad_env,
            "detail": "Environment variables may never override or weaken HALO trust root verification.",
        }

    if not isolated_test_mode:
        if isolated_test_qa_trust_root is not None:
            return None, "TEST_QA_TRUST_ROOT_FORBIDDEN_IN_PRODUCTION", EXIT_FAIL, {
                "detail": "--isolated-test-qa-trust-root cannot be supplied without explicit --isolated-test-mode."
            }
        root_path = PRODUCTION_QA_TRUST_ROOT_PATH
        if not root_path.exists():
            return None, "PRODUCTION_QA_TRUST_ROOT_UNDEPLOYED", EXIT_BLOCKED, {
                "expected_production_qa_trust_root": str(root_path),
                "production_qa_trust_root_deployed": False,
                "detail": (
                    "Independent 01_QA production trust root is not deployed at OS-protected path "
                    f"{root_path}. Per DEC-09, production QA verification fails closed (BLOCKED) pending "
                    "offline key ceremony, OOB fingerprint confirmation, and approved Stage 2 deployment."
                ),
            }
        if root_path.is_symlink():
            return None, "PRODUCTION_QA_TRUST_ROOT_SYMLINK_FORBIDDEN", EXIT_BLOCKED, {"path": str(root_path)}
        try:
            res_p = root_path.resolve(strict=True)
            res_p.relative_to(PRODUCTION_TRUST_ROOT_DIR.resolve())
        except Exception:
            return None, "PRODUCTION_QA_TRUST_ROOT_PATH_ESCAPE", EXIT_BLOCKED, {"path": str(root_path)}

        if os.name == "posix":
            st = root_path.lstat()
            parent_st = root_path.parent.lstat()
            if stat.S_ISREG(st.st_mode) and int(st.st_nlink) > 1:
                return None, "PRODUCTION_QA_TRUST_ROOT_HARDLINK_FORBIDDEN", EXIT_BLOCKED, {
                    "path": str(root_path), "nlink": int(st.st_nlink)
                }
            fstype = _detect_linux_mount_fstype(root_path)
            if fstype in UNSUPPORTED_TRUST_ROOT_FS_TYPES or str(res_p).startswith("/mnt/"):
                return None, "PRODUCTION_QA_TRUST_ROOT_UNSUPPORTED_FS", EXIT_BLOCKED, {
                    "path": str(root_path), "fstype": fstype,
                    "detail": "Production QA trust root must reside on native POSIX filesystem, not DrvFs/9p/NTFS.",
                }
            if st.st_uid != 0 or st.st_gid != 0 or parent_st.st_uid != 0:
                return None, "PRODUCTION_QA_TRUST_ROOT_NOT_ADMIN_OWNED", EXIT_BLOCKED, {
                    "file_uid": st.st_uid, "file_gid": st.st_gid, "dir_uid": parent_st.st_uid, "required_uid_gid": [0, 0]
                }
            if (st.st_mode & 0o777) != 0o444 or (parent_st.st_mode & (stat.S_IWGRP | stat.S_IWOTH)) != 0:
                return None, "PRODUCTION_QA_TRUST_ROOT_WRITABLE_PERMISSIONS", EXIT_BLOCKED, {
                    "file_mode": oct(st.st_mode & 0o777), "required_file_mode": "0o444",
                    "dir_mode": oct(parent_st.st_mode & 0o777),
                }
            if os.geteuid() != 0 and (os.access(root_path, os.W_OK) or os.access(root_path.parent, os.W_OK)):
                return None, "PRODUCTION_QA_TRUST_ROOT_WRITABLE_BY_EXECUTOR", EXIT_BLOCKED, {"path": str(root_path)}
        else:
            return None, "PRODUCTION_QA_TRUST_ROOT_UNSUPPORTED_OS", EXIT_BLOCKED, {
                "os_name": os.name,
                "detail": "Production QA trust root custody requires POSIX root-owned 0444 filesystem.",
            }
    else:
        if isolated_test_qa_trust_root is None:
            return None, "MISSING_ISOLATED_TEST_QA_TRUST_ROOT", EXIT_FAIL, {
                "detail": "Verifying QA credentials in --isolated-test-mode requires explicit --isolated-test-qa-trust-root <path>."
            }
        if not isolated_test_qa_trust_root.exists():
            return None, "ISOLATED_TEST_QA_TRUST_ROOT_NOT_FOUND", EXIT_FAIL, {"path": str(isolated_test_qa_trust_root)}
        ok_qr_sb, err_qr_sb, det_qr_sb = validate_isolated_sandbox_path(isolated_test_qa_trust_root)
        if not ok_qr_sb:
            return None, err_qr_sb or "ISOLATED_TEST_QA_TRUST_ROOT_PATH_REJECTED", EXIT_FAIL, det_qr_sb
        for tp in target_paths_to_guard:
            if tp is None:
                continue
            ok_sb, err_sb, det_sb = validate_isolated_sandbox_path(tp)
            if not ok_sb:
                return None, err_sb or "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET", EXIT_FAIL, det_sb
        root_path = isolated_test_qa_trust_root

    try:
        raw_bytes = root_path.read_bytes()
        root_sha = sha256_bytes(raw_bytes)
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        return None, "INVALID_QA_TRUST_ROOT_JSON", EXIT_BLOCKED if not isolated_test_mode else EXIT_FAIL, {"error": str(exc)}

    if (
        not isinstance(data, dict)
        or data.get("schema") not in SUPPORTED_QA_TRUST_ROOT_SCHEMAS
        or data.get("schema_version") not in SUPPORTED_QA_TRUST_ROOT_VERSIONS
    ):
        return None, "UNSUPPORTED_QA_TRUST_ROOT_SCHEMA", EXIT_FAIL, {
            "actual_schema": data.get("schema") if isinstance(data, dict) else None,
            "actual_version": data.get("schema_version") if isinstance(data, dict) else None,
        }

    root_purpose = str(data.get("root_purpose") or "")
    if not isolated_test_mode:
        if root_purpose != "PRODUCTION_QA_TRUST_ROOT" or data.get("deployment_status") != "DEPLOYED":
            return None, "PRODUCTION_QA_TRUST_ROOT_INVALID_PURPOSE", EXIT_BLOCKED, {
                "root_purpose": root_purpose, "deployment_status": data.get("deployment_status")
            }
    else:
        if root_purpose != "ISOLATED_TEST_QA_ONLY_NOT_PRODUCTION":
            return None, "ISOLATED_TEST_QA_TRUST_ROOT_INVALID_PURPOSE", EXIT_FAIL, {
                "expected": "ISOLATED_TEST_QA_ONLY_NOT_PRODUCTION", "actual": root_purpose
            }

    raw_keys = data.get("keys")
    if not isinstance(raw_keys, list) or not raw_keys:
        return None, "QA_TRUST_ROOT_NO_KEYS", EXIT_BLOCKED if not isolated_test_mode else EXIT_FAIL, {}

    keys_map: Dict[str, TrustedKeyEntry] = {}
    seen_pub_shas: Set[str] = set()
    revoked: Set[str] = {str(k) for k in data.get("revoked_key_ids", []) if isinstance(k, str)}
    for ent in raw_keys:
        if not isinstance(ent, dict):
            return None, "QA_TRUST_ROOT_MALFORMED_KEY", EXIT_FAIL, {}
        kid = str(ent.get("key_id") or "").strip()
        role = str(ent.get("signer_role") or "").strip()
        prod_ok = bool(ent.get("production_allowed", False))
        if not kid or role not in REQUIRED_QA_SIGNER_ROLES:
            return None, "QA_TRUST_ROOT_INVALID_SIGNER_ROLE", EXIT_FAIL, {
                "key_id": kid, "signer_role": role, "allowed_roles": sorted(REQUIRED_QA_SIGNER_ROLES)
            }
        if not isolated_test_mode:
            if not prod_ok or kid.upper().startswith("TEST"):
                return None, "TEST_KEY_REJECTED_IN_PRODUCTION", EXIT_BLOCKED, {"key_id": kid}
        else:
            if prod_ok or not kid.startswith("TEST-ISOLATED-QA"):
                return None, "PRODUCTION_KEY_FORBIDDEN_IN_ISOLATED_TEST", EXIT_FAIL, {"key_id": kid}
        if kid in keys_map:
            return None, "QA_TRUST_ROOT_DUPLICATE_KEY_ID", EXIT_FAIL, {"key_id": kid}
        try:
            pub, pub_sha = _load_ed25519_pubkey(ent)
        except Exception as exc:
            return None, "QA_TRUST_ROOT_INVALID_PUBLIC_KEY", EXIT_FAIL, {"key_id": kid, "error": str(exc)}
        if pub_sha in seen_pub_shas:
            return None, "QA_TRUST_ROOT_DUPLICATE_PUBLIC_KEY", EXIT_FAIL, {"key_id": kid}
        seen_pub_shas.add(pub_sha)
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

    qa_ctx = TrustRootContext(
        execution_mode="PRODUCTION" if not isolated_test_mode else "ISOLATED_TEST_MODE_NOT_PRODUCTION_ADMISSION",
        is_production=not isolated_test_mode,
        trust_root_path=str(root_path.resolve()),
        trust_root_sha256=root_sha,
        root_purpose=root_purpose,
        keys=keys_map,
        revoked_key_ids=revoked,
        pinned_git_commit=data.get("pinned_git_commit"),
    )

    if master_trust_root is not None:
        ok_disj, err_disj, det_disj = verify_dual_trust_root_disjointness(master_trust_root, qa_ctx)
        if not ok_disj:
            return None, err_disj or "DUAL_TRUST_ROOT_PUBLIC_KEY_REUSE_FORBIDDEN", EXIT_FAIL, det_disj

    return qa_ctx, None, EXIT_PASS, {}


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


def validate_approval_namespace_and_id(
    approval_id: Any,
    approval_namespace: Any,
    target_class: Any,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Enforces strict cryptographic coupling (`GAP-V322-M04-02`):
      - `CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` <-> `approval_namespace == "TEST-CAP"` <-> `^(?:MASTER-)?TEST-CAP-...`
      - `FORMAL_SNAP1` <-> `approval_namespace == "SNAP1-FORMAL"` <-> `^(?:MASTER-)?SNAP1-FORMAL-...`
      - Rejects generic `MASTER-*` prefixes, forbidden approval tokens, and cross-namespace reuse.
    """
    if target_class not in SUPPORTED_TARGET_CLASSES:
        return False, "UNKNOWN_OR_MISSING_TARGET_CLASS", {"target_class": target_class}
    ns = str(approval_namespace or "").strip()
    if ns not in SUPPORTED_APPROVAL_NAMESPACES:
        return False, "MISSING_OR_INVALID_APPROVAL_NAMESPACE", {"approval_namespace": approval_namespace}
    expected_ns = TARGET_CLASS_TO_NAMESPACE[target_class]
    if ns != expected_ns:
        return False, "APPROVAL_NAMESPACE_TARGET_CLASS_MISMATCH", {
            "target_class": target_class, "expected_namespace": expected_ns, "actual_namespace": ns
        }
    aid = str(approval_id or "").strip()
    if not aid or any(tok in aid.upper() for tok in FORBIDDEN_APPROVAL_TOKENS):
        return False, "INVALID_AUTH_APPROVAL_ID", {"approval_id": aid}
    if not APPROVAL_ID_RE.fullmatch(aid):
        return False, "INVALID_AUTH_APPROVAL_ID", {
            "approval_id": aid,
            "detail": "Generic un-namespaced prefixes are forbidden; approval_id must match TEST-CAP-* or SNAP1-FORMAL-*.",
        }
    if ns == NAMESPACE_TEST_CAP and not TEST_CAP_APPROVAL_ID_RE.fullmatch(aid):
        return False, "APPROVAL_NAMESPACE_ID_PREFIX_MISMATCH", {"approval_id": aid, "approval_namespace": ns}
    if ns == NAMESPACE_SNAP1_FORMAL and not SNAP1_FORMAL_APPROVAL_ID_RE.fullmatch(aid):
        return False, "APPROVAL_NAMESPACE_ID_PREFIX_MISMATCH", {"approval_id": aid, "approval_namespace": ns}
    return True, None, {"approval_id": aid, "approval_namespace": ns, "target_class": target_class}


def validate_auth_grant_schema_strict(auth: Any, *, allow_template_status: bool = False) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """Strict structural & namespace validator for `halo_master_authorization_v2` (v2.1.0)."""
    if not isinstance(auth, dict):
        return False, "INVALID_AUTH_MANIFEST_JSON", {}
    if auth.get("schema") not in SUPPORTED_AUTH_GRANT_SCHEMAS or auth.get("schema_version") not in SUPPORTED_AUTH_GRANT_VERSIONS:
        return False, "AUTH_MANIFEST_VERSION_MISMATCH", {
            "schema": auth.get("schema"),
            "schema_version": auth.get("schema_version"),
            "required_schema_versions": sorted(SUPPORTED_AUTH_GRANT_VERSIONS),
        }
    if str(auth.get("project_id") or "") != "ZYD_HALO":
        return False, "AUTH_PROJECT_IDENTITY_MISMATCH", {"actual": auth.get("project_id")}
    tclass = auth.get("target_class")
    ns = auth.get("approval_namespace")
    aid = auth.get("approval_id")
    ok_ns, err_ns, det_ns = validate_approval_namespace_and_id(aid, ns, tclass)
    if not ok_ns:
        return False, err_ns, det_ns
    nonce = str(auth.get("nonce") or "").strip()
    if not NONCE_RE.fullmatch(nonce):
        return False, "MISSING_OR_INVALID_AUTH_NONCE", {"nonce": nonce}
    approved_by = str(auth.get("approved_by") or "")
    issuer_win = str(auth.get("issuer_window") or "")
    status = str(auth.get("status") or "")
    valid_statuses = {"APPROVED", "EXAMPLE_TEMPLATE_NOT_ACTIVE_APPROVAL"} if allow_template_status else {"APPROVED"}
    if approved_by not in ALLOWED_SIGNER_ROLES or issuer_win not in ALLOWED_SIGNER_ROLES or status not in valid_statuses:
        return False, "UNTRUSTED_OR_UNAPPROVED_AUTH_MANIFEST", {"approved_by": approved_by, "issuer_window": issuer_win, "status": status}
    if parse_iso_utc(auth.get("issued_utc")) is None or parse_iso_utc(auth.get("expires_utc")) is None:
        return False, "MISSING_OR_INVALID_AUTH_EXPIRY", {}
    tbind = auth.get("target_binding")
    if not isinstance(tbind, dict):
        return False, "AUTH_MISSING_TARGET_BINDING", {}
    if tbind.get("target_class") != tclass:
        return False, "AUTH_TARGET_BINDING_CLASS_MISMATCH", {"top_target_class": tclass, "binding_target_class": tbind.get("target_class")}
    for req_sha in ("pcb_sha256", "sch_sha256", "pro_sha256", "dru_sha256", "netlist_sha256", "target_manifest_sha256", "canonical_target_pcb_path_sha256"):
        if not is_valid_sha256(tbind.get(req_sha)):
            return False, "AUTH_INVALID_TARGET_BINDING_SHA256", {"field": req_sha, "actual": tbind.get(req_sha)}
    ok_ob, err_ob, det_ob = verify_output_path_against_binding(None, tbind)
    if not ok_ob:
        return False, err_ob, det_ob
    allowed_ops = auth.get("allowed_operations")
    if not isinstance(allowed_ops, list) or not allowed_ops or not set(allowed_ops).issubset(SUPPORTED_MUTATION_OPERATIONS):
        return False, "AUTH_INVALID_ALLOWED_OPERATIONS", {"allowed_operations": allowed_ops}
    return True, None, {"target_class": tclass, "approval_namespace": ns}


def validate_trusted_baseline_schema_strict(tbase: Any, *, allow_template_status: bool = False) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """Strict structural & namespace validator for `halo_master_trusted_baseline_v2` (v2.1.0)."""
    if not isinstance(tbase, dict):
        return False, "INVALID_TRUSTED_BASELINE_JSON", {}
    if tbase.get("schema") not in SUPPORTED_TRUSTED_BASELINE_V2_SCHEMAS or tbase.get("schema_version") not in SUPPORTED_TRUSTED_BASELINE_V2_VERSIONS:
        return False, "UNSUPPORTED_TRUSTED_BASELINE_SCHEMA", {
            "schema": tbase.get("schema"),
            "schema_version": tbase.get("schema_version"),
            "required_schema_versions": sorted(SUPPORTED_TRUSTED_BASELINE_V2_VERSIONS),
        }
    if str(tbase.get("owner_window") or "") not in ALLOWED_SIGNER_ROLES:
        return False, "UNTRUSTED_BASELINE_ISSUER", {"actual": tbase.get("owner_window")}
    entries = tbase.get("approved_authorizations")
    if not isinstance(entries, list) or not entries:
        return False, "TRUSTED_BASELINE_NO_APPROVED_AUTH", {}
    valid_statuses = {"APPROVED", "EXAMPLE_TEMPLATE_NOT_ACTIVE_APPROVAL"} if allow_template_status else {"APPROVED"}
    for ent in entries:
        if not isinstance(ent, dict):
            return False, "TRUSTED_BASELINE_MALFORMED_ENTRY", {}
        ok_ns, err_ns, det_ns = validate_approval_namespace_and_id(
            ent.get("approval_id"), ent.get("approval_namespace"), ent.get("target_class")
        )
        if not ok_ns:
            return False, err_ns, det_ns
        if str(ent.get("approved_by") or "") not in ALLOWED_SIGNER_ROLES or str(ent.get("status") or "") not in valid_statuses:
            return False, "TRUSTED_BASELINE_ENTRY_UNAPPROVED", {"status": ent.get("status")}
        for sf in ("target_pcb_sha256", "target_manifest_sha256", "auth_manifest_sha256"):
            if not is_valid_sha256(ent.get(sf)):
                return False, "TRUSTED_BASELINE_INVALID_SHA256", {"field": sf, "actual": ent.get(sf)}
    return True, None, {"entries": len(entries)}


def validate_qa_platform_admission_schema_strict(
    obj: Any,
    *,
    expected_engine_version: str = ENGINE_VERSION,
    expected_master_trust_root_sha256: Optional[str] = None,
    expected_qa_trust_root_sha256: Optional[str] = None,
    expected_executor_code_bundle_sha256: Optional[str] = None,
    expected_dependency_fingerprint_sha256: Optional[str] = None,
    now_utc: Optional[datetime] = None,
    allow_template_status: bool = False,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Strict schema & live digest validator for Stage 4 `QA_PLATFORM_CAPABILITY_ADMISSION.json` (`DEC-09`, v1.1.0).
    Binds actual executor code digest, dependency digest, BOTH trust-root digests, and controlled test evidence.
    """
    if not isinstance(obj, dict):
        return False, "INVALID_PLATFORM_ADMISSION_JSON", {}
    if obj.get("schema") not in SUPPORTED_QA_PLATFORM_ADMISSION_SCHEMAS or obj.get("schema_version") not in SUPPORTED_QA_PLATFORM_ADMISSION_VERSIONS:
        return False, "UNSUPPORTED_PLATFORM_ADMISSION_SCHEMA", {
            "schema": obj.get("schema"),
            "schema_version": obj.get("schema_version"),
            "required_schema_versions": sorted(SUPPORTED_QA_PLATFORM_ADMISSION_VERSIONS),
        }
    if obj.get("credential_type") != "QA_PLATFORM_CAPABILITY_ADMISSION":
        return False, "CREDENTIAL_TYPE_MISMATCH", {"expected": "QA_PLATFORM_CAPABILITY_ADMISSION", "actual": obj.get("credential_type")}
    if obj.get("admission_stage") != "STAGE_4_PLATFORM_CAPABILITY":
        return False, "INVALID_PLATFORM_ADMISSION_STAGE", {"actual": obj.get("admission_stage")}
    if obj.get("issuer_role") != "01_QA":
        return False, "UNTRUSTED_PLATFORM_ADMISSION_ISSUER", {"actual": obj.get("issuer_role")}
    if obj.get("formal_routing_authorized") is not False:
        return False, "PLATFORM_ADMISSION_MUST_NOT_AUTHORIZE_FORMAL_ROUTING", {
            "formal_routing_authorized": obj.get("formal_routing_authorized")
        }
    valid_st = {"ADMITTED", "EXAMPLE_TEMPLATE_NOT_ACTIVE_CREDENTIAL"} if allow_template_status else {"ADMITTED"}
    if str(obj.get("status") or "") not in valid_st:
        return False, "PLATFORM_ADMISSION_NOT_ACTIVE", {"status": obj.get("status")}
    if str(obj.get("admitted_engine_version") or "") != expected_engine_version:
        return False, "PLATFORM_ADMISSION_ENGINE_VERSION_MISMATCH", {
            "expected": expected_engine_version, "actual": obj.get("admitted_engine_version")
        }

    code_sha = obj.get("executor_code_bundle_sha256")
    if not is_valid_sha256(code_sha):
        return False, "PLATFORM_ADMISSION_INVALID_EXECUTOR_CODE_DIGEST", {"executor_code_bundle_sha256": code_sha}
    if expected_executor_code_bundle_sha256 is not None and code_sha.lower() != expected_executor_code_bundle_sha256.lower():
        return False, "PLATFORM_ADMISSION_EXECUTOR_CODE_DIGEST_MISMATCH", {
            "expected": expected_executor_code_bundle_sha256, "actual": code_sha
        }

    dep_sha = obj.get("dependency_fingerprint_sha256")
    if not is_valid_sha256(dep_sha):
        return False, "PLATFORM_ADMISSION_INVALID_DEPENDENCY_DIGEST", {"dependency_fingerprint_sha256": dep_sha}
    if expected_dependency_fingerprint_sha256 is not None and dep_sha.lower() != expected_dependency_fingerprint_sha256.lower():
        return False, "PLATFORM_ADMISSION_DEPENDENCY_DIGEST_MISMATCH", {
            "expected": expected_dependency_fingerprint_sha256, "actual": dep_sha
        }

    mtr_sha = obj.get("pinned_master_trust_root_sha256")
    if not is_valid_sha256(mtr_sha):
        return False, "PLATFORM_ADMISSION_INVALID_MASTER_TRUST_ROOT_SHA", {"pinned_master_trust_root_sha256": mtr_sha}
    if expected_master_trust_root_sha256 is not None and mtr_sha.lower() != expected_master_trust_root_sha256.lower():
        return False, "PLATFORM_ADMISSION_MASTER_TRUST_ROOT_MISMATCH", {
            "expected": expected_master_trust_root_sha256, "actual": mtr_sha
        }

    qtr_sha = obj.get("pinned_qa_trust_root_sha256")
    if not is_valid_sha256(qtr_sha):
        return False, "PLATFORM_ADMISSION_INVALID_QA_TRUST_ROOT_SHA", {"pinned_qa_trust_root_sha256": qtr_sha}
    if expected_qa_trust_root_sha256 is not None and qtr_sha.lower() != expected_qa_trust_root_sha256.lower():
        return False, "PLATFORM_ADMISSION_QA_TRUST_ROOT_MISMATCH", {
            "expected": expected_qa_trust_root_sha256, "actual": qtr_sha
        }

    cte = obj.get("controlled_test_evidence")
    if not isinstance(cte, dict):
        return False, "PLATFORM_ADMISSION_MISSING_TEST_EVIDENCE", {}
    if (
        not is_valid_sha256(cte.get("evidence_report_sha256"))
        or cte.get("tested_target_class") != TARGET_CLASS_CONTROLLED_TEST
        or cte.get("controlled_test_passed") is not True
        or cte.get("replay_ledger_continuity_verified") is not True
    ):
        return False, "PLATFORM_ADMISSION_INVALID_TEST_EVIDENCE", {"controlled_test_evidence": cte}

    iss = parse_iso_utc(obj.get("issued_utc"))
    exp = parse_iso_utc(obj.get("expires_utc"))
    if iss is None or exp is None:
        return False, "PLATFORM_ADMISSION_INVALID_EXPIRY", {}
    if not allow_template_status:
        now = now_utc or datetime.now(timezone.utc)
        if now < iss:
            return False, "PLATFORM_ADMISSION_NOT_YET_VALID", {}
        if exp <= now:
            return False, "PLATFORM_ADMISSION_EXPIRED", {}
    return True, None, {"credential_id": obj.get("credential_id")}


def validate_qa_formal_clearance_schema_strict(
    obj: Any,
    *,
    expected_engine_version: str = ENGINE_VERSION,
    expected_master_trust_root_sha256: Optional[str] = None,
    expected_qa_trust_root_sha256: Optional[str] = None,
    expected_executor_code_bundle_sha256: Optional[str] = None,
    expected_dependency_fingerprint_sha256: Optional[str] = None,
    expected_platform_admission_sha256: Optional[str] = None,
    expected_snapshot_version: Optional[str] = None,
    expected_target_pcb_path_sha256: Optional[str] = None,
    live_target_hashes: Optional[Dict[str, Any]] = None,
    expected_target_manifest_sha256: Optional[str] = None,
    requested_cleanup_uuids: Optional[Set[str]] = None,
    now_utc: Optional[datetime] = None,
    allow_template_status: bool = False,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """Strict schema & live digest/hash validator for Stage 6 `QA_FORMAL_TARGET_CLEARANCE.json` (`DEC-09`, v1.1.0)."""
    if not isinstance(obj, dict):
        return False, "INVALID_FORMAL_CLEARANCE_JSON", {}
    if obj.get("schema") not in SUPPORTED_QA_FORMAL_CLEARANCE_SCHEMAS or obj.get("schema_version") not in SUPPORTED_QA_FORMAL_CLEARANCE_VERSIONS:
        return False, "UNSUPPORTED_FORMAL_CLEARANCE_SCHEMA", {
            "schema": obj.get("schema"),
            "schema_version": obj.get("schema_version"),
            "required_schema_versions": sorted(SUPPORTED_QA_FORMAL_CLEARANCE_VERSIONS),
        }
    if obj.get("credential_type") != "QA_FORMAL_TARGET_CLEARANCE":
        return False, "CREDENTIAL_TYPE_MISMATCH", {"expected": "QA_FORMAL_TARGET_CLEARANCE", "actual": obj.get("credential_type")}
    if obj.get("admission_stage") != "STAGE_6_FORMAL_TARGET_CLEARANCE":
        return False, "INVALID_FORMAL_CLEARANCE_STAGE", {"actual": obj.get("admission_stage")}
    if obj.get("target_class") != TARGET_CLASS_FORMAL_SNAP1:
        return False, "FORMAL_CLEARANCE_TARGET_CLASS_MISMATCH", {"actual": obj.get("target_class")}
    if obj.get("issuer_role") != "01_QA":
        return False, "UNTRUSTED_FORMAL_CLEARANCE_ISSUER", {"actual": obj.get("issuer_role")}
    if obj.get("formal_routing_authorized") is not True:
        return False, "FORMAL_CLEARANCE_ROUTING_NOT_AUTHORIZED", {"formal_routing_authorized": obj.get("formal_routing_authorized")}
    valid_st = {"CLEARED", "EXAMPLE_TEMPLATE_NOT_ACTIVE_CREDENTIAL"} if allow_template_status else {"CLEARED"}
    if str(obj.get("status") or "") not in valid_st:
        return False, "FORMAL_CLEARANCE_NOT_ACTIVE", {"status": obj.get("status")}
    if str(obj.get("admitted_engine_version") or "") != expected_engine_version:
        return False, "FORMAL_CLEARANCE_ENGINE_VERSION_MISMATCH", {
            "expected": expected_engine_version, "actual": obj.get("admitted_engine_version")
        }

    code_sha = obj.get("executor_code_bundle_sha256")
    if not is_valid_sha256(code_sha):
        return False, "FORMAL_CLEARANCE_INVALID_EXECUTOR_CODE_DIGEST", {"executor_code_bundle_sha256": code_sha}
    if expected_executor_code_bundle_sha256 is not None and code_sha.lower() != expected_executor_code_bundle_sha256.lower():
        return False, "FORMAL_CLEARANCE_EXECUTOR_CODE_DIGEST_MISMATCH", {
            "expected": expected_executor_code_bundle_sha256, "actual": code_sha
        }

    dep_sha = obj.get("dependency_fingerprint_sha256")
    if not is_valid_sha256(dep_sha):
        return False, "FORMAL_CLEARANCE_INVALID_DEPENDENCY_DIGEST", {"dependency_fingerprint_sha256": dep_sha}
    if expected_dependency_fingerprint_sha256 is not None and dep_sha.lower() != expected_dependency_fingerprint_sha256.lower():
        return False, "FORMAL_CLEARANCE_DEPENDENCY_DIGEST_MISMATCH", {
            "expected": expected_dependency_fingerprint_sha256, "actual": dep_sha
        }

    mtr_sha = obj.get("pinned_master_trust_root_sha256")
    if not is_valid_sha256(mtr_sha):
        return False, "FORMAL_CLEARANCE_INVALID_MASTER_TRUST_ROOT_SHA", {"pinned_master_trust_root_sha256": mtr_sha}
    if expected_master_trust_root_sha256 is not None and mtr_sha.lower() != expected_master_trust_root_sha256.lower():
        return False, "FORMAL_CLEARANCE_MASTER_TRUST_ROOT_MISMATCH", {
            "expected": expected_master_trust_root_sha256, "actual": mtr_sha
        }

    qtr_sha = obj.get("pinned_qa_trust_root_sha256")
    if not is_valid_sha256(qtr_sha):
        return False, "FORMAL_CLEARANCE_INVALID_QA_TRUST_ROOT_SHA", {"pinned_qa_trust_root_sha256": qtr_sha}
    if expected_qa_trust_root_sha256 is not None and qtr_sha.lower() != expected_qa_trust_root_sha256.lower():
        return False, "FORMAL_CLEARANCE_QA_TRUST_ROOT_MISMATCH", {
            "expected": expected_qa_trust_root_sha256, "actual": qtr_sha
        }

    pa_sha = obj.get("platform_admission_sha256")
    if not is_valid_sha256(pa_sha):
        return False, "FORMAL_CLEARANCE_INVALID_PLATFORM_ADMISSION_SHA", {"platform_admission_sha256": pa_sha}
    if expected_platform_admission_sha256 is not None and pa_sha.lower() != expected_platform_admission_sha256.lower():
        return False, "FORMAL_CLEARANCE_PLATFORM_ADMISSION_SHA_MISMATCH", {
            "expected": expected_platform_admission_sha256, "actual": pa_sha
        }
    snap_v = str(obj.get("snapshot_version") or "").strip()
    if not snap_v:
        return False, "FORMAL_CLEARANCE_MISSING_SNAPSHOT_VERSION", {}
    if expected_snapshot_version is not None and snap_v != expected_snapshot_version:
        return False, "FORMAL_CLEARANCE_SNAPSHOT_VERSION_MISMATCH", {"expected": expected_snapshot_version, "actual": snap_v}
    c_p_sha = obj.get("canonical_target_pcb_path_sha256")
    if not is_valid_sha256(c_p_sha):
        return False, "FORMAL_CLEARANCE_INVALID_TARGET_PATH_SHA", {"canonical_target_pcb_path_sha256": c_p_sha}
    if expected_target_pcb_path_sha256 is not None and c_p_sha.lower() != expected_target_pcb_path_sha256.lower():
        return False, "FORMAL_CLEARANCE_TARGET_PATH_MISMATCH", {"expected": expected_target_pcb_path_sha256, "actual": c_p_sha}
    th = obj.get("target_hashes")
    if not isinstance(th, dict):
        return False, "FORMAL_CLEARANCE_MISSING_TARGET_HASHES", {}
    for req_k in ("pcb_sha256", "sch_sha256", "pro_sha256", "dru_sha256", "netlist_sha256", "target_manifest_sha256"):
        if not is_valid_sha256(th.get(req_k)):
            return False, "FORMAL_CLEARANCE_INVALID_TARGET_HASH", {"field": req_k, "actual": th.get(req_k)}
    if live_target_hashes is not None:
        for fk, fv in live_target_hashes.items():
            if fv is None:
                continue
            if not is_valid_sha256(th.get(fk)) or str(th[fk]).lower() != str(fv).lower():
                return False, "FORMAL_CLEARANCE_TARGET_HASH_MISMATCH", {"field": fk, "expected": th.get(fk), "actual": fv}
    if expected_target_manifest_sha256 is not None:
        if str(th["target_manifest_sha256"]).lower() != expected_target_manifest_sha256.lower():
            return False, "FORMAL_CLEARANCE_TARGET_MANIFEST_SHA_MISMATCH", {
                "expected": expected_target_manifest_sha256, "actual": th.get("target_manifest_sha256")
            }
    if requested_cleanup_uuids:
        cleared_uuids = {str(u) for u in (obj.get("approved_cleanup_uuids") or []) if isinstance(u, str)}
        missing_u = sorted(requested_cleanup_uuids - cleared_uuids)
        if missing_u:
            return False, "FORMAL_CLEARANCE_CLEANUP_UUID_NOT_CLEARED", {"missing_uuids": missing_u}
    iss = parse_iso_utc(obj.get("issued_utc"))
    exp = parse_iso_utc(obj.get("expires_utc"))
    if iss is None or exp is None:
        return False, "FORMAL_CLEARANCE_INVALID_EXPIRY", {}
    if not allow_template_status:
        now = now_utc or datetime.now(timezone.utc)
        if now < iss:
            return False, "FORMAL_CLEARANCE_NOT_YET_VALID", {}
        if exp <= now:
            return False, "FORMAL_CLEARANCE_EXPIRED", {}
    return True, None, {"credential_id": obj.get("credential_id")}


def verify_qa_admission_credentials(
    target_class: str,
    trust_root: TrustRootContext,
    platform_admission_path: Optional[Path],
    formal_target_clearance_path: Optional[Path],
    *,
    live_target_hashes: Dict[str, Any],
    canonical_target_pcb_path_sha: str,
    target_manifest_sha256: Optional[str],
    snapshot_version: str,
    requested_cleanup_uuids: Optional[Set[str]] = None,
    other_control_paths: Sequence[Optional[Path]] = (),
    now_utc: Optional[datetime] = None,
    allow_isolated_formal_verifier_test: bool = False,
    qa_trust_root: Optional[TrustRootContext] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    runtime_digests: Optional[Dict[str, Any]] = None,
) -> Tuple[bool, Optional[str], int, Dict[str, Any]]:
    """
    Independently verifies Stage 4 `QA_PLATFORM_CAPABILITY_ADMISSION` and Stage 6 `QA_FORMAL_TARGET_CLEARANCE`
    against the SEPARATE `01_QA` trust root (`DEC-09`) without creating circular admission dependencies:
      - `CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` without QA credentials NEVER requires `qa_trust_root.json` or
        Stage 4 admission (zero circular dependency for Stage 1 & Stage 3).
      - `FORMAL_SNAP1` mandatorily requires verified independent `qa_trust_root` (disjoint from `master_trust_root`),
        verified Stage 4 platform admission, AND verified Stage 6 formal target clearance bound to live executor code,
        dependency fingerprint, BOTH trust roots, and formal target hashes.
    """
    other_resolved = {p.resolve() for p in other_control_paths if p is not None and p.exists()}
    if platform_admission_path is not None and formal_target_clearance_path is not None:
        if platform_admission_path.exists() and formal_target_clearance_path.exists():
            if platform_admission_path.resolve() == formal_target_clearance_path.resolve():
                return False, "SELF_REFERENTIAL_QA_ADMISSION_CREDENTIAL", EXIT_FAIL, {}
    for p_chk in (platform_admission_path, formal_target_clearance_path):
        if p_chk is not None and p_chk.exists() and p_chk.resolve() in other_resolved:
            return False, "SELF_REFERENTIAL_QA_ADMISSION_CREDENTIAL", EXIT_FAIL, {"path": str(p_chk)}

    now = now_utc or datetime.now(timezone.utc)

    def _resolve_qa_root() -> Tuple[Optional[TrustRootContext], Optional[str], int, Dict[str, Any]]:
        if qa_trust_root is not None:
            ok_d, err_d, det_d = verify_dual_trust_root_disjointness(trust_root, qa_trust_root)
            if not ok_d:
                return None, err_d or "DUAL_TRUST_ROOT_PUBLIC_KEY_REUSE_FORBIDDEN", EXIT_FAIL, det_d
            return qa_trust_root, None, EXIT_PASS, {}
        return load_pinned_qa_trust_root(
            isolated_test_mode=not trust_root.is_production,
            isolated_test_qa_trust_root=isolated_test_qa_trust_root,
            master_trust_root=trust_root,
        )

    if target_class == TARGET_CLASS_CONTROLLED_TEST:
        if formal_target_clearance_path is not None:
            return False, "FORMAL_CLEARANCE_FORBIDDEN_ON_TEST_TARGET", EXIT_FAIL, {
                "target_class": target_class,
                "detail": "Stage 6 QA_FORMAL_TARGET_CLEARANCE cannot be attached to a non-formal test snapshot.",
            }
        if platform_admission_path is None:
            stage = "STAGE_3_CONTROLLED_TEST_SNAPSHOT" if trust_root.is_production else "STAGE_1_ISOLATED_TEST"
            return True, None, EXIT_PASS, {
                "admission_stage": stage,
                "qa_trust_root_sha256": None,
                "platform_capability_admission_sha256": None,
                "formal_target_clearance_sha256": None,
            }
        if not platform_admission_path.exists():
            return False, "PLATFORM_ADMISSION_NOT_FOUND", EXIT_FAIL, {"path": str(platform_admission_path)}
        eff_qa_root, q_err, q_rc, q_det = _resolve_qa_root()
        if eff_qa_root is None:
            return False, q_err or "PRODUCTION_QA_TRUST_ROOT_UNDEPLOYED", q_rc, q_det
        digests = runtime_digests or compute_runtime_executor_digests()
        try:
            pa_raw = platform_admission_path.read_bytes()
            pa_sha = sha256_bytes(pa_raw)
            pa_obj = json.loads(pa_raw.decode("utf-8"))
        except Exception as exc:
            return False, "INVALID_PLATFORM_ADMISSION_JSON", EXIT_FAIL, {"error": str(exc)}
        ok_sig, err_sig, sig_meta = verify_signed_envelope(
            pa_obj, DOMAIN_PLATFORM_CAPABILITY_ADMISSION, eff_qa_root, "QA_PLATFORM_ADMISSION",
            allowed_roles=REQUIRED_QA_SIGNER_ROLES, now_utc=now,
        )
        if not ok_sig:
            return False, err_sig, EXIT_FAIL, sig_meta
        ok_pa, err_pa, det_pa = validate_qa_platform_admission_schema_strict(
            pa_obj,
            expected_engine_version=ENGINE_VERSION,
            expected_master_trust_root_sha256=trust_root.trust_root_sha256,
            expected_qa_trust_root_sha256=eff_qa_root.trust_root_sha256,
            expected_executor_code_bundle_sha256=digests["executor_code_bundle_sha256"],
            expected_dependency_fingerprint_sha256=digests["dependency_fingerprint_sha256"],
            now_utc=now,
        )
        if not ok_pa:
            return False, err_pa, EXIT_FAIL, det_pa
        return True, None, EXIT_PASS, {
            "admission_stage": "STAGE_4_POST_PLATFORM_CAPABILITY_TEST",
            "qa_trust_root_sha256": eff_qa_root.trust_root_sha256,
            "executor_code_bundle_sha256": digests["executor_code_bundle_sha256"],
            "dependency_fingerprint_sha256": digests["dependency_fingerprint_sha256"],
            "platform_capability_admission_sha256": pa_sha,
            "formal_target_clearance_sha256": None,
        }

    if target_class != TARGET_CLASS_FORMAL_SNAP1:
        return False, "UNKNOWN_OR_MISSING_TARGET_CLASS", EXIT_FAIL, {"target_class": target_class}

    if not trust_root.is_production and not allow_isolated_formal_verifier_test:
        return False, "FORMAL_TARGET_CLASS_FORBIDDEN_IN_ISOLATED_TEST_MODE", EXIT_FAIL, {}

    if platform_admission_path is None:
        return False, "MISSING_PLATFORM_CAPABILITY_ADMISSION", EXIT_FAIL, {
            "detail": "FORMAL_SNAP1 write requires verified Stage 4 QA_PLATFORM_CAPABILITY_ADMISSION."
        }
    if not platform_admission_path.exists():
        return False, "PLATFORM_ADMISSION_NOT_FOUND", EXIT_FAIL, {"path": str(platform_admission_path)}
    if formal_target_clearance_path is None:
        return False, "MISSING_FORMAL_TARGET_CLEARANCE", EXIT_FAIL, {
            "detail": "Stage 4 QA_PLATFORM_CAPABILITY_ADMISSION NEVER authorizes formal routing; Stage 6 QA_FORMAL_TARGET_CLEARANCE is mandatory."
        }
    if not formal_target_clearance_path.exists():
        return False, "FORMAL_TARGET_CLEARANCE_NOT_FOUND", EXIT_FAIL, {"path": str(formal_target_clearance_path)}

    eff_qa_root, q_err, q_rc, q_det = _resolve_qa_root()
    if eff_qa_root is None:
        return False, q_err or "PRODUCTION_QA_TRUST_ROOT_UNDEPLOYED", q_rc, q_det
    digests = runtime_digests or compute_runtime_executor_digests()

    try:
        pa_raw = platform_admission_path.read_bytes()
        pa_sha = sha256_bytes(pa_raw)
        pa_obj = json.loads(pa_raw.decode("utf-8"))
    except Exception as exc:
        return False, "INVALID_PLATFORM_ADMISSION_JSON", EXIT_FAIL, {"error": str(exc)}
    try:
        fc_raw = formal_target_clearance_path.read_bytes()
        fc_sha = sha256_bytes(fc_raw)
        fc_obj = json.loads(fc_raw.decode("utf-8"))
    except Exception as exc:
        return False, "INVALID_FORMAL_CLEARANCE_JSON", EXIT_FAIL, {"error": str(exc)}

    ok_pa_sig, err_pa_sig, pa_sig_meta = verify_signed_envelope(
        pa_obj, DOMAIN_PLATFORM_CAPABILITY_ADMISSION, eff_qa_root, "QA_PLATFORM_ADMISSION",
        allowed_roles=REQUIRED_QA_SIGNER_ROLES, now_utc=now,
    )
    if not ok_pa_sig:
        return False, err_pa_sig, EXIT_FAIL, pa_sig_meta
    ok_pa, err_pa, det_pa = validate_qa_platform_admission_schema_strict(
        pa_obj,
        expected_engine_version=ENGINE_VERSION,
        expected_master_trust_root_sha256=trust_root.trust_root_sha256,
        expected_qa_trust_root_sha256=eff_qa_root.trust_root_sha256,
        expected_executor_code_bundle_sha256=digests["executor_code_bundle_sha256"],
        expected_dependency_fingerprint_sha256=digests["dependency_fingerprint_sha256"],
        now_utc=now,
    )
    if not ok_pa:
        return False, err_pa, EXIT_FAIL, det_pa

    ok_fc_sig, err_fc_sig, fc_sig_meta = verify_signed_envelope(
        fc_obj, DOMAIN_FORMAL_TARGET_CLEARANCE, eff_qa_root, "QA_FORMAL_CLEARANCE",
        allowed_roles=REQUIRED_QA_SIGNER_ROLES, now_utc=now,
    )
    if not ok_fc_sig:
        return False, err_fc_sig, EXIT_FAIL, fc_sig_meta
    ok_fc, err_fc, det_fc = validate_qa_formal_clearance_schema_strict(
        fc_obj,
        expected_engine_version=ENGINE_VERSION,
        expected_master_trust_root_sha256=trust_root.trust_root_sha256,
        expected_qa_trust_root_sha256=eff_qa_root.trust_root_sha256,
        expected_executor_code_bundle_sha256=digests["executor_code_bundle_sha256"],
        expected_dependency_fingerprint_sha256=digests["dependency_fingerprint_sha256"],
        expected_platform_admission_sha256=pa_sha,
        expected_snapshot_version=snapshot_version,
        expected_target_pcb_path_sha256=canonical_target_pcb_path_sha,
        live_target_hashes=live_target_hashes,
        expected_target_manifest_sha256=target_manifest_sha256,
        requested_cleanup_uuids=requested_cleanup_uuids,
        now_utc=now,
    )
    if not ok_fc:
        return False, err_fc, EXIT_FAIL, det_fc

    return True, None, EXIT_PASS, {
        "admission_stage": "STAGE_7_FORMAL_SNAP1_MUTATION",
        "qa_trust_root_sha256": eff_qa_root.trust_root_sha256,
        "executor_code_bundle_sha256": digests["executor_code_bundle_sha256"],
        "dependency_fingerprint_sha256": digests["dependency_fingerprint_sha256"],
        "platform_capability_admission_sha256": pa_sha,
        "formal_target_clearance_sha256": fc_sha,
        "qa_platform_signature_meta": pa_sig_meta,
        "qa_formal_clearance_signature_meta": fc_sig_meta,
    }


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
    target_pcb_path: Optional[Path] = None,
    output_paths: Sequence[Optional[Path]] = (),
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    requested_cleanup_uuids: Optional[Set[str]] = None,
    qa_trust_root: Optional[TrustRootContext] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Unified v3.2.3 cryptographic authorization verifier used by ALL governed mutation entrypoints
    (`apply`, `place`, `edit-sch`, `route-region`, `halo_v3_sipi_router`).

    Verifies:
      1. Distinct non-self-referential files (`--auth-manifest`, `--trusted-baseline`, `--target-manifest`, `--patch`, QA credentials).
      2. Ed25519 signature of `--trusted-baseline` & `--auth-manifest` against pinned `trust_root` (`00_MASTER`/`CENTRAL_SECURITY_ADMIN`).
      3. Strict v2.1.0 schema/version (legacy v1 / v2.0.0 fail closed), `project_id == "ZYD_HALO"`, validity window.
      4. Cryptographically signed `target_class` (`CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` vs `FORMAL_SNAP1`) exact match across
         `target_manifest`, `auth_manifest`, and `trusted_baseline`, plus canonical target/output path hash & domain bindings.
      5. Mandatory `approval_namespace` (`TEST-CAP` vs `SNAP1-FORMAL`) <-> `target_class` <-> `approval_id` prefix coupling.
      6. Independent Stage 4 (`QA_PLATFORM_CAPABILITY_ADMISSION`) & Stage 6 (`QA_FORMAL_TARGET_CLEARANCE`) verification for
         `FORMAL_SNAP1` with zero circular dependency for `CONTROLLED_TEST_SNAPSHOT_NON_FORMAL`.
      7. Continuous `ReplayLedger` check (global single-use `nonce`, `approval_id`, and `auth_manifest_sha256` across all classes).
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

    # 3. Validate trusted baseline schema & owner (v2.1.0 mandatory; legacy v2.0.0 fails closed)
    if tbase.get("schema") not in SUPPORTED_TRUSTED_BASELINE_V2_SCHEMAS or tbase.get("schema_version") not in SUPPORTED_TRUSTED_BASELINE_V2_VERSIONS:
        return False, "UNSUPPORTED_TRUSTED_BASELINE_SCHEMA", {"schema": tbase.get("schema"), "schema_version": tbase.get("schema_version")}
    if str(tbase.get("owner_window") or "") not in ALLOWED_SIGNER_ROLES:
        return False, "UNTRUSTED_BASELINE_ISSUER", {"actual": tbase.get("owner_window")}
    tb_entries = tbase.get("approved_authorizations")
    if not isinstance(tb_entries, list) or not tb_entries:
        return False, "TRUSTED_BASELINE_NO_APPROVED_AUTH", {}

    # 4. Validate auth grant schema (v2.1.0 mandatory; legacy v2.0.0 fails closed), identity, target_class & namespace
    if auth.get("schema") not in SUPPORTED_AUTH_GRANT_SCHEMAS or auth.get("schema_version") not in SUPPORTED_AUTH_GRANT_VERSIONS:
        return False, "AUTH_MANIFEST_VERSION_MISMATCH", {"schema": auth.get("schema"), "schema_version": auth.get("schema_version")}
    if str(auth.get("project_id") or "") != "ZYD_HALO":
        return False, "AUTH_PROJECT_IDENTITY_MISMATCH", {"actual": auth.get("project_id")}

    approved_by = str(auth.get("approved_by") or "")
    issuer_win = str(auth.get("issuer_window") or "")
    status = str(auth.get("status") or "")
    approval_id = str(auth.get("approval_id") or "").strip()
    approval_namespace = str(auth.get("approval_namespace") or "").strip()
    auth_target_class = auth.get("target_class")
    nonce = str(auth.get("nonce") or "").strip()

    if approved_by not in ALLOWED_SIGNER_ROLES or issuer_win not in ALLOWED_SIGNER_ROLES or status != "APPROVED":
        return False, "UNTRUSTED_OR_UNAPPROVED_AUTH_MANIFEST", {"approved_by": approved_by, "issuer_window": issuer_win, "status": status}

    eff_tm = (
        target_manifest_obj["target_manifest"]
        if ("target_manifest" in target_manifest_obj and isinstance(target_manifest_obj["target_manifest"], dict) and "target_pcb_sha256" not in target_manifest_obj)
        else target_manifest_obj
    )
    tm_target_class = eff_tm.get("target_class")
    if tm_target_class not in SUPPORTED_TARGET_CLASSES or auth_target_class not in SUPPORTED_TARGET_CLASSES:
        return False, "UNKNOWN_OR_MISSING_TARGET_CLASS", {
            "target_manifest_class": tm_target_class, "auth_manifest_class": auth_target_class
        }
    if tm_target_class != auth_target_class:
        return False, "TARGET_CLASS_CROSS_ARTIFACT_MISMATCH", {
            "target_manifest_class": tm_target_class, "auth_manifest_class": auth_target_class
        }

    ok_ns, err_ns, det_ns = validate_approval_namespace_and_id(approval_id, approval_namespace, auth_target_class)
    if not ok_ns:
        return False, err_ns, det_ns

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

    # 5. Verify auth, target_class, approval_namespace & target manifest cryptographic binding inside signed `--trusted-baseline`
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
    if matched_tb.get("target_class") != auth_target_class or str(matched_tb.get("approval_namespace") or "") != approval_namespace:
        return False, "TRUSTED_BASELINE_CLASS_OR_NAMESPACE_MISMATCH", {
            "expected_target_class": auth_target_class,
            "baseline_target_class": matched_tb.get("target_class"),
            "expected_namespace": approval_namespace,
            "baseline_namespace": matched_tb.get("approval_namespace"),
        }

    # Verify snapshot version alignment across Trusted Baseline <-> Auth Grant <-> Target Manifest
    auth_snap = str(auth.get("snapshot_version") or "")
    tb_snap = str(matched_tb.get("snapshot_version") or tbase.get("snapshot_version") or "")
    tm_snap = str(eff_tm.get("snapshot_version") or "")
    if not auth_snap or not tb_snap or not tm_snap or not (auth_snap == tb_snap == tm_snap):
        return False, "AUTH_SNAPSHOT_VERSION_MISMATCH", {
            "auth_snapshot": auth_snap, "trusted_baseline_snapshot": tb_snap, "target_manifest_snapshot": tm_snap
        }

    if tm_sha is not None:
        tb_tm_sha = matched_tb.get("target_manifest_sha256")
        if not is_valid_sha256(tb_tm_sha) or tb_tm_sha.lower() != tm_sha.lower():
            return False, "TRUSTED_BASELINE_TARGET_MANIFEST_SHA_MISMATCH", {"expected": tb_tm_sha, "actual": tm_sha}
    if live_target_hashes.get("pcb_sha256"):
        tb_pcb_sha = matched_tb.get("target_pcb_sha256")
        if not is_valid_sha256(tb_pcb_sha) or tb_pcb_sha.lower() != str(live_target_hashes["pcb_sha256"]).lower():
            return False, "TRUSTED_BASELINE_TARGET_PCB_MISMATCH", {"expected": tb_pcb_sha, "actual": live_target_hashes.get("pcb_sha256")}

    # 6. Verify Auth Grant target engineering hashes + target_class + canonical target/output path hash & domain bindings
    tbind = auth.get("target_binding")
    if not isinstance(tbind, dict):
        return False, "AUTH_MISSING_TARGET_BINDING", {}
    if tbind.get("target_class") != auth_target_class:
        return False, "AUTH_TARGET_BINDING_CLASS_MISMATCH", {
            "auth_target_class": auth_target_class, "binding_target_class": tbind.get("target_class")
        }
    for field_name, live_val in live_target_hashes.items():
        if live_val is None:
            continue
        bv = tbind.get(field_name)
        if not is_valid_sha256(bv) or bv.lower() != str(live_val).lower():
            return False, "AUTH_TARGET_BINDING_MISMATCH", {"field": field_name, "expected": bv, "actual": live_val}
    if tm_sha is not None:
        if not is_valid_sha256(tbind.get("target_manifest_sha256")) or tbind["target_manifest_sha256"].lower() != tm_sha.lower():
            return False, "AUTH_TARGET_MANIFEST_SHA_MISMATCH", {"expected": tbind.get("target_manifest_sha256"), "actual": tm_sha}

    tm_pbind = eff_tm.get("target_path_binding")
    if not isinstance(tm_pbind, dict) or not is_valid_sha256(tm_pbind.get("canonical_target_pcb_path_sha256")):
        return False, "AUTH_MISSING_TARGET_PATH_BINDING", {}
    auth_tp_sha = tbind.get("canonical_target_pcb_path_sha256")
    if not is_valid_sha256(auth_tp_sha) or auth_tp_sha.lower() != str(tm_pbind["canonical_target_pcb_path_sha256"]).lower():
        return False, "AUTH_TARGET_PATH_HASH_MISMATCH", {
            "auth_path_sha256": auth_tp_sha, "manifest_path_sha256": tm_pbind.get("canonical_target_pcb_path_sha256")
        }

    ctrl_all = [patch_path, target_manifest_path, auth_manifest_path, trusted_baseline_path, replay_ledger_path, platform_admission_path, formal_target_clearance_path]
    live_tp_sha = str(tm_pbind["canonical_target_pcb_path_sha256"]).lower()
    if target_pcb_path is not None:
        ok_gt_t, err_gt_t, det_gt_t = validate_governed_write_target(
            target_pcb_path, isolated_test_mode=not trust_root.is_production,
            role="target", control_inputs=ctrl_all, expected_target_class=auth_target_class, require_target_class=True,
        )
        if not ok_gt_t:
            return False, err_gt_t or "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION", det_gt_t
        live_tp_sha = canonical_fs_path_sha256(target_pcb_path)
        if live_tp_sha.lower() != auth_tp_sha.lower():
            return False, "TARGET_PATH_HASH_BINDING_MISMATCH", {
                "expected_canonical_target_pcb_path_sha256": auth_tp_sha,
                "actual_canonical_target_pcb_path_sha256": live_tp_sha,
                "target_pcb": str(target_pcb_path),
            }

    non_null_outs = [op for op in output_paths if op is not None]
    if not non_null_outs:
        ok_ob0, err_ob0, det_ob0 = verify_output_path_against_binding(None, tbind)
        if not ok_ob0:
            return False, err_ob0, det_ob0
    else:
        for op in non_null_outs:
            ok_gt_o, err_gt_o, det_gt_o = validate_governed_write_target(
                op, isolated_test_mode=not trust_root.is_production,
                role="output", control_inputs=ctrl_all, expected_target_class=auth_target_class, require_target_class=True,
            )
            if not ok_gt_o:
                return False, err_gt_o or "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION", det_gt_o
            ok_ob, err_ob, det_ob = verify_output_path_against_binding(op, tbind)
            if not ok_ob:
                return False, err_ob, det_ob

    if auth.get("target_git_commit"):
        if str(eff_tm.get("target_git_commit") or "") != str(auth["target_git_commit"]):
            return False, "AUTH_TARGET_GIT_COMMIT_MISMATCH", {
                "auth_commit": auth.get("target_git_commit"), "manifest_commit": eff_tm.get("target_git_commit")
            }

    # 7. Verify allowed_operations covers required_operations
    allowed_ops = auth.get("allowed_operations")
    if not isinstance(allowed_ops, list) or not allowed_ops or not set(allowed_ops).issubset(SUPPORTED_MUTATION_OPERATIONS):
        return False, "AUTH_INVALID_ALLOWED_OPERATIONS", {"allowed_operations": allowed_ops}
    allowed_ops_set = set(allowed_ops)
    missing_ops = sorted(required_operations - allowed_ops_set)
    if missing_ops:
        return False, "AUTH_OPERATION_OUT_OF_SCOPE", {"missing_operations": missing_ops, "allowed_operations": sorted(allowed_ops_set)}

    # 8. Independent QA platform capability & formal target clearance check (DEC-09 dual trust root, zero circular dependency!)
    ok_qa, err_qa, qa_rc, qa_info = verify_qa_admission_credentials(
        target_class=auth_target_class,
        trust_root=trust_root,
        platform_admission_path=platform_admission_path,
        formal_target_clearance_path=formal_target_clearance_path,
        live_target_hashes=live_target_hashes,
        canonical_target_pcb_path_sha=live_tp_sha,
        target_manifest_sha256=tm_sha,
        snapshot_version=auth_snap,
        requested_cleanup_uuids=requested_cleanup_uuids,
        other_control_paths=[patch_path, target_manifest_path, auth_manifest_path, trusted_baseline_path, replay_ledger_path, replay_checkpoint_path],
        now_utc=now,
        qa_trust_root=qa_trust_root,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root,
    )
    if not ok_qa:
        return False, err_qa or "QA_ADMISSION_CREDENTIAL_REJECTED", {
            **qa_info,
            "recommended_exit_code": qa_rc,
            "target_class": auth_target_class,
            "approval_namespace": approval_namespace,
            "auth_manifest_sha256": auth_sha,
            "trusted_baseline_sha256": base_sha,
            "target_manifest_sha256": tm_sha,
        }

    # 9. Fail-closed Continuous ReplayLedger check (R1G-EDA-LEDGER-01: strict schema, checkpoint, crash state, global uniqueness)
    eff_ledger_path = replay_ledger_path or DEFAULT_PRODUCTION_REPLAY_LEDGER
    ok_lp, err_lp, det_lp = validate_replay_ledger_path(
        eff_ledger_path,
        input_paths=[auth_manifest_path, trusted_baseline_path, target_manifest_path, platform_admission_path, formal_target_clearance_path, replay_checkpoint_path],
        isolated_test_mode=not trust_root.is_production,
    )
    if not ok_lp:
        return False, err_lp or "REPLAY_LEDGER_PATH_INVALID", det_lp

    try:
        ledger = ReplayLedger(
            eff_ledger_path,
            isolated_test_mode=not trust_root.is_production,
            checkpoint_path=replay_checkpoint_path,
        )
        ledger_meta = ledger.preflight_check(approval_id, nonce, auth_sha)
    except ReplayLedgerError as exc:
        return False, exc.failure_code, {
            **exc.detail,
            "recommended_exit_code": exc.exit_code,
            "approval_id": approval_id,
            "approval_namespace": approval_namespace,
            "target_class": auth_target_class,
            "nonce": nonce,
            "auth_manifest_sha256": auth_sha,
            "trusted_baseline_sha256": base_sha,
            "target_manifest_sha256": tm_sha,
            "replay_ledger": str(eff_ledger_path),
        }

    proof_token = f"{uuid.uuid4().hex}{secrets.token_hex(16)}"
    _VERIFIED_AUTH_PROOFS[proof_token] = {
        "approval_id": approval_id,
        "approval_namespace": approval_namespace,
        "target_class": auth_target_class,
        "admission_stage": qa_info["admission_stage"],
        "nonce": nonce,
        "allowed_operations": sorted(allowed_ops_set),
        "trust_root_sha256": trust_root.trust_root_sha256,
        "qa_trust_root_sha256": qa_info.get("qa_trust_root_sha256"),
        "is_production": trust_root.is_production,
    }

    return True, None, {
        "auth_obj": auth,
        "approval_id": approval_id,
        "approval_namespace": approval_namespace,
        "target_class": auth_target_class,
        "target_class_verified": True,
        "admission_stage": qa_info["admission_stage"],
        "nonce": nonce,
        "approved_by": approved_by,
        "snapshot_version": auth_snap,
        "expires_utc": auth.get("expires_utc"),
        "auth_manifest_sha256": auth_sha,
        "trusted_baseline_sha256": base_sha,
        "target_manifest_sha256": tm_sha,
        "qa_trust_root_sha256": qa_info.get("qa_trust_root_sha256"),
        "executor_code_bundle_sha256": qa_info.get("executor_code_bundle_sha256"),
        "dependency_fingerprint_sha256": qa_info.get("dependency_fingerprint_sha256"),
        "platform_capability_admission_sha256": qa_info.get("platform_capability_admission_sha256"),
        "formal_target_clearance_sha256": qa_info.get("formal_target_clearance_sha256"),
        "allowed_operations": sorted(allowed_ops_set),
        "auth_signature_meta": au_sig_meta,
        "trusted_baseline_signature_meta": tb_sig_meta,
        "replay_ledger_path": str(ledger.path),
        "replay_checkpoint_path": str(ledger.checkpoint_path) if ledger.checkpoint_path else None,
        "replay_ledger_sequence_number": ledger_meta.get("sequence_number"),
        "replay_checkpoint_sha256": ledger_meta.get("checkpoint_file_sha256"),
        "_internal_auth_proof_token": proof_token,
    }


class ReplayLedgerError(RuntimeError):
    """Fail-closed exception raised for ANY replay ledger or checkpoint integrity/availability/replay violation."""

    def __init__(self, failure_code: str, exit_code: int = EXIT_FAIL, detail: Optional[Dict[str, Any]] = None) -> None:
        self.failure_code = failure_code
        self.exit_code = exit_code
        self.detail = detail or {}
        super().__init__(f"{failure_code}: {json.dumps(self.detail, ensure_ascii=False)}")


def _compute_ledger_entry_sha256(entry_without_hash: Dict[str, Any]) -> str:
    clean = {k: v for k, v in entry_without_hash.items() if k != "entry_sha256"}
    return sha256_bytes(canonical_json_bytes(clean))


def _compute_ledger_state_sha256(
    ledger_id: str,
    environment: str,
    sequence_number: int,
    chain_tip_sha256: str,
    consumed_count: int,
) -> str:
    return sha256_bytes(canonical_json_bytes({
        "ledger_id": ledger_id,
        "environment": environment,
        "sequence_number": sequence_number,
        "chain_tip_sha256": chain_tip_sha256,
        "consumed_count": consumed_count,
    }))


def _compute_checkpoint_entry_sha256(rec: Dict[str, Any]) -> str:
    clean = {k: v for k, v in rec.items() if k != "checkpoint_entry_sha256"}
    return sha256_bytes(canonical_json_bytes(clean))


def _validate_checkpoint_domain_separation(
    ledger_path: Path,
    checkpoint_path: Path,
    *,
    isolated_test_mode: bool,
    require_existing_checkpoint: bool = True,
) -> None:
    """
    Ensures the external checkpoint NEVER shares the same file or rollbackable parent directory
    as the replay ledger (`R1G-EDA-LEDGER-01` / `R1H-EDA-CHECKPOINT-01`). In POSIX production mode,
    also enforces root-owned non-executor-writable native POSIX custody.
    """
    l_abs = Path(os.path.abspath(str(ledger_path)))
    c_abs = Path(os.path.abspath(str(checkpoint_path)))
    if _same_fs_path(l_abs, c_abs) or _same_fs_path(l_abs.parent, c_abs.parent):
        raise ReplayLedgerError(
            "REPLAY_CHECKPOINT_SAME_TRUST_DOMAIN_FORBIDDEN",
            EXIT_FAIL,
            {
                "ledger_path": str(ledger_path),
                "checkpoint_path": str(checkpoint_path),
                "detail": "External replay checkpoint MUST reside in an independent trust domain / directory separate from replay_ledger.json.",
            },
        )
    tmp_root = Path(tempfile.gettempdir()).resolve()
    stop_at = tmp_root if str(c_abs).startswith(str(tmp_root)) else None
    sym_c = has_symlink_component(c_abs, stop_at=stop_at)
    if sym_c is not None or c_abs.is_symlink():
        raise ReplayLedgerError(
            "REPLAY_CHECKPOINT_SYMLINK_FORBIDDEN",
            EXIT_FAIL,
            {"checkpoint_path": str(checkpoint_path), "symlink": str(sym_c or c_abs)},
        )
    if is_hardlinked_file(c_abs):
        raise ReplayLedgerError("REPLAY_CHECKPOINT_HARDLINK_FORBIDDEN", EXIT_FAIL, {"checkpoint_path": str(checkpoint_path)})
    if c_abs.exists() and c_abs.is_dir():
        raise ReplayLedgerError("REPLAY_CHECKPOINT_IO_ERROR", EXIT_FAIL, {"checkpoint_path": str(checkpoint_path), "reason": "is_directory"})

    if not isolated_test_mode:
        if os.name != "posix" or fcntl is None:
            raise ReplayLedgerError(
                "REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED",
                EXIT_BLOCKED,
                {"os_name": os.name, "detail": "Production replay ledger & external checkpoint require POSIX flock & root custody."},
            )
        if require_existing_checkpoint and not c_abs.exists():
            raise ReplayLedgerError(
                "REPLAY_CHECKPOINT_MISSING_BLOCKED",
                EXIT_BLOCKED,
                {
                    "checkpoint_path": str(checkpoint_path),
                    "detail": "Independent root-owned append-only replay checkpoint is missing; production mode fails closed.",
                },
            )
        try:
            pst = c_abs.parent.lstat()
            st = c_abs.lstat() if c_abs.exists() else None
        except OSError as exc:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_IO_ERROR", EXIT_FAIL, {"error": str(exc)})
        fstype = _detect_linux_mount_fstype(c_abs if c_abs.exists() else c_abs.parent)
        if fstype in UNSUPPORTED_TRUST_ROOT_FS_TYPES or str((c_abs if c_abs.exists() else c_abs.parent).resolve()).startswith("/mnt/"):
            raise ReplayLedgerError("REPLAY_CHECKPOINT_UNSUPPORTED_FS", EXIT_BLOCKED, {"fstype": fstype})
        if pst.st_uid != 0 or (st is not None and st.st_uid != 0):
            raise ReplayLedgerError(
                "REPLAY_CHECKPOINT_NOT_ADMIN_OWNED",
                EXIT_BLOCKED,
                {"file_uid": st.st_uid if st is not None else None, "dir_uid": pst.st_uid, "required_uid": 0},
            )
        if (pst.st_mode & (stat.S_IWGRP | stat.S_IWOTH)) != 0 or (st is not None and (st.st_mode & (stat.S_IWGRP | stat.S_IWOTH)) != 0):
            raise ReplayLedgerError(
                "REPLAY_CHECKPOINT_WRITABLE_PERMISSIONS",
                EXIT_BLOCKED,
                {"file_mode": oct(st.st_mode & 0o777) if st is not None else None, "dir_mode": oct(pst.st_mode & 0o777)},
            )
        if require_existing_checkpoint and os.geteuid() != 0 and (os.access(c_abs, os.W_OK) or os.access(c_abs.parent, os.W_OK)):
            raise ReplayLedgerError("REPLAY_CHECKPOINT_WRITABLE_BY_EXECUTOR", EXIT_BLOCKED, {"checkpoint_path": str(checkpoint_path)})


@contextlib.contextmanager
def _exclusive_checkpoint_lock(checkpoint_path: Path, *, isolated_test_mode: bool) -> Iterator[None]:
    """
    Level-2 exclusive lock for checkpoint sealing (`R1H-EDA-CHECKPOINT-01`).
    MUST ALWAYS be acquired AFTER `ReplayLedger._exclusive_lock()` (Level 1) to guarantee
    strict deadlock-free total lock order across concurrent sealers and ledger writers.
    """
    if not isolated_test_mode and (os.name != "posix" or fcntl is None):
        raise ReplayLedgerError(
            "REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED",
            EXIT_BLOCKED,
            {"os_name": os.name, "detail": "Production checkpoint sealing requires POSIX fcntl.flock."},
        )
    c_abs = Path(os.path.abspath(str(checkpoint_path)))
    tmp_root = Path(tempfile.gettempdir()).resolve()
    stop_at = tmp_root if str(c_abs).startswith(str(tmp_root)) else None
    sym_c = has_symlink_component(c_abs, stop_at=stop_at)
    if sym_c is not None:
        raise ReplayLedgerError("REPLAY_CHECKPOINT_SYMLINK_FORBIDDEN", EXIT_FAIL, {"symlink": str(sym_c)})
    try:
        c_abs.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ReplayLedgerError("REPLAY_CHECKPOINT_IO_ERROR", EXIT_FAIL, {"checkpoint_path": str(checkpoint_path), "error": str(exc)})
    lock_path = c_abs.with_suffix(c_abs.suffix + ".lock")
    if lock_path.is_symlink():
        raise ReplayLedgerError("SYMLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"lock_path": str(lock_path)})
    if is_hardlinked_file(lock_path):
        raise ReplayLedgerError("HARDLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"lock_path": str(lock_path)})
    try:
        lf = lock_path.open("a+b")
    except OSError as exc:
        raise ReplayLedgerError("REPLAY_CHECKPOINT_IO_ERROR", EXIT_FAIL, {"lock_path": str(lock_path), "error": str(exc)})
    with lf:
        if fcntl is not None:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        elif msvcrt is not None:
            lf.seek(0)
            if lf.tell() == 0:
                lf.write(b"0")
                lf.flush()
            lf.seek(0)
            msvcrt.locking(lf.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
            elif msvcrt is not None:
                try:
                    lf.seek(0)
                    msvcrt.locking(lf.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass


def _parse_and_verify_checkpoint_bytes(raw: bytes, checkpoint_path: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    """
    Strictly parses and verifies an entire `halo_replay_checkpoint_v1` JSONL stream (`R1H-EDA-CHECKPOINT-01`):
      - Rejects empty files, truncated/partial writes (missing trailing LF), blank lines, corrupt JSON,
        unknown schemas, non-monotonic `checkpoint_seq`, regressed `ledger_sequence_number`, mismatched
        `consumed_count`, invalid timestamps/hashes, broken hash chains, and ANY same-sequence history conflict.
      - Validates `prev_sealed_ledger_sequence_number` / `prev_sealed_ledger_chain_tip_sha256` linkage when present.
    Returns `(all_records, latest_record, checkpoint_file_sha256)`.
    """
    if not raw or not raw.strip():
        raise ReplayLedgerError("REPLAY_CHECKPOINT_EMPTY_CORRUPT", EXIT_FAIL, {"path": str(checkpoint_path)})
    if not raw.endswith(b"\n"):
        raise ReplayLedgerError(
            "REPLAY_CHECKPOINT_TRUNCATED_OR_PARTIAL_WRITE",
            EXIT_FAIL,
            {"path": str(checkpoint_path), "bytes": len(raw), "detail": "Checkpoint file does not terminate with LF; possible mid-write crash/truncation."},
        )
    file_sha = sha256_bytes(raw)
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ReplayLedgerError("REPLAY_CHECKPOINT_CORRUPT_JSON", EXIT_FAIL, {"path": str(checkpoint_path), "error": str(exc)})
    raw_lines = decoded.splitlines()
    if not raw_lines:
        raise ReplayLedgerError("REPLAY_CHECKPOINT_EMPTY_CORRUPT", EXIT_FAIL, {"path": str(checkpoint_path)})

    prev_sha = "GENESIS"
    expected_ledger_id: Optional[str] = None
    expected_env: Optional[str] = None
    prev_ledger_seq = -1
    prev_tip: Optional[str] = None
    prev_file_sha: Optional[str] = None
    prev_consumed_count: Optional[int] = None
    records: List[Dict[str, Any]] = []
    latest: Optional[Dict[str, Any]] = None

    for idx, ln in enumerate(raw_lines):
        if not ln.strip():
            raise ReplayLedgerError("REPLAY_CHECKPOINT_CORRUPT_JSON", EXIT_FAIL, {"line_index": idx, "reason": "blank_line_in_jsonl"})
        try:
            rec = json.loads(ln)
        except Exception as exc:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_CORRUPT_JSON", EXIT_FAIL, {"line_index": idx, "error": str(exc)})
        if not isinstance(rec, dict) or rec.get("schema") not in SUPPORTED_REPLAY_CHECKPOINT_SCHEMAS:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_UNKNOWN_SCHEMA", EXIT_FAIL, {"line_index": idx, "schema": rec.get("schema") if isinstance(rec, dict) else None})
        if "schema_version" in rec and rec["schema_version"] not in {"1.0.0", "1.1.0", ACTIVE_REPLAY_CHECKPOINT_SCHEMA_VERSION}:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_UNSUPPORTED_VERSION", EXIT_FAIL, {"line_index": idx, "schema_version": rec["schema_version"]})
        cseq = rec.get("checkpoint_seq")
        lseq = rec.get("ledger_sequence_number")
        ccnt = rec.get("consumed_count")
        if isinstance(cseq, bool) or not isinstance(cseq, int) or cseq != idx:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_NON_MONOTONIC_SEQ", EXIT_FAIL, {"expected": idx, "actual": cseq})
        if isinstance(lseq, bool) or not isinstance(lseq, int) or lseq < 0 or lseq < prev_ledger_seq:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_LEDGER_SEQ_REGRESSION", EXIT_FAIL, {"prev": prev_ledger_seq, "actual": lseq})
        if isinstance(ccnt, bool) or not isinstance(ccnt, int) or ccnt != lseq:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_CONSUMED_COUNT_MISMATCH", EXIT_FAIL, {"line_index": idx, "ledger_sequence_number": lseq, "consumed_count": ccnt})
        lid = str(rec.get("ledger_id") or "").strip()
        if not lid:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_MISSING_LEDGER_ID", EXIT_FAIL, {"line_index": idx})
        if expected_ledger_id is None:
            expected_ledger_id = lid
        elif lid != expected_ledger_id:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_LEDGER_ID_CHANGED", EXIT_FAIL, {"expected": expected_ledger_id, "actual": lid})
        if "environment" in rec:
            env_val = rec["environment"]
            if env_val not in {"PRODUCTION", "ISOLATED_TEST_ONLY"}:
                raise ReplayLedgerError("REPLAY_CHECKPOINT_ENVIRONMENT_MISMATCH", EXIT_FAIL, {"line_index": idx, "environment": env_val})
            if expected_env is None:
                expected_env = env_val
            elif env_val != expected_env:
                raise ReplayLedgerError("REPLAY_CHECKPOINT_ENVIRONMENT_MISMATCH", EXIT_FAIL, {"expected": expected_env, "actual": env_val})
        if parse_iso_utc(rec.get("recorded_utc")) is None:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_INVALID_TIMESTAMP", EXIT_FAIL, {"line_index": idx, "recorded_utc": rec.get("recorded_utc")})
        if rec.get("prev_checkpoint_sha256") != prev_sha:
            raise ReplayLedgerError("REPLAY_CHECKPOINT_CHAIN_BROKEN", EXIT_FAIL, {"line_index": idx})
        if not is_valid_sha256(rec.get("ledger_file_sha256")) or not is_valid_sha256(rec.get("checkpoint_entry_sha256")):
            raise ReplayLedgerError("REPLAY_CHECKPOINT_INVALID_HASH", EXIT_FAIL, {"line_index": idx})
        tip = rec.get("ledger_chain_tip_sha256")
        if lseq == 0:
            if tip != "GENESIS":
                raise ReplayLedgerError("REPLAY_CHECKPOINT_INVALID_GENESIS_TIP", EXIT_FAIL, {"line_index": idx, "tip": tip})
        elif not is_valid_sha256(tip):
            raise ReplayLedgerError("REPLAY_CHECKPOINT_INVALID_TIP_HASH", EXIT_FAIL, {"line_index": idx, "tip": tip})

        # R1H-EDA-CHECKPOINT-01: Reject ANY same-sequence equivocation / fork inside checkpoint history!
        if idx > 0 and lseq == prev_ledger_seq:
            if (
                str(tip).lower() != str(prev_tip).lower()
                or str(rec["ledger_file_sha256"]).lower() != str(prev_file_sha).lower()
                or ccnt != prev_consumed_count
            ):
                raise ReplayLedgerError(
                    "REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT",
                    EXIT_FAIL,
                    {
                        "line_index": idx,
                        "ledger_sequence_number": lseq,
                        "prev_tip": prev_tip,
                        "actual_tip": tip,
                        "prev_file_sha256": prev_file_sha,
                        "actual_file_sha256": rec["ledger_file_sha256"],
                    },
                )

        # Validate explicit previous-sealed-ledger continuity fields when present (schema_version >= 1.1.0)
        if "prev_sealed_ledger_sequence_number" in rec or "prev_sealed_ledger_chain_tip_sha256" in rec:
            p_lseq_f = rec.get("prev_sealed_ledger_sequence_number")
            p_ltip_f = rec.get("prev_sealed_ledger_chain_tip_sha256")
            if idx == 0:
                if p_lseq_f is not None or p_ltip_f != "GENESIS":
                    raise ReplayLedgerError(
                        "REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED",
                        EXIT_FAIL,
                        {"line_index": idx, "reason": "invalid_genesis_prev_sealed_link"},
                    )
            else:
                if isinstance(p_lseq_f, bool) or p_lseq_f != prev_ledger_seq or str(p_ltip_f).lower() != str(prev_tip).lower():
                    raise ReplayLedgerError(
                        "REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED",
                        EXIT_FAIL,
                        {
                            "line_index": idx,
                            "expected_prev_seq": prev_ledger_seq,
                            "actual_prev_seq": p_lseq_f,
                            "expected_prev_tip": prev_tip,
                            "actual_prev_tip": p_ltip_f,
                        },
                    )

        calc_sha = _compute_checkpoint_entry_sha256(rec)
        if calc_sha.lower() != str(rec["checkpoint_entry_sha256"]).lower():
            raise ReplayLedgerError("REPLAY_CHECKPOINT_ENTRY_TAMPERED", EXIT_FAIL, {"line_index": idx})
        prev_sha = calc_sha
        prev_ledger_seq = lseq
        prev_tip = str(tip)
        prev_file_sha = str(rec["ledger_file_sha256"]).lower()
        prev_consumed_count = ccnt
        records.append(rec)
        latest = rec

    assert latest is not None
    return records, latest, file_sha


def _load_and_verify_external_checkpoint_full(
    checkpoint_path: Path,
    *,
    isolated_test_mode: Optional[bool] = None,
    require_durability_proof: bool = True,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    try:
        raw = checkpoint_path.read_bytes()
    except OSError as exc:
        raise ReplayLedgerError("REPLAY_CHECKPOINT_IO_ERROR", EXIT_FAIL, {"path": str(checkpoint_path), "error": str(exc)})
    records, latest, file_sha = _parse_and_verify_checkpoint_bytes(raw, checkpoint_path)
    if require_durability_proof:
        eff_iso = isolated_test_mode if isolated_test_mode is not None else True
        if isolated_test_mode is False and (os.name != "posix" or fcntl is None):
            raise ReplayLedgerError(
                "REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED",
                EXIT_BLOCKED,
                {"os_name": os.name, "detail": "Production checkpoint verification requires POSIX durability semantics."},
            )
        is_durable, proof_state, proof_doc = _inspect_durability_proof(
            checkpoint_path, raw, isolated_test_mode=eff_iso
        )
        if not is_durable:
            raise ReplayLedgerError(
                "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
                EXIT_BLOCKED,
                {
                    "checkpoint_path": str(checkpoint_path),
                    "durability_state": proof_state,
                    "proof": proof_doc,
                    "detail": "External checkpoint durability is NOT proven (post-replace dir_fd fsync pending, missing, or mismatched); readable content alone is never treated as durability proof.",
                },
            )
    return records, latest, file_sha


def load_and_verify_external_checkpoint(
    checkpoint_path: Path,
    *,
    isolated_test_mode: Optional[bool] = None,
) -> Tuple[Dict[str, Any], str]:
    """
    Strictly parses, hash-chain-verifies, and durability-proof-verifies an append-only
    `halo_replay_checkpoint_v1` JSONL file (`R1H-EDA-CHECKPOINT-01` / `R1I-EDA-DIRFSYNC-01`).
    Returns `(latest_checkpoint_record, checkpoint_file_sha256)`. Fails closed on ANY anomaly
    or unproven post-replace directory fsync state (even across process restarts).
    """
    _, latest, file_sha = _load_and_verify_external_checkpoint_full(
        checkpoint_path,
        isolated_test_mode=isolated_test_mode,
        require_durability_proof=True,
    )
    return latest, file_sha


def _verify_ledger_prefix_continuity(state: Dict[str, Any], records: Sequence[Dict[str, Any]]) -> None:
    """
    Cryptographically proves (`R1H-EDA-CHECKPOINT-01`) that the hash-chained `consumed` history of `state`
    strictly extends EVERY previously sealed checkpoint record in `records` without dropping, replacing,
    or rewriting any historical consumed entry.
    """
    consumed = state["consumed"]
    ledger_seq = int(state["sequence_number"])
    for cp in records:
        if cp["ledger_id"] != state["ledger_id"]:
            raise ReplayLedgerError(
                "REPLAY_LEDGER_ID_MISMATCH_CHECKPOINT",
                EXIT_FAIL,
                {"ledger_id": state["ledger_id"], "checkpoint_ledger_id": cp["ledger_id"], "checkpoint_seq": cp["checkpoint_seq"]},
            )
        if cp.get("environment") is not None and cp["environment"] != state["environment"]:
            raise ReplayLedgerError(
                "REPLAY_CHECKPOINT_ENVIRONMENT_MISMATCH",
                EXIT_FAIL,
                {"ledger_env": state["environment"], "checkpoint_env": cp["environment"], "checkpoint_seq": cp["checkpoint_seq"]},
            )
        cp_seq = int(cp["ledger_sequence_number"])
        cp_tip = str(cp["ledger_chain_tip_sha256"])
        if ledger_seq < cp_seq:
            raise ReplayLedgerError(
                "REPLAY_LEDGER_ROLLBACK_OR_TRUNCATION_DETECTED",
                EXIT_FAIL,
                {"ledger_seq": ledger_seq, "checkpoint_seq": cp_seq},
            )
        if cp_seq == 0:
            if cp_tip != "GENESIS":
                raise ReplayLedgerError("REPLAY_CHECKPOINT_INVALID_GENESIS_TIP", EXIT_FAIL, {"checkpoint_seq": cp["checkpoint_seq"], "tip": cp_tip})
        else:
            if cp_seq > len(consumed):
                raise ReplayLedgerError(
                    "REPLAY_LEDGER_ROLLBACK_OR_TRUNCATION_DETECTED",
                    EXIT_FAIL,
                    {"ledger_consumed_count": len(consumed), "checkpoint_seq": cp_seq},
                )
            act_entry_tip = str(consumed[cp_seq - 1].get("entry_sha256") or "")
            if act_entry_tip.lower() != cp_tip.lower():
                raise ReplayLedgerError(
                    "REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED",
                    EXIT_FAIL,
                    {
                        "checkpoint_seq": cp["checkpoint_seq"],
                        "sealed_ledger_sequence_number": cp_seq,
                        "expected_sealed_chain_tip_sha256": cp_tip,
                        "actual_ledger_prefix_tip_sha256": act_entry_tip,
                        "detail": "Current ledger history diverges from previously sealed checkpoint prefix; historical entry replacement or fork rejected fail-closed.",
                    },
                )


def _map_atomic_write_error(
    exc: BaseException,
    *,
    kind: str,
    target_path: Path,
) -> ReplayLedgerError:
    prefix = "REPLAY_CHECKPOINT" if kind == "checkpoint" else "REPLAY_LEDGER"
    path_key = "checkpoint_path" if kind == "checkpoint" else "path"
    if isinstance(exc, AtomicWriteStageError):
        if exc.dest_mutated or exc.proof_state_uncertain:
            return ReplayLedgerError(
                f"{prefix}_DIR_FSYNC_UNPROVEN_BLOCKED",
                EXIT_BLOCKED,
                {
                    path_key: str(target_path),
                    "failure_stage": exc.stage,
                    "dest_mutated": exc.dest_mutated,
                    "post_replace_uncertain": exc.dest_mutated,
                    "proof_state_uncertain": exc.proof_state_uncertain,
                    "recovery_required": True,
                    "error": str(exc),
                    "detail": (
                        "Durability proof or directory fsync state is unproven/uncertain; further writes "
                        "and idempotent success are blocked fail-closed until verified locked recovery "
                        "re-validates history and completes real persistence."
                    ),
                },
            )
        return ReplayLedgerError(
            f"{prefix}_PERSISTENCE_FAILED",
            EXIT_FAIL,
            {
                path_key: str(target_path),
                "failure_stage": exc.stage,
                "dest_mutated": False,
                "post_replace_uncertain": False,
                "proof_state_uncertain": False,
                "recovery_required": False,
                "error": str(exc),
            },
        )
    return ReplayLedgerError(
        f"{prefix}_PERSISTENCE_FAILED",
        EXIT_FAIL,
        {
            path_key: str(target_path),
            "failure_stage": "IO_OR_PERMISSION",
            "dest_mutated": False,
            "post_replace_uncertain": False,
            "proof_state_uncertain": False,
            "error": str(exc),
        },
    )


def append_external_checkpoint_record(
    ledger_path: Path,
    checkpoint_path: Path,
    *,
    isolated_test_mode: bool = False,
) -> Dict[str, Any]:
    """
    Privileged host-admin / independent-domain helper that seals the current validated state of
    `ledger_path` (`halo_replay_ledger_v4`) onto the append-only external checkpoint JSONL
    (`R1G-EDA-LEDGER-01` / `R1H-EDA-CHECKPOINT-01` / `R1I-EDA-DIRFSYNC-01`, v3.2.6):
      1. Enforces strict domain separation (`checkpoint_path.parent != ledger_path.parent`), anti-symlink/hardlink,
         and POSIX production lock + root custody semantics.
      2. Acquires deadlock-free dual exclusive locks (`Level 1: ledger.lock` -> `Level 2: checkpoint.lock`)
         and reads `ledger_path` and `checkpoint_path` ONCE each (zero TOCTOU).
      3. Rejects legacy ledgers, unresolved `pending_commits`, unproven ledger durability, `ledger_id`/env drift,
         and sequence rollback.
      4. Same `ledger_sequence_number`:
         - Rejects ANY conflicting tip/file_sha/consumed_count (`REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT`).
         - If `<cp>.durability.json` proves `DURABLY_COMMITTED`: returns `dict(latest)` as a pure 0-byte idempotent no-op.
         - If `<cp>.durability.json` holds matching `PENDING_REPLACE_AND_DIR_FSYNC` (post-replace dir_fd fsync failed
           previously): re-verifies full history and actually executes `os.fsync(file_fd)` + `os.fsync(dir_fd)` +
           `DURABLY_COMMITTED` commit; fails closed (`REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED`, rc=3) if fault persists!
         - NEVER treats readable content, matching seq, or process restart as durability proof!
      5. New `ledger_sequence_number > latest`: requires existing checkpoint to be durably committed (or recovers a
         matching pre-replace pending intent), verifies full historical prefix continuity across EVERY sealed checkpoint,
         and commits via 3-stage `_atomic_write_bytes_no_follow(..., track_durability_proof=True)`.
    """
    _validate_checkpoint_domain_separation(
        ledger_path,
        checkpoint_path,
        isolated_test_mode=isolated_test_mode,
        require_existing_checkpoint=False,
    )
    ok_lp, err_lp, det_lp = validate_replay_ledger_path(
        ledger_path,
        input_paths=[checkpoint_path],
        isolated_test_mode=isolated_test_mode,
    )
    if not ok_lp:
        raise ReplayLedgerError(err_lp or "REPLAY_LEDGER_PATH_INVALID", EXIT_FAIL, det_lp)

    rl = ReplayLedger(ledger_path, isolated_test_mode=isolated_test_mode, checkpoint_path=None)
    with rl._exclusive_lock():
        with _exclusive_checkpoint_lock(checkpoint_path, isolated_test_mode=isolated_test_mode):
            if ledger_path.is_symlink():
                raise ReplayLedgerError("SYMLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"path": str(ledger_path)})
            if is_hardlinked_file(ledger_path):
                raise ReplayLedgerError("HARDLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"path": str(ledger_path)})
            if checkpoint_path.is_symlink() or is_hardlinked_file(checkpoint_path):
                raise ReplayLedgerError("REPLAY_CHECKPOINT_SYMLINK_OR_HARDLINK_FORBIDDEN", EXIT_FAIL, {"path": str(checkpoint_path)})
            if not ledger_path.exists():
                raise ReplayLedgerError("REPLAY_LEDGER_MISSING_FILE", EXIT_FAIL, {"path": str(ledger_path)})

            try:
                raw_ledger = ledger_path.read_bytes()
            except OSError as exc:
                raise ReplayLedgerError("REPLAY_LEDGER_IO_ERROR", EXIT_FAIL, {"path": str(ledger_path), "error": str(exc)})
            state = rl._parse_and_validate_bytes(raw_ledger)
            if state.get("is_legacy"):
                raise ReplayLedgerError("REPLAY_LEDGER_UNAUTHORIZED_LEGACY_MIGRATION", EXIT_BLOCKED, {"schema": state.get("schema")})
            if state["pending_commits"]:
                raise ReplayLedgerError(
                    "REPLAY_LEDGER_UNCERTAIN_CRASH_STATE_BLOCKED",
                    EXIT_BLOCKED,
                    {
                        "path": str(ledger_path),
                        "pending_tx_ids": [p["tx_id"] for p in state["pending_commits"]],
                        "detail": "Cannot seal checkpoint while ledger holds unresolved pending_commits; run crash recovery first.",
                    },
                )
            def _assert_ledger_durable() -> None:
                require_led_proof = (
                    (not isolated_test_mode)
                    or bool(state["raw_doc"].get("durability_proof_required"))
                    or durability_proof_path_for(ledger_path).exists()
                    or durability_barrier_path_for(ledger_path).exists()
                )
                if require_led_proof:
                    l_dur, l_pstate, l_pdoc = _inspect_durability_proof(ledger_path, raw_ledger, isolated_test_mode=isolated_test_mode)
                    if not l_dur:
                        raise ReplayLedgerError(
                            "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED",
                            EXIT_BLOCKED,
                            {
                                "path": str(ledger_path),
                                "durability_state": l_pstate,
                                "proof": l_pdoc,
                                "detail": "Cannot seal checkpoint from a replay ledger whose own durability is unproven; run recover_replay_ledger_crash_state() first.",
                            },
                        )

            ledger_sha = state["ledger_file_sha256"]

            existing_raw = b""
            prev_sha = "GENESIS"
            next_cseq = 0
            prev_lseq: Optional[int] = None
            prev_ltip = "GENESIS"

            if checkpoint_path.exists():
                try:
                    existing_raw = checkpoint_path.read_bytes()
                except OSError as exc:
                    raise ReplayLedgerError("REPLAY_CHECKPOINT_IO_ERROR", EXIT_FAIL, {"path": str(checkpoint_path), "error": str(exc)})
                records, latest, cp_file_sha = _parse_and_verify_checkpoint_bytes(existing_raw, checkpoint_path)
                cp_dur, cp_pstate, cp_pdoc = _inspect_durability_proof(checkpoint_path, existing_raw, isolated_test_mode=isolated_test_mode)

                if latest["ledger_id"] != state["ledger_id"]:
                    raise ReplayLedgerError(
                        "REPLAY_LEDGER_ID_MISMATCH_CHECKPOINT",
                        EXIT_FAIL,
                        {"ledger_id": state["ledger_id"], "checkpoint_ledger_id": latest["ledger_id"]},
                    )
                if latest.get("environment") is not None and latest["environment"] != state["environment"]:
                    raise ReplayLedgerError(
                        "REPLAY_CHECKPOINT_ENVIRONMENT_MISMATCH",
                        EXIT_FAIL,
                        {"ledger_env": state["environment"], "checkpoint_env": latest["environment"]},
                    )
                if state["sequence_number"] < latest["ledger_sequence_number"]:
                    raise ReplayLedgerError(
                        "REPLAY_LEDGER_ROLLBACK_OR_TRUNCATION_DETECTED",
                        EXIT_FAIL,
                        {"ledger_seq": state["sequence_number"], "checkpoint_seq": latest["ledger_sequence_number"]},
                    )

                if state["sequence_number"] == latest["ledger_sequence_number"]:
                    same_tip = str(state["chain_tip_sha256"]).lower() == str(latest["ledger_chain_tip_sha256"]).lower()
                    same_file = str(ledger_sha).lower() == str(latest["ledger_file_sha256"]).lower()
                    same_cnt = len(state["consumed"]) == int(latest["consumed_count"])
                    if not (same_tip and same_file and same_cnt):
                        raise ReplayLedgerError(
                            "REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT",
                            EXIT_FAIL,
                            {
                                "ledger_id": state["ledger_id"],
                                "sequence_number": state["sequence_number"],
                                "sealed_tip_sha256": latest["ledger_chain_tip_sha256"],
                                "candidate_tip_sha256": state["chain_tip_sha256"],
                                "sealed_file_sha256": latest["ledger_file_sha256"],
                                "candidate_file_sha256": ledger_sha,
                                "detail": "Refused to seal conflicting ledger history at an already-sealed sequence_number.",
                            },
                        )
                    _verify_ledger_prefix_continuity(state, records)
                    _assert_ledger_durable()
                    # R1I-EDA-DIRFSYNC-01: Idempotent no-op ONLY if durability is ALREADY proven!
                    if cp_dur:
                        return dict(latest)
                    # Otherwise, allow locked verified recovery ONLY when matching PENDING/BARRIER proof exists!
                    if (
                        cp_pstate in ("PENDING_REPLACE_AND_DIR_FSYNC", "PROOF_COMMIT_DIR_FSYNC_PENDING")
                        and cp_pdoc is not None
                        and (
                            str(cp_pdoc.get("target_file_sha256") or "").lower() == cp_file_sha.lower()
                            or str(cp_pdoc.get("prev_file_sha256") or "").lower() == cp_file_sha.lower()
                        )
                    ):
                        try:
                            _complete_pending_durability_commit(
                                checkpoint_path,
                                existing_raw,
                                prev_file_sha256=cp_pdoc.get("prev_file_sha256"),
                                isolated_test_mode=isolated_test_mode,
                            )
                        except (AtomicWriteStageError, OSError, PermissionError) as exc:
                            raise _map_atomic_write_error(exc, kind="checkpoint", target_path=checkpoint_path)
                        return dict(latest)
                    raise ReplayLedgerError(
                        "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
                        EXIT_BLOCKED,
                        {
                            "checkpoint_path": str(checkpoint_path),
                            "durability_state": cp_pstate,
                            "proof": cp_pdoc,
                            "detail": "Same-sequence checkpoint content matched, but durability is NOT proven; refusing false idempotent success.",
                        },
                    )

                # state["sequence_number"] > latest["ledger_sequence_number"]:
                _verify_ledger_prefix_continuity(state, records)
                _assert_ledger_durable()
                if not cp_dur:
                    # Recover pending/barrier proof where checkpoint still holds exact prev_file_sha256 or target_file_sha256
                    if (
                        cp_pstate in ("PENDING_REPLACE_AND_DIR_FSYNC", "PROOF_COMMIT_DIR_FSYNC_PENDING")
                        and cp_pdoc is not None
                        and (
                            str(cp_pdoc.get("prev_file_sha256") or "").lower() == cp_file_sha.lower()
                            or str(cp_pdoc.get("target_file_sha256") or "").lower() == cp_file_sha.lower()
                        )
                    ):
                        try:
                            _complete_pending_durability_commit(
                                checkpoint_path,
                                existing_raw,
                                prev_file_sha256=cp_pdoc.get("prev_file_sha256"),
                                isolated_test_mode=isolated_test_mode,
                            )
                        except (AtomicWriteStageError, OSError, PermissionError) as exc:
                            raise _map_atomic_write_error(exc, kind="checkpoint", target_path=checkpoint_path)
                    else:
                        raise ReplayLedgerError(
                            "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
                            EXIT_BLOCKED,
                            {
                                "checkpoint_path": str(checkpoint_path),
                                "durability_state": cp_pstate,
                                "proof": cp_pdoc,
                                "detail": "Prior checkpoint durability is unproven; refusing to advance checkpoint until prior durability is verified.",
                            },
                        )

                prev_sha = latest["checkpoint_entry_sha256"]
                next_cseq = latest["checkpoint_seq"] + 1
                prev_lseq = int(latest["ledger_sequence_number"])
                prev_ltip = str(latest["ledger_chain_tip_sha256"])
            else:
                _assert_ledger_durable()

            rec: Dict[str, Any] = {
                "schema": "halo_replay_checkpoint_v1",
                "schema_version": ACTIVE_REPLAY_CHECKPOINT_SCHEMA_VERSION,
                "checkpoint_seq": next_cseq,
                "ledger_id": state["ledger_id"],
                "environment": state["environment"],
                "ledger_sequence_number": state["sequence_number"],
                "ledger_chain_tip_sha256": state["chain_tip_sha256"],
                "ledger_file_sha256": ledger_sha,
                "consumed_count": len(state["consumed"]),
                "prev_sealed_ledger_sequence_number": prev_lseq,
                "prev_sealed_ledger_chain_tip_sha256": prev_ltip,
                "prev_checkpoint_sha256": prev_sha,
                "recorded_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            rec["checkpoint_entry_sha256"] = _compute_checkpoint_entry_sha256(rec)
            line = (json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
            new_payload = existing_raw + line
            try:
                _atomic_write_bytes_no_follow(
                    checkpoint_path,
                    new_payload,
                    strict_dir_fsync=True,
                    track_durability_proof=True,
                )
            except (AtomicWriteStageError, OSError, PermissionError) as exc:
                raise _map_atomic_write_error(exc, kind="checkpoint", target_path=checkpoint_path)
            return rec


def recover_external_checkpoint_durability(
    ledger_path: Path,
    checkpoint_path: Path,
    *,
    isolated_test_mode: bool = False,
) -> Dict[str, Any]:
    """
    Explicit locked durability recovery helper for `checkpoint_path` (`R1I-EDA-DIRFSYNC-01` v3.2.6 /
    `R1K-EDA-PROOF-01..03` v3.2.7).
    Acquires locks in strict canonical order (`Level 1: ledger.lock -> Level 2: checkpoint.lock`),
    MUST verify before recovering checkpoint durability:
      1. Neither `ledger_path` nor `checkpoint_path` is a symlink/hardlink; domain separation holds.
      2. Ledger parses strictly as `halo_replay_ledger_v4` (non-legacy) with `pending_commits == []`.
      3. Ledger's OWN durability proof is confirmed (`DURABLY_COMMITTED`; fails closed with
         `REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED` rc=3 if ledger is pending/unproven!).
      4. Full identity (`ledger_id`, `environment`) and cryptographic prefix history continuity hold.
      5. Executes real `os.fsync(cp_fd)` + `os.fsync(dir_fd)` + atomic barrier-guarded proof commit.
    Honestly reports `checkpoint_seal_required` & `sync_status` (`SYNC_PENDING` if ledger leads checkpoint).
    """
    _validate_checkpoint_domain_separation(
        ledger_path,
        checkpoint_path,
        isolated_test_mode=isolated_test_mode,
        require_existing_checkpoint=True,
    )
    rl = ReplayLedger(ledger_path, isolated_test_mode=isolated_test_mode, checkpoint_path=None)
    with rl._exclusive_lock():
        with _exclusive_checkpoint_lock(checkpoint_path, isolated_test_mode=isolated_test_mode):
            if ledger_path.is_symlink():
                raise ReplayLedgerError("SYMLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"path": str(ledger_path)})
            if is_hardlinked_file(ledger_path):
                raise ReplayLedgerError("HARDLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"path": str(ledger_path)})
            if checkpoint_path.is_symlink() or is_hardlinked_file(checkpoint_path):
                raise ReplayLedgerError("REPLAY_CHECKPOINT_SYMLINK_OR_HARDLINK_FORBIDDEN", EXIT_FAIL, {"path": str(checkpoint_path)})
            if not ledger_path.exists():
                raise ReplayLedgerError("REPLAY_LEDGER_MISSING_FILE", EXIT_FAIL, {"path": str(ledger_path)})
            if not checkpoint_path.exists():
                raise ReplayLedgerError("REPLAY_CHECKPOINT_MISSING_BLOCKED", EXIT_BLOCKED, {"checkpoint_path": str(checkpoint_path)})
            try:
                raw_ledger = ledger_path.read_bytes()
            except OSError as exc:
                raise ReplayLedgerError("REPLAY_LEDGER_IO_ERROR", EXIT_FAIL, {"path": str(ledger_path), "error": str(exc)})
            state = rl._parse_and_validate_bytes(raw_ledger)
            if state.get("is_legacy"):
                raise ReplayLedgerError("REPLAY_LEDGER_UNAUTHORIZED_LEGACY_MIGRATION", EXIT_BLOCKED, {})

            # R1K-EDA-PROOF-03: Block checkpoint recovery if ledger holds unresolved pending_commits!
            if state["pending_commits"]:
                raise ReplayLedgerError(
                    "REPLAY_LEDGER_UNCERTAIN_CRASH_STATE_BLOCKED",
                    EXIT_BLOCKED,
                    {
                        "path": str(ledger_path),
                        "pending_tx_ids": [p["tx_id"] for p in state["pending_commits"]],
                        "detail": "Cannot recover external checkpoint durability while replay ledger holds unresolved pending_commits; run recover_replay_ledger_crash_state() first.",
                    },
                )

            # R1K-EDA-PROOF-03: Block checkpoint recovery unless ledger's OWN durability proof is confirmed!
            require_led_proof = (
                (not isolated_test_mode)
                or bool(state["raw_doc"].get("durability_proof_required"))
                or durability_proof_path_for(ledger_path).exists()
                or durability_barrier_path_for(ledger_path).exists()
            )
            if require_led_proof:
                l_dur, l_pstate, l_pdoc = _inspect_durability_proof(
                    ledger_path, raw_ledger, isolated_test_mode=isolated_test_mode
                )
                if not l_dur:
                    raise ReplayLedgerError(
                        "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED",
                        EXIT_BLOCKED,
                        {
                            "path": str(ledger_path),
                            "durability_state": l_pstate,
                            "proof": l_pdoc,
                            "detail": "Cannot recover external checkpoint durability while replay ledger durability is unproven; run recover_replay_ledger_crash_state() first.",
                        },
                    )

            try:
                existing_raw = checkpoint_path.read_bytes()
            except OSError as exc:
                raise ReplayLedgerError("REPLAY_CHECKPOINT_IO_ERROR", EXIT_FAIL, {"path": str(checkpoint_path), "error": str(exc)})
            records, latest, cp_file_sha = _parse_and_verify_checkpoint_bytes(existing_raw, checkpoint_path)
            _verify_ledger_prefix_continuity(state, records)

            led_seq = int(state["sequence_number"])
            cp_seq = int(latest["ledger_sequence_number"])
            cp_seal_req = led_seq > cp_seq
            sync_status = "SYNC_PENDING" if cp_seal_req else "SYNCED"

            cp_dur, cp_pstate, cp_pdoc = _inspect_durability_proof(checkpoint_path, existing_raw, isolated_test_mode=isolated_test_mode)
            if cp_dur:
                return {
                    "status": "SYNC_PENDING" if cp_seal_req else "CLEAN_ALREADY_DURABLE",
                    "sync_status": sync_status,
                    "checkpoint_seal_required": cp_seal_req,
                    "ledger_sequence_number": led_seq,
                    "checkpoint_ledger_sequence_number": cp_seq,
                    "checkpoint_record": dict(latest),
                    "durability_proof": cp_pdoc,
                }
            if (
                cp_pstate in ("PENDING_REPLACE_AND_DIR_FSYNC", "PROOF_COMMIT_DIR_FSYNC_PENDING")
                and cp_pdoc is not None
                and (
                    str(cp_pdoc.get("target_file_sha256") or "").lower() == cp_file_sha.lower()
                    or str(cp_pdoc.get("prev_file_sha256") or "").lower() == cp_file_sha.lower()
                )
            ):
                if led_seq == cp_seq:
                    if (
                        str(state["chain_tip_sha256"]).lower() != str(latest["ledger_chain_tip_sha256"]).lower()
                        or str(state["ledger_file_sha256"]).lower() != str(latest["ledger_file_sha256"]).lower()
                        or len(state["consumed"]) != int(latest["consumed_count"])
                    ):
                        raise ReplayLedgerError("REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT", EXIT_FAIL, {})
                matched_kind = (
                    "TARGET_STATE"
                    if str(cp_pdoc.get("target_file_sha256") or "").lower() == cp_file_sha.lower()
                    else "PRIOR_STATE"
                )
                try:
                    proof = _complete_pending_durability_commit(
                        checkpoint_path,
                        existing_raw,
                        prev_file_sha256=cp_pdoc.get("prev_file_sha256"),
                        isolated_test_mode=isolated_test_mode,
                    )
                except (AtomicWriteStageError, OSError, PermissionError) as exc:
                    raise _map_atomic_write_error(exc, kind="checkpoint", target_path=checkpoint_path)
                return {
                    "status": "RECOVERED",
                    "sync_status": sync_status,
                    "checkpoint_seal_required": cp_seal_req,
                    "recovered_state_kind": matched_kind,
                    "ledger_sequence_number": led_seq,
                    "checkpoint_ledger_sequence_number": cp_seq,
                    "action": "CONFIRMED_PENDING_CHECKPOINT_DIR_FSYNC",
                    "checkpoint_record": dict(latest),
                    "durability_proof": proof,
                }
            raise ReplayLedgerError(
                "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
                EXIT_BLOCKED,
                {"checkpoint_path": str(checkpoint_path), "durability_state": cp_pstate, "proof": cp_pdoc},
            )


class ReplayLedger:
    """
    Fail-closed, lock-protected, hash-chained continuous anti-replay ledger (`R1G-EDA-LEDGER-01`, v3.2.4):
      - Strict schema (`halo_replay_ledger_v4`), record field/type, chain-hash, and global uniqueness validation.
      - NEVER converts corrupted JSON, empty files, unknown schemas, invalid structures, I/O errors,
        unexpected missing ledgers, or checkpoint mismatches into `[]` or unconsumed `False`.
      - Enforces POSIX `fcntl.flock(LOCK_EX)` in production (blocks lock-free Windows production execution).
      - Supports two-phase WAL reservation (`reserve_for_commit` -> `finalize_consumed` / verified rollback)
        and conservative crash-state blocking (`REPLAY_LEDGER_UNCERTAIN_CRASH_STATE_BLOCKED`).
    """

    def __init__(
        self,
        path: Path,
        *,
        isolated_test_mode: bool = False,
        checkpoint_path: Optional[Path] = None,
    ) -> None:
        self.path = path
        self.isolated_test_mode = isolated_test_mode
        if not isolated_test_mode:
            if checkpoint_path is not None and not _same_fs_path(checkpoint_path, DEFAULT_PRODUCTION_REPLAY_CHECKPOINT):
                raise ReplayLedgerError(
                    "REPLAY_CHECKPOINT_OVERRIDE_FORBIDDEN_IN_PRODUCTION",
                    EXIT_FAIL,
                    {"provided": str(checkpoint_path), "pinned": str(DEFAULT_PRODUCTION_REPLAY_CHECKPOINT)},
                )
            self.checkpoint_path: Optional[Path] = DEFAULT_PRODUCTION_REPLAY_CHECKPOINT
        else:
            self.checkpoint_path = checkpoint_path

    def _assert_platform_lock_supported(self) -> None:
        if not self.isolated_test_mode and (os.name != "posix" or fcntl is None):
            raise ReplayLedgerError(
                "REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED",
                EXIT_BLOCKED,
                {
                    "os_name": os.name,
                    "fcntl_available": fcntl is not None,
                    "detail": "Production replay ledger requires POSIX fcntl.flock & durable atomic rename semantics; Windows production execution is blocked.",
                },
            )

    @contextlib.contextmanager
    def _exclusive_lock(self) -> Iterator[None]:
        self._assert_platform_lock_supported()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.path.with_suffix(self.path.suffix + ".lock")
        if lock_path.is_symlink():
            raise ReplayLedgerError("SYMLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"lock_path": str(lock_path)})
        if is_hardlinked_file(lock_path):
            raise ReplayLedgerError("HARDLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"lock_path": str(lock_path)})
        with lock_path.open("a+b") as lf:
            if fcntl is not None:
                fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            elif msvcrt is not None:
                lf.seek(0)
                if lf.tell() == 0:
                    lf.write(b"0")
                    lf.flush()
                lf.seek(0)
                msvcrt.locking(lf.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                if fcntl is not None:
                    fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
                elif msvcrt is not None:
                    try:
                        lf.seek(0)
                        msvcrt.locking(lf.fileno(), msvcrt.LK_UNLCK, 1)
                    except OSError:
                        pass

    def _validate_consumed_entry_common(
        self,
        ent: Any,
        idx: int,
        seen_nonces: Set[str],
        seen_aids: Set[str],
        seen_auths: Set[str],
        *,
        is_v4: bool,
    ) -> Tuple[str, str, str]:
        if not isinstance(ent, dict):
            raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "reason": "entry_not_dict"})
        aid = ent.get("approval_id")
        nonce = ent.get("nonce")
        auth_sha = ent.get("auth_manifest_sha256")
        op = ent.get("operation_type")
        tsha = ent.get("target_sha256")
        txid = ent.get("transaction_id")
        cutc = ent.get("consumed_utc")

        if not isinstance(aid, str) or not aid.strip():
            raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "field": "approval_id"})
        if not isinstance(nonce, str) or not nonce.strip():
            raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "field": "nonce"})
        if not is_valid_sha256(auth_sha):
            raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "field": "auth_manifest_sha256"})
        if not isinstance(op, str) or op not in SUPPORTED_MUTATION_OPERATIONS:
            raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "field": "operation_type", "actual": op})
        if not is_valid_sha256(tsha):
            raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "field": "target_sha256"})
        if not isinstance(txid, str) or not txid.strip():
            raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "field": "transaction_id"})
        if parse_iso_utc(cutc) is None:
            raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "field": "consumed_utc"})

        if is_v4 and not bool(ent.get("migrated_legacy", False)):
            if ent.get("approval_namespace") not in SUPPORTED_APPROVAL_NAMESPACES:
                raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "field": "approval_namespace"})
            if ent.get("target_class") not in SUPPORTED_TARGET_CLASSES:
                raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "field": "target_class"})
            if not isinstance(ent.get("admission_stage"), str) or not str(ent.get("admission_stage")).strip():
                raise ReplayLedgerError("REPLAY_LEDGER_INVALID_RECORD_SCHEMA", EXIT_FAIL, {"index": idx, "field": "admission_stage"})

        auth_norm = str(auth_sha).lower()
        if nonce in seen_nonces or aid in seen_aids or auth_norm in seen_auths:
            raise ReplayLedgerError(
                "REPLAY_LEDGER_DUPLICATE_IDENTITY_CORRUPT",
                EXIT_FAIL,
                {"index": idx, "approval_id": aid, "nonce": nonce, "auth_manifest_sha256": auth_norm},
            )
        seen_nonces.add(nonce)
        seen_aids.add(aid)
        seen_auths.add(auth_norm)
        return aid, nonce, auth_norm

    def _parse_and_validate_bytes(self, raw: bytes) -> Dict[str, Any]:
        if len(raw) == 0 or not raw.strip():
            raise ReplayLedgerError("REPLAY_LEDGER_EMPTY_FILE", EXIT_FAIL, {"path": str(self.path), "bytes": len(raw)})
        raw_sha = sha256_bytes(raw)
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise ReplayLedgerError(
                "REPLAY_LEDGER_CORRUPT_JSON",
                EXIT_FAIL,
                {"path": str(self.path), "raw_sha256": raw_sha, "error": str(exc)},
            )
        if not isinstance(data, dict):
            raise ReplayLedgerError("REPLAY_LEDGER_INVALID_ROOT_TYPE", EXIT_FAIL, {"path": str(self.path), "raw_sha256": raw_sha})

        schema = data.get("schema")
        if schema == ACTIVE_REPLAY_LEDGER_SCHEMA:
            if data.get("schema_version") != ACTIVE_REPLAY_LEDGER_VERSION:
                raise ReplayLedgerError("REPLAY_LEDGER_UNSUPPORTED_VERSION", EXIT_FAIL, {"schema_version": data.get("schema_version")})
            lid = str(data.get("ledger_id") or "").strip()
            if not lid:
                raise ReplayLedgerError("REPLAY_LEDGER_MISSING_LEDGER_ID", EXIT_FAIL, {})
            env_tag = str(data.get("environment") or "")
            expected_env = "ISOLATED_TEST_ONLY" if self.isolated_test_mode else "PRODUCTION"
            if env_tag != expected_env:
                raise ReplayLedgerError(
                    "REPLAY_LEDGER_ENVIRONMENT_MISMATCH",
                    EXIT_FAIL,
                    {"expected": expected_env, "actual": env_tag},
                )
            seq_num = data.get("sequence_number")
            if isinstance(seq_num, bool) or not isinstance(seq_num, int) or seq_num < 0:
                raise ReplayLedgerError("REPLAY_LEDGER_INVALID_SEQUENCE_NUMBER", EXIT_FAIL, {"sequence_number": seq_num})
            consumed = data.get("consumed")
            pending = data.get("pending_commits")
            if not isinstance(consumed, list) or not isinstance(pending, list):
                raise ReplayLedgerError("REPLAY_LEDGER_INVALID_STRUCTURE", EXIT_FAIL, {})
            if len(consumed) != seq_num:
                raise ReplayLedgerError(
                    "REPLAY_LEDGER_SEQUENCE_COUNT_MISMATCH",
                    EXIT_FAIL,
                    {"sequence_number": seq_num, "consumed_count": len(consumed)},
                )
            if not self.isolated_test_mode and seq_num == 0:
                if not is_valid_sha256(data.get("bootstrap_authorization_sha256")):
                    raise ReplayLedgerError(
                        "REPLAY_LEDGER_UNEXPECTED_EMPTY_LEDGER",
                        EXIT_FAIL,
                        {"detail": "Empty production ledger lacks signed bootstrap_authorization_sha256."},
                    )

            seen_nonces: Set[str] = set()
            seen_aids: Set[str] = set()
            seen_auths: Set[str] = set()
            prev_sha = "GENESIS"
            for idx, ent in enumerate(consumed):
                self._validate_consumed_entry_common(ent, idx, seen_nonces, seen_aids, seen_auths, is_v4=True)
                eseq = ent.get("seq")
                if isinstance(eseq, bool) or not isinstance(eseq, int) or eseq != idx + 1:
                    raise ReplayLedgerError("REPLAY_LEDGER_CHAIN_INTEGRITY_FAILED", EXIT_FAIL, {"index": idx, "expected_seq": idx + 1, "actual_seq": eseq})
                if ent.get("prev_entry_sha256") != prev_sha:
                    raise ReplayLedgerError("REPLAY_LEDGER_CHAIN_INTEGRITY_FAILED", EXIT_FAIL, {"index": idx, "reason": "prev_entry_sha256_mismatch"})
                if not is_valid_sha256(ent.get("entry_sha256")):
                    raise ReplayLedgerError("REPLAY_LEDGER_CHAIN_INTEGRITY_FAILED", EXIT_FAIL, {"index": idx, "reason": "invalid_entry_sha256"})
                calc_esha = _compute_ledger_entry_sha256(ent)
                if calc_esha.lower() != str(ent["entry_sha256"]).lower():
                    raise ReplayLedgerError("REPLAY_LEDGER_CHAIN_INTEGRITY_FAILED", EXIT_FAIL, {"index": idx, "reason": "entry_sha256_mismatch"})
                prev_sha = calc_esha

            expected_tip = "GENESIS" if seq_num == 0 else prev_sha
            if str(data.get("chain_tip_sha256") or "") != expected_tip:
                raise ReplayLedgerError(
                    "REPLAY_LEDGER_CHAIN_INTEGRITY_FAILED",
                    EXIT_FAIL,
                    {"expected_tip": expected_tip, "actual_tip": data.get("chain_tip_sha256")},
                )
            calc_state_sha = _compute_ledger_state_sha256(lid, env_tag, seq_num, expected_tip, len(consumed))
            if not is_valid_sha256(data.get("ledger_state_sha256")) or str(data["ledger_state_sha256"]).lower() != calc_state_sha.lower():
                raise ReplayLedgerError(
                    "REPLAY_LEDGER_STATE_HASH_MISMATCH",
                    EXIT_FAIL,
                    {"expected": calc_state_sha, "actual": data.get("ledger_state_sha256")},
                )

            for p_idx, pend in enumerate(pending):
                if (
                    not isinstance(pend, dict)
                    or not isinstance(pend.get("tx_id"), str) or not str(pend.get("tx_id")).strip()
                    or not isinstance(pend.get("approval_id"), str) or not str(pend.get("approval_id")).strip()
                    or not isinstance(pend.get("nonce"), str) or not str(pend.get("nonce")).strip()
                    or not is_valid_sha256(pend.get("auth_manifest_sha256"))
                ):
                    raise ReplayLedgerError("REPLAY_LEDGER_INVALID_PENDING_RECORD", EXIT_FAIL, {"index": p_idx})

            return {
                "is_legacy": False,
                "schema": schema,
                "ledger_id": lid,
                "environment": env_tag,
                "sequence_number": seq_num,
                "chain_tip_sha256": expected_tip,
                "ledger_state_sha256": calc_state_sha,
                "ledger_file_sha256": raw_sha,
                "bootstrap_authorization_sha256": data.get("bootstrap_authorization_sha256"),
                "migrated_from": data.get("migrated_from"),
                "consumed": consumed,
                "pending_commits": pending,
                "raw_doc": data,
            }

        if schema in LEGACY_REPLAY_LEDGER_SCHEMAS:
            consumed = data.get("consumed")
            if not isinstance(consumed, list):
                raise ReplayLedgerError("REPLAY_LEDGER_INVALID_STRUCTURE", EXIT_FAIL, {"schema": schema})
            if len(consumed) == 0:
                raise ReplayLedgerError(
                    "REPLAY_LEDGER_UNEXPECTED_EMPTY_LEDGER",
                    EXIT_FAIL,
                    {"schema": schema, "detail": "Empty legacy replay ledger is rejected fail-closed."},
                )
            seen_nonces = set()
            seen_aids = set()
            seen_auths = set()
            for idx, ent in enumerate(consumed):
                self._validate_consumed_entry_common(ent, idx, seen_nonces, seen_aids, seen_auths, is_v4=False)
            return {
                "is_legacy": True,
                "schema": schema,
                "ledger_id": None,
                "environment": None,
                "sequence_number": len(consumed),
                "chain_tip_sha256": None,
                "ledger_state_sha256": None,
                "ledger_file_sha256": raw_sha,
                "consumed": consumed,
                "pending_commits": [],
                "raw_doc": data,
            }

        raise ReplayLedgerError(
            "REPLAY_LEDGER_UNKNOWN_SCHEMA",
            EXIT_FAIL,
            {"path": str(self.path), "schema": schema, "raw_sha256": raw_sha},
        )

    def _write_ledger_bytes_durable(self, payload: bytes) -> None:
        try:
            _atomic_write_bytes_no_follow(
                self.path,
                payload,
                strict_dir_fsync=True,
                track_durability_proof=True,
            )
        except (AtomicWriteStageError, OSError, PermissionError) as exc:
            raise _map_atomic_write_error(exc, kind="ledger", target_path=self.path)

    def _verify_against_checkpoint(
        self,
        state: Optional[Dict[str, Any]],
        *,
        allow_pending_file_hash_delta: bool = False,
        allow_pending_checkpoint_durability: bool = False,
    ) -> Optional[str]:
        if self.checkpoint_path is None:
            return None
        _validate_checkpoint_domain_separation(
            self.path,
            self.checkpoint_path,
            isolated_test_mode=self.isolated_test_mode,
            require_existing_checkpoint=True,
        )
        if not self.checkpoint_path.exists():
            raise ReplayLedgerError(
                "REPLAY_CHECKPOINT_MISSING_BLOCKED",
                EXIT_BLOCKED,
                {
                    "checkpoint_path": str(self.checkpoint_path),
                    "isolated_test_mode": self.isolated_test_mode,
                    "detail": "Configured external replay checkpoint is missing; execution fails closed.",
                },
            )
        if allow_pending_checkpoint_durability:
            records, latest, cp_sha = _load_and_verify_external_checkpoint_full(
                self.checkpoint_path,
                isolated_test_mode=self.isolated_test_mode,
                require_durability_proof=False,
            )
            cp_raw = self.checkpoint_path.read_bytes()
            cp_dur, cp_pstate, cp_pdoc = _inspect_durability_proof(
                self.checkpoint_path, cp_raw, isolated_test_mode=self.isolated_test_mode
            )
            if not cp_dur:
                recoverable_cp = (
                    cp_pstate in ("PENDING_REPLACE_AND_DIR_FSYNC", "PROOF_COMMIT_DIR_FSYNC_PENDING")
                    and cp_pdoc is not None
                    and (
                        str(cp_pdoc.get("target_file_sha256") or "").lower() == cp_sha.lower()
                        or str(cp_pdoc.get("prev_file_sha256") or "").lower() == cp_sha.lower()
                    )
                )
                if not recoverable_cp:
                    raise ReplayLedgerError(
                        "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED",
                        EXIT_BLOCKED,
                        {
                            "checkpoint_path": str(self.checkpoint_path),
                            "durability_state": cp_pstate,
                            "proof": cp_pdoc,
                        },
                    )
                if state is not None:
                    state["checkpoint_durability_pending"] = True
            elif state is not None:
                state["checkpoint_durability_pending"] = False
        else:
            records, latest, cp_sha = _load_and_verify_external_checkpoint_full(
                self.checkpoint_path,
                isolated_test_mode=self.isolated_test_mode,
                require_durability_proof=True,
            )
            if state is not None:
                state["checkpoint_durability_pending"] = False
        if state is None:
            raise ReplayLedgerError(
                "REPLAY_LEDGER_MISSING_AGAINST_CHECKPOINT",
                EXIT_FAIL,
                {
                    "ledger_path": str(self.path),
                    "checkpoint_ledger_sequence_number": latest["ledger_sequence_number"],
                    "checkpoint_ledger_id": latest["ledger_id"],
                },
            )
        if state.get("is_legacy"):
            raise ReplayLedgerError("REPLAY_LEDGER_UNAUTHORIZED_LEGACY_MIGRATION", EXIT_BLOCKED, {"schema": state.get("schema")})
        # R1H-EDA-CHECKPOINT-01: Verify full historical prefix continuity against EVERY sealed checkpoint!
        _verify_ledger_prefix_continuity(state, records)
        state["checkpoint_ledger_sequence_number"] = int(latest["ledger_sequence_number"])

        if state["sequence_number"] > latest["ledger_sequence_number"]:
            if allow_pending_file_hash_delta:
                return cp_sha
            raise ReplayLedgerError(
                "REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED",
                EXIT_BLOCKED,
                {
                    "sync_status": "SYNC_PENDING",
                    "checkpoint_seal_required": True,
                    "ledger_seq": state["sequence_number"],
                    "checkpoint_seq": latest["ledger_sequence_number"],
                    "detail": "Ledger advanced past latest sealed external checkpoint; privileged checkpoint seal required before next write.",
                },
            )
        if state["chain_tip_sha256"] != latest["ledger_chain_tip_sha256"]:
            raise ReplayLedgerError(
                "REPLAY_LEDGER_CHECKPOINT_HASH_MISMATCH",
                EXIT_FAIL,
                {
                    "ledger_tip": state["chain_tip_sha256"],
                    "checkpoint_tip": latest["ledger_chain_tip_sha256"],
                    "ledger_file_sha256": state["ledger_file_sha256"],
                    "checkpoint_file_sha256": latest["ledger_file_sha256"],
                },
            )
        if not allow_pending_file_hash_delta and state["ledger_file_sha256"].lower() != str(latest["ledger_file_sha256"]).lower():
            raise ReplayLedgerError(
                "REPLAY_LEDGER_CHECKPOINT_HASH_MISMATCH",
                EXIT_FAIL,
                {
                    "ledger_tip": state["chain_tip_sha256"],
                    "checkpoint_tip": latest["ledger_chain_tip_sha256"],
                    "ledger_file_sha256": state["ledger_file_sha256"],
                    "checkpoint_file_sha256": latest["ledger_file_sha256"],
                },
            )
        return cp_sha

    def _validate_and_load_locked(
        self,
        *,
        allow_isolated_missing: bool = False,
        allow_pending_commits: bool = False,
        verify_checkpoint: bool = True,
        allow_pending_file_hash_delta: bool = False,
        allow_unproven_durability: bool = False,
        allow_pending_checkpoint_durability: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """Internal loader called ONLY when `self._exclusive_lock()` is already held (or file is absent)."""
        self._assert_platform_lock_supported()
        if self.path.is_symlink():
            raise ReplayLedgerError("SYMLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"path": str(self.path)})
        if is_hardlinked_file(self.path):
            raise ReplayLedgerError("HARDLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"path": str(self.path)})

        if not self.path.exists():
            if verify_checkpoint and self.checkpoint_path is not None and self.checkpoint_path.exists():
                self._verify_against_checkpoint(None)
            if not self.isolated_test_mode:
                raise ReplayLedgerError(
                    "REPLAY_LEDGER_MISSING_UNINITIALIZED_PRODUCTION",
                    EXIT_BLOCKED,
                    {
                        "path": str(self.path),
                        "detail": "Production replay ledger does not exist; explicit authorized bootstrap is required before production writes.",
                    },
                )
            if verify_checkpoint and self.checkpoint_path is not None:
                self._verify_against_checkpoint(None)
            if allow_isolated_missing:
                return None
            raise ReplayLedgerError("REPLAY_LEDGER_MISSING_FILE", EXIT_FAIL, {"path": str(self.path)})

        try:
            raw = self.path.read_bytes()
        except OSError as exc:
            raise ReplayLedgerError("REPLAY_LEDGER_IO_ERROR", EXIT_FAIL, {"path": str(self.path), "error": str(exc)})

        state = self._parse_and_validate_bytes(raw)
        if not allow_pending_commits and state["pending_commits"]:
            raise ReplayLedgerError(
                "REPLAY_LEDGER_UNCERTAIN_CRASH_STATE_BLOCKED",
                EXIT_BLOCKED,
                {
                    "path": str(self.path),
                    "pending_tx_ids": [p["tx_id"] for p in state["pending_commits"]],
                    "detail": "Unresolved in-flight commit reservation detected; run recover_replay_ledger_crash_state() before further writes.",
                },
            )
        if verify_checkpoint:
            cp_sha = self._verify_against_checkpoint(
                state,
                allow_pending_file_hash_delta=allow_pending_file_hash_delta,
                allow_pending_checkpoint_durability=allow_pending_checkpoint_durability,
            )
            state["checkpoint_file_sha256"] = cp_sha

        # R1I-EDA-DIRFSYNC-01 / R1K-EDA-PROOF-01..04: Verify durability proof & commit barrier
        if not state.get("is_legacy") and not allow_unproven_durability:
            require_led_proof = (
                (not self.isolated_test_mode)
                or bool(state["raw_doc"].get("durability_proof_required"))
                or durability_proof_path_for(self.path).exists()
                or durability_barrier_path_for(self.path).exists()
            )
            if require_led_proof:
                l_dur, l_pstate, l_pdoc = _inspect_durability_proof(
                    self.path, raw, isolated_test_mode=self.isolated_test_mode
                )
                if not l_dur:
                    raise ReplayLedgerError(
                        "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED",
                        EXIT_BLOCKED,
                        {
                            "path": str(self.path),
                            "durability_state": l_pstate,
                            "proof": l_pdoc,
                            "detail": "Replay ledger durability is NOT proven (post-replace dir_fd fsync pending, missing, or mismatched); run recover_replay_ledger_crash_state() before continuing.",
                        },
                    )
        return state

    def validate_and_load(
        self,
        *,
        allow_isolated_missing: bool = False,
        allow_pending_commits: bool = False,
        verify_checkpoint: bool = True,
    ) -> Optional[Dict[str, Any]]:
        self._assert_platform_lock_supported()
        if self.path.is_symlink():
            raise ReplayLedgerError("SYMLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"path": str(self.path)})
        if is_hardlinked_file(self.path):
            raise ReplayLedgerError("HARDLINK_WRITE_TARGET_PROHIBITED", EXIT_FAIL, {"path": str(self.path)})
        if not self.path.exists():
            return self._validate_and_load_locked(
                allow_isolated_missing=allow_isolated_missing,
                allow_pending_commits=allow_pending_commits,
                verify_checkpoint=verify_checkpoint,
            )
        try:
            with self._exclusive_lock():
                return self._validate_and_load_locked(
                    allow_isolated_missing=allow_isolated_missing,
                    allow_pending_commits=allow_pending_commits,
                    verify_checkpoint=verify_checkpoint,
                )
        except OSError as exc:
            raise ReplayLedgerError("REPLAY_LEDGER_IO_ERROR", EXIT_FAIL, {"path": str(self.path), "error": str(exc)})

    @staticmethod
    def _matches_identity(entries: Sequence[Dict[str, Any]], approval_id: str, nonce: str, auth_sha256: str) -> bool:
        auth_norm = str(auth_sha256).lower()
        for ent in entries:
            if ent.get("nonce") == nonce:
                return True
            if ent.get("approval_id") == approval_id:
                return True
            if str(ent.get("auth_manifest_sha256") or "").lower() == auth_norm:
                return True
        return False

    def is_replayed(self, approval_id: str, nonce: str, auth_sha256: str) -> bool:
        """
        Fail-closed replay check: raises `ReplayLedgerError` on ANY corruption, unknown schema,
        invalid record, I/O error, missing production ledger, unresolved crash state, or checkpoint mismatch.
        NEVER converts anomalous ledger state into `False`.
        """
        state = self.validate_and_load(allow_isolated_missing=self.isolated_test_mode, allow_pending_commits=False)
        if state is None:
            return False
        return self._matches_identity(state["consumed"], approval_id, nonce, auth_sha256)

    def preflight_check(self, approval_id: str, nonce: str, auth_sha256: str) -> Dict[str, Any]:
        """Full preflight check used by `verify_signed_authorization_bundle()` across all mutation entrypoints."""
        state = self.validate_and_load(allow_isolated_missing=self.isolated_test_mode, allow_pending_commits=False)
        if state is None:
            return {"sequence_number": 0, "checkpoint_file_sha256": None, "isolated_genesis_pending": True}
        if self._matches_identity(state["consumed"], approval_id, nonce, auth_sha256):
            raise ReplayLedgerError(
                "AUTH_REPLAY_DETECTED",
                EXIT_FAIL,
                {"approval_id": approval_id, "nonce": nonce, "auth_manifest_sha256": auth_sha256},
            )
        if state.get("is_legacy"):
            raise ReplayLedgerError(
                "REPLAY_LEDGER_UNAUTHORIZED_LEGACY_MIGRATION",
                EXIT_BLOCKED,
                {
                    "legacy_schema": state["schema"],
                    "consumed_count": len(state["consumed"]),
                    "detail": "Legacy replay ledger requires authorized migration to halo_replay_ledger_v4 before new writes.",
                },
            )
        return {
            "ledger_id": state["ledger_id"],
            "sequence_number": state["sequence_number"],
            "checkpoint_file_sha256": state.get("checkpoint_file_sha256"),
        }

    def _build_v4_doc(
        self,
        *,
        ledger_id: str,
        environment: str,
        consumed: List[Dict[str, Any]],
        pending_commits: List[Dict[str, Any]],
        bootstrap_authorization_sha256: Optional[str] = None,
        migrated_from: Optional[Dict[str, Any]] = None,
        durability_proof_required: bool = False,
    ) -> Dict[str, Any]:
        seq_num = len(consumed)
        tip = "GENESIS" if seq_num == 0 else str(consumed[-1]["entry_sha256"])
        state_sha = _compute_ledger_state_sha256(ledger_id, environment, seq_num, tip, seq_num)
        doc: Dict[str, Any] = {
            "schema": ACTIVE_REPLAY_LEDGER_SCHEMA,
            "schema_version": ACTIVE_REPLAY_LEDGER_VERSION,
            "ledger_id": ledger_id,
            "environment": environment,
            "sequence_number": seq_num,
            "chain_tip_sha256": tip,
            "ledger_state_sha256": state_sha,
            "pending_commits": pending_commits,
            "consumed": consumed,
        }
        if durability_proof_required:
            doc["durability_proof_required"] = True
        if bootstrap_authorization_sha256 is not None:
            doc["bootstrap_authorization_sha256"] = bootstrap_authorization_sha256
        if migrated_from is not None:
            doc["migrated_from"] = migrated_from
        return doc

    def _make_v4_consumed_entry(
        self,
        *,
        seq: int,
        prev_entry_sha256: str,
        approval_id: str,
        nonce: str,
        auth_sha256: str,
        operation_type: str,
        target_sha256: str,
        transaction_id: str,
        approval_namespace: Optional[str],
        target_class: Optional[str],
        admission_stage: Optional[str],
        target_manifest_sha256: Optional[str],
        trusted_baseline_sha256: Optional[str],
        platform_capability_admission_sha256: Optional[str],
        formal_target_clearance_sha256: Optional[str],
        consumed_utc: Optional[str] = None,
        migrated_legacy: bool = False,
    ) -> Dict[str, Any]:
        ent: Dict[str, Any] = {
            "seq": seq,
            "prev_entry_sha256": prev_entry_sha256,
            "approval_id": approval_id,
            "approval_namespace": approval_namespace,
            "target_class": target_class,
            "admission_stage": admission_stage,
            "nonce": nonce,
            "auth_manifest_sha256": str(auth_sha256).lower(),
            "target_manifest_sha256": target_manifest_sha256,
            "trusted_baseline_sha256": trusted_baseline_sha256,
            "platform_capability_admission_sha256": platform_capability_admission_sha256,
            "formal_target_clearance_sha256": formal_target_clearance_sha256,
            "operation_type": operation_type,
            "target_sha256": str(target_sha256).lower(),
            "transaction_id": transaction_id,
            "consumed_utc": consumed_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if migrated_legacy:
            ent["migrated_legacy"] = True
        ent["entry_sha256"] = _compute_ledger_entry_sha256(ent)
        return ent

    def _load_or_init_isolated_locked(self, *, allow_pending_commits: bool = False, verify_checkpoint: bool = True) -> Dict[str, Any]:
        state = self._validate_and_load_locked(
            allow_isolated_missing=self.isolated_test_mode,
            allow_pending_commits=allow_pending_commits,
            verify_checkpoint=verify_checkpoint,
        )
        if state is None:
            # Legitimate first-time isolated test genesis ONLY (never reached in PRODUCTION)
            lid = f"iso_ledger_{uuid.uuid4().hex[:16]}"
            doc = self._build_v4_doc(
                ledger_id=lid,
                environment="ISOLATED_TEST_ONLY",
                consumed=[],
                pending_commits=[],
            )
            return {
                "is_legacy": False,
                "schema": ACTIVE_REPLAY_LEDGER_SCHEMA,
                "ledger_id": lid,
                "environment": "ISOLATED_TEST_ONLY",
                "sequence_number": 0,
                "chain_tip_sha256": "GENESIS",
                "ledger_state_sha256": doc["ledger_state_sha256"],
                "bootstrap_authorization_sha256": None,
                "migrated_from": None,
                "consumed": [],
                "pending_commits": [],
                "raw_doc": doc,
            }
        if state.get("is_legacy"):
            raise ReplayLedgerError(
                "REPLAY_LEDGER_UNAUTHORIZED_LEGACY_MIGRATION",
                EXIT_BLOCKED,
                {"legacy_schema": state["schema"], "consumed_count": len(state["consumed"])},
            )
        return state

    def reserve_for_commit(
        self,
        *,
        transaction_id: str,
        approval_id: str,
        nonce: str,
        auth_sha256: str,
        operation_type: str,
        target_sha256: str,
        expected_files_pre_sha256: Dict[str, Optional[str]],
        expected_files_post_sha256: Dict[str, str],
        journal_path: Path,
        approval_namespace: Optional[str] = None,
        target_class: Optional[str] = None,
        admission_stage: Optional[str] = None,
        target_manifest_sha256: Optional[str] = None,
        trusted_baseline_sha256: Optional[str] = None,
        platform_capability_admission_sha256: Optional[str] = None,
        formal_target_clearance_sha256: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Phase 1 of WAL-coupled atomic commit: under exclusive lock, verifies ledger + checkpoint +
        zero pending commits + global uniqueness, then durably writes a `pending_commit` record
        BEFORE target hardware bytes are modified (preventing concurrent double-writes & post-commit crash replay).
        """
        ok_lp, err_lp, det_lp = validate_replay_ledger_path(self.path, isolated_test_mode=self.isolated_test_mode)
        if not ok_lp:
            raise ReplayLedgerError(err_lp or "REPLAY_LEDGER_PATH_INVALID", EXIT_FAIL, det_lp)
        with self._exclusive_lock():
            state = self._load_or_init_isolated_locked(allow_pending_commits=False, verify_checkpoint=True)
            if self._matches_identity(state["consumed"], approval_id, nonce, auth_sha256):
                raise ReplayLedgerError("AUTH_REPLAY_DETECTED", EXIT_FAIL, {"approval_id": approval_id, "nonce": nonce})
            pend_rec = {
                "tx_id": transaction_id,
                "approval_id": approval_id,
                "approval_namespace": approval_namespace,
                "target_class": target_class,
                "admission_stage": admission_stage,
                "nonce": nonce,
                "auth_manifest_sha256": str(auth_sha256).lower(),
                "target_manifest_sha256": target_manifest_sha256,
                "trusted_baseline_sha256": trusted_baseline_sha256,
                "platform_capability_admission_sha256": platform_capability_admission_sha256,
                "formal_target_clearance_sha256": formal_target_clearance_sha256,
                "operation_type": operation_type,
                "target_sha256": str(target_sha256).lower(),
                "expected_files_pre_sha256": expected_files_pre_sha256,
                "expected_files_post_sha256": expected_files_post_sha256,
                "journal_path": str(journal_path),
                "reserved_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            doc = self._build_v4_doc(
                ledger_id=state["ledger_id"],
                environment=state["environment"],
                consumed=list(state["consumed"]),
                pending_commits=[pend_rec],
                bootstrap_authorization_sha256=state.get("bootstrap_authorization_sha256"),
                migrated_from=state.get("migrated_from"),
                durability_proof_required=True,
            )
            self._write_ledger_bytes_durable((json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
            return pend_rec

    def abort_reservation_after_verified_rollback(self, transaction_id: str, *, rollback_verified: bool) -> None:
        """Clears `pending_commit` ONLY when atomic rollback cryptographically verified 100% pre-SHA restoration."""
        if not rollback_verified:
            return
        with self._exclusive_lock():
            state = self._load_or_init_isolated_locked(allow_pending_commits=True, verify_checkpoint=False)
            rem = [p for p in state["pending_commits"] if p.get("tx_id") != transaction_id]
            doc = self._build_v4_doc(
                ledger_id=state["ledger_id"],
                environment=state["environment"],
                consumed=list(state["consumed"]),
                pending_commits=rem,
                bootstrap_authorization_sha256=state.get("bootstrap_authorization_sha256"),
                migrated_from=state.get("migrated_from"),
                durability_proof_required=True,
            )
            self._write_ledger_bytes_durable((json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))

    def finalize_consumed(self, transaction_id: str) -> Dict[str, Any]:
        """Phase 2 of WAL-coupled atomic commit: promotes `pending_commit` -> hash-chained `consumed` seq=N+1."""
        with self._exclusive_lock():
            state = self._load_or_init_isolated_locked(allow_pending_commits=True, verify_checkpoint=False)
            match = [p for p in state["pending_commits"] if p.get("tx_id") == transaction_id]
            if not match:
                raise ReplayLedgerError("REPLAY_LEDGER_MISSING_RESERVATION_FOR_FINALIZE", EXIT_FAIL, {"tx_id": transaction_id})
            p = match[0]
            if self._matches_identity(state["consumed"], p["approval_id"], p["nonce"], p["auth_manifest_sha256"]):
                raise ReplayLedgerError("AUTH_REPLAY_DETECTED", EXIT_FAIL, {"approval_id": p["approval_id"], "nonce": p["nonce"]})
            entries = list(state["consumed"])
            new_ent = self._make_v4_consumed_entry(
                seq=len(entries) + 1,
                prev_entry_sha256=state["chain_tip_sha256"],
                approval_id=p["approval_id"],
                nonce=p["nonce"],
                auth_sha256=p["auth_manifest_sha256"],
                operation_type=p["operation_type"],
                target_sha256=p["target_sha256"],
                transaction_id=transaction_id,
                approval_namespace=p.get("approval_namespace"),
                target_class=p.get("target_class"),
                admission_stage=p.get("admission_stage"),
                target_manifest_sha256=p.get("target_manifest_sha256"),
                trusted_baseline_sha256=p.get("trusted_baseline_sha256"),
                platform_capability_admission_sha256=p.get("platform_capability_admission_sha256"),
                formal_target_clearance_sha256=p.get("formal_target_clearance_sha256"),
            )
            entries.append(new_ent)
            rem = [x for x in state["pending_commits"] if x.get("tx_id") != transaction_id]
            doc = self._build_v4_doc(
                ledger_id=state["ledger_id"],
                environment=state["environment"],
                consumed=entries,
                pending_commits=rem,
                bootstrap_authorization_sha256=state.get("bootstrap_authorization_sha256"),
                migrated_from=state.get("migrated_from"),
                durability_proof_required=True,
            )
            self._write_ledger_bytes_durable((json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
            return new_ent

    def record_consumed(
        self,
        approval_id: str,
        nonce: str,
        auth_sha256: str,
        operation_type: str,
        target_sha256: str,
        transaction_id: str,
        *,
        approval_namespace: Optional[str] = None,
        target_class: Optional[str] = None,
        admission_stage: Optional[str] = None,
        target_manifest_sha256: Optional[str] = None,
        trusted_baseline_sha256: Optional[str] = None,
        platform_capability_admission_sha256: Optional[str] = None,
        formal_target_clearance_sha256: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Single-step lock-protected fail-closed consume (validates schema, checkpoint, crash state & uniqueness)."""
        ok_lp, err_lp, det_lp = validate_replay_ledger_path(self.path, isolated_test_mode=self.isolated_test_mode)
        if not ok_lp:
            raise ReplayLedgerError(err_lp or "REPLAY_LEDGER_PATH_INVALID", EXIT_FAIL, det_lp)
        with self._exclusive_lock():
            state = self._load_or_init_isolated_locked(allow_pending_commits=False, verify_checkpoint=True)
            if self._matches_identity(state["consumed"], approval_id, nonce, auth_sha256):
                raise ReplayLedgerError("AUTH_REPLAY_DETECTED", EXIT_FAIL, {"approval_id": approval_id, "nonce": nonce})
            entries = list(state["consumed"])
            new_ent = self._make_v4_consumed_entry(
                seq=len(entries) + 1,
                prev_entry_sha256=state["chain_tip_sha256"],
                approval_id=approval_id,
                nonce=nonce,
                auth_sha256=auth_sha256,
                operation_type=operation_type,
                target_sha256=target_sha256,
                transaction_id=transaction_id,
                approval_namespace=approval_namespace or NAMESPACE_TEST_CAP,
                target_class=target_class or TARGET_CLASS_CONTROLLED_TEST,
                admission_stage=admission_stage or "STAGE_1_ISOLATED_TEST",
                target_manifest_sha256=target_manifest_sha256,
                trusted_baseline_sha256=trusted_baseline_sha256,
                platform_capability_admission_sha256=platform_capability_admission_sha256,
                formal_target_clearance_sha256=formal_target_clearance_sha256,
            )
            entries.append(new_ent)
            doc = self._build_v4_doc(
                ledger_id=state["ledger_id"],
                environment=state["environment"],
                consumed=entries,
                pending_commits=[],
                bootstrap_authorization_sha256=state.get("bootstrap_authorization_sha256"),
                migrated_from=state.get("migrated_from"),
                durability_proof_required=True,
            )
            self._write_ledger_bytes_durable((json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
            return new_ent


def bootstrap_replay_ledger_authorized(
    ledger_path: Path,
    bootstrap_auth_path: Path,
    trust_root: TrustRootContext,
    *,
    checkpoint_path: Optional[Path] = None,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Controlled, Ed25519-authorized genesis creation of a new `halo_replay_ledger_v4` ledger
    (`R1G-EDA-LEDGER-01`). Refuses to overwrite any existing ledger or reset any existing checkpoint.
    """
    isolated = not trust_root.is_production
    if not bootstrap_auth_path.exists():
        raise ReplayLedgerError("LEDGER_BOOTSTRAP_AUTH_NOT_FOUND", EXIT_FAIL, {"path": str(bootstrap_auth_path)})
    if ledger_path.exists():
        raise ReplayLedgerError("REPLAY_LEDGER_ALREADY_EXISTS_REFUSE_OVERWRITE", EXIT_FAIL, {"path": str(ledger_path)})
    if checkpoint_path is not None and checkpoint_path.exists():
        raise ReplayLedgerError("REPLAY_CHECKPOINT_ALREADY_EXISTS_REFUSE_RESET", EXIT_FAIL, {"path": str(checkpoint_path)})
    ok_lp, err_lp, det_lp = validate_replay_ledger_path(ledger_path, input_paths=[bootstrap_auth_path, checkpoint_path], isolated_test_mode=isolated)
    if not ok_lp:
        raise ReplayLedgerError(err_lp or "REPLAY_LEDGER_PATH_INVALID", EXIT_FAIL, det_lp)

    raw_auth = bootstrap_auth_path.read_bytes()
    auth_sha = sha256_bytes(raw_auth)
    try:
        auth = json.loads(raw_auth.decode("utf-8"))
    except Exception as exc:
        raise ReplayLedgerError("INVALID_LEDGER_BOOTSTRAP_AUTH_JSON", EXIT_FAIL, {"error": str(exc)})
    now = now_utc or datetime.now(timezone.utc)
    ok_sig, err_sig, sig_meta = verify_signed_envelope(
        auth, DOMAIN_LEDGER_BOOTSTRAP_AUTH, trust_root, "LEDGER_BOOTSTRAP_AUTH",
        allowed_roles=ALLOWED_SIGNER_ROLES, now_utc=now,
    )
    if not ok_sig:
        raise ReplayLedgerError(err_sig or "LEDGER_BOOTSTRAP_AUTH_SIGNATURE_INVALID", EXIT_FAIL, sig_meta)
    if auth.get("schema") not in SUPPORTED_LEDGER_BOOTSTRAP_SCHEMAS or auth.get("status") != "APPROVED":
        raise ReplayLedgerError("INVALID_LEDGER_BOOTSTRAP_AUTH_SCHEMA", EXIT_FAIL, {"schema": auth.get("schema")})
    exp_env = "ISOLATED_TEST_ONLY" if isolated else "PRODUCTION"
    if auth.get("environment") != exp_env:
        raise ReplayLedgerError("LEDGER_BOOTSTRAP_ENVIRONMENT_MISMATCH", EXIT_FAIL, {"expected": exp_env, "actual": auth.get("environment")})
    lid = str(auth.get("ledger_id") or "").strip()
    if not lid:
        raise ReplayLedgerError("LEDGER_BOOTSTRAP_MISSING_LEDGER_ID", EXIT_FAIL, {})
    exp_lpath_sha = auth.get("canonical_ledger_path_sha256")
    act_lpath_sha = canonical_fs_path_sha256(ledger_path)
    if not is_valid_sha256(exp_lpath_sha) or exp_lpath_sha.lower() != act_lpath_sha.lower():
        raise ReplayLedgerError("LEDGER_BOOTSTRAP_PATH_HASH_MISMATCH", EXIT_FAIL, {"expected": exp_lpath_sha, "actual": act_lpath_sha})
    iss = parse_iso_utc(auth.get("issued_utc"))
    exp = parse_iso_utc(auth.get("expires_utc"))
    if iss is None or exp is None or now < iss or exp <= now:
        raise ReplayLedgerError("LEDGER_BOOTSTRAP_AUTH_WINDOW_INVALID", EXIT_FAIL, {})

    rl = ReplayLedger(ledger_path, isolated_test_mode=isolated, checkpoint_path=None)
    with rl._exclusive_lock():
        if ledger_path.exists():
            raise ReplayLedgerError("REPLAY_LEDGER_ALREADY_EXISTS_REFUSE_OVERWRITE", EXIT_FAIL, {"path": str(ledger_path)})
        doc = rl._build_v4_doc(
            ledger_id=lid,
            environment=exp_env,
            consumed=[],
            pending_commits=[],
            bootstrap_authorization_sha256=auth_sha,
            durability_proof_required=True,
        )
        payload = (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        rl._write_ledger_bytes_durable(payload)
    return {
        "status": "BOOTSTRAPPED",
        "ledger_path": str(ledger_path),
        "ledger_id": lid,
        "environment": exp_env,
        "sequence_number": 0,
        "ledger_file_sha256": sha256_bytes(payload),
        "bootstrap_authorization_sha256": auth_sha,
    }


def migrate_replay_ledger_authorized(
    source_ledger_path: Path,
    target_ledger_path: Path,
    migration_auth_path: Path,
    trust_root: TrustRootContext,
    *,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Controlled, Ed25519-authorized migration from legacy `halo_replay_ledger_v1/v2/v3` to
    hash-chained `halo_replay_ledger_v4` (`R1G-EDA-LEDGER-01`). Preserves 100% of consumed records
    and original identities with auditable `migrated_from` provenance.
    """
    isolated = not trust_root.is_production
    if not source_ledger_path.exists():
        raise ReplayLedgerError("LEGACY_LEDGER_SOURCE_NOT_FOUND", EXIT_FAIL, {"path": str(source_ledger_path)})
    if not migration_auth_path.exists():
        raise ReplayLedgerError("LEDGER_MIGRATION_AUTH_NOT_FOUND", EXIT_FAIL, {"path": str(migration_auth_path)})
    ok_lp, err_lp, det_lp = validate_replay_ledger_path(target_ledger_path, input_paths=[migration_auth_path], isolated_test_mode=isolated)
    if not ok_lp:
        raise ReplayLedgerError(err_lp or "REPLAY_LEDGER_PATH_INVALID", EXIT_FAIL, det_lp)

    raw_auth = migration_auth_path.read_bytes()
    auth_sha = sha256_bytes(raw_auth)
    try:
        auth = json.loads(raw_auth.decode("utf-8"))
    except Exception as exc:
        raise ReplayLedgerError("INVALID_LEDGER_MIGRATION_AUTH_JSON", EXIT_FAIL, {"error": str(exc)})
    now = now_utc or datetime.now(timezone.utc)
    ok_sig, err_sig, sig_meta = verify_signed_envelope(
        auth, DOMAIN_LEDGER_MIGRATION_AUTH, trust_root, "LEDGER_MIGRATION_AUTH",
        allowed_roles=ALLOWED_SIGNER_ROLES, now_utc=now,
    )
    if not ok_sig:
        raise ReplayLedgerError(err_sig or "LEDGER_MIGRATION_AUTH_SIGNATURE_INVALID", EXIT_FAIL, sig_meta)
    if auth.get("schema") not in SUPPORTED_LEDGER_MIGRATION_SCHEMAS or auth.get("status") != "APPROVED":
        raise ReplayLedgerError("INVALID_LEDGER_MIGRATION_AUTH_SCHEMA", EXIT_FAIL, {"schema": auth.get("schema")})
    exp_env = "ISOLATED_TEST_ONLY" if isolated else "PRODUCTION"
    if auth.get("environment") != exp_env:
        raise ReplayLedgerError("LEDGER_MIGRATION_ENVIRONMENT_MISMATCH", EXIT_FAIL, {"expected": exp_env, "actual": auth.get("environment")})
    iss = parse_iso_utc(auth.get("issued_utc"))
    exp = parse_iso_utc(auth.get("expires_utc"))
    if iss is None or exp is None or now < iss or exp <= now:
        raise ReplayLedgerError("LEDGER_MIGRATION_AUTH_WINDOW_INVALID", EXIT_FAIL, {})

    src_rl = ReplayLedger(source_ledger_path, isolated_test_mode=isolated, checkpoint_path=None)
    src_state = src_rl.validate_and_load(allow_isolated_missing=False, allow_pending_commits=False, verify_checkpoint=False)
    assert src_state is not None
    if not src_state.get("is_legacy"):
        raise ReplayLedgerError("LEDGER_MIGRATION_SOURCE_NOT_LEGACY", EXIT_FAIL, {"schema": src_state.get("schema")})

    if str(auth.get("source_schema") or "") != src_state["schema"]:
        raise ReplayLedgerError("LEDGER_MIGRATION_SOURCE_SCHEMA_MISMATCH", EXIT_FAIL, {"expected": auth.get("source_schema"), "actual": src_state["schema"]})
    if not is_valid_sha256(auth.get("source_ledger_sha256")) or str(auth["source_ledger_sha256"]).lower() != src_state["ledger_file_sha256"].lower():
        raise ReplayLedgerError("LEDGER_MIGRATION_SOURCE_SHA_MISMATCH", EXIT_FAIL, {"expected": auth.get("source_ledger_sha256"), "actual": src_state["ledger_file_sha256"]})
    if int(auth.get("source_consumed_count", -1)) != len(src_state["consumed"]):
        raise ReplayLedgerError("LEDGER_MIGRATION_COUNT_MISMATCH", EXIT_FAIL, {"expected": auth.get("source_consumed_count"), "actual": len(src_state["consumed"])})
    tgt_lid = str(auth.get("target_ledger_id") or "").strip()
    if not tgt_lid:
        raise ReplayLedgerError("LEDGER_MIGRATION_MISSING_LEDGER_ID", EXIT_FAIL, {})
    exp_tpath_sha = auth.get("canonical_target_ledger_path_sha256")
    act_tpath_sha = canonical_fs_path_sha256(target_ledger_path)
    if not is_valid_sha256(exp_tpath_sha) or exp_tpath_sha.lower() != act_tpath_sha.lower():
        raise ReplayLedgerError("LEDGER_MIGRATION_TARGET_PATH_MISMATCH", EXIT_FAIL, {"expected": exp_tpath_sha, "actual": act_tpath_sha})

    dst_rl = ReplayLedger(target_ledger_path, isolated_test_mode=isolated, checkpoint_path=None)
    with dst_rl._exclusive_lock():
        v4_entries: List[Dict[str, Any]] = []
        prev_sha = "GENESIS"
        for idx, old in enumerate(src_state["consumed"]):
            v4_e = dst_rl._make_v4_consumed_entry(
                seq=idx + 1,
                prev_entry_sha256=prev_sha,
                approval_id=old["approval_id"],
                nonce=old["nonce"],
                auth_sha256=old["auth_manifest_sha256"],
                operation_type=old["operation_type"],
                target_sha256=old["target_sha256"],
                transaction_id=old["transaction_id"],
                approval_namespace=old.get("approval_namespace"),
                target_class=old.get("target_class"),
                admission_stage=old.get("admission_stage"),
                target_manifest_sha256=old.get("target_manifest_sha256"),
                trusted_baseline_sha256=old.get("trusted_baseline_sha256"),
                platform_capability_admission_sha256=old.get("platform_capability_admission_sha256"),
                formal_target_clearance_sha256=old.get("formal_target_clearance_sha256"),
                consumed_utc=old["consumed_utc"],
                migrated_legacy=True,
            )
            v4_entries.append(v4_e)
            prev_sha = v4_e["entry_sha256"]
        migrated_meta = {
            "source_schema": src_state["schema"],
            "source_ledger_sha256": src_state["ledger_file_sha256"],
            "migration_authorization_sha256": auth_sha,
            "migrated_consumed_count": len(v4_entries),
            "migrated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        doc = dst_rl._build_v4_doc(
            ledger_id=tgt_lid,
            environment=exp_env,
            consumed=v4_entries,
            pending_commits=[],
            migrated_from=migrated_meta,
            durability_proof_required=True,
        )
        payload = (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        dst_rl._write_ledger_bytes_durable(payload)
    return {
        "status": "MIGRATED",
        "source_schema": src_state["schema"],
        "target_schema": ACTIVE_REPLAY_LEDGER_SCHEMA,
        "ledger_id": tgt_lid,
        "migrated_consumed_count": len(v4_entries),
        "target_ledger_file_sha256": sha256_bytes(payload),
        "migration_authorization_sha256": auth_sha,
    }


def recover_replay_ledger_crash_state(
    ledger: ReplayLedger,
    *,
    allowed_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Deterministic conservative crash recovery bridging `AtomicMultiFileTransaction` journals
    and `ReplayLedger.pending_commits` (`R1G-EDA-LEDGER-01`):
      - Case 1 (Post-commit crash): all target files on disk match `expected_files_post_sha256`
        -> PROMOTES the pending reservation to `consumed` so the committed grant can NEVER be replayed!
      - Case 2 (Pre-commit/mid-commit crash): invokes `recover_incomplete_transactions()` on the
        journal directory; ONLY if 100% of files match exact `expected_files_pre_sha256` after recovery,
        clears the aborted reservation cleanly.
      - Case 3 (Ambiguous/tampered state): refuses to clear or guess; keeps `pending_commits` frozen
        and returns `REPLAY_LEDGER_UNRECOVERABLE_UNCERTAIN_STATE` (conservative fail closed).
    """
    with ledger._exclusive_lock():
        state = ledger._validate_and_load_locked(
            allow_isolated_missing=False,
            allow_pending_commits=True,
            verify_checkpoint=(ledger.checkpoint_path is not None),
            allow_pending_file_hash_delta=True,
            allow_unproven_durability=True,
            allow_pending_checkpoint_durability=True,
        )
        assert state is not None
        if state.get("is_legacy"):
            raise ReplayLedgerError("REPLAY_LEDGER_UNAUTHORIZED_LEGACY_MIGRATION", EXIT_BLOCKED, {})

        resolutions: List[Dict[str, Any]] = []
        raw_bytes = ledger.path.read_bytes()
        require_led_proof = (
            (not ledger.isolated_test_mode)
            or bool(state["raw_doc"].get("durability_proof_required"))
            or durability_proof_path_for(ledger.path).exists()
            or durability_barrier_path_for(ledger.path).exists()
        )
        if require_led_proof:
            l_dur, l_pstate, l_pdoc = _inspect_durability_proof(
                ledger.path, raw_bytes, isolated_test_mode=ledger.isolated_test_mode
            )
            if not l_dur:
                if (
                    l_pstate in ("PENDING_REPLACE_AND_DIR_FSYNC", "PROOF_COMMIT_DIR_FSYNC_PENDING")
                    and l_pdoc is not None
                    and (
                        str(l_pdoc.get("target_file_sha256") or "").lower() == state["ledger_file_sha256"].lower()
                        or str(l_pdoc.get("prev_file_sha256") or "").lower() == state["ledger_file_sha256"].lower()
                    )
                ):
                    matched_kind = (
                        "TARGET_STATE"
                        if str(l_pdoc.get("target_file_sha256") or "").lower() == state["ledger_file_sha256"].lower()
                        else "PRIOR_STATE"
                    )
                    try:
                        _complete_pending_durability_commit(
                            ledger.path,
                            raw_bytes,
                            prev_file_sha256=l_pdoc.get("prev_file_sha256"),
                            isolated_test_mode=ledger.isolated_test_mode,
                        )
                    except (AtomicWriteStageError, OSError, PermissionError) as exc:
                        raise _map_atomic_write_error(exc, kind="ledger", target_path=ledger.path)
                    resolutions.append({
                        "action": "CONFIRMED_PENDING_LEDGER_DIR_FSYNC",
                        "recovered_state_kind": matched_kind,
                        "ledger_file_sha256": state["ledger_file_sha256"],
                    })
                else:
                    raise ReplayLedgerError(
                        "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED",
                        EXIT_BLOCKED,
                        {"path": str(ledger.path), "durability_state": l_pstate, "proof": l_pdoc},
                    )

        cp_seq = state.get("checkpoint_ledger_sequence_number")
        cp_dur_pending = bool(state.get("checkpoint_durability_pending"))

        def _sync_fields(final_seq: int) -> Tuple[bool, str]:
            if ledger.checkpoint_path is None:
                return False, "NO_CHECKPOINT"
            seal_req = cp_dur_pending or (cp_seq is None) or (int(final_seq) > int(cp_seq))
            return seal_req, ("SYNC_PENDING" if seal_req else "SYNCED")

        if not state["pending_commits"]:
            final_seq = int(state["sequence_number"])
            seal_req, sync_st = _sync_fields(final_seq)
            if resolutions:
                return {
                    "status": "RECOVERED",
                    "sync_status": sync_st,
                    "resolved": resolutions,
                    "sequence_number": final_seq,
                    "checkpoint_ledger_sequence_number": cp_seq,
                    "checkpoint_seal_required": seal_req,
                    "checkpoint_durability_recovery_required": cp_dur_pending,
                }
            return {
                "status": "SYNC_PENDING" if seal_req else "CLEAN_NO_PENDING_COMMITS",
                "sync_status": sync_st,
                "resolved": [],
                "sequence_number": final_seq,
                "checkpoint_ledger_sequence_number": cp_seq,
                "checkpoint_seal_required": seal_req,
                "checkpoint_durability_recovery_required": cp_dur_pending,
            }

        entries = list(state["consumed"])
        remaining_pending: List[Dict[str, Any]] = []
        any_unrecoverable = False

        for p in state["pending_commits"]:
            tx_id = p["tx_id"]
            pre_map: Dict[str, Optional[str]] = p.get("expected_files_pre_sha256") or {}
            post_map: Dict[str, str] = p.get("expected_files_post_sha256") or {}
            jp_str = p.get("journal_path")
            j_dir = Path(jp_str).parent if jp_str else None

            def _live_matches(expected: Dict[str, Optional[str]]) -> bool:
                if not expected:
                    return False
                for fp_s, exp_h in expected.items():
                    act_h = sha256_file(Path(fp_s))
                    if act_h != exp_h:
                        return False
                return True

            # Case 1: Target commit already completed before crash -> MUST promote to consumed!
            if post_map and _live_matches(post_map):
                prev_tip = "GENESIS" if not entries else str(entries[-1]["entry_sha256"])
                new_ent = ledger._make_v4_consumed_entry(
                    seq=len(entries) + 1,
                    prev_entry_sha256=prev_tip,
                    approval_id=p["approval_id"],
                    nonce=p["nonce"],
                    auth_sha256=p["auth_manifest_sha256"],
                    operation_type=p["operation_type"],
                    target_sha256=p["target_sha256"],
                    transaction_id=tx_id,
                    approval_namespace=p.get("approval_namespace"),
                    target_class=p.get("target_class"),
                    admission_stage=p.get("admission_stage"),
                    target_manifest_sha256=p.get("target_manifest_sha256"),
                    trusted_baseline_sha256=p.get("trusted_baseline_sha256"),
                    platform_capability_admission_sha256=p.get("platform_capability_admission_sha256"),
                    formal_target_clearance_sha256=p.get("formal_target_clearance_sha256"),
                )
                entries.append(new_ent)
                if jp_str and Path(jp_str).exists():
                    try:
                        Path(jp_str).unlink(missing_ok=True)
                    except OSError:
                        pass
                resolutions.append({"tx_id": tx_id, "action": "PROMOTED_COMMITTED_GRANT_TO_CONSUMED", "seq": new_ent["seq"]})
                continue

            # Case 2: Attempt journal rollback recovery and verify exact pre-commit SHA-256 on ALL files
            if j_dir is not None and j_dir.exists():
                recover_incomplete_transactions(
                    j_dir,
                    allowed_root=allowed_root or j_dir,
                    isolated_test_mode=ledger.isolated_test_mode,
                )
            if pre_map and _live_matches(pre_map):
                resolutions.append({"tx_id": tx_id, "action": "ABORTED_AFTER_EXACT_PRE_SHA_RESTORATION"})
                continue

            # Case 3: Uncertain / tampered target state -> keep frozen fail closed!
            any_unrecoverable = True
            remaining_pending.append(p)
            resolutions.append({"tx_id": tx_id, "action": "FROZEN_UNRECOVERABLE_UNCERTAIN_STATE"})

        doc = ledger._build_v4_doc(
            ledger_id=state["ledger_id"],
            environment=state["environment"],
            consumed=entries,
            pending_commits=remaining_pending,
            bootstrap_authorization_sha256=state.get("bootstrap_authorization_sha256"),
            migrated_from=state.get("migrated_from"),
            durability_proof_required=True,
        )
        ledger._write_ledger_bytes_durable((json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        if any_unrecoverable:
            return {
                "status": "BLOCKED",
                "failure_code": "REPLAY_LEDGER_UNRECOVERABLE_UNCERTAIN_STATE",
                "resolved": resolutions,
                "remaining_pending_tx_ids": [p["tx_id"] for p in remaining_pending],
            }
        final_seq = len(entries)
        seal_req, sync_st = _sync_fields(final_seq)
        return {
            "status": "RECOVERED",
            "sync_status": sync_st,
            "resolved": resolutions,
            "sequence_number": final_seq,
            "checkpoint_ledger_sequence_number": cp_seq,
            "checkpoint_seal_required": seal_req,
        }


@dataclass
class _TxFileItem:
    dest: Path
    source_bytes: bytes
    pre_existed: bool
    pre_sha256: Optional[str]
    new_sha256: str
    stage_path: Path
    backup_path: Optional[Path]
    pinned_parent_identity: Optional[Tuple[int, int]]


class AtomicMultiFileTransaction:
    """
    Write-Ahead Journaled Multi-File Atomic Transaction Manager (`v3.2.1`).
    Enforces authorized scope (`allowed_root`), read-only baseline exclusion, anti-symlink/hardlink,
    and POSIX `dir_fd` + `O_NOFOLLOW` + parent inode pinning across commit, rollback, and recovery.
    """

    def __init__(
        self,
        journal_dir: Path,
        tx_id: Optional[str] = None,
        *,
        allowed_root: Optional[Path] = None,
        isolated_test_mode: bool = False,
        readonly_baseline_paths: Sequence[Optional[Path]] = (),
    ) -> None:
        self.tx_id = tx_id or f"tx_{uuid.uuid4().hex[:12]}"
        self.isolated_test_mode = isolated_test_mode
        if isolated_test_mode:
            ok_jd, err_jd, det_jd = validate_isolated_sandbox_path(journal_dir)
            if not ok_jd:
                raise PermissionError(f"{err_jd}: {json.dumps(det_jd, ensure_ascii=False)}")
        else:
            sym = has_symlink_component(journal_dir, stop_at=Path(tempfile.gettempdir()).resolve() if str(os.path.abspath(str(journal_dir))).startswith(str(Path(tempfile.gettempdir()).resolve())) else None)
            if sym is not None:
                raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {sym}")

        self.journal_dir = Path(os.path.abspath(str(journal_dir)))
        self.journal_dir.mkdir(parents=True, exist_ok=True)
        self.journal_dir = self.journal_dir.resolve()
        self.allowed_root = (allowed_root or self.journal_dir).resolve()
        self._ro_paths, self._ro_inos = _expand_protected_inputs(readonly_baseline_paths)
        self.journal_path = self.journal_dir / f".halo_tx_journal_{self.tx_id}.json"
        self._items: List[_TxFileItem] = []

    def add_file_bytes(self, dest: Path, data: bytes) -> None:
        dest_abs = Path(os.path.abspath(str(dest)))
        # 1. Anti-symlink & anti-hardlink check BEFORE resolving
        tmp_root = Path(tempfile.gettempdir()).resolve()
        stop_at = tmp_root if str(dest_abs).startswith(str(tmp_root)) else None
        sym = has_symlink_component(dest_abs, stop_at=stop_at)
        if sym is not None:
            raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {sym}")
        if is_hardlinked_file(dest_abs):
            raise PermissionError(f"HARDLINK_WRITE_TARGET_PROHIBITED: {dest_abs}")

        # 2. Scope check: destination MUST reside strictly inside allowed_root (FS case-aware)
        dest_r = Path(os.path.realpath(str(dest_abs)))
        ok_scope, _ = _is_relative_to_fs(dest_r, self.allowed_root)
        if not ok_scope:
            raise PermissionError(
                f"TX_DEST_OUTSIDE_AUTHORIZED_SCOPE: {dest_r} is outside allowed_root {self.allowed_root}"
            )

        # 3. Isolated sandbox allowlist check if isolated_test_mode
        if self.isolated_test_mode:
            ok_sb, err_sb, det_sb = validate_isolated_sandbox_path(dest_abs)
            if not ok_sb:
                raise PermissionError(f"{err_sb}: {json.dumps(det_sb, ensure_ascii=False)}")

        # 4. Read-only baseline collision guard (path + OS inode)
        if str(dest_abs) in self._ro_paths or str(dest_r) in self._ro_paths:
            raise PermissionError(f"TX_DEST_OVERWRITES_READONLY_BASELINE: {dest_r}")
        d_ino = _file_identity(dest_abs)
        if d_ino is not None and d_ino in self._ro_inos:
            raise PermissionError(f"TX_DEST_OVERWRITES_READONLY_BASELINE_INODE: {dest_r}")

        dest_r.parent.mkdir(parents=True, exist_ok=True)
        pinned_parent = _file_identity(dest_r.parent)
        pre_existed = dest_r.exists()
        pre_sha = sha256_file(dest_r) if pre_existed else None
        new_sha = sha256_bytes(data)
        idx = len(self._items)
        stage_p = dest_r.parent / f".{dest_r.name}.halo_stage_{self.tx_id}_{idx}"
        bak_p = (dest_r.parent / f".{dest_r.name}.halo_bak_{self.tx_id}_{idx}") if pre_existed else None
        self._items.append(_TxFileItem(dest_r, data, pre_existed, pre_sha, new_sha, stage_p, bak_p, pinned_parent))

    def add_file_from_path(self, dest: Path, src: Path) -> None:
        self.add_file_bytes(dest, src.read_bytes())

    def _write_journal(self, state: str, error: Optional[str] = None) -> None:
        doc = {
            "schema": "halo_multifile_tx_journal_v2",
            "tx_id": self.tx_id,
            "state": state,
            "allowed_root": str(self.allowed_root),
            "isolated_test_mode": self.isolated_test_mode,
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
        _atomic_write_bytes_no_follow(self.journal_path, json.dumps(doc, indent=2).encode("utf-8"))

    @staticmethod
    def _safe_replace_in_pinned_dir(src_p: Path, dst_p: Path, pinned_parent: Optional[Tuple[int, int]]) -> None:
        if os.name == "posix":
            dir_fd = os.open(str(dst_p.parent), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                cur_id = _dir_identity_from_fd(dir_fd)
                if pinned_parent is not None and cur_id != pinned_parent:
                    raise PermissionError(f"DIRECTORY_REPLACED_RACE_DETECTED: {dst_p.parent}")
                try:
                    dst_st = os.lstat(dst_p.name, dir_fd=dir_fd)
                    if stat.S_ISLNK(dst_st.st_mode):
                        raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {dst_p}")
                    if stat.S_ISREG(dst_st.st_mode) and int(dst_st.st_nlink) > 1:
                        raise PermissionError(f"HARDLINK_WRITE_TARGET_PROHIBITED: {dst_p}")
                except FileNotFoundError:
                    pass
                os.replace(src_p.name, dst_p.name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
                try:
                    os.fsync(dir_fd)
                except OSError:
                    pass
            finally:
                os.close(dir_fd)
        else:
            if dst_p.is_symlink():
                raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {dst_p}")
            if is_hardlinked_file(dst_p):
                raise PermissionError(f"HARDLINK_WRITE_TARGET_PROHIBITED: {dst_p}")
            os.replace(src_p, dst_p)

    def commit(self, fail_after_index: Optional[int] = None, keep_journal_on_simulated_crash: bool = False) -> Dict[str, Any]:
        """
        Executes two-phase journaled commit with `dir_fd`/`O_NOFOLLOW` race defense.
        - `fail_after_index`: optional deterministic fault-injection hook for interruption tests
          (raises InterruptedError right after committing file #`fail_after_index`).
        - `keep_journal_on_simulated_crash`: if True with `fail_after_index`, leaves journal in `COMMITTING`
          state WITHOUT rolling back immediately so `recover_incomplete_transactions()` can be tested independently!
        """
        if not self._items:
            return {"tx_id": self.tx_id, "state": "NOOP", "files": {}}

        # Phase 1: Verify pinned parent identities BEFORE staging, then stage & backup with fsync/no-follow
        try:
            for it in self._items:
                cur_parent_id = _file_identity(it.dest.parent)
                if it.pinned_parent_identity is not None and cur_parent_id != it.pinned_parent_identity:
                    raise PermissionError(f"DIRECTORY_REPLACED_RACE_DETECTED: {it.dest.parent}")
                _atomic_write_bytes_no_follow(it.stage_path, it.source_bytes)
                if it.pre_existed and it.backup_path is not None:
                    if it.dest.is_symlink():
                        raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {it.dest}")
                    _atomic_write_bytes_no_follow(it.backup_path, it.dest.read_bytes())
        except BaseException as exc:
            for it in self._items:
                it.stage_path.unlink(missing_ok=True)
                if it.backup_path:
                    it.backup_path.unlink(missing_ok=True)
            return {
                "tx_id": self.tx_id,
                "state": "ABORTED_BEFORE_COMMIT",
                "committed": False,
                "rolled_back": True,
                "error": f"{type(exc).__name__}: {exc}",
            }
        self._write_journal("PREPARED")

        # Phase 2: Commit with automatic rollback on ANY failure
        self._write_journal("COMMITTING")
        try:
            for idx, it in enumerate(self._items):
                self._safe_replace_in_pinned_dir(it.stage_path, it.dest, it.pinned_parent_identity)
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
                self._safe_replace_in_pinned_dir(it.backup_path, it.dest, it.pinned_parent_identity)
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


def recover_incomplete_transactions(
    journal_dir: Path,
    *,
    allowed_root: Optional[Path] = None,
    isolated_test_mode: bool = False,
) -> List[Dict[str, Any]]:
    """
    Deterministic crash-recovery routine (`v3.2.1`): scans `journal_dir` for any unfinalized
    `.halo_tx_journal_*.json` in `PREPARED` or `COMMITTING` state and restores every file to its
    exact pre-commit SHA-256 — strictly enforcing `allowed_root` scope containment, anti-symlink/hardlink,
    and backup SHA-256 integrity so a crafted journal can NEVER overwrite files outside scope.
    """
    scope_root = (allowed_root or journal_dir).resolve()
    recovered: List[Dict[str, Any]] = []
    for jp in sorted(journal_dir.glob(".halo_tx_journal_*.json")):
        if jp.is_symlink() or is_hardlinked_file(jp):
            recovered.append({
                "tx_id": jp.name, "previous_state": "REJECTED",
                "all_restored_exact_sha256": False,
                "recovery_rejected_code": "SYMLINK_OR_HARDLINK_JOURNAL_REJECTED", "files": [],
            })
            continue
        doc = json.loads(jp.read_text(encoding="utf-8"))
        if doc.get("state") not in ("PREPARED", "COMMITTING"):
            continue
        files_rep = []
        all_ok = True
        rejected_code: Optional[str] = None
        for f in reversed(doc.get("files", [])):
            dest = Path(f["dest"])
            stage_p = Path(f["stage_path"])
            bak_p = Path(f["backup_path"]) if f.get("backup_path") else None
            pre_existed = bool(f.get("pre_existed"))
            pre_sha = f.get("pre_sha256")

            # Enforce strict scope containment & anti-symlink/hardlink on EVERY journal path
            scope_violation: Optional[str] = None
            for label, cand in (("dest", dest), ("stage_path", stage_p), ("backup_path", bak_p)):
                if cand is None:
                    continue
                tmp_root = Path(tempfile.gettempdir()).resolve()
                stop_at = tmp_root if str(os.path.abspath(str(cand))).startswith(str(tmp_root)) else None
                if has_symlink_component(cand, stop_at=stop_at) is not None:
                    scope_violation = f"RECOVERY_SYMLINK_FORBIDDEN:{label}"
                    break
                if is_hardlinked_file(cand):
                    scope_violation = f"RECOVERY_HARDLINK_FORBIDDEN:{label}"
                    break
                ok_rec_scope, _ = _is_relative_to_fs(Path(os.path.realpath(str(cand))), scope_root)
                if not ok_rec_scope:
                    scope_violation = f"RECOVERY_SCOPE_ESCAPE_REJECTED:{label}"
                    break
                if isolated_test_mode:
                    ok_sb, err_sb, _ = validate_isolated_sandbox_path(cand)
                    if not ok_sb:
                        scope_violation = f"RECOVERY_SANDBOX_VIOLATION:{err_sb}"
                        break
            if scope_violation is not None:
                all_ok = False
                rejected_code = scope_violation
                files_rep.append({
                    "dest": str(dest), "pre_sha256": pre_sha, "exact_match": False,
                    "rejected_code": scope_violation,
                })
                continue

            # Verify backup SHA-256 matches pre_sha256 BEFORE restoring (prevents tampered-backup overwrite)
            if pre_existed and bak_p and bak_p.exists():
                bak_sha = sha256_file(bak_p)
                if pre_sha is not None and bak_sha != pre_sha:
                    all_ok = False
                    rejected_code = "RECOVERY_BACKUP_SHA_MISMATCH"
                    files_rep.append({
                        "dest": str(dest), "pre_sha256": pre_sha, "backup_sha256": bak_sha,
                        "exact_match": False, "rejected_code": "RECOVERY_BACKUP_SHA_MISMATCH",
                    })
                    continue
                AtomicMultiFileTransaction._safe_replace_in_pinned_dir(bak_p, dest, None)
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
        rec_entry: Dict[str, Any] = {
            "tx_id": doc.get("tx_id"),
            "previous_state": doc.get("state"),
            "all_restored_exact_sha256": all_ok,
            "files": files_rep,
        }
        if rejected_code:
            rec_entry["recovery_rejected_code"] = rejected_code
        recovered.append(rec_entry)
    return recovered


class StageTransactionContext:
    """
    Scoped in-process capability token (`V320-API-03`) minted ONLY by `open_verified_stage_context()`
    after Ed25519 trust verification succeeds AND `stage_dir` passes `validate_isolated_sandbox_path()`.

    Direct public instantiation is prohibited (`PermissionError`).
    Governance note: In-process capability tokens enforce Boundary 1 API integrity; they do NOT
    replace Boundary 2 OS-level UID/container isolation against arbitrary code execution in the same UID.
    """

    def __init__(
        self,
        stage_dir: Path,
        approval_id: str,
        operation: str,
        *,
        _cap_key: Any = None,
        _ctx_id: Optional[str] = None,
        _pinned_dir_identity: Optional[Tuple[int, int]] = None,
    ) -> None:
        if _cap_key is not _STAGE_CTX_CAPABILITY_SENTINEL or not _ctx_id:
            raise PermissionError(
                "DIRECT_STAGE_CONTEXT_INSTANTIATION_PROHIBITED: "
                "StageTransactionContext may only be obtained via halo_trust_core.open_verified_stage_context() "
                "using verified Ed25519 authorization."
            )
        self._stage_dir = stage_dir.resolve()
        self.approval_id = approval_id
        self.operation = operation
        self._ctx_id = _ctx_id
        self._pinned_dir_identity = _pinned_dir_identity
        self._revoked = False

    def assert_path_in_stage(self, target: Path) -> None:
        verify_active_stage_context(self, target)


@contextlib.contextmanager
def open_verified_stage_context(
    stage_dir: Path,
    auth_info: Optional[Dict[str, Any]],
    operation: str,
) -> Iterator[StageTransactionContext]:
    """
    Issues a time-bounded, revocable `StageTransactionContext` strictly inside an ephemeral
    non-git tempdir sandbox, bound to a live `_internal_auth_proof_token` from
    `verify_signed_authorization_bundle()` (`V320-API-03`).
    """
    if not isinstance(auth_info, dict):
        raise PermissionError("MISSING_VERIFIED_AUTH_INFO_FOR_STAGE_CONTEXT")
    token = auth_info.get("_internal_auth_proof_token")
    if not isinstance(token, str) or token not in _VERIFIED_AUTH_PROOFS:
        raise PermissionError("INVALID_OR_FORGED_AUTH_PROOF_TOKEN_FOR_STAGE_CONTEXT")
    proof = _VERIFIED_AUTH_PROOFS[token]
    if proof.get("approval_id") != auth_info.get("approval_id"):
        raise PermissionError("AUTH_PROOF_APPROVAL_ID_MISMATCH")
    if operation not in proof.get("allowed_operations", []):
        raise PermissionError(f"STAGE_OPERATION_NOT_AUTHORIZED: {operation}")

    ok_sb, err_sb, det_sb = validate_isolated_sandbox_path(stage_dir)
    if not ok_sb:
        raise PermissionError(f"{err_sb}: {json.dumps(det_sb, ensure_ascii=False)}")

    stage_abs = Path(os.path.abspath(str(stage_dir)))
    stage_abs.mkdir(parents=True, exist_ok=True)
    pinned_id = _file_identity(stage_abs)
    ctx_id = f"stg_{uuid.uuid4().hex}{secrets.token_hex(8)}"
    ctx = StageTransactionContext(
        stage_abs,
        str(proof["approval_id"]),
        operation,
        _cap_key=_STAGE_CTX_CAPABILITY_SENTINEL,
        _ctx_id=ctx_id,
        _pinned_dir_identity=pinned_id,
    )
    _ACTIVE_STAGE_CONTEXTS[ctx_id] = ctx
    try:
        yield ctx
    finally:
        ctx._revoked = True
        _ACTIVE_STAGE_CONTEXTS.pop(ctx_id, None)


def verify_active_stage_context(stage_tx_ctx: Any, *paths_to_check: Optional[Path]) -> None:
    """
    Verifies that `stage_tx_ctx` is a live, unrevoked, registry-backed `StageTransactionContext`,
    that its staging directory inode has NOT been swapped, and that EVERY path in `paths_to_check`
    resides strictly inside `stage_tx_ctx._stage_dir` with zero symlinks or hardlinks.
    """
    if not isinstance(stage_tx_ctx, StageTransactionContext):
        raise PermissionError("DIRECT_UNAUTHENTICATED_PCB_WRITE_PROHIBITED: Missing verified StageTransactionContext.")
    if stage_tx_ctx._revoked or _ACTIVE_STAGE_CONTEXTS.get(stage_tx_ctx._ctx_id) is not stage_tx_ctx:
        raise PermissionError("STAGE_CONTEXT_REVOKED_OR_UNREGISTERED: StageTransactionContext is not active.")
    cur_id = _file_identity(stage_tx_ctx._stage_dir)
    if stage_tx_ctx._pinned_dir_identity is not None and cur_id != stage_tx_ctx._pinned_dir_identity:
        raise PermissionError(f"STAGE_DIRECTORY_REPLACED_RACE_DETECTED: {stage_tx_ctx._stage_dir}")

    tmp_root = Path(tempfile.gettempdir()).resolve()
    for p in paths_to_check:
        if p is None:
            continue
        p_abs = Path(os.path.abspath(str(p)))
        sym = has_symlink_component(p_abs, stop_at=tmp_root)
        if sym is not None:
            raise PermissionError(f"SYMLINK_WRITE_TARGET_PROHIBITED: {sym}")
        if is_hardlinked_file(p_abs):
            raise PermissionError(f"HARDLINK_WRITE_TARGET_PROHIBITED: {p_abs}")
        ok_sb, err_sb, det_sb = validate_isolated_sandbox_path(p_abs)
        if not ok_sb:
            raise PermissionError(f"{err_sb}: {json.dumps(det_sb, ensure_ascii=False)}")
        res = Path(os.path.realpath(str(p_abs)))
        ok_stg_rel, _ = _is_relative_to_fs(res, stage_tx_ctx._stage_dir)
        if not ok_stg_rel:
            raise PermissionError(
                f"DIRECT_UNAUTHENTICATED_PCB_WRITE_PROHIBITED: {res} is outside verified isolated stage {stage_tx_ctx._stage_dir}"
            )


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
    failure_detail: Optional[Any] = None,
    credential_paths: Optional[Dict[str, Optional[Path]]] = None,
    claimed_target_class: Optional[str] = None,
) -> Dict[str, Any]:
    info = auth_info or {}
    cpaths = credential_paths or {}

    def _csha(info_key: str, path_key: str) -> Optional[str]:
        if info.get(info_key):
            return str(info[info_key])
        p = cpaths.get(path_key)
        return sha256_file(p) if (p is not None and p.exists() and p.is_file()) else None

    tr_sha = trust_root.trust_root_sha256 if trust_root else _csha("trust_root_sha256", "trust_root")
    qtr_sha = _csha("qa_trust_root_sha256", "qa_trust_root")
    tm_sha = _csha("target_manifest_sha256", "target_manifest")
    au_sha = _csha("auth_manifest_sha256", "auth_manifest")
    tb_sha = _csha("trusted_baseline_sha256", "trusted_baseline")
    pa_sha = _csha("platform_capability_admission_sha256", "platform_admission")
    fc_sha = _csha("formal_target_clearance_sha256", "formal_target_clearance")
    cp_sha = _csha("replay_checkpoint_sha256", "replay_checkpoint")
    code_sha = info.get("executor_code_bundle_sha256")
    dep_sha = info.get("dependency_fingerprint_sha256")

    tclass = info.get("target_class") or claimed_target_class
    tclass_verified = bool(info.get("target_class_verified", False))
    app_ns = info.get("approval_namespace")
    adm_stage = info.get("admission_stage") or ("UNVERIFIED_REJECTED_PREFLIGHT" if status != "PASS" else None)

    rej_reason: Optional[Dict[str, Any]] = None
    if status != "PASS" or failure_code is not None:
        rej_reason = {
            "failure_code": failure_code or status,
            "detail": failure_detail,
        }

    rec: Dict[str, Any] = {
        "schema": "halo_v324_execution_audit_v3",
        "engine_version": ENGINE_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "operation_type": operation_type,
        "status": status,
        "exit_code": exit_code,
        "failure_code": failure_code,
        "rejection_reason": rej_reason,
        "execution_mode": trust_root.execution_mode if trust_root else "PRODUCTION",
        "production_trust_root_verified": bool(trust_root and trust_root.is_production),
        "qa_admission_self_signed": False,
        "target_class": tclass,
        "target_class_verified": tclass_verified,
        "approval_namespace": app_ns,
        "admission_stage": adm_stage,
        "trust_root_sha256": tr_sha,
        "qa_trust_root_sha256": qtr_sha,
        "executor_code_bundle_sha256": code_sha,
        "dependency_fingerprint_sha256": dep_sha,
        "replay_ledger_sequence_number": info.get("replay_ledger_sequence_number"),
        "replay_checkpoint_sha256": cp_sha,
        "approval_id": info.get("approval_id"),
        "nonce": info.get("nonce"),
        "verified_key_id": (info.get("auth_signature_meta") or {}).get("key_id"),
        "verified_signer_role": (info.get("auth_signature_meta") or {}).get("signer_role"),
        "auth_manifest_sha256": au_sha,
        "trusted_baseline_sha256": tb_sha,
        "target_manifest_sha256": tm_sha,
        "platform_capability_admission_sha256": pa_sha,
        "formal_target_clearance_sha256": fc_sha,
        "credential_hashes": {
            "trust_root_sha256": tr_sha,
            "qa_trust_root_sha256": qtr_sha,
            "target_manifest_sha256": tm_sha,
            "auth_manifest_sha256": au_sha,
            "trusted_baseline_sha256": tb_sha,
            "platform_capability_admission_sha256": pa_sha,
            "formal_target_clearance_sha256": fc_sha,
            "replay_checkpoint_sha256": cp_sha,
        },
        "target_files_before_sha256": target_files_before,
        "target_files_after_sha256": target_files_after,
        "transaction_summary": transaction_summary,
    }
    rec["audit_record_sha256"] = sha256_bytes(canonical_json_bytes(rec))
    return rec
