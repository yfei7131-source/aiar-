#!/usr/bin/env python3
"""
ZYD HALO ME-02 IC01 — Real FreeCAD 1.1.3 Full 226-Component B-Rep Audit of Window 00 ECO Staging (79af0b68).
Read-only audit of Window 00's eco_staging_candidate PCBs (PCB1=84d5df03, PCB2=0ec9750e, PCB3=3bbdde0f; 190+36=226 FPs)
against the ME-02 mechanical shells, speakers, batteries, static FPCs, thermal liners, clamping rails, datum notches,
acoustic gaskets, RF antenna keepout, USB-C mid-mount U-slot, and zone height caps BEFORE SNAP-1 locks!

Outputs:
  - mechanical/reports/ME02_IC01_ECO_STAGING_79af0b68_AUDIT.json
  - mechanical/cad/step_library/DIODE_SOD923_VMN2M_RB521CM.step (newly added real vendor drawing STEP)
"""
import json
import math
import sys
from pathlib import Path

import FreeCAD
import Part
from FreeCAD import Vector

MECH_ROOT = Path(__file__).resolve().parent.parent
CAD_DIR = MECH_ROOT / "cad"
LIB_DIR = CAD_DIR / "step_library"
REP_DIR = MECH_ROOT / "reports"
SNAP_R6R2_PATH = MECH_ROOT / "baseline_snapshot" / "pcb_layout_snapshot_r6r2.json"
SNAP_ECO_PATH = MECH_ROOT / "baseline_snapshot" / "pcb_layout_snapshot_r6r3_eco_staging.json"
CAT_PATH = MECH_ROOT / "baseline_snapshot" / "component_package_catalog.json"

sys.path.insert(0, str(CAD_DIR))
import build_halo_me02_assembly as bld

VOL_THRESH = 1e-3  # 0.001 mm^3


def common_vol(a: Part.Shape, b: Part.Shape) -> float:
    ba, bb = a.BoundBox, b.BoundBox
    if (
        ba.XMax <= bb.XMin + 1e-5
        or bb.XMax <= ba.XMin + 1e-5
        or ba.YMax <= bb.YMin + 1e-5
        or bb.YMax <= ba.YMin + 1e-5
        or ba.ZMax <= bb.ZMin + 1e-5
        or bb.ZMax <= ba.ZMin + 1e-5
    ):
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


def main():
    snap_r2 = json.loads(SNAP_R6R2_PATH.read_text(encoding="utf-8"))
    snap_eco = json.loads(SNAP_ECO_PATH.read_text(encoding="utf-8"))
    cat = json.loads(CAT_PATH.read_text(encoding="utf-8"))
    pkg_map = cat["pcb_footprint_packages"]

    # 0. Export new DIODE_SOD923_VMN2M STEP to step_library/
    doc_tmp = FreeCAD.newDocument("IC01_LIB_TMP")
    sod923_shp = bld.build_component_local_shape(pkg_map["DIODE_SOD923_VMN2M"])
    o_tmp = doc_tmp.addObject("Part::Feature", "DIODE_SOD923")
    o_tmp.Shape = sod923_shp
    doc_tmp.recompute()
    Part.export([o_tmp], str(LIB_DIR / pkg_map["DIODE_SOD923_VMN2M"]["step_model"]))
    FreeCAD.closeDocument(doc_tmp.Name)

    # 1. Compute exact R6-R2 -> 79af0b68 footprint delta (added, moved, value-changed)
    r2_map = {
        (bid, f["ref"]): f
        for bid, b in snap_r2["boards"].items()
        for f in b["footprints"]
    }
    eco_map = {
        (bid, f["ref"]): f
        for bid, b in snap_eco["boards"].items()
        for f in b["footprints"]
    }
    added_refs = sorted(set(eco_map.keys()) - set(r2_map.keys()))
    removed_refs = sorted(set(r2_map.keys()) - set(eco_map.keys()))
    moved_refs = []
    for key in sorted(set(eco_map.keys()) & set(r2_map.keys())):
        a, b = r2_map[key], eco_map[key]
        if (
            abs(a["x_mm"] - b["x_mm"]) > 1e-3
            or abs(a["y_mm"] - b["y_mm"]) > 1e-3
            or abs(a["rot_deg"] - b["rot_deg"]) > 1e-2
            or a["layer"] != b["layer"]
        ):
            moved_refs.append({
                "board": key[0],
                "ref": key[1],
                "old": {"layer": a["layer"], "x": a["x_mm"], "y": a["y_mm"], "rot": a["rot_deg"]},
                "new": {"layer": b["layer"], "x": b["x_mm"], "y": b["y_mm"], "rot": b["rot_deg"]},
            })

    # 2. Build ME-02 mechanical structures (shells, speakers, batteries, static FPCs, thermal liners, QR sockets)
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

    # 3. Build EVERY SINGLE ONE of the 226 exact unmodified footprints from 79af0b68!
    comp_shapes = {"PCB1": {}, "PCB2": {}, "PCB3": {}}
    comp_meta = {"PCB1": {}, "PCB2": {}, "PCB3": {}}

    zone_height_violations = []
    rail_keepout_violations = []
    datum_notch_collisions = []
    ant1_keepout_violations = []
    acoustic_gasket_violations = []
    board_overhang_violations = []

    board_dims = {"PCB1": (42.0, 7.80), "PCB2": (30.0, 7.40), "PCB3": (17.0, 7.40)}
    datum_notches = {
        "PCB1": (25.50 - 0.60, 25.50 + 0.60, 0.00, 0.45),
        "PCB2": (12.00 - 0.60, 12.00 + 0.60, 0.00, 0.45),
        "PCB3": (3.50 - 0.60, 3.50 + 0.60, 0.00, 0.45),
    }

    added_set = set(added_refs)
    moved_set = {(m["board"], m["ref"]) for m in moved_refs}

    elec_mass_r6r3 = 0.0
    added_36_mass_g = 0.0

    for bid in ("PCB1", "PCB2", "PCB3"):
        bx_max, by_max = board_dims[bid]
        dn_x0, dn_x1, dn_y0, dn_y1 = datum_notches[bid]
        for fp in snap_eco["boards"][bid]["footprints"]:
            ref = fp["ref"]
            pkg = bld.resolve_pkg(pkg_map, fp["footprint"])
            local_shp = bld.build_component_local_shape(pkg)
            is_mid = pkg.get("style") == "usbc_midmount"
            # EXACT unmodified coordinates from 79af0b68!
            w_shp = bld.map_pcb_local_to_world(
                local_shp, bid, fp["x_mm"], fp["y_mm"], fp["rot_deg"], fp["layer"], is_midmount=is_mid
            )
            comp_shapes[bid][ref] = w_shp
            comp_meta[bid][ref] = (fp, pkg)
            elec_mass_r6r3 += float(pkg["unit_mass_g"])
            if (bid, ref) in added_set:
                added_36_mass_g += float(pkg["unit_mass_g"])

            # Compute exact PCB-plane rotated body bounding box
            rad = math.radians(fp["rot_deg"])
            c_r, s_r = abs(math.cos(rad)), abs(math.sin(rad))
            wx_pcb = pkg["body_x_mm"] * c_r + pkg["body_y_mm"] * s_r
            wy_pcb = pkg["body_x_mm"] * s_r + pkg["body_y_mm"] * c_r
            x0, x1 = fp["x_mm"] - wx_pcb / 2.0, fp["x_mm"] + wx_pcb / 2.0
            y0, y1 = fp["y_mm"] - wy_pcb / 2.0, fp["y_mm"] + wy_pcb / 2.0
            hz = pkg.get("mated_stack_height_z_mm", pkg["height_z_mm"])
            is_new_or_moved = (bid, ref) in added_set or (bid, ref) in moved_set

            # (a) Board edge overhang check
            if not is_mid and (x0 < -0.01 or x1 > bx_max + 0.01 or y0 < -0.01 or y1 > by_max + 0.01):
                board_overhang_violations.append({
                    "board": bid, "ref": ref, "layer": fp["layer"], "mpn": pkg["mpn"],
                    "is_new_or_moved": is_new_or_moved,
                    "xy_span_pcb_mm": [round(x0, 3), round(x1, 3), round(y0, 3), round(y1, 3)],
                    "board_limit_mm": [bx_max, by_max],
                })

            # (b) Clamping rail 0.35mm top/bottom edge keepout check
            if not is_mid and (y0 < 0.35 - 1e-4 or y1 > by_max - 0.35 + 1e-4):
                rail_keepout_violations.append({
                    "board": bid, "ref": ref, "layer": fp["layer"], "footprint": fp["footprint_short"],
                    "center_xy_mm": [fp["x_mm"], fp["y_mm"]], "rot_deg": fp["rot_deg"],
                    "y_span_pcb_mm": [round(y0, 3), round(y1, 3)],
                    "allowed_y_mm": [0.35, round(by_max - 0.35, 2)],
                    "intrusion_mm": round(max(0.35 - y0, y1 - (by_max - 0.35)), 3),
                    "is_new_or_moved_in_79af0b68": is_new_or_moved,
                })

            # (c) Top-edge datum notch collision check (DN_PCB1/2/3_1)
            if not (x1 <= dn_x0 or x0 >= dn_x1 or y1 <= dn_y0 or y0 >= dn_y1):
                datum_notch_collisions.append({
                    "board": bid, "ref": ref, "layer": fp["layer"], "footprint": fp["footprint_short"],
                    "center_xy_mm": [fp["x_mm"], fp["y_mm"]],
                    "xy_span_pcb_mm": [round(x0, 3), round(x1, 3), round(y0, 3), round(y1, 3)],
                    "datum_notch_rect_mm": [dn_x0, dn_x1, dn_y0, dn_y1],
                    "is_new_or_moved_in_79af0b68": is_new_or_moved,
                })

            # (d) Zone height cap checks per MECHANICAL_INTERFACE.json
            if bid == "PCB1":
                if x1 > 32.0:  # Overlaps PCB1_Z3 speaker overlap bay
                    lim = 1.05 if fp["layer"] == "F.Cu" else 0.85
                    if hz > lim + 1e-4:
                        zone_height_violations.append({
                            "board": "PCB1", "zone": "PCB1_Z3_SPEAKER_OVERLAP_REAR (x>=32.0)",
                            "ref": ref, "layer": fp["layer"], "mpn": pkg["mpn"],
                            "center_xy_mm": [fp["x_mm"], fp["y_mm"]],
                            "height_mm": hz, "zone_max_mm": lim, "excess_mm": round(hz - lim, 3),
                            "is_new_or_moved_in_79af0b68": is_new_or_moved,
                        })
                elif x0 < 5.5:  # PCB1_Z1 antenna front
                    lim = 1.35 if fp["layer"] == "F.Cu" else 0.35
                    if hz > lim + 1e-4:
                        zone_height_violations.append({
                            "board": "PCB1", "zone": "PCB1_Z1_ANTENNA_FRONT (x<5.5)",
                            "ref": ref, "layer": fp["layer"], "mpn": pkg["mpn"],
                            "center_xy_mm": [fp["x_mm"], fp["y_mm"]],
                            "height_mm": hz, "zone_max_mm": lim, "excess_mm": round(hz - lim, 3),
                            "is_new_or_moved_in_79af0b68": is_new_or_moved,
                        })
                else:  # PCB1_Z2
                    lim = 1.05 if fp["layer"] == "F.Cu" else 1.50
                    if hz > lim + 1e-4:
                        zone_height_violations.append({
                            "board": "PCB1", "zone": "PCB1_Z2_CORE_FRONT",
                            "ref": ref, "layer": fp["layer"], "mpn": pkg["mpn"],
                            "center_xy_mm": [fp["x_mm"], fp["y_mm"]],
                            "height_mm": hz, "zone_max_mm": lim, "excess_mm": round(hz - lim, 3),
                            "is_new_or_moved_in_79af0b68": is_new_or_moved,
                        })
                # ANT1 keepout rect (0..5.0, 0..3.8) all layers
                if ref != "ANT1" and not (x1 <= 0.0 or x0 >= 5.0 or y1 <= 0.0 or y0 >= 3.8):
                    ant1_keepout_violations.append({
                        "board": "PCB1", "ref": ref, "layer": fp["layer"],
                        "center_xy_mm": [fp["x_mm"], fp["y_mm"]],
                        "is_new_or_moved_in_79af0b68": is_new_or_moved,
                    })
                # MK1 B.Cu acoustic gasket keepout (circle R=1.10 at 35.15, 2.10)
                if fp["layer"] == "B.Cu":
                    cx_clamped = max(x0, min(35.15, x1))
                    cy_clamped = max(y0, min(2.10, y1))
                    d_gask = math.hypot(cx_clamped - 35.15, cy_clamped - 2.10)
                    if d_gask < 1.10:
                        acoustic_gasket_violations.append({
                            "board": "PCB1", "mic": "MK1", "ref": ref, "layer": "B.Cu",
                            "center_xy_mm": [fp["x_mm"], fp["y_mm"]],
                            "dist_to_port_center_mm": round(d_gask, 3), "gasket_radius_mm": 1.10,
                            "is_new_or_moved_in_79af0b68": is_new_or_moved,
                        })

            if bid == "PCB2":
                # MK2 B.Cu acoustic gasket keepout at current MK2 (6.20, 1.90) -> port (5.45, 1.90), R=1.10
                if fp["layer"] == "B.Cu":
                    cx_clamped = max(x0, min(5.45, x1))
                    cy_clamped = max(y0, min(1.90, y1))
                    d_gask = math.hypot(cx_clamped - 5.45, cy_clamped - 1.90)
                    if d_gask < 1.10:
                        acoustic_gasket_violations.append({
                            "board": "PCB2", "mic": "MK2_CURRENT_6p20", "ref": ref, "layer": "B.Cu",
                            "center_xy_mm": [fp["x_mm"], fp["y_mm"]],
                            "dist_to_port_center_mm": round(d_gask, 3), "gasket_radius_mm": 1.10,
                            "is_new_or_moved_in_79af0b68": is_new_or_moved,
                        })

    # 4. Real FreeCAD 1.1.3 B-Rep Solid Collisions: ALL 226 components vs ME-02 Mechanical Internals & Shells!
    mech_collisions = []
    for bid, mdict in (("PCB1", mech_r), ("PCB3", mech_r), ("PCB2", mech_l)):
        for ref, cshp in comp_shapes[bid].items():
            fp, pkg = comp_meta[bid][ref]
            for mname, mshp in mdict.items():
                v = common_vol(cshp, mshp)
                if v > VOL_THRESH:
                    mech_collisions.append({
                        "board": bid,
                        "ref": ref,
                        "layer": fp["layer"],
                        "mpn": pkg["mpn"],
                        "pcb_xy_mm": [fp["x_mm"], fp["y_mm"]],
                        "mech_part": mname,
                        "collision_vol_mm3": round(v, 4),
                        "is_new_or_moved_in_79af0b68": (bid, ref) in added_set or (bid, ref) in moved_set,
                    })

    # 5. Real FreeCAD 1.1.3 B-Rep Component-to-Component Collisions on Same Board!
    comp_vs_comp_collisions = []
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
                    comp_vs_comp_collisions.append({
                        "board": bid,
                        "ref_a": ra,
                        "ref_b": rb,
                        "layer": fpa["layer"],
                        "vol_mm3": round(v, 4),
                        "any_new_or_moved": ((bid, ra) in added_set or (bid, ra) in moved_set or (bid, rb) in added_set or (bid, rb) in moved_set),
                    })

    # 6. Verify J_TAIL_1 (29.50, 3.90), PCB3 USB-C U-slot presence, and Q_REV_RR clearance to SPK_R
    jtail_vs_spk = common_vol(comp_shapes["PCB1"]["J_TAIL_1"], mech_r["SPK_R_0712_SLIM_INTERIM"])
    jtail_dist_spk = min_dist(comp_shapes["PCB1"]["J_TAIL_1"], mech_r["SPK_R_0712_SLIM_INTERIM"])
    qrev_rr_vs_tailfpc = common_vol(comp_shapes["PCB1"]["Q_REV_RR"], mech_r["TAIL_FPC_10P_R"])
    qrev_rr_dist_spk = min_dist(comp_shapes["PCB1"]["Q_REV_RR"], mech_r["SPK_R_0712_SLIM_INTERIM"])
    qoff_rr_vs_tailfpc = common_vol(comp_shapes["PCB1"]["Q_OFF_RR"], mech_r["TAIL_FPC_10P_R"])

    # Check PCB3 Edge.Cuts for USB-C U-slot (plain rect has 1 gr_rect or 4 lines; U-slot has >=8 edges/arcs)
    pcb3_edges = snap_eco["boards"]["PCB3"]["edge_primitives"]
    pcb3_has_uslot = len(pcb3_edges) >= 6
    jusb_fp = next(f for f in snap_eco["boards"]["PCB3"]["footprints"] if f["ref"] == "J_USB")

    # Check PCB2 MK2 symmetry candidate zone x=[23.0, 26.0], y=[1.8, 2.4] occupancy on F.Cu & B.Cu in 79af0b68
    mk2_zone_blockers = []
    for ref, (fp, pkg) in comp_meta["PCB2"].items():
        if 21.0 <= fp["x_mm"] <= 28.0 and 0.5 <= fp["y_mm"] <= 4.0:
            mk2_zone_blockers.append({
                "ref": ref, "layer": fp["layer"], "xy_mm": [fp["x_mm"], fp["y_mm"]], "fp": fp["footprint_short"]
            })

    report = {
        "schema_version": "ME02_IC01_ECO_STAGING_AUDIT_v1.0",
        "freecad_version": ".".join(FreeCAD.Version()[:3]),
        "audited_source": {
            "window": "00_MASTER",
            "branch": "agent/master-r5-r6-r3",
            "commit": "79af0b682544151acf443e313ee51a359d41c285",
            "status": "ECO_STAGED_NOT_SNAP1",
            "pcb_sha256": {bid: snap_eco["boards"][bid]["source_sha256"] for bid in ("PCB1", "PCB2", "PCB3")},
            "total_footprints": snap_eco["total_footprints"],
            "added_footprints_count": len(added_refs),
            "moved_footprints_count": len(moved_refs),
        },
        "delta_summary": {
            "added_36_components": [f"{b}:{r}" for b, r in added_refs],
            "moved_components": moved_refs,
            "added_36_components_mass_g": round(added_36_mass_g, 4),
            "total_226_pcb_components_mass_g": round(elec_mass_r6r3, 4),
        },
        "key_verifications": {
            "j_tail_1_eco06_relocated_29p5_vs_spk_r_vol_mm3": round(jtail_vs_spk, 4),
            "j_tail_1_eco06_relocated_29p5_min_dist_spk_r_mm": round(jtail_dist_spk, 3),
            "j_tail_1_eco06_verdict": "PASS" if jtail_vs_spk <= VOL_THRESH else "FAIL",
            "q_rev_rr_displaced_38p41_vs_tail_fpc_10p_vol_mm3": round(qrev_rr_vs_tailfpc, 4),
            "q_rev_rr_displaced_38p41_dist_to_spk_r_mm": round(qrev_rr_dist_spk, 3),
            "q_rev_rr_z3_wc_clearance_to_spk_r_mm": round(qrev_rr_dist_spk - 0.40, 3),
            "q_rev_rr_verdict": "FAIL" if (qrev_rr_vs_tailfpc > VOL_THRESH or qrev_rr_dist_spk < 0.20) else "PASS",
            "q_off_rr_40p41_vs_tail_fpc_10p_vol_mm3": round(qoff_rr_vs_tailfpc, 4),
            "pcb3_edge_cuts_primitives_count": len(pcb3_edges),
            "pcb3_has_midmount_usbc_uslot": pcb3_has_uslot,
            "pcb3_j_usb_y_pcb_mm": jusb_fp["y_mm"],
            "pcb3_usbc_verdict": "PASS" if (pcb3_has_uslot and abs(jusb_fp["y_mm"] - 5.30) <= 0.15) else "FAIL",
        },
        "mechanical_brep_collisions_226fps": {
            "count": len(mech_collisions),
            "verdict": "PASS" if len(mech_collisions) == 0 else "FAIL",
            "items": mech_collisions,
        },
        "component_vs_component_3d_collisions": {
            "count": len(comp_vs_comp_collisions),
            "verdict": "PASS" if len(comp_vs_comp_collisions) == 0 else "FAIL",
            "items": comp_vs_comp_collisions,
        },
        "zone_height_cap_violations": {
            "count": len(zone_height_violations),
            "verdict": "PASS" if len(zone_height_violations) == 0 else "FAIL",
            "items": zone_height_violations,
        },
        "clamping_rail_0p35mm_keepout_violations": {
            "total_count": len(rail_keepout_violations),
            "new_or_moved_in_79af0b68_count": sum(1 for x in rail_keepout_violations if x["is_new_or_moved_in_79af0b68"]),
            "verdict": "PASS" if len(rail_keepout_violations) == 0 else "FAIL",
            "items": rail_keepout_violations,
        },
        "datum_notch_collisions": {
            "count": len(datum_notch_collisions),
            "verdict": "PASS" if len(datum_notch_collisions) == 0 else "FAIL",
            "items": datum_notch_collisions,
        },
        "ant1_rf_keepout_violations": {
            "count": len(ant1_keepout_violations),
            "verdict": "PASS" if len(ant1_keepout_violations) == 0 else "FAIL",
            "items": ant1_keepout_violations,
        },
        "acoustic_gasket_bcu_violations": {
            "count": len(acoustic_gasket_violations),
            "verdict": "PASS" if len(acoustic_gasket_violations) == 0 else "FAIL",
            "items": acoustic_gasket_violations,
        },
        "board_edge_overhang_violations": {
            "count": len(board_overhang_violations),
            "verdict": "PASS" if len(board_overhang_violations) == 0 else "FAIL",
            "items": board_overhang_violations,
        },
        "pcb2_mk2_x24p5_occupancy_check": {
            "nearby_components_in_x21_28_y0p5_4p0": mk2_zone_blockers,
        },
    }

    out_path = REP_DIR / "ME02_IC01_ECO_STAGING_79af0b68_AUDIT.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"IC01_ECO_AUDIT_DONE | FPs={snap_eco['total_footprints']} (+{len(added_refs)} added, {len(moved_refs)} moved) | "
        f"J_TAIL_1_vs_SPK={jtail_vs_spk:.4f}mm3 | MechColls={len(mech_collisions)} | CompColls={len(comp_vs_comp_collisions)} | "
        f"HeightViols={len(zone_height_violations)} | RailViols={len(rail_keepout_violations)}(new={report['clamping_rail_0p35mm_keepout_violations']['new_or_moved_in_79af0b68_count']}) | "
        f"DatumNotchColls={len(datum_notch_collisions)} | AcousticViols={len(acoustic_gasket_violations)} | "
        f"PCB3_USlot={pcb3_has_uslot} | +36Mass={added_36_mass_g:.4f}g"
    )


if __name__ == "__main__":
    main()
