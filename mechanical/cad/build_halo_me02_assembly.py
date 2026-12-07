#!/usr/bin/env python3
"""
ZYD HALO ME-02 — Full Parametric FreeCAD 1.1.3 Joint Mechanical Assembly & STEP Library Builder.
Run with local FreeCAD 1.1.3 Python (/mnt/d/ZYD-Toolchain/freecad/bin/python):
  export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
  export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib:/mnt/d/ZYD-Toolchain/freecad/Mod
  /mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/build_halo_me02_assembly.py [--snapshot <path>]

Produces:
  - mechanical/cad/ZYD_HALO_ME02_Master_Assembly.FCStd (native editable FreeCAD assembly)
  - mechanical/cad/ZYD_HALO_ME02_Master_Assembly.step  (full STEP assembly)
  - mechanical/cad/subassemblies/SA01..SA06.step       (modular subassemblies)
  - mechanical/cad/step_library/*.step + COMPONENT_STEP_MANIFEST.csv (with confidence tiers)
  - mechanical/manufacturing/stl_a0_zero_tooling/*.stl (zero-tooling A0 DFM/RFQ meshes)
  - mechanical/reports/ME02_CAD_VOLUME_GEOMETRY_CACHE.json (exact B-Rep volumes/CoG/confidence)
"""
import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path

import FreeCAD
import MeshPart
import Part
from FreeCAD import Rotation, Vector

MECH_ROOT = Path(__file__).resolve().parent.parent
SNAP_PATH = MECH_ROOT / "baseline_snapshot" / "pcb_layout_snapshot_r6r3_master_3d4ce327.json"
CAT_PATH = MECH_ROOT / "baseline_snapshot" / "component_package_catalog.json"
CAD_DIR = MECH_ROOT / "cad"
SUB_DIR = CAD_DIR / "subassemblies"
LIB_DIR = CAD_DIR / "step_library"
STL_DIR = MECH_ROOT / "manufacturing" / "stl_a0_zero_tooling"
REP_DIR = MECH_ROOT / "reports"

for d in (SUB_DIR, LIB_DIR, STL_DIR, REP_DIR):
    d.mkdir(parents=True, exist_ok=True)


def resolve_pkg(pkg_map: dict, fpid: str) -> dict:
    """Prefix-agnostic footprint lookup (handles HALO_R5R4, HALO_R6R1, HALO_R6R2, SNAP-1, FINAL)."""
    short = fpid.split(":")[-1]
    if short in pkg_map:
        return pkg_map[short]
    if fpid in pkg_map:
        return pkg_map[fpid]
    raise KeyError(f"Footprint '{fpid}' (short='{short}') not found in component_package_catalog.json")


# ---------------------------------------------------------------------------
# Parametric Mechanical Dimensions (SSOT aligned with MECHANICAL_INTERFACE.json)
# ---------------------------------------------------------------------------
P = {
    # D02 Front frame
    "frame_outer_w": 144.0,      # X = [-72, +72]
    "temple_x_center": 68.0,     # R=+68, L=-68
    "lens_w": 50.0,
    "lens_h": 36.0,
    "bridge_w": 18.0,            # X = [-9, +9] -> lens center X = +/-34.0
    "lens_z_center": -16.0,      # Lens Z = [-34, +2], brow top Z = +6.0 => total height 40.0mm
    "brow_top_z": 6.0,
    "brow_bot_z": -4.0,          # Endpiece/brow band height 10mm (matches temple)
    # Hidden hinge coaxial pivot (inboard side of 7mm temple -> clears A1 optical engine & lug at 90 deg!)
    "hinge_pivot_x": 65.60,
    "hinge_pivot_y": -13.00,
    "hinge_pin_d": 1.00,
    "hinge_bore_d": 1.05,
    # Main fixed temples (Y = -13.00 .. -105.50 => 92.5mm <= 95mm)
    "temple_y_front": -13.00,
    "temple_y_qr_split": -105.50,
    "temple_outer_x": 7.00,      # X_R = [64.50, 71.50]
    "temple_outer_z": 10.00,     # Z = [-5.00, +5.00]
    "temple_wall_tb": 0.95,      # Top/bottom wall -> Z_in = [-4.05, +4.05] = 8.10mm
    "temple_wall_in": 0.90,      # Inboard cover wall (X_R = 64.50..65.40)
    "temple_wall_out": 0.95,     # Outboard body wall (X_R = 70.55..71.50) => X_in = 5.15mm!
    # Quick-release mini temples (Y = -105.50 .. -155.50 => 50.0mm; total from hinge = 142.5mm <= 145mm)
    "mini_len_y": 50.00,
    "mini_outer_x": 6.00,        # X_R = [65.00, 71.00]
    "mini_outer_z": 8.00,        # Z = [-4.00, +4.00]
    "mini_wall": 0.95,           # Inner X=4.10mm, Z=6.10mm
    # PCB placements
    "pcb_t": 0.80,
    "pcb1_x_bcu": 68.55,         # PCB1 substrate X = [68.55, 69.35], F.Cu outboard (+X)
    "pcb1_y_front": -17.00,      # Y = [-59.00, -17.00] (42mm)
    "pcb2_x_bcu": -68.40,        # PCB2 substrate X = [-69.20, -68.40], F.Cu outboard (-X, +0.12mm APG clear!)
    "pcb2_y_front": -17.00,      # Y = [-47.00, -17.00] (30mm)
    "pcb3_x_bcu": 67.60,         # PCB3 substrate X = [67.60, 68.40], centered X=68.00
    "pcb3_y_front": -81.00,      # Y = [-98.00, -81.00] (17mm)
    # Speakers (symmetric inboard, downward-firing nozzles at Y = -49.00..-61.00!)
    "spk_y_front": -49.00,
    "spk_len_y": 12.00,
    "spk_t_x": 2.00,
    "spk_h_z": 7.00,
    # Batteries (PACK-149)
    "bat_rb_y_front": -61.35,    # LP400718: 19mm -> [-80.35, -61.35] (+0.35mm clean TAIL_FPC step corridor!)
    "bat_lb_y_front": -48.50,    # GRP220550: 50mm -> [-98.50, -48.50]
    "bat_rem_y_front": -111.00,  # GRP220535: 38mm -> [-149.00, -111.00]
    # Coaxial differential fold-cant angle (+/-5.0 deg in Y-Z plane: level at 0 deg open, clean Z-stack at 90 deg dual fold!)
    "hinge_cant_deg": 5.0,
    # Optical reservation (adjustable, NOT frozen)
    "opt_r_x": [46.0, 62.0],
    "opt_y": [-10.4, 4.1],       # 14.5mm deep nestled into brow overhang -> clears 90-deg folded temple by +1.5mm!
    "opt_z": [-3.6, 3.6],
}


def shape_com(shp):
    if hasattr(shp, "CenterOfMass"):
        return shp.CenterOfMass
    solids = getattr(shp, "Solids", [])
    if solids:
        tot_v = sum(s.Volume for s in solids)
        if tot_v > 1e-9:
            cx = sum(s.CenterOfMass.x * s.Volume for s in solids) / tot_v
            cy = sum(s.CenterOfMass.y * s.Volume for s in solids) / tot_v
            cz = sum(s.CenterOfMass.z * s.Volume for s in solids) / tot_v
            return Vector(cx, cy, cz)
    return shp.BoundBox.Center


def safe_fillet(shape, radius, edges):
    if not edges or radius <= 0:
        return shape
    try:
        return shape.makeFillet(radius, edges)
    except Exception:
        return shape


def rounded_rect_face_xz(x0, z0, w, h, r, y_val):
    """Create a rounded rectangle Face on an X-Z plane at Y=y_val."""
    r = min(r, w * 0.45, h * 0.45)
    pts = [
        Vector(x0 + r, y_val, z0),
        Vector(x0 + w - r, y_val, z0),
        Vector(x0 + w, y_val, z0 + r),
        Vector(x0 + w, y_val, z0 + h - r),
        Vector(x0 + w - r, y_val, z0 + h),
        Vector(x0 + r, y_val, z0 + h),
        Vector(x0, y_val, z0 + h - r),
        Vector(x0, y_val, z0 + r),
    ]
    # Corner arc midpoints
    s2 = 1.0 - math.sqrt(0.5)
    mids = [
        Vector(x0 + w - r * s2, y_val, z0 + r * s2),
        Vector(x0 + w - r * s2, y_val, z0 + h - r * s2),
        Vector(x0 + r * s2, y_val, z0 + h - r * s2),
        Vector(x0 + r * s2, y_val, z0 + r * s2),
    ]
    edges = [
        Part.makeLine(pts[0], pts[1]),
        Part.Arc(pts[1], mids[0], pts[2]).toShape(),
        Part.makeLine(pts[2], pts[3]),
        Part.Arc(pts[3], mids[1], pts[4]).toShape(),
        Part.makeLine(pts[4], pts[5]),
        Part.Arc(pts[5], mids[2], pts[6]).toShape(),
        Part.makeLine(pts[6], pts[7]),
        Part.Arc(pts[7], mids[3], pts[0]).toShape(),
    ]
    wire = Part.Wire(edges)
    return Part.Face(wire)


# ---------------------------------------------------------------------------
# 1. Multi-feature Component Shape Generators (Local PCB Frame: X, Y, +Z up)
# ---------------------------------------------------------------------------
def build_component_local_shape(pkg: dict) -> Part.Shape:
    """Build detailed multi-feature 3D B-Rep shape centered at local (0,0,0), sitting on Z=0..H."""
    bx = pkg["body_x_mm"]
    by = pkg["body_y_mm"]
    hz = pkg.get("mated_stack_height_z_mm", pkg["height_z_mm"])
    style = pkg.get("style", "qfn")

    if style == "usbc_midmount":
        # Real Mid-Mount USB-C receptacle (GCT USB4505-GF-A: 8.94x6.50x3.16mm, 1.00mm offset above 0.80mm F.Cu -> z_top=+1.40, z_bot=-1.76;
        # or legacy symmetric USB4110_MID 2.56mm centered on Z=0). Mouth points along +Y_pcb -> -Z_world!
        if "offset_above_fcu_mm" in pkg:
            z_top = (P["pcb_t"] / 2.0) + float(pkg["offset_above_fcu_mm"])
            z_bot = z_top - hz
            z_ctr = (z_top + z_bot) / 2.0
        else:
            z_ctr = 0.0
            z_bot = -hz / 2.0
        shell_outer = Part.makeBox(bx, by, hz, Vector(-bx / 2, -by / 2, z_bot))
        long_y = [e for e in shell_outer.Edges if abs(e.Length - by) < 0.05]
        shell_outer = safe_fillet(shell_outer, 0.75, long_y)
        # Inner cavity opening from +Y face + true mid-mount rear step clearing 0.80mm FR-4 north of U-slot (y_local < -2.55)
        cav_w, cav_h, cav_d = bx - 0.68, hz - 0.68, by - 0.80
        cav = Part.makeBox(cav_w, cav_d, cav_h, Vector(-cav_w / 2, -by / 2 + 0.80, z_ctr - cav_h / 2))
        shell = shell_outer.cut(cav)
        if "offset_above_fcu_mm" in pkg:
            pcb_straddle_cut = Part.makeBox(bx + 1.0, 1.00, P["pcb_t"] + 0.04, Vector(-bx / 2 - 0.5, -by / 2 - 0.1, -P["pcb_t"] / 2.0 - 0.02))
            shell = shell.cut(pcb_straddle_cut)
        # Central USB-C tongue
        tongue = Part.makeBox(6.69, 4.45, 0.70, Vector(-6.69 / 2, -by / 2 + 1.0, z_ctr - 0.35))
        # Mid-mount mounting ears on +/-X sides seated on PCB F.Cu plane (z=+0.40) + 4x TH shell stakes (S1..S4)
        ear_z = P["pcb_t"] / 2.0 if "offset_above_fcu_mm" in pkg else -0.20
        ear_l = Part.makeBox(0.55, 2.2, 0.40, Vector(-bx / 2 - 0.55, -1.8, ear_z))
        ear_r = Part.makeBox(0.55, 2.2, 0.40, Vector(bx / 2, -1.8, ear_z))
        assy = shell.fuse(tongue).fuse(ear_l).fuse(ear_r)
        if pkg.get("has_4x_th_shell_stakes"):
            for sx, sy in pkg.get("th_stakes_local_xy_mm", []):
                # 0.80mm through-hole shell stake extending through 0.80mm PCB + 0.40mm solder protrusion below B.Cu
                stake = Part.makeBox(0.40, 0.95, 1.60, Vector(sx - 0.20, sy - 0.475, -1.20))
                assy = assy.fuse(stake)
        return assy

    if style == "npth_hole":
        # Non-plated acoustic through-hole visual datum marker (zero height, excluded from solid collision)
        ring_out = Part.makeCylinder(bx / 2.0, 0.02, Vector(0, 0, 0))
        ring_in = Part.makeCylinder(max(0.10, bx / 2.0 - 0.08), 0.04, Vector(0, 0, -0.01))
        return ring_out.cut(ring_in)

    if style == "zif_conn":
        # Hirose FH35C-25S-0.3SHW(50) ZIF connector: official total width A=9.10mm INCLUDES +/-0.45mm metal retention tabs!
        core_w = max(1.0, bx - 0.90)
        base = Part.makeBox(core_w, by, hz * 0.72, Vector(-core_w / 2.0, -by / 2.0, 0.0))
        act = Part.makeBox(max(1.0, bx - 1.20), by * 0.42, hz * 0.28, Vector(-max(1.0, bx - 1.20) / 2.0, -by / 2.0 + 0.15, hz * 0.72))
        ear_l = Part.makeBox(0.45, min(1.4, by * 0.65), 0.25, Vector(-bx / 2.0, -min(1.4, by * 0.65) / 2.0, 0.0))
        ear_r = Part.makeBox(0.45, min(1.4, by * 0.65), 0.25, Vector(bx / 2.0 - 0.45, -min(1.4, by * 0.65) / 2.0, 0.0))
        return base.fuse(act).fuse(ear_l).fuse(ear_r)

    if style == "b2b_conn":
        # Hirose DF40C-10DP / 20DP mated pair (plug + receptacle stack)
        plug = Part.makeBox(bx, by, hz * 0.55, Vector(-bx / 2, -by / 2, 0.0))
        rec = Part.makeBox(bx - 0.30, by - 0.30, hz * 0.45, Vector(-(bx - 0.30) / 2, -(by - 0.30) / 2, hz * 0.55))
        return plug.fuse(rec)

    if style == "mems_mic":
        # ICS-43434 bottom-port MEMS mic: PCB substrate + brass EMI shield lid + bottom acoustic port ring
        sub = Part.makeBox(bx, by, 0.22, Vector(-bx / 2, -by / 2, 0.0))
        lid = Part.makeBox(bx - 0.14, by - 0.14, hz - 0.22, Vector(-(bx - 0.14) / 2, -(by - 0.14) / 2, 0.22))
        # Acoustic port marker ring on bottom face (Z=0..0.05 recessed)
        port_hole = Part.makeCylinder(0.45, 0.22, Vector(-0.75, 0.0, 0.0))
        return sub.cut(port_hole).fuse(lid)

    if style == "ceramic_ant":
        # 2450AT18A100E ceramic chip antenna with dual silver termination bands
        body = Part.makeBox(bx - 0.50, by, hz, Vector(-(bx - 0.50) / 2, -by / 2, 0.0))
        cap_l = Part.makeBox(0.25, by, hz, Vector(-bx / 2, -by / 2, 0.0))
        cap_r = Part.makeBox(0.25, by, hz, Vector(bx / 2 - 0.25, -by / 2, 0.0))
        return body.fuse(cap_l).fuse(cap_r)

    if style == "sot":
        # Molded IC body (slightly inset) + gull-wing lead shoulders
        mw, md = bx * 0.72, by * 0.62
        body = Part.makeBox(mw, md, hz * 0.88, Vector(-mw / 2, -md / 2, hz * 0.12))
        leads = Part.makeBox(bx * 0.85, by, hz * 0.18, Vector(-bx * 0.425, -by / 2, 0.0))
        return body.fuse(leads)

    if style in ("chip_res", "chip_cap", "inductor"):
        # Molded passive with end terminations along longer body axis (matches exact KiCad local pad orientation)
        if by > bx:
            t_end = max(0.08, by * 0.18)
            mid = Part.makeBox(bx, max(0.10, by - 2 * t_end), hz * 0.96, Vector(-bx / 2, -(by - 2 * t_end) / 2, 0.0))
            e1 = Part.makeBox(bx, t_end, hz, Vector(-bx / 2, -by / 2, 0.0))
            e2 = Part.makeBox(bx, t_end, hz, Vector(-bx / 2, by / 2 - t_end, 0.0))
        else:
            t_end = max(0.08, bx * 0.18)
            mid = Part.makeBox(max(0.10, bx - 2 * t_end), by, hz * 0.96, Vector(-(bx - 2 * t_end) / 2, -by / 2, 0.0))
            e1 = Part.makeBox(t_end, by, hz, Vector(-bx / 2, -by / 2, 0.0))
            e2 = Part.makeBox(t_end, by, hz, Vector(bx / 2 - t_end, -by / 2, 0.0))
        return mid.fuse(e1).fuse(e2)

    if style == "bga":
        # Silicon die over solder ball standoff
        standoff = max(0.06, hz * 0.25)
        die = Part.makeBox(bx, by, hz - standoff, Vector(-bx / 2, -by / 2, standoff))
        ball_plate = Part.makeBox(bx * 0.85, by * 0.85, standoff, Vector(-bx * 0.425, -by * 0.425, 0.0))
        return die.fuse(ball_plate)

    # Default QFN / LGA / metal_can / flat pad
    box = Part.makeBox(bx, by, hz, Vector(-bx / 2, -by / 2, 0.0))
    if style == "qfn" and bx >= 2.0 and hz >= 0.5:
        # Chamfered pin-1 corner mark
        c = Part.makeBox(0.45, 0.45, 0.10, Vector(-bx / 2, -by / 2, hz - 0.10))
        box = box.cut(c)
    return box


def map_pcb_local_to_world(shape: Part.Shape, board_id: str, x_pcb: float, y_pcb: float, rot_deg: float, layer: str, is_midmount: bool = False) -> Part.Shape:
    """
    Transform a component shape from PCB-local coordinates (centered at 0,0, resting on Z=0..H)
    to PACK149 World coordinates using the exact rigid transform defined in MECHANICAL_INTERFACE.json.
    """
    s = shape.copy()
    # Apply footprint rotation around local +Z
    if abs(rot_deg) > 1e-6:
        s.rotate(Vector(0, 0, 0), Vector(0, 0, 1), rot_deg)
    # Mirror to B.Cu if on bottom layer (unless mid-mount centered on board midplane)
    if layer == "B.Cu" and not is_midmount:
        s.rotate(Vector(0, 0, 0), Vector(1, 0, 0), 180.0)

    # Build orthonormal basis mapping:
    # Right boards (PCB1, PCB3):
    #   +x_pcb -> -Y_world (0, -1, 0)
    #   +y_pcb -> -Z_world (0, 0, -1)
    #   +z_pcb -> +X_world (+1, 0, 0)  [det = +1 right-handed!]
    # Left board (PCB2):
    #   +x_pcb -> -Y_world (0, -1, 0)
    #   +y_pcb -> -Z_world (0, 0, -1)
    #   +z_pcb -> -X_world (-1, 0, 0)  [F.Cu faces outboard -X! For right-handed matrix flip y or z carefully]
    m = FreeCAD.Matrix()
    if board_id == "PCB1":
        if is_midmount:
            x0 = P["pcb1_x_bcu"] + P["pcb_t"] / 2.0
        elif layer == "F.Cu":
            x0 = P["pcb1_x_bcu"] + P["pcb_t"]
        else:
            x0 = P["pcb1_x_bcu"]
        y0 = P["pcb1_y_front"] - x_pcb
        z0 = 3.90 - y_pcb
        # Columns: col1=e_xpcb=(0,-1,0), col2=e_ypcb=(0,0,-1), col3=e_zpcb=(1,0,0)
        m.A11, m.A12, m.A13, m.A14 = 0.0, 0.0, 1.0, x0
        m.A21, m.A22, m.A23, m.A24 = -1.0, 0.0, 0.0, y0
        m.A31, m.A32, m.A33, m.A34 = 0.0, -1.0, 0.0, z0
    elif board_id == "PCB3":
        if is_midmount:
            x0 = P["pcb3_x_bcu"] + P["pcb_t"] / 2.0
        elif layer == "F.Cu":
            x0 = P["pcb3_x_bcu"] + P["pcb_t"]
        else:
            x0 = P["pcb3_x_bcu"]
        y0 = P["pcb3_y_front"] - x_pcb
        z0 = 3.70 - y_pcb
        m.A11, m.A12, m.A13, m.A14 = 0.0, 0.0, 1.0, x0
        m.A21, m.A22, m.A23, m.A24 = -1.0, 0.0, 0.0, y0
        m.A31, m.A32, m.A33, m.A34 = 0.0, -1.0, 0.0, z0
    elif board_id == "PCB2":
        # On Left temple: F.Cu faces OUTBOARD (-X), B.Cu faces INBOARD (+X).
        # Use pure rigid rotation: col1=e_xpcb=(0,-1,0), col2=e_ypcb=(0,0,+1)? No, keep y_pcb going down (-Z)
        # Wait: det([0,0,-1; -1,0,0; 0,-1,0]) = -1 (reflection). Avoid reflection in OCCT B-Rep!
        # Instead rotate local shape 180 deg around Y (flips +Z -> -Z and +X -> -X) then apply right-handed matrix!
        s.rotate(Vector(0, 0, 0), Vector(0, 1, 0), 180.0)
        if is_midmount:
            x0 = P["pcb2_x_bcu"] - P["pcb_t"] / 2.0
        elif layer == "F.Cu":
            x0 = P["pcb2_x_bcu"] - P["pcb_t"]
        else:
            x0 = P["pcb2_x_bcu"]
        y0 = P["pcb2_y_front"] - x_pcb
        z0 = 3.70 - y_pcb
        # Now local +Z became -Z; map local +X -> +Y_world (compensating 180 flip so original +x_pcb -> -Y_world!),
        # local +Y -> -Z_world, local +Z -> +X_world (so original +z_pcb -> -X_world!)
        # det([[0,0,1],[1,0,0],[0,-1,0]]) = +1 (strictly proper rigid rotation!)
        m.A11, m.A12, m.A13, m.A14 = 0.0, 0.0, 1.0, x0
        m.A21, m.A22, m.A23, m.A24 = 1.0, 0.0, 0.0, y0
        m.A31, m.A32, m.A33, m.A34 = 0.0, -1.0, 0.0, z0
    else:
        raise ValueError(board_id)

    return s.transformGeometry(m)


# ---------------------------------------------------------------------------
# 2. Structural Shell & Mechanism Builders
# ---------------------------------------------------------------------------
def build_front_frame_assembly(lightweight: bool = True):
    """Build SA01: Front frame with D02 lens rims, nose pads, camera bezel, optical pockets, A0 lenses.
    When lightweight=True (D09-W01 candidate), applies ribbed internal brow/bridge hollowing, front rim
    depth bevel (identical silhouette), 0.65mm brow cover, and hollow air-cushion nose pads.
    """
    parts = {}

    # Brow main bar (sleek front brow: X=-72..+72, Y=-1.5..+4.8, Z=-3.8..+6.0)
    brow_main = Part.makeBox(144.0, 6.3, 9.8, Vector(-72.0, -1.5, -3.8))
    # Endpiece optical housings (R & L) ending cleanly at Y=-11.30 so folded temples (Y_fwd=-11.90) clear by +0.60mm!
    lug_r = Part.makeBox(20.0, 9.8, 9.2, Vector(44.8, -11.3, -4.6))
    lug_l = Part.makeBox(20.0, 9.8, 9.2, Vector(-64.8, -11.3, -4.6))
    # Outer hinge cheek (X=[64.5,71.5], ending cleanly at Y=-11.30 so 5-deg canted 90-deg temple clears by +0.3mm!)
    cheek_r = Part.makeBox(7.0, 9.8, 10.0, Vector(64.5, -11.3, -5.0))
    cheek_l = Part.makeBox(7.0, 9.8, 10.0, Vector(-71.5, -11.3, -5.0))

    # Lens rims (50x36mm apertures centered at X=+/-34.0, Z=-16.0, outer rim +2.4mm)
    rim_r_out = rounded_rect_face_xz(34.0 - 27.4, -16.0 - 20.4, 54.8, 40.8, 7.5, -1.5).extrude(Vector(0, 4.8, 0))
    rim_l_out = rounded_rect_face_xz(-34.0 - 27.4, -16.0 - 20.4, 54.8, 40.8, 7.5, -1.5).extrude(Vector(0, 4.8, 0))
    # Bridge bar connecting L/R rims (X=-10..+10, Z=-6.5..+3.5, Y=-1.2..+3.6)
    bridge = Part.makeBox(20.0, 4.8, 10.0, Vector(-10.0, -1.2, -6.5))

    frame_solid = brow_main.fuse(lug_r).fuse(lug_l).fuse(cheek_r).fuse(cheek_l).fuse(rim_r_out).fuse(rim_l_out).fuse(bridge)

    # Cut lens through-openings (48.2 x 34.2 mm clear optical aperture + 50.2 x 36.2 x 1.70mm stepped lens groove at Y=[-0.25, +1.45]!)
    open_r = rounded_rect_face_xz(34.0 - 24.1, -16.0 - 17.1, 48.2, 34.2, 5.5, -3.0).extrude(Vector(0, 9.0, 0))
    open_l = rounded_rect_face_xz(-34.0 - 24.1, -16.0 - 17.1, 48.2, 34.2, 5.5, -3.0).extrude(Vector(0, 9.0, 0))
    groove_r = rounded_rect_face_xz(34.0 - 25.1, -16.0 - 18.1, 50.2, 36.2, 6.0, -0.25).extrude(Vector(0, 1.70, 0))
    groove_l = rounded_rect_face_xz(-34.0 - 25.1, -16.0 - 18.1, 50.2, 36.2, 6.0, -0.25).extrude(Vector(0, 1.70, 0))
    frame_solid = frame_solid.cut(open_r).cut(open_l).cut(groove_r).cut(groove_l)

    # Cut hollow Brow FPC channel (Y=-1.5..+2.8, X=-66..+66, Z=-2.2..+2.2)
    fpc_ch = Part.makeBox(132.0, 4.3, 4.4, Vector(-66.0, -1.5, -2.2))
    # Cut rear brow cover recess (Y=-1.55..-0.50, X=-44.5..+44.5, Z=-2.8..+4.8) — 0.25mm clear of lens groove (-0.25)!
    brow_cov_cut = Part.makeBox(89.0, 1.05, 7.6, Vector(-44.5, -1.55, -2.8))
    # Cut center-brow OV5640 camera pocket (X=-3.4..+3.4, Y=-0.4..+4.8, Z=+0.2..+4.1) + lens bore + LED bore
    cam_pocket = Part.makeBox(6.8, 5.2, 3.9, Vector(-3.4, -0.4, 0.2))
    cam_lens_bore = Part.makeCylinder(1.65, 3.2, Vector(0.0, 2.2, 2.15), Vector(0, 1, 0))
    led_bore = Part.makeCylinder(0.85, 3.2, Vector(4.6, 2.2, 2.15), Vector(0, 1, 0))
    # Cut adjustable A1 optical engine pockets (R: X=45.7..62.3, L: X=-62.3..-45.7, Y=-11.35..+4.3, Z=-3.8..+3.8; open rear for cosmetic filler/engine insertion!)
    opt_cut_r = Part.makeBox(16.6, 15.65, 7.6, Vector(45.7, -11.35, -3.8))
    opt_cut_l = Part.makeBox(16.6, 15.65, 7.6, Vector(-62.3, -11.35, -3.8))
    # Cut hidden hinge stator & dynamic FPC passage slots in endpiece cheeks (X=64.7..70.5, Y=-12.0..-7.0, Z=-3.5..+3.5)
    hng_slot_r = Part.makeBox(5.8, 5.2, 7.0, Vector(64.7, -12.0, -3.5))
    hng_slot_l = Part.makeBox(5.8, 5.2, 7.0, Vector(-70.5, -12.0, -3.5))
    # Clear optical DF40C-20DP plug mating bay all the way to Brow FPC Y=+1.65!
    df40_cut_r = Part.makeBox(8.4, 3.3, 5.0, Vector(37.3, -1.6, -1.0))
    df40_cut_l = Part.makeBox(8.4, 3.3, 5.0, Vector(-45.7, -1.6, -1.0))

    frame_solid = (
        frame_solid.cut(fpc_ch)
        .cut(brow_cov_cut)
        .cut(cam_pocket)
        .cut(cam_lens_bore)
        .cut(led_bore)
        .cut(opt_cut_r)
        .cut(opt_cut_l)
        .cut(hng_slot_r)
        .cut(hng_slot_l)
        .cut(df40_cut_r)
        .cut(df40_cut_l)
    )

    if lightweight:
        # D09-W01 Actual CAD Structural Lightweighting (zero silhouette change, zero optical/FPC/camera compromise):
        # 1) 4x ribbed upper-brow internal pockets per side (1.80mm cross-ribs, >=1.15mm top/front walls, merges cleanly into FPC roof)
        for sgn in (1.0, -1.0):
            for x0, x1 in ((6.2, 13.8), (15.6, 23.6), (25.4, 33.4), (35.2, 43.2)):
                px = x0 if sgn > 0 else -x1
                frame_solid = frame_solid.cut(Part.makeBox(x1 - x0, 4.20, 2.65, Vector(px, -0.55, 2.20)))
            # 2) Optical-bay upper brow roof relief (keeps 1.15mm solid roof over A1 optical pocket)
            px_opt = 46.5 if sgn > 0 else -61.8
            frame_solid = frame_solid.cut(Part.makeBox(15.3, 4.05, 1.05, Vector(px_opt, -0.40, 3.80)))
            # 3) Twin nasal bridge relief pockets (preserves 3.60mm central spine, 1.15mm front wall, 1.20mm lower arch)
            px_br = 1.8 if sgn > 0 else -7.6
            frame_solid = frame_solid.cut(Part.makeBox(5.8, 3.95, 2.80, Vector(px_br, -1.50, -5.30)))
        # 4) Lower lens-rim front & rear contour relief (reduces rim depth 4.80->3.80mm, preserves 1.10mm front & 1.00mm rear groove walls!)
        rim_front_trim = Part.makeBox(140.0, 1.05, 36.0, Vector(-70.0, 2.55, -39.8))
        rim_rear_trim = Part.makeBox(140.0, 0.25, 34.0, Vector(-70.0, -1.50, -39.8))
        frame_solid = frame_solid.cut(rim_front_trim).cut(rim_rear_trim)

    parts["A0_Front_Frame_Main"] = frame_solid

    # Rear snap-in Brow Cover sealing Brow FPC channel (D09-W01: 0.65mm thick vs 0.90mm baseline; flush Y=-1.50!)
    brow_cov_t = 0.65 if lightweight else 0.90
    brow_cov = Part.makeBox(88.6, brow_cov_t, 7.3, Vector(-44.3, -1.50, -2.65))
    brow_cov = brow_cov.cut(Part.makeBox(7.2, 1.2, 4.2, Vector(37.9, -1.6, -0.6))).cut(
        Part.makeBox(7.2, 1.2, 4.2, Vector(-45.1, -1.6, -0.6))
    )
    parts["A0_Front_Brow_Cover"] = brow_cov

    # A0 Removable Optical Pocket Cosmetic Filler Plugs (sit flush at Y=-11.2..-10.5, clear of A1 pocket & folded temple)
    filler_r = Part.makeBox(16.0, 0.70, 7.2, Vector(46.0, -11.2, -3.6))
    filler_l = Part.makeBox(16.0, 0.70, 7.2, Vector(-62.0, -11.2, -3.6))
    parts["A0_Opt_Pocket_Cover_R"] = filler_r
    parts["A0_Opt_Pocket_Cover_L"] = filler_l

    # A0 Removable 1.50mm PC Demo Flat Lenses (exact 50x36mm rounded contour inside stepped groove Y=-0.15..+1.35)
    lens_r = rounded_rect_face_xz(34.0 - 25.0, -16.0 - 18.0, 50.0, 36.0, 5.8, -0.15).extrude(Vector(0, 1.50, 0))
    lens_l = rounded_rect_face_xz(-34.0 - 25.0, -16.0 - 18.0, 50.0, 36.0, 5.8, -0.15).extrude(Vector(0, 1.50, 0))
    parts["A0_PC_Demo_Lens_R"] = lens_r
    parts["A0_PC_Demo_Lens_L"] = lens_l

    # Ergonomic Nose Pads (Silicone pads + Ti wire arms; D09-W01 hollow air-cushion chamber for comfort & -0.055g)
    pad_r = Part.makeBox(3.2, 5.5, 11.0, Vector(6.2, -7.2, -19.5))
    pad_r = safe_fillet(pad_r, 1.2, pad_r.Edges)
    pad_l = Part.makeBox(3.2, 5.5, 11.0, Vector(-9.4, -7.2, -19.5))
    pad_l = safe_fillet(pad_l, 1.2, pad_l.Edges)
    if lightweight:
        pad_r = pad_r.cut(Part.makeBox(1.5, 3.2, 7.4, Vector(6.2 + 0.85, -7.2 + 1.15, -19.5 + 1.8)))
        pad_l = pad_l.cut(Part.makeBox(1.5, 3.2, 7.4, Vector(-9.4 + 0.85, -7.2 + 1.15, -19.5 + 1.8)))
    arm_r = Part.makeCylinder(0.45, 5.5, Vector(8.2, -1.6, -11.5), Vector(-0.2, -0.95, -0.25))
    arm_l = Part.makeCylinder(0.45, 5.5, Vector(-8.2, -1.6, -11.5), Vector(0.2, -0.95, -0.25))
    parts["Nose_Pad_Assy_R"] = pad_r.fuse(arm_r)
    parts["Nose_Pad_Assy_L"] = pad_l.fuse(arm_l)

    # Brow FPC + OV5640 Camera Module + Hardware Privacy LED + 2x DF40C-20DP Optical Plugs
    brow_fpc = Part.makeBox(128.0, 0.20, 3.80, Vector(-64.0, 1.75, -1.90))
    parts["BROW_FPC_2L"] = brow_fpc

    cam_body = Part.makeBox(6.50, 3.20, 3.60, Vector(-3.25, 0.30, 0.35))
    cam_barrel = Part.makeCylinder(1.50, 1.10, Vector(0.0, 3.50, 2.15), Vector(0, 1, 0))
    parts["CAM_OV5640_MOD_INTERIM"] = cam_body.fuse(cam_barrel)
    parts["PRIVACY_LED_INTERLOCK"] = Part.makeCylinder(0.75, 1.80, Vector(4.60, 2.30, 2.15), Vector(0, 1, 0))

    # 2x Hirose DF40C-20DP-0.4V(51) pre-populated on Brow FPC stiffeners (inboard of optical pockets, Y=+0.05..+1.55)
    df20_r = Part.makeBox(6.40, 1.50, 3.38, Vector(41.50 - 3.20, 0.05, 1.50 - 1.69))
    df20_l = Part.makeBox(6.40, 1.50, 3.38, Vector(-41.50 - 3.20, 0.05, 1.50 - 1.69))
    parts["J_OPT_DF40C_20DP_R"] = df20_r
    parts["J_OPT_DF40C_20DP_L"] = df20_l

    # Adjustable A1 Optical Engine Reservation Envelopes (16.0 x 14.5 x 7.2 mm, Y=-10.4..+4.1, NOT FROZEN TBD)
    opt_r = Part.makeBox(16.0, 14.5, 7.2, Vector(46.0, -10.4, -3.6))
    opt_l = Part.makeBox(16.0, 14.5, 7.2, Vector(-62.0, -10.4, -3.6))
    parts["A1_OPT_ENGINE_RESV_R_TBD"] = opt_r
    parts["A1_OPT_ENGINE_RESV_L_TBD"] = opt_l

    return parts


def build_hidden_hinge(side: str):
    """
    Build coaxial Ti-6Al-4V hidden micro-hinge + hardened pin + dynamic FPC service loop.
    Pivot coaxial along differential Y-Z cant axis u_R=(0,-sin5,cos5) / u_L=(0,+sin5,cos5)
    so temples are 100% level when open (0 deg) and stack cleanly in Z when dual-folded (88/88 deg)!
    """
    sgn = 1.0 if side == "R" else -1.0
    px = sgn * P["hinge_pivot_x"]
    py = P["hinge_pivot_y"]
    pin_r = P["hinge_pin_d"] / 2.0
    bore_r = P["hinge_bore_d"] / 2.0
    cant = math.radians(P["hinge_cant_deg"])
    # Unit hinge axis: R tilted -cant around X -> (0, -sin, cos); L tilted +cant around X -> (0, +sin, cos)
    # Wait: Rx(alpha)*(0,0,1) = (0, -sin(alpha), cos(alpha)) -> alpha = +cant for R, -cant for L!
    alpha_deg = P["hinge_cant_deg"] if side == "R" else -P["hinge_cant_deg"]
    pivot = Vector(px, py, 0.0)
    x_dir = Vector(1.0, 0.0, 0.0)

    # Build stator, rotor, pin strictly coaxial in local vertical frame around pivot, then rotate TOGETHER by alpha_deg around X!
    ear_top = Part.makeCylinder(1.25, 1.50, Vector(px, py, 1.65))
    ear_bot = Part.makeCylinder(1.25, 1.50, Vector(px, py, -3.15))
    tang_x = px - 0.65
    tang_top = Part.makeBox(1.30, 5.20, 1.50, Vector(tang_x, py, 1.65))
    tang_bot = Part.makeBox(1.30, 5.20, 1.50, Vector(tang_x, py, -3.15))
    spine = Part.makeBox(1.30, 2.40, 6.30, Vector(tang_x, -10.20, -3.15))
    stop_x = px + 0.65 if side == "R" else px - 1.25
    stop_pad = Part.makeBox(0.60, 1.35, 2.80, Vector(stop_x, -11.55, -1.40))
    stator = ear_top.fuse(ear_bot).fuse(tang_top).fuse(tang_bot).fuse(spine).fuse(stop_pad)
    bore_cyl = Part.makeCylinder(bore_r, 8.0, Vector(px, py, -4.0))
    stator = stator.cut(bore_cyl)

    knuckle = Part.makeCylinder(1.20, 2.90, Vector(px, py, -1.45))
    rtang = Part.makeBox(1.25, 3.60, 2.90, Vector(px - 0.625, py - 3.60, -1.45))
    flange_x = px - 0.55 if side == "R" else px - 0.85
    rflange = Part.makeBox(1.40, 1.50, 6.20, Vector(flange_x, py - 3.60, -3.10))
    rotor = knuckle.fuse(rtang).fuse(rflange).cut(bore_cyl)

    pin = Part.makeCylinder(pin_r, 6.30, Vector(px, py, -3.15))

    # Rotate stator, rotor, pin TOGETHER by alpha_deg around X through pivot -> 0.000mm coaxial error!
    stator.rotate(pivot, x_dir, alpha_deg)
    rotor.rotate(pivot, x_dir, alpha_deg)
    pin.rotate(pivot, x_dir, alpha_deg)

    # --- Dynamic Hinge FPC Service Loop (0.11mm thick RA copper, R_min = 1.85mm >= 1.65mm IPC-2223) ---
    # Routed cleanly through outboard hinge channel (X_R = 67.2..70.3), clear of metal hinge (X_R <= 66.9)
    # and clear of ANT1 keepout!
    if side == "R":
        # Two unbonded 23-pin strips (3.50mm tall each, stacked at Z=[-3.6,-0.1] and [+0.1,+3.6] -> wait:
        # inside Z=[-3.7,+3.7], 3.30mm strip x2 with 0.30mm gap: Z=[-3.45,-0.15] & [+0.15,+3.45])
        pts = [
            Vector(63.8, 1.60, 0.0),
            Vector(67.8, 0.80, 0.0),
            Vector(69.5, -3.00, 0.0),
            Vector(69.8, -10.50, 0.0),
            Vector(69.6, -12.50, 0.0),   # Smooth 1.90mm+ dynamic bend zone
            Vector(67.55, -15.50, 0.0),
            Vector(67.55, -19.50, 0.0),  # Enters PCB1 B.Cu corridor cleanly (+0.35mm clear of D_WET_L/D_BEN_RR!)
        ]
        bs = Part.BSplineCurve()
        bs.interpolate(pts)
        edge = bs.toShape()
        # Extrude thin 0.11mm strip by offsetting wire slightly
        pts_off = [v + Vector(0.11, 0, 0) for v in pts]
        bs2 = Part.BSplineCurve()
        bs2.interpolate(pts_off)
        w = Part.Wire([edge, Part.makeLine(pts[-1], pts_off[-1]), bs2.toShape().reversed(), Part.makeLine(pts_off[0], pts[0])])
        f = Part.Face(w)
        fpc1 = f.copy()
        fpc1.translate(Vector(0, 0, 0.20))
        fpc1 = fpc1.extrude(Vector(0, 0, 3.20))
        fpc2 = f.copy()
        fpc2.translate(Vector(0, 0, -3.40))
        fpc2 = fpc2.extrude(Vector(0, 0, 3.20))
        fpc = fpc1.fuse(fpc2)
    else:
        pts = [
            Vector(-63.8, 1.60, 0.0),
            Vector(-67.8, 0.80, 0.0),
            Vector(-69.5, -3.00, 0.0),
            Vector(-69.8, -10.50, 0.0),
            Vector(-69.6, -12.50, 0.0),
            Vector(-67.55, -15.50, 0.0),
            Vector(-67.55, -19.50, 0.0),
        ]
        bs = Part.BSplineCurve()
        bs.interpolate(pts)
        pts_off = [v + Vector(-0.11, 0, 0) for v in pts]
        bs2 = Part.BSplineCurve()
        bs2.interpolate(pts_off)
        w = Part.Wire([bs.toShape(), Part.makeLine(pts[-1], pts_off[-1]), bs2.toShape().reversed(), Part.makeLine(pts_off[0], pts[0])])
        f = Part.Face(w)
        f.translate(Vector(0, 0, -1.95))
        fpc = f.extrude(Vector(0, 0, 3.90))

    return {
        f"A0_Hinge_Stator_Ti_{side}": stator,
        f"A0_Hinge_Rotor_Ti_{side}": rotor,
        f"HNG_Pin_SUS304_{side}": pin,
        f"HINGE_FPC_DYN_{side}": fpc,
    }


def build_split_temple_shell(side: str):
    """
    Build split clamshell fixed temple (Outer Body + Inner Skin Cover) strictly within 7.0 x 10.0 mm outer envelope,
    Y = [-105.00, -12.50] (92.50 mm length), with:
      - Z_in = 8.10mm ([-4.05, +4.05]) for positive WC clearance over 7.80mm PCB1!
      - X_in = 5.15mm (R: [65.40, 70.55], L: [-70.55, -65.40])
      - Local 0.25mm ANT1 outboard relief pocket on Right
      - Downward USB-C aperture centered on PCB3 J_USB (Y=-89.85) on Right
      - Symmetric downward/inboard open-ear speaker sound nozzle + rear dipole vent on both R & L
      - Bottom-port MEMS mic acoustic port on both R & L
      - Rear 8-pin QR mating socket pocket at Y=-105.0..-99.5
      - 3x M1.2x2.5 fastener bosses placed strictly in inter-module gaps (zero PCB intrusion)
    """
    sgn = 1.0 if side == "R" else -1.0
    xc = sgn * P["temple_x_center"]
    y0 = P["temple_y_qr_split"]    # -105.5
    # Start temple outer shell 0.40mm aft of pivot (-13.40) so front corner swings cleanly clear of front frame cheek (-11.80)!
    y_shell_front = P["temple_y_front"] - 0.40
    y_len = y_shell_front - y0

    outer = Part.makeBox(7.0, y_len, 10.0, Vector(xc - 3.5, y0, -5.0))
    long_e = [e for e in outer.Edges if abs(e.Length - y_len) < 0.1]
    outer = safe_fillet(outer, 1.1, long_e)

    # Inner hollow cavity: Z=[-4.05, +4.05]
    if side == "R":
        inner = Part.makeBox(5.15, y_len + 0.4, 8.10, Vector(65.40, y0 - 0.2, -4.05))
        ant_relief = Part.makeBox(0.25, 6.2, 4.0, Vector(70.50, -23.1, 0.0))
        inner = inner.fuse(ant_relief)
    else:
        inner = Part.makeBox(5.15, y_len + 0.4, 8.10, Vector(-70.55, y0 - 0.2, -4.05))

    hollow = outer.cut(inner)

    # Hinge front clearance slot (clears stator ears & rotor sweep during 0..90 deg fold!)
    if side == "R":
        hng_cut = Part.makeBox(4.0, 4.0, 6.8, Vector(64.4, -16.8, -3.4))
    else:
        hng_cut = Part.makeBox(4.0, 4.0, 6.8, Vector(-68.4, -16.8, -3.4))
    hollow = hollow.cut(hng_cut)

    # Rear QR socket opening (Y=-105.7..-100.5, 4.90 x 6.50 mm)
    qr_cut = Part.makeBox(4.90, 5.2, 6.50, Vector(xc - 2.45, y0 - 0.2, -3.25))
    hollow = hollow.cut(qr_cut)

    # Symmetric open-ear speaker acoustic nozzle (bottom-inboard slot at Y=-59.5..-50.5, Z=-5.2..-3.9)
    nozzle_x = 65.50 if side == "R" else -67.30
    spk_nozzle = Part.makeBox(1.80, 9.0, 1.5, Vector(nozzle_x, -59.5, -5.2))
    vent_x = 67.40 if side == "R" else -68.60
    spk_vent = Part.makeBox(1.20, 4.0, 1.5, Vector(vent_x, -57.0, 3.9))
    hollow = hollow.cut(spk_nozzle).cut(spk_vent)

    # Bottom-port MEMS mic acoustic vent hole (Ø1.10mm on bottom wall, coaxial with H_MK1_ACOUSTIC Y=-52.15 & H_MK2_ACOUSTIC Y=-40.75!)
    mic_y = -52.15 if side == "R" else -40.75
    mic_port = Part.makeCylinder(0.55, 2.0, Vector(xc, mic_y, -5.2), Vector(0, 0, 1))
    hollow = hollow.cut(mic_port)

    # Right temple ONLY: Downward USB-C aperture widened to 3.60 x 9.50 mm centered on real 3.16mm GCT USB4505-GF-A (X=67.82, Y=-90.35)!
    if side == "R":
        usbc_cut = Part.makeBox(3.60, 9.50, 2.50, Vector(67.82 - 1.80, -90.35 - 4.75, -5.50))
        hollow = hollow.cut(usbc_cut)

    # Split clamshell cleanly into Outer Body and Inner Skin Cover at the inboard seam plane!
    if side == "R":
        cover_mask = Part.makeBox(0.92, y_len + 1.0, 11.0, Vector(64.48, y0 - 0.5, -5.5))
        body_mask = Part.makeBox(6.15, y_len + 1.0, 11.0, Vector(65.40, y0 - 0.5, -5.5))
    else:
        cover_mask = Part.makeBox(0.92, y_len + 1.0, 11.0, Vector(-65.40, y0 - 0.5, -5.5))
        body_mask = Part.makeBox(6.15, y_len + 1.0, 11.0, Vector(-71.55, y0 - 0.5, -5.5))

    outer_body = hollow.common(body_mask)
    inner_cover = hollow.common(cover_mask)

    # Add 3x M1.2x2.5 Torx screws in inter-module gaps (strictly outside PCB footprints!)
    screw_ys = [-15.8, -60.0, -80.4] if side == "R" else [-15.8, -47.8, -99.3]
    screws = []
    for sy in screw_ys:
        if side == "R":
            sc = Part.makeCylinder(0.60, 2.40, Vector(64.50, sy, 4.45), Vector(1, 0, 0))
        else:
            sc = Part.makeCylinder(0.60, 2.40, Vector(-64.50, sy, 4.45), Vector(-1, 0, 0))
        screws.append(sc)
    screw_compound = Part.makeCompound(screws)

    # Thermal management liners (APG 0.10mm outboard away from ANT1 + local MK1 1.10mm max-height cutout + 0.32mm inboard skin isolation liner)
    if side == "R":
        apg_raw = Part.makeBox(0.10, 35.0, 7.2, Vector(70.42, -58.5, -3.6))          # Y=-58.5..-23.5 (clear of ANT1!)
        mk1_relief = Part.makeBox(0.20, 5.2, 3.8, Vector(70.37, -55.5, -0.2))       # Local relief over MK1 (PUI DMM-4026 1.10mm max!)
        apg = apg_raw.cut(mk1_relief)
        skin_liner = Part.makeBox(0.32, 30.0, 7.2, Vector(65.42, -48.0, -3.6))      # Front PCB1 hotspot skin shield
    else:
        apg = Part.makeBox(0.10, 27.0, 7.0, Vector(-70.52, -44.2, -3.5))            # Stops at -44.2 -> clear of L_QR_FPC (-44.5)!
        skin_liner = Part.makeBox(0.32, 29.0, 7.0, Vector(-65.74, -46.5, -3.5))

    return {
        f"A0_Temple_{side}_Outer_Body": outer_body,
        f"A0_Temple_{side}_Inner_Cover": inner_cover,
        f"Fasteners_M1p2_Set_{side}": screw_compound,
        f"Thermal_APG_Spreader_{side}": apg,
        f"Thermal_Skin_Liner_{side}": skin_liner,
    }


def build_quick_release_and_mini_temple(side: str):
    """
    Build SA05 for side R or L:
      - 8-pin magnetic quick-release female socket (fixed temple Y=-105.0..-99.5) w/ Pin 7 recessed 0.18mm
      - 2x N52SH retention magnets + tactile slide latch + IPX4 silicone perimeter seal
      - Male quick-release plug + 50mm ergonomic mini battery temple (6x8mm outer, curved ear tip)
      - GRP220535 31mAh removable battery (INTERIM_ENVELOPE_MODEL)
    """
    sgn = 1.0 if side == "R" else -1.0
    xc = sgn * P["temple_x_center"]
    y_split = P["temple_y_qr_split"]  # -105.0

    # --- Female QR Socket (Y=-105.0..-99.5, 4.80 x 5.50 x 6.40 mm) ---
    fem_body = Part.makeBox(4.80, 5.20, 6.40, Vector(xc - 2.40, y_split + 0.30, -3.20))
    # 8 spring-loaded pogo plungers protruding toward -Y across split plane (2 rows X, 4 cols Z)
    # Pin 7 (row 2, col 3 -> DET_INT#) recessed by 0.18mm!
    pogo_pins = []
    for r_idx, dx in enumerate([-0.635, 0.635]):
        for c_idx, dz in enumerate([-1.905, -0.635, 0.635, 1.905]):
            pin_num = r_idx * 4 + c_idx + 1
            recess = 0.18 if pin_num == 7 else 0.0
            tip_len = 0.48 - recess
            p = Part.makeCylinder(0.24, tip_len + 0.50, Vector(xc + dx, y_split + 0.30, dz), Vector(0, -1, 0))
            pogo_pins.append(p)
    fem_assy = fem_body.fuse(Part.makeCompound(pogo_pins))

    # 2x N52SH anti-reverse magnets (top/bottom of socket)
    mag_f1 = Part.makeCylinder(0.95, 1.40, Vector(xc, y_split + 1.80, 2.75), Vector(0, -1, 0))
    mag_f2 = Part.makeCylinder(0.95, 1.40, Vector(xc, y_split + 1.80, -2.75), Vector(0, -1, 0))
    # Tactile slide-latch release pawl on bottom edge of fixed temple end
    latch = Part.makeBox(2.40, 4.20, 0.85, Vector(xc - 1.20, y_split + 0.40, -4.45))
    # IPX4 perimeter silicone compression ring at split face (Y=-105.05..-104.70)
    seal_out = Part.makeBox(5.20, 0.35, 6.80, Vector(xc - 2.60, y_split - 0.05, -3.40))
    seal_in = Part.makeBox(4.40, 0.55, 6.00, Vector(xc - 2.20, y_split - 0.15, -3.00))
    ipx4_seal = seal_out.cut(seal_in)

    # --- Male Mini Temple Plug (Y=-108.5..-105.1) + 50mm Mini Shell (Y=-155.0..-105.1) ---
    # Mini shell straight battery section (Y=-149.0..-105.1, 6.0 x 8.0 mm outer) + ergonomic curved ear tip (-149..-155)
    mini_outer = Part.makeBox(6.0, 43.9, 8.0, Vector(xc - 3.0, y_split - 44.0, -4.0))
    long_m = [e for e in mini_outer.Edges if abs(e.Length - 43.9) < 0.1]
    mini_outer = safe_fillet(mini_outer, 1.0, long_m)
    # Ergonomic downward-curved ear-hook tip (6mm extension sloping -14 deg down)
    tip = Part.makeBox(5.6, 6.5, 7.4, Vector(xc - 2.8, y_split - 50.0, -4.8))
    tip = safe_fillet(tip, 1.2, tip.Edges)
    mini_outer = mini_outer.fuse(tip)

    mini_inner = Part.makeBox(4.10, 40.5, 6.10, Vector(xc - 2.05, y_split - 43.5, -3.05))
    mini_hollow = mini_outer.cut(mini_inner)
    # Front plug cavity open at Y=-105.1
    mini_front_cut = Part.makeBox(4.30, 3.6, 6.20, Vector(xc - 2.15, y_split - 3.7, -3.10))
    mini_hollow = mini_hollow.cut(mini_front_cut)

    # Split mini temple into body + inboard snap cover for zero-tooling battery serviceability
    if side == "R":
        mcov_mask = Part.makeBox(0.95, 51.0, 12.0, Vector(xc - 3.05, y_split - 50.5, -6.0))
        mbod_mask = Part.makeBox(5.15, 51.0, 12.0, Vector(xc - 2.10, y_split - 50.5, -6.0))
    else:
        mcov_mask = Part.makeBox(0.95, 51.0, 12.0, Vector(xc + 2.10, y_split - 50.5, -6.0))
        mbod_mask = Part.makeBox(5.15, 51.0, 12.0, Vector(xc - 3.05, y_split - 50.5, -6.0))
    mini_body = mini_hollow.common(mbod_mask)
    mini_cover = mini_hollow.common(mcov_mask)

    # Male 8-pin target carrier block (Y=-108.5..-105.1)
    male_plug = Part.makeBox(4.00, 3.20, 6.00, Vector(xc - 2.00, y_split - 3.40, -3.00))

    # Removable battery GRP220535 (2.38 x 38.0 x 5.60 mm) inside mini cavity
    bat_rem = Part.makeBox(2.38, 38.0, 5.60, Vector(xc - 1.19, P["bat_rem_y_front"] - 38.0, -2.80))
    # PCM board endcap visual feature on battery front
    pcm = Part.makeBox(2.30, 2.20, 5.40, Vector(xc - 1.15, P["bat_rem_y_front"] - 2.20, -2.70))
    bat_rem = bat_rem.fuse(pcm)

    return {
        f"QR_Socket_8Pin_Mag_{side}_INTERIM": fem_assy,
        f"QR_Magnets_N52_{side}": mag_f1.fuse(mag_f2),
        f"QR_Slide_Latch_{side}": latch,
        f"QR_IPX4_Seal_{side}": ipx4_seal,
        f"QR_Male_Plug_{side}_INTERIM": male_plug,
        f"A0_Mini_Temple_{side}_Body": mini_body,
        f"A0_Mini_Temple_{side}_Cover": mini_cover,
        f"BAT_{side}_REM_GRP220535_INTERIM": bat_rem,
    }


def build_rear_headband_reservation():
    """Build SA06: Open-concept 600mAh rear headband battery docking interface reservation (D03, non-frozen)."""
    # Positioned 18mm aft of the mini-temple tips (parked / dockable concept showing alignment datum to X=+/-68)
    y_dock = -168.0
    # Curved occipital band connecting X=-68..+68
    pts = [
        Vector(-68.0, y_dock + 10.0, -2.0),
        Vector(-60.0, y_dock - 15.0, -4.0),
        Vector(0.0, y_dock - 28.0, -6.0),
        Vector(60.0, y_dock - 15.0, -4.0),
        Vector(68.0, y_dock + 10.0, -2.0),
    ]
    bs = Part.BSplineCurve()
    bs.interpolate(pts)
    wire = Part.Wire([bs.toShape()])
    sec = Part.makeCircle(3.2, pts[0], Vector(0, -1, 0))
    band = wire.makePipeShell([Part.Wire([sec])], True, True)
    # Central 600mAh LP503040 battery pod enclosure at occipital center (46 x 12 x 34 mm)
    pod = Part.makeBox(46.0, 9.0, 28.0, Vector(-23.0, y_dock - 33.5, -20.0))
    pod = safe_fillet(pod, 2.5, pod.Edges)
    # Dual-arm 8-pin docking flange connectors matching Y=-105.0 QR interface
    flange_r = Part.makeBox(6.0, 6.0, 8.0, Vector(65.0, y_dock + 10.0, -6.0))
    flange_l = Part.makeBox(6.0, 6.0, 8.0, Vector(-71.0, y_dock + 10.0, -6.0))
    return {"REAR_HEADBAND_600MAH_RESV_TBD": band.fuse(pod).fuse(flange_r).fuse(flange_l)}


def build_offboard_temple_internals():
    """Build speakers, fixed base batteries, and internal static FPCs (Tail 10P & Left 8P QR FPC)."""
    parts = {}
    # Symmetric INBOARD open-ear 0712 ultra-slim speakers (2.0 x 12.0 x 7.0 mm, Y=-61.00..-49.00)
    spk_r = Part.makeBox(2.00, 12.00, 7.00, Vector(65.50, -61.00, -3.50))
    spk_l = Part.makeBox(2.00, 12.00, 7.00, Vector(-67.50, -61.00, -3.50))
    parts["SPK_R_0712_SLIM_INTERIM"] = spk_r
    parts["SPK_L_0712_SLIM_INTERIM"] = spk_l

    # BAT_R_BASE (LP400718: 4.00 x 19.00 x 7.50 mm) at X=[66.15, 70.15], Y=[-80.35, -61.35], Z=[-3.75, +3.75]
    bat_rb = Part.makeBox(4.00, 19.00, 7.50, Vector(66.15, -80.35, -3.75))
    parts["BAT_R_BASE_LP400718_INTERIM"] = bat_rb

    # BAT_L_BASE (GRP220550: 2.62 x 50.00 x 5.60 mm) at X=[-70.30, -67.68], Y=[-98.50, -48.50], Z=[-2.80, +2.80]
    bat_lb = Part.makeBox(2.62, 50.00, 5.60, Vector(-70.30, -98.50, -2.80))
    parts["BAT_L_BASE_GRP220550_INTERIM"] = bat_lb

    # TAIL_FPC_10P: Stepped static flex from J_TAIL_1 (X_pcb1=29.5 -> Y=-46.5) passing between SPK_R (67.50) & PCB1 B.Cu (68.55)
    # IC01 mechanical-first relief: shifted inboard to X=[67.70, 67.85] (+0.20mm clear of SPK_R; 0.70mm B.Cu headroom clearing 0.55mm Q_OFF_RR/RB!),
    # then stepping inboard at Y=-61.25 to X=[65.60, 65.75] beside BAT_R_BASE (Y=-82.25..-61.15)!
    tail_seg1 = Part.makeBox(0.15, 12.10, 3.20, Vector(67.70, -61.10, -1.60))
    tail_step = Part.makeBox(2.25, 0.15, 3.20, Vector(65.60, -61.25, -1.60))
    tail_seg2 = Part.makeBox(0.15, 21.00, 3.20, Vector(65.60, -82.25, -1.60))
    parts["TAIL_FPC_10P_R"] = tail_seg1.fuse(tail_step).fuse(tail_seg2)

    # L_QR_FPC_8P (NEW IN ME-01: 8-pin static flex from PCB2 J_POGO_L along outboard corridor X=[-70.50, -70.35],
    # cleanly spanning Y=[-99.85, -44.60] -> clear of APG (-44.2) and QR Socket (-100.0)!)
    l_qr_fpc = Part.makeBox(0.15, 55.25, 4.20, Vector(-70.50, -99.85, -2.10))
    parts["L_QR_FPC_8P_L"] = l_qr_fpc

    return parts


def build_pcb_substrates():
    """Build exact 6L/4L 0.80mm PCB1, PCB2, PCB3 substrates aligned 1:1 with MASTER ab28e60 datum notches (25.50/12.00/3.50) & PCB3 USB-C U-slot."""
    # PCB1: 42.0 x 7.80 x 0.80mm at X=[68.55, 69.35], Y=[-59.00, -17.00], Z=[-3.90, +3.90]; DN_PCB1_1 @ x_pcb=25.50 (Y=-43.10..-41.90)
    pcb1 = Part.makeBox(0.80, 42.00, 7.80, Vector(68.55, -59.00, -3.90))
    pcb1 = pcb1.cut(Part.makeBox(1.2, 1.20, 0.45, Vector(68.35, -43.10, 3.45)))

    # PCB2: 30.0 x 7.40 x 0.80mm at X=[-69.20, -68.40], Y=[-47.00, -17.00], Z=[-3.70, +3.70]; DN_PCB2_1 @ x_pcb=12.00 (Y=-29.60..-28.40)
    pcb2 = Part.makeBox(0.80, 30.00, 7.40, Vector(-69.20, -47.00, -3.70))
    pcb2 = pcb2.cut(Part.makeBox(1.2, 1.20, 0.45, Vector(-69.40, -29.60, 3.25)))

    # PCB3: 17.0 x 7.40 x 0.80mm (4L ENIG TH) at X=[67.60, 68.40], Y=[-98.00, -81.00], Z=[-3.70, +3.70]; DN_PCB3_1 @ x_pcb=3.50 (Y=-85.10..-83.90)
    pcb3 = Part.makeBox(0.80, 17.00, 7.40, Vector(67.60, -98.00, -3.70))
    # Mid-mount USB-C U-slot (IC01-R1-C 8e0a2cee: 9.24x4.65mm x_pcb=[4.73, 13.97] -> Y_world=[-94.97, -85.73], inner corner R=0.40mm)
    uslot_main = Part.makeBox(1.2, 9.24, 4.25, Vector(67.40, -94.97, -3.70))
    uslot_top = Part.makeBox(1.2, 8.44, 0.45, Vector(67.40, -94.57, 0.50))
    uslot_c1 = Part.makeCylinder(0.40, 1.2, Vector(67.40, -86.13, 0.55), Vector(1, 0, 0))
    uslot_c2 = Part.makeCylinder(0.40, 1.2, Vector(67.40, -94.57, 0.55), Vector(1, 0, 0))
    usbc_slot = uslot_main.fuse(uslot_top).fuse(uslot_c1).fuse(uslot_c2)
    pcb3 = pcb3.cut(usbc_slot)
    # Cut 4x plated TH shell retention stake slots (S1..S4 at x_pcb=4.16/14.54, y_pcb=3.60/6.20)
    for sx_pcb, sy_pcb in ((4.16, 6.20), (4.16, 3.60), (14.54, 6.20), (14.54, 3.60)):
        wy_s = -81.00 - sx_pcb
        wz_s = 3.70 - sy_pcb
        pcb3 = pcb3.cut(Part.makeBox(1.2, 0.44, 0.99, Vector(67.40, wy_s - 0.22, wz_s - 0.495)))
    pcb3 = pcb3.cut(Part.makeBox(1.2, 1.20, 0.45, Vector(67.40, -85.10, 3.25)))

    return {
        "PCB1_Right_Main_6L_0p8mm": pcb1,
        "PCB2_Left_Sub_6L_0p8mm": pcb2,
        "PCB3_Right_Tail_USBC_6L_0p8mm": pcb3,
    }


def main():
    parser = argparse.ArgumentParser(description="Build ZYD HALO ME-02 FreeCAD 1.1.3 Master Assembly.")
    parser.add_argument("--snapshot", type=str, default=str(SNAP_PATH), help="Path to PCB layout snapshot JSON")
    parser.add_argument("--baseline-geometry", action="store_true", help="Build pre-D09-W01 solid baseline geometry instead of lightweight candidate")
    args = parser.parse_args()
    snap_file = Path(args.snapshot)
    lightweight = not args.baseline_geometry

    snap = json.loads(snap_file.read_text(encoding="utf-8"))
    cat = json.loads(CAT_PATH.read_text(encoding="utf-8"))
    pkg_map = cat["pcb_footprint_packages"]
    off_map = cat["offboard_modules"]

    doc = FreeCAD.newDocument("ZYD_HALO_ME02_MASTER")

    # 1. Export traceable component STEP library (unique package geometries + offboard modules)
    exported_lib_steps = set()
    for fpid, pkg in pkg_map.items():
        stp_name = pkg["step_model"]
        if stp_name not in exported_lib_steps:
            shp = build_component_local_shape(pkg)
            tmp_obj = doc.addObject("Part::Feature", "LIB_TMP")
            tmp_obj.Shape = shp
            doc.recompute()
            Part.export([tmp_obj], str(LIB_DIR / stp_name))
            doc.removeObject(tmp_obj.Name)
            exported_lib_steps.add(stp_name)

    # 2. Build all structural & mechanical subassemblies
    sa01 = build_front_frame_assembly(lightweight=lightweight)
    hinge_r = build_hidden_hinge("R")
    hinge_l = build_hidden_hinge("L")
    sa04 = {**hinge_r, **hinge_l}
    temple_r = build_split_temple_shell("R")
    temple_l = build_split_temple_shell("L")
    qr_r = build_quick_release_and_mini_temple("R")
    qr_l = build_quick_release_and_mini_temple("L")
    sa05 = {**qr_r, **qr_l}
    sa06 = build_rear_headband_reservation()
    internals = build_offboard_temple_internals()
    pcbs = build_pcb_substrates()

    # Export offboard module STEP models to step_library/
    offboard_step_exports = {
        "BAT_LP400718_INTERIM_RFQ02.step": internals["BAT_R_BASE_LP400718_INTERIM"],
        "BAT_GRP220550_INTERIM_RFQ01.step": internals["BAT_L_BASE_GRP220550_INTERIM"],
        "BAT_GRP220535_INTERIM_RFQ01.step": qr_r["BAT_R_REM_GRP220535_INTERIM"],
        "SPK_0712_2MM_INTERIM_RFQ05.step": internals["SPK_R_0712_SLIM_INTERIM"],
        "CAM_OV5640_MOD_INTERIM.step": sa01["CAM_OV5640_MOD_INTERIM"],
        "CONN_DF40C_20DP_OPT.step": sa01["J_OPT_DF40C_20DP_R"],
        "QR_8PIN_MAG_POGO_INTERIM_RFQ03.step": qr_r["QR_Socket_8Pin_Mag_R_INTERIM"],
        "TI_HIDDEN_HINGE_ME01.step": hinge_r["A0_Hinge_Stator_Ti_R"].fuse(hinge_r["A0_Hinge_Rotor_Ti_R"]).fuse(hinge_r["HNG_Pin_SUS304_R"]),
        "A1_OPT_ENGINE_RESERVATION_TBD.step": sa01["A1_OPT_ENGINE_RESV_R_TBD"],
        "REAR_HEADBAND_INTERFACE_RESERVATION.step": sa06["REAR_HEADBAND_600MAH_RESV_TBD"],
    }
    for stp_name, shp in offboard_step_exports.items():
        tmp_obj = doc.addObject("Part::Feature", "LIB_OFF")
        tmp_obj.Shape = shp
        doc.recompute()
        Part.export([tmp_obj], str(LIB_DIR / stp_name))
        doc.removeObject(tmp_obj.Name)

    # 3. Place ALL real PCB footprints from active snapshot (330 FPs on MASTER 3d4ce327, prefix-agnostic)!
    pcb_comp_shapes = {"PCB1": [], "PCB2": [], "PCB3": []}
    manifest_rows = []
    snap_tag = snap.get("snapshot_tag") or snap.get("baseline_tag") or "R5-R6-R3_IC01_R1D_MASTER_3d4ce327"
    is_legacy_z3_conflict_snap = any(k in snap_tag for k in ("ab28e60", "284696a"))

    # Legacy IC01-R1-B target coordinates (ONLY applied if rebuilding old ab28e60/284696a snapshots; 3d4ce327 has 0 collisions!)
    z3_target_overrides = (
        {
            ("PCB1", "C2"): (37.60, 5.40, 0.0, "F.Cu"),
            ("PCB1", "C3"): (31.60, 4.50, 90.0, "F.Cu"),
            ("PCB3", "R_WET_SNS_R"): (10.20, 1.25, 0.0, "B.Cu"),
            ("PCB3", "R_VTH_R2"): (11.40, 1.25, 0.0, "B.Cu"),
        }
        if is_legacy_z3_conflict_snap
        else {}
    )

    for bid in ("PCB1", "PCB2", "PCB3"):
        board_data = snap["boards"][bid]
        for fp in board_data["footprints"]:
            fpid = fp["footprint"]
            pkg = resolve_pkg(pkg_map, fpid)
            local_shp = build_component_local_shape(pkg)
            is_mid = pkg.get("style") == "usbc_midmount"
            # For J_USB mid-mount downward exit on PCB3 (284696a2 already sets y_pcb=5.30!)
            y_use = 5.30 if (bid == "PCB3" and fp["ref"] == "J_USB") else fp["y_mm"]
            w_shp = map_pcb_local_to_world(local_shp, bid, fp["x_mm"], y_use, fp["rot_deg"], fp["layer"], is_midmount=is_mid)
            note = f"EXACT_{snap_tag}_SNAPSHOT"
            if bid == "PCB1" and fp["ref"] == "J_TAIL_1" and fp["x_mm"] > 32.0:
                note = "R6R2_UNMODIFIED_CONFLICT_5p960mm3; ECO-ME-01A_TARGET_BCU_29p50_3p90"
            elif bid == "PCB1" and fp["ref"] == "J_TAIL_1":
                note = "ECO-ME-01A_CLOSED_IN_284696a2 (B.Cu 29.50, 3.90; 0.000mm3 vs SPK_R & MK1)"
            elif (bid, fp["ref"]) in z3_target_overrides and fp["layer"] == "B.Cu" and fp["x_mm"] > 32.0:
                note = "IC01-R1_OPEN_Z3_CONFLICT_IN_284696a2 (collides TAIL_FPC_10P_R; ME02 target slot provided)"
            elif bid == "PCB3" and fp["ref"] == "J_USB":
                note = "ECO-ME-02_USLOT_CUT_IN_284696a2 (GCT USB4505-GF-A 3.16mm height; shell aperture widened 9.50x3.60mm)"
            pcb_comp_shapes[bid].append((fp["ref"], w_shp, pkg, fp, note))
            bb = w_shp.BoundBox
            manifest_rows.append(
                {
                    "subassembly": "SA02_Right_Temple" if bid in ("PCB1", "PCB3") else "SA03_Left_Temple",
                    "parent_board": bid,
                    "refdes_or_id": f"{bid}_{fp['ref']}",
                    "bom_id": pkg["bom_id"],
                    "mpn": pkg["mpn"],
                    "model_class": pkg["model_class"],
                    "model_confidence": pkg.get("model_confidence", "HIGH_VENDOR_MECHANICAL_DRAWING"),
                    "mass_confidence": pkg.get("mass_confidence", "MEDIUM_DATASHEET_OR_JEDEC_EST"),
                    "step_file": f"step_library/{pkg['step_model']}",
                    "dims_mm": f"{pkg['body_x_mm']}x{pkg['body_y_mm']}x{pkg.get('mated_stack_height_z_mm', pkg['height_z_mm'])}",
                    "world_center_mm": f"({bb.Center.x:.2f}, {bb.Center.y:.2f}, {bb.Center.z:.2f})",
                    "unit_mass_g": pkg["unit_mass_g"],
                    "dimension_source": pkg["dimension_source"],
                    "mapping_note": note,
                }
            )

    # 4. Organize FreeCAD document groups & add all objects cleanly
    def add_group_objects(grp_name: str, shape_dict: dict):
        grp = doc.addObject("App::DocumentObjectGroup", grp_name)
        objs = []
        for name, shp in shape_dict.items():
            o = doc.addObject("Part::Feature", name)
            o.Shape = shp
            grp.addObject(o)
            objs.append(o)
        return grp, objs

    sa02_shapes = {
        **temple_r,
        "PCB1_Right_Main_6L_0p8mm": pcbs["PCB1_Right_Main_6L_0p8mm"],
        "PCB3_Right_Tail_USBC_6L_0p8mm": pcbs["PCB3_Right_Tail_USBC_6L_0p8mm"],
        "SPK_R_0712_SLIM_INTERIM": internals["SPK_R_0712_SLIM_INTERIM"],
        "BAT_R_BASE_LP400718_INTERIM": internals["BAT_R_BASE_LP400718_INTERIM"],
        "TAIL_FPC_10P_R": internals["TAIL_FPC_10P_R"],
    }
    sa03_shapes = {
        **temple_l,
        "PCB2_Left_Sub_6L_0p8mm": pcbs["PCB2_Left_Sub_6L_0p8mm"],
        "SPK_L_0712_SLIM_INTERIM": internals["SPK_L_0712_SLIM_INTERIM"],
        "BAT_L_BASE_GRP220550_INTERIM": internals["BAT_L_BASE_GRP220550_INTERIM"],
        "L_QR_FPC_8P_L": internals["L_QR_FPC_8P_L"],
    }

    for bid, target_dict in (("PCB1", sa02_shapes), ("PCB3", sa02_shapes), ("PCB2", sa03_shapes)):
        p0201_list = []
        for ref, w_shp, pkg, fp, note in pcb_comp_shapes[bid]:
            if pkg.get("style") == "npth_hole":
                target_dict[f"{bid}_{ref}_NPTH_MARKER"] = w_shp
                continue
            if "0201" in fp["footprint"]:
                p0201_list.append(w_shp)
            else:
                safe_name = f"{bid}_{ref}".replace("-", "_")
                if bid == "PCB1" and ref == "J_TAIL_1" and fp["x_mm"] > 32.0:
                    target_dict[f"{safe_name}_R6R2_ORIG_CONFLICT"] = w_shp
                    loc = build_component_local_shape(pkg)
                    reloc = map_pcb_local_to_world(loc, "PCB1", 29.50, 3.90, 0.0, "B.Cu", is_midmount=False)
                    target_dict[f"{safe_name}_ECO_ME01A_TARGET"] = reloc
                elif (bid, ref) in z3_target_overrides and (
                    (bid == "PCB1" and fp["layer"] == "B.Cu" and fp["x_mm"] > 32.0)
                    or (bid == "PCB3" and fp["layer"] == "B.Cu" and fp["y_mm"] >= 2.00)
                ):
                    target_dict[f"{safe_name}_ORIG_CONFLICT"] = w_shp
                    tx, ty, trot, tlay = z3_target_overrides[(bid, ref)]
                    loc = build_component_local_shape(pkg)
                    reloc = map_pcb_local_to_world(loc, bid, tx, ty, trot, tlay, is_midmount=False)
                    target_dict[f"{safe_name}_ME02_IC01R1B_TARGET"] = reloc
                else:
                    target_dict[safe_name] = w_shp
        if p0201_list:
            target_dict[f"{bid}_Passives_0201_All_{len(p0201_list)}pcs"] = Part.makeCompound(p0201_list)

    _, objs_sa01 = add_group_objects("SA01_Front_Frame_Brow_Optical", sa01)
    _, objs_sa02 = add_group_objects("SA02_Right_Temple_PCB1_PCB3_USBC", sa02_shapes)
    _, objs_sa03 = add_group_objects("SA03_Left_Temple_PCB2_LBase", sa03_shapes)
    _, objs_sa04 = add_group_objects("SA04_Hidden_Hinges_Dynamic_FPC", sa04)
    _, objs_sa05 = add_group_objects("SA05_Dual_QuickRelease_MiniTemples", sa05)
    _, objs_sa06 = add_group_objects("SA06_Rear_Headband_Interface_Reservation", sa06)

    doc.recompute()

    # 5. Save Native Editable FCStd & Master + Subassembly STEP files
    fcstd_path = CAD_DIR / "ZYD_HALO_ME02_Master_Assembly.FCStd"
    doc.saveAs(str(fcstd_path))

    master_step_path = CAD_DIR / "ZYD_HALO_ME02_Master_Assembly.step"
    master_objs = [o for o in (objs_sa01 + objs_sa02 + objs_sa03 + objs_sa04 + objs_sa05) if "ORIG_CONFLICT" not in o.Name]
    Part.export(master_objs, str(master_step_path))
    Part.export(objs_sa01, str(SUB_DIR / "SA01_Front_Frame_Brow_Optical.step"))
    Part.export([o for o in objs_sa02 if "ORIG_CONFLICT" not in o.Name], str(SUB_DIR / "SA02_Right_Temple_PCB1_PCB3_USBC.step"))
    Part.export(objs_sa03, str(SUB_DIR / "SA03_Left_Temple_PCB2_LBase.step"))
    Part.export(objs_sa04, str(SUB_DIR / "SA04_Hidden_Hinges_Dynamic_FPC.step"))
    Part.export(objs_sa05, str(SUB_DIR / "SA05_Dual_QuickRelease_MiniTemples.step"))
    Part.export(objs_sa06, str(SUB_DIR / "SA06_Rear_Headband_Interface_Reservation.step"))

    # 6. Export Zero-Tooling A0 Manufacturing STLs (for JLC3DP MECH-05 / RFQ-04!)
    stl_targets = {
        "A0_Front_Frame_Main.stl": sa01["A0_Front_Frame_Main"],
        "A0_Front_Brow_Cover.stl": sa01["A0_Front_Brow_Cover"],
        "A0_Temple_R_Outer_Body.stl": temple_r["A0_Temple_R_Outer_Body"],
        "A0_Temple_R_Inner_Cover.stl": temple_r["A0_Temple_R_Inner_Cover"],
        "A0_Temple_L_Outer_Body.stl": temple_l["A0_Temple_L_Outer_Body"],
        "A0_Temple_L_Inner_Cover.stl": temple_l["A0_Temple_L_Inner_Cover"],
        "A0_Mini_Temple_R_Body.stl": qr_r["A0_Mini_Temple_R_Body"],
        "A0_Mini_Temple_R_Cover.stl": qr_r["A0_Mini_Temple_R_Cover"],
        "A0_Mini_Temple_L_Body.stl": qr_l["A0_Mini_Temple_L_Body"],
        "A0_Mini_Temple_L_Cover.stl": qr_l["A0_Mini_Temple_L_Cover"],
        "A0_Hinge_Stator_Ti.stl": hinge_r["A0_Hinge_Stator_Ti_R"],
        "A0_Hinge_Rotor_Ti.stl": hinge_r["A0_Hinge_Rotor_Ti_R"],
    }
    for fname, shp in stl_targets.items():
        mesh = MeshPart.meshFromShape(Shape=shp, LinearDeflection=0.05, AngularDeflection=0.25, Relative=False)
        mesh.write(str(STL_DIR / fname))

    # 7. Append offboard & structural parts to manifest and cache exact B-Rep volumes + CoG + confidence!
    # Densities aligned 100% with SCM-01 MECH-05 (JLC Black SLA 1.15 front frame + 3201PA-F SLS 1.01 temples)!
    structural_catalog = [
        ("SA01", "A0_Front_Frame_Main", "U5-32", "JLC_Black_SLA_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA01_Front_Frame_Brow_Optical.step", 1.15, sa01["A0_Front_Frame_Main"]),
        ("SA01", "A0_Front_Brow_Cover", "U5-32", "JLC_Black_SLA_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA01_Front_Frame_Brow_Optical.step", 1.15, sa01["A0_Front_Brow_Cover"]),
        ("SA01", "A0_Opt_Pocket_Cover_R", "U5-32", "JLC_Black_SLA_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA01_Front_Frame_Brow_Optical.step", 1.15, sa01["A0_Opt_Pocket_Cover_R"]),
        ("SA01", "A0_Opt_Pocket_Cover_L", "U5-32", "JLC_Black_SLA_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA01_Front_Frame_Brow_Optical.step", 1.15, sa01["A0_Opt_Pocket_Cover_L"]),
        ("SA01", "A0_PC_Demo_Lens_R", "U5-34", "PC_Optical_1p5mm_MECH10", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA01_Front_Frame_Brow_Optical.step", 1.20, sa01["A0_PC_Demo_Lens_R"]),
        ("SA01", "A0_PC_Demo_Lens_L", "U5-34", "PC_Optical_1p5mm_MECH10", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA01_Front_Frame_Brow_Optical.step", 1.20, sa01["A0_PC_Demo_Lens_L"]),
        ("SA01", "Nose_Pad_Assy_R", "U5-33", "Silicone+Ti", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA01_Front_Frame_Brow_Optical.step", 1.25, sa01["Nose_Pad_Assy_R"]),
        ("SA01", "Nose_Pad_Assy_L", "U5-33", "Silicone+Ti", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA01_Front_Frame_Brow_Optical.step", 1.25, sa01["Nose_Pad_Assy_L"]),
        ("SA01", "CAM_OV5640_MOD_INTERIM", "U5-13", "OV5640-DVP-MOD", "INTERIM_ENVELOPE_MODEL", "LOW_INTERIM_CONSERVATIVE_ENVELOPE_RFQ_PENDING", "LOW_PUBLIC_CATALOG_UNWEIGHED_RFQ_PENDING", "step_library/CAM_OV5640_MOD_INTERIM.step", None, sa01["CAM_OV5640_MOD_INTERIM"]),
        ("SA01", "J_OPT_DF40C_20DP_R", "U5-17", "DF40C-20DP-0.4V(51)", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_MECHANICAL_DRAWING", "MEDIUM_DATASHEET_OR_JEDEC_EST", "step_library/CONN_DF40C_20DP_OPT.step", None, sa01["J_OPT_DF40C_20DP_R"]),
        ("SA01", "J_OPT_DF40C_20DP_L", "U5-17", "DF40C-20DP-0.4V(51)", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_MECHANICAL_DRAWING", "MEDIUM_DATASHEET_OR_JEDEC_EST", "step_library/CONN_DF40C_20DP_OPT.step", None, sa01["J_OPT_DF40C_20DP_L"]),
        ("SA01", "A1_OPT_ENGINE_RESV_R_TBD", "OPT_TBD", "TBD_OPTICAL_REPO", "ADJUSTABLE_OPTICAL_RESERVATION", "TBD_INDEPENDENT_OPTICAL_REPO_NOT_FROZEN", "EXCLUDED_A0_AND_TBD_A1_PLACEHOLDER", "step_library/A1_OPT_ENGINE_RESERVATION_TBD.step", 0.0, sa01["A1_OPT_ENGINE_RESV_R_TBD"]),
        ("SA01", "A1_OPT_ENGINE_RESV_L_TBD", "OPT_TBD", "TBD_OPTICAL_REPO", "ADJUSTABLE_OPTICAL_RESERVATION", "TBD_INDEPENDENT_OPTICAL_REPO_NOT_FROZEN", "EXCLUDED_A0_AND_TBD_A1_PLACEHOLDER", "step_library/A1_OPT_ENGINE_RESERVATION_TBD.step", 0.0, sa01["A1_OPT_ENGINE_RESV_L_TBD"]),
        ("SA02", "A0_Temple_R_Outer_Body", "U5-32", "3201PA-F_SLS_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA02_Right_Temple_PCB1_PCB3_USBC.step", 1.01, temple_r["A0_Temple_R_Outer_Body"]),
        ("SA02", "A0_Temple_R_Inner_Cover", "U5-32", "3201PA-F_SLS_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA02_Right_Temple_PCB1_PCB3_USBC.step", 1.01, temple_r["A0_Temple_R_Inner_Cover"]),
        ("SA02", "Thermal_APG_Spreader_R", "U5-33", "APG_0p10mm_Insulated", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA02_Right_Temple_PCB1_PCB3_USBC.step", 1.80, temple_r["Thermal_APG_Spreader_R"]),
        ("SA02", "Thermal_Skin_Liner_R", "U5-33", "Silicone_Foam_0p32mm", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA02_Right_Temple_PCB1_PCB3_USBC.step", 0.45, temple_r["Thermal_Skin_Liner_R"]),
        ("SA02", "SPK_R_0712_SLIM_INTERIM", "U5-15", "CN-0712-OPEN-EAR-2MM", "INTERIM_ENVELOPE_MODEL", "LOW_INTERIM_CONSERVATIVE_ENVELOPE_RFQ_PENDING", "LOW_PUBLIC_CATALOG_UNWEIGHED_RFQ_PENDING", "step_library/SPK_0712_2MM_INTERIM_RFQ05.step", None, internals["SPK_R_0712_SLIM_INTERIM"]),
        ("SA02", "BAT_R_BASE_LP400718_INTERIM", "U5-27", "LP400718", "INTERIM_ENVELOPE_MODEL", "LOW_INTERIM_CONSERVATIVE_ENVELOPE_RFQ_PENDING", "LOW_PUBLIC_CATALOG_UNWEIGHED_RFQ_PENDING", "step_library/BAT_LP400718_INTERIM_RFQ02.step", None, internals["BAT_R_BASE_LP400718_INTERIM"]),
        ("SA03", "A0_Temple_L_Outer_Body", "U5-32", "3201PA-F_SLS_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA03_Left_Temple_PCB2_LBase.step", 1.01, temple_l["A0_Temple_L_Outer_Body"]),
        ("SA03", "A0_Temple_L_Inner_Cover", "U5-32", "3201PA-F_SLS_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA03_Left_Temple_PCB2_LBase.step", 1.01, temple_l["A0_Temple_L_Inner_Cover"]),
        ("SA03", "Thermal_APG_Spreader_L", "U5-33", "APG_0p10mm_Insulated", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA03_Left_Temple_PCB2_LBase.step", 1.80, temple_l["Thermal_APG_Spreader_L"]),
        ("SA03", "Thermal_Skin_Liner_L", "U5-33", "Silicone_Foam_0p32mm", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA03_Left_Temple_PCB2_LBase.step", 0.45, temple_l["Thermal_Skin_Liner_L"]),
        ("SA03", "SPK_L_0712_SLIM_INTERIM", "U5-15", "CN-0712-OPEN-EAR-2MM", "INTERIM_ENVELOPE_MODEL", "LOW_INTERIM_CONSERVATIVE_ENVELOPE_RFQ_PENDING", "LOW_PUBLIC_CATALOG_UNWEIGHED_RFQ_PENDING", "step_library/SPK_0712_2MM_INTERIM_RFQ05.step", None, internals["SPK_L_0712_SLIM_INTERIM"]),
        ("SA03", "BAT_L_BASE_GRP220550_INTERIM", "U5-27_P149", "GRP220550", "INTERIM_ENVELOPE_MODEL", "LOW_INTERIM_CONSERVATIVE_ENVELOPE_RFQ_PENDING", "LOW_PUBLIC_CATALOG_UNWEIGHED_RFQ_PENDING", "step_library/BAT_GRP220550_INTERIM_RFQ01.step", None, internals["BAT_L_BASE_GRP220550_INTERIM"]),
        ("SA04", "A0_Hinge_Stator_Ti_R", "U5-33", "Ti-6Al-4V", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "step_library/TI_HIDDEN_HINGE_ME01.step", 4.43, hinge_r["A0_Hinge_Stator_Ti_R"]),
        ("SA04", "A0_Hinge_Rotor_Ti_R", "U5-33", "Ti-6Al-4V", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "step_library/TI_HIDDEN_HINGE_ME01.step", 4.43, hinge_r["A0_Hinge_Rotor_Ti_R"]),
        ("SA04", "HNG_Pin_SUS304_R", "U5-33", "SUS304", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "step_library/TI_HIDDEN_HINGE_ME01.step", 7.93, hinge_r["HNG_Pin_SUS304_R"]),
        ("SA04", "A0_Hinge_Stator_Ti_L", "U5-33", "Ti-6Al-4V", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "step_library/TI_HIDDEN_HINGE_ME01.step", 4.43, hinge_l["A0_Hinge_Stator_Ti_L"]),
        ("SA04", "A0_Hinge_Rotor_Ti_L", "U5-33", "Ti-6Al-4V", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "step_library/TI_HIDDEN_HINGE_ME01.step", 4.43, hinge_l["A0_Hinge_Rotor_Ti_L"]),
        ("SA04", "HNG_Pin_SUS304_L", "U5-33", "SUS304", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "step_library/TI_HIDDEN_HINGE_ME01.step", 7.93, hinge_l["HNG_Pin_SUS304_L"]),
        ("SA05", "A0_Mini_Temple_R_Body", "U5-32", "3201PA-F_SLS_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA05_Dual_QuickRelease_MiniTemples.step", 1.01, qr_r["A0_Mini_Temple_R_Body"]),
        ("SA05", "A0_Mini_Temple_R_Cover", "U5-32", "3201PA-F_SLS_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA05_Dual_QuickRelease_MiniTemples.step", 1.01, qr_r["A0_Mini_Temple_R_Cover"]),
        ("SA05", "A0_Mini_Temple_L_Body", "U5-32", "3201PA-F_SLS_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA05_Dual_QuickRelease_MiniTemples.step", 1.01, qr_l["A0_Mini_Temple_L_Body"]),
        ("SA05", "A0_Mini_Temple_L_Cover", "U5-32", "3201PA-F_SLS_MECH05", "REAL_COMPONENT_MODEL", "HIGH_VENDOR_OR_NATIVE_CAD", "HIGH_CAD_BREP_x_DENSITY", "subassemblies/SA05_Dual_QuickRelease_MiniTemples.step", 1.01, qr_l["A0_Mini_Temple_L_Cover"]),
        ("SA05", "QR_Socket_8Pin_Mag_R_INTERIM", "U5-18", "MECH11_8P_MAG_POGO", "INTERIM_ENVELOPE_MODEL", "LOW_INTERIM_CONSERVATIVE_ENVELOPE_RFQ_PENDING", "LOW_PUBLIC_CATALOG_UNWEIGHED_RFQ_PENDING", "step_library/QR_8PIN_MAG_POGO_INTERIM_RFQ03.step", None, qr_r["QR_Socket_8Pin_Mag_R_INTERIM"]),
        ("SA05", "QR_Socket_8Pin_Mag_L_INTERIM", "U5-18", "MECH11_8P_MAG_POGO", "INTERIM_ENVELOPE_MODEL", "LOW_INTERIM_CONSERVATIVE_ENVELOPE_RFQ_PENDING", "LOW_PUBLIC_CATALOG_UNWEIGHED_RFQ_PENDING", "step_library/QR_8PIN_MAG_POGO_INTERIM_RFQ03.step", None, qr_l["QR_Socket_8Pin_Mag_L_INTERIM"]),
        ("SA05", "BAT_R_REM_GRP220535_INTERIM", "U5-28", "GRP220535", "INTERIM_ENVELOPE_MODEL", "LOW_INTERIM_CONSERVATIVE_ENVELOPE_RFQ_PENDING", "LOW_PUBLIC_CATALOG_UNWEIGHED_RFQ_PENDING", "step_library/BAT_GRP220535_INTERIM_RFQ01.step", None, qr_r["BAT_R_REM_GRP220535_INTERIM"]),
        ("SA05", "BAT_L_REM_GRP220535_INTERIM", "U5-28", "GRP220535", "INTERIM_ENVELOPE_MODEL", "LOW_INTERIM_CONSERVATIVE_ENVELOPE_RFQ_PENDING", "LOW_PUBLIC_CATALOG_UNWEIGHED_RFQ_PENDING", "step_library/BAT_GRP220535_INTERIM_RFQ01.step", None, qr_l["BAT_L_REM_GRP220535_INTERIM"]),
        ("SA06", "REAR_HEADBAND_600MAH_RESV_TBD", "ACC_D03", "D03_NECKBAND_CONCEPT", "ACCESSORY_INTERFACE_RESERVATION", "TBD_ACCESSORY_CONCEPT_NOT_FROZEN", "EXCLUDED_SEPARATE_ACCESSORY_BUDGET", "step_library/REAR_HEADBAND_INTERFACE_RESERVATION.step", 0.0, sa06["REAR_HEADBAND_600MAH_RESV_TBD"]),
    ]

    bom_fixed_mass = {
        "CAM_OV5640_MOD_INTERIM": 0.85,
        "J_OPT_DF40C_20DP_R": 0.06,
        "J_OPT_DF40C_20DP_L": 0.06,
        "SPK_R_0712_SLIM_INTERIM": 1.00,
        "SPK_L_0712_SLIM_INTERIM": 1.00,
        "BAT_R_BASE_LP400718_INTERIM": 0.80,
        "BAT_L_BASE_GRP220550_INTERIM": 1.35,
        "QR_Socket_8Pin_Mag_R_INTERIM": 1.30,
        "QR_Socket_8Pin_Mag_L_INTERIM": 1.30,
        "BAT_R_REM_GRP220535_INTERIM": 0.95,
        "BAT_L_REM_GRP220535_INTERIM": 0.95,
    }

    vol_cache = []
    for sa, name, bom_id, mat, mcls, mconf, massconf, stp, rho, shp in structural_catalog:
        vol_mm3 = float(shp.Volume)
        com = shape_com(shp)
        bb = shp.BoundBox
        if rho is not None and rho > 0:
            mass_g = round((vol_mm3 / 1000.0) * rho, 4)
            mass_src = f"FREECAD_BREP_VOLUME_x_DENSITY({rho}g/cm3)"
        elif name in bom_fixed_mass:
            mass_g = bom_fixed_mass[name]
            mass_src = "BOM_DATASHEET_FIXED" if "DF40C" in name else "BOM_SPEC_OR_RFQ_EST"
        else:
            mass_g = 0.0
            mass_src = "EXCLUDED_RESERVATION"
        vol_cache.append(
            {
                "subassembly": sa,
                "name": name,
                "bom_id": bom_id,
                "material": mat,
                "model_class": mcls,
                "model_confidence": mconf,
                "mass_confidence": massconf,
                "volume_mm3": round(vol_mm3, 3),
                "bbox_mm": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
                "com_world_mm": [round(com.x, 2), round(com.y, 2), round(com.z, 2)],
                "mass_g": mass_g,
                "mass_source": mass_src,
            }
        )
        manifest_rows.append(
            {
                "subassembly": sa,
                "parent_board": "MECHANICAL",
                "refdes_or_id": name,
                "bom_id": bom_id,
                "mpn": mat,
                "model_class": mcls,
                "model_confidence": mconf,
                "mass_confidence": massconf,
                "step_file": stp,
                "dims_mm": f"{bb.XLength:.2f}x{bb.YLength:.2f}x{bb.ZLength:.2f}",
                "world_center_mm": f"({com.x:.2f}, {com.y:.2f}, {com.z:.2f})",
                "unit_mass_g": mass_g,
                "dimension_source": mass_src,
                "mapping_note": "ME02_FREECAD_NATIVE_BREP",
            }
        )

    # Also add bare PCB substrates + FPCs + magnets/latches/fasteners to vol_cache
    extra_parts = [
        ("SA02", "PCB1_Right_Main_6L_0p8mm", "U5-29", "FR4_6L_ENIG", "REAL_COMPONENT_MODEL", 2.05, pcbs["PCB1_Right_Main_6L_0p8mm"]),
        ("SA03", "PCB2_Left_Sub_6L_0p8mm", "U5-29", "FR4_6L_ENIG", "REAL_COMPONENT_MODEL", 2.05, pcbs["PCB2_Left_Sub_6L_0p8mm"]),
        ("SA02", "PCB3_Right_Tail_USBC_6L_0p8mm", "U5-29", "FR4_6L_ENIG", "REAL_COMPONENT_MODEL", 2.05, pcbs["PCB3_Right_Tail_USBC_6L_0p8mm"]),
        ("SA01", "BROW_FPC_2L", "U5-30", "PI_RA_Cu_2L", "REAL_COMPONENT_MODEL", 2.20, sa01["BROW_FPC_2L"]),
        ("SA04", "HINGE_FPC_DYN_R", "U5-30", "PI_RA_Cu_2L", "REAL_COMPONENT_MODEL", 2.20, hinge_r["HINGE_FPC_DYN_R"]),
        ("SA04", "HINGE_FPC_DYN_L", "U5-30", "PI_RA_Cu_2L", "REAL_COMPONENT_MODEL", 2.20, hinge_l["HINGE_FPC_DYN_L"]),
        ("SA02", "TAIL_FPC_10P_R", "U5-30", "PI_RA_Cu_2L", "REAL_COMPONENT_MODEL", 2.20, internals["TAIL_FPC_10P_R"]),
        ("SA03", "L_QR_FPC_8P_L", "U5-30", "PI_RA_Cu_2L", "REAL_COMPONENT_MODEL", 2.20, internals["L_QR_FPC_8P_L"]),
        ("SA02", "Fasteners_M1p2_Set_R", "U5-33", "Ti-6Al-4V" if lightweight else "SUS304", "REAL_COMPONENT_MODEL", 4.43 if lightweight else 7.93, temple_r["Fasteners_M1p2_Set_R"]),
        ("SA03", "Fasteners_M1p2_Set_L", "U5-33", "Ti-6Al-4V" if lightweight else "SUS304", "REAL_COMPONENT_MODEL", 4.43 if lightweight else 7.93, temple_l["Fasteners_M1p2_Set_L"]),
        ("SA05", "QR_Magnets_N52_R", "U5-18", "N52SH", "REAL_COMPONENT_MODEL", 7.50, qr_r["QR_Magnets_N52_R"]),
        ("SA05", "QR_Magnets_N52_L", "U5-18", "N52SH", "REAL_COMPONENT_MODEL", 7.50, qr_l["QR_Magnets_N52_L"]),
        ("SA05", "QR_Slide_Latch_R", "U5-33", "POM_C", "REAL_COMPONENT_MODEL", 1.41, qr_r["QR_Slide_Latch_R"]),
        ("SA05", "QR_Slide_Latch_L", "U5-33", "POM_C", "REAL_COMPONENT_MODEL", 1.41, qr_l["QR_Slide_Latch_L"]),
        ("SA05", "QR_IPX4_Seal_R", "U5-33", "Silicone_50A", "REAL_COMPONENT_MODEL", 1.12, qr_r["QR_IPX4_Seal_R"]),
        ("SA05", "QR_IPX4_Seal_L", "U5-33", "Silicone_50A", "REAL_COMPONENT_MODEL", 1.12, qr_l["QR_IPX4_Seal_L"]),
    ]
    for sa, name, bom_id, mat, mcls, rho, shp in extra_parts:
        vol_mm3 = float(shp.Volume)
        com = shape_com(shp)
        bb = shp.BoundBox
        vol_cache.append(
            {
                "subassembly": sa,
                "name": name,
                "bom_id": bom_id,
                "material": mat,
                "model_class": mcls,
                "model_confidence": "HIGH_VENDOR_OR_NATIVE_CAD",
                "mass_confidence": "HIGH_CAD_BREP_x_DENSITY",
                "volume_mm3": round(vol_mm3, 3),
                "bbox_mm": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
                "com_world_mm": [round(com.x, 2), round(com.y, 2), round(com.z, 2)],
                "mass_g": round((vol_mm3 / 1000.0) * rho, 4),
                "mass_source": f"FREECAD_BREP_VOLUME_x_DENSITY({rho}g/cm3)",
            }
        )

    # Write COMPONENT_STEP_MANIFEST.csv
    with open(LIB_DIR / "COMPONENT_STEP_MANIFEST.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest_rows[0].keys()))
        w.writeheader()
        w.writerows(manifest_rows)

    # Write volume cache for mass/CoG script
    (REP_DIR / "ME02_CAD_VOLUME_GEOMETRY_CACHE.json").write_text(
        json.dumps(
            {
                "schema_version": "ME02_CAD_VOLUME_GEOMETRY_CACHE_v2.5_IC01_R1D",
                "freecad_version": ".".join(FreeCAD.Version()[:3]),
                "d09_w01_lightweight_active": lightweight,
                "snapshot_file": str(snap_file.name),
                "snapshot_baseline_tag": snap_tag,
                "fcstd_size_bytes": fcstd_path.stat().st_size,
                "master_step_size_bytes": master_step_path.stat().st_size,
                "total_manifest_entries": len(manifest_rows),
                "step_library_files_count": len(list(LIB_DIR.glob("*.step"))),
                "stl_files_count": len(list(STL_DIR.glob("*.stl"))),
                "parts": vol_cache,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(
        f"ME02_BUILD_OK | FreeCAD={'.'.join(FreeCAD.Version()[:3])} | Snap={snap_tag} | "
        f"FCStd={fcstd_path.stat().st_size}B | STEP={master_step_path.stat().st_size}B | "
        f"Manifest={len(manifest_rows)} | StepLib={len(list(LIB_DIR.glob('*.step')))} | STLs={len(list(STL_DIR.glob('*.stl')))}"
    )


if __name__ == "__main__":
    main()
