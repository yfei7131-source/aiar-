import os, sys, json, math, time, hashlib, subprocess
from datetime import datetime, timezone
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from shapely.geometry import box as sbox

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
R1R_SCRIPTS = os.path.abspath(os.path.join(ROOT, "..", "ic01_r1r_closure", "scripts"))
sys.path.insert(0, R1R_SCRIPTS)
import run_r1_ledger_mpn_pcb1_geometry as r1r_geom

# ==============================================================================
# Exact Continuous-Coordinate 2D Orthogonal Packing MILP Solver (HiGHS)
#   - ZERO grid discretization / outward rounding
#   - ZERO stride sampling
#   - ZERO artificial DFS node-limit truncation
#   - Explicit 4-state verdict:
#       FEASIBLE_WITNESS_VERIFIED
#       PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL
#       NOT_FOUND_WITHIN_BUDGET
#       UNKNOWN
# ==============================================================================
def solve_exact_continuous_packing(zone_box, obstacles, items, clearance=0.0, time_limit_s=20.0, allow_rotation=True, maximize_subset=False):
    """
    zone_box: (zx0, zy0, zx1, zy1) exact float continuous rectangle (after any explicit edge margin)
    obstacles: list of (ox0, oy0, ox1, oy1) exact float boxes
    items: list of (name, w, h) exact float dimensions
    clearance: exact float gap >= 0.0 (0.0 = touching allowed)
    """
    t0 = time.perf_counter()
    zx0, zy0, zx1, zy1 = map(float, zone_box)
    W_z = zx1 - zx0
    H_z = zy1 - zy0
    n = len(items)
    if W_z <= 0 or H_z <= 0 or n == 0:
        return {"verdict": "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL", "status": "empty_zone_or_items"}

    # Exact lossless pre-filter: keep only obstacles that strictly intersect the expanded zone
    # (An obstacle completely outside [zx0-clearance, zx1+clearance] x [zy0-clearance, zy1+clearance]
    #  cannot overlap any item placed inside zone_box even with clearance!)
    rel_obs = []
    for ob in obstacles:
        ox0, oy0, ox1, oy1 = map(float, ob)
        if ox1 <= zx0 - clearance or ox0 >= zx1 + clearance or oy1 <= zy0 - clearance or oy0 >= zy1 + clearance:
            continue
        rel_obs.append((ox0, oy0, ox1, oy1))
    m = len(rel_obs)

    # Big-M tight exact bounds (strictly valid over [zx0, zx1] x [zy0, zy1])
    M_x = (zx1 - zx0) + max(max(w, h) for _, w, h in items) + clearance + 10.0
    M_y = (zy1 - zy0) + max(max(w, h) for _, w, h in items) + clearance + 10.0

    # Variables layout:
    # 0..n-1       : x_i in [zx0, zx1]
    # n..2n-1      : y_i in [zy0, zy1]
    # 2n..3n-1     : r_i in {0, 1} (rotation: 0 -> (w,h), 1 -> (h,w))
    # 3n..4n-1     : u_i in {0, 1} (placed indicator; fixed to 1 if maximize_subset=False)
    # Next 4*n*m   : p_{i,o,d} in {0, 1}, d in {0:L, 1:R, 2:B, 3:T}
    # Next 4*C(n,2): q_{i,j,d} in {0, 1}, i<j, d in {0:L, 1:R, 2:B, 3:T}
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

    c = np.zeros(nvars)
    integrality = np.zeros(nvars, dtype=int)
    lb = np.zeros(nvars)
    ub = np.ones(nvars)

    for i, (_, w, h) in enumerate(items):
        lb[idx_x(i)] = zx0; ub[idx_x(i)] = zx1
        lb[idx_y(i)] = zy0; ub[idx_y(i)] = zy1
        integrality[idx_r(i)] = 1
        lb[idx_r(i)] = 0.0; ub[idx_r(i)] = 1.0 if (allow_rotation and abs(w - h) > 1e-12) else 0.0
        integrality[idx_u(i)] = 1
        if maximize_subset:
            lb[idx_u(i)] = 0.0; ub[idx_u(i)] = 1.0
            c[idx_u(i)] = -1.0  # maximize sum(u_i)
        else:
            lb[idx_u(i)] = 1.0; ub[idx_u(i)] = 1.0

    for k in range(base_p, nvars):
        integrality[k] = 1
        lb[k] = 0.0; ub[k] = 1.0

    # Build sparse constraint rows using COO lists
    rows, cols, vals = [], [], []
    lhs_list, rhs_list = [], []
    rcnt = 0

    def add_row(terms, lo, hi):
        nonlocal rcnt
        for col, coef in terms:
            rows.append(rcnt); cols.append(col); vals.append(coef)
        lhs_list.append(lo); rhs_list.append(hi)
        rcnt += 1

    # 1. Zone upper-boundary constraints (if u_i == 1):
    #    x_i + w_i + (h_i - w_i)*r_i - M_x*(1 - u_i) <= zx1
    #    <=> x_i + (h_i - w_i)*r_i + M_x*u_i <= zx1 - w_i + M_x
    for i, (_, w, h) in enumerate(items):
        add_row([(idx_x(i), 1.0), (idx_r(i), h - w), (idx_u(i), M_x)], -np.inf, zx1 - w + M_x)
        add_row([(idx_y(i), 1.0), (idx_r(i), w - h), (idx_u(i), M_y)], -np.inf, zy1 - h + M_y)

    # 2. Item-Obstacle non-overlap (exact continuous disjunctive constraints)
    for i, (_, w, h) in enumerate(items):
        for o, (ox0, oy0, ox1, oy1) in enumerate(rel_obs):
            pL, pR, pB, pT = idx_p(i, o, 0), idx_p(i, o, 1), idx_p(i, o, 2), idx_p(i, o, 3)
            # pL + pR + pB + pT >= u_i  <=> pL + pR + pB + pT - u_i >= 0
            add_row([(pL, 1.0), (pR, 1.0), (pB, 1.0), (pT, 1.0), (idx_u(i), -1.0)], 0.0, np.inf)
            # L: x_i + W_i(r_i) + clearance <= ox0 + M_x*(1 - pL)
            add_row([(idx_x(i), 1.0), (idx_r(i), h - w), (pL, M_x)], -np.inf, ox0 - w - clearance + M_x)
            # R: ox1 + clearance <= x_i + M_x*(1 - pR)  <=> -x_i + M_x*pR <= -ox1 - clearance + M_x
            add_row([(idx_x(i), -1.0), (pR, M_x)], -np.inf, -ox1 - clearance + M_x)
            # B: y_i + H_i(r_i) + clearance <= oy0 + M_y*(1 - pB)
            add_row([(idx_y(i), 1.0), (idx_r(i), w - h), (pB, M_y)], -np.inf, oy0 - h - clearance + M_y)
            # T: oy1 + clearance <= y_i + M_y*(1 - pT)
            add_row([(idx_y(i), -1.0), (pT, M_y)], -np.inf, -oy1 - clearance + M_y)

    # 3. Pairwise item-item non-overlap (when both u_i=1 and u_j=1)
    for pidx, (i, j) in enumerate(pair_list):
        wi, hi = items[i][1], items[i][2]
        wj, hj = items[j][1], items[j][2]
        qL, qR, qB, qT = idx_q(pidx, 0), idx_q(pidx, 1), idx_q(pidx, 2), idx_q(pidx, 3)
        # qL + qR + qB + qT >= u_i + u_j - 1
        add_row([(qL, 1.0), (qR, 1.0), (qB, 1.0), (qT, 1.0), (idx_u(i), -1.0), (idx_u(j), -1.0)], -1.0, np.inf)
        # L: x_i + W_i + clearance <= x_j + M_x*(1 - qL)
        add_row([(idx_x(i), 1.0), (idx_r(i), hi - wi), (idx_x(j), -1.0), (qL, M_x)], -np.inf, -wi - clearance + M_x)
        # R: x_j + W_j + clearance <= x_i + M_x*(1 - qR)
        add_row([(idx_x(j), 1.0), (idx_r(j), hj - wj), (idx_x(i), -1.0), (qR, M_x)], -np.inf, -wj - clearance + M_x)
        # B: y_i + H_i + clearance <= y_j + M_y*(1 - qB)
        add_row([(idx_y(i), 1.0), (idx_r(i), wi - hi), (idx_y(j), -1.0), (qB, M_y)], -np.inf, -hi - clearance + M_y)
        # T: y_j + H_j + clearance <= y_i + M_y*(1 - qT)
        add_row([(idx_y(j), 1.0), (idx_r(j), wj - hj), (idx_y(i), -1.0), (qT, M_y)], -np.inf, -hj - clearance + M_y)

    # 4. Exact lossless symmetry breaking for identical-size items (u_i >= u_j and x_i <= x_j + M*(1-u_j))
    for i in range(n - 1):
        if abs(items[i][1] - items[i+1][1]) < 1e-12 and abs(items[i][2] - items[i+1][2]) < 1e-12:
            if maximize_subset:
                add_row([(idx_u(i), 1.0), (idx_u(i+1), -1.0)], 0.0, np.inf)
            add_row([(idx_x(i), 1.0), (idx_x(i+1), -1.0), (idx_u(i+1), M_x)], -np.inf, M_x)

    from scipy.sparse import csc_matrix
    A = csc_matrix((vals, (rows, cols)), shape=(rcnt, nvars))
    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(A, lhs_list, rhs_list),
        options={"time_limit": time_limit_s, "mip_rel_gap": 0.0}
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1e3, 2)

    if res.status == 0 and res.x is not None:
        placed = []
        for i, (name, w, h) in enumerate(items):
            if res.x[idx_u(i)] > 0.5:
                rot = 90.0 if res.x[idx_r(i)] > 0.5 else 0.0
                ew, eh = (h, w) if rot == 90.0 else (w, h)
                x0 = float(res.x[idx_x(i)]); y0 = float(res.x[idx_y(i)])
                placed.append({
                    "ref": name, "rot_deg": rot,
                    "box_mm": [round(x0, 6), round(y0, 6), round(x0 + ew, 6), round(y0 + eh, 6)],
                    "center_mm": [round(x0 + 0.5 * ew, 6), round(y0 + 0.5 * eh, 6)],
                    "dims_mm": [ew, eh]
                })
        # Independent Shapely continuous geometric witness audit (zero trust in solver alone!)
        tol_eps = 1e-6
        zone_poly = sbox(zx0 - tol_eps, zy0 - tol_eps, zx1 + tol_eps, zy1 + tol_eps)
        max_obs_overlap = 0.0
        min_obs_dist = 1e9
        max_pair_overlap = 0.0
        min_pair_dist = 1e9
        all_inside_zone = True
        p_polys = []
        for p in placed:
            bp = sbox(*p["box_mm"])
            p_polys.append(bp)
            if not zone_poly.contains(bp):
                all_inside_zone = False
            for ob in rel_obs:
                op = sbox(*ob)
                ov = bp.intersection(op).area
                if ov > max_obs_overlap:
                    max_obs_overlap = ov
                d = bp.distance(op)
                if d < min_obs_dist:
                    min_obs_dist = d
        for a_i in range(len(p_polys)):
            for b_i in range(a_i + 1, len(p_polys)):
                ov = p_polys[a_i].intersection(p_polys[b_i]).area
                if ov > max_pair_overlap:
                    max_pair_overlap = ov
                d = p_polys[a_i].distance(p_polys[b_i])
                if d < min_pair_dist:
                    min_pair_dist = d

        witness_ok = (all_inside_zone and max_obs_overlap <= 1e-8 and max_pair_overlap <= 1e-8 and (min_obs_dist + 1e-5 >= clearance) and (min_pair_dist + 1e-5 >= clearance))
        if maximize_subset:
            verdict = "FEASIBLE_WITNESS_VERIFIED" if (len(placed) == n and witness_ok) else ("PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL" if witness_ok else "UNKNOWN")
        else:
            verdict = "FEASIBLE_WITNESS_VERIFIED" if witness_ok else "UNKNOWN"
        return {
            "verdict": verdict,
            "solver_status_code": int(res.status),
            "solver_message": res.message,
            "elapsed_ms": elapsed_ms,
            "relevant_obstacles_count": m,
            "requested_count": n,
            "exact_max_packable": len(placed),
            "clearance_mm": clearance,
            "zone_box_mm": [zx0, zy0, zx1, zy1],
            "witness_independent_shapely_audit": {
                "all_inside_zone": all_inside_zone,
                "max_obstacle_overlap_mm2": round(max_obs_overlap, 10),
                "max_pairwise_overlap_mm2": round(max_pair_overlap, 10),
                "min_obstacle_dist_mm": round(min_obs_dist, 6) if rel_obs else None,
                "min_pairwise_dist_mm": round(min_pair_dist, 6) if len(placed) >= 2 else None,
                "witness_verified": witness_ok
            },
            "witness_placements": placed
        }
    elif res.status == 2:
        return {
            "verdict": "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL",
            "solver_status_code": 2,
            "solver_message": res.message,
            "elapsed_ms": elapsed_ms,
            "relevant_obstacles_count": m,
            "requested_count": n,
            "exact_max_packable": None,
            "clearance_mm": clearance,
            "zone_box_mm": [zx0, zy0, zx1, zy1],
            "proof_certificate": "HiGHS exact continuous-coordinate branch-and-cut MILP proved linear-disjunctive infeasibility with 0 grid rounding, 0 stride sampling, and 0 artificial node cap."
        }
    else:
        return {
            "verdict": "NOT_FOUND_WITHIN_BUDGET",
            "solver_status_code": int(res.status),
            "solver_message": res.message,
            "elapsed_ms": elapsed_ms,
            "relevant_obstacles_count": m,
            "requested_count": n,
            "clearance_mm": clearance,
            "zone_box_mm": [zx0, zy0, zx1, zy1],
            "warning": "Solver did not reach optimality/infeasibility proof within budget — NEVER claim global UNSAT!"
        }

def exact_continuous_mers(zone_box, obstacles, min_side=1.40):
    """
    Exact continuous-coordinate Maximal Empty Rectangle (CMER) decomposition
    over the exact floating-point x/y coordinate arrangement (ZERO grid rounding!).
    """
    zx0, zy0, zx1, zy1 = map(float, zone_box)
    xs = {zx0, zx1}
    ys = {zy0, zy1}
    clipped = []
    for ox0, oy0, ox1, oy1 in obstacles:
        cx0 = max(zx0, float(ox0)); cx1 = min(zx1, float(ox1))
        cy0 = max(zy0, float(oy0)); cy1 = min(zy1, float(oy1))
        if cx1 > cx0 + 1e-9 and cy1 > cy0 + 1e-9:
            clipped.append((cx0, cy0, cx1, cy1))
            xs.add(cx0); xs.add(cx1)
            ys.add(cy0); ys.add(cy1)
    xs = sorted(xs)
    ys = sorted(ys)
    nx = len(xs) - 1
    ny = len(ys) - 1
    # Exact elementary cell free matrix (non-uniform exact coordinate mesh!)
    free = [[True] * nx for _ in range(ny)]
    for cx0, cy0, cx1, cy1 in clipped:
        for iy in range(ny):
            ym = 0.5 * (ys[iy] + ys[iy + 1])
            if cy0 < ym < cy1:
                for ix in range(nx):
                    xm = 0.5 * (xs[ix] + xs[ix + 1])
                    if cx0 < xm < cx1:
                        free[iy][ix] = False
    # Exact 2D maximal empty rectangles on non-uniform exact coordinate mesh
    mers = []
    # For each row-band [iy0, iy1), find maximal contiguous free x-runs
    for iy0 in range(ny):
        col_ok = [True] * nx
        for iy1 in range(iy0, ny):
            for ix in range(nx):
                if not free[iy1][ix]:
                    col_ok[ix] = False
            h = ys[iy1 + 1] - ys[iy0]
            if h + 1e-9 < min_side:
                continue
            # Scan contiguous True runs in col_ok
            ix = 0
            while ix < nx:
                if not col_ok[ix]:
                    ix += 1; continue
                s = ix
                while ix < nx and col_ok[ix]:
                    ix += 1
                w = xs[ix] - xs[s]
                if w + 1e-9 >= min_side:
                    # Check vertical maximality (cannot extend below iy0 or above iy1)
                    can_up = (iy0 > 0 and all(free[iy0 - 1][k] for k in range(s, ix)))
                    can_dn = (iy1 + 1 < ny and all(free[iy1 + 1][k] for k in range(s, ix)))
                    if not can_up and not can_dn:
                        mers.append((round(min(w, h), 6), round(w * h, 6), round(w, 6), round(h, 6), [round(xs[s], 6), round(ys[iy0], 6), round(xs[ix], 6), round(ys[iy1 + 1], 6)]))
    mers.sort(key=lambda t: (-t[0], -t[1]))
    # Deduplicate heavily overlapping MERs for reporting while keeping exact max_inscribed_square
    distinct = []
    for m in mers:
        b = m[4]; cx = 0.5*(b[0]+b[2]); cy = 0.5*(b[1]+b[3])
        if not any(d[4][0] <= cx <= d[4][2] and d[4][1] <= cy <= d[4][3] and d[0] >= m[0] - 1e-6 for d in distinct):
            distinct.append(m)
        if len(distinct) >= 10:
            break
    return {
        "exact_x_coords_count": len(xs),
        "exact_y_coords_count": len(ys),
        "total_exact_cmers_ge_min_side": len(mers),
        "exact_max_inscribed_square_mm": mers[0][0] if mers else 0.0,
        "top_exact_cmers": [
            {"min_side_mm": d[0], "w_mm": d[2], "h_mm": d[3], "area_mm2": d[1], "box_mm": d[4]}
            for d in distinct
        ]
    }

def run_counterexamples():
    ces = {}

    # CE-01: Central Continuous-Space Outward-Rounding Counterexample (R1R-GPT-HW-01)
    z1 = (0.0, 0.0, 1.0, 1.0)
    obs1 = [(0.0, 0.0, 0.05, 1.0)]
    it1 = [("ITEM_0p95x1p00", 0.95, 1.00)]
    r1r_sc1 = r1r_geom.scan_grid_free_space(1.0, 1.0, obs1, z1, res=0.10, edge_margin=0.0)
    r1r_pk1 = r1r_geom.exact_max_disjoint_boxes(r1r_sc1, it1)
    new_pk1 = solve_exact_continuous_packing(z1, obs1, it1, clearance=0.0, allow_rotation=True)
    ces["CE01_central_continuous_outward_rounding_R1R_GPT_HW_01"] = {
        "purpose": "Exact reproduction of Central Review counterexample: 1x1mm zone, 0.05mm obstacle, 0.95x1mm item, touching allowed (0.0mm clearance, 0.0mm edge margin). Note: pure algorithmic counterexample, NOT real PCB.",
        "input": {"zone_mm": list(z1), "obstacles_mm": [list(o) for o in obs1], "items_mm": it1, "clearance_mm": 0.0},
        "original_r1r_b7785ef8_buggy_output": {
            "valid_single_item_positions": r1r_pk1["valid_single_item_positions_0p10mm_grid"],
            "all_fit_simultaneously": r1r_pk1["all_fit_simultaneously"],
            "search_exhaustive": r1r_pk1["search_exhaustive"],
            "defect_confirmed": (r1r_pk1["all_fit_simultaneously"] is False and r1r_pk1["search_exhaustive"] is True)
        },
        "new_exact_continuous_milp_output": new_pk1
    }

    # CE-02: Engineering Clearance vs Mathematical Touching Rule Separation
    new_pk2 = solve_exact_continuous_packing(z1, obs1, it1, clearance=0.05, allow_rotation=True)
    ces["CE02_contact_vs_engineering_clearance_separation"] = {
        "purpose": "Same geometry as CE-01 but with explicit engineering clearance = 0.05mm -> proves strict separation between touching-allowed mathematical model and engineering clearance model.",
        "input": {"zone_mm": list(z1), "obstacles_mm": [list(o) for o in obs1], "items_mm": it1, "clearance_mm": 0.05},
        "new_exact_continuous_milp_output": new_pk2
    }

    # CE-03: Rotation 0 deg vs 90 deg Witness
    z3 = (0.0, 0.0, 2.15, 2.65)
    it3 = [("L_1V8_2p60x2p10", 2.60, 2.10)]
    pk3_norot = solve_exact_continuous_packing(z3, [], it3, clearance=0.0, allow_rotation=False)
    pk3_rot = solve_exact_continuous_packing(z3, [], it3, clearance=0.0, allow_rotation=True)
    ces["CE03_rotation_0_vs_90_deg"] = {
        "purpose": "Non-square 2.60x2.10mm inductor in 2.15x2.65mm pocket: PROVED_INFEASIBLE at 0 deg only, FEASIBLE_WITNESS_VERIFIED at 90 deg.",
        "zero_deg_only": pk3_norot,
        "zero_or_90_deg": pk3_rot
    }

    # CE-04: Sub-Grid Dual-Obstacle Inflation Counterexample
    z4 = (0.0, 0.0, 2.60, 2.50)
    obs4 = [(0.0, 0.0, 0.02, 2.50), (2.58, 0.0, 2.60, 2.50)]
    it4 = [("WSON_2p50x2p50", 2.50, 2.50)]
    r1r_sc4 = r1r_geom.scan_grid_free_space(2.60, 2.50, obs4, z4, res=0.10, edge_margin=0.0)
    r1r_pk4 = r1r_geom.exact_max_disjoint_boxes(r1r_sc4, it4)
    new_pk4 = solve_exact_continuous_packing(z4, obs4, it4, clearance=0.0, allow_rotation=True)
    ces["CE04_subgrid_obstacle_inflation_2p56mm_continuous_gap"] = {
        "purpose": "2.56mm true continuous gap between two 0.02mm obstacles fits 2.50mm WSON; 0.10mm outward rounding inflates obstacles to 0.10mm each (gap 2.40mm) causing FALSE UNSAT.",
        "original_r1r_b7785ef8_buggy_output": {
            "valid_single_item_positions": r1r_pk4["valid_single_item_positions_0p10mm_grid"],
            "all_fit_simultaneously": r1r_pk4["all_fit_simultaneously"],
            "search_exhaustive": r1r_pk4["search_exhaustive"],
            "defect_confirmed": (r1r_pk4["all_fit_simultaneously"] is False and r1r_pk4["search_exhaustive"] is True)
        },
        "new_exact_continuous_milp_output": new_pk4
    }

    # CE-05: >250 Candidate Stride-2 Sampling False-UNSAT Counterexample (R1R-GPT-HW-02)
    # Zone 26.2 x 1.0mm -> Item A (1.0x1.0) has 253 cands (ix=0..252, >250 -> stride=2 checks ONLY even ix=0,2,4,...,252!).
    # Add two fixed obstacles [0.0, 0.0, 0.0, 0.0]? No, place Item B = 25.1 x 1.0mm -> Item B ONLY fits at ix=0 ([0..25.1], leaving [25.1..26.2]=1.1 -> A can sit at ix=251 or 252!)
    # To force A onto STRICTLY odd ix=251 (NO even ix works!): make Zone = 26.2 x 1.0mm, obstacle at [26.1, 0.0, 26.2, 1.0] -> free strip [0.0, 26.1] (252 cands > 250: ix=0..251!).
    # Now add Item B = 25.1 x 1.0mm? Wait: B at [0.0, 25.1] leaves A at ix=251 (ODD!), OR B at [1.0, 26.1] leaves A at ix=0 (EVEN!).
    # To block ix=0 for A too while keeping >250 cands: add obstacle [0.0, 0.0, 0.1, 1.0] (blocks ix=0) and make Zone = 26.4 x 1.0mm with obstacle [26.3, 0.0, 26.4, 1.0] -> free strip [0.1, 26.3] (width 26.2 -> 253 cands for A: ix=1..253, so cands[::2] checks ONLY odd ix=1,3,...,253!).
    # Now place Item B = 12.1 x 1.0mm and Item C = 13.1 x 1.0mm (sum A+B+C = 1.0+12.1+13.1 = 26.2 = EXACT free strip width!):
    # Wait: if A is on the left [0.1, 1.1] that's ix=1 (checked). To force A strictly into the MIDDLE (ix=122 or 132, EVEN -> skipped by cands[::2]!),
    # make Zone height 2.0mm: B = 12.1 x 2.0mm, C = 13.1 x 2.0mm, A = 1.0 x 1.0mm, PLUS two tiny 0.1x1.0 obstacles blocking top/bottom at the left and right ends?
    # EVEN SIMPLER: Two 1.0x1.0 items? No: Zone = 27.0 x 1.0mm, obstacles at [0.0,0.0,0.0,0.0] none, Item A = 1.0 x 1.0mm (261 cands: ix=0..260, cands[::2] checks EVEN ix=0,2,...,260!).
    # Add Item B = 25.9 x 1.0mm? Wait: B=25.9 leaves 1.1 -> A at ix=0 (even) or ix=259 (odd).
    # Instead, make a 2-row zone 27.0 x 2.0mm where Row 1 (y=1.0..2.0) is completely empty (261 cands in Row 1) and Row 0 (y=0.0..1.0) has obstacles blocking everything EXCEPT x=[0.1, 1.1] (1 single odd-index cand!),
    # AND Item B = 27.0 x 1.0mm MUST occupy Row 1 (y=1.0..2.0), forcing Item A (1.0x1.0) into Row 0's unique slot [0.1, 1.1] (index 0 in cands? No, Row 0 comes BEFORE Row 1 in iy-outer loop! So put Row 0 completely empty -> 261 cands ix=0..260, and put Row 1's UNIQUE slot at index 261 (ODD index in cands!!))!!
    # CHECK THAT MATH:
    #   Zone = 27.0 x 2.0mm. Obstacles on Row 1 (y=1.0..2.0): [0.0, 1.0, 10.0, 2.0] and [11.0, 1.0, 27.0, 2.0] -> leaves UNIQUE 1.0x1.0 pocket [10.0, 1.0, 11.0, 2.0] on Row 1!
    #   Item A (1.0x1.0): Row 0 (iy=0..9? Make zone height = 2.0mm -> iy=0 is y=[0..1] (261 cands: idx 0..260), iy=1..9 collide with Row 1 obstacles except at x=10.0! Wait: at x=10.0, iy=0..10 gives 11 cands!
    #   Make Row 1 pocket at y=[1.0, 2.0] with obstacle [0.0, 1.0, 27.0, 1.0]? No, a horizontal obstacle at y=[1.0, 1.1] across x=[0..27] separates Row 0 and Row 1!
    #   Zone = 27.0 x 2.1mm:
    #     - Horizontal barrier [0.0, 1.0, 27.0, 1.1] (0.1mm thick)
    #     - Row 0 (y=0.0..1.0): completely open -> Item A (1.0x1.0) has 261 cands (indices 0..260)
    #     - Row 1 (y=1.1..2.1): obstacles [0.0, 1.1, 10.0, 2.1] & [11.0, 1.1, 27.0, 2.1] -> Item A has EXACTLY 1 cand at index 261 (ODD!!)!
    #     - Item B (27.0 x 1.0mm): ONLY fits in Row 0 (y=0.0..1.0, 1 cand), FORCING Item A into index 261 (ODD), which cands[::2] SKIPS while reporting search_exhaustive=True!!
    z5 = (0.0, 0.0, 27.0, 2.1)
    obs5 = [(0.0, 1.0, 27.0, 1.1), (0.0, 1.1, 10.0, 2.1), (11.0, 1.1, 27.0, 2.1)]
    it5 = [("ITEM_A_1x1", 1.0, 1.0), ("ITEM_B_27x1", 27.0, 1.0)]
    r1r_sc5 = r1r_geom.scan_grid_free_space(27.0, 2.1, obs5, z5, res=0.10, edge_margin=0.0)
    r1r_pk5 = r1r_geom.exact_max_disjoint_boxes(r1r_sc5, it5)
    new_pk5 = solve_exact_continuous_packing(z5, obs5, it5, clearance=0.0, allow_rotation=False)
    ces["CE05_stride2_gt250_candidates_false_unsat_R1R_GPT_HW_02"] = {
        "purpose": "27.0x2.1mm zone split by a 0.1mm barrier into open Row 0 (261 cands for 1x1 Item A, indices 0..260) and Row 1 single pocket [10,1.1,11,2.1] (index 261, ODD!). Item B (27x1) uniquely fills Row 0, forcing Item A into odd index 261 — R1-R cands[::2] skips index 261 and falsely reports all_fit=False with search_exhaustive=True!",
        "original_r1r_b7785ef8_buggy_output": {
            "valid_single_item_positions": r1r_pk5["valid_single_item_positions_0p10mm_grid"],
            "exact_max_simultaneously_packable": r1r_pk5["exact_max_simultaneously_packable"],
            "all_fit_simultaneously": r1r_pk5["all_fit_simultaneously"],
            "search_exhaustive": r1r_pk5["search_exhaustive"],
            "defect_confirmed": (r1r_pk5["all_fit_simultaneously"] is False and r1r_pk5["search_exhaustive"] is True)
        },
        "new_exact_continuous_milp_output": new_pk5
    }

    # CE-06: Node-Limit Truncation Audit (R1R-GPT-HW-02)
    # Record directly from pinned R1-R JSON that 3 runs hit MAX_NODES=120000 (search_exhaustive=False)
    r1r_json = json.load(open(os.path.join(ROOT, "..", "ic01_r1r_closure", "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json"), encoding="utf-8"))
    truncated_r1r_cases = {
        k: {"nodes": v["search_nodes_explored"], "search_exhaustive": v["search_exhaustive"], "reported_max": v["exact_max_simultaneously_packable"], "requested": v["requested_count"]}
        for k, v in r1r_json["pcb1_exact_backtracking_packing_proofs"].items()
        if not v["search_exhaustive"]
    }
    ces["CE06_node_limit_truncation_audit_R1R_GPT_HW_02"] = {
        "purpose": "Documents exact R1-R cases that hit MAX_NODES=120,000 (search_exhaustive=False); under R1-S contract any budget-truncated search MUST be labeled NOT_FOUND_WITHIN_BUDGET / UNKNOWN and NEVER global UNSAT.",
        "truncated_r1r_cases": truncated_r1r_cases
    }
    return ces

def run_pcb1_exact_continuous_audit():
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

    # Exact continuous CMER scans on BOTH pure touching (edge=0.0) and engineering edge (edge=0.30mm)
    Z2_ENG = (5.00, 0.30, 33.00, 7.50)
    Z2_PURE = (5.00, 0.00, 33.00, 7.80)
    FCU_FRONT_ENG = (0.30, 0.30, 6.50, 7.50)
    FCU_FRONT_PURE = (0.00, 0.00, 6.50, 7.80)
    Z3_ENG = (33.00, 0.30, 41.70, 7.50)
    APG_ENG = (6.50, 0.30, 41.50, 7.50)

    cmers = {
        "B_Cu_Z2_Opt1_eng_edge0p30": exact_continuous_mers(Z2_ENG, obs_b_opt1, min_side=1.50),
        "B_Cu_Z2_Opt1_pure_edge0p00": exact_continuous_mers(Z2_PURE, obs_b_opt1, min_side=1.50),
        "B_Cu_Z2_Opt2_eng_edge0p30": exact_continuous_mers(Z2_ENG, obs_b_opt2, min_side=1.50),
        "B_Cu_Z2_Opt2_pure_edge0p00": exact_continuous_mers(Z2_PURE, obs_b_opt2, min_side=1.50),
        "B_Cu_Z2_Opt1_all0201_stripped_eng_edge0p30": exact_continuous_mers(Z2_ENG, obs_b_opt1_no0201, min_side=1.50),
        "B_Cu_Z2_Opt1_all0201_stripped_pure_edge0p00": exact_continuous_mers(Z2_PURE, obs_b_opt1_no0201, min_side=1.50),
        "F_Cu_Front_eng_edge0p30": exact_continuous_mers(FCU_FRONT_ENG, obs_f_opt1, min_side=1.50),
        "F_Cu_Front_pure_edge0p00": exact_continuous_mers(FCU_FRONT_PURE, obs_f_opt1, min_side=1.50),
        "B_Cu_Z3_eng_edge0p30": exact_continuous_mers(Z3_ENG, obs_b_opt1, min_side=1.50),
        "F_Cu_APG_R_eng_edge0p30": exact_continuous_mers(APG_ENG, obs_f_opt1, min_side=0.70),
    }

    # Exact continuous MILP proofs (both decision AND max-subset!) across explicit models
    # Courtyards from pinned ME_R1Q (e70683f1):
    #   WSON 0.80mm (U_CMP_R, U40_G12, U41_OPA2333): 2.50 x 2.50 mm
    #   L_1V8 1.00mm (DFE201610E): 2.60 x 2.10 mm
    #   D_VDD_OR BAT54CT (0.90mm MAX per 05_SCM DS30259!): 1.96 x 2.00 mm
    tall_opt1_r1p_ra = [("U_CMP_R", 2.50, 2.50), ("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50), ("D_VDD_OR_BAT54CT", 1.96, 2.00), ("L_1V8", 2.60, 2.10)]
    tall_opt1_r1p_rb = [("U_CMP_R", 2.50, 2.50), ("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50), ("D_VDD_OR_BAT54CT", 1.96, 2.00)]
    tall_opt1_r1r_ra = [("U_CMP_R", 2.50, 2.50), ("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50), ("L_1V8", 2.60, 2.10)]
    tall_opt1_r1r_rb = [("U_CMP_R", 2.50, 2.50), ("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50)]
    tall_opt2_r1r_ra = [("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50), ("L_1V8", 2.60, 2.10)]
    tall_opt2_r1r_rb = [("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50)]
    thin_set = [("U_SRV_R_X2QFN", 1.90, 2.40), ("Q_U41_SSM3K15", 1.50, 1.50), ("D_VDD_OR1_RB521", 1.35, 0.85), ("D_VDD_OR2_RB521", 1.35, 0.85)]

    milp_cases = {
        # F.Cu Front (<=0.86mm) — NOTE: BAT54CT is 0.90mm MAX per 05_SCM DS30259 so BAT54CT fails F.Cu Front by height too!
        "fcu_front_wson_eng_edge0p30": solve_exact_continuous_packing(FCU_FRONT_ENG, obs_f_opt1, [("SINGLE_WSON_2p5x2p5", 2.50, 2.50)], clearance=0.0),
        "fcu_front_wson_pure_edge0p00": solve_exact_continuous_packing(FCU_FRONT_PURE, obs_f_opt1, [("SINGLE_WSON_2p5x2p5", 2.50, 2.50)], clearance=0.0),
        # B.Cu Z2 Opt1 (U15/U18 freed) — Exact Decision (maximize_subset=False) + Max-Subset checks!
        "z2_opt1_r1p_ra_5tall_eng0p30_decision": solve_exact_continuous_packing(Z2_ENG, obs_b_opt1, tall_opt1_r1p_ra, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt1_r1p_rb_4tall_eng0p30_decision": solve_exact_continuous_packing(Z2_ENG, obs_b_opt1, tall_opt1_r1p_rb, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt1_r1r_ra_4tall_eng0p30_decision": solve_exact_continuous_packing(Z2_ENG, obs_b_opt1, tall_opt1_r1r_ra, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt1_r1r_rb_3tall_eng0p30_decision": solve_exact_continuous_packing(Z2_ENG, obs_b_opt1, tall_opt1_r1r_rb, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt1_r1r_rb_2tall_eng0p30_witness": solve_exact_continuous_packing(Z2_ENG, obs_b_opt1, tall_opt1_r1r_rb[:2], clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt1_r1r_ra_4tall_pure0p00_decision": solve_exact_continuous_packing(Z2_PURE, obs_b_opt1, tall_opt1_r1r_ra, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt1_r1r_rb_3tall_pure0p00_decision": solve_exact_continuous_packing(Z2_PURE, obs_b_opt1, tall_opt1_r1r_rb, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        # B.Cu Z2 Opt2 (U15/U18 kept)
        "z2_opt2_r1r_ra_3tall_eng0p30_decision": solve_exact_continuous_packing(Z2_ENG, obs_b_opt2, tall_opt2_r1r_ra, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt2_r1r_rb_2tall_eng0p30_decision": solve_exact_continuous_packing(Z2_ENG, obs_b_opt2, tall_opt2_r1r_rb, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt2_r1r_rb_1wson_pure0p00_decision": solve_exact_continuous_packing(Z2_PURE, obs_b_opt2, tall_opt2_r1r_rb[:1], clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        # B.Cu Z2 Opt1 Upper-Bound (all existing 0201s stripped from B.Cu Z2)
        "z2_opt1_no0201_r1r_ra_4tall_eng0p30_decision": solve_exact_continuous_packing(Z2_ENG, obs_b_opt1_no0201, tall_opt1_r1r_ra, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt1_no0201_r1r_rb_3tall_eng0p30_decision": solve_exact_continuous_packing(Z2_ENG, obs_b_opt1_no0201, tall_opt1_r1r_rb, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt1_no0201_r1r_rb_3tall_pure0p00_decision": solve_exact_continuous_packing(Z2_PURE, obs_b_opt1_no0201, tall_opt1_r1r_rb, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "z2_opt1_no0201_r1r_ra_4tall_pure0p00_decision": solve_exact_continuous_packing(Z2_PURE, obs_b_opt1_no0201, tall_opt1_r1r_ra, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        # Thin packages in Z3 (<=0.75mm) & APG_R (<=0.74mm)
        "bcu_z3_thin_4items_eng0p30_decision": solve_exact_continuous_packing(Z3_ENG, obs_b_opt1, thin_set, clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "bcu_z3_thin_3items_eng0p30_witness": solve_exact_continuous_packing(Z3_ENG, obs_b_opt1, thin_set[:3], clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "fcu_apg_single_rb521_eng0p30_witness": solve_exact_continuous_packing(APG_ENG, obs_f_opt1, [("D_VDD_OR2_RB521_pad", 1.15, 0.70)], clearance=0.0, time_limit_s=30.0, maximize_subset=False),
        "fcu_apg_single_usrvr_eng0p30_decision": solve_exact_continuous_packing(APG_ENG, obs_f_opt1, [("U_SRV_R_X2QFN", 1.90, 2.40)], clearance=0.0, time_limit_s=30.0, maximize_subset=False),
    }
    return cmers, milp_cases

def main():
    print("=== S0-A: Running 6 Solver Counterexamples (Original R1-R b7785ef8 vs Exact Continuous MILP) ===", flush=True)
    ces = run_counterexamples()
    for k, v in ces.items():
        if "new_exact_continuous_milp_output" in v:
            print(f"  {k}: R1R_bug={v.get('original_r1r_b7785ef8_buggy_output',{}).get('defect_confirmed', 'N/A')} | NEW_MILP={v['new_exact_continuous_milp_output']['verdict']}", flush=True)
        elif "zero_or_90_deg" in v:
            print(f"  {k}: 0deg={v['zero_deg_only']['verdict']} | 0/90deg={v['zero_or_90_deg']['verdict']}", flush=True)
        else:
            print(f"  {k}: truncated_r1r_cases={list(v['truncated_r1r_cases'].keys())}", flush=True)

    print("\n=== S0-B: Running Exact Continuous CMER & HiGHS MILP on Frozen 1db37ef3 PCB1 ===", flush=True)
    cmers, milp_cases = run_pcb1_exact_continuous_audit()
    for k, v in cmers.items():
        print(f"  CMER {k:45s}: max_sq={v['exact_max_inscribed_square_mm']:.4f}mm | top3={[(p['w_mm'],p['h_mm']) for p in v['top_exact_cmers'][:3]]}", flush=True)
    for k, v in milp_cases.items():
        print(f"  MILP {k:40s}: {v.get('exact_max_packable')}/{v['requested_count']} | {v['verdict']} ({v['elapsed_ms']}ms)", flush=True)

    out = {
        "document_id": "ZYD-HALO-IC01-R1-S-00-S0-CONTINUOUS-COUNTEREXAMPLES-AND-PCB1-EXACT-PROOF",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "governance": {
            "status": "NOT FROZEN / NOT FOR FAB — ISOLATED CONTINUOUS GEOMETRY AUDIT",
            "formal_pcb_1db37ef3_unmodified": True,
            "board_expansion_performed": False,
            "apg_cutout_performed": False,
            "verdict_taxonomy": [
                "FEASIBLE_WITNESS_VERIFIED",
                "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL",
                "NOT_FOUND_WITHIN_BUDGET",
                "UNKNOWN"
            ],
            "explicit_model_assumptions_and_scope_boundary": {
                "geometry_model": "Exact continuous 2D orthogonal (0/90 deg) axis-aligned bounding boxes (KiCad CrtYd from frozen 1db37ef3 PCB1, 183 formal FPs — strict optimistic upper bound omitting the 13 R1-L isolated FPs).",
                "fixed_obstacles": "Existing non-deleted formal PCB1 footprints remain at frozen coordinates (NO unapproved relocation of existing footprints).",
                "fixed_board_outline": "42.00 x 7.80 x 0.80 mm (NO board expansion, NO APG_R cutout, NO temple thickening).",
                "what_is_NOT_claimed": "Does NOT claim infeasibility under authorized global repack/relocation of existing footprints, board expansion, non-orthogonal angles, or alternative <=0.60mm hardware packages."
            }
        },
        "s0_a_counterexamples": ces,
        "s0_b_pcb1_exact_continuous_cmers": cmers,
        "s0_b_pcb1_exact_continuous_milp_results": milp_cases
    }
    out_path = os.path.join(ROOT, "S0_CONTINUOUS_COUNTEREXAMPLES_AND_PCB1_EXACT_PROOF.json")
    open(out_path, "w", encoding="utf-8").write(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"\nSaved {out_path}", flush=True)

if __name__ == "__main__":
    main()
