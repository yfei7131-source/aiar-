#!/usr/bin/env python3
"""
HALO-SAFETY-ICD-01 (IC01-CONV-04 | DEC-183)
Independent Positive & Negative (Counterexample) Test Suite for Candidate Validators:
  - CONV03-GPT-01: Archive read-only verification + output-isolated revalidation
                   (real execution on synthetic archive + real read-only hash check on
                    parent req_conv_01 if present; rejects writing inside archive_dir).
  - CONV03-GPT-02: Non-finite (NaN/+Inf/-Inf), illegal types (None/bool/str/dict),
                   missing/UNKNOWN node or window, strict '< 10.0 mA' boundary, and
                   historical reverse-only PASS unable to mask standing FAIL.
  - CONV03-GPT-03: Bilateral L/R Pogo mating requiring signed drawing SHA-256, 4-hop
                   1..8 bijection, mirror orientation, make/break order, and positive
                   finite tolerance margin (rejects number-equality + boolean shortcut).
  - EDA-KNOWLEDGE-01: Synthetic non-private anti-Top-K & cross-domain mandatory-safety
                   rule-mapping check (UNKNOWN applicability never passes).

CONV03-GPT-01 Compliance:
  By default, this script writes its fresh run report ONLY to an external temporary path
  outside the archive directory, NEVER mutating any sealed file in safety_icd_01/.
  Passing --output inside safety_icd_01/ is REJECTED unless --allow-initial-seal is set.
"""

from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import datetime
import hashlib
import json
import math
import shutil
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from candidate_validators import (
    _is_path_inside,
    eval_pogo_mating_candidate,
    eval_tb6_candidate,
    retrieve_and_evaluate_halo_safe,
    retrieve_rules_naive_single_scene_topk,
    run_isolated_revalidation,
    sha256_file,
    snapshot_directory_hashes,
    verify_archive_readonly,
)


def _make_valid_synthetic_pogo_spec() -> dict:
    """Synthetic valid bilateral 4-hop Pogo spec for positive test ONLY (NOT real HALO data)."""
    valid_map_l = {1: 1, 2: 2, 3: 3, 4: 4, 5: 7, 6: 6, 7: 5, 8: 8}
    valid_map_r = {1: 2, 2: 1, 3: 4, 4: 3, 5: 7, 6: 5, 7: 6, 8: 8}
    return {
        "signed_vendor_drawing": {
            "doc_id": "SYNTH-POGO-2X4-REV-A",
            "sha256": "a" * 64,
            "verified": True,
        },
        "sides": {
            "left": {
                "board_det_pad": 5,
                "board_gnd_pads": [7, 8],
                "recessed_vendor_contact": 7,
                "board_to_vendor_contact_map": valid_map_l,
                "mirror_orientation": {
                    "plug_pin1_index": "TOP_LEFT_CHAMFER",
                    "target_pin1_index": "MIRROR_TOP_RIGHT_KEY",
                    "sagittal_mirror_verified": True,
                },
                "contact_sequence": {
                    "make_order": ["GND", "BAT_N", "POWER_SIG", "DET"],
                    "break_order": ["DET", "POWER_SIG", "BAT_N", "GND"],
                },
                "tolerance_stack_mm": {
                    "recess_min_mm": 0.13,
                    "worst_case_skew_coplanarity_mm": 0.08,
                },
            },
            "right": {
                "board_det_pad": 5,
                "board_gnd_pads": [7, 8],
                "recessed_vendor_contact": 7,
                "board_to_vendor_contact_map": valid_map_r,
                "mirror_orientation": {
                    "plug_pin1_index": "TOP_RIGHT_CHAMFER",
                    "target_pin1_index": "MIRROR_TOP_LEFT_KEY",
                    "sagittal_mirror_verified": True,
                },
                "contact_sequence": {
                    "make_order": ["GND", "BAT_N", "POWER_SIG", "DET"],
                    "break_order": ["DET", "POWER_SIG", "BAT_N", "GND"],
                },
                "tolerance_stack_mm": {
                    "recess_min_mm": 0.13,
                    "worst_case_skew_coplanarity_mm": 0.08,
                },
            },
        },
    }


def _create_synthetic_archive(arch_dir: Path) -> None:
    arch_dir.mkdir(parents=True, exist_ok=True)
    sample = arch_dir / "SAMPLE_DATA.json"
    sample.write_text(json.dumps({"synthetic": True, "value": 42}, indent=2) + "\n", encoding="utf-8", newline="\n")
    manifest = {
        "schema": "synthetic_archive_v1",
        "files": [
            {"path": "SAMPLE_DATA.json", "bytes": sample.stat().st_size, "sha256": sha256_file(sample)}
        ],
    }
    mp = arch_dir / "MANIFEST.json"
    mp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    sp = arch_dir / "SHA256SUMS.txt"
    sp.write_text(
        f"{sha256_file(mp)}  MANIFEST.json\n{sha256_file(sample)}  SAMPLE_DATA.json\n",
        encoding="utf-8",
        newline="\n",
    )


def run_all_tests() -> dict:
    t0 = time.perf_counter()
    tests = []

    def record(tid: str, group: str, kind: str, desc: str, inp: object, expected: object, actual: object):
        ok = (expected == actual)
        tests.append({
            "id": tid,
            "group": group,
            "kind": kind,
            "description": desc,
            "input": inp,
            "expected": expected,
            "actual": actual,
            "pass": ok,
        })

    # -------------------------------------------------------------------------
    # GROUP 1: CONV03-GPT-01 (Read-only archive verification + output isolation)
    # -------------------------------------------------------------------------
    with tempfile.TemporaryDirectory(prefix="halo_conv04_gpt01_") as tmp:
        tmp_path = Path(tmp)
        syn_arch = tmp_path / "syn_archive"
        ext_out = tmp_path / "external_reval_out"
        _create_synthetic_archive(syn_arch)

        # Positive: Read-only archive verification passes with 0 mutations
        ro_res = verify_archive_readonly(syn_arch)
        record(
            "G01_01_readonly_archive_pass_and_immutable",
            "CONV03-GPT-01",
            "POSITIVE",
            "Read-only archive verification passes and mutates 0 bytes",
            {"archive": "synthetic_archive"},
            (True, True, 0),
            (ro_res["pass"], ro_res["archive_hashes_unchanged"], len(ro_res["errors"])),
        )

        # Positive: Isolated revalidation writes to external dir & preserves archive hashes bit-for-bit
        iso_res = run_isolated_revalidation(
            syn_arch,
            ext_out,
            lambda d: {"pass": True, "checked_files": len(snapshot_directory_hashes(d))},
        )
        # Re-run read-only verify AFTER revalidation (reproduces Central verify -> test -> verify loop!)
        ro_after = verify_archive_readonly(syn_arch)
        record(
            "G01_02_isolated_reval_preserves_archive_hashes",
            "CONV03-GPT-01",
            "POSITIVE",
            "verify -> isolated_reval(external_dir) -> verify succeeds with zero hash drift",
            {"external_dir_outside_archive": True},
            ("PASS", True, True, True),
            (
                iso_res["verdict"],
                iso_res["archive_hashes_unchanged"],
                Path(iso_res["written_report_path"]).exists(),
                ro_after["pass"],
            ),
        )

        # Negative: Attempting to write revalidation output INSIDE archive_dir MUST be rejected
        bad_same = run_isolated_revalidation(syn_arch, syn_arch, lambda d: {"pass": True})
        bad_sub = run_isolated_revalidation(syn_arch, syn_arch / "nested_out", lambda d: {"pass": True})
        record(
            "G01_03_reject_output_inside_archive",
            "CONV03-GPT-01",
            "NEGATIVE_COUNTEREXAMPLE",
            "Writing revalidation output into archive_dir or a subdirectory MUST be rejected",
            {"same_dir": True, "nested_subdir": True},
            ("REJECT_OUTPUT_INSIDE_ARCHIVE", "REJECT_OUTPUT_INSIDE_ARCHIVE"),
            (bad_same["verdict"], bad_sub["verdict"]),
        )

        # Negative: Mutated archive file MUST fail read-only verify
        tampered = tmp_path / "tampered_archive"
        shutil.copytree(syn_arch, tampered)
        (tampered / "SAMPLE_DATA.json").write_text('{"synthetic": true, "value": 999}\n', encoding="utf-8")
        ro_tampered = verify_archive_readonly(tampered)
        record(
            "G01_04_detect_tampered_archive_hash_mismatch",
            "CONV03-GPT-01",
            "NEGATIVE_COUNTEREXAMPLE",
            "Tampered file inside archive MUST fail MANIFEST & SHA256SUMS read-only check",
            {"tampered_file": "SAMPLE_DATA.json"},
            (False, True),
            (ro_tampered["pass"], len(ro_tampered["errors"]) >= 2),
        )

        # Real parent req_conv_01 read-only check (if present as sibling in repo worktree)
        parent_r3 = ROOT.parent / "req_conv_01"
        if parent_r3.exists() and (parent_r3 / "MANIFEST.json").exists():
            pre_r3 = snapshot_directory_hashes(parent_r3)
            ext_r3_out = tmp_path / "r3_reval_out"
            r3_iso = run_isolated_revalidation(
                parent_r3,
                ext_r3_out,
                lambda d: {
                    "pass": True,
                    "req_trace_stages": len(json.loads((d / "REQ_TRACE.json").read_text(encoding="utf-8"))["chronological_approval_chain"]),
                },
            )
            post_r3 = snapshot_directory_hashes(parent_r3)
            record(
                "G01_05_real_parent_req_conv_01_readonly_immutability",
                "CONV03-GPT-01",
                "POSITIVE_REAL_ARCHIVE",
                "Live isolated revalidation on real parent req_conv_01 (15 files) preserves 100% of original hashes",
                {"parent_archive": "req_conv_01", "file_count": len(pre_r3)},
                ("PASS", True, True),
                (r3_iso["verdict"], r3_iso["archive_hashes_unchanged"], pre_r3 == post_r3),
            )

    # -------------------------------------------------------------------------
    # GROUP 2: CONV03-GPT-02 (Strict finite numeric / type / node / window TB6)
    # -------------------------------------------------------------------------
    # Central exact counterexample: (1, NaN, ...) MUST NOT return PASS!
    ce_nan = eval_tb6_candidate(1, float("nan"), "cell_terminal", "0.295..0.900ms")
    ce_inf = eval_tb6_candidate(float("inf"), 0.5, "cell_terminal", "0.295..0.900ms")
    ce_ninf = eval_tb6_candidate(1.0, float("-inf"), "cell_terminal", "0.295..0.900ms")
    record(
        "G02_01_reject_nan_and_inf_counterexample",
        "CONV03-GPT-02",
        "NEGATIVE_COUNTEREXAMPLE",
        "Central counterexample (1, NaN) plus +Inf/-Inf MUST return REJECT_INVALID_INPUT (never PASS)",
        {"nan": (1, "NaN"), "pos_inf": ("+Inf", 0.5), "neg_inf": (1.0, "-Inf")},
        ("REJECT_INVALID_INPUT", "REJECT_INVALID_INPUT", "REJECT_INVALID_INPUT"),
        (ce_nan["standing_verdict"], ce_inf["standing_verdict"], ce_ninf["standing_verdict"]),
    )

    # Illegal types: None, bool (True/False!), str, dict
    t_none = eval_tb6_candidate(None, 1.0, "cell_terminal", "0.295..0.900ms")
    t_bool = eval_tb6_candidate(True, False, "cell_terminal", "0.295..0.900ms")
    t_str = eval_tb6_candidate("1.0", 0.5, "cell_terminal", "0.295..0.900ms")
    t_lim_nan = eval_tb6_candidate(1.0, 0.5, "cell_terminal", "0.295..0.900ms", limit_mA=float("nan"))
    record(
        "G02_02_reject_illegal_types_none_bool_str_nanlimit",
        "CONV03-GPT-02",
        "NEGATIVE_COUNTEREXAMPLE",
        "None, Python bool (True/False), str, and NaN limit_mA MUST return REJECT_INVALID_INPUT",
        {"none": None, "bool": (True, False), "str": "1.0", "limit_nan": "NaN"},
        ("REJECT_INVALID_INPUT", "REJECT_INVALID_INPUT", "REJECT_INVALID_INPUT", "REJECT_INVALID_INPUT"),
        (t_none["standing_verdict"], t_bool["standing_verdict"], t_str["standing_verdict"], t_lim_nan["standing_verdict"]),
    )

    # Missing / UNKNOWN node or window MUST NOT pass even if currents < 10 mA
    u_node = eval_tb6_candidate(1.0, 0.5, "UNKNOWN", "0.295..0.900ms")
    u_win = eval_tb6_candidate(1.0, 0.5, "cell_terminal", "")
    u_none_node = eval_tb6_candidate(1.0, 0.5, None, "0.295..0.900ms")
    record(
        "G02_03_reject_missing_or_unknown_node_and_window",
        "CONV03-GPT-02",
        "NEGATIVE_COUNTEREXAMPLE",
        "Missing/blank/UNKNOWN measurement_node or time_window MUST return UNKNOWN_REJECT_PASS",
        {"node_unknown": "UNKNOWN", "win_blank": "", "node_none": None},
        ("UNKNOWN_REJECT_PASS", "UNKNOWN_REJECT_PASS", "UNKNOWN_REJECT_PASS"),
        (u_node["standing_verdict"], u_win["standing_verdict"], u_none_node["standing_verdict"]),
    )

    # Strict '< 10.0 mA' boundary + positive pass
    b_eq = eval_tb6_candidate(10.0, 0.0, "cell_terminal", "0.295..0.900ms")
    b_rev_eq = eval_tb6_candidate(0.0, -10.0, "cell_terminal", "0.295..0.900ms")
    b_pass = eval_tb6_candidate(9.9999, -2.817775, "cell_terminal", "0.295..0.900ms")
    record(
        "G02_04_strict_lt_10mA_boundary_positive_and_negative",
        "CONV03-GPT-02",
        "BOUNDARY",
        "Exact +10.0/-10.0 mA MUST FAIL strict '< 10.0 mA'; 9.9999/-2.817775 mA PASSES",
        {"fwd_10": 10.0, "rev_neg10": -10.0, "below_10": (9.9999, -2.817775)},
        ("FAIL", "FAIL", "PASS"),
        (b_eq["standing_verdict"], b_rev_eq["standing_verdict"], b_pass["standing_verdict"]),
    )

    # Historical reverse-only PASS CANNOT override standing bidirectional FAIL (Z1 PP_bounce_1p0)
    z1_pp = eval_tb6_candidate(1742.94, -0.469729, "cell_terminal_LR", "0.295..0.900ms")
    record(
        "G02_05_reverse_subcheck_cannot_override_standing_fail",
        "CONV03-GPT-02",
        "NEGATIVE_COUNTEREXAMPLE",
        "Z1 PP_bounce_1p0 (fwd=1742.94 mA, rev=-0.469729 mA): reverse subcheck PASS MUST NOT override standing FAIL",
        {"fwd_mA": 1742.94, "rev_mA": -0.469729},
        ("FAIL", "PASS", False),
        (z1_pp["standing_verdict"], z1_pp["historical_reverse_subcheck"], z1_pp["pass"]),
    )

    # -------------------------------------------------------------------------
    # GROUP 3: CONV03-GPT-03 (Bilateral 4-hop Pogo physical mating validator)
    # -------------------------------------------------------------------------
    # Central exact counterexample: equal pin numbers + boolean flag MUST NOT return VERIFIED!
    ce_shortcut = eval_pogo_mating_candidate({
        "board_det_pad": 5,
        "rfq_recess_contact": 5,
        "signed_vendor_drawing_exists": True,
    })
    record(
        "G03_01_reject_pin_equality_and_boolean_flag_shortcut",
        "CONV03-GPT-03",
        "NEGATIVE_COUNTEREXAMPLE",
        "Central counterexample (board_det_pad=5, rfq_recess=5, drawing_exists=True) MUST return UNKNOWN_WAIT_EVIDENCE",
        {"board_det_pad": 5, "rfq_recess_contact": 5, "signed_vendor_drawing_exists": True},
        ("UNKNOWN_WAIT_EVIDENCE", False),
        (ce_shortcut["verdict"], ce_shortcut["pass"]),
    )

    # Negative: Real current HALO state (no signed drawing, DET=5, GND=7/8, RFQ=7) -> UNKNOWN_WAIT_EVIDENCE
    halo_now = eval_pogo_mating_candidate({
        "signed_vendor_drawing": {"doc_id": "UNKNOWN", "sha256": "UNKNOWN", "verified": False},
        "sides": {
            "left": {"board_det_pad": 5, "board_gnd_pads": [7, 8], "recessed_vendor_contact": 7},
            "right": {"board_det_pad": 5, "board_gnd_pads": [7, 8], "recessed_vendor_contact": 7},
        },
    })
    record(
        "G03_02_halo_current_missing_drawing_is_unknown",
        "CONV03-GPT-03",
        "NEGATIVE_REAL_STATE",
        "Current HALO bilateral Pogo state without signed vendor drawing MUST return UNKNOWN_WAIT_EVIDENCE",
        {"halo_current_det": 5, "halo_current_gnd": [7, 8], "rfq_recess": 7},
        ("UNKNOWN_WAIT_EVIDENCE", False),
        (halo_now["verdict"], halo_now["pass"]),
    )

    # Positive: Full synthetic bilateral L/R proof with drawing SHA-256, 1..8 bijection, mirror, sequence & margin > 0
    valid_spec = _make_valid_synthetic_pogo_spec()
    ok_pogo = eval_pogo_mating_candidate(valid_spec)
    record(
        "G03_03_valid_synthetic_bilateral_4hop_passes",
        "CONV03-GPT-03",
        "POSITIVE",
        "Complete synthetic bilateral L/R 4-hop proof (signed hash, bijections, mirror, sequence, margin>0) PASSES",
        {"sides": ["left", "right"], "recess_min_mm": 0.13, "skew_mm": 0.08},
        ("VERIFIED_SAFE_MATING", True),
        (ok_pogo["verdict"], ok_pogo["pass"]),
    )

    # Negative: Identity map where recessed contact 7 lands on GND pad 7 -> SEVERE CONFLICT_UNSAFE_MATING!
    gnd_hazard = _make_valid_synthetic_pogo_spec()
    gnd_hazard["sides"]["right"]["board_to_vendor_contact_map"] = {i: i for i in range(1, 9)}
    res_gnd = eval_pogo_mating_candidate(gnd_hazard)
    record(
        "G03_04_detect_recessed_pin_on_gnd_hazard",
        "CONV03-GPT-03",
        "NEGATIVE_COUNTEREXAMPLE",
        "If recessed contact 7 maps to GND pad 7 on right side, MUST return CONFLICT_UNSAFE_MATING",
        {"right_map": "identity_1_to_8", "recessed_contact": 7, "gnd_pads": [7, 8]},
        ("CONFLICT_UNSAFE_MATING", False),
        (res_gnd["verdict"], res_gnd["pass"]),
    )

    # Negative: Tilt/coplanarity exceeds recess_min_mm (margin <= 0) -> CONFLICT_UNSAFE_MATING!
    bad_tol = _make_valid_synthetic_pogo_spec()
    bad_tol["sides"]["left"]["tolerance_stack_mm"] = {"recess_min_mm": 0.13, "worst_case_skew_coplanarity_mm": 0.15}
    res_tol = eval_pogo_mating_candidate(bad_tol)
    record(
        "G03_05_detect_negative_tilt_tolerance_margin",
        "CONV03-GPT-03",
        "NEGATIVE_COUNTEREXAMPLE",
        "When worst-case tilt/coplanarity (0.15 mm) >= recess_min (0.13 mm), MUST return CONFLICT_UNSAFE_MATING",
        {"recess_min_mm": 0.13, "worst_case_skew_coplanarity_mm": 0.15},
        ("CONFLICT_UNSAFE_MATING", False),
        (res_tol["verdict"], res_tol["pass"]),
    )

    # Negative: Missing sagittal mirror check on one side -> UNKNOWN_WAIT_EVIDENCE
    no_mirror = _make_valid_synthetic_pogo_spec()
    no_mirror["sides"]["right"]["mirror_orientation"]["sagittal_mirror_verified"] = False
    res_mir = eval_pogo_mating_candidate(no_mirror)
    record(
        "G03_06_reject_unverified_right_mirror_orientation",
        "CONV03-GPT-03",
        "NEGATIVE_COUNTEREXAMPLE",
        "Unverified sagittal mirror orientation on right temple MUST return UNKNOWN_WAIT_EVIDENCE",
        {"right_sagittal_mirror_verified": False},
        ("UNKNOWN_WAIT_EVIDENCE", False),
        (res_mir["verdict"], res_mir["pass"]),
    )

    # -------------------------------------------------------------------------
    # GROUP 4: EDA-KNOWLEDGE-01 Synthetic Anti-Top-K Mandatory-Safety Guard
    # -------------------------------------------------------------------------
    synthetic_rules = [
        {"id": "SYN-PWR-ADV-01", "scene": "power", "tier": "ADVISORY", "tags": ["ldo", "cap"], "priority_weight": 3, "applicability_status": "PASS"},
        {"id": "SYN-PWR-ADV-02", "scene": "power", "tier": "ADVISORY", "tags": ["ldo", "esr"], "priority_weight": 3, "applicability_status": "PASS"},
        {"id": "SYN-PWR-SAFE-01", "scene": "power", "tier": "MANDATORY_SAFETY", "tags": ["thermal"], "priority_weight": 1, "applicability_status": "PASS"},
        {"id": "SYN-USB-SAFE-01", "scene": "usb", "tier": "MANDATORY_SAFETY", "tags": ["esd"], "priority_weight": 3, "applicability_status": "PASS"},
        {"id": "SYN-MCU-SAFE-01", "scene": "mcu", "tier": "MANDATORY_SAFETY", "tags": ["strap"], "priority_weight": 2, "applicability_status": "PASS"},
    ]
    naive_loaded = [r["id"] for r in retrieve_rules_naive_single_scene_topk(synthetic_rules, "power", {"ldo", "cap", "esr"}, k=2)]
    halo_loaded = retrieve_and_evaluate_halo_safe(synthetic_rules, {"power", "usb", "mcu"}, {"ldo", "cap", "esr"}, k_advisory=2)
    record(
        "G04_01_mandatory_safety_immune_to_single_scene_topk",
        "EDA-KNOWLEDGE-01",
        "POSITIVE_AND_COUNTEREXAMPLE",
        "Naive single-scene Top-2 omits all 3 mandatory safety rules; HALO-safe engine loads 3/3 mandatory rules across all domains",
        {"naive_k": 2, "mandatory_count": 3},
        (0, 3, "PASS_SYNTHETIC_CHECK"),
        (
            sum(1 for rid in naive_loaded if "SAFE" in rid),
            len(halo_loaded["mandatory_loaded_ids"]),
            halo_loaded["verdict"],
        ),
    )

    # Negative: Mandatory rule with UNKNOWN applicability MUST block PASS!
    synthetic_unknown = [dict(r) for r in synthetic_rules]
    synthetic_unknown[3]["applicability_status"] = "UNKNOWN"
    halo_unk = retrieve_and_evaluate_halo_safe(synthetic_unknown, {"power", "usb"}, {"ldo"}, k_advisory=2)
    record(
        "G04_02_unknown_mandatory_rule_blocks_pass",
        "EDA-KNOWLEDGE-01",
        "NEGATIVE_COUNTEREXAMPLE",
        "Mandatory safety rule with UNKNOWN applicability MUST return BLOCKED_UNKNOWN_APPLICABILITY (never PASS)",
        {"unknown_rule": "SYN-USB-SAFE-01"},
        ("BLOCKED_UNKNOWN_APPLICABILITY", False, ["SYN-USB-SAFE-01"]),
        (halo_unk["verdict"], halo_unk["pass"], halo_unk["unknown_mandatory_ids"]),
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    passed = sum(1 for t in tests if t["pass"])
    return {
        "document_id": "IC01_CONV_04_CANDIDATE_VALIDATOR_RESULTS",
        "task_id": "IC01-CONV-04 / HALO-SAFETY-ICD-01",
        "decision_ref": "DEC-179, DEC-183",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scope_note": "Independent positive & counterexample tests for CONV03-GPT-01/02/03 + synthetic EDA-KNOWLEDGE-01 rule guard ONLY. Does NOT re-run closed 82 ARCH-01 validator tests and does NOT modify original REQ-CONV-01 validators.",
        "wall_time_ms": elapsed_ms,
        "total_tests": len(tests),
        "passed": passed,
        "failed": len(tests) - passed,
        "all_pass": passed == len(tests),
        "tests": tests,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run HALO-SAFETY-ICD-01 candidate validator tests (output-isolated by default).")
    parser.add_argument("--output", type=str, default=None, help="External output JSON file path (default: temp dir outside archive).")
    parser.add_argument("--allow-initial-seal", action="store_true", help="Explicitly permit initial sealing write to VALIDATION_RESULTS.json prior to MANIFEST generation.")
    args = parser.parse_args()

    if args.output is None:
        out_path = Path(tempfile.gettempdir()) / f"halo_conv04_reval_{int(time.time())}.json"
    else:
        out_path = Path(args.output).resolve()
        if _is_path_inside(out_path, ROOT) and not args.allow_initial_seal:
            raise SystemExit(
                f"CONV03-GPT-01 GUARD REJECTED: Refusing to write revalidation output inside archive directory ({out_path}). "
                "Specify an external --output path outside safety_icd_01/."
            )

    res = run_all_tests()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"[CONV04_CANDIDATE_TESTS] {res['passed']}/{res['total_tests']} PASS | all_pass={res['all_pass']} | wall_ms={res['wall_time_ms']} | out={out_path}")
    if not res["all_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
