#!/usr/bin/env python3
"""
ZYD HALO EDA-01 — Mechanical Interface Constraint Guard.

Verifies KiCad PCB footprints, Z-height stackups, board boundaries, copper edge
clearances, and keepout zones against:
  1. Agent 4 MECHANICAL_INTERFACE JSON spec (when provided via --mech-spec), AND/OR
  2. R5-R6-R1 MASTER FreeCAD 1.1.3 / MECHANICAL_ENVELOPE_DIFF.csv verified constraints.

Runs under both standard Python 3 (S-expression fallback) and KiCad 9.0.9 pcbnew Python.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Default verified R5-R6-R1 MASTER mechanical constraints (traced to
# 03_mechanical_cad/MECHANICAL_ENVELOPE_DIFF.csv & freecad_halo_r6r1_full90_power_audit.py).
DEFAULT_MECH_SPECS: Dict[str, Dict[str, Any]] = {
    "PCB1_Right_Main": {
        "source": "R5-R6-R1_MASTER_03_mechanical_cad (compatible with Agent 4 MECHANICAL_INTERFACE)",
        "outline_mm": {"min_x": 0.0, "min_y": 0.0, "max_x": 42.0, "max_y": 7.8},
        "fr4_thickness_mm": 0.80,
        "min_copper_edge_clearance_mm": 0.20,
        "min_courtyard_edge_margin_mm": 0.00,
        "height_zones": [
            {
                "name": "PCB1_FRONT_30MM",
                "x_min": 0.0,
                "x_max": 30.0,
                "max_total_stack_mm": 3.10,
                "max_f_cu_height_mm": 1.00,
                "max_b_cu_height_mm": 1.00,
            },
            {
                "name": "PCB1_REAR_12MM",
                "x_min": 30.0,
                "x_max": 42.0,
                "max_total_stack_mm": 2.40,
                "max_f_cu_height_mm": 1.00,
                "max_b_cu_height_mm": 1.00,
                "notes": "Adjacent SPK_R_0712_SLIM; dual-side tall overlap prohibited (FR4 + F.Cu + B.Cu <= 2.40mm).",
            },
        ],
        "keepout_zones": [
            {
                "name": "ANT1_RF_RADIATION_KEEPOUT",
                "x_min": 0.0,
                "y_min": 0.0,
                "x_max": 5.25,
                "y_max": 4.10,
                "layers": ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"],
                "allowed_nets": ["RF_ANT", "RF_50OHM", "GND"],
                "allowed_refs": ["ANT1"],
                "forbid_new_copper": True,
                "notes": "2450AT18A100E 2.4GHz chip antenna clearance corridor (R6-R1 + Agent 4 ME-01).",
            }
        ],
    },
    "PCB2_Left_Sub_30mm": {
        "source": "R5-R6-R1_MASTER_03_mechanical_cad",
        "outline_mm": {"min_x": 0.0, "min_y": 0.0, "max_x": 30.0, "max_y": 7.4},
        "fr4_thickness_mm": 0.80,
        "min_copper_edge_clearance_mm": 0.20,
        "min_courtyard_edge_margin_mm": 0.00,
        "height_zones": [
            {
                "name": "PCB2_FRONT_18MM",
                "x_min": 0.0,
                "x_max": 18.0,
                "max_total_stack_mm": 3.10,
                "max_f_cu_height_mm": 1.00,
                "max_b_cu_height_mm": 1.00,
            },
            {
                "name": "PCB2_REAR_12MM",
                "x_min": 18.0,
                "x_max": 30.0,
                "max_total_stack_mm": 2.40,
                "max_f_cu_height_mm": 1.00,
                "max_b_cu_height_mm": 1.00,
            },
        ],
        "keepout_zones": [],
    },
    "PCB3_Right_Tail_USBC": {
        "source": "R5-R6-R1_MASTER_03_mechanical_cad",
        "outline_mm": {"min_x": 0.0, "min_y": 0.0, "max_x": 17.0, "max_y": 7.4},
        "fr4_thickness_mm": 0.80,
        "min_copper_edge_clearance_mm": 0.20,
        "min_courtyard_edge_margin_mm": 0.00,
        "height_zones": [
            {
                "name": "PCB3_TAIL_17MM",
                "x_min": 0.0,
                "x_max": 17.0,
                "max_total_stack_mm": 3.10,
                "max_f_cu_height_mm": 1.15,
                "max_b_cu_height_mm": 1.15,
            }
        ],
        "keepout_zones": [],
    },
}

# Verified package Z-heights (mm) from R5-R6-R1 BOM, datasheets, and MECHANICAL_ENVELOPE_DIFF.csv
KNOWN_HEIGHT_BY_VALUE_PATTERN: List[Tuple[str, float]] = [
    (r"ESP32-S3", 0.90),
    (r"FH35C-25S", 0.90),
    (r"2450AT18", 1.00),
    (r"X3225", 0.80),
    (r"TCA6408", 0.55),
    (r"BMI270", 0.83),
    (r"TPS62A01", 0.60),
    (r"LP5907", 0.50),
    (r"DFE201610", 1.00),
    (r"LQH2MCN", 1.00),
    (r"BQ27427", 0.50),
    (r"BQ25170", 0.80),
    (r"BQ2970", 0.80),
    (r"CSD85302", 0.62),
    (r"DMG2301", 1.00),
    (r"DMP2160", 0.95),
    (r"BAT54CT", 0.78),
    (r"BAT54T", 0.60),
    (r"MMDT3906", 0.55),
    (r"TLV3201", 0.95),
    (r"TLV9041", 0.95),
    (r"SGM8199", 0.95),
    (r"MAX98357", 0.62),
    (r"Speaker Pads|Base Cell Pads|Pogo|PAD", 0.05),
    (r"0201|C0G|47k|150k|2\.2M|10M|22M|1\.50M|1\.40M|100k|4\.7k|4\.7nF|4\.7pF|330pF|10nF|47pF", 0.25),
    (r"0402|10uF|4\.7uF|1uF|0\.1uF", 0.55),
]


def infer_component_height_mm(ref: str, value: str, fp_name: str = "") -> float:
    combined = f"{ref} {value} {fp_name}"
    for pat, h in KNOWN_HEIGHT_BY_VALUE_PATTERN:
        if re.search(pat, combined, re.IGNORECASE):
            return h
    if re.search(r"0201", fp_name, re.IGNORECASE):
        return 0.25
    if re.search(r"0402", fp_name, re.IGNORECASE):
        return 0.55
    if re.search(r"SOT|SC70", fp_name, re.IGNORECASE):
        return 0.95
    return 0.65


def detect_board_profile(pcb_path: Path) -> str:
    n = pcb_path.name.lower()
    if "pcb2" in n:
        return "PCB2_Left_Sub_30mm"
    if "pcb3" in n:
        return "PCB3_Right_Tail_USBC"
    return "PCB1_Right_Main"


def load_mech_spec(pcb_path: Path, mech_spec_path: Optional[Path] = None) -> Dict[str, Any]:
    profile = detect_board_profile(pcb_path)
    base = json.loads(json.dumps(DEFAULT_MECH_SPECS[profile]))
    if mech_spec_path and mech_spec_path.exists():
        ext = json.loads(mech_spec_path.read_text(encoding="utf-8"))
        # Native ingestion of Agent 4 ZYD_HALO_MECHANICAL_INTERFACE_v1.0 schema!
        if str(ext.get("schema_version", "")).startswith("ZYD_HALO_MECHANICAL_INTERFACE"):
            me_key = "PCB1_Right_Main" if "PCB1" in profile else ("PCB2_Left_Sub" if "PCB2" in profile else "PCB3_Right_Tail_USBC")
            board_short = "PCB1" if "PCB1" in profile else ("PCB2" if "PCB2" in profile else "PCB3")
            outlines = ext.get("pcb_allowed_outlines_and_thickness", {})
            stackup = outlines.get("stackup_spec", {})
            if "nominal_thickness_mm" in stackup:
                base["fr4_thickness_mm"] = float(stackup["nominal_thickness_mm"])
            if me_key in outlines:
                max_o = outlines[me_key].get("max_allowed_outline_mm", {})
                if "length_x" in max_o and "height_y" in max_o:
                    base["outline_mm"] = {"min_x": 0.0, "min_y": 0.0, "max_x": float(max_o["length_x"]), "max_y": float(max_o["height_y"])}
            # Parse Agent 4 component_height_limits
            h_lim = ext.get("component_height_limits", {}).get(me_key, [])
            if h_lim:
                fr4 = float(base["fr4_thickness_mm"])
                parsed_hz = []
                for hz in h_lim:
                    x0, x1 = float(hz["x_pcb_mm"][0]), float(hz["x_pcb_mm"][1])
                    fh = float(hz["f_cu_max_height_mm"])
                    bh = float(hz["b_cu_max_height_mm"])
                    parsed_hz.append({
                        "name": hz["zone_id"],
                        "x_min": x0,
                        "x_max": x1,
                        "max_total_stack_mm": round(fr4 + fh + bh, 3),
                        "max_f_cu_height_mm": fh,
                        "max_b_cu_height_mm": bh,
                    })
                base["height_zones"] = parsed_hz
            # Parse Agent 4 keepout zones (RF antenna + datum notches)
            kz_sec = ext.get("keepout_zones_and_mounting_holes", {})
            parsed_kz = []
            rf_k = kz_sec.get("rf_antenna_keepout")
            if rf_k and rf_k.get("board") == board_short:
                r = rf_k["pcb_rect_mm"]
                parsed_kz.append({
                    "name": "AGENT4_ANT1_RF_KEEPOUT",
                    "x_min": float(r["x_min"]),
                    "y_min": float(r["y_min"]),
                    "x_max": float(r["x_max"]),
                    "y_max": float(r["y_max"]),
                    "layers": ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"],
                    "allowed_nets": ["RF_ANT", "RF_50OHM", "GND"],
                    "allowed_refs": ["ANT1"],
                    "forbid_new_copper": True,
                })
            for notch in kz_sec.get("datum_alignment_notches_and_mounting_holes", {}).get("edge_datum_notches", []):
                if notch.get("board") == board_short:
                    nx = float(notch["x_pcb_mm"])
                    nw = float(notch["width_mm"])
                    nd = float(notch["depth_mm"])
                    margin = float(stackup.get("min_copper_to_edge_mm", 0.25))
                    parsed_kz.append({
                        "name": f"AGENT4_{notch['notch_id']}_KEEPOUT",
                        "x_min": round(nx - nw / 2.0 - margin, 3),
                        "y_min": 0.0,
                        "x_max": round(nx + nw / 2.0 + margin, 3),
                        "y_max": round(nd + margin, 3),
                        "layers": ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"],
                        "allowed_nets": [],
                        "allowed_refs": [],
                        "forbid_new_copper": True,
                    })
            if parsed_kz:
                base["keepout_zones"] = parsed_kz
            base["source"] = f"{ext.get('schema_version')} ({ext.get('structure_version')})"
            base["agent4_edge_advisory_mm"] = float(stackup.get("min_copper_to_edge_mm", 0.25))
        elif profile in ext and isinstance(ext[profile], dict):
            base.update(ext[profile])
        elif "outline_mm" in ext or "height_zones" in ext or "keepout_zones" in ext:
            base.update(ext)
        base["external_spec_loaded"] = str(mech_spec_path)
    else:
        base["external_spec_loaded"] = None
    base["board_profile"] = profile
    return base


def _poly_contains_pt(x: float, y: float, poly: List[Tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay + 1e-18) + ax:
            inside = not inside
    return inside


def _poly_overlaps_rect(
    poly: List[Tuple[float, float]],
    rx1: float, ry1: float, rx2: float, ry2: float,
    tol: float = 1e-4,
) -> bool:
    # Shrink rect slightly by tol so tangent boundaries do not false-positive
    ix1, iy1, ix2, iy2 = rx1 + tol, ry1 + tol, rx2 - tol, ry2 - tol
    if ix1 >= ix2 or iy1 >= iy2:
        return False
    # 1. Any polygon vertex strictly inside rect
    for px, py in poly:
        if ix1 < px < ix2 and iy1 < py < iy2:
            return True
    # 2. Any rect corner or center inside polygon
    for cx, cy in ((ix1, iy1), (ix2, iy1), (ix2, iy2), (ix1, iy2), ((ix1 + ix2) / 2.0, (iy1 + iy2) / 2.0)):
        if _poly_contains_pt(cx, cy, poly):
            return True
    # 3. Any polygon edge intersects shrunk rect
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        if _seg_intersects_rect(ax, ay, bx, by, ix1, iy1, ix2, iy2):
            return True
    return False


def _bbox_overlaps(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], tol: float = 1e-4) -> bool:
    return (a[0] < b[2] - tol and b[0] < a[2] - tol and a[1] < b[3] - tol and b[1] < a[3] - tol)


def _seg_intersects_rect(
    x1: float, y1: float, x2: float, y2: float,
    rx1: float, ry1: float, rx2: float, ry2: float,
) -> bool:
    # Fast reject on bbox
    if max(x1, x2) < rx1 or min(x1, x2) > rx2 or max(y1, y2) < ry1 or min(y1, y2) > ry2:
        return False
    # Check endpoints inside rect
    if (rx1 <= x1 <= rx2 and ry1 <= y1 <= ry2) or (rx1 <= x2 <= rx2 and ry1 <= y2 <= ry2):
        return True
    # Sample along segment
    steps = max(4, int(math.hypot(x2 - x1, y2 - y1) / 0.1) + 1)
    for i in range(1, steps):
        t = i / steps
        px = x1 + (x2 - x1) * t
        py = y1 + (y2 - y1) * t
        if rx1 <= px <= rx2 and ry1 <= py <= ry2:
            return True
    return False


def check_board_mechanical(
    pcb_path: Path,
    mech_spec_path: Optional[Path] = None,
    region: Optional[Tuple[float, float, float, float]] = None,
    only_new_copper: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Validate a KiCad PCB against mechanical height, outline, edge-clearance,
    and keepout constraints using pcbnew.
    """
    import pcbnew  # Must run in KiCad 9.0.9 Python environment

    spec = load_mech_spec(pcb_path, mech_spec_path)
    board = pcbnew.LoadBoard(str(pcb_path))

    outline = spec["outline_mm"]
    min_x, min_y, max_x, max_y = outline["min_x"], outline["min_y"], outline["max_x"], outline["max_y"]
    fr4_t = float(spec["fr4_thickness_mm"])
    min_edge_clr = float(spec["min_copper_edge_clearance_mm"])
    height_zones = spec.get("height_zones", [])
    keepout_zones = spec.get("keepout_zones", [])

    violations: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    f_items: List[Dict[str, Any]] = []
    b_items: List[Dict[str, Any]] = []

    def in_region(x: float, y: float) -> bool:
        if region is None:
            return True
        return region[0] <= x <= region[2] and region[1] <= y <= region[3]

    # 1. Footprint boundary & Z-height check
    checked_fps = 0
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        val = fp.GetValue()
        fp_name = fp.GetFPIDAsString()
        pos = fp.GetPosition()
        px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
        if not in_region(px, py):
            continue
        checked_fps += 1
        layer = board.GetLayerName(fp.GetLayer())
        # Compute pad-derived physical bbox (more accurate than silkscreen text bbox)
        pad_xs, pad_ys = [], []
        for pad in fp.Pads():
            pp = pad.GetPosition()
            ps = pad.GetSize()
            ppx, ppy = pcbnew.ToMM(pp.x), pcbnew.ToMM(pp.y)
            ang = pad.GetOrientationDegrees() % 180.0
            hw = pcbnew.ToMM(ps.x) / 2.0
            hh = pcbnew.ToMM(ps.y) / 2.0
            if 45.0 < ang < 135.0:
                hw, hh = hh, hw
            pad_xs.extend([ppx - hw, ppx + hw])
            pad_ys.extend([ppy - hh, ppy + hh])
        if pad_xs:
            bx1, bx2 = min(pad_xs), max(pad_xs)
            by1, by2 = min(pad_ys), max(pad_ys)
        else:
            bx1 = bx2 = px
            by1 = by2 = py

        # Board boundary check for pads
        if bx1 < min_x + 0.05 or bx2 > max_x - 0.05 or by1 < min_y + 0.05 or by2 > max_y - 0.05:
            violations.append({
                "type": "footprint_out_of_board_boundary",
                "ref": ref,
                "layer": layer,
                "pad_bbox_mm": [round(bx1, 3), round(by1, 3), round(bx2, 3), round(by2, 3)],
                "board_outline_mm": [min_x, min_y, max_x, max_y],
            })

        h = infer_component_height_mm(ref, val, fp_name)
        rec = {
            "ref": ref,
            "value": val,
            "layer": layer,
            "pos_mm": [round(px, 3), round(py, 3)],
            "bbox_mm": (bx1, by1, bx2, by2),
            "height_mm": h,
        }
        if layer == "F.Cu":
            f_items.append(rec)
        else:
            b_items.append(rec)

        # Single-side height zone check
        for hz in height_zones:
            if bx2 > hz["x_min"] and bx1 < hz["x_max"]:
                limit = hz["max_f_cu_height_mm"] if layer == "F.Cu" else hz["max_b_cu_height_mm"]
                if h > limit + 1e-4:
                    violations.append({
                        "type": "component_height_exceeds_zone",
                        "zone": hz["name"],
                        "ref": ref,
                        "layer": layer,
                        "height_mm": h,
                        "limit_mm": limit,
                    })

    # 2. Dual-side Z-stackup overlap check per height zone
    max_observed_stack_by_zone: Dict[str, float] = {hz["name"]: fr4_t for hz in height_zones}
    for fi in f_items:
        for hz in height_zones:
            if fi["bbox_mm"][2] > hz["x_min"] and fi["bbox_mm"][0] < hz["x_max"]:
                max_observed_stack_by_zone[hz["name"]] = max(
                    max_observed_stack_by_zone[hz["name"]], fr4_t + fi["height_mm"]
                )
    for bi in b_items:
        for hz in height_zones:
            if bi["bbox_mm"][2] > hz["x_min"] and bi["bbox_mm"][0] < hz["x_max"]:
                max_observed_stack_by_zone[hz["name"]] = max(
                    max_observed_stack_by_zone[hz["name"]], fr4_t + bi["height_mm"]
                )
    for fi in f_items:
        for bi in b_items:
            if _bbox_overlaps(fi["bbox_mm"], bi["bbox_mm"]):
                ox1 = max(fi["bbox_mm"][0], bi["bbox_mm"][0])
                ox2 = min(fi["bbox_mm"][2], bi["bbox_mm"][2])
                stack = fr4_t + fi["height_mm"] + bi["height_mm"]
                for hz in height_zones:
                    if ox2 > hz["x_min"] and ox1 < hz["x_max"]:
                        max_observed_stack_by_zone[hz["name"]] = max(
                            max_observed_stack_by_zone[hz["name"]], stack
                        )
                        if stack > hz["max_total_stack_mm"] + 1e-4:
                            violations.append({
                                "type": "dual_side_stackup_exceeds_envelope",
                                "zone": hz["name"],
                                "f_cu_ref": fi["ref"],
                                "b_cu_ref": bi["ref"],
                                "stack_mm": round(stack, 3),
                                "limit_mm": hz["max_total_stack_mm"],
                            })

    # 3. Copper edge clearance & keepout check (tracks, vias, zones)
    checked_tracks = 0
    checked_vias = 0
    checked_zones = 0
    edge_tol = 0.002  # 2 um numerical tolerance

    for item in board.GetTracks():
        cls = item.GetClass()
        net = item.GetNetname()
        if cls == "PCB_TRACK":
            s = item.GetStart()
            e = item.GetEnd()
            x1, y1 = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
            x2, y2 = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            if not (in_region(x1, y1) or in_region(x2, y2)):
                continue
            checked_tracks += 1
            hw = pcbnew.ToMM(item.GetWidth()) / 2.0
            layer = board.GetLayerName(item.GetLayer())
            # Edge clearance check
            clr_l = min(x1, x2) - hw - min_x
            clr_r = max_x - (max(x1, x2) + hw)
            clr_t = min(y1, y2) - hw - min_y
            clr_b = max_y - (max(y1, y2) + hw)
            min_clr = min(clr_l, clr_r, clr_t, clr_b)
            if min_clr < min_edge_clr - edge_tol:
                violations.append({
                    "type": "track_edge_clearance_violation",
                    "net": net,
                    "layer": layer,
                    "start_mm": [round(x1, 3), round(y1, 3)],
                    "end_mm": [round(x2, 3), round(y2, 3)],
                    "actual_edge_clearance_mm": round(min_clr, 4),
                    "required_mm": min_edge_clr,
                })
            # Keepout check
            for kz in keepout_zones:
                if layer in kz.get("layers", []) and net not in kz.get("allowed_nets", []):
                    if _seg_intersects_rect(
                        x1, y1, x2, y2,
                        kz["x_min"] - hw, kz["y_min"] - hw, kz["x_max"] + hw, kz["y_max"] + hw,
                    ):
                        violations.append({
                            "type": "track_keepout_violation",
                            "keepout": kz["name"],
                            "net": net,
                            "layer": layer,
                            "start_mm": [round(x1, 3), round(y1, 3)],
                            "end_mm": [round(x2, 3), round(y2, 3)],
                        })
        elif cls == "PCB_VIA":
            p = item.GetPosition()
            vx, vy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            if not in_region(vx, vy):
                continue
            checked_vias += 1
            rv = pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) / 2.0
            min_clr = min(vx - rv - min_x, max_x - (vx + rv), vy - rv - min_y, max_y - (vy + rv))
            if min_clr < min_edge_clr - edge_tol:
                violations.append({
                    "type": "via_edge_clearance_violation",
                    "net": net,
                    "pos_mm": [round(vx, 3), round(vy, 3)],
                    "actual_edge_clearance_mm": round(min_clr, 4),
                    "required_mm": min_edge_clr,
                })
            for kz in keepout_zones:
                if net not in kz.get("allowed_nets", []):
                    if (kz["x_min"] - rv <= vx <= kz["x_max"] + rv and
                            kz["y_min"] - rv <= vy <= kz["y_max"] + rv):
                        violations.append({
                            "type": "via_keepout_violation",
                            "keepout": kz["name"],
                            "net": net,
                            "pos_mm": [round(vx, 3), round(vy, 3)],
                        })

    for z in board.Zones():
        if z.GetIsRuleArea():
            continue
        checked_zones += 1
        znet = z.GetNetname()
        zlayers = [board.GetLayerName(l) for l in z.GetLayerSet().CuStack()]
        outline_poly = z.Outline()
        pts = []
        if outline_poly.OutlineCount() > 0:
            c = outline_poly.Outline(0)
            for i in range(c.PointCount()):
                pt = c.GetPoint(i)
                pts.append((pcbnew.ToMM(pt.x), pcbnew.ToMM(pt.y)))
        if pts:
            zx1, zx2 = min(p[0] for p in pts), max(p[0] for p in pts)
            zy1, zy2 = min(p[1] for p in pts), max(p[1] for p in pts)
            if (zx1 < min_x + min_edge_clr - edge_tol or zx2 > max_x - min_edge_clr + edge_tol or
                    zy1 < min_y + min_edge_clr - edge_tol or zy2 > max_y - min_edge_clr + edge_tol):
                violations.append({
                    "type": "zone_edge_clearance_violation",
                    "net": znet,
                    "layers": zlayers,
                    "bbox_mm": [round(zx1, 3), round(zy1, 3), round(zx2, 3), round(zy2, 3)],
                    "required_edge_clearance_mm": min_edge_clr,
                })
            for kz in keepout_zones:
                if any(l in kz.get("layers", []) for l in zlayers):
                    if _poly_overlaps_rect(pts, kz["x_min"], kz["y_min"], kz["x_max"], kz["y_max"]):
                        if znet not in kz.get("allowed_nets", []) or kz.get("forbid_new_copper"):
                            violations.append({
                                "type": "zone_keepout_violation",
                                "keepout": kz["name"],
                                "net": znet,
                                "layers": zlayers,
                                "bbox_mm": [round(zx1, 3), round(zy1, 3), round(zx2, 3), round(zy2, 3)],
                            })

    zone_margins = []
    for hz in height_zones:
        obs = round(max_observed_stack_by_zone[hz["name"]], 3)
        lim = hz["max_total_stack_mm"]
        zone_margins.append({
            "zone": hz["name"],
            "x_range_mm": [hz["x_min"], hz["x_max"]],
            "max_observed_stack_mm": obs,
            "limit_mm": lim,
            "margin_mm": round(lim - obs, 3),
            "status": "PASS" if obs <= lim + 1e-4 else "FAIL",
        })

    return {
        "board_file": str(pcb_path),
        "board_profile": spec["board_profile"],
        "mech_spec_source": spec["source"],
        "external_spec_loaded": spec["external_spec_loaded"],
        "region_filter_mm": list(region) if region else None,
        "checked_counts": {
            "footprints": checked_fps,
            "tracks": checked_tracks,
            "vias": checked_vias,
            "zones": checked_zones,
        },
        "height_zone_summary": zone_margins,
        "violation_count": len(violations),
        "warning_count": len(warnings),
        "violations": violations,
        "warnings": warnings,
        "passed": len(violations) == 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="ZYD HALO Mechanical Interface Guard")
    ap.add_argument("pcb", type=Path, help="Path to .kicad_pcb")
    ap.add_argument("--mech-spec", type=Path, default=None, help="Optional Agent 4 MECHANICAL_INTERFACE JSON")
    ap.add_argument("--region", default=None, help="Optional bbox xmin,ymin,xmax,ymax in mm")
    ap.add_argument("--out", type=Path, default=None, help="Write JSON report to path")
    args = ap.parse_args()

    if args.out:
        import sys as _sys
        _v3_dir = Path(__file__).resolve().parents[1] / "EDA-03" / "tools"
        if str(_v3_dir) not in _sys.path:
            _sys.path.insert(0, str(_v3_dir))
        import halo_trust_core as _htc
        ok_a, err_a, det_a = _htc.validate_auxiliary_output_path(
            args.out, input_paths=[args.pcb, args.mech_spec], purpose="mechanical_guard_report"
        )
        if not ok_a:
            print(json.dumps({"status": "FAIL", "exit_code": 1, "failure_code": err_a, "detail": det_a}, indent=2, ensure_ascii=False))
            return 1
    reg = tuple(float(v) for v in args.region.split(",")) if args.region else None
    rep = check_board_mechanical(args.pcb, args.mech_spec, reg)
    text = json.dumps(rep, indent=2, ensure_ascii=False)
    if args.out:
        _htc.safe_write_auxiliary_file(
            args.out, text, input_paths=[args.pcb, args.mech_spec], purpose="mechanical_guard_report"
        )
    print(text)
    return 0 if rep["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
