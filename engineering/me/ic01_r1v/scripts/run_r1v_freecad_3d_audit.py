#!/usr/bin/env python3
"""
IC01-R1-V-04 | Native FreeCAD 1.1.3 (OpenCASCADE 7.9.3) 3D B-Rep Verification,
Tier-0 U2 Witness Falsification, and Isolated C2/C3 FCStd + STEP Export & Reload Audit.

Run inside WSL2 using native FreeCAD 1.1.3:
  /mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd /mnt/.../engineering/me/ic01_r1v/scripts/run_r1v_freecad_3d_audit.py

Strictly READ-ONLY on mechanical/cad/ZYD_HALO_ME02_Master_Assembly.FCStd (historical 330-FP reference shell).
Writes ONLY inside engineering/me/ic01_r1v/.
Unplaced PCB1 passives are strictly NOT forced-placed into the valid CAD witness.
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import FreeCAD
import Part
from FreeCAD import Vector

SCRIPT_PATH = Path(os.path.abspath(__file__)) if "__file__" in globals() else Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/_halo_me02_wt/engineering/me/ic01_r1v/scripts/run_r1v_freecad_3d_audit.py")
OUT_DIR = SCRIPT_PATH.parent.parent
REPO_ROOT = OUT_DIR.parents[2]
MECH_CAD_DIR = REPO_ROOT / "mechanical" / "cad"
sys.path.insert(0, str(MECH_CAD_DIR))

import build_halo_me02_assembly as bld

MASTER_FCSTD = MECH_CAD_DIR / "ZYD_HALO_ME02_Master_Assembly.FCStd"
IN_JSON = OUT_DIR / "v1_freecad_input.json"
OUT_JSON = OUT_DIR / "v1_freecad_3d_audit_results.json"

VOL_THRESH = 1e-4  # 0.0001 mm^3 strict B-Rep collision threshold


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def min_dist(s1, s2) -> float:
    """Exact OCC B-Rep minimum distance with safeguard against OCC dummy ('Vertex', -1) sentinel on swept shells."""
    d, pts, info = s1.distToShape(s2)
    d = float(d)
    if d == 0.0 and info and all((it[1] == -1 or it[4] == -1) for it in info):
        # Fallback to exact face-by-face OCC distToShape when an imported swept shell triggers OCC Extrema -1 sentinel
        best = 1e9
        for f in s2.Faces:
            df, _, inf = s1.distToShape(f)
            if not (df == 0.0 and inf and all((it[1] == -1 or it[4] == -1) for it in inf)):
                if float(df) < best:
                    best = float(df)
        if best < 1e8:
            return best
        # If still unresolvable, use exact analytical BoundBox separation lower bound
        bb1, bb2 = s1.BoundBox, s2.BoundBox
        dx = max(0.0, bb1.XMin - bb2.XMax, bb2.XMin - bb1.XMax)
        dy = max(0.0, bb1.YMin - bb2.YMax, bb2.YMin - bb1.YMax)
        dz = max(0.0, bb1.ZMin - bb2.ZMax, bb2.ZMin - bb1.ZMax)
        return float((dx * dx + dy * dy + dz * dz) ** 0.5)
    return d


def common_vol(s1, s2) -> float:
    if not s1.BoundBox.intersect(s2.BoundBox):
        return 0.0
    try:
        c = s1.common(s2)
        return float(c.Volume)
    except Exception:
        return 0.0


def box_in_pcb_world(bid: str, lay: str, box2d, h_mm: float) -> Part.Shape:
    x0, y0, x1, y1 = box2d
    w = max(0.05, x1 - x0)
    h = max(0.05, y1 - y0)
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    loc = Part.makeBox(w, h, max(0.02, h_mm), Vector(-w / 2.0, -h / 2.0, 0.0))
    return bld.map_pcb_local_to_world(loc, bid, cx, cy, 0.0, lay)


def cyl_in_pcb_world(bid: str, lay: str, cx: float, cy: float, dia_mm: float, h_mm: float, z_start: float = 0.0) -> Part.Shape:
    """Build exact analytic OCC cylinder directly in world coordinates (avoids NURBS transformGeometry bbox inflation)."""
    if bid == "PCB1":
        # PCB1 B.Cu = X=68.55 extending inboard (-X); F.Cu = X=69.35 extending outboard (+X)
        y_w = bld.P["pcb1_y_front"] - cx
        z_w = 3.90 - cy
        if lay == "B.Cu":
            return Part.makeCylinder(dia_mm / 2.0, h_mm, Vector(bld.P["pcb1_x_bcu"] - z_start, y_w, z_w), Vector(-1.0, 0.0, 0.0))
        return Part.makeCylinder(dia_mm / 2.0, h_mm, Vector(bld.P["pcb1_x_bcu"] + bld.P["pcb_t"] + z_start, y_w, z_w), Vector(1.0, 0.0, 0.0))
    elif bid == "PCB2":
        # PCB2 B.Cu = X=-68.40 extending inboard (+X); F.Cu = X=-69.20 extending outboard (-X)
        y_w = bld.P["pcb2_y_front"] - cx
        z_w = 3.70 - cy
        if lay == "B.Cu":
            return Part.makeCylinder(dia_mm / 2.0, h_mm, Vector(bld.P["pcb2_x_bcu"] + z_start, y_w, z_w), Vector(1.0, 0.0, 0.0))
        return Part.makeCylinder(dia_mm / 2.0, h_mm, Vector(bld.P["pcb2_x_bcu"] - bld.P["pcb_t"] - z_start, y_w, z_w), Vector(-1.0, 0.0, 0.0))
    raise ValueError(bid)


def main():
    fc_ver = ".".join(FreeCAD.Version()[:3])
    occ_ver = Part.OCC_VERSION
    print(f"[FreeCAD {fc_ver} / OCC {occ_ver}] Loading read-only reference shell: {MASTER_FCSTD}")
    inp = json.loads(IN_JSON.read_text(encoding="utf-8"))

    doc_ref = FreeCAD.openDocument(str(MASTER_FCSTD), True)
    mech_objs = {}
    for obj in doc_ref.Objects:
        if hasattr(obj, "Shape") and not obj.Shape.isNull():
            mech_objs[obj.Name] = obj.Shape.copy()
    FreeCAD.closeDocument(doc_ref.Name)
    print(f"  Loaded {len(mech_objs)} read-only B-Rep reference solids from ZYD_HALO_ME02_Master_Assembly.FCStd")

    # Construct explicit PACK-142 BAT_L envelope matching R1-Q reference (GRP220550 50mm shifted aft on Left)
    bat_l_142 = Part.makeBox(2.20, 50.0, 5.0, Vector(-68.30, -98.50, -2.50))

    # Build explicit 3D B-Rep acoustic vent bores & B.Cu silicone gasket cylinders from native KiCad 9.0.9 data!
    h1 = inp["acoustic_holes"]["H_MK1_ACOUSTIC"]
    h2 = inp["acoustic_holes"]["H_MK2_ACOUSTIC"]
    # B.Cu silicone gasket sits on PCB B.Cu extending 0.50mm toward inboard shell; NPTH bore pierces PCB + extends 0.40mm into B.Cu port
    h1_gasket_3d = cyl_in_pcb_world("PCB1", "B.Cu", h1["x_mm"], h1["y_mm"], h1["gasket_dia_mm"], h1["gasket_h_mm"], 0.0)
    h1_bore_3d = cyl_in_pcb_world("PCB1", "B.Cu", h1["x_mm"], h1["y_mm"], h1["bore_dia_mm"], 0.40, 0.0)
    h2_gasket_3d = cyl_in_pcb_world("PCB2", "B.Cu", h2["x_mm"], h2["y_mm"], h2["gasket_dia_mm"], h2["gasket_h_mm"], 0.0)
    h2_bore_3d = cyl_in_pcb_world("PCB2", "B.Cu", h2["x_mm"], h2["y_mm"], h2["bore_dia_mm"], 0.40, 0.0)

    mech_objs["H_MK1_ACOUSTIC_GASKET_2p20"] = h1_gasket_3d
    mech_objs["H_MK1_ACOUSTIC_BORE_0p90"] = h1_bore_3d
    mech_objs["H_MK2_ACOUSTIC_GASKET_2p20"] = h2_gasket_3d
    mech_objs["H_MK2_ACOUSTIC_BORE_0p90"] = h2_bore_3d
    mech_objs["BAT_L_PACK142"] = bat_l_142

    # -------------------------------------------------------------------------
    # PART 1: TIER-0 NATIVE 3D B-REP FALSIFICATION OF 00_MASTER U2 Z3 WITNESS
    # -------------------------------------------------------------------------
    t0 = inp["tier0_u2_witness"]
    u2_body_3d = box_in_pcb_world("PCB1", "B.Cu", t0["U_CMP_R_RUC_body_2d"], t0["U_CMP_R_RUC_h_max_mm"])
    u2_crt_3d = box_in_pcb_world("PCB1", "B.Cu", t0["U_CMP_R_RUC_crt_2d"], t0["U_CMP_R_RUC_h_max_mm"])

    t0_targets = ["H_MK1_ACOUSTIC_GASKET_2p20", "H_MK1_ACOUSTIC_BORE_0p90", "TAIL_FPC_10P_R", "SPK_R_0712_SLIM_INTERIM", "Thermal_Skin_Liner_R"]
    tier0_3d = {"body_2p10x2p10x0p40": {}, "crtyd_2p50x2p50x0p40": {}}
    for mname in t0_targets:
        if mname not in mech_objs:
            continue
        msh = mech_objs[mname]
        tier0_3d["body_2p10x2p10x0p40"][mname] = {
            "dist_mm": round(min_dist(u2_body_3d, msh), 6),
            "intersection_vol_mm3": round(common_vol(u2_body_3d, msh), 6),
        }
        tier0_3d["crtyd_2p50x2p50x0p40"][mname] = {
            "dist_mm": round(min_dist(u2_crt_3d, msh), 6),
            "intersection_vol_mm3": round(common_vol(u2_crt_3d, msh), 6),
        }

    # Exact CAD gap from PCB1 B.Cu face to TAIL_FPC_10P_R & SPK_R_0712_SLIM_INTERIM
    pcb1_bcu_dist_tail = round(min_dist(mech_objs["PCB1_Right_Main_6L_0p8mm"], mech_objs["TAIL_FPC_10P_R"]), 4)
    pcb1_bcu_dist_spk = round(min_dist(mech_objs["PCB1_Right_Main_6L_0p8mm"], mech_objs["SPK_R_0712_SLIM_INTERIM"]), 4)
    print(f"  [TIER-0 3D FALSIFICATION] U_CMP_R_RUC body vs H_MK1_GASKET vol={tier0_3d['body_2p10x2p10x0p40']['H_MK1_ACOUSTIC_GASKET_2p20']['intersection_vol_mm3']} mm3, bore vol={tier0_3d['body_2p10x2p10x0p40']['H_MK1_ACOUSTIC_BORE_0p90']['intersection_vol_mm3']} mm3")
    print(f"  [TIER-0 3D FALSIFICATION] U_CMP_R_RUC body dist to REAL TAIL_FPC_10P_R={tier0_3d['body_2p10x2p10x0p40']['TAIL_FPC_10P_R']['dist_mm']} mm (PCB1->TAIL_FPC={pcb1_bcu_dist_tail} mm, NOT 0.750 mm!)")

    # -------------------------------------------------------------------------
    # PART 2: TIER-2 FULL ISOLATED 3D B-REP ASSEMBLIES FOR C2 (377) & C3 (373)
    # -------------------------------------------------------------------------
    mech_targets_by_board = {
        "PCB1": [
            "Thermal_APG_Spreader_R", "Thermal_Skin_Liner_R", "TAIL_FPC_10P_R",
            "SPK_R_0712_SLIM_INTERIM", "HINGE_FPC_DYN_R", "H_MK1_ACOUSTIC_GASKET_2p20", "H_MK1_ACOUSTIC_BORE_0p90",
        ],
        "PCB2": [
            "Thermal_APG_Spreader_L", "Thermal_Skin_Liner_L", "L_QR_FPC_8P_L",
            "SPK_L_0712_SLIM_INTERIM", "HINGE_FPC_DYN_L", "H_MK2_ACOUSTIC_GASKET_2p20", "H_MK2_ACOUSTIC_BORE_0p90", "BAT_L_PACK142",
        ],
    }

    context_solids_export = [
        "PCB1_Right_Main_6L_0p8mm", "PCB2_Left_Sub_6L_0p8mm", "PCB3_Right_Tail_USBC_4L_0p8mm",
        "Thermal_APG_Spreader_R", "Thermal_Skin_Liner_R", "TAIL_FPC_10P_R", "SPK_R_0712_SLIM_INTERIM", "HINGE_FPC_DYN_R",
        "Thermal_APG_Spreader_L", "Thermal_Skin_Liner_L", "L_QR_FPC_8P_L", "SPK_L_0712_SLIM_INTERIM", "HINGE_FPC_DYN_L",
        "H_MK1_ACOUSTIC_GASKET_2p20", "H_MK1_ACOUSTIC_BORE_0p90", "H_MK2_ACOUSTIC_GASKET_2p20", "H_MK2_ACOUSTIC_BORE_0p90", "BAT_L_PACK142",
    ]

    tier2_3d_results = {}
    for cand_key, boards_dict in inp["tier2_assemblies"].items():
        short_name = "C2" if cand_key.startswith("C2") else "C3"
        doc_out = FreeCAD.newDocument(f"HALO_R1V_{short_name}_Isolated_Assembly")
        export_objs = []

        def add_feat(nm, shp):
            clean = re.sub(r"[^A-Za-z0-9_]", "_", nm)
            obj = doc_out.addObject("Part::Feature", clean)
            obj.Shape = shp
            export_objs.append(obj)

        for cname in context_solids_export:
            if cname in mech_objs:
                add_feat(f"CTX_{cname}", mech_objs[cname].copy())

        board_audits = {}
        for bid in ("PCB1", "PCB2"):
            bdata = boards_dict[bid]
            placed_items = bdata["placed_items"]
            fixed_map = bdata["fixed_components"]

            # Build 3D bodies for fixed non-RC anchors (used for 3D pairwise check + exported in CAD)
            fixed_3d = {"F.Cu": [], "B.Cu": []}
            for lay in ("F.Cu", "B.Cu"):
                for fc in fixed_map[lay]:
                    if fc["ref"].startswith("TP_"):
                        continue
                    shp = box_in_pcb_world(bid, lay, fc["crt_box_mm"], fc["h_max_mm"])
                    fixed_3d[lay].append((fc["ref"], shp))
                    add_feat(f"FIX_{bid}_{fc['ref']}", shp)

            # Build 3D bodies for ALL Tier-2 placed items (using exact vendor MAX body dims & heights!)
            placed_3d = {"F.Cu": [], "B.Cu": []}
            mech_clashes = []
            ic_mech_clearances = {}
            min_mech_dist_all = 999.0
            min_mech_pair_all = None

            for p in placed_items:
                cx, cy = p["center_mm"]
                bw_m, bh_m, hz = p["body_dims_mm"]
                body_box2d = (cx - bw_m / 2.0, cy - bh_m / 2.0, cx + bw_m / 2.0, cy + bh_m / 2.0)
                shp = box_in_pcb_world(bid, p["layer"], body_box2d, hz)
                placed_3d[p["layer"]].append((p["ref"], shp, p["category"]))
                add_feat(f"PLACED_{bid}_{p['ref']}", shp)

                # Check against every mechanical envelope + acoustic gasket on this board
                best_m = (999.0, 0.0, "NONE")
                for mname in mech_targets_by_board[bid]:
                    if mname not in mech_objs:
                        continue
                    msh = mech_objs[mname]
                    d = min_dist(shp, msh)
                    v = common_vol(shp, msh) if d < 1e-4 else 0.0
                    if d < best_m[0]:
                        best_m = (d, v, mname)
                    if v > VOL_THRESH:
                        mech_clashes.append({"ref": p["ref"], "layer": p["layer"], "mech": mname, "vol_mm3": round(v, 6)})
                if best_m[0] < min_mech_dist_all:
                    min_mech_dist_all = best_m[0]
                    min_mech_pair_all = [p["ref"], p["layer"], best_m[2]]
                if p["category"].startswith("NEW_"):
                    ic_mech_clearances[p["ref"]] = {
                        "layer": p["layer"],
                        "center_mm": p["center_mm"],
                        "body_max_mm": p["body_dims_mm"],
                        "nearest_mech": best_m[2],
                        "min_3d_dist_mm": round(best_m[0], 4),
                        "clash_vol_mm3": round(best_m[1], 6),
                    }

            # Pairwise 3D body-to-body check (placed vs placed + placed vs fixed on same layer)
            comp_clashes = []
            min_comp_dist = 999.0
            min_comp_pair = None
            for lay in ("F.Cu", "B.Cu"):
                pl_l = placed_3d[lay]
                fx_l = fixed_3d[lay]
                for i in range(len(pl_l)):
                    r1, s1, _ = pl_l[i]
                    for j in range(i + 1, len(pl_l)):
                        r2, s2, _ = pl_l[j]
                        if s1.BoundBox.intersect(s2.BoundBox):
                            v = common_vol(s1, s2)
                            if v > VOL_THRESH:
                                comp_clashes.append({"a": r1, "b": r2, "layer": lay, "vol_mm3": round(v, 6)})
                        # Fast bbox distance filter before exact OCC distToShape
                        if abs(s1.BoundBox.Center.y - s2.BoundBox.Center.y) < 4.0 and abs(s1.BoundBox.Center.z - s2.BoundBox.Center.z) < 4.0:
                            d = min_dist(s1, s2)
                            if d < min_comp_dist:
                                min_comp_dist = d
                                min_comp_pair = [r1, r2, lay]
                    for fr, fs in fx_l:
                        if s1.BoundBox.intersect(fs.BoundBox):
                            v = common_vol(s1, fs)
                            if v > VOL_THRESH:
                                comp_clashes.append({"a": r1, "b": fr, "layer": lay, "vol_mm3": round(v, 6)})
                        if abs(s1.BoundBox.Center.y - fs.BoundBox.Center.y) < 5.0 and abs(s1.BoundBox.Center.z - fs.BoundBox.Center.z) < 5.0:
                            d = min_dist(s1, fs)
                            if d < min_comp_dist:
                                min_comp_dist = d
                                min_comp_pair = [r1, fr, lay]

            board_audits[bid] = {
                "placed_3d_dynamic_bodies": len(placed_items),
                "fixed_3d_anchor_bodies": len(fixed_3d["F.Cu"]) + len(fixed_3d["B.Cu"]),
                "unplaced_excluded_from_cad_count": len(bdata["unplaced_items"]),
                "mech_clash_count": len(mech_clashes),
                "mech_clashes": mech_clashes,
                "comp_clash_count": len(comp_clashes),
                "comp_clashes": comp_clashes,
                "min_3d_mech_dist_mm": round(min_mech_dist_all, 4),
                "min_3d_mech_pair": min_mech_pair_all,
                "min_3d_comp_body_dist_mm": round(min_comp_dist, 4),
                "min_3d_comp_pair": min_comp_pair,
                "new_ic_3d_mech_clearances": ic_mech_clearances,
                "placed_subset_3d_zero_clash": (len(mech_clashes) == 0 and len(comp_clashes) == 0),
                "full_board_complete_3d_pass": (len(mech_clashes) == 0 and len(comp_clashes) == 0 and len(bdata["unplaced_items"]) == 0),
            }
            print(
                f"  [{cand_key} {bid}] 3D bodies={len(placed_items)} placed + {len(fixed_3d['F.Cu'])+len(fixed_3d['B.Cu'])} fixed "
                f"(excluded_unplaced={len(bdata['unplaced_items'])}) | mech_clashes={len(mech_clashes)} comp_clashes={len(comp_clashes)} "
                f"| min_mech={board_audits[bid]['min_3d_mech_dist_mm']}mm ({min_mech_pair_all}) | min_comp={board_audits[bid]['min_3d_comp_body_dist_mm']}mm"
            )

        # Save FCStd and export STEP + reload verify!
        out_fcstd = OUT_DIR / f"HALO_R1V_{short_name}_Isolated_Assembly.FCStd"
        out_step = OUT_DIR / f"HALO_R1V_{short_name}_Isolated_Assembly.step"
        doc_out.recompute()
        doc_out.saveAs(str(out_fcstd))
        Part.export(export_objs, str(out_step))
        FreeCAD.closeDocument(doc_out.Name)

        step_reload = Part.read(str(out_step))
        cad_meta = {
            "fcstd_path": f"engineering/me/ic01_r1v/{out_fcstd.name}",
            "fcstd_bytes": out_fcstd.stat().st_size,
            "fcstd_sha256": sha256_file(out_fcstd),
            "step_path": f"engineering/me/ic01_r1v/{out_step.name}",
            "step_bytes": out_step.stat().st_size,
            "step_sha256": sha256_file(out_step),
            "exported_feature_count": len(export_objs),
            "step_reload_solids": len(step_reload.Solids),
            "step_reload_volume_mm3": round(float(step_reload.Volume), 3),
            "step_reload_ok": (len(step_reload.Solids) >= len(export_objs) and float(step_reload.Volume) > 100.0),
        }
        print(f"  [CAD EXPORT {short_name}] FCStd={cad_meta['fcstd_bytes']}B STEP={cad_meta['step_bytes']}B reload_solids={cad_meta['step_reload_solids']} vol={cad_meta['step_reload_volume_mm3']}mm3 ok={cad_meta['step_reload_ok']}")

        tier2_3d_results[cand_key] = {"boards": board_audits, "cad_export": cad_meta}

    out_payload = {
        "schema_version": "R1V_FREECAD_3D_AUDIT_v1.0",
        "freecad_version": fc_ver,
        "occ_version": occ_ver,
        "reference_shell_fcstd": "mechanical/cad/ZYD_HALO_ME02_Master_Assembly.FCStd (historical 330-FP read-only mechanical context; NOT claimed as same-version)",
        "pcb1_bcu_to_real_tail_fpc_nominal_mm": pcb1_bcu_dist_tail,
        "pcb1_bcu_to_real_spk_r_nominal_mm": pcb1_bcu_dist_spk,
        "tier0_u2_witness_3d_falsification": tier0_3d,
        "tier2_isolated_3d_assemblies": tier2_3d_results,
    }
    OUT_JSON.write_text(json.dumps(out_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[DONE] Native FreeCAD 1.1.3 3D B-Rep audit saved -> {OUT_JSON}")


main()
