#!/usr/bin/env python3
"""
IC01-R1-V-00 | V2: Minimal Fix for Extreme-Integer OverflowError (R1U-GPT-HW-01)
at Numeric Conversion Boundary + Affected Geometry Input & Legal Probe Regression.

Contract Anchor: 92b378818bc4a723480d3fed331c60d6405ebfd7
  research/INT-02/CR01-R5-R6-R3/IC01-R1-V/TASK_PLAN_AND_PROMPTS.md (Blob 7a5335134c75b76046ae9ef2d48a48ec3ccaf4b1)

Scope (DEC-106 / V2):
  1. Verbatim reproduction of R1U-GPT-HW-01 (uncaught OverflowError: int too large
     to convert to float) on pinned c556216f:ic01_r1u_closure/scripts/run_u2_geometry_and_joint_matrix.py
     (Blob 571ed3dc166d63a763174ace783a540163e236ee) across ALL 5 numeric input fields
     (zone_box, obstacles, items, clearance, time_limit_s) + span-overflow boundary.
  2. Minimal surgical fix at numeric conversion boundary (_parse_strict_real_r1v +
     validate_inputs_r1v): catches OverflowError safely without formatting giant ints
     into huge strings (prevents Python 3.11+ int_max_str_digits ValueError too!),
     rejects non-finite float/span overflows with structured INVALID_INPUT + error_code
     and is_infeasibility_proof=False (NEVER classified as PROVED_INFEASIBLE!).
  3. Does NOT rewrite solver, does NOT perform 04 ME full board layout.
  4. Retains & regresses R1T-GPT-HW-01 (non-numeric), R1T-GPT-HW-02 (duplicate refdes),
     R1S-GPT-HW-01 (Big-M overhang), R1S-GPT-HW-02 (empty items), applicable historical
     probes (P01..P09), large-but-finite legal overhang probes, and C2 B.Cu Z3 local probe.
"""

import sys
sys.dont_write_bytecode = True

import datetime
import hashlib
import json
import math
import time
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R1U_SCRIPTS = ROOT.parent / "ic01_r1u_closure" / "scripts"
R1T_SCRIPTS = ROOT.parent / "ic01_r1t_closure" / "scripts"
R1S_SCRIPTS = ROOT.parent / "ic01_r1s_closure" / "scripts"
R1R_SCRIPTS = ROOT.parent / "ic01_r1r_closure" / "scripts"
for p in (R1R_SCRIPTS, R1S_SCRIPTS, R1T_SCRIPTS, R1U_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

r1t_t0 = None
r1u_u2 = None


def _ensure_solver_modules():
    global r1t_t0, r1u_u2
    if r1t_t0 is None:
        import run_t0_geometry_regression as _t0
        r1t_t0 = _t0
    if r1u_u2 is None:
        import run_u2_geometry_and_joint_matrix as _u2
        r1u_u2 = _u2

OUT_JSON = ROOT / "V2_GEOMETRY_INPUT_REGRESSION.json"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_strict_sequence(obj) -> bool:
    return isinstance(obj, Sequence) and not isinstance(obj, (str, bytes, bytearray))


def _safe_val_summary(val) -> str:
    """Safe bounded summary that never triggers sys.set_int_max_str_digits ValueError on giant ints."""
    if isinstance(val, int) and not isinstance(val, bool) and val.bit_length() > 1000:
        sign = "-" if val < 0 else ""
        return f"<int sign={sign or '+'} bit_length={val.bit_length()}>"
    s = repr(val)
    return s if len(s) <= 80 else s[:77] + "..."


def _parse_strict_real_r1v(val, field_name: str):
    """
    Minimal R1-V hardened boundary converter closing R1U-GPT-HW-01 (OverflowError):
      - Rejects bool & non-(int, float) -> NON_NUMERIC_COORDINATE_OR_SCALAR
      - Catches OverflowError on arbitrary-precision Python ints exceeding IEEE-754 float64
        -> NUMERIC_OVERFLOW_INT_TOO_LARGE_FOR_FLOAT
      - Rejects NaN / +/-Inf -> NON_FINITE_NUMERIC_VALUE
    """
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None, {
            "error_code": "NON_NUMERIC_COORDINATE_OR_SCALAR",
            "offending_field": field_name,
            "received_type": type(val).__name__,
            "received_repr": _safe_val_summary(val),
            "error": f"{field_name} must be a real int/float (bool rejected), got {type(val).__name__}: {_safe_val_summary(val)}",
        }
    try:
        fv = float(val)
    except OverflowError as exc:
        return None, {
            "error_code": "NUMERIC_OVERFLOW_INT_TOO_LARGE_FOR_FLOAT",
            "offending_field": field_name,
            "received_type": type(val).__name__,
            "received_repr": _safe_val_summary(val),
            "error": f"{field_name} integer exceeds IEEE-754 float64 finite range ({exc})",
        }
    if not math.isfinite(fv):
        return None, {
            "error_code": "NON_FINITE_NUMERIC_VALUE",
            "offending_field": field_name,
            "received_type": type(val).__name__,
            "received_repr": _safe_val_summary(val),
            "error": f"{field_name} must be finite (NaN/Inf rejected), got {_safe_val_summary(val)}",
        }
    return fv, None


def validate_inputs_r1v(zone_box, obstacles, items, clearance, time_limit_s):
    """
    Minimal hardened wrapper over R1-U validator:
      - Closes R1U-GPT-HW-01 (extreme integer OverflowError + non-finite span overflow)
      - Retains R1T-GPT-HW-01 (non-numeric/bool rejection) & R1T-GPT-HW-02 (duplicate/invalid refdes)
      - NEVER raises uncaught OverflowError/ValueError/TypeError on malformed input.
    """
    if not _is_strict_sequence(zone_box) or len(zone_box) != 4:
        return False, {
            "error_code": "INVALID_ZONE_BOX_STRUCTURE",
            "offending_field": "zone_box",
            "error": "zone_box must be a 4-element sequence (zx0, zy0, zx1, zy1)",
        }
    z_coords = []
    for k, label in enumerate(("zx0", "zy0", "zx1", "zy1")):
        v, err = _parse_strict_real_r1v(zone_box[k], f"zone_box[{k}]({label})")
        if err:
            return False, err
        z_coords.append(v)
    zx0, zy0, zx1, zy1 = z_coords
    if zx1 < zx0 or zy1 < zy0:
        return False, {
            "error_code": "INVERTED_ZONE_BOX",
            "offending_field": "zone_box",
            "error": f"inverted zone_box ({zx0}, {zy0}, {zx1}, {zy1})",
        }
    if not (math.isfinite(zx1 - zx0) and math.isfinite(zy1 - zy0)):
        return False, {
            "error_code": "NUMERIC_SPAN_OVERFLOW_NON_FINITE",
            "offending_field": "zone_box",
            "error": "zone_box width or height overflows IEEE-754 float64 finite span",
        }

    c, err = _parse_strict_real_r1v(clearance, "clearance")
    if err:
        return False, err
    if c < 0.0:
        return False, {
            "error_code": "NEGATIVE_CLEARANCE",
            "offending_field": "clearance",
            "error": f"negative clearance ({c}) is invalid",
        }

    tl, err = _parse_strict_real_r1v(time_limit_s, "time_limit_s")
    if err:
        return False, err
    if tl <= 0.0:
        return False, {
            "error_code": "NON_POSITIVE_TIME_LIMIT",
            "offending_field": "time_limit_s",
            "error": f"non-positive time_limit_s ({tl}) is invalid",
        }

    if not _is_strict_sequence(obstacles):
        return False, {
            "error_code": "INVALID_OBSTACLES_CONTAINER",
            "offending_field": "obstacles",
            "error": f"obstacles must be a sequence of 4-tuples, got {type(obstacles).__name__}",
        }
    clean_obs = []
    for idx, ob in enumerate(obstacles):
        if not _is_strict_sequence(ob) or len(ob) != 4:
            return False, {
                "error_code": "INVALID_OBSTACLE_STRUCTURE",
                "offending_field": f"obstacles[{idx}]",
                "error": f"obstacles[{idx}] must be a 4-element coordinate sequence",
            }
        oc = []
        for k, label in enumerate(("ox0", "oy0", "ox1", "oy1")):
            v, err = _parse_strict_real_r1v(ob[k], f"obstacles[{idx}][{k}]({label})")
            if err:
                if err["error_code"] == "NON_NUMERIC_COORDINATE_OR_SCALAR":
                    err["error_code"] = "INVALID_OBSTACLE_COORDINATE_TYPE"
                return False, err
            oc.append(v)
        ox0, oy0, ox1, oy1 = oc
        if ox1 < ox0 or oy1 < oy0:
            return False, {
                "error_code": "INVERTED_OBSTACLE",
                "offending_field": f"obstacles[{idx}]",
                "error": f"inverted obstacles[{idx}] ({ox0}, {oy0}, {ox1}, {oy1})",
            }
        if not (math.isfinite(ox1 - ox0) and math.isfinite(oy1 - oy0)):
            return False, {
                "error_code": "NUMERIC_SPAN_OVERFLOW_NON_FINITE",
                "offending_field": f"obstacles[{idx}]",
                "error": f"obstacles[{idx}] span overflows IEEE-754 float64 finite range",
            }
        clean_obs.append((ox0, oy0, ox1, oy1))

    if not _is_strict_sequence(items):
        return False, {
            "error_code": "INVALID_ITEMS_CONTAINER",
            "offending_field": "items",
            "error": f"items must be a sequence of (refdes, w, h) tuples, got {type(items).__name__}",
        }
    clean_items = []
    seen_refs = {}
    for idx, it in enumerate(items):
        if not _is_strict_sequence(it) or len(it) != 3:
            return False, {
                "error_code": "INVALID_ITEM_STRUCTURE",
                "offending_field": f"items[{idx}]",
                "error": f"items[{idx}] must be a 3-element tuple (refdes, w, h)",
            }
        raw_name, raw_w, raw_h = it[0], it[1], it[2]
        if not isinstance(raw_name, str) or not raw_name.strip():
            return False, {
                "error_code": "INVALID_ENTITY_REFDES",
                "offending_field": f"items[{idx}][0](refdes)",
                "received_type": type(raw_name).__name__,
                "received_repr": _safe_val_summary(raw_name),
                "error": f"items[{idx}] refdes must be a non-empty string, got {_safe_val_summary(raw_name)}",
            }
        norm_name = raw_name.strip()
        if norm_name in seen_refs:
            return False, {
                "error_code": "DUPLICATE_ENTITY_REFDES",
                "offending_field": f"items[{idx}][0](refdes)",
                "duplicate_refdes": norm_name,
                "first_index": seen_refs[norm_name],
                "duplicate_index": idx,
                "error": f"duplicate entity refdes {norm_name!r} at items[{seen_refs[norm_name]}] and items[{idx}]",
            }
        seen_refs[norm_name] = idx

        w, err = _parse_strict_real_r1v(raw_w, f"items[{idx}][1](w)")
        if err:
            if err["error_code"] == "NON_NUMERIC_COORDINATE_OR_SCALAR":
                err["error_code"] = "INVALID_ITEM_DIMENSION_TYPE"
            return False, err
        h, err = _parse_strict_real_r1v(raw_h, f"items[{idx}][2](h)")
        if err:
            if err["error_code"] == "NON_NUMERIC_COORDINATE_OR_SCALAR":
                err["error_code"] = "INVALID_ITEM_DIMENSION_TYPE"
            return False, err
        if w <= 0.0 or h <= 0.0:
            return False, {
                "error_code": "NON_POSITIVE_ITEM_DIMENSION",
                "offending_field": f"items[{idx}]",
                "error": f"non-positive item dimensions for {norm_name!r}: ({w}, {h})",
            }
        if not (math.isfinite(w + c) and math.isfinite(h + c)):
            return False, {
                "error_code": "NUMERIC_SPAN_OVERFLOW_NON_FINITE",
                "offending_field": f"items[{idx}]",
                "error": f"item {norm_name!r} padded dimension (dim + clearance) overflows IEEE-754 float64",
            }
        clean_items.append((norm_name, w, h))

    return True, ((zx0, zy0, zx1, zy1), clean_obs, clean_items, c, tl)


def solve_exact_continuous_packing_r1v(
    zone_box,
    obstacles,
    items,
    clearance=0.0,
    time_limit_s=20.0,
    allow_rotation=True,
    maximize_subset=False,
    require_exact_cert_for_infeasible=True,
    _force_skip_exact_cert_for_test=False,
):
    """Minimal hardened entry point delegating validated finite inputs to exact R1-T MILP solver."""
    t0 = time.perf_counter()
    ok, res_or_err = validate_inputs_r1v(zone_box, obstacles, items, clearance, time_limit_s)
    if not ok:
        out = {
            "verdict": "INVALID_INPUT",
            "is_infeasibility_proof": False,
            "elapsed_ms": round((time.perf_counter() - t0) * 1e3, 3),
        }
        out.update(res_or_err)
        return out

    clean_zone, clean_obs, clean_items, c_val, tl_val = res_or_err
    _ensure_solver_modules()
    return r1t_t0.solve_exact_continuous_packing_r1t(
        clean_zone,
        clean_obs,
        clean_items,
        clearance=c_val,
        time_limit_s=tl_val,
        allow_rotation=allow_rotation,
        maximize_subset=maximize_subset,
        require_exact_cert_for_infeasible=require_exact_cert_for_infeasible,
        _force_skip_exact_cert_for_test=_force_skip_exact_cert_for_test,
    )


def main():
    _ensure_solver_modules()
    print("[V2] Starting R1U-GPT-HW-01 Extreme-Integer OverflowError Reproduction, Minimal Fix & Affected Regression...")
    r1u_script_path = R1U_SCRIPTS / "run_u2_geometry_and_joint_matrix.py"
    r1u_script_sha = sha256_file(r1u_script_path)

    # -------------------------------------------------------------------------
    # 1. Verbatim Reproduction of R1U-GPT-HW-01 on Pinned R1-U Script (571ed3dc)
    # -------------------------------------------------------------------------
    overflow_cases = [
        ("int_1e400_zone_x1", (0, 0, 10**400, 10), [], [("X", 0.5, 0.5)], 0.0, 20.0),
        ("neg_int_1e400_zone_x0", (-10**400, 0, 10, 10), [], [("X", 0.5, 0.5)], 0.0, 20.0),
        ("int_1e400_obstacle_x1", (0, 0, 1, 1), [(0, 0, 10**400, 1)], [("X", 0.5, 0.5)], 0.0, 20.0),
        ("neg_int_1e400_obstacle_x0", (0, 0, 1, 1), [(-10**400, 0, 0.05, 1)], [("X", 0.5, 0.5)], 0.0, 20.0),
        ("int_1e400_item_w", (0, 0, 1, 1), [], [("X", 10**400, 0.5)], 0.0, 20.0),
        ("int_1e5000_giant_item_h", (0, 0, 1, 1), [], [("X", 0.5, 10**5000)], 0.0, 20.0),
        ("int_1e400_clearance", (0, 0, 1, 1), [], [("X", 0.5, 0.5)], 10**400, 20.0),
        ("int_1e400_time_limit_s", (0, 0, 1, 1), [], [("X", 0.5, 0.5)], 0.0, 10**400),
        ("float_span_overflow_zone", (-1e308, 0.0, 1e308, 1.0), [], [("X", 0.5, 0.5)], 0.0, 20.0),
        ("float_span_overflow_obstacle", (0.0, 0.0, 1.0, 1.0), [(-1e308, 0.0, 1e308, 1.0)], [("X", 0.5, 0.5)], 0.0, 20.0),
        ("float_nan_obstacle", (0.0, 0.0, 1.0, 1.0), [(float("nan"), 0.0, 0.5, 0.5)], [("X", 0.5, 0.5)], 0.0, 20.0),
        ("float_inf_clearance", (0.0, 0.0, 1.0, 1.0), [], [("X", 0.5, 0.5)], float("inf"), 20.0),
    ]

    before_r1u = {}
    after_r1v = {}
    for nm, z, o, it, clr, tl in overflow_cases:
        try:
            old_r = r1u_u2.solve_exact_continuous_packing_r1u(z, o, it, clearance=clr, time_limit_s=tl)
            before_r1u[nm] = {"raised_exception": False, "verdict": old_r.get("verdict"), "error_code": old_r.get("error_code")}
        except Exception as exc:
            before_r1u[nm] = {"raised_exception": True, "exception_type": type(exc).__name__, "exception_msg": str(exc)}
        new_r = solve_exact_continuous_packing_r1v(z, o, it, clearance=clr, time_limit_s=tl)
        after_r1v[nm] = new_r
        assert new_r["verdict"] == "INVALID_INPUT", f"{nm} must return INVALID_INPUT, got {new_r}"
        assert new_r["is_infeasibility_proof"] is False, f"{nm} must NEVER be marked infeasibility proof!"
        assert new_r.get("error_code"), f"{nm} missing error_code!"

    # Confirm all 8 extreme-int cases ACTUALLY raised OverflowError on pinned R1-U!
    int_keys = [k for k, *_ in overflow_cases if "int_1e" in k]
    assert all(before_r1u[k]["raised_exception"] and before_r1u[k]["exception_type"] == "OverflowError" for k in int_keys)
    print(f"  [R1U-GPT-HW-01] Reproduced OverflowError on {len(int_keys)}/{len(int_keys)} extreme-int fields in pinned R1-U; 12/12 structured INVALID_INPUT in R1-V!")

    # -------------------------------------------------------------------------
    # 2. Retained R1T-GPT-HW-01 (Non-Numeric/Bool) & R1T-GPT-HW-02 (Duplicate Refdes)
    # -------------------------------------------------------------------------
    retained_invalid = {
        "hw01_str_obstacle_x0": solve_exact_continuous_packing_r1v((0, 0, 1, 1), [("bad", 0, 1, 1)], [("X", 0.5, 0.5)]),
        "hw01_none_obstacle_y1": solve_exact_continuous_packing_r1v((0, 0, 1, 1), [(0, 0, 0.2, None)], [("X", 0.5, 0.5)]),
        "hw01_str_item_w": solve_exact_continuous_packing_r1v((0, 0, 1, 1), [], [("X", "bad_w", 0.5)]),
        "hw01_bool_obstacle": solve_exact_continuous_packing_r1v((0, 0, 1, 1), [(True, 0, 1, 1)], [("X", 0.5, 0.5)]),
        "hw01_bool_clearance": solve_exact_continuous_packing_r1v((0, 0, 1, 1), [], [("X", 0.5, 0.5)], clearance=True),
        "hw02_dup_refdes": solve_exact_continuous_packing_r1v((0, 0, 5, 5), [], [("U1", 1.0, 1.0), ("U1", 1.0, 1.0)], clearance=0.05),
        "hw02_dup_refdes_ws": solve_exact_continuous_packing_r1v((0, 0, 5, 5), [], [("U1", 1.0, 1.0), (" U1 ", 1.0, 1.0)], clearance=0.05),
        "hw02_blank_refdes": solve_exact_continuous_packing_r1v((0, 0, 5, 5), [], [("   ", 1.0, 1.0)], clearance=0.05),
        "hw02_nonstr_refdes": solve_exact_continuous_packing_r1v((0, 0, 5, 5), [], [(123, 1.0, 1.0)], clearance=0.05),
    }
    assert all(v["verdict"] == "INVALID_INPUT" and v["is_infeasibility_proof"] is False for v in retained_invalid.values())
    assert retained_invalid["hw02_dup_refdes"]["error_code"] == "DUPLICATE_ENTITY_REFDES"
    print(f"  [RETAINED INVALID] {len(retained_invalid)}/{len(retained_invalid)} PASS (all structured INVALID_INPUT, is_infeasibility_proof=False)")

    # -------------------------------------------------------------------------
    # 3. Retained Big-M, Empty-Items, Adjacent Large-Finite Legal Probes, & C2 Z3 Local Probe
    # -------------------------------------------------------------------------
    z_unit = (0.0, 0.0, 1.0, 1.0)
    it_095 = [("X", 0.95, 1.0)]
    obs_clip = [(0.0, 0.0, 0.05, 1.0)]
    obs_bigm_m100 = [(-100.0, 0.0, 0.05, 1.0)]
    obs_bigm_1e9 = [(-10**9, 0.0, 0.05, 1.0)]  # Adjacent valid large-integer overhang! Must NOT be falsely rejected!
    obs_disjoint_1e12 = [(10**12, 10**12, 10**12 + 5, 10**12 + 5)]  # Adjacent valid huge-but-finite disjoint obstacle!

    # Load C2 B.Cu Z3 exact geometry probe from pinned R1-U u2_freecad_input.json (Blob a26007a4)
    fc_in = json.loads((ROOT.parent / "ic01_r1u_closure" / "geometry_proof" / "u2_freecad_input.json").read_text(encoding="utf-8"))
    z3_case = fc_in["cases"]["U1C2_BCU_Z3_TLV9024RUCR_0p40mm_plus_Pogo_Passives_c0p05"]
    z3_box = (33.00, 0.30, 41.70, 7.50)
    z3_obs = [(ob["box3d"][0], ob["box3d"][1], ob["box3d"][3], ob["box3d"][4]) for ob in z3_case["obstacles_3d"]]
    z3_items = [("U_CMP_R_RUC", 2.50, 2.50), ("C_LOC_R_0201", 0.90, 0.60), ("R_LOC_R_0201", 0.90, 0.60)]

    legal_probes = {
        "RETAINED_R1S_HW01_bigM_overhang_m100": solve_exact_continuous_packing_r1v(z_unit, obs_bigm_m100, it_095, clearance=0.0),
        "RETAINED_R1S_HW02_empty_items_valid_zone": solve_exact_continuous_packing_r1v(z_unit, [], [], clearance=0.0),
        "ADJACENT_LEGAL_large_int_overhang_neg1e9": solve_exact_continuous_packing_r1v(z_unit, obs_bigm_1e9, it_095, clearance=0.0),
        "ADJACENT_LEGAL_huge_disjoint_int_1e12": solve_exact_continuous_packing_r1v(z_unit, obs_disjoint_1e12, it_095, clearance=0.0),
        "ADJACENT_LEGAL_exact_zero_clearance_fit": solve_exact_continuous_packing_r1v(z_unit, obs_clip, it_095, clearance=0.0),
        "ADJACENT_LEGAL_infeasible_0p05_clearance": solve_exact_continuous_packing_r1v(z_unit, obs_clip, it_095, clearance=0.05),
        "ADJACENT_LEGAL_rotation_0_infeasible": solve_exact_continuous_packing_r1v((0, 0, 2.15, 2.65), [], [("L_1V8", 2.60, 2.10)], 0.0, allow_rotation=False),
        "ADJACENT_LEGAL_rotation_90_feasible": solve_exact_continuous_packing_r1v((0, 0, 2.15, 2.65), [], [("L_1V8", 2.60, 2.10)], 0.0, allow_rotation=True),
        "ADJACENT_LEGAL_skip_cert_returns_UNKNOWN": solve_exact_continuous_packing_r1v(z_unit, obs_clip, it_095, clearance=0.05, _force_skip_exact_cert_for_test=True),
        "ADJACENT_LEGAL_C2_BCu_Z3_local_probe_0p05mm": solve_exact_continuous_packing_r1v(z3_box, z3_obs, z3_items, clearance=0.05),
    }

    assert legal_probes["RETAINED_R1S_HW01_bigM_overhang_m100"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert legal_probes["RETAINED_R1S_HW02_empty_items_valid_zone"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert legal_probes["ADJACENT_LEGAL_large_int_overhang_neg1e9"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert legal_probes["ADJACENT_LEGAL_huge_disjoint_int_1e12"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert legal_probes["ADJACENT_LEGAL_exact_zero_clearance_fit"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert legal_probes["ADJACENT_LEGAL_infeasible_0p05_clearance"]["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL"
    assert legal_probes["ADJACENT_LEGAL_infeasible_0p05_clearance"].get("exact_certificate_verified", True) is True
    assert legal_probes["ADJACENT_LEGAL_rotation_0_infeasible"]["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL"
    assert legal_probes["ADJACENT_LEGAL_rotation_90_feasible"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert legal_probes["ADJACENT_LEGAL_skip_cert_returns_UNKNOWN"]["verdict"] == "UNKNOWN"
    assert legal_probes["ADJACENT_LEGAL_skip_cert_returns_UNKNOWN"].get("is_infeasibility_proof", False) is False
    assert legal_probes["ADJACENT_LEGAL_C2_BCu_Z3_local_probe_0p05mm"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    print(f"  [LEGAL PROBES] {len(legal_probes)}/{len(legal_probes)} PASS (including 1e9/1e12 legal ints & C2 Z3 local probe 3/3!)")

    report = {
        "document_id": "ZYD-HALO-IC01-R1-V-00-V2-GEOMETRY-INPUT-REGRESSION",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "contract_anchor": {
            "commit": "92b378818bc4a723480d3fed331c60d6405ebfd7",
            "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-V/TASK_PLAN_AND_PROMPTS.md",
            "blob": "7a5335134c75b76046ae9ef2d48a48ec3ccaf4b1",
        },
        "governance": {
            "status": "NOT FROZEN / NOT FOR FAB — MINIMAL BOUNDARY FIX & AFFECTED REGRESSION ONLY",
            "solver_rewritten": False,
            "full_04_me_board_layout_performed": False,
            "formal_pcb_1db37ef3_unmodified": True,
            "invalid_input_never_classified_as_infeasible": True,
            "pinned_r1u_script_audited": {
                "path": "ic01_r1u_closure/scripts/run_u2_geometry_and_joint_matrix.py",
                "commit": "c556216f2f7717f63d7bc86a091b681c5fa02a6a",
                "git_blob": "571ed3dc166d63a763174ace783a540163e236ee",
                "sha256": r1u_script_sha,
            },
        },
        "defect_closure_r1u_gpt_hw_01": {
            "defect_id": "R1U-GPT-HW-01",
            "severity": "P1",
            "root_cause": "run_u2_geometry_and_joint_matrix.py line 80 called fv = float(val) without catching OverflowError on arbitrary-precision Python ints exceeding IEEE-754 float64 (~1.8e308), and did not guard finite-endpoint span subtraction overflow (e.g. 1e308 - (-1e308) -> inf) or giant-int repr() string-digit limit.",
            "minimal_fix_applied": "Wrapped float(val) in try/except OverflowError returning structured INVALID_INPUT (error_code=NUMERIC_OVERFLOW_INT_TOO_LARGE_FOR_FLOAT, is_infeasibility_proof=False), added bit_length()-safe summary helper for giant ints (>1000 bits), and added math.isfinite() checks on box/obstacle/padded-item spans (error_code=NUMERIC_SPAN_OVERFLOW_NON_FINITE).",
            "pinned_r1u_before_reproduction": before_r1u,
            "r1v_after_minimal_fix": after_r1v,
            "overflow_reproduced_count": len(int_keys),
            "all_12_overflow_and_nonfinite_rejected_structured": True,
            "verdict": "CLOSED_VERIFIED_IN_ISOLATED_R1V_VALIDATOR",
        },
        "retained_invalid_input_regressions": retained_invalid,
        "retained_and_adjacent_legal_probes": legal_probes,
        "overall_v2_verdict": "PASS_ALL_31_GEOMETRY_BOUNDARY_AND_REGRESSION_TESTS",
    }

    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[V2] SUCCESS: {OUT_JSON} written (12 overflow/non-finite + 9 retained invalid + 10 legal probes = 31/31 PASS).")


if __name__ == "__main__":
    main()
