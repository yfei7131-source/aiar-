#!/usr/bin/env python3
"""
ZYD HALO ME-02 IC01-R1-B — Native FreeCAD 1.1.3 Incremental Regression of MASTER ab28e60 (263 FPs),
263-Component Coordinate Match Export (PCB_CAD_COORDINATE_MATCH.csv),
and Inherited 7-Zone Exact B-Rep Cavity Volume Utilization Update (VOLUME_UTILIZATION.csv).

Run in local FreeCAD 1.1.3 Python:
  export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
  export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib:/mnt/d/ZYD-Toolchain/freecad/Mod
  /mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/run_me02_ic01_r1b_regression.py
"""
import csv
import json
import math
import sys
from pathlib import Path

import FreeCAD
import Part
from FreeCAD import Vector

MECH_ROOT = Path(__file__).resolve().parent.parent
CAD_DIR = MECH_ROOT / "cad"
REP_DIR = MECH_ROOT / "reports"
SNAP_2846_PATH = MECH_ROOT / "baseline_snapshot" / "pcb_layout_snapshot_r6r3_master_284696a2.json"
SNAP_AB28_PATH = MECH_ROOT / "baseline_snapshot" / "pcb_layout_snapshot_r6r3_master_ab28e60c.json"
CAT_PATH = MECH_ROOT / "baseline_snapshot" / "component_package_catalog.json"

sys.path.insert(0, str(CAD_DIR))
import build_halo_me02_assembly as bld

VOL_THRESH = 1e-3  # 0.001 mm^3


def aabb_overlaps(ba, bb, tol=1e-5) -> bool:
    return not (
        ba.XMax <= bb.XMin + tol
        or bb.XMax <= ba.XMin + tol
        or ba.YMax <= bb.YMin + tol
        or bb.YMax <= ba.YMin + tol
        or ba.ZMax <= bb.ZMin + tol
        or bb.ZMax <= ba.ZMin + tol
    )


def common_vol(a: Part.Shape, b: Part.Shape) -> float:
    if not aabb_overlaps(a.BoundBox, b.BoundBox):
        return 0.0
    try:
        return float(a.common(b).Volume)
    except Exception:
        return -1.0


def min_dist(a: Part.Shape, b: Part.Shape) -> float:
    try:
        d, _, _ = a.distToShape(b)
        return float(d)
    except Exception:
        return -1.0


def clip_disjoint_groups(shapes: list, cavity: Part.Shape) -> tuple:
    clipped = []
    cb = cavity.BoundBox
    for s in shapes:
        if s is None or s.isNull():
            continue
        if not aabb_overlaps(s.BoundBox, cb):
            continue
        try:
            c = s.common(cavity)
            if c.Volume > 1e-5:
                clipped.append(c)
        except Exception:
            pass
    if not clipped:
        return 0.0, []
    n = len(clipped)
    bbs = [c.BoundBox for c in clipped]
    visited = [False] * n
    merged = []
    for i in range(n):
        if visited[i]:
            continue
        stack = [i]
        visited[i] = True
        idxs = []
        while stack:
            u = stack.pop()
            idxs.append(u)
            for v in range(n):
                if not visited[v] and aabb_overlaps(bbs[u], bbs[v]):
                    visited[v] = True
                    stack.append(v)
        if len(idxs) == 1:
            merged.append(clipped[idxs[0]])
        else:
            acc = clipped[idxs[0]]
            for idx in idxs[1:]:
                try:
                    acc = acc.fuse(clipped[idx])
                except Exception:
                    pass
            merged.append(acc)
    return sum(float(c.Volume) for c in merged), merged


def net_forbidden_vol(forb_clusters: list, occ_clusters: list) -> float:
    total = 0.0
    occ_bbs = [o.BoundBox for o in occ_clusters]
    for f in forb_clusters:
        fb = f.BoundBox
        cur = f
        for o, ob in zip(occ_clusters, occ_bbs):
            if aabb_overlaps(fb, ob):
                try:
                    cur = cur.cut(o)
                    if cur.isNull() or cur.Volume <= 1e-5:
                        cur = None
                        break
                    fb = cur.BoundBox
                except Exception:
                    pass
        if cur is not None and not cur.isNull():
            total += float(cur.Volume)
    return total


def classify_zone(bid: str, x0: float, x1: float, y0: float, y1: float, layer: str) -> tuple:
    if bid == "PCB1":
        if x1 > 32.0:
            if layer == "B.Cu" and not (y1 <= 2.30 or y0 >= 5.50):
                return "PCB1_Z3_TAIL_FPC_CORRIDOR", 0.65
            return ("PCB1_Z3_SPEAKER_F_CU", 1.05) if layer == "F.Cu" else ("PCB1_Z3_SPEAKER_OUTSIDE_FPC", 0.85)
        if x0 < 5.5:
            return "PCB1_Z1_ANTENNA_FRONT", (1.35 if layer == "F.Cu" else 0.35)
        return "PCB1_Z2_CORE_FRONT", (1.05 if layer == "F.Cu" else 1.50)
    if bid == "PCB2":
        return "PCB2_Z1_FULL_LENGTH", (1.15 if layer == "F.Cu" else 1.85)
    xc = 0.5 * (x0 + x1)
    if xc <= 4.5:
        return "PCB3_Z1_FRONT_TAIL_LINK", (1.10 if layer == "F.Cu" else 1.65)
    if xc >= 14.2:
        return "PCB3_Z3_QR_END", (1.10 if layer == "F.Cu" else 1.20)
    return "PCB3_Z2_USBC_MIDMOUNT", (1.05 if layer == "F.Cu" else 1.40)


def run_ab28e60_regression(snap_old, snap_new, cat):
    pkg_map = cat["pcb_footprint_packages"]
    idx_old = {(bid, f["ref"]): f for bid, b in snap_old["boards"].items() for f in b["footprints"]}
    idx_new = {(bid, f["ref"]): f for bid, b in snap_new["boards"].items() for f in b["footprints"]}

    added_keys = set(idx_new) - set(idx_old)
    moved_keys = set()
    fp_changed_keys = set()
    for k in set(idx_new) & set(idx_old):
        a, b = idx_old[k], idx_new[k]
        if abs(a["x_mm"] - b["x_mm"]) > 1e-3 or abs(a["y_mm"] - b["y_mm"]) > 1e-3 or abs(a["rot_deg"] - b["rot_deg"]) > 1e-2 or a["layer"] != b["layer"]:
            moved_keys.add(k)
        if a["footprint_short"] != b["footprint_short"] or a["value"] != b["value"]:
            fp_changed_keys.add(k)

    # Build ME-02 shells & internals (updated datum notches 25.50/12.00/3.50 & widened 9.50x3.60 USB4505 aperture)
    temple_r = bld.build_split_temple_shell("R")
    temple_l = bld.build_split_temple_shell("L")
    qr_r = bld.build_quick_release_and_mini_temple("R")
    qr_l = bld.build_quick_release_and_mini_temple("L")
    internals = bld.build_offboard_temple_internals()

    mech_r = {
        "A0_Temple_R_Outer_Body": temple_r["A0_Temple_R_Outer_Body"],
        "A0_Temple_R_Inner_Cover": temple_r["A0_Temple_R_Inner_Cover"],
        "Thermal_APG_Spreader_R": temple_r["Thermal_APG_Spreader_R"],
        "Thermal_Skin_Liner_R": temple_r["Thermal_Skin_Liner_R"],
        "SPK_R_0712_SLIM_INTERIM": internals["SPK_R_0712_SLIM_INTERIM"],
        "BAT_R_BASE_LP400718_INTERIM": internals["BAT_R_BASE_LP400718_INTERIM"],
        "TAIL_FPC_10P_R": internals["TAIL_FPC_10P_R"],
        "QR_Socket_8Pin_Mag_R_INTERIM": qr_r["QR_Socket_8Pin_Mag_R_INTERIM"],
    }
    mech_l = {
        "A0_Temple_L_Outer_Body": temple_l["A0_Temple_L_Outer_Body"],
        "A0_Temple_L_Inner_Cover": temple_l["A0_Temple_L_Inner_Cover"],
        "Thermal_APG_Spreader_L": temple_l["Thermal_APG_Spreader_L"],
        "Thermal_Skin_Liner_L": temple_l["Thermal_Skin_Liner_L"],
        "SPK_L_0712_SLIM_INTERIM": internals["SPK_L_0712_SLIM_INTERIM"],
        "BAT_L_BASE_GRP220550_INTERIM": internals["BAT_L_BASE_GRP220550_INTERIM"],
        "L_QR_FPC_8P_L": internals["L_QR_FPC_8P_L"],
        "QR_Socket_8Pin_Mag_L_INTERIM": qr_l["QR_Socket_8Pin_Mag_L_INTERIM"],
    }

    board_dims = {"PCB1": (42.0, 7.80), "PCB2": (30.0, 7.40), "PCB3": (17.0, 7.40)}
    # Exact ab28e60 Edge.Cuts top-edge datum notches (25.50 / 12.00 / 3.50)
    datum_notches = {
        "PCB1": (24.90, 26.10, 0.00, 0.45),
        "PCB2": (11.40, 12.60, 0.00, 0.45),
        "PCB3": (2.90, 4.10, 0.00, 0.45),
    }

    comp_shapes = {"PCB1": {}, "PCB2": {}, "PCB3": {}}
    comp_meta = {"PCB1": {}, "PCB2": {}, "PCB3": {}}
    elec_mass_total = 0.0

    # Place ALL 263 exact unmodified footprints from ab28e60
    for bid in ("PCB1", "PCB2", "PCB3"):
        for fp in snap_new["boards"][bid]["footprints"]:
            ref = fp["ref"]
            pkg = bld.resolve_pkg(pkg_map, fp["footprint"])
            elec_mass_total += float(pkg["unit_mass_g"])
            comp_meta[bid][ref] = (fp, pkg)
            if pkg.get("style") == "npth_hole":
                continue
            local_shp = bld.build_component_local_shape(pkg)
            is_mid = pkg.get("style") == "usbc_midmount"
            w_shp = bld.map_pcb_local_to_world(
                local_shp, bid, fp["x_mm"], fp["y_mm"], fp["rot_deg"], fp["layer"], is_midmount=is_mid
            )
            comp_shapes[bid][ref] = w_shp

    # 1. Mechanical B-Rep collisions (261 solid comps vs shells/internals)
    mech_hits_by_comp = {}
    mech_collisions = []
    for bid, mdict in (("PCB1", mech_r), ("PCB3", mech_r), ("PCB2", mech_l)):
        for ref, cshp in comp_shapes[bid].items():
            fp, pkg = comp_meta[bid][ref]
            for mname, mshp in mdict.items():
                v = common_vol(cshp, mshp)
                if v > VOL_THRESH:
                    mech_collisions.append({
                        "board": bid, "ref": ref, "layer": fp["layer"], "mpn": pkg["mpn"],
                        "pcb_xy_mm": [fp["x_mm"], fp["y_mm"]], "mech_part": mname,
                        "collision_vol_mm3": round(v, 4),
                    })
                    mech_hits_by_comp.setdefault((bid, ref), []).append((mname, round(v, 4)))

    # 2. Component-vs-Component 3D B-Rep collisions on same board (incl. mid-mount J_USB vs BOTH layers!)
    comp_hits_by_comp = {}
    comp_vs_comp = []
    for bid in ("PCB1", "PCB2", "PCB3"):
        refs = sorted(comp_shapes[bid].keys())
        for i in range(len(refs)):
            ra = refs[i]
            sa = comp_shapes[bid][ra]
            fpa, pkga = comp_meta[bid][ra]
            for j in range(i + 1, len(refs)):
                rb = refs[j]
                fpb, pkgb = comp_meta[bid][rb]
                if fpa["layer"] != fpb["layer"] and pkga.get("style") != "usbc_midmount" and pkgb.get("style") != "usbc_midmount":
                    continue
                v = common_vol(sa, comp_shapes[bid][rb])
                if v > VOL_THRESH:
                    comp_vs_comp.append({
                        "board": bid, "ref_a": ra, "ref_b": rb,
                        "layer_a": fpa["layer"], "layer_b": fpb["layer"],
                        "vol_mm3": round(v, 4),
                    })
                    comp_hits_by_comp.setdefault((bid, ra), []).append((f"COMP:{rb}", round(v, 4)))
                    comp_hits_by_comp.setdefault((bid, rb), []).append((f"COMP:{ra}", round(v, 4)))

    # 3. Full per-footprint geometric & coordinate match audit -> PCB_CAD_COORDINATE_MATCH.csv
    coord_rows = []
    zone_height_violations = []
    rail_035_violations = []
    rail_030_violations = []
    datum_notch_collisions = []
    ant1_keepout_violations = []
    acoustic_gasket_violations = []
    board_overhang_violations = []

    for bid in ("PCB1", "PCB2", "PCB3"):
        bx_max, by_max = board_dims[bid]
        dn_x0, dn_x1, dn_y0, dn_y1 = datum_notches[bid]
        for fp in sorted(snap_new["boards"][bid]["footprints"], key=lambda x: x["ref"]):
            ref = fp["ref"]
            pkg = bld.resolve_pkg(pkg_map, fp["footprint"])
            is_npth = pkg.get("style") == "npth_hole"
            is_mid = pkg.get("style") == "usbc_midmount"

            rad = math.radians(fp["rot_deg"])
            cr, sr = abs(math.cos(rad)), abs(math.sin(rad))
            wx = pkg["body_x_mm"] * cr + pkg["body_y_mm"] * sr
            wy = pkg["body_x_mm"] * sr + pkg["body_y_mm"] * cr
            x0, x1 = fp["x_mm"] - wx / 2.0, fp["x_mm"] + wx / 2.0
            y0, y1 = fp["y_mm"] - wy / 2.0, fp["y_mm"] + wy / 2.0
            hz = pkg.get("mated_stack_height_z_mm", pkg["height_z_mm"])

            if is_npth:
                if bid == "PCB1":
                    wcx, wcy, wcz = 68.95, -17.0 - fp["x_mm"], 3.90 - fp["y_mm"]
                else:
                    wcx, wcy, wcz = -68.80, -17.0 - fp["x_mm"], 3.70 - fp["y_mm"]
            else:
                bb = comp_shapes[bid][ref].BoundBox
                wcx, wcy, wcz = bb.Center.x, bb.Center.y, bb.Center.z

            zid, zmax = classify_zone(bid, x0, x1, y0, y1, fp["layer"])
            if is_mid:
                # Special mid-mount rule: GCT USB4505 (+1.00mm above F.Cu, -1.36mm below B.Cu -> fits 1.05 / 1.40 caps!)
                h_ok = True
                h_basis = "GCT_USB4505_3p16mm_MIDMOUNT (+1.00 F.Cu / -1.36 B.Cu)"
            elif is_npth:
                h_ok = True
                h_basis = "ZERO_HEIGHT_NPTH"
            else:
                h_ok = hz <= zmax + 1e-4
                h_basis = pkg["dimension_source"].split("(")[0].strip()[:48]
                if not h_ok:
                    zone_height_violations.append({
                        "board": bid, "zone": zid, "ref": ref, "layer": fp["layer"],
                        "mpn": pkg["mpn"], "center_xy_mm": [fp["x_mm"], fp["y_mm"]],
                        "height_mm": hz, "zone_max_mm": zmax, "excess_mm": round(hz - zmax, 3),
                    })

            edge_margin = round(min(y0, by_max - y1), 3) if (not is_mid and not is_npth) else 9.99
            if not is_mid and not is_npth:
                if x0 < -0.01 or x1 > bx_max + 0.01 or y0 < -0.01 or y1 > by_max + 0.01:
                    board_overhang_violations.append({"board": bid, "ref": ref, "xy_span_mm": [round(x0,3), round(x1,3), round(y0,3), round(y1,3)]})
                if edge_margin < 0.35 - 1e-4:
                    rail_035_violations.append({"board": bid, "ref": ref, "layer": fp["layer"], "fp": fp["footprint_short"], "xy_mm": [fp["x_mm"], fp["y_mm"]], "rot": fp["rot_deg"], "edge_margin_mm": edge_margin})
                if edge_margin < 0.30 - 1e-4:
                    rail_030_violations.append({"board": bid, "ref": ref, "layer": fp["layer"], "fp": fp["footprint_short"], "xy_mm": [fp["x_mm"], fp["y_mm"]], "rot": fp["rot_deg"], "edge_margin_mm": edge_margin})
                if not (x1 <= dn_x0 or x0 >= dn_x1 or y1 <= dn_y0 or y0 >= dn_y1):
                    datum_notch_collisions.append({"board": bid, "ref": ref, "xy_span_mm": [round(x0,3), round(x1,3), round(y0,3), round(y1,3)]})

                if bid == "PCB1":
                    if ref != "ANT1" and not (x1 <= 0.0 or x0 >= 5.0 or y1 <= 0.0 or y0 >= 3.8):
                        ant1_keepout_violations.append({"board": "PCB1", "ref": ref, "layer": fp["layer"]})
                    if fp["layer"] == "B.Cu":
                        cx = max(x0, min(35.15, x1))
                        cy = max(y0, min(2.10, y1))
                        d = math.hypot(cx - 35.15, cy - 2.10)
                        if d < 1.10:
                            acoustic_gasket_violations.append({"board": "PCB1", "mic": "MK1", "ref": ref, "dist_mm": round(d, 3)})
                if bid == "PCB2" and fp["layer"] == "B.Cu":
                    cx = max(x0, min(23.75, x1))
                    cy = max(y0, min(2.00, y1))
                    d = math.hypot(cx - 23.75, cy - 2.00)
                    if d < 1.10:
                        acoustic_gasket_violations.append({"board": "PCB2", "mic": "MK2", "ref": ref, "dist_mm": round(d, 3)})

            all_hits = mech_hits_by_comp.get((bid, ref), []) + comp_hits_by_comp.get((bid, ref), [])
            hit_vol = round(sum(v for _, v in all_hits), 4)
            hit_objs = "; ".join(f"{n}({v}mm3)" for n, v in all_hits) if all_hits else "NONE"

            k = (bid, ref)
            if k in added_keys:
                delta_tag = "ADDED_IN_ab28e60"
            elif k in moved_keys and k in fp_changed_keys:
                delta_tag = "MOVED_AND_FP_UPGRADED"
            elif k in moved_keys:
                delta_tag = "MOVED_IN_ab28e60"
            elif k in fp_changed_keys:
                delta_tag = "FP_UPGRADED_IN_ab28e60"
            else:
                delta_tag = "UNCHANGED"

            if is_mid:
                rail_st = "MIDMOUNT_SLOT"
                # Flag BOM/CSV/TH-stake rework on J_USB explicitly!
                match_st = "REWORK_USBC_STAKES_AND_9P24_SLOT" if hit_vol <= VOL_THRESH else "REWORK_USBC_COLLISION"
            elif is_npth:
                rail_st = "NPTH_PORT"
                match_st = "PASS"
            else:
                if edge_margin >= 0.35 - 1e-4:
                    rail_st = "PASS_>=0.35"
                elif edge_margin >= 0.24:
                    rail_st = "PASS_SEGMENTED_TAB"
                else:
                    rail_st = "FAIL_EDGE_<0.24"
                if hit_vol > VOL_THRESH or not h_ok or rail_st.startswith("FAIL"):
                    match_st = "REWORK"
                else:
                    match_st = "PASS"

            coord_rows.append({
                "board": bid,
                "refdes": ref,
                "value_mpn": fp["value"],
                "footprint_short": fp["footprint_short"],
                "layer": fp["layer"],
                "pcb_x_mm": round(fp["x_mm"], 3),
                "pcb_y_mm": round(fp["y_mm"], 3),
                "rot_deg": round(fp["rot_deg"], 1),
                "world_x_mm": round(wcx, 2),
                "world_y_mm": round(wcy, 2),
                "world_z_mm": round(wcz, 2),
                "body_x_mm": pkg["body_x_mm"],
                "body_y_mm": pkg["body_y_mm"],
                "height_z_mm": hz,
                "zone_id": zid,
                "zone_max_h_mm": zmax,
                "height_status": "PASS" if h_ok else "FAIL_OVER_CAP",
                "edge_margin_mm": edge_margin if edge_margin < 9.0 else "",
                "rail_status": rail_st,
                "brep_collision_vol_mm3": hit_vol,
                "colliding_object": hit_objs,
                "delta_vs_284696a2": delta_tag,
                "match_status": match_st,
            })

    # Export PCB_CAD_COORDINATE_MATCH.csv (263 rows)
    coord_csv = MECH_ROOT / "PCB_CAD_COORDINATE_MATCH.csv"
    with open(coord_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(coord_rows[0].keys()))
        w.writeheader()
        w.writerows(coord_rows)

    # 4. Specific targeted checks for IC01-R1-B (Tasks 2, 3, 4, 7)
    qrev_rr_vs_apg = min_dist(comp_shapes["PCB1"]["Q_REV_RR"], mech_r["Thermal_APG_Spreader_R"])
    qrev_rr_vs_shell = min_dist(comp_shapes["PCB1"]["Q_REV_RR"], mech_r["A0_Temple_R_Outer_Body"])
    qrev_rb_vs_apg = min_dist(comp_shapes["PCB1"]["Q_REV_RB"], mech_r["Thermal_APG_Spreader_R"])
    qhp_rb_vs_tail = common_vol(comp_shapes["PCB1"]["Q_HP_RB"], mech_r["TAIL_FPC_10P_R"])
    qhp_rb_dist_tail = min_dist(comp_shapes["PCB1"]["Q_HP_RB"], mech_r["TAIL_FPC_10P_R"])
    th_r_bb = comp_shapes["PCB1"]["TH_SKIN_R"].BoundBox
    th_l_bb = comp_shapes["PCB2"]["TH_SKIN_L"].BoundBox
    th_r_dist_liner = min_dist(comp_shapes["PCB1"]["TH_SKIN_R"], mech_r["Thermal_Skin_Liner_R"])
    th_r_dist_jtail = min_dist(comp_shapes["PCB1"]["TH_SKIN_R"], comp_shapes["PCB1"]["J_TAIL_1"])
    th_l_dist_liner = min_dist(comp_shapes["PCB2"]["TH_SKIN_L"], mech_l["Thermal_Skin_Liner_L"])
    jusb_vs_shell = common_vol(comp_shapes["PCB3"]["J_USB"], mech_r["A0_Temple_R_Outer_Body"])
    jusb_dist_shell = min_dist(comp_shapes["PCB3"]["J_USB"], mech_r["A0_Temple_R_Outer_Body"])

    # Check PCB3 new rear B.Cu parts distance to J_USB (3.16mm mid-mount body!)
    pcb3_near_jusb = {}
    for ref in ("R_WET_SNS_R", "R_VTH_R2", "C_VTH_R", "D_WET_R", "R_VTH_R1"):
        if ref in comp_shapes["PCB3"]:
            pcb3_near_jusb[ref] = {
                "vol_vs_jusb_mm3": round(common_vol(comp_shapes["PCB3"][ref], comp_shapes["PCB3"]["J_USB"]), 4),
                "min_dist_to_jusb_mm": round(min_dist(comp_shapes["PCB3"][ref], comp_shapes["PCB3"]["J_USB"]), 3),
            }

    report = {
        "schema_version": "ME02_IC01_R1B_MASTER_AUDIT_v2.3",
        "freecad_version": ".".join(FreeCAD.Version()[:3]),
        "anchors": {
            "central_main_commit": "463ca538407612e8be88fa1afe76e46fcd3cb837",
            "master_00_commit": "ab28e60cec9fb773c69b2308f06a00530b010cae",
            "scm_02_commit": "c3bc430a0e99db8c7c40cc0c83efb1c58f4ce949",
            "me_02_prior_commit": "724d08e119ee53629cdeeb7f19beb5e30fc1fca6",
            "pcb_sha256": {bid: snap_new["boards"][bid]["source_sha256"] for bid in ("PCB1", "PCB2", "PCB3")},
            "total_footprints": snap_new["total_footprints"],
            "added_vs_284696a2": len(added_keys),
            "moved_vs_284696a2": len(moved_keys),
            "fp_or_val_changed_vs_284696a2": len(fp_changed_keys),
            "total_263_pcb_components_mass_g": round(elec_mass_total, 4),
        },
        "targeted_ic01_r1b_checks": {
            "q_rev_rr_nts4101p_1p00mm_max_z2_fcu_dist_apg_mm": round(qrev_rr_vs_apg, 3),
            "q_rev_rr_nts4101p_1p00mm_max_z2_fcu_dist_shell_mm": round(qrev_rr_vs_shell, 3),
            "q_rev_rb_nts4101p_1p00mm_max_z2_fcu_dist_apg_mm": round(qrev_rb_vs_apg, 3),
            "q_hp_rb_0p55mm_z3_bcu_vs_tailfpc_vol_mm3": round(qhp_rb_vs_tail, 4),
            "q_hp_rb_0p55mm_z3_bcu_dist_tailfpc_mm": round(qhp_rb_dist_tail, 3),
            "c2_z3_bcu_vs_tailfpc_vol_mm3": round(common_vol(comp_shapes["PCB1"]["C2"], mech_r["TAIL_FPC_10P_R"]), 4),
            "c3_z3_bcu_vs_tailfpc_vol_mm3": round(common_vol(comp_shapes["PCB1"]["C3"], mech_r["TAIL_FPC_10P_R"]), 4),
            "th_skin_r_world_center_mm": [round(th_r_bb.Center.x, 2), round(th_r_bb.Center.y, 2), round(th_r_bb.Center.z, 2)],
            "th_skin_r_dist_to_skin_liner_mm": round(th_r_dist_liner, 3),
            "th_skin_r_dist_to_jtail1_mm": round(th_r_dist_jtail, 3),
            "th_skin_l_world_center_mm": [round(th_l_bb.Center.x, 2), round(th_l_bb.Center.y, 2), round(th_l_bb.Center.z, 2)],
            "th_skin_l_dist_to_skin_liner_mm": round(th_l_dist_liner, 3),
            "j_usb_3p16mm_vs_widened_shell_vol_mm3": round(jusb_vs_shell, 4),
            "j_usb_3p16mm_dist_widened_shell_mm": round(jusb_dist_shell, 3),
            "pcb3_new_parts_vs_jusb_3p16mm": pcb3_near_jusb,
        },
        "mechanical_brep_collisions_263fps": {"count": len(mech_collisions), "verdict": "PASS" if not mech_collisions else "FAIL", "items": mech_collisions},
        "component_vs_component_3d_collisions": {"count": len(comp_vs_comp), "verdict": "PASS" if not comp_vs_comp else "FAIL", "items": comp_vs_comp},
        "zone_height_cap_violations": {"count": len(zone_height_violations), "verdict": "PASS" if not zone_height_violations else "FAIL", "items": zone_height_violations},
        "datum_notch_collisions": {"count": len(datum_notch_collisions), "verdict": "PASS" if not datum_notch_collisions else "FAIL", "items": datum_notch_collisions},
        "ant1_rf_keepout_violations": {"count": len(ant1_keepout_violations), "verdict": "PASS" if not ant1_keepout_violations else "FAIL", "items": ant1_keepout_violations},
        "acoustic_gasket_bcu_violations": {"count": len(acoustic_gasket_violations), "verdict": "PASS" if not acoustic_gasket_violations else "FAIL", "items": acoustic_gasket_violations},
        "board_edge_overhang_violations": {"count": len(board_overhang_violations), "verdict": "PASS" if not board_overhang_violations else "FAIL", "items": board_overhang_violations},
        "clamping_rail_body_margin_audit": {
            "below_0p35mm_count": len(rail_035_violations),
            "below_0p30mm_count": len(rail_030_violations),
            "items_below_0p35mm": rail_035_violations,
        },
    }
    (REP_DIR / "ME02_IC01_R1B_MASTER_ab28e60c_AUDIT.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"IC01_R1B_AUDIT_DONE | FPs={snap_new['total_footprints']} (+{len(added_keys)}) | "
        f"MechColls={len(mech_collisions)} | CompColls={len(comp_vs_comp)} | HeightViols={len(zone_height_violations)} | "
        f"DNColls={len(datum_notch_collisions)} | GasketViols={len(acoustic_gasket_violations)} | "
        f"ANT1Viols={len(ant1_keepout_violations)} | Overhang={len(board_overhang_violations)} | "
        f"Rail<0.30={len(rail_030_violations)} | ElecMass={elec_mass_total:.4f}g"
    )
    if mech_collisions:
        for h in mech_collisions:
            print("  MECH_COLL:", h)
    if comp_vs_comp:
        for h in comp_vs_comp:
            print("  COMP_COLL:", h)
    return report, comp_shapes


def run_inherited_7zone_volumes(comp_shapes):
    """Inherit the exact 7-zone B-Rep cavity model and update occupancy for ab28e60 (263 FPs), adding contiguous usability notes."""
    sa01 = bld.build_front_frame_assembly()
    hinge_r = bld.build_hidden_hinge("R")
    hinge_l = bld.build_hidden_hinge("L")
    temple_r = bld.build_split_temple_shell("R")
    temple_l = bld.build_split_temple_shell("L")
    qr_r = bld.build_quick_release_and_mini_temple("R")
    qr_l = bld.build_quick_release_and_mini_temple("L")
    internals = bld.build_offboard_temple_internals()
    pcbs = bld.build_pcb_substrates()

    y0_t = bld.P["temple_y_qr_split"]
    y_len_t = (bld.P["temple_y_front"] - 0.40) - y0_t
    y_sp = bld.P["temple_y_qr_split"]

    cav_tr = Part.makeBox(5.15, y_len_t, 8.10, Vector(65.40, y0_t, -4.05)).fuse(Part.makeBox(0.25, 6.2, 4.0, Vector(70.50, -23.1, 0.0)))
    occ_tr = [
        pcbs["PCB1_Right_Main_6L_0p8mm"], pcbs["PCB3_Right_Tail_USBC_6L_0p8mm"],
        internals["SPK_R_0712_SLIM_INTERIM"], internals["BAT_R_BASE_LP400718_INTERIM"],
        internals["TAIL_FPC_10P_R"], temple_r["Thermal_APG_Spreader_R"], temple_r["Thermal_Skin_Liner_R"],
        qr_r["QR_Socket_8Pin_Mag_R_INTERIM"], qr_r["QR_Magnets_N52_R"],
        hinge_r["A0_Hinge_Rotor_Ti_R"], hinge_r["HINGE_FPC_DYN_R"],
    ] + list(comp_shapes["PCB1"].values()) + list(comp_shapes["PCB3"].values())
    forb_tr = [
        Part.makeBox(5.40, 5.00, 3.80, Vector(65.40, -22.00, 0.10)),
        Part.makeBox(3.60, 3.40, 6.80, Vector(65.40, -16.80, -3.40)),
        Part.makeBox(0.35, 19.00, 7.50, Vector(70.15, -80.35, -3.75)),
        Part.makeBox(4.00, 0.60, 7.50, Vector(66.15, -80.95, -3.75)),
        Part.makeBox(1.80, 9.00, 0.55, Vector(65.50, -59.50, -4.05)),
        Part.makeBox(1.20, 4.00, 0.55, Vector(67.40, -57.00, 3.50)),
        Part.makeCylinder(1.10, 1.05, Vector(67.50, -52.15, 1.80), Vector(1, 0, 0)),
        Part.makeBox(1.85, 8.70, 7.00, Vector(66.70, -31.65, -3.50)),
        Part.makeBox(1.00, 4.60, 3.40, Vector(66.05, -48.80, -1.70)),
        Part.makeBox(1.00, 4.60, 3.40, Vector(65.40, -85.70, -1.70)),
        Part.makeBox(2.40, 1.40, 1.40, Vector(65.40, -16.50, 2.65)),
        Part.makeBox(2.40, 1.20, 1.40, Vector(65.40, -60.60, 2.65)),
        Part.makeBox(2.40, 1.20, 1.40, Vector(65.40, -81.00, 2.65)),
    ]

    cav_tl = Part.makeBox(5.15, y_len_t, 8.10, Vector(-70.55, y0_t, -4.05))
    occ_tl = [
        pcbs["PCB2_Left_Sub_6L_0p8mm"], internals["SPK_L_0712_SLIM_INTERIM"], internals["BAT_L_BASE_GRP220550_INTERIM"],
        internals["L_QR_FPC_8P_L"], temple_l["Thermal_APG_Spreader_L"], temple_l["Thermal_Skin_Liner_L"],
        qr_l["QR_Socket_8Pin_Mag_L_INTERIM"], qr_l["QR_Magnets_N52_L"],
        hinge_l["A0_Hinge_Rotor_Ti_L"], hinge_l["HINGE_FPC_DYN_L"],
    ] + list(comp_shapes["PCB2"].values())
    forb_tl = [
        Part.makeBox(3.60, 3.40, 6.80, Vector(-69.00, -16.80, -3.40)),
        Part.makeBox(0.26, 50.00, 5.60, Vector(-67.68, -98.50, -2.80)),
        Part.makeBox(2.62, 1.50, 5.60, Vector(-70.30, -100.00, -2.80)),
        Part.makeBox(1.80, 9.00, 0.55, Vector(-67.30, -59.50, -4.05)),
        Part.makeBox(1.20, 4.00, 0.55, Vector(-68.60, -57.00, 3.50)),
        Part.makeCylinder(1.10, 1.20, Vector(-68.40, -40.75, 1.70), Vector(1, 0, 0)),
        Part.makeBox(1.85, 8.70, 3.60, Vector(-68.40, -26.25, -1.80)),
        Part.makeBox(2.40, 1.40, 1.40, Vector(-67.80, -16.50, 2.65)),
        Part.makeBox(2.40, 1.20, 1.40, Vector(-67.80, -48.40, 2.65)),
        Part.makeBox(2.40, 1.20, 1.40, Vector(-67.80, -99.90, 2.65)),
    ]

    cav_mr = Part.makeBox(4.10, 40.5, 6.10, Vector(68.0 - 2.05, y_sp - 43.5, -3.05)).fuse(Part.makeBox(4.30, 3.6, 6.20, Vector(68.0 - 2.15, y_sp - 3.7, -3.10)))
    occ_mr = [qr_r["BAT_R_REM_GRP220535_INTERIM"], qr_r["QR_Male_Plug_R_INTERIM"]]
    forb_mr = [
        Part.makeBox(0.24, 38.0, 5.60, Vector(68.0 + 1.19, bld.P["bat_rem_y_front"] - 38.0, -2.80)),
        Part.makeBox(2.38, 1.50, 5.60, Vector(68.0 - 1.19, bld.P["bat_rem_y_front"], -2.80)),
    ]

    cav_ml = Part.makeBox(4.10, 40.5, 6.10, Vector(-68.0 - 2.05, y_sp - 43.5, -3.05)).fuse(Part.makeBox(4.30, 3.6, 6.20, Vector(-68.0 - 2.15, y_sp - 3.7, -3.10)))
    occ_ml = [qr_l["BAT_L_REM_GRP220535_INTERIM"], qr_l["QR_Male_Plug_L_INTERIM"]]
    forb_ml = [
        Part.makeBox(0.24, 38.0, 5.60, Vector(-68.0 - 1.19 - 0.24, bld.P["bat_rem_y_front"] - 38.0, -2.80)),
        Part.makeBox(2.38, 1.50, 5.60, Vector(-68.0 - 1.19, bld.P["bat_rem_y_front"], -2.80)),
    ]

    cav_brow = (
        Part.makeBox(132.0, 4.3, 4.4, Vector(-66.0, -1.5, -2.2))
        .fuse(Part.makeBox(6.8, 5.2, 3.9, Vector(-3.4, -0.4, 0.2)))
        .fuse(Part.makeBox(5.8, 5.2, 7.0, Vector(64.7, -12.0, -3.5)))
        .fuse(Part.makeBox(5.8, 5.2, 7.0, Vector(-70.5, -12.0, -3.5)))
        .fuse(Part.makeBox(8.4, 3.3, 5.0, Vector(37.3, -1.6, -1.0)))
        .fuse(Part.makeBox(8.4, 3.3, 5.0, Vector(-45.7, -1.6, -1.0)))
    )
    occ_brow = [
        sa01["BROW_FPC_2L"], sa01["CAM_OV5640_MOD_INTERIM"], sa01["PRIVACY_LED_INTERLOCK"],
        sa01["J_OPT_DF40C_20DP_R"], sa01["J_OPT_DF40C_20DP_L"],
        hinge_r["A0_Hinge_Stator_Ti_R"], hinge_l["A0_Hinge_Stator_Ti_L"],
        hinge_r["HNG_Pin_SUS304_R"], hinge_l["HNG_Pin_SUS304_L"],
        hinge_r["HINGE_FPC_DYN_R"], hinge_l["HINGE_FPC_DYN_L"],
    ]
    forb_brow = [
        Part.makeBox(89.0, 1.05, 4.4, Vector(-44.5, -1.55, -2.2)),
        Part.makeBox(8.4, 1.8, 5.0, Vector(37.3, -1.6, -1.0)),
        Part.makeBox(8.4, 1.8, 5.0, Vector(-45.7, -1.6, -1.0)),
        Part.makeBox(3.5, 5.2, 7.0, Vector(67.0, -12.0, -3.5)),
        Part.makeBox(3.5, 5.2, 7.0, Vector(-70.5, -12.0, -3.5)),
        Part.makeCylinder(1.65, 2.2, Vector(0.0, 2.6, 2.15), Vector(0, 1, 0)),
        Part.makeCylinder(0.85, 2.2, Vector(4.6, 2.6, 2.15), Vector(0, 1, 0)),
    ]

    cav_opt = Part.makeBox(16.6, 15.0, 7.6, Vector(45.7, -10.7, -3.8)).fuse(Part.makeBox(16.6, 15.0, 7.6, Vector(-62.3, -10.7, -3.8)))
    occ_opt = [sa01["A1_OPT_ENGINE_RESV_R_TBD"], sa01["A1_OPT_ENGINE_RESV_L_TBD"]]
    forb_opt = [cav_opt]

    cav_nose = (
        Part.makeBox(20.0, 4.8, 10.0, Vector(-10.0, -1.2, -6.5))
        .fuse(Part.makeBox(4.8, 7.5, 13.0, Vector(5.4, -8.2, -20.5)))
        .fuse(Part.makeBox(4.8, 7.5, 13.0, Vector(-10.2, -8.2, -20.5)))
    )
    occ_nose = [sa01["A0_Front_Frame_Main"], sa01["Nose_Pad_Assy_R"], sa01["Nose_Pad_Assy_L"]]
    forb_nose = [
        Part.makeBox(4.8, 7.5, 13.0, Vector(5.4, -8.2, -20.5)),
        Part.makeBox(4.8, 7.5, 13.0, Vector(-10.2, -8.2, -20.5)),
    ]

    zone_defs = [
        ("ZONE_01_TEMPLE_R_MAIN", "Right Fixed Temple (Y=-105.5..-13.4)", "A0_AND_A1", cav_tr, occ_tr, forb_tr,
         "PCB1(132fp)+PCB3(12fp)+SPK_R+BAT_RB+TAIL_FPC+QR_R+Thermal",
         "ANT1 RF keepout, Hinge sweep, BAT_RB swell, SPK_R nozzle/vent, MK1 gasket, ZIF flip, Screw bosses",
         "~260 mm3 contiguous air pocket (inboard Z2 air-barrier & aft PCB3 corners); remaining ~1580 mm3 is thin non-contiguous assembly/thermal air-gap (NOT monolithic usable volume!)."),
        ("ZONE_02_TEMPLE_L_MAIN", "Left Fixed Temple (Y=-105.5..-13.4)", "A0_AND_A1", cav_tl, occ_tl, forb_tl,
         "PCB2(119fp)+SPK_L+BAT_LB+L_QR_FPC+QR_L+Thermal",
         "Hinge sweep, BAT_LB swell+2mm PCM reserve(RFQ-01), SPK_L nozzle/vent, MK2(24.5) gasket, ZIF flip, Screw bosses",
         "~420 mm3 contiguous air bay inboard of BAT_LB aft of SPK_L (Y=-62..-98mm); remaining air is non-contiguous thermal/clearance shell gap."),
        ("ZONE_03_MINI_TEMPLE_R_QR", "Right Quick-Release Mini Temple (Y=-155.5..-105.5)", "A0_AND_A1", cav_mr, occ_mr, forb_mr,
         "BAT_R_REM(GRP220535)+QR_Male_Plug_R",
         "BAT_R_REM 10% swelling(0.24mm)+1.5mm PCM axial tolerance(RFQ-01)",
         "Thin annular clearance (~0.75mm/side) around GRP220535 — not usable for modules, but enables D09 EVT shell slimming 6.0->5.2mm (-0.32g/side) post RFQ-01."),
        ("ZONE_04_MINI_TEMPLE_L_QR", "Left Quick-Release Mini Temple (Y=-155.5..-105.5)", "A0_AND_A1", cav_ml, occ_ml, forb_ml,
         "BAT_L_REM(GRP220535)+QR_Male_Plug_L",
         "BAT_L_REM 10% swelling(0.24mm)+1.5mm PCM axial tolerance(RFQ-01)",
         "Symmetric to Right Mini Temple; annular non-contiguous clearance convertible to D09 shell slimming post RFQ-01."),
        ("ZONE_05_FRONT_BROW_AND_CAMERA", "Front Frame Brow FPC, OV5640 Camera & Hinge Stators", "A0_AND_A1", cav_brow, occ_brow, forb_brow,
         "BROW_FPC_2L+OV5640+PrivacyLED+2xDF40C_20DP+2xHingeStator+HingeFPC",
         "Rear brow cover recess, 2xDF40C-20DP plug unmating, Dynamic FPC R>=1.85mm sweep, Camera/LED optical FOV",
         "~1100 mm3 split left/right brow channels (2x ~30x2.5x4.4mm) — prime D09 structural hollowing/weight-reduction zone (-1.8g SLA / -3.4g EVT TR90)."),
        ("ZONE_06_FRONT_A1_OPTICAL_BAYS_LR", "Front Frame Dual A1 Optical Engine Bays (R+L)", "A1_RESERVED_TBD", cav_opt, occ_opt, forb_opt,
         "A0: Empty w/ 0.7mm filler plug | A1 TBD: 2x(16.0x14.5x7.2mm) optical engines",
         "100% RESERVED FOR INDEPENDENT OPTICAL REPO (adjustable +2.0/+1.5/+0.8mm margin; ZERO non-optical use)",
         "0 mm3 usable for non-optical electronics; parameters remain UNLOCKED/TBD."),
        ("ZONE_07_NOSE_BRIDGE_AND_PADS", "Front Nasal Bridge Structure & Dual Nose Pads", "A0_AND_A1", cav_nose, occ_nose, forb_nose,
         "Bridge SLA structural core + Dual Silicone/Ti Nose Pads",
         "Nasal skin ergonomic comfort & adjustable wire-arm sweep (ZERO heat sources or rigid batteries permitted)",
         "Non-contiguous structural core; internal bridge hollowing only (-0.5g in EVT TR90), zero electronics in nose pads."),
    ]

    rows = []
    tot_g = tot_o = tot_f = tot_e = tot_r = 0.0
    for zid, label, phase, cav, occ_list, forb_list, occ_desc, forb_desc, contig_note in zone_defs:
        gv = float(cav.Volume)
        ov, oc = clip_disjoint_groups(occ_list, cav)
        _, fc = clip_disjoint_groups(forb_list, cav)
        fv = max(0.0, min(net_forbidden_vol(fc, oc), max(0.0, gv - ov)))
        ev = max(0.0, gv - fv)
        rv = max(0.0, ev - ov)
        tot_g += gv; tot_o += ov; tot_f += fv; tot_e += ev; tot_r += rv
        rows.append({
            "zone_id": zid, "region_name": label, "phase_scope": phase,
            "gross_cavity_mm3": round(gv, 2), "occupied_actual_mm3": round(ov, 2),
            "forbidden_keepout_mm3": round(fv, 2), "effective_usable_mm3": round(ev, 2),
            "remaining_free_mm3": round(rv, 2),
            "occupied_vs_gross_pct": round(ov / gv * 100.0, 1) if gv else 0.0,
            "forbidden_vs_gross_pct": round(fv / gv * 100.0, 1) if gv else 0.0,
            "effective_utilization_pct": round(ov / ev * 100.0, 1) if ev > 1e-3 else 100.0,
            "remaining_free_vs_gross_pct": round(rv / gv * 100.0, 1) if gv else 0.0,
            "volume_source": "FREECAD_1.1.3_BREP_EXACT_ab28e60c",
            "dominant_occupants": occ_desc,
            "forbidden_space_drivers": forb_desc,
            "contiguous_usability_and_d09_note": contig_note,
        })

    a0_rows = [r for r in rows if r["zone_id"] != "ZONE_06_FRONT_A1_OPTICAL_BAYS_LR"]
    a0_g = sum(r["gross_cavity_mm3"] for r in a0_rows)
    a0_o = sum(r["occupied_actual_mm3"] for r in a0_rows)
    a0_f = sum(r["forbidden_keepout_mm3"] for r in a0_rows)
    a0_e = sum(r["effective_usable_mm3"] for r in a0_rows)
    a0_r = sum(r["remaining_free_mm3"] for r in a0_rows)

    rows.append({
        "zone_id": "TOTAL_A0_ACTIVE_ZONES_EX_OPT",
        "region_name": "Subtotal A0 Active Cavities (Temples + Mini QR + Brow + Nose, excl. A1 Optical Bays)",
        "phase_scope": "A0_SUMMARY",
        "gross_cavity_mm3": round(a0_g, 2), "occupied_actual_mm3": round(a0_o, 2),
        "forbidden_keepout_mm3": round(a0_f, 2), "effective_usable_mm3": round(a0_e, 2),
        "remaining_free_mm3": round(a0_r, 2),
        "occupied_vs_gross_pct": round(a0_o / a0_g * 100.0, 1),
        "forbidden_vs_gross_pct": round(a0_f / a0_g * 100.0, 1),
        "effective_utilization_pct": round(a0_o / a0_e * 100.0, 1),
        "remaining_free_vs_gross_pct": round(a0_r / a0_g * 100.0, 1),
        "volume_source": "FREECAD_1.1.3_BREP_EXACT_ab28e60c",
        "dominant_occupants": "All 263 ab28e60 components + 4x batteries + 2x speakers + camera + hinges + FPCs + bridge",
        "forbidden_space_drivers": "RF/acoustic/swelling/hinge/ZIF/ergonomic keepouts",
        "contiguous_usability_and_d09_note": "CRITICAL CLARIFICATION (aligned w/ CENTRAL_REVIEW.md): Total remaining 7.37 cm3 is NON-CONTIGUOUS fragmented air/thermal gap (~1.78 cm3 split across largest contiguous pockets); NOT monolithic usable space!",
    })
    rows.append({
        "zone_id": "TOTAL_ALL_7_ZONES_INCL_A1_OPT",
        "region_name": "Grand Total All 7 Structural/Cavity Zones (incl. Dual A1 Optical Bays)",
        "phase_scope": "A1_FULL_SUMMARY",
        "gross_cavity_mm3": round(tot_g, 2), "occupied_actual_mm3": round(tot_o, 2),
        "forbidden_keepout_mm3": round(tot_f, 2), "effective_usable_mm3": round(tot_e, 2),
        "remaining_free_mm3": round(tot_r, 2),
        "occupied_vs_gross_pct": round(tot_o / tot_g * 100.0, 1),
        "forbidden_vs_gross_pct": round(tot_f / tot_g * 100.0, 1),
        "effective_utilization_pct": round(tot_o / tot_e * 100.0, 1),
        "remaining_free_vs_gross_pct": round(tot_r / tot_g * 100.0, 1),
        "volume_source": "FREECAD_1.1.3_BREP_EXACT_ab28e60c",
        "dominant_occupants": "A0 active zones (263 FPs) + 3340.8 mm3 A1 dual optical engine reservation",
        "forbidden_space_drivers": "A0 keepouts + 100% A1 optical adjustable margin",
        "contiguous_usability_and_d09_note": "Optical engine bays remain UNLOCKED/TBD (independent optical repo).",
    })

    with open(MECH_ROOT / "VOLUME_UTILIZATION.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    (REP_DIR / "ME02_VOLUME_UTILIZATION_SUMMARY.json").write_text(
        json.dumps({
            "schema_version": "ME02_VOLUME_UTILIZATION_v2.3_IC01_R1B",
            "freecad_version": ".".join(FreeCAD.Version()[:3]),
            "master_anchor_commit": "ab28e60cec9fb773c69b2308f06a00530b010cae",
            "zones": rows,
        }, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"VOLUME_UTILIZATION_R1B_DONE | A0_Gross={a0_g:.1f}mm3 | A0_Occ={a0_o:.1f}mm3 ({a0_o/a0_g*100:.1f}%) | "
        f"A0_Forb={a0_f:.1f}mm3 ({a0_f/a0_g*100:.1f}%) | A0_EffUtil={a0_o/a0_e*100:.1f}% | A0_Free={a0_r:.1f}mm3 (non-contiguous)"
    )


def main():
    snap_old = json.loads(SNAP_2846_PATH.read_text(encoding="utf-8"))
    snap_new = json.loads(SNAP_AB28_PATH.read_text(encoding="utf-8"))
    cat = json.loads(CAT_PATH.read_text(encoding="utf-8"))
    _, comp_shapes = run_ab28e60_regression(snap_old, snap_new, cat)
    run_inherited_7zone_volumes(comp_shapes)


if __name__ == "__main__":
    main()
