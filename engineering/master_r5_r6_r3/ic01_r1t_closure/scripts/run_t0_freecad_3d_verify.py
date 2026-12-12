import sys
sys.dont_write_bytecode = True
import os, json
import FreeCAD, Part

ROOT = "/mnt/d/AI-AR眼镜/产品设计/AI眼镜/aiar_master_r5r6r3/engineering/master_r5_r6_r3/ic01_r1t_closure"
T0_JSON = os.path.join(ROOT, "T0_GEOMETRY_REGRESSION.json")
R1R_SCRIPTS = "/mnt/d/AI-AR眼镜/产品设计/AI眼镜/aiar_master_r5r6r3/engineering/master_r5_r6_r3/ic01_r1r_closure/scripts"
sys.path.insert(0, R1R_SCRIPTS)
import run_r1_ledger_mpn_pcb1_geometry as r1r_geom

t0 = json.load(open(T0_JSON, encoding="utf-8"))
pcb1_path = "/mnt/d/AI-AR眼镜/产品设计/AI眼镜/aiar_master_r5r6r3/engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb"
(W1, H1), fps1 = r1r_geom.parse_pcb_footprints(pcb1_path)

deleted_opt1 = {"C_BN_RB", "R_BEN_RB", "D_BEN_RB", "C_BN_RR", "R_BEN_RR", "D_BEN_RR", "U15", "U18"}

def make_box(x0, y0, z0, x1, y1, z1):
    return Part.makeBox(max(x1 - x0, 1e-4), max(y1 - y0, 1e-4), max(z1 - z0, 1e-4), FreeCAD.Vector(x0, y0, z0))

obs_b_solids = []
obs_b_no0201_solids = []
for f in fps1:
    if f["layer"] == "B.Cu" and f["ref"] not in deleted_opt1:
        s = make_box(f["x0"], f["y0"], -1.20, f["x1"], f["y1"], 0.0)
        obs_b_solids.append((f["ref"], s))
        if not f["is_0201"]:
            obs_b_no0201_solids.append((f["ref"], s))

obs_f_solids = []
for f in fps1:
    if f["layer"] == "F.Cu" and f["ref"] not in deleted_opt1:
        s = make_box(f["x0"], f["y0"], 0.80, f["x1"], f["y1"], 1.54)
        obs_f_solids.append((f["ref"], s))

apg_r_solid = make_box(6.50, 0.0, 1.54, 41.50, 7.80, 1.64)
z3_spk_solid = make_box(33.00, 0.0, -2.00, 42.00, 7.80, -0.75)

def verify_witness_3d(case_key, layer, height_map, obs_solids, check_apg=False, check_z3=False):
    rec = t0["t0_b_pcb1_affected_fixed_models_reaudit"][case_key]["r1t_detail"]
    wits = rec.get("witness_placements", [])
    req_clr = float(rec.get("clearance_mm", 0.0))
    items_out = []
    placed_solids = []
    max_comp_clash_vol = 0.0
    max_mech_clash_vol = 0.0
    min_comp_dist = 999.0
    min_pair_dist = 999.0
    min_edge_margin = 999.0
    min_mech_dist = 999.0

    for w in wits:
        x0, y0, x1, y1 = w["box_mm"]
        h = height_map.get(w["ref"], 0.80)
        sol = make_box(x0, y0, -h, x1, y1, 0.0) if layer == "B.Cu" else make_box(x0, y0, 0.80, x1, y1, 0.80 + h)
        placed_solids.append((w["ref"], sol))
        edge_m = min(x0, W1 - x1, y0, H1 - y1)
        min_edge_margin = min(min_edge_margin, edge_m)

        c_vol = 0.0; c_dist = 999.0; nearest = None
        for rname, osol in obs_solids:
            d = sol.distToShape(osol)[0]
            if d < c_dist:
                c_dist = d; nearest = rname
            if d < 1e-6:
                c_vol += sol.common(osol).Volume
        max_comp_clash_vol = max(max_comp_clash_vol, c_vol)
        min_comp_dist = min(min_comp_dist, c_dist)

        mech_vol = 0.0; mech_dist = 999.0
        if check_apg:
            mech_dist = min(mech_dist, sol.distToShape(apg_r_solid)[0])
            mech_vol += sol.common(apg_r_solid).Volume
        if check_z3:
            mech_dist = min(mech_dist, sol.distToShape(z3_spk_solid)[0])
            mech_vol += sol.common(z3_spk_solid).Volume
        if check_apg or check_z3:
            min_mech_dist = min(min_mech_dist, mech_dist)
        max_mech_clash_vol = max(max_mech_clash_vol, mech_vol)

        items_out.append({
            "ref": w["ref"], "box_mm": w["box_mm"], "h_max_mm": h,
            "edge_margin_mm": round(edge_m, 6),
            "nearest_obs": nearest, "min_obs_3d_dist_mm": round(c_dist, 6),
            "obs_3d_clash_vol_mm3": round(c_vol, 8),
            "mech_3d_dist_mm": round(mech_dist, 6) if (check_apg or check_z3) else None,
            "mech_3d_clash_vol_mm3": round(mech_vol, 8)
        })

    max_pair_clash = 0.0
    for i in range(len(placed_solids)):
        for j in range(i + 1, len(placed_solids)):
            d = placed_solids[i][1].distToShape(placed_solids[j][1])[0]
            min_pair_dist = min(min_pair_dist, d)
            if d < 1e-6:
                max_pair_clash = max(max_pair_clash, placed_solids[i][1].common(placed_solids[j][1]).Volume)

    zero_clash = (max_comp_clash_vol < 1e-6 and max_pair_clash < 1e-6 and max_mech_clash_vol < 1e-6)
    pos_clr_met = (min_comp_dist + 1e-5 >= req_clr) and (len(placed_solids) < 2 or min_pair_dist + 1e-5 >= req_clr)
    return {
        "case_key": case_key, "layer": layer, "witness_count": len(wits),
        "requested_inter_courtyard_clearance_mm": req_clr,
        "min_board_edge_margin_mm": round(min_edge_margin, 6),
        "min_3d_obstacle_dist_mm": round(min_comp_dist, 6),
        "min_3d_pairwise_dist_mm": round(min_pair_dist, 6) if len(placed_solids) >= 2 else None,
        "min_3d_mech_keepout_dist_mm": round(min_mech_dist, 6) if (check_apg or check_z3) else None,
        "max_3d_obstacle_clash_vol_mm3": round(max_comp_clash_vol, 8),
        "max_3d_pairwise_clash_vol_mm3": round(max_pair_clash, 8),
        "max_3d_mech_keepout_clash_vol_mm3": round(max_mech_clash_vol, 8),
        "zero_3d_clash_verified": zero_clash,
        "positive_clearance_criterion_verified": bool(zero_clash and pos_clr_met),
        "epistemic_note": "Zero-volume clash does NOT imply positive assembly clearance unless min_3d_obstacle_dist_mm and min_board_edge_margin_mm strictly meet engineering clearance targets.",
        "items": items_out
    }

wson_apg_probe = make_box(26.0, 4.0, 0.80, 28.1, 6.1, 0.80 + 0.80)
wson_z3_probe = make_box(36.0, 4.0, -0.80, 38.1, 6.1, 0.0)
height_clashes = {
    "WSON_0p80_under_APG_R_0p74_limit": {
        "clash_vol_mm3": round(wson_apg_probe.common(apg_r_solid).Volume, 6),
        "z_interference_mm": -0.060,
        "verdict": "3D_HARD_CLASH_CONFIRMED"
    },
    "WSON_0p80_under_Z3_SPK_R_0p75_limit": {
        "clash_vol_mm3": round(wson_z3_probe.common(z3_spk_solid).Volume, 6),
        "z_interference_mm": -0.050,
        "verdict": "3D_HARD_CLASH_CONFIRMED"
    }
}

hmap = {
    "U_CMP_R": 0.80, "U40_G12": 0.80, "U41_OPA2333": 0.80, "L_1V8": 1.00,
    "D_VDD_OR2_RB521_pad": 0.40, "U_ID_R_LM66200": 0.60
}

os.makedirs(os.path.join(ROOT, "geometry_proof"), exist_ok=True)
res = {
    "freecad_version": ".".join(FreeCAD.Version()[:3]),
    "occ_version": Part.OCC_VERSION,
    "z2_opt1_2wson_eng0p30_touching_3d_audit": verify_witness_3d("z2_opt1_r1r_rb_2tall_eng0p30_witness", "B.Cu", hmap, obs_b_solids),
    "z2_opt1_no0201_4tall_pure0p00_posclear0p05_3d_audit": verify_witness_3d("z2_opt1_no0201_r1r_ra_4tall_pure0p00_posclear0p05", "B.Cu", hmap, obs_b_no0201_solids),
    "fcu_apg_rb521_posclear0p05_3d_audit": verify_witness_3d("fcu_apg_single_rb521_eng0p30_posclear0p05", "F.Cu", hmap, obs_f_solids, check_apg=True),
    "bcu_z3_lm66200_0p60_posclear0p05_3d_audit": verify_witness_3d("bcu_z3_single_lm66200_2p5x2p0_eng0p30", "B.Cu", hmap, obs_b_solids, check_z3=True),
    "wson_0p80_height_keepout_3d_clashes": height_clashes
}

out_path = os.path.join(ROOT, "geometry_proof", "T0_FREECAD_1_1_3_CLEARANCE_AUDIT.json")
open(out_path, "w", encoding="utf-8").write(json.dumps(res, indent=2, ensure_ascii=False))
print("FREECAD_VER:", res["freecad_version"], "OCC:", res["occ_version"])
for k in ["z2_opt1_2wson_eng0p30_touching_3d_audit", "z2_opt1_no0201_4tall_pure0p00_posclear0p05_3d_audit", "fcu_apg_rb521_posclear0p05_3d_audit", "bcu_z3_lm66200_0p60_posclear0p05_3d_audit"]:
    d = res[k]
    print(f"  {k}: zero_clash={d['zero_3d_clash_verified']} pos_clr={d['positive_clearance_criterion_verified']} min_edge={d['min_board_edge_margin_mm']}mm min_obs_dist={d['min_3d_obstacle_dist_mm']}mm min_pair_dist={d['min_3d_pairwise_dist_mm']} min_mech_dist={d['min_3d_mech_keepout_dist_mm']}")
