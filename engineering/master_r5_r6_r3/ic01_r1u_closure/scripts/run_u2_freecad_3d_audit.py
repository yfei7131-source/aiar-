#!/usr/bin/env python3
"""
IC01-R1-U-00 | U2 Native FreeCAD 1.1.3 / OCC 7.9.3 3D Clearance Audit
for Electrically Viable Candidate U1-C2 (TI TLV9024RUCR 2.10x2.10x0.40mm MAX in B.Cu Z3
+ U40/U41 in B.Cu Z2 + Temple-Side 1uF/0.22ohm Pogo Damping Passives on Frozen PCB1 1db37ef3).

Read-only on formal PCB1 (1db37ef3); NO formal PCB layout modification!
"""
import sys
sys.dont_write_bytecode = True

import json
import os
import Part
import FreeCAD

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "/mnt/d/AI-AR眼镜/产品设计/AI眼镜/aiar_master_r5r6r3/engineering/master_r5_r6_r3/ic01_r1u_closure/scripts"
ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
IN_JSON = os.path.join(ROOT, "geometry_proof", "u2_freecad_input.json")
OUT_JSON = os.path.join(ROOT, "geometry_proof", "u2_freecad_3d_audit.json")


def make_box(x0, y0, z0, x1, y1, z1):
    return Part.makeBox(max(1e-6, x1 - x0), max(1e-6, y1 - y0), max(1e-6, z1 - z0), FreeCAD.Vector(x0, y0, z0))


def audit_case(pcb_w, pcb_h, pcb_t, obstacles_3d, mech_planes, placed_3d):
    obs_shapes = [(o["ref"], make_box(*o["box3d"])) for o in obstacles_3d]
    mech_shapes = [(m["name"], make_box(*m["box3d"])) for m in mech_planes]
    pl_shapes = [(p["ref"], make_box(*p["box3d"]), p["box3d"]) for p in placed_3d]

    min_edge = 1e9
    min_obs = 1e9
    min_obs_pair = None
    min_pair = 1e9
    min_pair_names = None
    min_mech = 1e9
    min_mech_pair = None
    max_inter_vol = 0.0

    for ref, sh, b in pl_shapes:
        e_d = min(b[0], pcb_w - b[3], b[1], pcb_h - b[4])
        if e_d < min_edge:
            min_edge = e_d
        for oref, osh in obs_shapes:
            d = sh.distToShape(osh)[0]
            if d < min_obs:
                min_obs = d
                min_obs_pair = [ref, oref]
            if d == 0.0:
                iv = sh.common(osh).Volume
                if iv > max_inter_vol:
                    max_inter_vol = iv
        for mname, msh in mech_shapes:
            d = sh.distToShape(msh)[0]
            if d < min_mech:
                min_mech = d
                min_mech_pair = [ref, mname]
            if d == 0.0:
                iv = sh.common(msh).Volume
                if iv > max_inter_vol:
                    max_inter_vol = iv

    for i in range(len(pl_shapes)):
        for j in range(i + 1, len(pl_shapes)):
            d = pl_shapes[i][1].distToShape(pl_shapes[j][1])[0]
            if d < min_pair:
                min_pair = d
                min_pair_names = [pl_shapes[i][0], pl_shapes[j][0]]
            if d == 0.0:
                iv = pl_shapes[i][1].common(pl_shapes[j][1]).Volume
                if iv > max_inter_vol:
                    max_inter_vol = iv

    return {
        "placed_count": len(pl_shapes),
        "min_board_edge_dist_mm": round(min_edge, 6),
        "min_existing_obstacle_dist_mm": round(min_obs, 6),
        "min_existing_obstacle_pair": min_obs_pair,
        "min_pairwise_dist_mm": round(min_pair, 6) if len(pl_shapes) >= 2 else None,
        "min_pairwise_pair": min_pair_names,
        "min_mech_envelope_dist_mm": round(min_mech, 6),
        "min_mech_envelope_pair": min_mech_pair,
        "max_3d_intersection_volume_mm3": round(max_inter_vol, 9),
        "collision_free_3d": (max_inter_vol == 0.0 and min_obs >= 0.0 and min_mech > 0.0 and min_edge >= 0.0),
    }


def main():
    inp = json.load(open(IN_JSON, "r", encoding="utf-8"))
    ver = ".".join(FreeCAD.Version()[:3])
    occ_ver = Part.OCC_VERSION
    results = {}
    for cname, cdata in inp["cases"].items():
        results[cname] = audit_case(
            inp["pcb_w_mm"], inp["pcb_h_mm"], inp["pcb_t_mm"],
            cdata["obstacles_3d"], cdata["mech_planes"], cdata["placed_3d"]
        )
    out = {
        "freecad_version": ver,
        "occ_version": occ_ver,
        "formal_pcb_1db37ef3_unmodified": True,
        "cases": results,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"[FreeCAD {ver} / OCC {occ_ver}] U2 3D audit saved -> {OUT_JSON}")
    for k, v in results.items():
        print(f"  [{k}] edge={v['min_board_edge_dist_mm']} obs={v['min_existing_obstacle_dist_mm']} pair={v['min_pairwise_dist_mm']} mech={v['min_mech_envelope_dist_mm']} vol={v['max_3d_intersection_volume_mm3']} ok={v['collision_free_3d']}")


main()
