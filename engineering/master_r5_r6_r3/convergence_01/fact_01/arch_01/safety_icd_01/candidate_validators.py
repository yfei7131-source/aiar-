#!/usr/bin/env python3
"""
HALO-SAFETY-ICD-01 (IC01-CONV-04 | DEC-183)
Independent Research Candidate Validators addressing:
  - CONV03-GPT-01: Read-only archive verification separated from output-isolated revalidation.
  - CONV03-GPT-02: Strict finite-numeric, type, node, and time-window TB6 candidate gate
                   (rejects NaN/Inf/None/bool/invalid types; preserves strict '< 10.0 mA'
                    standing gate; prevents reverse-only PASS from overriding standing FAIL).
  - CONV03-GPT-03: End-to-end bilateral L/R Pogo mating validator bound to signed drawing hash,
                   4-hop bijection, L/R mirror orientation, make/break sequence, and finite
                   positive tolerance margin (rejects number-equality + boolean-flag shortcuts).
  - EDA-KNOWLEDGE-01 Synthetic Rule-Mapping Guard: Mandatory safety rules bypass single-scene
                   and Top-K filtering; cross-domain omission or UNKNOWN never returns PASS.

Pure Python standard library ONLY. Does NOT modify original REQ-CONV-01 validators.
"""

from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import datetime
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Callable

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
UNKNOWN_TOKENS = {"", "UNKNOWN", "UNSPECIFIED", "TBD", "N/A", "NONE", "NULL"}


def _is_finite_real(val: Any) -> bool:
    """True strictly for real int/float that is NOT bool and IS finite (not NaN/Inf)."""
    if isinstance(val, bool):
        return False
    if not isinstance(val, (int, float)):
        return False
    return math.isfinite(val)


def _is_valid_text_token(val: Any) -> bool:
    if not isinstance(val, str):
        return False
    s = val.strip()
    if not s or s.upper() in UNKNOWN_TOKENS:
        return False
    return True


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_directory_hashes(directory: Path) -> dict[str, str]:
    """Compute sorted relative-path -> SHA-256 map for every file in directory (read-only)."""
    root = directory.resolve()
    snap: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            snap[p.relative_to(root).as_posix()] = sha256_file(p)
    return snap


# =============================================================================
# CONV03-GPT-01: Read-Only Archive Verification + Output-Isolated Revalidation
# =============================================================================

def verify_archive_readonly(archive_dir: Path) -> dict[str, Any]:
    """
    Strictly read-only verification of an archived delivery directory:
      - Verifies MANIFEST.json (excluding self & SHA256SUMS.txt)
      - Verifies SHA256SUMS.txt (excluding self only)
      - Checks zero unlisted files
      - Takes pre/post SHA-256 snapshots to prove ZERO bytes mutated inside archive_dir
    """
    root = archive_dir.resolve()
    pre_snap = snapshot_directory_hashes(root)
    errors: list[str] = []

    mp = root / "MANIFEST.json"
    sp = root / "SHA256SUMS.txt"
    listed: dict[str, dict[str, Any]] = {}

    if not mp.exists():
        errors.append("MANIFEST.json missing")
    else:
        try:
            manifest = json.loads(mp.read_text(encoding="utf-8"))
            files = manifest.get("files")
            if not isinstance(files, list):
                errors.append("MANIFEST.json missing 'files' list")
            else:
                for entry in files:
                    rel = entry.get("path", "")
                    if rel in ("MANIFEST.json", "SHA256SUMS.txt"):
                        errors.append(f"MANIFEST self-reference prohibited: {rel}")
                        continue
                    listed[rel] = entry
                    fp = root / rel
                    if not fp.exists():
                        errors.append(f"MANIFEST listed file missing: {rel}")
                        continue
                    if fp.stat().st_size != entry.get("bytes"):
                        errors.append(f"MANIFEST byte size mismatch: {rel}")
                    if sha256_file(fp) != entry.get("sha256"):
                        errors.append(f"MANIFEST sha256 mismatch: {rel}")
        except Exception as exc:
            errors.append(f"MANIFEST parse error: {exc}")

    for rel in pre_snap:
        if rel in ("MANIFEST.json", "SHA256SUMS.txt"):
            continue
        if rel not in listed:
            errors.append(f"Unlisted file in archive: {rel}")

    sums_count = 0
    if not sp.exists():
        errors.append("SHA256SUMS.txt missing")
    else:
        lines = [ln.strip() for ln in sp.read_text(encoding="utf-8").splitlines() if ln.strip()]
        sums_count = len(lines)
        if listed and len(lines) != len(listed) + 1:
            errors.append(f"SHA256SUMS entry count {len(lines)} != expected {len(listed) + 1}")
        seen_sums = set()
        for ln in lines:
            parts = ln.split(None, 1)
            if len(parts) != 2:
                errors.append(f"Malformed SHA256SUMS line: {ln}")
                continue
            exp_sha, rel = parts[0].lower(), parts[1].strip()
            if rel == "SHA256SUMS.txt":
                errors.append("SHA256SUMS self-reference prohibited")
                continue
            seen_sums.add(rel)
            fp = root / rel
            if not fp.exists() or sha256_file(fp) != exp_sha:
                errors.append(f"SHA256SUMS hash mismatch: {rel}")
        if "MANIFEST.json" not in seen_sums:
            errors.append("SHA256SUMS missing MANIFEST.json")

    post_snap = snapshot_directory_hashes(root)
    immutability_ok = (pre_snap == post_snap)
    if not immutability_ok:
        errors.append("ARCHIVE_MUTATED_DURING_READONLY_VERIFY")

    return {
        "mode": "READONLY_ARCHIVE_VERIFY",
        "archive_dir": str(root),
        "manifest_files": len(listed),
        "sha256sums_entries": sums_count,
        "archive_file_count": len(pre_snap),
        "archive_hashes_unchanged": immutability_ok,
        "errors": errors,
        "pass": (len(errors) == 0 and immutability_ok),
    }


def _is_path_inside(child: Path, parent: Path) -> bool:
    c = child.resolve()
    p = parent.resolve()
    return c == p or p in c.parents


def run_isolated_revalidation(
    archive_dir: Path,
    external_output_dir: Path,
    revalidator_fn: Callable[[Path], dict[str, Any]],
    report_filename: str = "REVALIDATION_REPORT.json",
) -> dict[str, Any]:
    """
    Executes live revalidation against archive_dir in read-only fashion while writing
    ALL timestamped outputs strictly into external_output_dir (outside archive_dir).
    Proves archive_dir pre-hashes == post-hashes bit-for-bit.
    """
    arch = archive_dir.resolve()
    out_dir = external_output_dir.resolve()

    # Guard: output directory MUST NOT be archive_dir or nested inside archive_dir
    if _is_path_inside(out_dir, arch):
        return {
            "mode": "ISOLATED_REVALIDATION",
            "verdict": "REJECT_OUTPUT_INSIDE_ARCHIVE",
            "pass": False,
            "reason": f"Output directory ({out_dir}) is inside or equal to read-only archive ({arch}).",
            "archive_hashes_unchanged": True,
        }

    pre_snap = snapshot_directory_hashes(arch)
    readonly_res = verify_archive_readonly(arch)
    reval_res = revalidator_fn(arch)
    post_snap = snapshot_directory_hashes(arch)
    immutability_ok = (pre_snap == post_snap)

    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "mode": "ISOLATED_REVALIDATION",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "archive_dir": str(arch),
        "external_output_dir": str(out_dir),
        "readonly_archive_check": readonly_res,
        "live_revalidation_result": reval_res,
        "archive_file_count": len(pre_snap),
        "archive_hashes_unchanged": immutability_ok,
        "verdict": "PASS" if (readonly_res["pass"] and bool(reval_res.get("pass")) and immutability_ok) else "FAIL",
        "pass": bool(readonly_res["pass"] and bool(reval_res.get("pass")) and immutability_ok),
    }
    report_path = out_dir / report_filename
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    report["written_report_path"] = str(report_path)
    return report


# =============================================================================
# CONV03-GPT-02: Strict Finite-Number / Type / Node / Window TB6 Gate
# =============================================================================

def eval_tb6_candidate(
    branch_fwd_mA: Any,
    branch_rev_mA: Any,
    measurement_node: Any,
    time_window: Any,
    limit_mA: Any = 10.0,
) -> dict[str, Any]:
    """
    Candidate TB6 evaluator enforcing:
      1. Strict real finite numeric inputs (rejects NaN, +Inf, -Inf, None, bool, str, objects).
      2. Strict positive finite limit_mA (default 10.0 mA).
      3. Non-empty, non-UNKNOWN measurement_node and time_window.
      4. Standing bidirectional gate: max(|fwd|, |rev|) < limit_mA (strict '<', NOT '<=').
      5. Historical reverse-only subcheck reported separately and NEVER allowed to override standing FAIL.
    """
    if not (_is_finite_real(branch_fwd_mA) and _is_finite_real(branch_rev_mA) and _is_finite_real(limit_mA)):
        return {
            "standing_verdict": "REJECT_INVALID_INPUT",
            "pass": False,
            "reason": "Non-finite or illegal type (NaN/Inf/None/bool/str/non-numeric) rejected.",
            "historical_reverse_subcheck": "NOT_EVALUATED_INVALID_INPUT",
            "reverse_override_permitted": False,
        }
    if float(limit_mA) <= 0.0:
        return {
            "standing_verdict": "REJECT_INVALID_INPUT",
            "pass": False,
            "reason": "limit_mA must be strictly positive finite.",
            "historical_reverse_subcheck": "NOT_EVALUATED_INVALID_INPUT",
            "reverse_override_permitted": False,
        }
    if not (_is_valid_text_token(measurement_node) and _is_valid_text_token(time_window)):
        return {
            "standing_verdict": "UNKNOWN_REJECT_PASS",
            "pass": False,
            "reason": "Missing or UNKNOWN measurement_node or time_window MUST NOT pass.",
            "historical_reverse_subcheck": "UNKNOWN_REJECT_PASS",
            "reverse_override_permitted": False,
        }

    fwd = float(branch_fwd_mA)
    rev = float(branch_rev_mA)
    lim = float(limit_mA)
    abs_peak = max(abs(fwd), abs(rev))
    rev_abs = abs(rev)

    standing_pass = abs_peak < lim  # Strict '<'
    rev_sub_pass = rev_abs < lim

    return {
        "standing_verdict": "PASS" if standing_pass else "FAIL",
        "pass": standing_pass,
        "abs_peak_mA": abs_peak,
        "limit_mA": lim,
        "strict_inequality": "<",
        "measurement_node": measurement_node.strip(),
        "time_window": time_window.strip(),
        "historical_reverse_subcheck": "PASS" if rev_sub_pass else "FAIL",
        "reverse_abs_mA": rev_abs,
        "reverse_override_permitted": False,
        "note": "Standing bidirectional gate governs verdict; reverse-only subcheck CANNOT override standing FAIL.",
    }


# =============================================================================
# CONV03-GPT-03: Bilateral 4-Hop Pogo Mating & Sequence/Tolerance Validator
# =============================================================================

def _validate_bijection_1_to_8(mapping: Any) -> tuple[bool, dict[int, int]]:
    if not isinstance(mapping, dict) or len(mapping) != 8:
        return False, {}
    out: dict[int, int] = {}
    for k, v in mapping.items():
        if isinstance(k, bool) or isinstance(v, bool):
            return False, {}
        try:
            ki = int(k)
            vi = int(v)
        except Exception:
            return False, {}
        if ki not in range(1, 9) or vi not in range(1, 9):
            return False, {}
        out[ki] = vi
    if set(out.keys()) != set(range(1, 9)) or set(out.values()) != set(range(1, 9)):
        return False, {}
    return True, out


def eval_pogo_mating_candidate(spec: Any) -> dict[str, Any]:
    """
    End-to-end bilateral L/R Pogo mating validator.
    NEVER passes on pin-number equality or boolean drawing flags alone!
    Requires:
      - Signed vendor drawing with valid 64-hex SHA-256 and verified=True
      - Both 'left' and 'right' sides present with:
          * pad_roles: exact board pads for DET and GND
          * board_to_vendor_contact_map: 1..8 -> 1..8 bijection (covers flex/harness hop)
          * mirror_orientation: plug_pin1_index, target_pin1_index, sagittal_mirror_verified=True
          * recessed_vendor_contact (int 1..8)
          * make_order (first MUST be GND, last MUST be DET) & break_order (first MUST be DET, last MUST be GND)
          * tolerance_stack_mm: finite recess_min_mm > 0, finite worst_case_skew_coplanarity_mm >= 0, margin > 0
    """
    if not isinstance(spec, dict):
        return {"verdict": "REJECT_INVALID_INPUT", "pass": False, "reasons": ["Input spec must be a dict."]}

    missing_evidence: list[str] = []
    conflicts: list[str] = []

    # Reject legacy shortcut keys if full drawing evidence is absent
    drw = spec.get("signed_vendor_drawing")
    if not isinstance(drw, dict):
        missing_evidence.append("Missing structured signed_vendor_drawing (boolean flag alone is prohibited).")
    else:
        if not _is_valid_text_token(drw.get("doc_id")):
            missing_evidence.append("signed_vendor_drawing.doc_id missing or UNKNOWN.")
        sha = drw.get("sha256", "")
        if not isinstance(sha, str) or not HEX64_RE.match(sha.lower()):
            missing_evidence.append("signed_vendor_drawing.sha256 missing or not valid 64-hex.")
        if drw.get("verified") is not True:
            missing_evidence.append("signed_vendor_drawing.verified is not strictly True.")

    sides = spec.get("sides")
    if not isinstance(sides, dict) or not {"left", "right"}.issubset(sides.keys()):
        missing_evidence.append("Both 'left' and 'right' bilateral temple side records are required.")
    else:
        for side_name in ("left", "right"):
            sd = sides.get(side_name)
            if not isinstance(sd, dict):
                missing_evidence.append(f"Side '{side_name}' record must be a dict.")
                continue

            # 1. Bijection map (Board pad -> Vendor contact)
            ok_map, b2v = _validate_bijection_1_to_8(sd.get("board_to_vendor_contact_map"))
            if not ok_map:
                missing_evidence.append(f"{side_name}: missing valid 1..8 bijection board_to_vendor_contact_map.")

            # 2. Pad roles
            det_pad = sd.get("board_det_pad")
            gnd_pads = sd.get("board_gnd_pads")
            recess_contact = sd.get("recessed_vendor_contact")
            if isinstance(det_pad, bool) or not isinstance(det_pad, int) or det_pad not in range(1, 9):
                missing_evidence.append(f"{side_name}: board_det_pad missing/invalid.")
            if not isinstance(gnd_pads, list) or not gnd_pads or any(isinstance(x, bool) or not isinstance(x, int) or x not in range(1, 9) for x in gnd_pads):
                missing_evidence.append(f"{side_name}: board_gnd_pads missing/invalid.")
            if isinstance(recess_contact, bool) or not isinstance(recess_contact, int) or recess_contact not in range(1, 9):
                missing_evidence.append(f"{side_name}: recessed_vendor_contact missing/invalid.")

            # 3. Mirror orientation
            mo = sd.get("mirror_orientation")
            if not isinstance(mo, dict):
                missing_evidence.append(f"{side_name}: mirror_orientation missing.")
            else:
                if not _is_valid_text_token(mo.get("plug_pin1_index")):
                    missing_evidence.append(f"{side_name}: plug_pin1_index missing/UNKNOWN.")
                if not _is_valid_text_token(mo.get("target_pin1_index")):
                    missing_evidence.append(f"{side_name}: target_pin1_index missing/UNKNOWN.")
                if mo.get("sagittal_mirror_verified") is not True:
                    missing_evidence.append(f"{side_name}: sagittal_mirror_verified is not True.")

            # 4. Make/break sequence
            seq = sd.get("contact_sequence")
            if not isinstance(seq, dict):
                missing_evidence.append(f"{side_name}: contact_sequence missing.")
            else:
                mk = seq.get("make_order")
                bk = seq.get("break_order")
                if not isinstance(mk, list) or len(mk) < 2 or not isinstance(bk, list) or len(bk) < 2:
                    missing_evidence.append(f"{side_name}: make_order/break_order incomplete.")
                else:
                    if mk[0] != "GND":
                        conflicts.append(f"{side_name}: make_order[0]={mk[0]!r} MUST be 'GND'.")
                    if mk[-1] != "DET":
                        conflicts.append(f"{side_name}: make_order[-1]={mk[-1]!r} MUST be 'DET' (make-last).")
                    if bk[0] != "DET":
                        conflicts.append(f"{side_name}: break_order[0]={bk[0]!r} MUST be 'DET' (break-first).")
                    if bk[-1] != "GND":
                        conflicts.append(f"{side_name}: break_order[-1]={bk[-1]!r} MUST be 'GND' (break-last).")

            # 5. Tolerance stack (finite positive margin required)
            tol = sd.get("tolerance_stack_mm")
            if not isinstance(tol, dict):
                missing_evidence.append(f"{side_name}: tolerance_stack_mm missing.")
            else:
                r_min = tol.get("recess_min_mm")
                skew = tol.get("worst_case_skew_coplanarity_mm")
                if not (_is_finite_real(r_min) and _is_finite_real(skew)):
                    missing_evidence.append(f"{side_name}: tolerance_stack_mm has non-finite or missing values.")
                elif float(r_min) <= 0.0 or float(skew) < 0.0:
                    conflicts.append(f"{side_name}: illegal tolerance bounds recess_min_mm={r_min}, skew={skew}.")
                elif float(r_min) - float(skew) <= 0.0:
                    conflicts.append(
                        f"{side_name}: recess_min_mm ({r_min}) <= worst_case_skew_coplanarity_mm ({skew}) -> break-first margin <= 0!"
                    )

            # 6. Physical recessed pin alignment check (only when map & pads are valid)
            if ok_map and isinstance(det_pad, int) and not isinstance(det_pad, bool) and isinstance(gnd_pads, list) and isinstance(recess_contact, int) and not isinstance(recess_contact, bool):
                det_vendor_contact = b2v.get(det_pad)
                gnd_vendor_contacts = {b2v.get(gp) for gp in gnd_pads}
                if recess_contact in gnd_vendor_contacts:
                    conflicts.append(f"{side_name}: SEVERE HAZARD — recessed contact {recess_contact} maps to GND!")
                if det_vendor_contact != recess_contact:
                    conflicts.append(
                        f"{side_name}: DET board pad {det_pad} maps to vendor contact {det_vendor_contact}, NOT recessed contact {recess_contact}!"
                    )

    if conflicts:
        return {
            "verdict": "CONFLICT_UNSAFE_MATING",
            "pass": False,
            "conflicts": conflicts,
            "missing_evidence": missing_evidence,
        }
    if missing_evidence:
        return {
            "verdict": "UNKNOWN_WAIT_EVIDENCE",
            "pass": False,
            "conflicts": [],
            "missing_evidence": missing_evidence,
        }
    return {
        "verdict": "VERIFIED_SAFE_MATING",
        "pass": True,
        "conflicts": [],
        "missing_evidence": [],
    }


# =============================================================================
# EDA-KNOWLEDGE-01: Synthetic Anti-Top-K Mandatory-Safety Rule Guard
# =============================================================================

def retrieve_rules_naive_single_scene_topk(
    rules: list[dict[str, Any]],
    detected_scene: str,
    query_tags: set[str],
    k: int = 2,
) -> list[dict[str, Any]]:
    """Simulates external PCB-K retrieval.py single-scene + Top-K behavior (for counterexample proof)."""
    cands = [r for r in rules if r["scene"] == detected_scene]
    scored = sorted(
        cands,
        key=lambda r: (-len(set(r.get("tags", [])) & query_tags), -r.get("priority_weight", 0), r["id"]),
    )
    return scored[:k]


def retrieve_and_evaluate_halo_safe(
    rules: list[dict[str, Any]],
    matched_scenes: set[str],
    query_tags: set[str],
    k_advisory: int = 2,
) -> dict[str, Any]:
    """
    HALO-safe candidate rule engine:
      1. ALWAYS loads 100% of tier=='MANDATORY_SAFETY' rules across ALL domains (immune to scene & Top-K).
      2. Unions advisory rules across ALL matched_scenes (bounded by k_advisory for non-safety advisory only).
      3. Never returns PASS if any mandatory safety rule is missing, UNKNOWN, or FAILED.
    """
    mandatory_all = [r for r in rules if r.get("tier") == "MANDATORY_SAFETY"]
    advisory_pool = [
        r for r in rules
        if r.get("tier") != "MANDATORY_SAFETY" and r.get("scene") in matched_scenes
    ]
    advisory_sorted = sorted(
        advisory_pool,
        key=lambda r: (-len(set(r.get("tags", [])) & query_tags), -r.get("priority_weight", 0), r["id"]),
    )[:k_advisory]

    loaded = mandatory_all + advisory_sorted
    unknown_ids = [r["id"] for r in mandatory_all if str(r.get("applicability_status", "")).upper() == "UNKNOWN"]
    failed_ids = [r["id"] for r in mandatory_all if str(r.get("applicability_status", "")).upper() == "FAIL"]

    if failed_ids:
        verdict = "FAIL_MANDATORY_SAFETY"
        ok = False
    elif unknown_ids:
        verdict = "BLOCKED_UNKNOWN_APPLICABILITY"
        ok = False
    else:
        verdict = "PASS_SYNTHETIC_CHECK"
        ok = True

    return {
        "verdict": verdict,
        "pass": ok,
        "mandatory_loaded_ids": [r["id"] for r in mandatory_all],
        "advisory_loaded_ids": [r["id"] for r in advisory_sorted],
        "total_loaded": len(loaded),
        "unknown_mandatory_ids": unknown_ids,
        "failed_mandatory_ids": failed_ids,
    }
