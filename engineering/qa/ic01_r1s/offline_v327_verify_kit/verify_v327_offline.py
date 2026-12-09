#!/usr/bin/env python3
"""
Self-Contained Offline Minimal Verifier for HALO EDA Executor v3.2.7 (`374018b7`)
=================================================================================
Contract Version: 4.2
Closes: R1R-GPT-QA-01 (CE-01: duplicated legal call frames; CE-02: inserted unrelated
                       call frames -> strict exact complete legal call-chain equality
                       with zero duplicates and only allowlisted 4-frame probe prefix)
        R1R-GPT-QA-02 (CE-03: missing independent expected_fault_injection context;
                       CE-04: missing context + all-7 /tmp/forged replacement ->
                       mandatory independent fault-injection context + run_tx_id
                       anti-replay + ledger/checkpoint/barrier/target hash binding +
                       on-disk real-file verification in live runs)
Retains: R1Q-GPT-QA-01/02/03 (old CE-01..05), R1P-GPT-QA-01/02, R1O-GPT-QA-01, R1N-GPT-QA-01

STRICT STATUS & EXIT-CODE CONTRACT (ZERO default-True aggregation, ZERO auto-fill):
  - PASS    (rc=0, all_checks_passed=True):  Every required check explicitly PASS.
  - FAIL    (rc=1, all_checks_passed=False): Any failure, duplicate/unrelated/reversed
    call frame, missing/mismatched/replayed independent fault-injection context,
    missing/wrong subcommand, unrelated/missing checkpoint path, wrong-type/unhashable
    input, duplicate/missing/unknown CLI, tampered contract digest, wrong failure_code,
    missing field, wrong fingerprint, or digest mismatch.
  - PARTIAL (rc=2, all_checks_passed=False): Zero failures/blocks, >=1 NOT_RUN.
  - BLOCKED (rc=3, all_checks_passed=False): Missing runtime/fixture/contract or wrong OS.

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
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

KIT_ROOT = Path(__file__).resolve().parent
RUNTIME_ROOT = KIT_ROOT / "runtime"
TOOLS_DIR = RUNTIME_ROOT / "engineering/eda/EDA-03/tools"
FIXTURES_DIR = KIT_ROOT / "fixtures"
MANIFEST_PATH = KIT_ROOT / "EXPECTED_DIGESTS_AND_DEPS.json"
FROZEN_7CLI_PATH = KIT_ROOT / "FROZEN_7CLI_CONTRACT.json"

CONTRACT_VERSION = "4.2"

# =============================================================================
# PINNED EXTERNAL AUTHORITATIVE 7-CLI CONTRACT BASELINE (Closes R1P-GPT-QA-01)
# Source: Git commit 0a916174ff429af057d86a3bc305a58a90b847d8
#         engineering/qa/ic01_r1p/offline_v327_verify_kit/FROZEN_7CLI_CONTRACT.json
# =============================================================================
AUTHORITATIVE_FROZEN_7CLI_SOURCE_COMMIT = "0a916174ff429af057d86a3bc305a58a90b847d8"
AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB = "0b8a98580c17cb885f47c154d0d6bb1fbe1807cd"
AUTHORITATIVE_FROZEN_7CLI_SHA256 = "aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c"

BARRIER_SUFFIX = ".durability.committing"
ENFORCEMENT_VERIFY_FRAME = "halo_trust_core._verify_against_checkpoint"
ENFORCEMENT_LOAD_FRAME = "halo_trust_core._load_and_verify_external_checkpoint_full"

# Strictly allowlisted 4-frame Python runpy bootstrap prefix (verified on native WSL2 Python 3.12.3
# + KiCad 9.0.9). May ONLY appear once at indices 0..3; NEVER elsewhere or duplicated.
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

# Exact complete legal governed call chains empirically captured from native WSL2 KiCad 9.0.9
# on fixed HALO EDA Executor v3.2.7 (`374018b7`). Any duplicate, inserted, omitted, or reordered
# frame is strictly rejected (Closes R1R-GPT-QA-01 CE-01/CE-02 & R1Q-GPT-QA-03 CE-04/CE-05).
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

# Read-only in-memory call-stack observer executed in a separate subprocess AFTER
# the primary un-instrumented CLI run. Modifies ZERO bytes on disk and NEVER
# alters any of the 10 governed v3.2.7 runtime modules.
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


def git_blob_sha1_file(p: Path) -> str:
    return git_blob_sha1_bytes(p.read_bytes())


def _is_nonempty_str(val: Any) -> bool:
    return type(val) is str and bool(val.strip())


def _is_valid_sha256_hex(val: Any) -> bool:
    return type(val) is str and len(val) == 64 and all(c in "0123456789abcdef" for c in val)


def _normalize_path_str(val: Any) -> str | None:
    """Strictly normalize a path string without raising; returns None on invalid type/empty/NUL."""
    if type(val) is not str:
        return None
    s = val.strip()
    if not s or "\x00" in s:
        return None
    return os.path.normpath(s.replace("\\", "/")).replace("\\", "/")


def validate_call_frames_list(captured_frames: Any) -> Tuple[bool, List[str], List[str]]:
    """
    Strictly validate captured_call_frames type and element types WITHOUT calling set()
    on potentially unhashable objects (Closes old CE-05 / R1Q-GPT-QA-03).
    """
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
    """
    Strip ONLY an exact allowlisted 4-frame runpy probe bootstrap prefix at indices 0..3.
    NEVER strips arbitrary prefixes, duplicate bootstrap frames, or mid-stack frames.
    """
    for prefix in ALLOWED_PROBE_BOOTSTRAP_PREFIXES:
        plen = len(prefix)
        if len(frames) >= plen and tuple(frames[:plen]) == prefix:
            return frames[plen:]
    return list(frames)


def validate_exact_legal_call_chain(
    captured_frames: Any,
    exact_legal_chain: List[str],
) -> Tuple[bool, List[str], List[str]]:
    """
    Enforce COMPLETE, EXACT, DUPLICATE-FREE, UNRELATED-FRAME-FREE legal call chain
    (Closes R1R-GPT-QA-01 CE-01 & CE-02, AND R1Q-GPT-QA-03 CE-04 & CE-05):
      1. Strict list & 'module.func' string element validation (zero TypeError).
      2. Optional stripping of ONLY the single exact allowlisted 4-frame probe prefix at index 0.
      3. ZERO duplicate frames anywhere in the full stack or governed stack (kills CE-01!).
      4. ZERO unrelated/unexpected frames anywhere in the governed stack (kills CE-02!).
      5. Terminal frame MUST be exact raise site ENFORCEMENT_LOAD_FRAME.
      6. Governed frame list MUST be EXACTLY equal (same length, same frames, exact order)
         to `exact_legal_chain` (kills CE-01, CE-02, CE-04, and any partial/spoofed stack!).
    """
    ok_list, all_frames, list_errs = validate_call_frames_list(captured_frames)
    if not ok_list:
        return False, list_errs, []

    errs: List[str] = []

    # 1) Reject ANY duplicate frame across the entire captured stack (kills CE-01!)
    seen_all: set[str] = set()
    for fr in all_frames:
        if fr in seen_all:
            errs.append(f"TRACE_DUPLICATE_CALL_FRAME:{fr}")
        seen_all.add(fr)

    # 2) Strip at most ONE exact allowlisted 4-frame runpy bootstrap prefix at index 0
    governed = strip_allowed_probe_bootstrap_prefix(all_frames)

    # 3) Reject any unrelated/unexpected frame not in exact_legal_chain (kills CE-02!)
    allowed_set = set(exact_legal_chain)
    for fr in governed:
        if fr not in allowed_set:
            errs.append(f"TRACE_UNRELATED_OR_UNEXPECTED_FRAME:{fr}")

    # 4) Terminal frame must be exact checkpoint enforcement raise site
    if not governed or governed[-1] != ENFORCEMENT_LOAD_FRAME:
        errs.append(f"TRACE_TERMINAL_FRAME_NOT_CHECKPOINT_ENFORCEMENT:actual={governed[-1] if governed else None}")

    # 5) Check for missing legal frames
    gov_set = set(governed)
    for req_fr in exact_legal_chain:
        if req_fr not in gov_set:
            errs.append(f"TRACE_MISSING_LEGAL_FRAME:{req_fr}")

    # 6) Exact complete ordered equality (length + exact frame at every position!)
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
    """Parse structured JSON from CLI stdout (skipping any leading wxWidgets debug lines)."""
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
    """Extract barrier detail + audit checkpoint hash if present in CLI stdout JSON (CLIs 1-6)."""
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
    """
    Independently derive invoked subcommand strictly from captured subprocess argv.
    NEVER looks up expected subcommands from FROZEN_7CLI_CONTRACT.json!
    """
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
    """
    Independently derive observed_fault_path strictly from COMPLETE, EXACT,
    DUPLICATE-FREE, UNRELATED-FRAME-FREE runtime call frames + actual invoked
    script & subcommand. NEVER reads or echoes expected_fault_path from contract,
    NEVER auto-fills missing subcommand, and NEVER raises TypeError on invalid types.
    """
    if not _is_nonempty_str(invoked_script_relpath):
        return "INVALID_SCRIPT_RELPATH"
    if not _is_nonempty_str(invoked_subcommand):
        return "MISSING_OR_INVALID_SUBCOMMAND"

    # Resolve exact legal chain by (script_stem, subcommand) WITHOUT trusting caller's cli_id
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
    """Run read-only live call-stack probe in an isolated subprocess."""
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
    """Validate FROZEN_7CLI_CONTRACT.json against the EXTERNAL pinned baseline."""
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


def _validate_independent_fault_injection_context(
    expected_fault_injection: Any,
    *,
    verify_on_disk: bool = False,
) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Strictly validate the MANDATORY independent fault-injection context
    (Closes R1R-GPT-QA-02 CE-03 & CE-04).
    NEVER allows None/missing context, NEVER accepts self-reported/echoed provenance,
    and when verify_on_disk=True verifies real files & digests exist on disk.
    """
    errs: List[str] = []
    if expected_fault_injection is None:
        return False, ["MISSING_INDEPENDENT_FAULT_INJECTION_CONTEXT"], {}
    if type(expected_fault_injection) is not dict:
        return False, [f"INVALID_EXPECTED_FAULT_INJECTION_TYPE:{type(expected_fault_injection).__name__}"], {}

    inj_src = expected_fault_injection.get("injection_source")
    if not _is_nonempty_str(inj_src) or inj_src in ("self_reported", "observer_echo", "caller_unverified"):
        errs.append(f"EXPECTED_FAULT_INJECTION_INVALID_SOURCE:{inj_src!r}")

    run_tx_id = expected_fault_injection.get("run_tx_id")
    if not _is_nonempty_str(run_tx_id) or len(str(run_tx_id).strip()) < 8:
        errs.append("EXPECTED_FAULT_INJECTION_MISSING_OR_SHORT_RUN_TX_ID")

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

    # Optional per-CLI target file SHA-256 map validation
    tgt_map = expected_fault_injection.get("target_sha256_by_cli")
    if type(tgt_map) is not dict or set(tgt_map.keys()) != set(AUTHORITATIVE_7CLI_SPECS.keys()):
        errs.append("EXPECTED_FAULT_INJECTION_MISSING_OR_INCOMPLETE_TARGET_SHA256_MAP")
    else:
        for k, v in tgt_map.items():
            if not _is_valid_sha256_hex(v):
                errs.append(f"EXPECTED_FAULT_INJECTION_INVALID_TARGET_SHA256:{k}")

    # Real filesystem proof when verify_on_disk=True (used in live run_verification!)
    if verify_on_disk and not errs:
        raw_cp = Path(str(expected_fault_injection["checkpoint_path"]))
        raw_led = Path(str(expected_fault_injection["ledger_path"]))
        raw_bar = Path(str(expected_fault_injection["barrier_path"]))
        if not raw_cp.is_file():
            errs.append("ON_DISK_CHECKPOINT_FILE_NOT_FOUND")
        elif sha256_file(raw_cp) != cp_sha:
            errs.append("ON_DISK_CHECKPOINT_SHA256_MISMATCH")
        if not raw_led.is_file():
            errs.append("ON_DISK_LEDGER_FILE_NOT_FOUND")
        elif sha256_file(raw_led) != led_sha:
            errs.append("ON_DISK_LEDGER_SHA256_MISMATCH")
        if not raw_bar.is_file():
            errs.append("ON_DISK_BARRIER_FILE_NOT_FOUND")
        else:
            if sha256_file(raw_bar) != bar_sha:
                errs.append("ON_DISK_BARRIER_SHA256_MISMATCH")
            try:
                bdoc = json.loads(raw_bar.read_text(encoding="utf-8"))
                if bdoc.get("commit_id") != commit_id or bdoc.get("phase") != "PROOF_COMMIT_DIR_FSYNC_PENDING":
                    errs.append("ON_DISK_BARRIER_CONTENT_MISMATCH")
            except Exception:
                errs.append("ON_DISK_BARRIER_JSON_UNPARSEABLE")

    parsed = {
        "injection_source": inj_src,
        "run_tx_id": run_tx_id,
        "checkpoint_path": cp_norm,
        "ledger_path": led_norm,
        "barrier_path": bar_norm,
        "checkpoint_sha256": cp_sha,
        "ledger_sha256": led_sha,
        "barrier_sha256": bar_sha,
        "barrier_commit_id": commit_id,
        "target_sha256_by_cli": tgt_map if type(tgt_map) is dict else {},
    }
    return len(errs) == 0, errs, parsed


def evaluate_7cli_negative_binding(
    frozen_contract: Any,
    observed_by_cli: Any,
    *,
    contract_sha256: Any = None,
    contract_git_blob: Any = None,
    expected_fault_injection: Any = None,
    verify_on_disk: bool = False,
) -> Dict[str, Any]:
    """
    Pure, deterministic Contract v4.2 evaluator closing:
      - R1R-GPT-QA-01 (CE-01 duplicate legal frames, CE-02 inserted unrelated frames)
      - R1R-GPT-QA-02 (CE-03 missing independent expected_fault_injection, CE-04 /tmp/forged
                       whole-set replacement; mandatory context + run_tx_id anti-replay +
                       optional real on-disk file/hash verification)
      - R1Q-GPT-QA-01/02/03, R1P-GPT-QA-01/02, R1O-GPT-QA-01.
    """
    violations: List[str] = []
    per_cli_verdict: Dict[str, Dict[str, Any]] = {}

    # 1) External authoritative contract digest binding (R1P-GPT-QA-01)
    if type(contract_sha256) is not str or contract_sha256 != AUTHORITATIVE_FROZEN_7CLI_SHA256:
        violations.append(
            f"CONTRACT_SHA256_MISMATCH_OR_MISSING:expected={AUTHORITATIVE_FROZEN_7CLI_SHA256},actual={contract_sha256!r}"
        )
    if type(contract_git_blob) is not str or contract_git_blob != AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB:
        violations.append(
            f"CONTRACT_GIT_BLOB_MISMATCH_OR_MISSING:expected={AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB},actual={contract_git_blob!r}"
        )

    # 2) MANDATORY independent fault-injection context validation (R1R-GPT-QA-02 CE-03 & CE-04!)
    ind_ok, ind_errs, ind = _validate_independent_fault_injection_context(
        expected_fault_injection, verify_on_disk=verify_on_disk
    )
    if not ind_ok:
        violations.extend(ind_errs)

    # 3) Contract CLI list uniqueness & exact authoritative set membership (R1P-GPT-QA-01)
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

    # 4) Observation dictionary completeness & unknown/extra key rejection
    if type(observed_by_cli) is not dict:
        violations.append(f"OBSERVED_BY_CLI_NOT_A_DICT:{type(observed_by_cli).__name__}")
        observed_by_cli = {}

    for obs_cid in sorted(observed_by_cli.keys(), key=lambda x: str(x)):
        if type(obs_cid) is not str or obs_cid not in AUTHORITATIVE_7CLI_SPECS:
            violations.append(f"UNKNOWN_OR_EXTRA_CLI_IN_OBSERVATIONS:{obs_cid!r}")

    cross_cli_bindings: set[Tuple[str, str, str, str, str]] = set()

    # 5) Strict per-CLI verification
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
                "subcommand_verified": False,
                "checkpoint_path_verified": False,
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

        # Concrete SHA-256 hash bindings against independent injection (anti-replay & anti-forgery)
        if ind_ok:
            exp_tgt_sha = ind["target_sha256_by_cli"].get(cid)
            if obs.get("target_sha256_after") != exp_tgt_sha:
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

            # Checkpoint path & independent fault-injection binding (CE-02/03/04)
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

            # Mandatory binding against independent fault-injection context (kills CE-03, CE-04, & replay!)
            ind_errs_before = len(cli_errs)
            if not ind_ok:
                cli_errs.append("INDEPENDENT_FAULT_INJECTION_CONTEXT_UNVERIFIED")
            else:
                if trace.get("run_tx_id") != ind["run_tx_id"]:
                    cli_errs.append(f"TRACE_RUN_TX_ID_MISMATCH_OR_REPLAY:expected={ind['run_tx_id']},actual={trace.get('run_tx_id')!r}")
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
                cross_cli_bindings.add((str(trace.get("run_tx_id")), obs_cp_norm, inj_barrier_norm, str(inj_barrier_sha), str(inj_cid)))

            # Complete exact legal call chain verification (kills CE-01, CE-02, old CE-04, old CE-05!)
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

    unique_contract_count = len(contract_by_id)
    unique_observed_count = len(observed_by_cli)
    ok = (
        len(violations) == 0
        and ind_ok
        and len(seen_contract_ids) == 7
        and unique_contract_count == 7
        and unique_observed_count == 7
        and set(contract_by_id.keys()) == set(AUTHORITATIVE_7CLI_SPECS.keys())
        and set(observed_by_cli.keys()) == set(AUTHORITATIVE_7CLI_SPECS.keys())
        and len(cross_cli_bindings) == 1
    )
    return {
        "status": "PASS" if ok else "FAIL",
        "pass": ok,
        "cli_count": len(seen_contract_ids),
        "unique_contract_cli_count": unique_contract_count,
        "unique_observed_cli_count": unique_observed_count,
        "authoritative_contract_sha256_verified": type(contract_sha256) is str and contract_sha256 == AUTHORITATIVE_FROZEN_7CLI_SHA256,
        "authoritative_contract_git_blob_verified": type(contract_git_blob) is str and contract_git_blob == AUTHORITATIVE_FROZEN_7CLI_GIT_BLOB,
        "independent_fault_injection_verified": ind_ok,
        "verify_on_disk_enabled": verify_on_disk,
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
        elif st == "FAIL":
            fail_reasons.append(f"CHECK_FAILED:{req}")
        elif st == "BLOCKED":
            blocked_reasons.append(f"CHECK_BLOCKED:{req}")
        elif st == "NOT_RUN":
            not_run_reasons.append(f"CHECK_NOT_RUN:{req}")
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

    # 1) Digest + static scan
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

            # 7-CLI Failure-Code + Exact Complete Legal Call-Chain + Mandatory Independent Injection Binding
            if not pcbnew_available:
                for k in ("ALL_7_KICAD9_CLIS_FAILURE_CODE_BINDING", "ALL_7_KICAD9_CLIS_POSITIVE_CONTROL", "WRONG_PERMISSION_DISTINCT_ERROR_COUNTEREXAMPLE"):
                    checks[k] = {"status": "NOT_RUN", "pass": False, "reason": "pcbnew_unavailable"}
            else:
                import pcbnew  # noqa: F401
                import halo_patch_engine_v3 as hp3  # noqa: E402
                import test_crypto_fixtures as tcf  # noqa: E402

                with tempfile.TemporaryDirectory(prefix="off_v327_7cli_v42_") as td:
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
                    z.SetZoneName("OFFLINE_V42_ADD")
                    o = z.Outline(); o.NewOutline()
                    for px, py in [(0.5, 0.5), (10.0, 0.5), (10.0, 5.0), (0.5, 5.0)]:
                        o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
                    b_add.Add(z)
                    after_p = tdp / "after.kicad_pcb"
                    pcbnew.SaveBoard(str(after_p), b_add)
                    patch_p = tdp / "valid_patch.json"
                    hp3.export_patch_v3(target_pcb, after_p, patch_p, "OFFLINE_V42", explicit_lib_root=hw_iso, snapshot_version="OFFLINE")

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

                    # A) NEGATIVE FAULT-INJECTION BINDING WITH MANDATORY INDEPENDENT CONTEXT & ON-DISK PROOF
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
                    run_tx_id = f"r1s_v42_{uuid.uuid4().hex[:16]}"
                    independent_fault_injection = {
                        "injection_source": "independent_harness_barrier_injection",
                        "run_tx_id": run_tx_id,
                        "checkpoint_path": str(cp_n),
                        "checkpoint_sha256": cp_n_pre,
                        "ledger_path": str(led_n),
                        "ledger_sha256": led_n_pre,
                        "barrier_path": str(barrier_path),
                        "barrier_sha256": barrier_sha_pre,
                        "barrier_commit_id": injected_commit_id,
                        "target_sha256_by_cli": {cid: orig_t_sha for cid, _, _, _, _, _, orig_t_sha in cli_defs},
                    }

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
                        expected_fault_injection=independent_fault_injection,
                        verify_on_disk=True,
                    )
                    neg_eval["frozen_contract_sha256"] = frozen_7cli_sha256
                    neg_eval["frozen_contract_git_blob"] = frozen_7cli_git_blob
                    neg_eval["independent_fault_injection"] = independent_fault_injection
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
    ap = argparse.ArgumentParser(description="Strict-contract v4.2 offline verifier for HALO EDA v3.2.7")
    ap.add_argument("--profile", choices=("auto", "posix_kicad9", "windows_ntfs"), default="auto")
    args = ap.parse_args(argv)
    report = run_verification(profile=args.profile)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
