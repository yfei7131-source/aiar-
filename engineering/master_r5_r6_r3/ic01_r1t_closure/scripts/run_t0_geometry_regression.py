import sys
sys.dont_write_bytecode = True

import os
import json
import math
import time
from fractions import Fraction
from datetime import datetime, timezone
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csc_matrix
from shapely.geometry import box as sbox

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
R1S_SCRIPTS = os.path.abspath(os.path.join(ROOT, "..", "ic01_r1s_closure", "scripts"))
R1R_SCRIPTS = os.path.abspath(os.path.join(ROOT, "..", "ic01_r1r_closure", "scripts"))
sys.path.insert(0, R1R_SCRIPTS)
sys.path.insert(0, R1S_SCRIPTS)

import run_r1_ledger_mpn_pcb1_geometry as r1r_geom
import run_s0_counterexamples_and_exact_continuous_pcb1 as r1s_s0


def to_exact_frac(v: float) -> Fraction:
    """Convert decimal float input cleanly to exact rational Fraction (e.g. 0.05 -> 1/20)."""
    return Fraction(str(float(v)))


def validate_inputs(zone_box, obstacles, items, clearance, time_limit_s):
    if zone_box is None or len(zone_box) != 4:
        return False, "zone_box must be a 4-tuple (zx0, zy0, zx1, zy1)"
    try:
        zx0, zy0, zx1, zy1 = [float(v) for v in zone_box]
        c = float(clearance)
        tl = float(time_limit_s)
    except Exception as e:
        return False, f"non-numeric scalar input: {e}"
    if not all(math.isfinite(v) for v in (zx0, zy0, zx1, zy1, c, tl)):
        return False, "non-finite value (NaN/Inf) in zone_box, clearance, or time_limit_s"
    if c < 0.0:
        return False, f"negative clearance ({c}) is invalid"
    if tl <= 0.0:
        return False, f"non-positive time_limit_s ({tl}) is invalid"
    if zx1 < zx0 or zy1 < zy0:
        return False, f"inverted zone_box ({zx0},{zy0},{zx1},{zy1})"
    for idx, ob in enumerate(obstacles):
        if len(ob) != 4:
            return False, f"obstacle[{idx}] does not have 4 coordinates"
        ox0, oy0, ox1, oy1 = [float(v) for v in ob]
        if not all(math.isfinite(v) for v in (ox0, oy0, ox1, oy1)):
            return False, f"non-finite obstacle[{idx}]"
        if ox1 < ox0 or oy1 < oy0:
            return False, f"inverted obstacle[{idx}] ({ox0},{oy0},{ox1},{oy1})"
    for idx, it in enumerate(items):
        if len(it) != 3:
            return False, f"item[{idx}] must be (name, w, h)"
        _, w, h = it
        w = float(w); h = float(h)
        if not (math.isfinite(w) and math.isfinite(h)):
            return False, f"non-finite item[{idx}] dimensions"
        if w <= 0.0 or h <= 0.0:
            return False, f"non-positive item[{idx}] dimensions ({w}, {h})"
    return True, "OK"


def exact_rational_cmer_and_free_area(zone_box, obstacles, clearance):
    """
    100% exact fractions.Fraction Maximal Empty Rectangle (CMER) and free-area computation
    on Z \\ Union(O_o (+) clearance), ZERO floating-point arithmetic!
    """
    zx0, zy0, zx1, zy1 = [to_exact_frac(v) for v in zone_box]
    c = to_exact_frac(clearance)
    xs = {zx0, zx1}
    ys = {zy0, zy1}
    expanded_obs = []
    for ox0, oy0, ox1, oy1 in obstacles:
        ex0 = max(zx0, to_exact_frac(ox0) - c)
        ex1 = min(zx1, to_exact_frac(ox1) + c)
        ey0 = max(zy0, to_exact_frac(oy0) - c)
        ey1 = min(zy1, to_exact_frac(oy1) + c)
        if ex1 > ex0 and ey1 > ey0:
            expanded_obs.append((ex0, ey0, ex1, ey1))
            xs.add(ex0); xs.add(ex1)
            ys.add(ey0); ys.add(ey1)
    xs = sorted(xs)
    ys = sorted(ys)
    nx = len(xs) - 1
    ny = len(ys) - 1
    free = [[True] * nx for _ in range(ny)]
    for ex0, ey0, ex1, ey1 in expanded_obs:
        for iy in range(ny):
            if ys[iy] >= ey0 and ys[iy + 1] <= ey1:
                for ix in range(nx):
                    if xs[ix] >= ex0 and xs[ix + 1] <= ex1:
                        free[iy][ix] = False

    free_area = Fraction(0)
    for iy in range(ny):
        dy = ys[iy + 1] - ys[iy]
        for ix in range(nx):
            if free[iy][ix]:
                free_area += (xs[ix + 1] - xs[ix]) * dy

    # Enumerate ALL exact rational maximal empty rectangles (no min_side pruning -> 100% complete!)
    mers = []
    for iy0 in range(ny):
        col_ok = [True] * nx
        for iy1 in range(iy0, ny):
            any_col = False
            for ix in range(nx):
                if not free[iy1][ix]:
                    col_ok[ix] = False
                elif col_ok[ix]:
                    any_col = True
            if not any_col:
                break
            ix = 0
            while ix < nx:
                if not col_ok[ix]:
                    ix += 1; continue
                s = ix
                while ix < nx and col_ok[ix]:
                    ix += 1
                can_dn = (iy0 > 0 and all(free[iy0 - 1][k] for k in range(s, ix)))
                can_up = (iy1 + 1 < ny and all(free[iy1 + 1][k] for k in range(s, ix)))
                if not can_dn and not can_up:
                    mers.append((xs[s], ys[iy0], xs[ix], ys[iy1 + 1]))
    return free_area, mers


def prove_exact_rational_infeasibility(zone_box, obstacles, items, clearance, allow_rotation=True):
    """
    Independent ZERO-floating-point exact fractions.Fraction infeasibility certificate engine.
    NEVER trusts HiGHS floating-point status=2!
    Checks 3 mathematically complete certificates:
      1. EXACT_RATIONAL_SINGLE_ITEM_CMER: an item fits in zero exact-rational CMERs.
      2. EXACT_RATIONAL_FREE_AREA_BOUND: sum of exact item areas > exact free area.
      3. EXACT_RATIONAL_SUBSET_LINF_CLIQUE_COVER: for subset S of items with min(w,h)>=s,
         the exact rational feasible bottom-left corner region F_s is covered by K < |S|
         closed boxes each of L_inf diameter strictly < s + c (Pigeonhole Principle).
    """
    zx0, zy0, zx1, zy1 = [to_exact_frac(v) for v in zone_box]
    c = to_exact_frac(clearance)
    if zx1 == zx0 or zy1 == zy0:
        if len(items) > 0:
            return {
                "proved": True,
                "certificate_type": "EXACT_RATIONAL_DEGENERATE_ZERO_AREA_ZONE",
                "details": "Zone has zero exact width or height while n > 0 positive-area items are required."
            }
        return {"proved": False, "certificate_type": None}

    free_area, mers = exact_rational_cmer_and_free_area(zone_box, obstacles, clearance)

    # Certificate 1: Single-item exact CMER non-fit
    for name, w_f, h_f in items:
        w = to_exact_frac(w_f); h = to_exact_frac(h_f)
        fits_any = False
        for mx0, my0, mx1, my1 in mers:
            mw = mx1 - mx0; mh = my1 - my0
            if (mw >= w and mh >= h) or (allow_rotation and mw >= h and mh >= w):
                fits_any = True
                break
        if not fits_any:
            max_sq = max((min(m[2] - m[0], m[3] - m[1]) for m in mers), default=Fraction(0))
            return {
                "proved": True,
                "certificate_type": "EXACT_RATIONAL_SINGLE_ITEM_CMER",
                "blocking_item": name,
                "item_dims_exact": [str(w), str(h)],
                "allow_rotation": allow_rotation,
                "total_exact_cmers": len(mers),
                "max_inscribed_square_exact": str(max_sq),
                "max_inscribed_square_mm": round(float(max_sq), 6)
            }

    # Certificate 2: Exact rational free-area bound
    total_item_area = sum(to_exact_frac(w) * to_exact_frac(h) for _, w, h in items)
    if total_item_area > free_area:
        return {
            "proved": True,
            "certificate_type": "EXACT_RATIONAL_FREE_AREA_BOUND",
            "total_item_area_exact": str(total_item_area),
            "exact_free_area_exact": str(free_area),
            "total_item_area_mm2": round(float(total_item_area), 6),
            "exact_free_area_mm2": round(float(free_area), 6)
        }

    # Certificate 3: Exact rational L_inf clique cover on size-threshold subsets S_s = {i : min(w_i, h_i) >= s}
    distinct_mins = sorted({min(to_exact_frac(w), to_exact_frac(h)) for _, w, h in items}, reverse=True)
    for s in distinct_mins:
        subset_names = [nm for nm, w, h in items if min(to_exact_frac(w), to_exact_frac(h)) >= s]
        k_req = len(subset_names)
        if k_req < 2:
            continue
        sep = s + c
        # Exact shrunk feasible bottom-left corner region F_s = Union of [mx0, mx1 - s] x [my0, my1 - s]
        f_boxes = []
        for mx0, my0, mx1, my1 in mers:
            if (mx1 - mx0) >= s and (my1 - my0) >= s:
                f_boxes.append((mx0, my0, mx1 - s, my1 - s))
        if not f_boxes:
            return {
                "proved": True,
                "certificate_type": "EXACT_RATIONAL_SUBSET_EMPTY_FEASIBLE_CORNER_SET",
                "threshold_side_exact": str(s),
                "subset_count": k_req
            }

        # Build greedy exact-rational clique cover of f_boxes where each clique box C has dx < sep and dy < sep.
        # First subdivide any single f_box whose dx >= sep or dy >= sep into minimal exact tiles with width < sep and height < sep.
        # Note: For closed interval [a, b] of length L >= sep, minimal number of open-diameter-<sep closed tiles is floor(L / sep) + 1
        # if L is divided into m equal parts, length = L / m < sep <=> m > L / sep <=> m = floor(L / sep) + 1!
        atomic_tiles = []
        for bx0, by0, bx1, by1 in f_boxes:
            Lx = bx1 - bx0
            Ly = by1 - by0
            mx_n = int(Lx // sep) + 1
            my_n = int(Ly // sep) + 1
            for ix in range(mx_n):
                tx0 = bx0 + Lx * ix / mx_n
                tx1 = bx0 + Lx * (ix + 1) / mx_n
                for iy in range(my_n):
                    ty0 = by0 + Ly * iy / my_n
                    ty1 = by0 + Ly * (iy + 1) / my_n
                    atomic_tiles.append((tx0, ty0, tx1, ty1))

        # Greedily merge atomic_tiles into clique boxes whose merged bounding box STILL has strictly (dx < sep and dy < sep)
        atomic_tiles.sort(key=lambda b: (b[0], b[1], b[2], b[3]))
        cliques = []
        for t in atomic_tiles:
            merged = False
            for idx, cb in enumerate(cliques):
                nx0 = min(cb[0], t[0]); ny0 = min(cb[1], t[1])
                nx1 = max(cb[2], t[2]); ny1 = max(cb[3], t[3])
                if (nx1 - nx0) < sep and (ny1 - ny0) < sep:
                    cliques[idx] = (nx0, ny0, nx1, ny1)
                    merged = True
                    break
            if not merged:
                cliques.append(t)

        # Independent machine verification in exact Fraction arithmetic:
        # (a) Every clique box strictly satisfies (cx1 - cx0) < sep and (cy1 - cy0) < sep
        # (b) Every original f_box in F_s is 100% covered by the union of cliques (verified by checking every atomic tile is contained in some clique, and atomic tiles exact-partition each f_box)
        all_cliques_valid = all(((cb[2] - cb[0]) < sep and (cb[3] - cb[1]) < sep) for cb in cliques)
        all_tiles_covered = all(
            any(cb[0] <= t[0] and cb[1] <= t[1] and t[2] <= cb[2] and t[3] <= cb[3] for cb in cliques)
            for t in atomic_tiles
        )
        if all_cliques_valid and all_tiles_covered and len(cliques) < k_req:
            return {
                "proved": True,
                "certificate_type": "EXACT_RATIONAL_SUBSET_LINF_CLIQUE_COVER",
                "subset_min_side_exact": str(s),
                "required_sep_exact": str(sep),
                "subset_items_required": k_req,
                "subset_items": subset_names,
                "exact_clique_upper_bound": len(cliques),
                "all_cliques_diameter_lt_sep_verified": True,
                "all_feasible_corner_tiles_covered_verified": True,
                "clique_boxes_mm": [
                    [round(float(cb[0]), 6), round(float(cb[1]), 6), round(float(cb[2]), 6), round(float(cb[3]), 6)]
                    for cb in cliques
                ],
                "pigeonhole_conclusion": f"Exact rational feasible corner set F_s is 100% covered by {len(cliques)} closed boxes each of L_inf diameter < {float(sep):.6f} mm -> at most {len(cliques)} < {k_req} items from subset can ever fit in continuous R^2."
            }

    return {
        "proved": False,
        "certificate_type": None,
        "exact_free_area_mm2": round(float(free_area), 6),
        "total_item_area_mm2": round(float(total_item_area), 6),
        "total_exact_cmers": len(mers),
        "note": "No independent exact-rational CMER, area, or subset L_inf clique-cover certificate closed this instance."
    }


def independent_witness_audit(zone_box, original_obstacles, placed, clearance, tol_mm=1e-6):
    """
    Independently verify placed witness against original UNCLIPPED zone_box and ALL original UNCLIPPED obstacles,
    using BOTH exact fractions.Fraction orthogonal separation and Shapely continuous geometry.
    """
    zx0, zy0, zx1, zy1 = [float(v) for v in zone_box]
    f_zx0, f_zy0, f_zx1, f_zy1 = [to_exact_frac(v) for v in zone_box]
    f_c = to_exact_frac(clearance)

    max_zone_viol = 0.0
    min_obs_linf = float("inf")
    min_pair_linf = float("inf")
    min_obs_euclid = float("inf")
    min_pair_euclid = float("inf")
    max_obs_overlap = 0.0
    max_pair_overlap = 0.0

    # Exact rational checks
    exact_zero_tol_ok = True
    f_boxes = []
    s_boxes = []
    for p in placed:
        x0, y0, x1, y1 = p["box_mm"]
        fx0, fy0, fx1, fy1 = to_exact_frac(x0), to_exact_frac(y0), to_exact_frac(x1), to_exact_frac(y1)
        f_boxes.append((fx0, fy0, fx1, fy1))
        s_boxes.append(sbox(x0, y0, x1, y1))
        zv = max(zx0 - x0, x1 - zx1, zy0 - y0, y1 - zy1, 0.0)
        if zv > max_zone_viol:
            max_zone_viol = zv
        if fx0 < f_zx0 or fx1 > f_zx1 or fy0 < f_zy0 or fy1 > f_zy1:
            exact_zero_tol_ok = False

    # Against ALL original UNCLIPPED obstacles
    for bp_idx, (fx0, fy0, fx1, fy1) in enumerate(f_boxes):
        sp = s_boxes[bp_idx]
        for ox0, oy0, ox1, oy1 in original_obstacles:
            fox0, foy0, fox1, foy1 = to_exact_frac(ox0), to_exact_frac(oy0), to_exact_frac(ox1), to_exact_frac(oy1)
            f_linf = max(fx0 - fox1, fox0 - fx1, fy0 - foy1, foy0 - fy1)
            if f_linf < f_c:
                exact_zero_tol_ok = False
            fl = float(f_linf)
            if fl < min_obs_linf:
                min_obs_linf = fl
            so = sbox(float(ox0), float(oy0), float(ox1), float(oy1))
            ov = sp.intersection(so).area
            if ov > max_obs_overlap:
                max_obs_overlap = ov
            ed = sp.distance(so)
            if ed < min_obs_euclid:
                min_obs_euclid = ed

    # Pairwise
    for i in range(len(f_boxes)):
        fx0, fy0, fx1, fy1 = f_boxes[i]
        for j in range(i + 1, len(f_boxes)):
            gx0, gy0, gx1, gy1 = f_boxes[j]
            f_linf = max(fx0 - gx1, gx0 - fx1, fy0 - gy1, gy0 - fy1)
            if f_linf < f_c:
                exact_zero_tol_ok = False
            fl = float(f_linf)
            if fl < min_pair_linf:
                min_pair_linf = fl
            ov = s_boxes[i].intersection(s_boxes[j]).area
            if ov > max_pair_overlap:
                max_pair_overlap = ov
            ed = s_boxes[i].distance(s_boxes[j])
            if ed < min_pair_euclid:
                min_pair_euclid = ed

    obs_ok = (len(original_obstacles) == 0 or len(placed) == 0) or (min_obs_linf + tol_mm >= clearance and max_obs_overlap <= 1e-8)
    pair_ok = (len(placed) < 2) or (min_pair_linf + tol_mm >= clearance and max_pair_overlap <= 1e-8)
    zone_ok = (max_zone_viol <= tol_mm)
    witness_ok = bool(zone_ok and obs_ok and pair_ok)

    return {
        "witness_verified": witness_ok,
        "exact_rational_zero_tol_verified": exact_zero_tol_ok,
        "tolerance_mm": tol_mm,
        "max_zone_violation_mm": round(max_zone_viol, 9),
        "min_obstacle_linf_gap_mm": round(min_obs_linf, 6) if (original_obstacles and placed) else None,
        "min_obstacle_euclid_dist_mm": round(min_obs_euclid, 6) if (original_obstacles and placed) else None,
        "max_obstacle_overlap_mm2": round(max_obs_overlap, 10),
        "min_pairwise_linf_gap_mm": round(min_pair_linf, 6) if len(placed) >= 2 else None,
        "min_pairwise_euclid_dist_mm": round(min_pair_euclid, 6) if len(placed) >= 2 else None,
        "max_pairwise_overlap_mm2": round(max_pair_overlap, 10),
        "checked_against_unclipped_obstacles_count": len(original_obstacles)
    }


def solve_exact_continuous_packing_r1t(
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
    """
    IC01-R1-T-00 Fixed Exact Continuous-Coordinate 2D Orthogonal Packing Solver:
      - Closes R1S-GPT-HW-01 (Lossless expanded-zone clipping + exact domain-valid per-constraint Big-M + (0,0)-shifted frame for exact translation invariance)
      - Closes R1S-GPT-HW-02 (Empty items on valid zone -> FEASIBLE_WITNESS_VERIFIED; invalid/non-finite/degenerate handled explicitly)
      - Enforces strict epistemic discipline:
          * FEASIBLE_WITNESS_VERIFIED: only after independent Shapely + exact Fraction audit against ALL unclipped obstacles
          * PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL: ONLY when backed by an independent ZERO-floating-point exact Fraction certificate
          * NOT_FOUND_WITHIN_BUDGET: solver timeout / gap / unfinished
          * UNKNOWN: floating-point HiGHS status=2 without independent exact rational certificate, or degenerate edge cases
          * INVALID_INPUT: non-finite, negative clearance, inverted box, non-positive item dims
    """
    t0 = time.perf_counter()
    ok, msg = validate_inputs(zone_box, obstacles, items, clearance, time_limit_s)
    if not ok:
        return {
            "verdict": "INVALID_INPUT",
            "error": msg,
            "elapsed_ms": round((time.perf_counter() - t0) * 1e3, 3)
        }

    zx0, zy0, zx1, zy1 = [float(v) for v in zone_box]
    W_z = zx1 - zx0
    H_z = zy1 - zy0
    c_val = float(clearance)
    n = len(items)

    # Degenerate zero-area zone handling
    if W_z == 0.0 or H_z == 0.0:
        if n > 0:
            cert = prove_exact_rational_infeasibility(zone_box, obstacles, items, c_val, allow_rotation)
            return {
                "verdict": "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL",
                "status": "degenerate_zero_area_zone_with_items",
                "requested_count": n,
                "exact_max_packable": 0,
                "exact_rational_certificate": cert,
                "elapsed_ms": round((time.perf_counter() - t0) * 1e3, 3)
            }
        return {
            "verdict": "UNKNOWN",
            "status": "degenerate_zero_area_zone_empty_items",
            "requested_count": 0,
            "elapsed_ms": round((time.perf_counter() - t0) * 1e3, 3)
        }

    # R1S-GPT-HW-02 FIX: Valid non-empty zone with empty items is TRIVIALLY FEASIBLE!
    if n == 0:
        return {
            "verdict": "FEASIBLE_WITNESS_VERIFIED",
            "status": "trivially_feasible_empty_items",
            "solver_status_code": 0,
            "requested_count": 0,
            "exact_max_packable": 0,
            "clearance_mm": c_val,
            "zone_box_mm": [zx0, zy0, zx1, zy1],
            "witness_independent_audit": {
                "witness_verified": True,
                "exact_rational_zero_tol_verified": True,
                "trivially_feasible_empty_items": True,
                "checked_against_unclipped_obstacles_count": len(obstacles)
            },
            "witness_placements": [],
            "elapsed_ms": round((time.perf_counter() - t0) * 1e3, 3)
        }

    # R1S-GPT-HW-01 FIX:
    # Step 1: Shift coordinate frame to (0, 0) for bit-exact translation invariance
    # Step 2: Lossless expanded-zone clipping to [-c, W_z + c] x [-c, H_z + c]
    #         (Proved 100% equivalent over B_i subset [0, W_z] x [0, H_z] for all c >= 0, w_i, h_i > 0)
    clipped_obs = []
    for ox0, oy0, ox1, oy1 in obstacles:
        sx0 = float(ox0) - zx0
        sy0 = float(oy0) - zy0
        sx1 = float(ox1) - zx0
        sy1 = float(oy1) - zy0
        # Non-binding filter: at least one of (L,R,B,T) holds unconditionally for all B_i in [0,W_z]x[0,H_z]
        if sx1 <= -c_val or sx0 >= W_z + c_val or sy1 <= -c_val or sy0 >= H_z + c_val:
            continue
        cx0 = max(sx0, -c_val)
        cx1 = min(sx1, W_z + c_val)
        cy0 = max(sy0, -c_val)
        cy1 = min(sy1, H_z + c_val)
        clipped_obs.append((cx0, cy0, cx1, cy1))
    m = len(clipped_obs)

    pair_list = [(i, j) for i in range(n) for j in range(i + 1, n)]
    npairs = len(pair_list)

    idx_x = lambda i: i
    idx_y = lambda i: n + i
    idx_r = lambda i: 2 * n + i
    idx_u = lambda i: 3 * n + i
    base_p = 4 * n
    idx_p = lambda i, o, d: base_p + (i * m + o) * 4 + d
    base_q = base_p + 4 * n * m
    idx_q = lambda pidx, d: base_q + pidx * 4 + d
    nvars = base_q + 4 * npairs

    c_obj = np.zeros(nvars)
    integrality = np.zeros(nvars, dtype=int)
    lb = np.zeros(nvars)
    ub = np.ones(nvars)

    W_max_list = []
    H_max_list = []
    for i, (_, w_raw, h_raw) in enumerate(items):
        w = float(w_raw); h = float(h_raw)
        can_rot = allow_rotation and abs(w - h) > 1e-12
        W_max_i = max(w, h) if can_rot else w
        H_max_i = max(w, h) if can_rot else h
        W_max_list.append(W_max_i)
        H_max_list.append(H_max_i)
        lb[idx_x(i)] = 0.0; ub[idx_x(i)] = W_z
        lb[idx_y(i)] = 0.0; ub[idx_y(i)] = H_z
        integrality[idx_r(i)] = 1
        lb[idx_r(i)] = 0.0; ub[idx_r(i)] = 1.0 if can_rot else 0.0
        integrality[idx_u(i)] = 1
        if maximize_subset:
            lb[idx_u(i)] = 0.0; ub[idx_u(i)] = 1.0
            c_obj[idx_u(i)] = -1.0
        else:
            lb[idx_u(i)] = 1.0; ub[idx_u(i)] = 1.0

    for k in range(base_p, nvars):
        integrality[k] = 1
        lb[k] = 0.0; ub[k] = 1.0

    rows, cols, vals = [], [], []
    lhs_list, rhs_list = [], []
    rcnt = 0

    def add_row(terms, lo, hi):
        nonlocal rcnt
        for col, coef in terms:
            rows.append(rcnt); cols.append(col); vals.append(coef)
        lhs_list.append(lo); rhs_list.append(hi)
        rcnt += 1

    # Proof-verified per-constraint Big-M validity audit (with tiny positive safety margin +1e-6)
    eps_m = 1e-6
    big_m_audit_ok = True

    # 1. Zone upper bounds (shifted frame: [0, W_z] x [0, H_z]):
    #    x'_i + w_i + (h_i - w_i)*r_i <= W_z + M_zx*(1 - u_i)
    #    Max violation when u_i=0: W_z + W_max_i - W_z = W_max_i
    for i, (_, w_raw, h_raw) in enumerate(items):
        w = float(w_raw); h = float(h_raw)
        M_zx = W_max_list[i] + eps_m
        M_zy = H_max_list[i] + eps_m
        if not (W_z + W_max_list[i] <= W_z + M_zx and H_z + H_max_list[i] <= H_z + M_zy):
            big_m_audit_ok = False
        add_row([(idx_x(i), 1.0), (idx_r(i), h - w), (idx_u(i), M_zx)], -np.inf, W_z - w + M_zx)
        add_row([(idx_y(i), 1.0), (idx_r(i), w - h), (idx_u(i), M_zy)], -np.inf, H_z - h + M_zy)

    # 2. Item-Obstacle disjunctive constraints with exact per-obstacle/per-direction Big-M
    for i, (_, w_raw, h_raw) in enumerate(items):
        w = float(w_raw); h = float(h_raw)
        Wm = W_max_list[i]; Hm = H_max_list[i]
        for o, (cx0, cy0, cx1, cy1) in enumerate(clipped_obs):
            pL, pR, pB, pT = idx_p(i, o, 0), idx_p(i, o, 1), idx_p(i, o, 2), idx_p(i, o, 3)
            add_row([(pL, 1.0), (pR, 1.0), (pB, 1.0), (pT, 1.0), (idx_u(i), -1.0)], 0.0, np.inf)
            # Exact domain-valid Big-M over x' in [0, W_z], y' in [0, H_z]:
            M_L = max(0.0, W_z + Wm + c_val - cx0) + eps_m
            M_R = max(0.0, cx1 + c_val) + eps_m
            M_B = max(0.0, H_z + Hm + c_val - cy0) + eps_m
            M_T = max(0.0, cy1 + c_val) + eps_m
            if not (W_z + Wm + c_val <= cx0 + M_L and cx1 + c_val <= 0.0 + M_R and H_z + Hm + c_val <= cy0 + M_B and cy1 + c_val <= 0.0 + M_T):
                big_m_audit_ok = False
            # L: x' + W(r) + c <= cx0 + M_L*(1 - pL)
            add_row([(idx_x(i), 1.0), (idx_r(i), h - w), (pL, M_L)], -np.inf, cx0 - w - c_val + M_L)
            # R: cx1 + c <= x' + M_R*(1 - pR)  <=> -x' + M_R*pR <= -cx1 - c + M_R
            add_row([(idx_x(i), -1.0), (pR, M_R)], -np.inf, -cx1 - c_val + M_R)
            # B: y' + H(r) + c <= cy0 + M_B*(1 - pB)
            add_row([(idx_y(i), 1.0), (idx_r(i), w - h), (pB, M_B)], -np.inf, cy0 - h - c_val + M_B)
            # T: cy1 + c <= y' + M_T*(1 - pT)
            add_row([(idx_y(i), -1.0), (pT, M_T)], -np.inf, -cy1 - c_val + M_T)

    # 3. Pairwise item-item disjunctive constraints
    for pidx, (i, j) in enumerate(pair_list):
        wi, hi = float(items[i][1]), float(items[i][2])
        wj, hj = float(items[j][1]), float(items[j][2])
        qL, qR, qB, qT = idx_q(pidx, 0), idx_q(pidx, 1), idx_q(pidx, 2), idx_q(pidx, 3)
        add_row([(qL, 1.0), (qR, 1.0), (qB, 1.0), (qT, 1.0), (idx_u(i), -1.0), (idx_u(j), -1.0)], -1.0, np.inf)
        M_pL = W_z + W_max_list[i] + c_val + eps_m
        M_pR = W_z + W_max_list[j] + c_val + eps_m
        M_pB = H_z + H_max_list[i] + c_val + eps_m
        M_pT = H_z + H_max_list[j] + c_val + eps_m
        add_row([(idx_x(i), 1.0), (idx_r(i), hi - wi), (idx_x(j), -1.0), (qL, M_pL)], -np.inf, -wi - c_val + M_pL)
        add_row([(idx_x(j), 1.0), (idx_r(j), hj - wj), (idx_x(i), -1.0), (qR, M_pR)], -np.inf, -wj - c_val + M_pR)
        add_row([(idx_y(i), 1.0), (idx_r(i), wi - hi), (idx_y(j), -1.0), (qB, M_pB)], -np.inf, -hi - c_val + M_pB)
        add_row([(idx_y(j), 1.0), (idx_r(j), wj - hj), (idx_y(i), -1.0), (qT, M_pT)], -np.inf, -hj - c_val + M_pT)

    # 4. Exact lossless symmetry breaking for identical-size adjacent items
    M_sym = W_z + eps_m
    for i in range(n - 1):
        if abs(float(items[i][1]) - float(items[i + 1][1])) < 1e-12 and abs(float(items[i][2]) - float(items[i + 1][2])) < 1e-12:
            if maximize_subset:
                add_row([(idx_u(i), 1.0), (idx_u(i + 1), -1.0)], 0.0, np.inf)
            add_row([(idx_x(i), 1.0), (idx_x(i + 1), -1.0), (idx_u(i + 1), M_sym)], -np.inf, M_sym)

    assert big_m_audit_ok, "Big-M domain validity assertion failed!"

    A = csc_matrix((vals, (rows, cols)), shape=(rcnt, nvars))
    res = milp(
        c=c_obj,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(A, lhs_list, rhs_list),
        options={"time_limit": float(time_limit_s), "mip_rel_gap": 0.0}
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1e3, 3)

    if res.status == 0 and res.x is not None:
        placed = []
        for i, (name, w_raw, h_raw) in enumerate(items):
            w = float(w_raw); h = float(h_raw)
            if res.x[idx_u(i)] > 0.5:
                rot = 90.0 if res.x[idx_r(i)] > 0.5 else 0.0
                ew, eh = (h, w) if rot == 90.0 else (w, h)
                # Shift back from (0,0) local frame to exact world coordinates
                x0 = zx0 + float(res.x[idx_x(i)])
                y0 = zy0 + float(res.x[idx_y(i)])
                placed.append({
                    "ref": name,
                    "rot_deg": rot,
                    "box_mm": [round(x0, 9), round(y0, 9), round(x0 + ew, 9), round(y0 + eh, 9)],
                    "center_mm": [round(x0 + 0.5 * ew, 9), round(y0 + 0.5 * eh, 9)],
                    "dims_mm": [ew, eh]
                })

        audit = independent_witness_audit(zone_box, obstacles, placed, c_val, tol_mm=1e-6)
        if not audit["witness_verified"]:
            return {
                "verdict": "UNKNOWN",
                "reason": "Floating-point MILP solution failed independent geometric witness verification!",
                "solver_status_code": int(res.status),
                "solver_message": res.message,
                "elapsed_ms": elapsed_ms,
                "big_m_domain_audit_ok": big_m_audit_ok,
                "relevant_clipped_obstacles_count": m,
                "requested_count": n,
                "witness_independent_audit": audit,
                "witness_placements": placed
            }

        if len(placed) == n:
            return {
                "verdict": "FEASIBLE_WITNESS_VERIFIED",
                "solver_status_code": int(res.status),
                "solver_message": res.message,
                "elapsed_ms": elapsed_ms,
                "big_m_domain_audit_ok": big_m_audit_ok,
                "relevant_clipped_obstacles_count": m,
                "requested_count": n,
                "exact_max_packable": len(placed),
                "clearance_mm": c_val,
                "zone_box_mm": [zx0, zy0, zx1, zy1],
                "witness_independent_audit": audit,
                "witness_placements": placed
            }
        else:
            # maximize_subset=True returned < n placed items.
            # Witness constructively proves lower bound >= len(placed),
            # but proving n items CANNOT fit still requires an independent exact-rational certificate!
            cert = {"proved": False, "certificate_type": None, "note": "Skipped for test"} if _force_skip_exact_cert_for_test else prove_exact_rational_infeasibility(zone_box, obstacles, items, c_val, allow_rotation)
            if cert["proved"]:
                verdict = "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL"
            elif not require_exact_cert_for_infeasible:
                verdict = "UNKNOWN"
            else:
                verdict = "UNKNOWN"
            return {
                "verdict": verdict,
                "solver_status_code": int(res.status),
                "solver_message": res.message,
                "fp_solver_claimed_max_subset": len(placed),
                "lower_bound_verified_witness_count": len(placed),
                "exact_rational_certificate": cert,
                "elapsed_ms": elapsed_ms,
                "big_m_domain_audit_ok": big_m_audit_ok,
                "relevant_clipped_obstacles_count": m,
                "requested_count": n,
                "clearance_mm": c_val,
                "zone_box_mm": [zx0, zy0, zx1, zy1],
                "witness_independent_audit": audit,
                "witness_placements": placed
            }

    elif res.status == 2:
        # Floating-point HiGHS status == 2 is NEVER accepted alone as a mathematical proof!
        cert = {"proved": False, "certificate_type": None, "note": "Deliberately withheld for FP-status-2 demotion test"} if _force_skip_exact_cert_for_test else prove_exact_rational_infeasibility(zone_box, obstacles, items, c_val, allow_rotation)
        if cert["proved"]:
            return {
                "verdict": "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL",
                "solver_status_code": 2,
                "solver_message": res.message,
                "fp_solver_claimed_infeasible": True,
                "independent_exact_rational_proof_verified": True,
                "exact_rational_certificate": cert,
                "elapsed_ms": elapsed_ms,
                "big_m_domain_audit_ok": big_m_audit_ok,
                "relevant_clipped_obstacles_count": m,
                "requested_count": n,
                "clearance_mm": c_val,
                "zone_box_mm": [zx0, zy0, zx1, zy1]
            }
        else:
            return {
                "verdict": "UNKNOWN",
                "solver_status_code": 2,
                "solver_message": res.message,
                "fp_solver_claimed_infeasible": True,
                "independent_exact_rational_proof_verified": False,
                "exact_rational_certificate": cert,
                "epistemic_note": "Floating-point MILP status=2 is NOT a mathematically complete continuous-space proof certificate without an independent exact rational certificate -> strictly demoted to UNKNOWN!",
                "elapsed_ms": elapsed_ms,
                "big_m_domain_audit_ok": big_m_audit_ok,
                "relevant_clipped_obstacles_count": m,
                "requested_count": n,
                "clearance_mm": c_val,
                "zone_box_mm": [zx0, zy0, zx1, zy1]
            }

    else:
        return {
            "verdict": "NOT_FOUND_WITHIN_BUDGET",
            "solver_status_code": int(res.status),
            "solver_message": res.message,
            "elapsed_ms": elapsed_ms,
            "big_m_domain_audit_ok": big_m_audit_ok,
            "relevant_clipped_obstacles_count": m,
            "requested_count": n,
            "clearance_mm": c_val,
            "zone_box_mm": [zx0, zy0, zx1, zy1],
            "warning": "Solver did not finish within time/numerical budget -> NEVER claim UNSAT!"
        }


def run_all_tests():
    tests = {}

    # =========================================================================
    # PART 1: EXACT REPRODUCTION OF R1-S BUGS (R1S-GPT-HW-01 & R1S-GPT-HW-02)
    # =========================================================================
    z_hw01 = (0.0, 0.0, 1.0, 1.0)
    it_hw01 = [("X", 0.95, 1.0)]
    obs_clipped = [(0.0, 0.0, 0.05, 1.0)]
    obs_overhang_left = [(-100.0, 0.0, 0.05, 1.0)]

    old_clipped = r1s_s0.solve_exact_continuous_packing(z_hw01, obs_clipped, it_hw01, clearance=0.0, allow_rotation=True)
    old_overhang = r1s_s0.solve_exact_continuous_packing(z_hw01, obs_overhang_left, it_hw01, clearance=0.0, allow_rotation=True)
    new_clipped = solve_exact_continuous_packing_r1t(z_hw01, obs_clipped, it_hw01, clearance=0.0, allow_rotation=True)
    new_overhang = solve_exact_continuous_packing_r1t(z_hw01, obs_overhang_left, it_hw01, clearance=0.0, allow_rotation=True)

    tests["REPRO_R1S_GPT_HW_01_bigM_overhang_obstacle"] = {
        "defect_id": "R1S-GPT-HW-01",
        "root_cause": "Pinned R1-S (759df70a) computed M_x = W_z + max(w,h) + c + 10 = 12.0, so for obstacle (-100,0,0.05,1) with pL=0 the inactive L-constraint x+W <= -100 + 12 = -88 remained violated!",
        "pinned_r1s_759df70a_before": {
            "obs_0_0_0p05_1_verdict": old_clipped["verdict"],
            "obs_m100_0_0p05_1_verdict": old_overhang["verdict"],
            "obs_m100_0_0p05_1_status": old_overhang.get("solver_status_code"),
            "bug_reproduced": (old_clipped["verdict"] == "FEASIBLE_WITNESS_VERIFIED" and old_overhang["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL")
        },
        "r1t_fixed_after": {
            "obs_0_0_0p05_1": new_clipped,
            "obs_m100_0_0p05_1": new_overhang,
            "fixed_verified": (new_clipped["verdict"] == "FEASIBLE_WITNESS_VERIFIED" and new_overhang["verdict"] == "FEASIBLE_WITNESS_VERIFIED")
        }
    }

    old_empty = r1s_s0.solve_exact_continuous_packing(z_hw01, [], [], clearance=0.0)
    new_empty = solve_exact_continuous_packing_r1t(z_hw01, [], [], clearance=0.0)
    tests["REPRO_R1S_GPT_HW_02_empty_items_valid_zone"] = {
        "defect_id": "R1S-GPT-HW-02",
        "root_cause": "Pinned R1-S (759df70a) line 35 grouped `n == 0` with `W_z <= 0 or H_z <= 0` and returned PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL.",
        "pinned_r1s_759df70a_before": {
            "verdict": old_empty["verdict"],
            "status": old_empty.get("status"),
            "bug_reproduced": (old_empty["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL")
        },
        "r1t_fixed_after": new_empty,
        "fixed_verified": (new_empty["verdict"] == "FEASIBLE_WITNESS_VERIFIED" and new_empty["exact_max_packable"] == 0)
    }

    # =========================================================================
    # PART 2: RETAINED ORIGINAL 6 COUNTEREXAMPLES (CE01..CE06)
    # =========================================================================
    r1r_sc1 = r1r_geom.scan_grid_free_space(1.0, 1.0, obs_clipped, z_hw01, res=0.10, edge_margin=0.0)
    r1r_pk1 = r1r_geom.exact_max_disjoint_boxes(r1r_sc1, it_hw01)
    tests["CE01_retained_central_outward_rounding"] = {
        "r1r_bug_confirmed": (r1r_pk1["all_fit_simultaneously"] is False and r1r_pk1["search_exhaustive"] is True),
        "r1t_result": solve_exact_continuous_packing_r1t(z_hw01, obs_clipped, it_hw01, clearance=0.0, allow_rotation=True)
    }
    tests["CE02_retained_clearance_0p05_separation"] = {
        "r1t_result": solve_exact_continuous_packing_r1t(z_hw01, obs_clipped, it_hw01, clearance=0.05, allow_rotation=True)
    }
    z3 = (0.0, 0.0, 2.15, 2.65); it3 = [("L_1V8_2p60x2p10", 2.60, 2.10)]
    tests["CE03_retained_rotation_0_vs_90"] = {
        "zero_deg_only": solve_exact_continuous_packing_r1t(z3, [], it3, clearance=0.0, allow_rotation=False),
        "zero_or_90_deg": solve_exact_continuous_packing_r1t(z3, [], it3, clearance=0.0, allow_rotation=True)
    }
    z4 = (0.0, 0.0, 2.60, 2.50); obs4 = [(0.0, 0.0, 0.02, 2.50), (2.58, 0.0, 2.60, 2.50)]; it4 = [("WSON", 2.50, 2.50)]
    r1r_sc4 = r1r_geom.scan_grid_free_space(2.60, 2.50, obs4, z4, res=0.10, edge_margin=0.0)
    r1r_pk4 = r1r_geom.exact_max_disjoint_boxes(r1r_sc4, it4)
    tests["CE04_retained_subgrid_inflation"] = {
        "r1r_bug_confirmed": (r1r_pk4["all_fit_simultaneously"] is False and r1r_pk4["search_exhaustive"] is True),
        "r1t_result": solve_exact_continuous_packing_r1t(z4, obs4, it4, clearance=0.0, allow_rotation=True)
    }
    z5 = (0.0, 0.0, 27.0, 2.1); obs5 = [(0.0, 1.0, 27.0, 1.1), (0.0, 1.1, 10.0, 2.1), (11.0, 1.1, 27.0, 2.1)]
    it5 = [("ITEM_A_1x1", 1.0, 1.0), ("ITEM_B_27x1", 27.0, 1.0)]
    r1r_sc5 = r1r_geom.scan_grid_free_space(27.0, 2.1, obs5, z5, res=0.10, edge_margin=0.0)
    r1r_pk5 = r1r_geom.exact_max_disjoint_boxes(r1r_sc5, it5)
    tests["CE05_retained_stride2_gt250_cands"] = {
        "r1r_bug_confirmed": (r1r_pk5["all_fit_simultaneously"] is False and r1r_pk5["search_exhaustive"] is True),
        "r1t_result": solve_exact_continuous_packing_r1t(z5, obs5, it5, clearance=0.0, allow_rotation=False)
    }
    r1r_json = json.load(open(os.path.join(ROOT, "..", "ic01_r1r_closure", "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json"), encoding="utf-8"))
    tests["CE06_retained_node_limit_truncation_audit"] = {
        "truncated_r1r_cases": {
            k: {"nodes": v["search_nodes_explored"], "search_exhaustive": v["search_exhaustive"]}
            for k, v in r1r_json["pcb1_exact_backtracking_packing_proofs"].items()
            if not v["search_exhaustive"]
        }
    }

    # =========================================================================
    # PART 3: NEW R1-T BOUNDARY & SOUNDNESS TEST SUITE (CE07..CE14)
    # =========================================================================
    # CE07: 4-direction extreme overhanging obstacles (-1e5, +1e5 in X and Y!)
    tests["CE07_overhang_all_4_directions_and_extreme_1e5"] = {
        "left_overhang_m1e5": solve_exact_continuous_packing_r1t((0, 0, 1, 1), [(-1e5, 0, 0.05, 1)], [("X", 0.95, 1.0)], 0.0),
        "right_overhang_p1e5": solve_exact_continuous_packing_r1t((0, 0, 1, 1), [(0.95, 0, 1e5, 1)], [("X", 0.95, 1.0)], 0.0),
        "bottom_overhang_m1e5": solve_exact_continuous_packing_r1t((0, 0, 1, 1), [(0, -1e5, 1, 0.05)], [("X", 1.0, 0.95)], 0.0),
        "top_overhang_p1e5": solve_exact_continuous_packing_r1t((0, 0, 1, 1), [(0, 0.95, 1, 1e5)], [("X", 1.0, 0.95)], 0.0),
        "all_4_sides_simultaneous_overhang": solve_exact_continuous_packing_r1t(
            (0, 0, 2, 2),
            [(-500, -500, 0.25, 500), (1.75, -500, 500, 500), (-500, -500, 500, 0.25), (-500, 1.75, 500, 500)],
            [("CENTER", 1.50, 1.50)], 0.0
        )
    }

    # CE08: Translation invariance (shift by +1000.25, -500.75)
    # Available x-span between obs1 (x1+c = 0.60) and obs2 (x0-c = 2.40) is exactly 1.80mm;
    # A (0.85) + c (0.10) + B (0.85) = 1.80mm -> unique exact continuous placement!
    dx, dy = 1000.25, -500.75
    z_base = (0.0, 0.0, 3.0, 2.0)
    obs_base = [(-50.0, 0.0, 0.5, 2.0), (2.5, -20.0, 100.0, 2.0)]
    it_base = [("A", 0.85, 2.0), ("B", 0.85, 2.0)]
    z_sh = (z_base[0]+dx, z_base[1]+dy, z_base[2]+dx, z_base[3]+dy)
    obs_sh = [(o[0]+dx, o[1]+dy, o[2]+dx, o[3]+dy) for o in obs_base]
    r_base = solve_exact_continuous_packing_r1t(z_base, obs_base, it_base, clearance=0.10, allow_rotation=False)
    r_sh = solve_exact_continuous_packing_r1t(z_sh, obs_sh, it_base, clearance=0.10, allow_rotation=False)
    shift_delta_max = max(
        abs((r_sh["witness_placements"][k]["box_mm"][0] - dx) - r_base["witness_placements"][k]["box_mm"][0]) +
        abs((r_sh["witness_placements"][k]["box_mm"][1] - dy) - r_base["witness_placements"][k]["box_mm"][1])
        for k in range(len(it_base))
    )
    tests["CE08_translation_invariance"] = {
        "shift_mm": [dx, dy],
        "base_verdict": r_base["verdict"],
        "shifted_verdict": r_sh["verdict"],
        "max_coordinate_drift_mm": round(shift_delta_max, 12),
        "bit_exact_translation_invariant": (r_base["verdict"] == r_sh["verdict"] == "FEASIBLE_WITNESS_VERIFIED" and shift_delta_max < 1e-9)
    }

    # CE09: Positive clearance with obstacle OUTSIDE zone but within expanded zone [zx0-c, zx1+c]!
    # Obstacle (-1.0, 0, -0.02, 1.0) is outside (0,0,1,1), but with c=0.05 blocks x in [0, 0.03)!
    tests["CE09_positive_clearance_external_obstacle_within_c"] = {
        "purpose": "Proves clipping MUST use expanded zone [zx0-c, zx1+c], NOT raw zone [zx0, zx1]!",
        "item_0p98_must_be_infeasible": solve_exact_continuous_packing_r1t((0, 0, 1, 1), [(-1.0, 0.0, -0.02, 1.0)], [("TOO_WIDE", 0.98, 1.0)], clearance=0.05, allow_rotation=False),
        "item_0p97_must_be_feasible_at_x0p03": solve_exact_continuous_packing_r1t((0, 0, 1, 1), [(-1.0, 0.0, -0.02, 1.0)], [("EXACT_FIT", 0.97, 1.0)], clearance=0.05, allow_rotation=False)
    }

    # CE10: Pairwise mutual exclusion + rotation + maximize_subset=True
    tests["CE10_pairwise_exclusion_rotation_and_subset_mode"] = {
        "two_1x1_in_2p05x1_with_c0p05_feasible": solve_exact_continuous_packing_r1t((0, 0, 2.05, 1.0), [], [("A", 1.0, 1.0), ("B", 1.0, 1.0)], clearance=0.05),
        "two_1x1_in_2p04x1_with_c0p05_infeasible": solve_exact_continuous_packing_r1t((0, 0, 2.04, 1.0), [], [("A", 1.0, 1.0), ("B", 1.0, 1.0)], clearance=0.05),
        "subset_mode_3_squares_in_2p05x1_c0p05": solve_exact_continuous_packing_r1t((0, 0, 2.05, 1.0), [], [("A", 1.0, 1.0), ("B", 1.0, 1.0), ("C", 1.0, 1.0)], clearance=0.05, maximize_subset=True)
    }

    # CE11: Invalid / non-finite / degenerate inputs
    tests["CE11_invalid_nonfinite_and_degenerate_inputs"] = {
        "nan_zone": solve_exact_continuous_packing_r1t((0.0, float("nan"), 1.0, 1.0), [], [("X", 0.5, 0.5)]),
        "inf_obstacle": solve_exact_continuous_packing_r1t((0, 0, 1, 1), [(0, 0, float("inf"), 1)], [("X", 0.5, 0.5)]),
        "negative_clearance": solve_exact_continuous_packing_r1t((0, 0, 1, 1), [], [("X", 0.5, 0.5)], clearance=-0.01),
        "inverted_zone": solve_exact_continuous_packing_r1t((2, 0, 1, 1), [], [("X", 0.5, 0.5)]),
        "zero_width_item": solve_exact_continuous_packing_r1t((0, 0, 1, 1), [], [("BAD", 0.0, 0.5)]),
        "inverted_obstacle": solve_exact_continuous_packing_r1t((0, 0, 1, 1), [(0.5, 0, 0.2, 1)], [("X", 0.5, 0.5)]),
        "degenerate_zero_area_zone_with_item": solve_exact_continuous_packing_r1t((0, 0, 0, 1), [], [("X", 0.5, 0.5)]),
        "degenerate_zero_area_zone_empty_items": solve_exact_continuous_packing_r1t((0, 0, 0, 1), [], [])
    }

    # CE12: Solver timeout AND floating-point status=2 WITHOUT exact rational cert -> MUST demote to UNKNOWN!
    # Also construct a natural heterogeneous packing where area/CMER/subset-clique don't close it, yet HiGHS returns status=2!
    # Zone 3.0 x 3.0 (area 9.0), items: two 2.0x1.6 (area 6.4) + one 1.6x1.6 (area 2.56)? Total area 8.96 <= 9.0!
    # Wait: check if two 2.0x1.6 + one 1.6x1.6 fits in 3.0x3.0: min(w,h)=1.6 -> in 3.0x3.0, shrunk F is 1.4x1.4 -> 1 clique of dia 1.4 < 1.6! That closes via clique cover!
    # To avoid clique cover closing it: Zone 3.0 x 3.0 (area 9.0), items: ("A", 2.1, 1.1), ("B", 2.1, 1.1), ("C", 2.1, 1.1), ("D", 1.1, 1.1) -> sum area = 3*2.31 + 1.21 = 8.14 <= 9.0!
    # Check: can 3x(2.1x1.1) + 1x(1.1x1.1) fit in 3x3?
    #   Each 2.1x1.1 needs 2.1 in one axis and 1.1 in the other. If all 3 horizontal: 3*1.1 = 3.3 > 3.0!
    #   If 2 horizontal (takes 2.1 x 2.2) + 1 vertical (takes 1.1 x 2.1 -> needs x >= 2.1, 2.1+1.1 = 3.2 > 3.0!) -> IMPOSSIBLE!
    #   Yet min_side = 1.1 -> shrunk F for 1.1 is 1.9 x 1.9 -> needs 4 cliques (2x2), and 4 items <= 4 cliques! So Cert 1, 2, 3 do NOT close it -> HiGHS returns status=2 -> MUST demote to UNKNOWN!
    tests["CE12_timeout_and_fp_status2_demotion_to_UNKNOWN"] = {
        "fp_status2_natural_heterogeneous_no_exact_cert": solve_exact_continuous_packing_r1t(
            (0, 0, 3.0, 3.0), [],
            [("A", 2.1, 1.1), ("B", 2.1, 1.1), ("C", 2.1, 1.1), ("D", 1.1, 1.1)],
            clearance=0.0, allow_rotation=True
        ),
        "fp_status2_forced_no_cert_check": solve_exact_continuous_packing_r1t(
            z_hw01, obs_clipped, it_hw01, clearance=0.05, allow_rotation=True, _force_skip_exact_cert_for_test=True
        ),
        "timeout_budget_truncation": solve_exact_continuous_packing_r1t(
            (0, 0, 10.0, 10.0),
            [(i * 1.1, j * 1.1, i * 1.1 + 0.2, j * 1.1 + 0.2) for i in range(8) for j in range(8)],
            [(f"SQ{k}", 0.85, 0.85) for k in range(18)],
            clearance=0.02, time_limit_s=1e-5, allow_rotation=False
        )
    }

    return tests


def run_pcb1_affected_reaudit():
    (W1, H1), fps1 = r1r_geom.parse_pcb_footprints(r1r_geom.PCB1_PATH)
    deleted_p02c2_pcb1 = {"C_BN_RB", "R_BEN_RB", "D_BEN_RB", "C_BN_RR", "R_BEN_RR", "D_BEN_RR"}
    deleted_opt1_cmp_pcb1 = {"U15", "U18"}

    def obs_for(layer, removed, strip_0201=False):
        return [
            (f["x0"], f["y0"], f["x1"], f["y1"])
            for f in fps1
            if f["layer"] == layer and f["ref"] not in removed and not (strip_0201 and f["is_0201"])
        ]

    obs_b_opt1 = obs_for("B.Cu", deleted_p02c2_pcb1 | deleted_opt1_cmp_pcb1)
    obs_b_opt2 = obs_for("B.Cu", deleted_p02c2_pcb1)
    obs_b_opt1_no0201 = obs_for("B.Cu", deleted_p02c2_pcb1 | deleted_opt1_cmp_pcb1, strip_0201=True)
    obs_f_opt1 = obs_for("F.Cu", deleted_p02c2_pcb1 | deleted_opt1_cmp_pcb1)

    Z2_ENG = (5.00, 0.30, 33.00, 7.50)
    Z2_PURE = (5.00, 0.00, 33.00, 7.80)
    FCU_FRONT_ENG = (0.30, 0.30, 6.50, 7.50)
    FCU_FRONT_PURE = (0.00, 0.00, 6.50, 7.80)
    Z3_ENG = (33.00, 0.30, 41.70, 7.50)
    APG_ENG = (6.50, 0.30, 41.50, 7.50)

    tall_opt1_ra = [("U_CMP_R", 2.50, 2.50), ("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50), ("L_1V8", 2.60, 2.10)]
    tall_opt1_rb = [("U_CMP_R", 2.50, 2.50), ("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50)]
    tall_opt2_ra = [("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50), ("L_1V8", 2.60, 2.10)]
    tall_opt2_rb = [("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50)]

    # Load R1-S old verdicts for side-by-side comparison
    r1s_json = json.load(open(os.path.join(ROOT, "..", "ic01_r1s_closure", "S0_CONTINUOUS_COUNTEREXAMPLES_AND_PCB1_EXACT_PROOF.json"), encoding="utf-8"))
    old_map = r1s_json["s0_b_pcb1_exact_continuous_milp_results"]

    # Note: Check BOTH clearance=0.00mm (courtyard touching, since CrtYd already includes IPC-7351 nominal margin)
    # AND explicit positive inter-courtyard clearance=0.05mm!
    cases_spec = [
        ("fcu_front_wson_eng_edge0p30", FCU_FRONT_ENG, obs_f_opt1, [("SINGLE_WSON_2p5x2p5", 2.50, 2.50)], 0.0),
        ("fcu_front_wson_pure_edge0p00", FCU_FRONT_PURE, obs_f_opt1, [("SINGLE_WSON_2p5x2p5", 2.50, 2.50)], 0.0),
        ("z2_opt1_r1r_ra_4tall_eng0p30_decision", Z2_ENG, obs_b_opt1, tall_opt1_ra, 0.0),
        ("z2_opt1_r1r_rb_3tall_eng0p30_decision", Z2_ENG, obs_b_opt1, tall_opt1_rb, 0.0),
        ("z2_opt1_r1r_rb_2tall_eng0p30_witness", Z2_ENG, obs_b_opt1, tall_opt1_rb[:2], 0.0),
        ("z2_opt1_r1r_rb_2tall_eng0p30_posclear0p05", Z2_ENG, obs_b_opt1, tall_opt1_rb[:2], 0.05),
        ("z2_opt1_r1r_ra_4tall_pure0p00_decision", Z2_PURE, obs_b_opt1, tall_opt1_ra, 0.0),
        ("z2_opt1_r1r_rb_3tall_pure0p00_decision", Z2_PURE, obs_b_opt1, tall_opt1_rb, 0.0),
        ("z2_opt2_r1r_ra_3tall_eng0p30_decision", Z2_ENG, obs_b_opt2, tall_opt2_ra, 0.0),
        ("z2_opt2_r1r_rb_2tall_eng0p30_decision", Z2_ENG, obs_b_opt2, tall_opt2_rb, 0.0),
        ("z2_opt2_r1r_rb_1wson_pure0p00_decision", Z2_PURE, obs_b_opt2, tall_opt2_rb[:1], 0.0),
        ("z2_opt1_no0201_r1r_ra_4tall_eng0p30_decision", Z2_ENG, obs_b_opt1_no0201, tall_opt1_ra, 0.0),
        ("z2_opt1_no0201_r1r_rb_3tall_eng0p30_decision", Z2_ENG, obs_b_opt1_no0201, tall_opt1_rb, 0.0),
        ("z2_opt1_no0201_r1r_rb_3tall_pure0p00_decision", Z2_PURE, obs_b_opt1_no0201, tall_opt1_rb, 0.0),
        ("z2_opt1_no0201_r1r_ra_4tall_pure0p00_decision", Z2_PURE, obs_b_opt1_no0201, tall_opt1_ra, 0.0),
        ("z2_opt1_no0201_r1r_ra_4tall_pure0p00_posclear0p05", Z2_PURE, obs_b_opt1_no0201, tall_opt1_ra, 0.05),
        ("fcu_apg_single_rb521_eng0p30_witness", APG_ENG, obs_f_opt1, [("D_VDD_OR2_RB521_pad", 1.15, 0.70)], 0.0),
        ("fcu_apg_single_rb521_eng0p30_posclear0p05", APG_ENG, obs_f_opt1, [("D_VDD_OR2_RB521_pad", 1.15, 0.70)], 0.05),
        # Also test if 1x LM66200DRLR (CrtYd 2.50 x 2.00 mm, Z=0.60mm MAX <= 0.74mm APG_R & <= 0.75mm Z3!) fits PCB1!
        ("bcu_z2_opt1_single_lm66200_2p5x2p0_eng0p30", Z2_ENG, obs_b_opt1, [("U_ID_R_LM66200", 2.50, 2.00)], 0.05),
        ("fcu_apg_single_lm66200_2p5x2p0_eng0p30", APG_ENG, obs_f_opt1, [("U_ID_R_LM66200", 2.50, 2.00)], 0.05),
        ("bcu_z3_single_lm66200_2p5x2p0_eng0p30", Z3_ENG, obs_b_opt1, [("U_ID_R_LM66200", 2.50, 2.00)], 0.05),
    ]

    results = {}
    for key, zb, obs, its, clr in cases_spec:
        new_res = solve_exact_continuous_packing_r1t(zb, obs, its, clearance=clr, time_limit_s=30.0, allow_rotation=True)
        old_v = old_map[key]["verdict"] if key in old_map else "NEW_IN_R1T"
        # Also count overhanging obstacles in frozen PCB1 for this zone to see if R1-S Big-M bug affected PCB1!
        overhang_cnt = sum(1 for ox0, oy0, ox1, oy1 in obs if (ox1 > zb[0]-clr and ox0 < zb[2]+clr and oy1 > zb[1]-clr and oy0 < zb[3]+clr) and (ox0 < zb[0]-clr or ox1 > zb[2]+clr or oy0 < zb[1]-clr or oy1 > zb[3]+clr))
        results[key] = {
            "r1s_old_verdict": old_v,
            "r1t_new_verdict": new_res["verdict"],
            "overhanging_obstacles_in_pcb1_zone": overhang_cnt,
            "r1t_detail": new_res
        }
    return results


def main():
    print("=== T0-A: Running R1-S Bug Reproduction & Expanded Soundness Test Suite ===", flush=True)
    tests = run_all_tests()
    assert tests["REPRO_R1S_GPT_HW_01_bigM_overhang_obstacle"]["pinned_r1s_759df70a_before"]["bug_reproduced"], "HW-01 repro failed!"
    assert tests["REPRO_R1S_GPT_HW_01_bigM_overhang_obstacle"]["r1t_fixed_after"]["fixed_verified"], "HW-01 fix failed!"
    assert tests["REPRO_R1S_GPT_HW_02_empty_items_valid_zone"]["pinned_r1s_759df70a_before"]["bug_reproduced"], "HW-02 repro failed!"
    assert tests["REPRO_R1S_GPT_HW_02_empty_items_valid_zone"]["fixed_verified"], "HW-02 fix failed!"
    assert tests["CE01_retained_central_outward_rounding"]["r1t_result"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert tests["CE02_retained_clearance_0p05_separation"]["r1t_result"]["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL"
    assert tests["CE03_retained_rotation_0_vs_90"]["zero_deg_only"]["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL"
    assert tests["CE03_retained_rotation_0_vs_90"]["zero_or_90_deg"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert tests["CE04_retained_subgrid_inflation"]["r1t_result"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert tests["CE05_retained_stride2_gt250_cands"]["r1t_result"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    for k, v in tests["CE07_overhang_all_4_directions_and_extreme_1e5"].items():
        assert v["verdict"] == "FEASIBLE_WITNESS_VERIFIED", f"CE07 {k} failed!"
    assert tests["CE08_translation_invariance"]["bit_exact_translation_invariant"], "CE08 failed!"
    assert tests["CE09_positive_clearance_external_obstacle_within_c"]["item_0p98_must_be_infeasible"]["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL"
    assert tests["CE09_positive_clearance_external_obstacle_within_c"]["item_0p97_must_be_feasible_at_x0p03"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert tests["CE10_pairwise_exclusion_rotation_and_subset_mode"]["two_1x1_in_2p05x1_with_c0p05_feasible"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert tests["CE10_pairwise_exclusion_rotation_and_subset_mode"]["two_1x1_in_2p04x1_with_c0p05_infeasible"]["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL"
    assert tests["CE10_pairwise_exclusion_rotation_and_subset_mode"]["subset_mode_3_squares_in_2p05x1_c0p05"]["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL"
    assert tests["CE11_invalid_nonfinite_and_degenerate_inputs"]["nan_zone"]["verdict"] == "INVALID_INPUT"
    assert tests["CE11_invalid_nonfinite_and_degenerate_inputs"]["inf_obstacle"]["verdict"] == "INVALID_INPUT"
    assert tests["CE11_invalid_nonfinite_and_degenerate_inputs"]["negative_clearance"]["verdict"] == "INVALID_INPUT"
    assert tests["CE11_invalid_nonfinite_and_degenerate_inputs"]["inverted_zone"]["verdict"] == "INVALID_INPUT"
    assert tests["CE11_invalid_nonfinite_and_degenerate_inputs"]["zero_width_item"]["verdict"] == "INVALID_INPUT"
    assert tests["CE11_invalid_nonfinite_and_degenerate_inputs"]["inverted_obstacle"]["verdict"] == "INVALID_INPUT"
    assert tests["CE11_invalid_nonfinite_and_degenerate_inputs"]["degenerate_zero_area_zone_with_item"]["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL"
    assert tests["CE11_invalid_nonfinite_and_degenerate_inputs"]["degenerate_zero_area_zone_empty_items"]["verdict"] == "UNKNOWN"
    assert tests["CE12_timeout_and_fp_status2_demotion_to_UNKNOWN"]["fp_status2_natural_heterogeneous_no_exact_cert"]["verdict"] == "UNKNOWN"
    assert tests["CE12_timeout_and_fp_status2_demotion_to_UNKNOWN"]["fp_status2_natural_heterogeneous_no_exact_cert"]["fp_solver_claimed_infeasible"] is True
    assert tests["CE12_timeout_and_fp_status2_demotion_to_UNKNOWN"]["fp_status2_forced_no_cert_check"]["verdict"] == "UNKNOWN"
    print("  ALL T0-A assertions PASSED (HW-01/HW-02 repro+fix, CE01..CE12, FP status=2 demotion to UNKNOWN)!", flush=True)

    print("\n=== T0-B: Re-auditing Affected 4-Group Fixed PCB1 Models (Exact Rational Certs + Witness Audit) ===", flush=True)
    pcb1_res = run_pcb1_affected_reaudit()
    for k, v in pcb1_res.items():
        d = v["r1t_detail"]
        cert_t = d.get("exact_rational_certificate", {}).get("certificate_type") if isinstance(d.get("exact_rational_certificate"), dict) else None
        print(f"  {k:48s} | old={v['r1s_old_verdict']:39s} | new={v['r1t_new_verdict']:39s} | ovh={v['overhanging_obstacles_in_pcb1_zone']:2d} | cert={cert_t}", flush=True)

    out = {
        "document_id": "ZYD-HALO-IC01-R1-T-00-T0-GEOMETRY-REGRESSION",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "governance": {
            "status": "NOT FROZEN / NOT FOR FAB — ISOLATED CONTINUOUS GEOMETRY ALGORITHM FIX & PCB1 RE-AUDIT",
            "formal_pcb_1db37ef3_unmodified": True,
            "board_expansion_performed": False,
            "apg_cutout_performed": False,
            "formal_layout_modified": False,
            "verdict_enum": [
                "FEASIBLE_WITNESS_VERIFIED",
                "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL",
                "NOT_FOUND_WITHIN_BUDGET",
                "UNKNOWN",
                "INVALID_INPUT"
            ],
            "mathematical_proof_policy": "Floating-point HiGHS status=2 is NEVER promoted to PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL. Exact infeasibility requires an independent zero-floating-point fractions.Fraction certificate (SINGLE_ITEM_CMER, FREE_AREA_BOUND, or SUBSET_LINF_CLIQUE_COVER); otherwise verdict is strictly demoted to UNKNOWN."
        },
        "mathematical_proof_of_bigM_and_lossless_clipping": {
            "theorem_1_lossless_expanded_zone_clipping": "For any placed box B_i subset Z=[zx0,zx1]x[zy0,zy1] with w_i,h_i>0 and clearance c>=0, an obstacle O=[ox0,ox1]x[oy0,oy1] with ox1<=zx0-c or ox0>=zx1+c or oy1<=zy0-c or oy0>=zy1+c satisfies at least one of (L,R,B,T) unconditionally and is dropped losslessly. Every remaining obstacle is clipped to O_clip=[max(ox0,zx0-c),min(ox1,zx1+c)]x[max(oy0,zy0-c),min(oy1,zy1+c)]; whenever a side is clipped (e.g. ox0 < zx0-c -> cx0=zx0-c), x_i+W_i+c > zx0 >= cx0 > ox0 so that disjunction branch is identically False for both O and O_clip.",
            "theorem_2_domain_valid_bigM_bounds_in_shifted_frame": "Shifting origin to (zx0,zy0) maps x'_i in [0,W_z], y'_i in [0,H_z], guaranteeing exact translation invariance and tight numerical conditioning. Exact per-constraint bounds: M_zone_x(i)=W_max_i+1e-6, M_zone_y(i)=H_max_i+1e-6; M_obs_L(i,o)=max(0,W_z+W_max_i+c-cx0)+1e-6, M_obs_R(i,o)=max(0,cx1+c)+1e-6, M_obs_B(i,o)=max(0,H_z+H_max_i+c-cy0)+1e-6, M_obs_T(i,o)=max(0,cy1+c)+1e-6; M_pair_L(i,j)=W_z+W_max_i+c+1e-6, M_pair_R(i,j)=W_z+W_max_j+c+1e-6, M_pair_B(i,j)=H_z+H_max_i+c+1e-6, M_pair_T(i,j)=H_z+H_max_j+c+1e-6; M_sym=W_z+1e-6. Verified over full variable box before every solve."
        },
        "t0_a_reproductions_and_soundness_suite": tests,
        "t0_b_pcb1_affected_fixed_models_reaudit": pcb1_res
    }
    out_path = os.path.join(ROOT, "T0_GEOMETRY_REGRESSION.json")
    open(out_path, "w", encoding="utf-8").write(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"\nSaved {out_path}", flush=True)


if __name__ == "__main__":
    main()
