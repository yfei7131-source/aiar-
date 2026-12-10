#!/usr/bin/env python3
"""
IC01-R1-V-04 | Read-Only Native KiCad 9.0.9 (pcbnew) Formal 3-Board PCB Extractor
Strictly READ-ONLY on frozen formal PCB commit 1db37ef340f7be0386f54af3e274f8d554732c5b.
Extracts all 338 formal footprints (PCB1=183, PCB2=139, PCB3=16), exact native courtyard
and pad bounding boxes, through-board NPTH acoustic vents + B.Fab silicone gasket keepouts
(H_MK1_ACOUSTIC, H_MK2_ACOUSTIC), and formal KiCad design rules.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pcbnew

FORMAL_COMMIT = "1db37ef340f7be0386f54af3e274f8d554732c5b"
FORMAL_FILES = {
    "PCB1": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb",
    "PCB2": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb",
    "PCB3": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb",
}
EXPECTED_SHA256 = {
    "PCB1": "bbd20f8380f6b4416cc7912498df9bacb7699bcb8eff7077da60b42229607b9d",
    "PCB2": "3f322211c6956d5477adf6ad707211da81c9a210692300f64947ebf28eff8992",
    "PCB3": "86c5c84f3a42c59dab76a3557afff309b4793eb9af85261aef14b4e9c2281ab1",
}


def mm(nm_val):
    return round(pcbnew.ToMM(nm_val), 4)


def bbox_to_list(b):
    return [mm(b.GetLeft()), mm(b.GetTop()), mm(b.GetRight()), mm(b.GetBottom())]


def resolve_git_dir(repo_root: Path) -> str:
    """Resolve .git directory cleanly even when WSL2 reads a Windows-created git worktree."""
    dot_git = repo_root / ".git"
    if dot_git.is_dir():
        return str(dot_git)
    if dot_git.is_file():
        txt = dot_git.read_text(encoding="utf-8").strip()
        if txt.startswith("gitdir:"):
            raw = txt.split("gitdir:", 1)[1].strip()
            if len(raw) >= 2 and raw[1] == ":":
                drv = raw[0].lower()
                raw = f"/mnt/{drv}/" + raw[2:].lstrip("/\\").replace("\\", "/")
            # Common object store is parent of /worktrees/<name>
            if "/worktrees/" in raw:
                return raw.split("/worktrees/")[0]
            return raw
    return str(dot_git)


def main():
    script_dir = Path(__file__).resolve().parent
    out_dir = script_dir.parent
    repo_root = out_dir.parents[2]
    git_dir = resolve_git_dir(repo_root)
    out_json = out_dir / "kicad9_formal_3boards_extracted.json"

    out = {
        "schema_version": "R1V_KICAD9_FORMAL_RO_EXTRACT_v1.0",
        "kicad_version": pcbnew.Version(),
        "formal_commit": FORMAL_COMMIT,
        "read_only_guarantee": "Exported from git object store into ephemeral /tmp dir; formal repo PCBs untouched.",
        "boards": {},
    }

    with tempfile.TemporaryDirectory(prefix="halo_r1v_kicad9_ro_") as tmpdir:
        for bid, rel_path in FORMAL_FILES.items():
            raw = subprocess.check_output(
                ["git", f"--git-dir={git_dir}", "show", f"{FORMAL_COMMIT}:{rel_path}"]
            )
            sha = hashlib.sha256(raw).hexdigest()
            assert sha == EXPECTED_SHA256[bid], f"SHA256 mismatch for {bid}: {sha} != {EXPECTED_SHA256[bid]}"
            tmp_pcb = Path(tmpdir) / f"{bid}.kicad_pcb"
            tmp_pcb.write_bytes(raw)

            board = pcbnew.LoadBoard(str(tmp_pcb))
            ds = board.GetDesignSettings()
            ec_xs, ec_ys = [], []
            for d in board.GetDrawings():
                if d.GetLayerName() == "Edge.Cuts":
                    s, e = d.GetStart(), d.GetEnd()
                    ec_xs.extend([s.x, e.x])
                    ec_ys.extend([s.y, e.y])
            ox, oy = min(ec_xs), min(ec_ys)
            bw_nm, bh_nm = max(ec_xs) - ox, max(ec_ys) - oy

            fps_out = []
            for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
                ref = fp.GetReference()
                val = fp.GetValue()
                fpid = str(fp.GetFPIDAsString())
                lay = board.GetLayerName(fp.GetLayer())
                pos = fp.GetPosition()
                x = mm(pos.x - ox)
                y = mm(pos.y - oy)
                rot = round(fp.GetOrientationDegrees(), 3)

                # Pad bounding box + individual pads (for DFM opposite-layer TH via collision checks!)
                px0 = py0 = 1e18
                px1 = py1 = -1e18
                pads_list = []
                npth_drills = []
                for p in fp.Pads():
                    pb = p.GetBoundingBox()
                    lx0, ly0, lx1, ly1 = mm(pb.GetLeft() - ox), mm(pb.GetTop() - oy), mm(pb.GetRight() - ox), mm(pb.GetBottom() - oy)
                    px0, py0 = min(px0, lx0), min(py0, ly0)
                    px1, py1 = max(px1, lx1), max(py1, ly1)
                    ppos = p.GetPosition()
                    dsz = p.GetDrillSize()
                    pads_list.append({
                        "num": p.GetNumber(),
                        "attr": int(p.GetAttribute()),
                        "x_mm": mm(ppos.x - ox),
                        "y_mm": mm(ppos.y - oy),
                        "bbox_mm": [lx0, ly0, lx1, ly1],
                        "drill_mm": [mm(dsz.x), mm(dsz.y)],
                    })
                    if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH and dsz.x > 0:
                        npth_drills.append({
                            "x_mm": mm(ppos.x - ox),
                            "y_mm": mm(ppos.y - oy),
                            "drill_dia_mm": mm(dsz.x),
                        })
                pad_bbox = [round(px0, 4), round(py0, 4), round(px1, 4), round(py1, 4)] if px0 < 1e17 else None

                # Native F.Courtyard / B.Courtyard bounding box + B.Fab circles (acoustic gasket keepouts)
                cx0 = cy0 = 1e18
                cx1 = cy1 = -1e18
                bfab_circles = []
                for g in fp.GraphicalItems():
                    glay = board.GetLayerName(g.GetLayer())
                    if glay in ("F.Courtyard", "B.Courtyard"):
                        gb = g.GetBoundingBox()
                        cx0 = min(cx0, mm(gb.GetLeft() - ox))
                        cy0 = min(cy0, mm(gb.GetTop() - oy))
                        cx1 = max(cx1, mm(gb.GetRight() - ox))
                        cy1 = max(cy1, mm(gb.GetBottom() - oy))
                    elif glay == "B.Fab" and g.GetShape() == pcbnew.SHAPE_T_CIRCLE:
                        rad = mm(g.GetRadius())
                        if rad > 0:
                            ctr = g.GetCenter()
                            bfab_circles.append({
                                "layer": glay,
                                "cx_mm": mm(ctr.x - ox),
                                "cy_mm": mm(ctr.y - oy),
                                "radius_mm": rad,
                                "diameter_mm": round(2.0 * rad, 4),
                            })
                crt_bbox = [round(cx0, 4), round(cy0, 4), round(cx1, 4), round(cy1, 4)] if cx0 < 1e17 else None

                if crt_bbox and pad_bbox:
                    union_bbox = [
                        round(min(crt_bbox[0], pad_bbox[0]), 4),
                        round(min(crt_bbox[1], pad_bbox[1]), 4),
                        round(max(crt_bbox[2], pad_bbox[2]), 4),
                        round(max(crt_bbox[3], pad_bbox[3]), 4),
                    ]
                else:
                    union_bbox = crt_bbox or pad_bbox or [x, y, x, y]

                fps_out.append({
                    "ref": ref,
                    "value": val,
                    "fpid": fpid,
                    "description": fp.GetLibDescription() if hasattr(fp, "GetLibDescription") else "",
                    "layer": lay,
                    "x_mm": x,
                    "y_mm": y,
                    "rot_deg": rot,
                    "pad_count": len(pads_list),
                    "pad_bbox_mm": pad_bbox,
                    "crt_bbox_mm": crt_bbox,
                    "union_crt_pad_bbox_mm": union_bbox,
                    "npth_drills": npth_drills,
                    "bfab_circles": bfab_circles,
                    "pads": pads_list,
                })

            out["boards"][bid] = {
                "repo_rel_path": rel_path,
                "sha256": sha,
                "bytes": len(raw),
                "copper_layers": board.GetCopperLayerCount(),
                "board_thickness_mm": mm(ds.GetBoardThickness()),
                "outline_origin_mm": [mm(ox), mm(oy)],
                "outline_size_mm": [mm(bw_nm), mm(bh_nm)],
                "design_rules_mm": {
                    "min_track_width_mm": mm(ds.m_TrackMinWidth),
                    "min_clearance_mm": mm(ds.m_MinClearance),
                    "min_via_diameter_mm": mm(ds.m_ViasMinSize),
                    "min_via_drill_mm": mm(ds.m_MinThroughDrill),
                    "min_microvia_dia_mm": mm(ds.m_MicroViasMinSize),
                    "min_microvia_drill_mm": mm(ds.m_MicroViasMinDrill),
                    "solder_mask_min_width_mm": mm(ds.m_SolderMaskMinWidth),
                },
                "footprint_count": len(fps_out),
                "crt_present_count": sum(1 for f in fps_out if f["crt_bbox_mm"] is not None),
                "footprints": fps_out,
            }
            print(
                f"[KiCad {pcbnew.Version()}] {bid}: {len(fps_out)} FPs "
                f"(crt={out['boards'][bid]['crt_present_count']}), "
                f"outline={out['boards'][bid]['outline_size_mm']}, "
                f"layers={board.GetCopperLayerCount()}L {mm(ds.GetBoardThickness())}mm, "
                f"via_min={mm(ds.m_MinThroughDrill)}/{mm(ds.m_ViasMinSize)}mm, "
                f"sha256={sha[:12]}..."
            )

    out_json.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"SAVED -> {out_json} ({out_json.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
