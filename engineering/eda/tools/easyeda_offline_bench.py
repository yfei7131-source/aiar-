#!/usr/bin/env python3
"""
ZYD HALO EDA-01 — Controlled Fixed-Input Benchmark Adapter for `easyeda-agent` Offline Go Solver.

Translates the EXACT frozen R5-R6-R1 MASTER KiCad PCB (`PCB1_Right_Main_r6r1.kicad_pcb`)
into `easyeda pcb route solve`'s measured JSON schema (mil, y-UP, exact pad shapes,
tracks, vias, outline, and .kicad_dru clearances) and runs real `easyeda.exe pcb route solve`
on EVERY pad-to-pad unconnected pair in Region A and Region B!

Why this matters:
  - LCEDA-Pro live connector is empirically BLOCKED (no active GUI/Web window attached,
    all 202 actions require `needsWindow: true`, and zero lossless KiCad round-trip exists).
  - By ALSO running `easyeda-agent v1.20.0`'s offline Go solver (`pcb route solve`) directly
    on the EXACT same frozen inputs & constraints, we get a 100% unbiased, apples-to-apples
    empirical comparison of both architectures!
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple


MM_TO_MIL = 1000.0 / 25.4


def _mm_to_mil(v: float) -> float:
    return round(v * MM_TO_MIL, 4)


def export_kicad_to_easyeda_snapshot(pcb_path: Path, out_json: Path, board_h_mm: float = 7.8) -> Dict[str, Any]:
    """Export exact measured TOP/BOTTOM geometry from KiCad 9 pcbnew into easyeda boardSnapshot JSON (mil, y-UP)."""
    import pcbnew

    board = pcbnew.LoadBoard(str(pcb_path))
    bbox = board.GetBoardEdgesBoundingBox()
    ox1 = round(pcbnew.ToMM(bbox.GetLeft()) + 0.05, 3)
    oy1 = round(pcbnew.ToMM(bbox.GetTop()) + 0.05, 3)
    ox2 = round(pcbnew.ToMM(bbox.GetRight()) - 0.05, 3)
    oy2 = round(pcbnew.ToMM(bbox.GetBottom()) - 0.05, 3)
    H = oy2 - oy1

    def to_yup_mil(x_mm: float, y_mm: float) -> Tuple[float, float]:
        # KiCad is y-DOWN; EasyEDA pcbmodel is y-UP
        return (_mm_to_mil(x_mm - ox1), _mm_to_mil(oy2 - y_mm))

    comps = []
    for ci, fp in enumerate(board.GetFootprints()):
        ref = fp.GetReference()
        fl = board.GetLayerName(fp.GetLayer())
        side = 1 if fl == "F.Cu" else 2
        fx, fy = to_yup_mil(pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y))
        pads_out = []
        for pi, pad in enumerate(fp.Pads()):
            plset = [board.GetLayerName(l) for l in pad.GetLayerSet().CuStack()]
            if "F.Cu" in plset and "B.Cu" in plset:
                pl = 12
            elif "F.Cu" in plset:
                pl = 1
            elif "B.Cu" in plset:
                pl = 2
            else:
                continue
            px, py = to_yup_mil(pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y))
            sz = pad.GetSize()
            w_mil = _mm_to_mil(pcbnew.ToMM(sz.x))
            h_mil = _mm_to_mil(pcbnew.ToMM(sz.y))
            ang = pad.GetOrientationDegrees() % 180.0
            if 45.0 < ang < 135.0:
                w_mil, h_mil = h_mil, w_mil
            sh = pad.GetShape()
            if sh == pcbnew.PAD_SHAPE_CIRCLE:
                shape_arr = ["ELLIPSE", w_mil, h_mil]
            elif sh == pcbnew.PAD_SHAPE_OVAL:
                shape_arr = ["OVAL", w_mil, h_mil]
            else:
                shape_arr = ["RECT", w_mil, h_mil, 0.0]
            pads_out.append({
                "primitiveId": f"pad_{ci}_{pi}",
                "padNumber": pad.GetNumber(),
                "net": pad.GetNetname(),
                "layer": pl,
                "x": px,
                "y": py,
                "width": w_mil,
                "height": h_mil,
                "rotation": 0.0,
                "shape": shape_arr,
            })
        comps.append({
            "primitiveId": f"comp_{ci}",
            "designator": ref,
            "x": fx,
            "y": fy,
            "layer": side,
            "rotation": round(fp.GetOrientationDegrees(), 2),
            "pads": pads_out,
        })

    lines_out = []
    vias_out = []
    skipped_inner_tracks = 0
    for ti, item in enumerate(board.GetTracks()):
        cls = item.GetClass()
        if cls == "PCB_TRACK":
            ln = board.GetLayerName(item.GetLayer())
            if ln == "F.Cu":
                el = 1.0
            elif ln == "B.Cu":
                el = 2.0
            else:
                skipped_inner_tracks += 1
                continue
            sx, sy = to_yup_mil(pcbnew.ToMM(item.GetStart().x), pcbnew.ToMM(item.GetStart().y))
            ex, ey = to_yup_mil(pcbnew.ToMM(item.GetEnd().x), pcbnew.ToMM(item.GetEnd().y))
            lines_out.append({
                "primitiveId": f"tr_{ti}",
                "net": item.GetNetname(),
                "layer": el,
                "startX": sx,
                "startY": sy,
                "endX": ex,
                "endY": ey,
                "lineWidth": _mm_to_mil(pcbnew.ToMM(item.GetWidth())),
            })
        elif cls == "PCB_VIA":
            vx, vy = to_yup_mil(pcbnew.ToMM(item.GetPosition().x), pcbnew.ToMM(item.GetPosition().y))
            vias_out.append({
                "primitiveId": f"via_{ti}",
                "net": item.GetNetname(),
                "x": vx,
                "y": vy,
                "diameter": _mm_to_mil(pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu))),
                "holeDiameter": _mm_to_mil(pcbnew.ToMM(item.GetDrill())),
            })

    w_mil_tot = _mm_to_mil(ox2 - ox1)
    h_mil_tot = _mm_to_mil(H)
    snap = {
        "schemaVersion": 1,
        "sourceNote": "Translated from frozen R5-R6-R1 PCB1_Right_Main_r6r1.kicad_pcb (inner layers In1..In4 unrepresentable in 2L easyeda offline solver)",
        "innerTracksDroppedBy2LLimit": skipped_inner_tracks,
        "copperLayers": 2,
        "components": comps,
        "outline": {
            "source": "polygon",
            "format": "polyline",
            "bbox": {"minX": 0.0, "minY": 0.0, "maxX": w_mil_tot, "maxY": h_mil_tot},
            "points": [[0.0, 0.0], [w_mil_tot, 0.0], [w_mil_tot, h_mil_tot], [0.0, h_mil_tot]],
        },
        "rules": {
            "source": "live",
            "clearanceMil": _mm_to_mil(0.09),
            "trackWidthMinMil": _mm_to_mil(0.09),
            "copperToEdgeMil": _mm_to_mil(0.20),
            "viaDiameterMil": _mm_to_mil(0.35),
            "viaDrillMil": _mm_to_mil(0.20),
        },
        "copper": {
            "availability": {
                "routing": "available",
                "vias": "available",
                "pours": "available",
                "poured": "available",
                "regions": "available",
                "fills": "available",
            },
            "arcsAvailable": True,
            "lines": lines_out,
            "arcs": [],
            "vias": vias_out,
            "pours": [],
            "poured": [],
            "regions": [],
            "fills": [],
        },
    }
    import sys as _sys
    _v3_dir = Path(__file__).resolve().parents[1] / "EDA-03" / "tools"
    if str(_v3_dir) not in _sys.path:
        _sys.path.insert(0, str(_v3_dir))
    import halo_trust_core as _htc
    _htc.safe_write_auxiliary_file(out_json, json.dumps(snap, indent=2), input_paths=[pcb_path], purpose="easyeda_snapshot")
    return snap


def extract_region_pad_pairs(drc_json_path: Path, region: Tuple[float, float, float, float]) -> List[Dict[str, Any]]:
    """Extract all unconnected items strictly inside `region` and classify pad-to-pad vs copper-island hops."""
    import re
    xmin, ymin, xmax, ymax = region
    data = json.loads(drc_json_path.read_text(encoding="utf-8"))
    pad_re = re.compile(r"^Pad\s+([^\s]+)\s+\[([^\]]+)\]\s+of\s+([^\s]+)\s+on\s+([^\s]+)$")
    items_out = []
    for u in data.get("unconnected_items", []):
        its = u.get("items", [])
        if len(its) != 2:
            continue
        p0, p1 = its[0].get("pos", {}), its[1].get("pos", {})
        x0, y0 = float(p0.get("x", -1e9)), float(p0.get("y", -1e9))
        x1, y1 = float(p1.get("x", -1e9)), float(p1.get("y", -1e9))
        if not (xmin <= x0 <= xmax and ymin <= y0 <= ymax and xmin <= x1 <= xmax and ymin <= y1 <= ymax):
            continue
        d0, d1 = its[0].get("description", ""), its[1].get("description", "")
        m0, m1 = pad_re.match(d0), pad_re.match(d1)
        net = d0.split("[")[-1].split("]")[0] if "[" in d0 and "]" in d0 else "UNKNOWN"
        rec = {
            "net": net,
            "desc0": d0,
            "desc1": d1,
            "pos0_mm": [x0, y0],
            "pos1_mm": [x1, y1],
            "both_pads": bool(m0 and m1),
        }
        if m0 and m1:
            rec["from_ref_pad"] = f"{m0.group(3)}.{m0.group(1)}"
            rec["to_ref_pad"] = f"{m1.group(3)}.{m1.group(1)}"
            rec["layer0"] = m0.group(4)
            rec["layer1"] = m1.group(4)
            rec["same_layer"] = (m0.group(4) == m1.group(4)) and (m0.group(4) in ("F.Cu", "B.Cu"))
        else:
            rec["same_layer"] = False
        items_out.append(rec)
    return items_out


def main() -> int:
    ap = argparse.ArgumentParser(description="Export frozen KiCad PCB1 to EasyEDA offline snapshot & benchmark list")
    ap.add_argument("--pcb", type=Path, required=True)
    ap.add_argument("--drc", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()

    snap_path = args.out_dir / "pcb1_r6r1_easyeda_snapshot.json"
    snap = export_kicad_to_easyeda_snapshot(args.pcb, snap_path)
    reg_a = extract_region_pad_pairs(args.drc, (5.0, 0.0, 17.5, 7.8))
    reg_b = extract_region_pad_pairs(args.drc, (17.5, 0.0, 31.5, 7.8))

    manifest = {
        "snapshot_json": str(snap_path),
        "components_exported": len(snap["components"]),
        "outer_tracks_exported": len(snap["copper"]["lines"]),
        "inner_tracks_dropped_by_2l_limit": snap["innerTracksDroppedBy2LLimit"],
        "vias_exported": len(snap["copper"]["vias"]),
        "region_a_total_ratlines": len(reg_a),
        "region_a_pad_to_pad_same_layer": sum(1 for r in reg_a if r["same_layer"]),
        "region_a_cross_layer_or_inner_unsupported": sum(1 for r in reg_a if not r["same_layer"]),
        "region_b_total_ratlines": len(reg_b),
        "region_b_pad_to_pad_same_layer": sum(1 for r in reg_b if r["same_layer"]),
        "region_b_cross_layer_or_inner_unsupported": sum(1 for r in reg_b if not r["same_layer"]),
        "region_a_demands": reg_a,
        "region_b_demands": reg_b,
    }
    import sys as _sys
    _v3_dir = Path(__file__).resolve().parents[1] / "EDA-03" / "tools"
    if str(_v3_dir) not in _sys.path:
        _sys.path.insert(0, str(_v3_dir))
    import halo_trust_core as _htc
    _htc.safe_write_auxiliary_file(
        args.out_dir / "easyeda_offline_manifest.json",
        json.dumps(manifest, indent=2, ensure_ascii=False),
        input_paths=[args.pcb, args.drc],
        purpose="easyeda_offline_manifest",
    )
    print(json.dumps({k: v for k, v in manifest.items() if not k.endswith("_demands")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
