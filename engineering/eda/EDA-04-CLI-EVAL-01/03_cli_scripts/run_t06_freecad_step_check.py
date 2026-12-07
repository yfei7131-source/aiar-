#!/usr/bin/env python3
"""T06: FreeCAD 1.1.3 STEP geometry cross-check on Platform A (KiCad 9), Platform B (JLCEDA 4.1.126), and T04 AR-temple STEP."""
import json
import os
import hashlib
import Part

SCRATCH = "/mnt/c/Users/Admin（无密码）/.gemini/antigravity/brain/001a7b63-ac6e-4410-ad57-506c6b45994e/scratch"
TARGETS = {
    "platform_a_kicad9_bench_v1": {
        "path": f"{SCRATCH}/eda04_t05_ab/platform_a_kicad9/halo_ab_bench_v1_kicad9.step",
        "nominal_xy_mm": [20.0, 10.0],
        "expected_layers": 2,
    },
    "platform_b_lceda_bench_v1": {
        "path": f"{SCRATCH}/eda04_t05_ab/platform_b_lceda/halo_ab_bench_v1_lceda_step.step",
        "nominal_xy_mm": [20.0, 10.0],
        "expected_layers": 2,
    },
    "t04_lceda_temple_30x7p5": {
        "path": f"{SCRATCH}/eda04_t04_temple/t04_temple_30x7p5_lceda.step",
        "nominal_xy_mm": [30.0, 7.5],
        "expected_layers": 4,
    },
}

out = {"schema": "eda04_t06_freecad_step_crosscheck_v1", "results": {}}
for name, meta in TARGETS.items():
    p = meta["path"]
    with open(p, "rb") as f:
        raw = f.read()
    sh = Part.Shape()
    sh.read(p)
    bb = sh.BoundBox
    solids = sh.Solids
    # Identify PCB substrate solid (largest X*Y planar span solid)
    pcb_solid = None
    best_area = -1.0
    for s in solids:
        sbb = s.BoundBox
        area = sbb.XLength * sbb.YLength
        if area > best_area:
            best_area = area
            pcb_solid = sbb
    out["results"][name] = {
        "file": os.path.basename(p),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "nominal_xy_mm": meta["nominal_xy_mm"],
        "overall_bbox_mm": {
            "x_len": round(bb.XLength, 4),
            "y_len": round(bb.YLength, 4),
            "z_len": round(bb.ZLength, 4),
            "z_min": round(bb.ZMin, 4),
            "z_max": round(bb.ZMax, 4),
        },
        "largest_planar_solid_pcb_substrate_mm": (
            {
                "x_len": round(pcb_solid.XLength, 4),
                "y_len": round(pcb_solid.YLength, 4),
                "z_len": round(pcb_solid.ZLength, 4),
                "z_min": round(pcb_solid.ZMin, 4),
                "z_max": round(pcb_solid.ZMax, 4),
            }
            if pcb_solid
            else None
        ),
        "solids_count": len(solids),
        "faces_count": len(sh.Faces),
        "volume_mm3": round(sh.Volume, 3),
    }

out_path = f"{SCRATCH}/eda04_t06_freecad_ab_and_temple.json"
with open(out_path, "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=2, ensure_ascii=False)
    f.write("\n")
print(json.dumps(out, indent=2, ensure_ascii=False))
