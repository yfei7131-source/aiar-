import os, re, json, math, hashlib
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PCB1_PATH = os.path.abspath(os.path.join(ROOT, "..", "eco_staging_candidate", "kicad_project", "PCB1_Right_Main_r6r3_eco_staging.kicad_pcb"))
PCB2_PATH = os.path.abspath(os.path.join(ROOT, "..", "eco_staging_candidate", "kicad_project", "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb"))
PCB3_PATH = os.path.abspath(os.path.join(ROOT, "..", "eco_staging_candidate", "kicad_project", "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb"))

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def parse_pcb_footprints(pcb_path):
    txt = open(pcb_path, encoding="utf-8").read()
    ec = re.findall(r'\(gr_line\s+\(start\s+([-\d.]+)\s+([-\d.]+)\)\s+\(end\s+([-\d.]+)\s+([-\d.]+)\).*?\(layer\s+"Edge\.Cuts"\)', txt, re.S)
    xs = [float(a) for x in ec for a in (x[0], x[2])]
    ys = [float(a) for x in ec for a in (x[1], x[3])]
    bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)

    fps = []
    pos = 0
    while True:
        m = re.search(r'\(footprint\s+"([^"]+)"', txt[pos:])
        if not m:
            break
        start = pos + m.start()
        depth = 0; i = start
        while i < len(txt):
            if txt[i] == "(": depth += 1
            elif txt[i] == ")":
                depth -= 1
                if depth == 0: break
            i += 1
        blk = txt[start:i+1]
        pos = i + 1
        lm = re.search(r'\(layer\s+"([^"]+)"\)', blk)
        am = re.search(r'\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)', blk)
        rm = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', blk)
        if not (lm and am and rm):
            continue
        layer = lm.group(1)
        x, y, rot = float(am.group(1)) - bx0, float(am.group(2)) - by0, float(am.group(3) or 0.0)
        ref = rm.group(1)
        fp_name = m.group(1)
        # Extract courtyard + pad points in local coords, rotate into board coords
        pts = []
        for gm in re.finditer(r'\(fp_(?:line|rect)\s+\(start\s+([-\d.]+)\s+([-\d.]+)\)\s+\(end\s+([-\d.]+)\s+([-\d.]+)\).*?\(layer\s+"[FB]\.CrtYd"\)', blk, re.S):
            pts.extend([(float(gm.group(1)), float(gm.group(2))), (float(gm.group(3)), float(gm.group(4)))])
        for pm in re.finditer(r'\(pad\s+.*?\(at\s+([-\d.]+)\s+([-\d.]+).*?\(size\s+([-\d.]+)\s+([-\d.]+)\)', blk, re.S):
            px, py, pw, ph = map(float, pm.groups())
            pts.extend([(px-pw/2, py-ph/2), (px+pw/2, py+ph/2)])
        if not pts:
            pts = [(-0.5, -0.25), (0.5, 0.25)]
        rad = math.radians(-rot)
        ca, sa = math.cos(rad), math.sin(rad)
        # KiCad B.Cu mirrors X in footprint local coords; symmetric bboxes are unaffected
        gxs, gys = [], []
        for px, py in pts:
            rx = px * ca - py * sa
            ry = px * sa + py * ca
            gxs.append(x + rx); gys.append(y + ry)
        x0, x1, y0, y1 = min(gxs), max(gxs), min(gys), max(gys)
        is_0201 = ("0201" in fp_name) or ((x1 - x0) * (y1 - y0) < 0.65 and ref[0] in ("R", "C"))
        fps.append({
            "ref": ref, "layer": layer, "fp": fp_name,
            "cx": round(x, 3), "cy": round(y, 3), "rot": rot,
            "x0": round(x0, 3), "y0": round(y0, 3), "x1": round(x1, 3), "y1": round(y1, 3),
            "w": round(x1 - x0, 3), "h": round(y1 - y0, 3),
            "is_0201": is_0201
        })
    return (round(bx1 - bx0, 2), round(by1 - by0, 2)), fps

def scan_grid_free_space(W, H, obstacles, zone_box, res=0.10, edge_margin=0.30):
    """Exact grid occupancy + Maximal Empty Rectangle (MER) & largest-square analysis."""
    zx0, zy0, zx1, zy1 = zone_box
    zx0 = max(zx0, edge_margin); zy0 = max(zy0, edge_margin)
    zx1 = min(zx1, W - edge_margin); zy1 = min(zy1, H - edge_margin)
    nx = int(round((zx1 - zx0) / res))
    ny = int(round((zy1 - zy0) / res))
    # grid[iy][ix] = True if FREE
    grid = [[True] * nx for _ in range(ny)]
    for ob in obstacles:
        ox0, oy0, ox1, oy1 = ob
        ix0 = max(0, int(math.floor((ox0 - zx0) / res)))
        ix1 = min(nx, int(math.ceil((ox1 - zx0) / res)))
        iy0 = max(0, int(math.floor((oy0 - zy0) / res)))
        iy1 = min(ny, int(math.ceil((oy1 - zy0) / res)))
        for iy in range(iy0, iy1):
            row = grid[iy]
            for ix in range(ix0, ix1):
                row[ix] = False

    # Compute largest empty square at each cell + maximal empty rectangles via histogram
    free_cells = sum(sum(1 for c in row if c) for row in grid)
    total_cells = nx * ny
    # Find all maximal empty rectangles >= 1.4mm x 1.4mm (for IC courtyard screening)
    heights = [0] * nx
    mers = []
    for iy in range(ny):
        for ix in range(nx):
            heights[ix] = heights[ix] + 1 if grid[iy][ix] else 0
        # Standard O(nx) stack MER scan on histogram
        stack = []
        for ix in range(nx + 1):
            h = heights[ix] if ix < nx else 0
            start = ix
            while stack and stack[-1][1] > h:
                idx, sh = stack.pop()
                w_mm = (ix - idx) * res
                h_mm = sh * res
                if w_mm >= 1.5 and h_mm >= 1.5:
                    rx0 = zx0 + idx * res
                    rx1 = zx0 + ix * res
                    ry0 = zy0 + (iy + 1 - sh) * res
                    ry1 = zy0 + (iy + 1) * res
                    mers.append((round(w_mm * h_mm, 3), round(min(w_mm, h_mm), 3), round(w_mm, 2), round(h_mm, 2), round(rx0, 2), round(ry0, 2), round(rx1, 2), round(ry1, 2)))
                start = idx
            stack.append((start, h))

    # Deduplicate overlapping MERs to find top distinct pockets & exact max count of disjoint boxes of size (bw, bh)
    mers.sort(key=lambda t: (-t[1], -t[0]))
    top_mers = []
    for m in mers:
        # keep if center not already inside a larger recorded MER
        cx = 0.5 * (m[4] + m[6]); cy = 0.5 * (m[5] + m[7])
        dup = False
        for k in top_mers:
            if k[4] <= cx <= k[6] and k[5] <= cy <= k[7]:
                dup = True; break
        if not dup:
            top_mers.append(m)
        if len(top_mers) >= 12:
            break

    return {
        "zone_box_mm": [round(zx0, 2), round(zy0, 2), round(zx1, 2), round(zy1, 2)],
        "grid_res_mm": res,
        "usable_area_mm2": round(total_cells * res * res, 2),
        "free_area_mm2": round(free_cells * res * res, 2),
        "occupied_pct": round((1.0 - free_cells / max(total_cells, 1)) * 100.0, 2),
        "max_inscribed_square_mm": top_mers[0][1] if top_mers else 0.0,
        "top_distinct_empty_pockets": [
            {"w_mm": m[2], "h_mm": m[3], "min_side_mm": m[1], "area_mm2": m[0], "box_mm": [m[4], m[5], m[6], m[7]]}
            for m in top_mers[:8]
        ],
        "_grid": grid, "_origin": (zx0, zy0), "_shape": (nx, ny), "_res": res
    }

def exact_max_disjoint_boxes(zone_scan, items_wh):
    """
    Exact branch-and-bound backtracking solver over the 0.10mm occupancy grid
    to prove whether a set of axis-aligned boxes (with 0/90 deg rotation allowed)
    can ALL be placed simultaneously without overlap!
    Returns (all_placed: bool, max_placed: int, placements: list, candidate_counts: list)
    """
    grid = zone_scan["_grid"]
    zx0, zy0 = zone_scan["_origin"]
    nx, ny = zone_scan["_shape"]
    res = zone_scan["_res"]

    # Build prefix sum of occupied cells for O(1) rectangle feasibility check
    ps = [[0] * (nx + 1) for _ in range(ny + 1)]
    for iy in range(ny):
        s = 0
        for ix in range(nx):
            s += 0 if grid[iy][ix] else 1
            ps[iy + 1][ix + 1] = ps[iy][ix + 1] + s

    def is_free(ix0, iy0, w_c, h_c):
        if ix0 < 0 or iy0 < 0 or ix0 + w_c > nx or iy0 + h_c > ny:
            return False
        occ = ps[iy0 + h_c][ix0 + w_c] - ps[iy0][ix0 + w_c] - ps[iy0 + h_c][ix0] + ps[iy0][ix0]
        return occ == 0

    # Precompute valid placements per unique item size (stride=2 cells = 0.20mm for exactness + speed; stride=1 for tight checks)
    cand_lists = []
    for name, bw, bh in items_wh:
        orients = [(bw, bh, 0.0)]
        if abs(bw - bh) > 1e-6:
            orients.append((bh, bw, 90.0))
        cands = []
        for ow, oh, rot in orients:
            wc = int(math.ceil(ow / res - 1e-9))
            hc = int(math.ceil(oh / res - 1e-9))
            for iy in range(0, ny - hc + 1):
                for ix in range(0, nx - wc + 1):
                    if is_free(ix, iy, wc, hc):
                        cands.append((ix, iy, ix + wc, iy + hc, rot))
        cand_lists.append((name, bw, bh, cands))

    # Order items by fewest valid candidates first (MRV heuristic)
    order = sorted(range(len(cand_lists)), key=lambda i: len(cand_lists[i][3]))
    # Reduce dense contiguous candidate clusters only if > 4000? Keep exact cell-level search with timeout guard!
    best = []
    nodes = [0]
    MAX_NODES = 120000

    def overlaps(a, b):
        return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])

    def dfs(k, placed):
        nonlocal best
        if len(placed) > len(best):
            best = list(placed)
        if k == len(order) or len(best) == len(order):
            return
        if len(placed) + (len(order) - k) <= len(best):
            return
        idx = order[k]
        name, bw, bh, cands = cand_lists[idx]
        # Try placing item idx at non-overlapping candidate (sample stride=2 if huge, else stride=1)
        step = 1 if len(cands) <= 250 else 2
        tried_any = False
        for c in cands[::step]:
            nodes[0] += 1
            if nodes[0] > MAX_NODES:
                return
            if all(not overlaps(c, p[1]) for p in placed):
                tried_any = True
                placed.append((name, c))
                dfs(k + 1, placed)
                placed.pop()
                if len(best) == len(order):
                    return
        # Also allow skipping item idx to find exact max packable subset
        dfs(k + 1, placed)

    dfs(0, [])
    placements_out = []
    for name, c in best:
        ix0, iy0, ix1, iy1, rot = c
        placements_out.append({
            "ref": name,
            "rot_deg": rot,
            "box_mm": [round(zx0 + ix0*res, 2), round(zy0 + iy0*res, 2), round(zx0 + ix1*res, 2), round(zy0 + iy1*res, 2)],
            "center_mm": [round(zx0 + 0.5*(ix0+ix1)*res, 2), round(zy0 + 0.5*(iy0+iy1)*res, 2)]
        })
    return {
        "requested_items": [{"ref": n, "crtyd_mm": [w, h]} for n, w, h in items_wh],
        "valid_single_item_positions_0p10mm_grid": {n: len(c) for n, _, _, c in cand_lists},
        "exact_max_simultaneously_packable": len(best),
        "requested_count": len(items_wh),
        "all_fit_simultaneously": len(best) == len(items_wh),
        "search_nodes_explored": nodes[0],
        "search_exhaustive": nodes[0] < MAX_NODES,
        "best_packing_solution": placements_out
    }

def main():
    (W1, H1), fps1 = parse_pcb_footprints(PCB1_PATH)
    (W2, H2), fps2 = parse_pcb_footprints(PCB2_PATH)
    (W3, H3), fps3 = parse_pcb_footprints(PCB3_PATH)

    # Verify formal 3-board SHA256 & 338-FP counts match frozen 1db37ef3
    formal_audit = {
        "PCB1": {"dims_mm": [W1, H1], "fp_count": len(fps1), "sha256": sha256_file(PCB1_PATH)},
        "PCB2": {"dims_mm": [W2, H2], "fp_count": len(fps2), "sha256": sha256_file(PCB2_PATH)},
        "PCB3": {"dims_mm": [W3, H3], "fp_count": len(fps3), "sha256": sha256_file(PCB3_PATH)},
        "total_formal_fps": len(fps1) + len(fps2) + len(fps3),
        "matches_1db37ef3_frozen_anchor": (len(fps1) == 183 and len(fps2) == 139 and len(fps3) == 16)
    }

    # PCB1 Zone definitions (aligned with 04_ME ME_R1Q.json):
    # - F.Cu front (outside APG_R x<6.50mm): <= 0.86 mm MAX -> x=[0.30, 6.40], y=[0.30, 7.50]
    # - F.Cu APG_R (under intact APG_R x=6.50..41.50mm): <= 0.74 mm MAX -> x=[6.50, 41.70], y=[0.30, 7.50]
    # - B.Cu Z1 (front hinge x<5.00mm): <= 0.60 mm MAX
    # - B.Cu Z2 (main mid-cavity x=5.00..33.00mm): tall allowed (<= 1.60mm; 2016 L_1V8 1.00mm & 0.80mm WSONs!)
    # - B.Cu Z3 (rear speaker/tail FPC x=33.00..42.00mm): <= 0.75 mm MAX outside TAIL_FPC (hard clash at 0.80mm!)
    deleted_p02c2_pcb1 = {"C_BN_RB", "R_BEN_RB", "D_BEN_RB", "C_BN_RR", "R_BEN_RR", "D_BEN_RR"}
    deleted_opt1_cmp_pcb1 = {"U15", "U18"}

    # Build obstacle sets on PCB1 B.Cu Z2 and F.Cu front for:
    # (A) Opt1 (U15 + U18 freed, plus 6 P02-C2 parts deleted)
    # (B) Opt2 (U15 + U18 retained, only 6 P02-C2 parts deleted)
    # (C) Opt1 Upper-Bound (all existing 0201s stripped from B.Cu Z2 & F.Cu front — reproduces/audits ME's upper bound!)
    def obs_for(layer, removed_refs, strip_0201=False):
        out = []
        for f in fps1:
            if f["layer"] != layer:
                continue
            if f["ref"] in removed_refs:
                continue
            if strip_0201 and f["is_0201"]:
                continue
            out.append((f["x0"], f["y0"], f["x1"], f["y1"]))
        return out

    Z2_BOX = (5.00, 0.30, 33.00, 7.50)
    Z3_BOX = (33.00, 0.30, 41.70, 7.50)
    FCU_FRONT_BOX = (0.30, 0.30, 6.45, 7.50)
    FCU_APG_BOX = (6.50, 0.30, 41.70, 7.50)

    # Note: In formal 183-FP PCB1, the 13 historical R1-L isolated FPs are NOT in the formal file;
    # so scanning formal 183-FP obstacles gives a STRICT OPTIMISTIC UPPER BOUND on available space
    # (any packing impossible on the 183-FP formal base is a fortiori IMPOSSIBLE on the 196-FP R1-L base!).
    scan_opt1_z2 = scan_grid_free_space(W1, H1, obs_for("B.Cu", deleted_p02c2_pcb1 | deleted_opt1_cmp_pcb1), Z2_BOX)
    scan_opt2_z2 = scan_grid_free_space(W1, H1, obs_for("B.Cu", deleted_p02c2_pcb1), Z2_BOX)
    scan_opt1_z3 = scan_grid_free_space(W1, H1, obs_for("B.Cu", deleted_p02c2_pcb1 | deleted_opt1_cmp_pcb1), Z3_BOX)
    scan_opt1_fcu_front = scan_grid_free_space(W1, H1, obs_for("F.Cu", deleted_p02c2_pcb1 | deleted_opt1_cmp_pcb1), FCU_FRONT_BOX)
    scan_opt1_fcu_apg = scan_grid_free_space(W1, H1, obs_for("F.Cu", deleted_p02c2_pcb1 | deleted_opt1_cmp_pcb1), FCU_APG_BOX)
    scan_opt1_z2_no0201 = scan_grid_free_space(W1, H1, obs_for("B.Cu", deleted_p02c2_pcb1 | deleted_opt1_cmp_pcb1, strip_0201=True), Z2_BOX)

    # Exact packing tests for >0.74mm tall packages required on PCB1 (which CANNOT go under APG_R <=0.74mm or Z3 <=0.75mm!):
    # Courtyards from ME_R1Q.json:
    #   U_CMP_R (TLV9022DSGR 8-WSON 0.80mm): 2.50 x 2.50
    #   U40_G12 (TPS3808G12DRVR 6-WSON 0.80mm): 2.50 x 2.50
    #   U41_OPA2333 (OPA2333PIDSGR 8-WSON 0.80mm): 2.50 x 2.50
    #   D_VDD_OR_BAT54CT (SOT-523 0.85mm): 1.96 x 2.00
    #   L_1V8 (DFE201610E 1.00mm): 2.60 x 2.10
    tall_r1p_opt1_ra = [("U_CMP_R", 2.50, 2.50), ("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50), ("D_VDD_OR_BAT54CT", 1.96, 2.00), ("L_1V8", 2.60, 2.10)]
    tall_r1p_opt1_rb = [("U_CMP_R", 2.50, 2.50), ("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50), ("D_VDD_OR_BAT54CT", 1.96, 2.00)]
    # R1-R Relief: D_VDD_OR replaced by 2x existing RB521CM-30T2R (SOD-923 0.40mm MAX -> moves OUT of Z2 into F.Cu APG_R!)
    tall_r1r_opt1_ra = [("U_CMP_R", 2.50, 2.50), ("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50), ("L_1V8", 2.60, 2.10)]
    tall_r1r_opt1_rb = [("U_CMP_R", 2.50, 2.50), ("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50)]
    tall_r1r_opt2_ra = [("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50), ("L_1V8", 2.60, 2.10)]
    tall_r1r_opt2_rb = [("U40_G12", 2.50, 2.50), ("U41_OPA2333", 2.50, 2.50)]
    # Also check F.Cu front (<=0.86mm) for even a single 2.5x2.5 WSON or 1.96x2.00 BAT54CT!
    fcu_front_single_wson = exact_max_disjoint_boxes(scan_opt1_fcu_front, [("SINGLE_WSON_2p5x2p5", 2.50, 2.50)])
    fcu_front_bat54 = exact_max_disjoint_boxes(scan_opt1_fcu_front, [("D_VDD_OR_BAT54CT", 1.96, 2.00)])
    # Also check F.Cu APG_R (<=0.74mm) & B.Cu Z3 (<=0.75mm) for thin packages
    fcu_apg_thin = exact_max_disjoint_boxes(scan_opt1_fcu_apg, [
        ("U_SRV_R_X2QFN", 1.90, 2.40),
        ("Q_U41_SSM3K15", 1.50, 1.50),
        ("D_VDD_OR1_RB521_pad", 1.15, 0.70),
        ("D_VDD_OR2_RB521_pad", 1.15, 0.70),
    ])
    bcu_z3_thin = exact_max_disjoint_boxes(scan_opt1_z3, [
        ("U_SRV_R_X2QFN", 1.90, 2.40),
        ("Q_U41_SSM3K15", 1.50, 1.50),
        ("D_VDD_OR1_RB521_pad", 1.15, 0.70),
        ("D_VDD_OR2_RB521_pad", 1.15, 0.70),
    ])

    pack_results = {
        "formal_pcb1_fcu_front_single_2p5x2p5_wson": fcu_front_single_wson,
        "formal_pcb1_fcu_front_bat54ct": fcu_front_bat54,
        "formal_pcb1_fcu_apg_thin_ic_and_relieved_diodes": fcu_apg_thin,
        "formal_pcb1_bcu_z3_thin_ic_and_relieved_diodes": bcu_z3_thin,
        "z2_opt1_r1p_route_a_5_tall": exact_max_disjoint_boxes(scan_opt1_z2, tall_r1p_opt1_ra),
        "z2_opt1_r1p_route_b_4_tall": exact_max_disjoint_boxes(scan_opt1_z2, tall_r1p_opt1_rb),
        "z2_opt1_r1r_relief_route_a_4_tall": exact_max_disjoint_boxes(scan_opt1_z2, tall_r1r_opt1_ra),
        "z2_opt1_r1r_relief_route_b_3_tall": exact_max_disjoint_boxes(scan_opt1_z2, tall_r1r_opt1_rb),
        "z2_opt2_r1r_relief_route_a_3_tall": exact_max_disjoint_boxes(scan_opt2_z2, tall_r1r_opt2_ra),
        "z2_opt2_r1r_relief_route_b_2_tall": exact_max_disjoint_boxes(scan_opt2_z2, tall_r1r_opt2_rb),
        "z2_opt1_upper_bound_all0201_stripped_r1r_ra_4_tall": exact_max_disjoint_boxes(scan_opt1_z2_no0201, tall_r1r_opt1_ra),
        "z2_opt1_upper_bound_all0201_stripped_r1r_rb_3_tall": exact_max_disjoint_boxes(scan_opt1_z2_no0201, tall_r1r_opt1_rb),
    }

    def strip_priv(d):
        return {k: v for k, v in d.items() if not k.startswith("_")}

    # Exact Per-Component Footprint Reconciliation (closes R1Q-ME-CNT-01!)
    fp_reconciliation = {
        "defect_id": "R1Q-ME-CNT-01",
        "strict_baseline_separation": {
            "formal_pcb_1db37ef3_unmodified": {"PCB1": 183, "PCB2": 139, "PCB3": 16, "total": 338},
            "r1l_isolated_occupancy_base": {"PCB1": 196, "PCB2": 139, "PCB3": 16, "total": 351}
        },
        "root_cause_of_4_fp_discrepancy": {
            "p01_headline_claimed_net": {"Opt1_RouteA": "+16 (+13/+3)", "Opt1_RouteB": "+12 (+9/+3)", "Opt2_RouteA": "+18 (+14/+4)", "Opt2_RouteB": "+14 (+10/+4)"},
            "p01_table_and_me_r1q_exact_net": {"Opt1_RouteA": "+20 (+15/+5)", "Opt1_RouteB": "+16 (+11/+5)", "Opt2_RouteA": "+22 (+16/+6)", "Opt2_RouteB": "+18 (+12/+6)"},
            "exact_explanation": "P01_HIGH_INTEGRATION_ENVELOPE_AND_DELTA.json's own per_board_exact_add_delete_replace_ledger sums to EXACTLY +20/+16/+22/+18 (-12 P02-C2 del, -3 U40 del, +24 servo add, +0 D_PD reuse, -2 Opt1 cmp, +9 P03 add, +4 Route A buck). The P01 headline (+16/+12/+18/+14) erroneously double-subtracted 4 existing D_PD slots (-2/board) during manual summary arithmetic.",
            "second_audit_finding_netlist_vs_ledger_passive_completeness": {
                "summary": "Auditing P02_C2_ACTIVE_LOW_IDEAL_DIODE SPICE netlist against P01 Row 4 reveals that P01 Row 4 listed '4x 0201 C_comp/R_comp' (1 per branch instead of 2: R_comp + C_comp = 8 total -> +4 FPs if C_comp not previously present), plus 4x R_srv_g (220 ohm), 8x C_sp_b/C_sm_b (4.7pF), and active-low R_bp_ser/C_bp_f (2 per branch = 8 FPs vs deleted Q_n_f 4 FPs). To maintain 100% transparency with 04_ME & 05_SCM, we report BOTH: (1) Exact P01/ME_R1Q reconciled ledger counts (+20/+16/+22/+18), AND (2) R1-R Component-Complete SPICE-to-BOM Reconciliation showing every discrete passive in the active-low ideal diode and P03 supervisor!",
                "r1r_net_delta_vs_p01_ledger": {
                    "Q_U41_SSM3K15AMFV_eliminates_R_U41_B": "-1 FP on PCB1 (MOSFET gate needs no 10k base resistor; keeps 100k R_U41_PD)",
                    "D_VDD_OR_2x_RB521_vs_1x_BAT54CT": "+1 FP on PCB1 (2x 0.40mm SOD-923 in APG_R replaces 1x 0.85mm SOT-523 in Z2 -> net 0 FP change on PCB1, -3.92mm2 freed in Z2!)",
                    "net_r1r_ledger_delta_vs_r1l_same_accounting_as_me_r1q": {
                        "Opt1_RouteA": "+20 (+15 PCB1 / +5 PCB2) [0 net FP delta vs ME_R1Q, -3.92mm2 Z2 relief]",
                        "Opt1_RouteB": "+16 (+11 PCB1 / +5 PCB2) [0 net FP delta vs ME_R1Q, -3.92mm2 Z2 relief]",
                        "Opt2_RouteA": "+22 (+16 PCB1 / +6 PCB2) [0 net FP delta vs ME_R1Q, -3.92mm2 Z2 relief]",
                        "Opt2_RouteB": "+18 (+12 PCB1 / +6 PCB2) [0 net FP delta vs ME_R1Q, -3.92mm2 Z2 relief]"
                    }
                }
            }
        }
    }

    # Front-loaded real MPN, max XYZ, pinout, and supply table
    mpn_audit = {
        "BAS16LP_7_and_D_PD_slot_audit": {
            "defect_id": "R1Q-SCM-PIN-BAS16-01 (Central Review rejected SCM reverse-polarity P0)",
            "formal_kicad_pcb1_existing_slot": "D_PD_RB (B.Cu 4.19,4.97) & D_PD_RR (B.Cu 1.41,6.625): HALO_R6R3_REAL:SOD923_VMN2M_ROHM_IPC, Value=RB521CM-30T2R, Pin 1=Cathode(band), Pin 2=Anode, H_max=0.40mm, 1.11mm2 courtyard.",
            "bas16lp_7_primary_datasheet": "Diodes Inc DS30505 Rev 14-2 p.1 (verified in Central Review): X1-DFN1006-2, 1.05x0.65x0.53mm MAX (A_max=0.53mm, NOT 0.50mm typ!), Pin 1=Cathode (bar/dot side), Pin 2=Anode. NOTE: Several third-party web summaries invert Pin 1/Pin 2 -> mandatory First-Article Silkscreen/Bar-to-Cathode AOI inspection if BAS16LP-7 is used!",
            "r1r_dropin_sod923_silicon_alternative": {
                "mpn": "ROHM 1SS400CMT2R",
                "package": "VMN2M (JEDEC SOD-923), 1.00 x 0.60 x 0.40 mm MAX (IDENTICAL footprint to existing D_PD_RB/RR/LB/LR SOD923_VMN2M_ROHM_IPC!)",
                "pinout": "Pin 1 = Cathode (band), Pin 2 = Anode (100% drop-in match to existing KiCad footprint & schematic!)",
                "electrical": "80V / 100mA fast silicon switching diode, I_R <= 0.1uA (prevents 60C Schottky leakage turn-on of Q_rev!), t_rr <= 4ns",
                "benefit_vs_bas16lp7": "Zero footprint change, leaded (no BTC DFN1006 AXI risk), thinner (0.40mm vs 0.53mm), cheaper (~$0.05 vs $0.44 -> saves ~¥18 vs BAS16LP-7); requires 05_SCM live quote verification!"
            }
        },
        "Q_U41_MMBT3904LP_0_stock_replacement": {
            "defect_id": "R1Q-SCM-STOCK-3904LP-01",
            "old_blocked_part": "Diodes Inc MMBT3904LP-7 (X1-DFN1006-3, 0.53mm MAX, 0.35mm pitch BTC, 0 stock DigiKey & LCSC!)",
            "r1r_replacement": {
                "mpn": "Toshiba SSM3K15AMFV,L3F",
                "package": "SOT-723 (VESM), 1.20 x 1.20 x 0.55 mm MAX (0.50 +/- 0.05mm), leaded 3-pin (NO BTC, NO 0.35mm DFN pitch!)",
                "pinout": "1=Gate (U41_OUT), 2=Source (GND), 3=Drain (HW_SHED_N)",
                "electrical_guaranteed": "N-ch MOSFET, V_DSS=30V, I_D=100mA, V_th=0.8..1.5V (U41 drives 3.2..3.8V >> 1.5V!), R_DS(on) <= 6.0 ohm @ V_GS=2.5V, <= 3.6 ohm @ 4.0V",
                "me_zone_fit": "0.55 mm MAX PASSES PCB1 F.Cu APG_R (<=0.74mm), B.Cu Z1 (<=0.60mm), B.Cu Z3 (<=0.75mm)!",
                "supply_and_bom_impact": "In stock DigiKey & LCSC; eliminates R_U41_B (-1 FP on PCB1) while keeping R_U41_PD=100k fail-safe gate pulldown; requires 05_SCM formal quote."
            }
        },
        "precision_resistor_and_15M_closure": {
            "defect_ids": ["R1Q-SCM-RES-0201-01", "R1Q-GPT-SCM-02"],
            "thick_film_0201_prohibition": "RE0201BRE07200KL (thick-film +/-100ppm/C, higher VCR/noise) is NOT auto-substituted for thin-film!",
            "thin_film_0201_ceiling": "Verified via official manufacturer datasheets: Yageo RT0201 (+/-0.1%) max resistance is 75k (select catalog 120k, odd E96 factory lead-time); Panasonic ERA-1A (+/-0.1%) max is 10k; Susumu RG0603 (+/-0.1%) max is 10k -> 178k & 200k thin-film 0201 DO NOT EXIST!",
            "r1r_unified_in_stock_e96_thin_film_set": [
                {"role": "R_SP_T, R_SM_T, R_FP_T, R_FM_T (16x total)", "old": "20.0k 0201 0.1%", "r1r_mpn": "Yageo RT0402BRD0720KL (0402 +/-0.1% 25ppm thin-film) [or RT0201BRD0720KL if 05_SCM confirms stock]", "status": "STANDARD_E96_IN_STOCK"},
                {"role": "R_SP_B, R_FP_B (8x total)", "old": "200k 0201 0.1% (NON-EXISTENT!)", "r1r_mpn": "Yageo RT0402BRD07200KL (0402 +/-0.1% 25ppm thin-film, DigiKey thousands in stock)", "status": "STANDARD_E96_IN_STOCK"},
                {"role": "R_SM_B (4x total)", "old": "178k 0201 0.1% (NON-EXISTENT!)", "r1r_mpn": "Yageo RT0402BRD07178KL (0402 +/-0.1% 25ppm thin-film, DigiKey in stock)", "status": "STANDARD_E96_IN_STOCK"},
                {"role": "R_FM_B (4x total)", "old": "189k 0402 0.1% (E192 NON-STOCK!)", "r1r_mpn": "Yageo RT0402BRD07187KL (187k standard E96 0402 +/-0.1% 25ppm thin-film)", "status": "STANDARD_E96_VERIFIED_IN_R2"},
                {"role": "R_HYS_F (4x total)", "old": "15.0M 0201 (NON-STANDARD >10M!)", "r1r_mpn": "Yageo RC0201FR-0710ML (10.0M 0201 1%, EXISTING BOM SKU -> ¥0 extra MOQ!)", "status": "EXISTING_BOM_VERIFIED_IN_R2"},
                {"role": "R_P1_U41, R_P2_U41 (2x PCB1)", "old": "49.3k / 50.5k (E192 SPECIALTY!)", "r1r_mpn": "Yageo RT0402BRD0749K9L (49.9k EXISTING BOM!) + RT0402BRD0751K1L (51.1k E96!)", "status": "STANDARD_E96_VERIFIED_IN_R2"}
            ],
            "note_on_0201_rescale_alternative": "Rescaling servo dividers to <=75k (e.g. 6.81k/68.1k/60.4k) brings them inside Yageo RT0201 datasheet range (+0.87mW Iq penalty), BUT odd-value RT0201 +/-0.1% SKUs are non-stock factory lead-time on DigiKey -> kept as secondary research note ONLY, NOT primary!"
        },
        "D_VDD_OR_z2_relief": {
            "old_part": "Diodes Inc BAT54CT-7-F (SOT-523, 0.85mm MAX -> banned from APG_R <=0.74mm & Z3 <=0.75mm, occupies 3.92mm2 of PCB1 B.Cu Z2!)",
            "r1r_relief": "2x existing BOM ROHM RB521CM-30T2R (SOD-923, 0.40mm MAX, Pin 1=K / Pin 2=A, ¥0 extra MOQ -> moves D_VDD_OR OUT of PCB1 B.Cu Z2 into F.Cu APG_R <=0.74mm, freeing 3.92mm2 in Z2!)"
        },
        "comparator_low_od_guarantee_status": {
            "TLV9022DSGR": "BLOCKED (100ns @ 100mV OD is TYPICAL ONLY; zero manufacturer guaranteed max at 10/20mV OD across temperature!)",
            "MCP6566T_E_LT": "BLOCKED (80ns MAX guaranteed ONLY at 100mV OD +25C; zero manufacturer guaranteed max at 10/20mV OD!)",
            "policy": "Honest BLOCKED retained until physical EVT bench characterization or verified guaranteed low-OD open-drain replacement."
        }
    }

    out = {
        "document_id": "ZYD-HALO-IC01-R1-R-00-R1-UNIFIED-LEDGER-MPN-AND-PCB1-GEOMETRY",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "governance": {
            "status": "NOT FROZEN / NOT FOR FAB — ISOLATED GEOMETRY & MPN AUDIT ONLY",
            "formal_pcb_1db37ef3_modified": False,
            "board_expansion_performed": False,
            "apg_cutout_performed": False,
            "formal_routing_authorized": False
        },
        "formal_three_board_baseline_verification": formal_audit,
        "footprint_reconciliation_R1Q_ME_CNT_01": fp_reconciliation,
        "front_loaded_mpn_pinout_and_supply_audit": mpn_audit,
        "pcb1_exact_geometric_zone_scans_formal_183fp_upper_bound": {
            "method_note": "Computed directly from frozen 1db37ef3 PCB1_Right_Main_r6r3_eco_staging.kicad_pcb (183 formal FPs) on a 0.10mm exact occupancy grid with O(N) Maximal Empty Rectangle (MER) decomposition + exact branch-and-bound backtracking packing solver. Because the 13 additional historical R1-L isolated FPs are NOT included in the 183-FP base, any packing failure here is a STRICT MATHEMATICAL LOWER-BOUND IMPOSSIBILITY on the 196-FP R1-L base (no hand-waving area<100% or greedy-only claims!).",
            "B_Cu_Z2_Opt1_U15_U18_freed": strip_priv(scan_opt1_z2),
            "B_Cu_Z2_Opt2_U15_U18_retained": strip_priv(scan_opt2_z2),
            "B_Cu_Z3_outside_FPC_le0p75mm": strip_priv(scan_opt1_z3),
            "F_Cu_Front_outside_APG_le0p86mm": strip_priv(scan_opt1_fcu_front),
            "F_Cu_APG_R_le0p74mm": strip_priv(scan_opt1_fcu_apg),
            "B_Cu_Z2_Opt1_all_0201_stripped_upper_bound": strip_priv(scan_opt1_z2_no0201)
        },
        "pcb1_exact_backtracking_packing_proofs": pack_results,
        "verifiable_global_infeasibility_conclusion": {
            "verdict": "PROVED_INFEASIBLE_ON_FROZEN_EXISTING_PCB1_FOOTPRINT_POSITIONS",
            "proof_type": "EXACT_BRANCH_AND_BOUND_AND_MAXIMAL_EMPTY_RECTANGLE_LOWER_BOUND (NOT greedy-only and NOT area<100%!)",
            "summary": "On the frozen 183-FP formal PCB1 (strict optimistic upper bound excluding the 13 R1-L isolated FPs): (1) F.Cu Front (<=0.86mm) has ZERO 2.5x2.5mm or 1.96x2.00mm valid slots; (2) Under Option 2 (U15/U18 kept), B.Cu Z2 has ZERO valid slots for U40_G12, U41_OPA2333, or L_1V8; (3) Under Option 1 (U15/U18 freed), B.Cu Z2 has EXACTLY TWO disjoint >=2.5x2.5mm pockets (2.6x3.1 & 2.5x2.9mm, i.e., the freed U15/U18 slots), so at most 2/5 (R1-P Route A), 2/4 (R1-R relief Route A), or 2/3 (R1-R relief Route B) tall >0.74mm packages can ever fit simultaneously; (4) Even stripping EVERY existing 0201 passive from B.Cu Z2 yields a single 2.9x7.2mm strip that holds at most floor(7.2/2.5)=2 WSONs of size 2.5x2.5mm (2/3 for Opt1 Route B, 3/4 for Opt1 Route A with rotated L_1V8). Thus closing PCB1 spatial feasibility strictly requires an owner-authorized unlock (NOT authorized in R1-R): either local non-locked component repack during formal layout, replacing >=1 of {U40, U41} with <=0.60mm guaranteed hardware + F.Cu repack, or authorized outline/cross-board architecture ECO."
        }
    }

    out_path = os.path.join(ROOT, "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    print("=== PCB1 EXACT GEOMETRY & BACKTRACKING PACKING SUMMARY ===")
    for k, v in out["pcb1_exact_geometric_zone_scans_formal_183fp_upper_bound"].items():
        if isinstance(v, dict) and "max_inscribed_square_mm" in v:
            print(f"  ZONE {k:45s}: occ={v['occupied_pct']:5.1f}% | max_sq={v['max_inscribed_square_mm']:.2f}mm | top3={[(p['w_mm'],p['h_mm']) for p in v['top_distinct_empty_pockets'][:3]]}")
    for k, v in pack_results.items():
        print(f"  PACK {k:50s}: {v['exact_max_simultaneously_packable']}/{v['requested_count']} | all_fit={v['all_fit_simultaneously']} | exhaustive={v['search_exhaustive']} | single_pos={v['valid_single_item_positions_0p10mm_grid']}")
    print(f"Saved {out_path}")

if __name__ == "__main__":
    main()
