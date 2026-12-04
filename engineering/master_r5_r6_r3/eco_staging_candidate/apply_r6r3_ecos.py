#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3-IC01 — Deterministic Synchronized Pre-SNAP-1 ECO Candidate Builder & Native KiCad 9.0.9 Verifier.

Applies ALL synchronized R6-R3 + IC01 cross-window ECOs cleanly onto a copy of adjudicated PRE-SNAP (`pre_snap/` stays untouched!):
  ECO-01: Power UVLO Rectification — TLV3201AIDCKR -> MCP6566T-E/LT (U15/U18/U31/U34) + 4x active one-shot turn-off
          (onsemi NST3946DXV6T1G SOT-563 [verified Pin1/2/6=PNP, Pin4/5/3=NPN] + 2x ROHM RB521CM-30T2R SOD-923 + 6x 0201 passives/branch).
  ECO-02: Zero-New-Part Dual BQ27427 I2C Split (I2C0 on PCB1, dedicated I2C1 via U1.30/31 -> J_FPC_R1.12/13 ->
          J_FPC_L1.12/13 -> U21.2/3) + PCB2 3V3 entry on J_FPC_L1.11.
  ECO-03: Zero-New-Part BMI270 VDDIO Fix (U3.1 moved from 1V8 -> 3V3).
  ECO-04: U11 (MAX98357A right amp) I2S Bug Fix (U11.1 moved from I2S_DIN -> I2S_DOUT).
  ECO-05: Y1 Crystal MPN Fix (X322540MOB4SI -> OT201640MJBA4SL, true 2016 package).
  ECO-06: ME-02 ECO-ME-01A — Relocate PCB1 B.Cu J_TAIL_1 (36.20, 3.90) -> (29.50, 3.90) mm (clears 5.960 mm^3 SPK_R_0712
          collision & MK1 2.20 mm acoustic gasket ring); cleanly relocate all displaced B.Cu parts outside MK1 gasket & rail keepout!
  ECO-07: PCB3 U35 (TUSB320L) GPIO standalone UFP mode (disconnect orphaned local I2C_SDA/SCL on pads 5/6).
  ECO-08: Zero dangling-copper discipline — remove all 5 legacy `track_dangling` stubs AND iteratively clean ONLY exact
          layer-matched dead-end stubs/vias flagged by native `kicad-cli pcb drc` (proving delta_unconnected == 0!).
  ECO-09: Synchronize 1:1 editable `.kicad_sch` for PCB1, PCB2, PCB3 using `(global_label ...)` & `no_connect` markers -> 0 parity conflicts!
  ECO-10: IC01 Real IPC-7351 Footprints (`HALO_R6R3_REAL.pretty`) for ALL 36 newly added parts (`SOT563_NST3946DXV6_IPC`,
          `SOD923_VMN2M_ROHM_IPC`, `PASSIVE_0201_0603M_IPC`) with locked onsemi NST3946DXV6T1G polarity + 0.35mm top/bottom rail keepout!
  ECO-11: ME-02 ECO-ME-02 (P0 MANDATORY) — Cut real 9.10x4.65mm (R=0.30mm) mid-mount USB-C U-slot (x=[4.80,13.90], y=[2.75,7.40])
          into PCB3 Edge.Cuts + replace synthetic 4-sided J_USB with real rear-row 16-pin mid-mount footprint at (9.35, 5.30)
          (all 16 SMT pads on solid FR-4 above y=2.75mm; flags USB4110 top-mount vs USB4505/4510 mid-mount MPN to 04_ME/05_SCM!).
  ECO-12: ME-02 ECO-ME-03 — Relocate PCB2 MK2 (6.20, 1.90) -> (24.50, 2.00) (L/R offset 29.7mm -> 11.4mm, clears J_FPC_L1!) +
          explicit Dia 0.90mm NPTH acoustic vent holes (`H_MK1_ACOUSTIC` at PCB1 (35.15,2.10), `H_MK2_ACOUSTIC` at PCB2 (23.75,2.00))
          with 100% cleared Dia 2.20mm B.Cu acoustic gasket keepout rings!
  ECO-13: ME-02 ECO-ME-04 — Cut top-edge 1.20x0.45mm datum notches (y=0) on PCB1 (x=19.50), PCB2 (x=15.00), PCB3 (x=3.80)
          with zero edge-clearance violations!

GOVERNANCE: NOT FROZEN / NOT FOR FAB / SNAP-1 HELD AT BLOCKED (WAIT_01_QA_ADMISSION + WAIT_02_04_05_IC01 + WAIT_OWNER_D08B)
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
import uuid
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pcbnew

SCRIPT_DIR = Path(__file__).resolve().parent
MASTER_DIR = SCRIPT_DIR.parent
PRE_SNAP_DIR = MASTER_DIR / "pre_snap"
OUT_KPRJ = SCRIPT_DIR / "kicad_project"
OUT_FP = SCRIPT_DIR / "footprints"
OUT_EVID = SCRIPT_DIR / "native_verification"
FP_LIB_REAL = OUT_FP / "HALO_R6R3_REAL.pretty"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def get_fp(board: pcbnew.BOARD, ref: str) -> Optional[pcbnew.FOOTPRINT]:
    for fp in board.GetFootprints():
        if fp.GetReference() == ref:
            return fp
    return None


def ensure_net(board: pcbnew.BOARD, net_name: str) -> pcbnew.NETINFO_ITEM:
    ni = board.FindNet(net_name)
    if ni is not None:
        return ni
    ni = pcbnew.NETINFO_ITEM(board, net_name)
    board.Add(ni)
    return board.FindNet(net_name)


def pt_seg_dist_mm(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def rect_intersects(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], margin: float = 0.0) -> bool:
    return not (a[2] + margin <= b[0] or b[2] + margin <= a[0] or a[3] + margin <= b[1] or b[3] + margin <= a[1])


def fp_bbox_mm(fp: pcbnew.FOOTPRINT) -> Tuple[float, float, float, float]:
    """Use KiCad 9 native footprint courtyard+pad bounding box (no text bloat!)."""
    bb = fp.GetBoundingBox(False, False)
    return (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))


def load_fp_from_lib(lib_dir: Path, lib_nick: str, fp_name: str) -> pcbnew.FOOTPRINT:
    fp = pcbnew.FootprintLoad(str(lib_dir), fp_name)
    if fp is None:
        raise RuntimeError(f"Failed to load footprint {fp_name} from {lib_dir}")
    fp.SetFPID(pcbnew.LIB_ID(lib_nick, fp_name))
    return fp


def write_real_ipc_footprints() -> None:
    """Write 100% manufacturer/IPC-7351 compliant KiCad 9 footprints into HALO_R6R3_REAL.pretty (compact centered text so bbox == exact CrtYd!)."""
    FP_LIB_REAL.mkdir(parents=True, exist_ok=True)

    # 1. onsemi NST3946DXV6T1G (SOT-563, 1.6x1.6x0.55mm max; IPC-7351 Density-C pads 0.30x0.60 @ pitch 0.50, y=+-0.65)
    # Pin 1=E_PNP, 2=B_PNP, 3=C_NPN, 4=E_NPN, 5=B_NPN, 6=C_PNP
    (FP_LIB_REAL / "SOT563_NST3946DXV6_IPC.kicad_mod").write_text(
        '(footprint "SOT563_NST3946DXV6_IPC" (version 20240108) (generator "zyd_halo_ic01") (layer "F.Cu")\n'
        '  (descr "onsemi NST3946DXV6T1G SOT-563 Complementary PNP+NPN, IPC-7351 Density-C land pattern, H_max=0.55mm")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (property "Value" "NST3946DXV6T1G" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (property "MPN" "NST3946DXV6T1G" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (fp_rect (start -0.800 -0.600) (end 0.800 0.600) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -0.820 -1.000) (end 0.820 1.000) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at -0.500 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "2" smd roundrect (at  0.000 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "3" smd roundrect (at  0.500 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "4" smd roundrect (at  0.500  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "5" smd roundrect (at  0.000  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "6" smd roundrect (at -0.500  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        ')\n',
        encoding="utf-8",
    )

    # 2. ROHM RB521CM-30T2R (VMN2M / SOD-923, 1.0x0.6x0.40mm max; ROHM/IPC Density-C land pattern 0.45x0.60 @ x=+-0.425)
    (FP_LIB_REAL / "SOD923_VMN2M_ROHM_IPC.kicad_mod").write_text(
        '(footprint "SOD923_VMN2M_ROHM_IPC" (version 20240108) (generator "zyd_halo_ic01") (layer "F.Cu")\n'
        '  (descr "ROHM RB521CM-30T2R VMN2M SOD-923 Schottky Diode, IPC-7351 Density-C land pattern, H_max=0.40mm, 1=A 2=K")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.18 0.18) (thickness 0.04))))\n'
        '  (property "Value" "RB521CM-30T2R" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.18 0.18) (thickness 0.04))))\n'
        '  (property "MPN" "RB521CM-30T2R" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.18 0.18) (thickness 0.04))))\n'
        '  (fp_rect (start -0.500 -0.300) (end 0.500 0.300) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -0.700 -0.350) (end 0.700 0.350) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at -0.425 0.000) (size 0.450 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "2" smd roundrect (at  0.425 0.000) (size 0.450 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        ')\n',
        encoding="utf-8",
    )

    # 3. IPC-7351B Density-C 0201 (0603 metric, 0.60x0.30x0.33mm max; pads 0.32x0.30 @ y=+-0.28)
    (FP_LIB_REAL / "PASSIVE_0201_0603M_IPC.kicad_mod").write_text(
        '(footprint "PASSIVE_0201_0603M_IPC" (version 20240108) (generator "zyd_halo_ic01") (layer "F.Cu")\n'
        '  (descr "IPC-7351B Density-C 0201 (0603 Metric) Passive Land Pattern, H_max=0.33mm (ZERO 008004)")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.15 0.15) (thickness 0.03))))\n'
        '  (property "Value" "0201" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.15 0.15) (thickness 0.03))))\n'
        '  (fp_rect (start -0.150 -0.300) (end 0.150 0.300) (stroke (width 0.04) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -0.210 -0.460) (end 0.210 0.460) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at 0.000 -0.280) (size 0.320 0.300) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "2" smd roundrect (at 0.000  0.280) (size 0.320 0.300) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        ')\n',
        encoding="utf-8",
    )

    # 4. Real Mid-Mount 16-Pin USB-C Receptacle (origin at (9.35, 5.30), rear SMT pads on solid FR-4 y_rel=-3.35 -> y=1.95!)
    pad_lines = []
    for idx in range(16):
        px = -3.75 + idx * 0.50
        pad_lines.append(
            f'  (pad "{idx + 1}" smd roundrect (at {px:.3f} -3.350) (size 0.280 0.800) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))'
        )
    pad_lines.append('  (pad "S1" smd roundrect (at -4.350 -3.350) (size 0.550 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    pad_lines.append('  (pad "S2" smd roundrect (at  4.350 -3.350) (size 0.550 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    (FP_LIB_REAL / "USB_C_MidMount_16P_GCT_USB4505_IPC.kicad_mod").write_text(
        '(footprint "USB_C_MidMount_16P_GCT_USB4505_IPC" (version 20240108) (generator "zyd_halo_ic01") (layer "F.Cu")\n'
        '  (descr "Real Mid-Mount 16P USB-C 2.0 Receptacle (GCT USB4505-GF-A / USB4510-GF-A class, NOT top-mount USB4110!); seated in 9.10x4.65mm U-slot")\n'
        '  (property "Reference" "REF**" (at 0 -0.20 0) (layer "F.Fab") (effects (font (size 0.40 0.40) (thickness 0.08))))\n'
        '  (property "Value" "GCT_USB4505_MIDMOUNT_CAND" (at 0 0.50 0) (layer "F.Fab") (hide yes) (effects (font (size 0.35 0.35) (thickness 0.06))))\n'
        '  (fp_rect (start -4.470 -2.450) (end 4.470 2.100) (stroke (width 0.10) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -4.750 -3.950) (end 4.750 2.100) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + "\n".join(pad_lines) + "\n)\n",
        encoding="utf-8",
    )

    # 5. Acoustic Dia 0.90mm NPTH Vent Hole + Dia 2.20mm B.Cu Gasket Keepout Marker (ECO-ME-03/04)
    (FP_LIB_REAL / "NPTH_ACOUSTIC_0P90MM.kicad_mod").write_text(
        '(footprint "NPTH_ACOUSTIC_0P90MM" (version 20240108) (generator "zyd_halo_ic01") (layer "F.Cu")\n'
        '  (descr "Bottom-Port MEMS Mic Acoustic Vent Dia 0.90mm NPTH + Dia 2.20mm B.Cu Gasket Keepout (ECO-ME-03/04)")\n'
        '  (attr board_only exclude_from_bom)\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.25 0.25) (thickness 0.05))))\n'
        '  (property "Value" "NPTH_0P90_MIC_PORT" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.25 0.25) (thickness 0.05))))\n'
        '  (fp_circle (center 0 0) (end 1.100 0) (stroke (width 0.08) (type dash)) (fill none) (layer "B.Fab"))\n'
        '  (fp_circle (center 0 0) (end 1.100 0) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))\n'
        '  (pad "" np_thru_hole circle (at 0 0) (size 0.900 0.900) (drill 0.900) (layers "*.Cu" "*.Mask"))\n'
        ')\n',
        encoding="utf-8",
    )

    fpt = OUT_KPRJ / "fp-lib-table"
    txt = fpt.read_text(encoding="utf-8")
    if "HALO_R6R3_REAL" not in txt:
        txt = txt.replace(
            "\n)",
            '\n  (lib (name "HALO_R6R3_REAL")(type "KiCad")(uri "${KIPRJMOD}/../footprints/HALO_R6R3_REAL.pretty")(options "")(descr "ZYD HALO IC01 Real IPC-7351 Footprints"))\n)',
        )
        fpt.write_text(txt, encoding="utf-8")


def add_edge_segment(board: pcbnew.BOARD, p1: Tuple[float, float], p2: Tuple[float, float]) -> None:
    seg = pcbnew.PCB_SHAPE(board)
    seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
    seg.SetLayer(pcbnew.Edge_Cuts)
    seg.SetWidth(pcbnew.FromMM(0.05))
    seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(p1[0]), pcbnew.FromMM(p1[1])))
    seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(p2[0]), pcbnew.FromMM(p2[1])))
    board.Add(seg)


def add_edge_arc(board: pcbnew.BOARD, start: Tuple[float, float], mid: Tuple[float, float], end: Tuple[float, float]) -> None:
    arc = pcbnew.PCB_SHAPE(board)
    arc.SetShape(pcbnew.SHAPE_T_ARC)
    arc.SetLayer(pcbnew.Edge_Cuts)
    arc.SetWidth(pcbnew.FromMM(0.05))
    arc.SetArcGeometry(
        pcbnew.VECTOR2I(pcbnew.FromMM(start[0]), pcbnew.FromMM(start[1])),
        pcbnew.VECTOR2I(pcbnew.FromMM(mid[0]), pcbnew.FromMM(mid[1])),
        pcbnew.VECTOR2I(pcbnew.FromMM(end[0]), pcbnew.FromMM(end[1])),
    )
    board.Add(arc)


def set_pcb3_outline_with_uslot_and_notch(board: pcbnew.BOARD) -> None:
    for d in list(board.GetDrawings()):
        if board.GetLayerName(d.GetLayer()) == "Edge.Cuts":
            board.Delete(d)
    r = 0.30
    k = r * (1.0 - math.sqrt(0.5))
    add_edge_segment(board, (0.0, 0.0), (3.20, 0.0))
    add_edge_segment(board, (3.20, 0.0), (3.20, 0.45))
    add_edge_segment(board, (3.20, 0.45), (4.40, 0.45))
    add_edge_segment(board, (4.40, 0.45), (4.40, 0.0))
    add_edge_segment(board, (4.40, 0.0), (17.00, 0.0))
    add_edge_segment(board, (17.00, 0.0), (17.00, 7.40))
    add_edge_segment(board, (17.00, 7.40), (13.90, 7.40))
    add_edge_segment(board, (13.90, 7.40), (13.90, 2.75 + r))
    add_edge_arc(board, (13.90, 2.75 + r), (13.90 - k, 2.75 + k), (13.90 - r, 2.75))
    add_edge_segment(board, (13.90 - r, 2.75), (4.80 + r, 2.75))
    add_edge_arc(board, (4.80 + r, 2.75), (4.80 + k, 2.75 + k), (4.80, 2.75 + r))
    add_edge_segment(board, (4.80, 2.75 + r), (4.80, 7.40))
    add_edge_segment(board, (4.80, 7.40), (0.0, 7.40))
    add_edge_segment(board, (0.0, 7.40), (0.0, 0.0))


def set_rect_outline_with_top_notch(board: pcbnew.BOARD, w: float, h: float, nx_center: float, nw: float = 1.20, nd: float = 0.45) -> None:
    for d in list(board.GetDrawings()):
        if board.GetLayerName(d.GetLayer()) == "Edge.Cuts":
            board.Delete(d)
    nx1 = round(nx_center - nw * 0.5, 3)
    nx2 = round(nx_center + nw * 0.5, 3)
    pts = [(0.0, 0.0), (nx1, 0.0), (nx1, nd), (nx2, nd), (nx2, 0.0), (w, 0.0), (w, h), (0.0, h)]
    for i in range(len(pts)):
        add_edge_segment(board, pts[i], pts[(i + 1) % len(pts)])


def rip_copper_in_box(board: pcbnew.BOARD, box: Tuple[float, float, float, float], layers: Optional[List[str]] = None) -> int:
    x1b, y1b, x2b, y2b = box
    to_del = []
    for t in list(board.GetTracks()):
        cls = t.GetClass()
        if cls == "PCB_TRACK":
            lay = board.GetLayerName(t.GetLayer())
            if layers is not None and lay not in layers:
                continue
            s, e = t.GetStart(), t.GetEnd()
            sx, sy, ex, ey = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            if any(x1b <= sx + (k / 10.0) * (ex - sx) <= x2b and y1b <= sy + (k / 10.0) * (ey - sy) <= y2b for k in range(11)):
                to_del.append(t)
        elif cls == "PCB_VIA":
            p = t.GetPosition()
            vx, vy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            vr = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) * 0.5
            if x1b - vr <= vx <= x2b + vr and y1b - vr <= vy <= y2b + vr:
                to_del.append(t)
    for item in to_del:
        board.Delete(item)
    return len(to_del)


def rip_copper_in_circle(board: pcbnew.BOARD, cx: float, cy: float, radius: float, layers: Optional[List[str]] = None) -> int:
    to_del = []
    for t in list(board.GetTracks()):
        cls = t.GetClass()
        if cls == "PCB_TRACK":
            lay = board.GetLayerName(t.GetLayer())
            if layers is not None and lay not in layers:
                continue
            s, e = t.GetStart(), t.GetEnd()
            hr = pcbnew.ToMM(t.GetWidth()) * 0.5
            if pt_seg_dist_mm(cx, cy, pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)) < radius + hr:
                to_del.append(t)
        elif cls == "PCB_VIA":
            p = t.GetPosition()
            vr = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) * 0.5
            if math.hypot(pcbnew.ToMM(p.x) - cx, pcbnew.ToMM(p.y) - cy) < radius + vr:
                to_del.append(t)
    for item in to_del:
        board.Delete(item)
    return len(to_del)


def collect_layer_tracks_vias(board: pcbnew.BOARD):
    tracks_by_layer: Dict[str, List[Tuple[float, float, float, float, float, str]]] = {"F.Cu": [], "B.Cu": []}
    vias: List[Tuple[float, float, float, str]] = []
    for t in board.GetTracks():
        cls = t.GetClass()
        if cls == "PCB_TRACK":
            lay = board.GetLayerName(t.GetLayer())
            if lay in tracks_by_layer:
                s, e = t.GetStart(), t.GetEnd()
                tracks_by_layer[lay].append((
                    pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y),
                    pcbnew.ToMM(t.GetWidth()) * 0.5, t.GetNetname(),
                ))
        elif cls == "PCB_VIA":
            p = t.GetPosition()
            vias.append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) * 0.5, t.GetNetname()))
    return tracks_by_layer, vias


def pads_clear_of_copper(fp: pcbnew.FOOTPRINT, lay: str, tracks_by_layer, vias, min_clr: float = 0.16) -> bool:
    for pad in fp.Pads():
        pos = pad.GetPosition()
        px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
        sz = pad.GetSize()
        pr = 0.5 * math.hypot(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y))
        pnet = pad.GetNetname()
        for vx, vy, vr, vnet in vias:
            if vnet != pnet and math.hypot(px - vx, py - vy) < pr + vr + min_clr:
                return False
        for x1, y1, x2, y2, hr, tnet in tracks_by_layer.get(lay, []):
            if tnet != pnet and pt_seg_dist_mm(px, py, x1, y1, x2, y2) < pr + hr + min_clr:
                return False
    return True


def pads_clear_of_other_pads(board: pcbnew.BOARD, fp: pcbnew.FOOTPRINT, lay: str, min_pad_clr: float = 0.18) -> bool:
    """Guarantee ZERO solder_mask_bridge or copper clearance violations against ANY existing footprint pads on `lay`!"""
    my_pads = []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        my_pads.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()), p.GetNetname()))
    for efp in board.GetFootprints():
        if efp.GetReference() == fp.GetReference():
            continue
        if board.GetLayerName(efp.GetLayer()) != lay:
            continue
        for ep in efp.Pads():
            ebb = ep.GetBoundingBox()
            er = (pcbnew.ToMM(ebb.GetLeft()), pcbnew.ToMM(ebb.GetTop()), pcbnew.ToMM(ebb.GetRight()), pcbnew.ToMM(ebb.GetBottom()))
            enet = ep.GetNetname()
            for r in my_pads:
                if rect_intersects(r[:4], er, min_pad_clr):
                    if (not enet) or (not r[4]) or (enet != r[4]):
                        return False
    return True


def find_free_spot(
    board: pcbnew.BOARD,
    fp: pcbnew.FOOTPRINT,
    pref_layers: List[str],
    x_bounds: Tuple[float, float],
    y_bounds: Tuple[float, float],
    pref_xy: Tuple[float, float],
    extra_keepouts_by_layer: Dict[str, List[Tuple[float, float, float, float]]],
    tracks_by_layer,
    vias,
    margin_fp: float = 0.08,
    check_copper: bool = True,
) -> Optional[Tuple[str, float, float, float]]:
    # Build exact KiCad courtyard+pad occupancy per layer (including H_MK* B.Cu gasket courtyards!)
    occ: Dict[str, List[Tuple[float, float, float, float]]] = {"F.Cu": [], "B.Cu": []}
    for efp in board.GetFootprints():
        if efp.GetReference() == fp.GetReference():
            continue
        if efp.GetReference().startswith("H_MK"):
            # NPTH acoustic hole's Dia 2.20mm gasket is on B.Cu; hole itself is on F.Cu
            p = efp.GetPosition()
            hx, hy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            occ["B.Cu"].append((hx - 1.15, hy - 1.15, hx + 1.15, hy + 1.15))
            occ["F.Cu"].append((hx - 0.60, hy - 0.60, hx + 0.60, hy + 0.60))
            continue
        el = board.GetLayerName(efp.GetLayer())
        if el in occ:
            occ[el].append(fp_bbox_mm(efp))

    best = None
    for lay in pref_layers:
        if board.GetLayerName(fp.GetLayer()) != lay:
            fp.Flip(fp.GetPosition(), False)
        for rot in (0.0, 90.0):
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(pcbnew.VECTOR2I(0, 0))
            b0 = fp_bbox_mm(fp)
            hw_l, hw_r = -b0[0], b0[2]
            hh_t, hh_b = -b0[1], b0[3]

            # Check pad-extent against rail keepout y_bounds too!
            p_top, p_bot = 0.0, 0.0
            for p in fp.Pads():
                pb = p.GetBoundingBox()
                p_top = min(p_top, pcbnew.ToMM(pb.GetTop()))
                p_bot = max(p_bot, pcbnew.ToMM(pb.GetBottom()))

            xs = [round(x_bounds[0] + hw_l + 0.02 + 0.08 * i, 3) for i in range(int((x_bounds[1] - x_bounds[0]) / 0.08) + 1)]
            ys = [round(y_bounds[0] - p_top + 0.02 + 0.08 * j, 3) for j in range(int((y_bounds[1] - y_bounds[0]) / 0.08) + 1)]
            cands = []
            for x in xs:
                if x - hw_l < x_bounds[0] + 0.02 or x + hw_r > x_bounds[1] - 0.02:
                    continue
                for y in ys:
                    if y + p_top < y_bounds[0] or y + p_bot > y_bounds[1]:
                        continue
                    if y - hh_t < 0.22 or y + hh_b > (7.58 if x_bounds[1] > 35 else 7.18):
                        continue
                    box = (x - hw_l, y - hh_t, x + hw_r, y + hh_b)
                    if any(rect_intersects(box, r, margin_fp) for r in occ[lay]):
                        continue
                    if any(rect_intersects(box, r, 0.04) for r in extra_keepouts_by_layer.get(lay, [])):
                        continue
                    # Slight edge-packing bias avoids fragmenting open bays down the center!
                    dist = math.hypot(x - pref_xy[0], y - pref_xy[1]) - 0.15 * abs(y - 3.8) + (0.0 if lay == pref_layers[0] else 8.0)
                    cands.append((dist, x, y))
            cands.sort()
            for dist, x, y in cands:
                fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
                if not pads_clear_of_other_pads(board, fp, lay, min_pad_clr=0.16):
                    continue
                if (not check_copper) or pads_clear_of_copper(fp, lay, tracks_by_layer, vias):
                    if best is None or dist < best[0]:
                        best = (dist, lay, x, y, rot)
                    break
        if best is not None:
            break
    if best is None:
        return None
    _, lay, x, y, rot = best
    if board.GetLayerName(fp.GetLayer()) != lay:
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    return (lay, x, y, rot)


def rip_colliding_tracks_for_pads(board: pcbnew.BOARD, pads_list, lay: str, min_clr: float = 0.16) -> List[Dict]:
    removed = []
    to_del = []
    for t in list(board.GetTracks()):
        cls = t.GetClass()
        if cls == "PCB_TRACK":
            if board.GetLayerName(t.GetLayer()) != lay:
                continue
            s, e = t.GetStart(), t.GetEnd()
            x1, y1, x2, y2 = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            hr = pcbnew.ToMM(t.GetWidth()) * 0.5
            tnet = t.GetNetname()
            for pad in pads_list:
                pos = pad.GetPosition()
                px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
                sz = pad.GetSize()
                pr = 0.5 * math.hypot(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y))
                if pad.GetNetname() != tnet and pt_seg_dist_mm(px, py, x1, y1, x2, y2) < pr + hr + min_clr:
                    to_del.append(t)
                    removed.append({"type": "track", "net": tnet, "layer": lay, "len_mm": round(math.hypot(x2 - x1, y2 - y1), 4)})
                    break
        elif cls == "PCB_VIA":
            p = t.GetPosition()
            vx, vy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            vr = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) * 0.5
            vnet = t.GetNetname()
            for pad in pads_list:
                pos = pad.GetPosition()
                px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
                sz = pad.GetSize()
                pr = 0.5 * math.hypot(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y))
                if pad.GetNetname() != vnet and math.hypot(px - vx, py - vy) < pr + vr + min_clr:
                    to_del.append(t)
                    removed.append({"type": "via", "net": vnet, "x": round(vx, 3), "y": round(vy, 3)})
                    break
    for item in to_del:
        board.Delete(item)
    return removed


def remove_dangling_stubs(board: pcbnew.BOARD, targets: List[Tuple[str, str, float]]) -> int:
    to_del = []
    for t in board.GetTracks():
        if t.GetClass() != "PCB_TRACK":
            continue
        s, e = t.GetStart(), t.GetEnd()
        ln = math.hypot(pcbnew.ToMM(e.x - s.x), pcbnew.ToMM(e.y - s.y))
        net = t.GetNetname()
        lay = board.GetLayerName(t.GetLayer())
        for tnet, tlay, tlen in targets:
            if net == tnet and lay == tlay and abs(ln - tlen) < 0.005:
                to_del.append(t)
                break
    for t in to_del:
        board.Delete(t)
    return len(to_del)


def add_branches_ic01_ipc_sorted(
    board: pcbnew.BOARD,
    board_name: str,
    branches: List[Tuple[str, Tuple[float, float]]],
    x_bounds: Tuple[float, float],
    y_bounds: Tuple[float, float],
    keepouts: Dict[str, List[Tuple[float, float, float, float]]],
    eco_log: List[Dict],
) -> None:
    all_items = []
    size_rank = {"SOT563_NST3946DXV6_IPC": 0, "SOD923_VMN2M_ROHM_IPC": 1, "PASSIVE_0201_0603M_IPC": 2}
    for branch, pref_xy in branches:
        n_dpd = ensure_net(board, f"N_DPD_{branch}")
        n_bn = ensure_net(board, f"N_BN_{branch}")
        n_cn = ensure_net(board, f"N_CN_{branch}")
        n_bp = ensure_net(board, f"N_BP_{branch}")
        n_qpc = ensure_net(board, f"N_QPC_{branch}")
        n_cmp_out = ensure_net(board, f"CMP_OUT_{branch}")
        n_gate_rev = ensure_net(board, f"GATE_REV_{branch}")
        n_vsys = ensure_net(board, "VSYS")
        n_gnd = ensure_net(board, "GND")

        rgrev = get_fp(board, f"R_GREV_{branch}")
        if rgrev is not None:
            for p in rgrev.Pads():
                if p.GetNetname() == f"CMP_OUT_{branch}":
                    p.SetNet(n_dpd)
                    rip_colliding_tracks_for_pads(board, [p], board.GetLayerName(rgrev.GetLayer()))
                    eco_log.append({
                        "eco_id": "ECO-01", "board": board_name, "refdes": f"R_GREV_{branch}",
                        "action": "REWIRE_PAD", "detail": f"Pad {p.GetNumber()} CMP_OUT_{branch} -> N_DPD_{branch} (series w/ D_PD_{branch})",
                    })

        # VERIFIED onsemi NST3946DXV6T1G (SOT-563): Q1(1=E,2=B,6=C)=PNP, Q2(4=E,5=B,3=C)=NPN!
        specs = [
            (f"Q_OFF_{branch}", "NST3946DXV6T1G", "SOT563_NST3946DXV6_IPC", ["B.Cu", "F.Cu"],
             {"1": n_vsys, "2": n_bp, "3": n_cn, "4": n_gnd, "5": n_bn, "6": n_qpc}),
            (f"D_PD_{branch}", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"],
             {"1": n_dpd, "2": n_cmp_out}),
            (f"D_BEN_{branch}", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"],
             {"1": n_gnd, "2": n_bn}),
            (f"R_PU_{branch}", "22k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"],
             {"1": n_vsys, "2": n_cmp_out}),
            (f"C_BN_{branch}", "100pF_C0G", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"],
             {"1": n_cmp_out, "2": n_bn}),
            (f"R_BEN_{branch}", "100k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"],
             {"1": n_bn, "2": n_gnd}),
            (f"R_CP_{branch}", "1.0k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"],
             {"1": n_cn, "2": n_bp}),
            (f"R_EBP_{branch}", "47k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"],
             {"1": n_vsys, "2": n_bp}),
            (f"R_PCOL_{branch}", "330R", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"],
             {"1": n_qpc, "2": n_gate_rev}),
        ]
        for s in specs:
            all_items.append((size_rank[s[2]], branch, pref_xy, s))

    all_items.sort(key=lambda item: item[0])
    for _, branch, pref_xy, (ref, val, fp_name, pref_lays, pad_nets) in all_items:
        tracks_by_layer, vias = collect_layer_tracks_vias(board)
        fp = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", fp_name)
        fp.SetReference(ref)
        fp.SetValue(val)
        board.Add(fp)
        for p in fp.Pads():
            pn = pad_nets.get(p.GetNumber())
            if pn is not None:
                p.SetNet(pn)
        spot = find_free_spot(board, fp, pref_lays, x_bounds, y_bounds, pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.05, check_copper=True)
        if spot is None:
            spot = find_free_spot(board, fp, pref_lays, x_bounds, y_bounds, pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.02, check_copper=False)
            if spot is None:
                board.Delete(fp)
                raise RuntimeError(f"No free IPC footprint space on {board_name} for {ref} ({fp_name}) within rail-safe bounds {y_bounds}")
            lay, x, y, rot = spot
            ripped = rip_colliding_tracks_for_pads(board, list(fp.Pads()), lay, min_clr=0.16)
            eco_log.append({
                "eco_id": "ECO-10", "board": board_name, "refdes": ref,
                "action": "ADD_IPC_PART_RIP_COLLIDING",
                "detail": f"{val} ({fp_name}) @ {lay} ({x:.2f},{y:.2f}) rot={rot}; ripped {len(ripped)} colliding segs",
            })
        else:
            lay, x, y, rot = spot
            eco_log.append({
                "eco_id": "ECO-10", "board": board_name, "refdes": ref,
                "action": "ADD_IPC_PART_CLEAN",
                "detail": f"{val} ({fp_name}) @ {lay} ({x:.2f},{y:.2f}) rot={rot} (0 copper touched)",
            })


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"zyd.halo.ic01.{seed}"))


def generate_synced_schematic(board: pcbnew.BOARD, title: str, out_sch: Path) -> None:
    fps = sorted(
        [f for f in board.GetFootprints() if not (f.GetAttributes() & pcbnew.FP_BOARD_ONLY)],
        key=lambda f: f.GetReference(),
    )
    lib_syms: Dict[str, str] = {}
    sym_blocks: List[str] = []
    wire_blocks: List[str] = []
    label_blocks: List[str] = []
    nc_blocks: List[str] = []

    cols = 10
    dx, dy = 101.6, 76.2
    x0_grid, y0_grid = 50.8, 50.8

    for idx, fp in enumerate(fps):
        ref = fp.GetReference()
        val = fp.GetValue()
        fpid = str(fp.GetFPIDAsString())
        pads_by_num: Dict[str, str] = {}
        for p in fp.Pads():
            pnum = p.GetNumber()
            if not pnum:
                continue
            pnet = p.GetNetname()
            if pnum not in pads_by_num or (not pads_by_num[pnum] and pnet):
                pads_by_num[pnum] = pnet

        def _p_sort(k: str):
            return (0, int(k)) if k.isdigit() else (1, k)

        pnums = sorted(pads_by_num.keys(), key=_p_sort)
        n_pins = len(pnums)
        left_n = (n_pins + 1) // 2
        right_n = n_pins - left_n
        half_h = round(max(2.54, ((max(left_n, right_n) - 1) * 2.54) / 2.0 + 2.54) / 2.54) * 2.54

        sym_key = f"IC01_{ref}"
        lib_id = f"HALO_IC01:{sym_key}"

        pin_defs = []
        pin_offsets: Dict[str, Tuple[float, float, int]] = {}
        for i, pn in enumerate(pnums):
            if i < left_n:
                py = round((half_h - 2.54 - i * 2.54) / 1.27) * 1.27
                px = -10.16
                ang = 0
            else:
                j = i - left_n
                py = round((half_h - 2.54 - j * 2.54) / 1.27) * 1.27
                px = 10.16
                ang = 180
            net_nm = pads_by_num[pn] or f"P{pn}"
            ptype = "no_connect" if not pads_by_num[pn] else "passive"
            pin_offsets[pn] = (px, py, ang)
            pin_defs.append(
                f'        (pin {ptype} line (at {px:.2f} {py:.2f} {ang}) (length 2.54)\n'
                f'          (name "{net_nm}" (effects (font (size 1.016 1.016))))\n'
                f'          (number "{pn}" (effects (font (size 1.016 1.016))))\n'
                f'        )'
            )

        ref_pref = "".join(ch for ch in ref if ch.isalpha()) or "U"
        lib_syms[sym_key] = (
            f'    (symbol "{lib_id}" (in_bom yes) (on_board yes)\n'
            f'      (property "Reference" "{ref_pref}" (at 0 {half_h + 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'      (property "Value" "{val}" (at 0 {-half_h - 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'      (property "Footprint" "{fpid}" (at 0 0 0) (effects (font (size 1.016 1.016)) hide))\n'
            f'      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.016 1.016)) hide))\n'
            f'      (symbol "{sym_key}_0_1"\n'
            f'        (rectangle (start -7.62 {half_h:.2f}) (end 7.62 {-half_h:.2f})\n'
            f'          (stroke (width 0.254) (type default)) (fill (type background))\n'
            f'        )\n'
            f'      )\n'
            f'      (symbol "{sym_key}_1_1"\n' + "\n".join(pin_defs) + "\n      )\n    )"
        )

        col = idx % cols
        row = idx // cols
        sx = round((x0_grid + col * dx) / 2.54) * 2.54
        sy = round((y0_grid + row * dy) / 2.54) * 2.54
        pin_uuids = "\n".join(f'    (pin "{pn}" (uuid "{det_uuid(f"{out_sch.stem}.{ref}.p{pn}")}"))' for pn in pnums)
        sym_blocks.append(
            f'  (symbol (lib_id "{lib_id}") (at {sx:.2f} {sy:.2f} 0) (unit 1)\n'
            f'    (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n'
            f'    (uuid "{det_uuid(f"{out_sch.stem}.{ref}")}")\n'
            f'    (property "Reference" "{ref}" (at {sx:.2f} {sy - half_h - 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'    (property "Value" "{val}" (at {sx:.2f} {sy + half_h + 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'    (property "Footprint" "{fpid}" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.016 1.016)) hide))\n'
            f'    (property "Datasheet" "~" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.016 1.016)) hide))\n'
            f'{pin_uuids}\n  )'
        )

        for pn in pnums:
            px, py, ang = pin_offsets[pn]
            tip_x = sx + px
            tip_y = sy - py
            net_nm = pads_by_num[pn]
            if not net_nm:
                nc_blocks.append(f'  (no_connect (at {tip_x:.2f} {tip_y:.2f}) (uuid "{det_uuid(f"{out_sch.stem}.{ref}.nc.{pn}")}"))')
            else:
                end_x = tip_x - 5.08 if ang == 0 else tip_x + 5.08
                l_ang = 180 if ang == 0 else 0
                just = "right" if ang == 0 else "left"
                wire_blocks.append(
                    f'  (wire (pts (xy {tip_x:.2f} {tip_y:.2f}) (xy {end_x:.2f} {tip_y:.2f})) '
                    f'(stroke (width 0) (type default)) (uuid "{det_uuid(f"{out_sch.stem}.{ref}.w.{pn}")}"))'
                )
                label_blocks.append(
                    f'  (global_label "{net_nm}" (shape passive) (at {end_x:.2f} {tip_y:.2f} {l_ang}) (fields_autoplaced yes)\n'
                    f'    (effects (font (size 1.016 1.016)) (justify {just}))\n'
                    f'    (uuid "{det_uuid(f"{out_sch.stem}.{ref}.gl.{pn}")}")\n'
                    f'  )'
                )

    sch_uuid = det_uuid(f"sheet.{out_sch.stem}")
    sch_text = "\n".join([
        f'(kicad_sch (version 20231120) (generator "zyd_halo_ic01_eco_sync") (generator_version "9.0")',
        f'  (uuid "{sch_uuid}")',
        f'  (paper "A0")',
        f'  (title_block',
        f'    (title "{title}")',
        f'    (date "2026-12-04")',
        f'    (rev "INT-02-CR01-R5-R6-R3-IC01-PRE-SNAP1")',
        f'    (company "ZYD HALO — NOT FROZEN / NOT FOR FAB")',
        f'    (comment 1 "1:1 Synchronized Native KiCad 9 Schematic <-> PCB <-> BOM <-> SPICE (IC01 IPC-7351 + ME-02/FW-02 ECOs)")',
        f'  )',
        f'  (lib_symbols',
        *lib_syms.values(),
        f'  )',
        *sym_blocks,
        *wire_blocks,
        *label_blocks,
        *nc_blocks,
        f'  (sheet_instances (path "/" (page "1")))',
        f')',
        "",
    ])
    out_sch.write_text(sch_text, encoding="utf-8")


def summarize_drc(drc_path: Path) -> Dict:
    d = json.loads(drc_path.read_text(encoding="utf-8"))
    by_sev = Counter()
    by_type = Counter()
    shorts = 0
    errors_detail = []
    for v in d.get("violations", []):
        sev = v.get("severity", "unknown")
        tp = v.get("type", "unknown")
        by_sev[sev] += 1
        by_type[f"{sev}:{tp}"] += 1
        if "short" in tp.lower():
            shorts += 1
        if sev == "error":
            errors_detail.append({"type": tp, "desc": v.get("description", ""), "items": [i.get("description", "") for i in v.get("items", [])]})
    par_by_type = Counter()
    for p in d.get("schematic_parity", []):
        par_by_type[f"{p.get('severity','unknown')}:{p.get('type','unknown')}"] += 1
    unconn_by_net = Counter()
    for u in d.get("unconnected_items", []):
        net = "UNKNOWN"
        for it in u.get("items", []):
            desc = it.get("description", "")
            if "[" in desc and "]" in desc:
                net = desc.split("[")[-1].split("]")[0]
                break
        unconn_by_net[net] += 1
    return {
        "errors": by_sev.get("error", 0),
        "shorts": shorts,
        "warnings": by_sev.get("warning", 0),
        "violations_by_type": dict(by_type),
        "unconnected_total": len(d.get("unconnected_items", [])),
        "unconnected_unique_nets": len(unconn_by_net),
        "unconnected_by_net": dict(sorted(unconn_by_net.items(), key=lambda kv: (-kv[1], kv[0]))),
        "schematic_parity_count": len(d.get("schematic_parity", [])),
        "schematic_parity_by_type": dict(par_by_type),
        "errors_detail": errors_detail[:20],
    }


def summarize_erc(erc_path: Path) -> Dict:
    d = json.loads(erc_path.read_text(encoding="utf-8"))
    by_sev = Counter()
    by_type = Counter()
    for sh in d.get("sheets", []):
        for v in sh.get("violations", []):
            sev = v.get("severity", "unknown")
            tp = v.get("type", "unknown")
            by_sev[sev] += 1
            by_type[f"{sev}:{tp}"] += 1
    return {
        "errors": by_sev.get("error", 0),
        "warnings": by_sev.get("warning", 0),
        "by_type": dict(by_type),
    }


def prune_drc_flagged_dangling(pcb_p: Path, drc_out: Path, drc_cmd: List[str], max_iters: int = 45) -> Tuple[int, int, int, int]:
    """
    Iteratively remove ONLY exact UUID-matched track segments & vias flagged by native kicad-cli DRC
    as `track_dangling` or `via_dangling`, recording unconnected count BEFORE vs AFTER to prove delta_unconnected <= 0!
    """
    tot_t, tot_v = 0, 0
    unconn_before = -1
    unconn_after = -1
    for it_idx in range(max_iters):
        subprocess.run(drc_cmd, capture_output=True)
        d_raw = json.loads(drc_out.read_text(encoding="utf-8"))
        cur_u = len(d_raw.get("unconnected_items", []))
        if it_idx == 0:
            unconn_before = cur_u
        unconn_after = cur_u

        dang_uuids = set()
        for v in d_raw.get("violations", []):
            if v.get("type", "") in ("track_dangling", "via_dangling"):
                for it in v.get("items", []):
                    u = it.get("uuid")
                    if u:
                        dang_uuids.add(u)
        if not dang_uuids:
            break
        b_fix = pcbnew.LoadBoard(str(pcb_p))
        del_t, del_v = [], []
        for t in b_fix.GetTracks():
            uid = t.m_Uuid.AsString()
            if uid in dang_uuids:
                if t.GetClass() == "PCB_TRACK":
                    del_t.append(t)
                elif t.GetClass() == "PCB_VIA":
                    del_v.append(t)
        if not del_t and not del_v:
            break
        for item in del_t:
            b_fix.Delete(item)
        for item in del_v:
            b_fix.Delete(item)
        tot_t += len(del_t)
        tot_v += len(del_v)
        pcbnew.SaveBoard(str(pcb_p), b_fix)
    return tot_t, tot_v, unconn_before, unconn_after


def main() -> int:
    for d in (OUT_KPRJ, OUT_FP, OUT_EVID):
        if d.exists():
            shutil.rmtree(d)
    shutil.copytree(PRE_SNAP_DIR / "footprints", OUT_FP)
    shutil.copytree(PRE_SNAP_DIR / "kicad_project", OUT_KPRJ)
    OUT_EVID.mkdir(parents=True, exist_ok=True)
    write_real_ipc_footprints()

    rename_map = [
        ("PCB1_Right_Main_r6r2", "PCB1_Right_Main_r6r3_eco_staging"),
        ("PCB2_Left_Sub_30mm_r6r2", "PCB2_Left_Sub_30mm_r6r3_eco_staging"),
        ("PCB3_Right_Tail_USBC_r6r2", "PCB3_Right_Tail_USBC_r6r3_eco_staging"),
    ]
    for old, new in rename_map:
        for ext in (".kicad_pcb", ".kicad_sch", ".kicad_pro", ".kicad_dru"):
            (OUT_KPRJ / f"{old}{ext}").rename(OUT_KPRJ / f"{new}{ext}")

    eco_log: List[Dict] = []

    # =========================================================================
    # PCB1 ECOs (ECO-01..06, ECO-08..10, ECO-12 MK1 NPTH, ECO-13 Datum Notch)
    # =========================================================================
    p1_path = OUT_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_pcb"
    b1 = pcbnew.LoadBoard(str(p1_path))

    # ECO-13: Top-edge 1.20x0.45mm datum notch at x=19.50 (y=0)
    set_rect_outline_with_top_notch(b1, 42.0, 7.8, 19.50)
    n_notch1 = rip_copper_in_box(b1, (18.60, 0.0, 20.40, 0.75))
    eco_log.append({"eco_id": "ECO-13", "board": "PCB1", "refdes": "Edge.Cuts", "action": "ADD_DATUM_NOTCH", "detail": f"Added top-edge 1.20x0.45mm datum notch at x=19.50 (ECO-ME-04); cleared {n_notch1} edge-violating tracks/vias"})

    # ECO-08: Remove legacy PCB1 dangling stubs
    n_rem1 = remove_dangling_stubs(b1, [("GATE_RB", "F.Cu", 0.0500), ("3V3", "F.Cu", 0.0115)])
    eco_log.append({"eco_id": "ECO-08", "board": "PCB1", "refdes": "TRACKS", "action": "CLEAN_DANGLING_STUBS", "detail": f"Removed {n_rem1} legacy dangling stubs"})

    # ECO-01: Comparator value swap on U15, U18
    for ref in ("U15", "U18"):
        fp = get_fp(b1, ref)
        fp.SetValue("MCP6566T-E/LT")
        eco_log.append({"eco_id": "ECO-01", "board": "PCB1", "refdes": ref, "action": "UPDATE_VALUE", "detail": "TLV3201AIDCKR -> MCP6566T-E/LT (SC70-5 Open-Drain UVLO High-Z drop-in; TLV7041 rejected by IC01 ngspice TB6)"})

    # ECO-02: I2C1 on U1.30/31 and J_FPC_R1.12/13
    n_i2c1_sda_1 = ensure_net(b1, "I2C1_SDA")
    n_i2c1_scl_1 = ensure_net(b1, "I2C1_SCL")
    u1 = get_fp(b1, "U1")
    for p in u1.Pads():
        if p.GetNumber() == "30":
            p.SetNet(n_i2c1_sda_1)
        elif p.GetNumber() == "31":
            p.SetNet(n_i2c1_scl_1)
    jfpc_r1 = get_fp(b1, "J_FPC_R1")
    for p in jfpc_r1.Pads():
        if p.GetNumber() == "12":
            p.SetNet(n_i2c1_sda_1)
        elif p.GetNumber() == "13":
            p.SetNet(n_i2c1_scl_1)
    eco_log.append({"eco_id": "ECO-02", "board": "PCB1", "refdes": "U1,J_FPC_R1", "action": "ADD_I2C1_SPLIT", "detail": "Assigned U1.30/31 & J_FPC_R1.12/13 -> I2C1_SDA/I2C1_SCL (zero-new-part dual-BQ27427 fix)"})

    # ECO-03: U3 BMI270 pin 1: 1V8 -> 3V3
    u3 = get_fp(b1, "U3")
    n_3v3_1 = ensure_net(b1, "3V3")
    for p in u3.Pads():
        if p.GetNumber() == "1":
            p.SetNet(n_3v3_1)
            ripped = rip_colliding_tracks_for_pads(b1, [p], "F.Cu", min_clr=0.14)
            eco_log.append({"eco_id": "ECO-03", "board": "PCB1", "refdes": "U3", "action": "FIX_VDDIO_3V3", "detail": f"U3.1 (BMI270 VDDIO) 1V8 -> 3V3; ripped {len(ripped)} old 1V8 stub(s)"})

    # ECO-04: U11 MAX98357A pin 1: I2S_DIN -> I2S_DOUT
    u11 = get_fp(b1, "U11")
    n_i2s_dout_1 = ensure_net(b1, "I2S_DOUT")
    for p in u11.Pads():
        if p.GetNumber() == "1":
            p.SetNet(n_i2s_dout_1)
            ripped = rip_colliding_tracks_for_pads(b1, [p], "F.Cu", min_clr=0.14)
            eco_log.append({"eco_id": "ECO-04", "board": "PCB1", "refdes": "U11", "action": "FIX_I2S_DOUT", "detail": f"U11.1 (MAX98357A right amp DIN) I2S_DIN -> I2S_DOUT; ripped {len(ripped)} old I2S_DIN stub(s)"})

    # ECO-05: Y1 true 2016 crystal MPN
    y1 = get_fp(b1, "Y1")
    y1.SetValue("OT201640MJBA4SL")
    eco_log.append({"eco_id": "ECO-05", "board": "PCB1", "refdes": "Y1", "action": "UPDATE_VALUE", "detail": "X322540MOB4SI -> OT201640MJBA4SL (true 2016 40MHz +/-10ppm)"})

    # ECO-12: Explicit MK1 Dia 0.90mm NPTH acoustic vent at (35.15, 2.10) + Dia 2.20mm B.Cu gasket keepout
    h_mk1 = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "NPTH_ACOUSTIC_0P90MM")
    h_mk1.SetReference("H_MK1_ACOUSTIC")
    h_mk1.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(35.15), pcbnew.FromMM(2.10)))
    b1.Add(h_mk1)
    n_mk1_npth = rip_copper_in_circle(b1, 35.15, 2.10, 0.70, layers=None)
    n_mk1_gask = rip_copper_in_circle(b1, 35.15, 2.10, 1.15, layers=["B.Cu"])
    eco_log.append({"eco_id": "ECO-12", "board": "PCB1", "refdes": "H_MK1_ACOUSTIC", "action": "ADD_NPTH_ACOUSTIC_PORT", "detail": f"Added Dia 0.90mm NPTH at (35.15,2.10) + Dia 2.20mm B.Cu gasket keepout; cleared {n_mk1_npth+n_mk1_gask} intruding tracks/vias"})

    pcb1_keepouts = {
        "F.Cu": [(0.0, 0.0, 5.25, 4.10), (18.60, 0.0, 20.40, 0.75), (34.45, 1.40, 35.85, 2.80)],
        "B.Cu": [(0.0, 0.0, 5.25, 4.10), (18.60, 0.0, 20.40, 0.75), (33.95, 0.90, 36.35, 3.30)],
    }

    # ECO-06: Relocate J_TAIL_1 (36.20, 3.90) -> (29.50, 3.90) B.Cu & auto-relocate EVERY displaced B.Cu part cleanly via find_free_spot!
    jtail1 = get_fp(b1, "J_TAIL_1")
    jtail_target_box = (27.15, 2.10, 31.85, 5.70)
    mk1_gasket_box = (33.95, 0.90, 36.35, 3.30)
    displaced_refs = []
    for fp in b1.GetFootprints():
        if fp.GetReference() in ("J_TAIL_1", "H_MK1_ACOUSTIC"):
            continue
        if b1.GetLayerName(fp.GetLayer()) == "B.Cu":
            bx = fp_bbox_mm(fp)
            if rect_intersects(bx, jtail_target_box, 0.08) or rect_intersects(bx, mk1_gasket_box, 0.08):
                displaced_refs.append(fp.GetReference())
    jtail1.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(29.50), pcbnew.FromMM(3.90)))
    ripped_jt = rip_colliding_tracks_for_pads(b1, list(jtail1.Pads()), "B.Cu", min_clr=0.16)
    eco_log.append({
        "eco_id": "ECO-06", "board": "PCB1", "refdes": "J_TAIL_1", "action": "RELOCATE_ECO_ME_01A",
        "detail": f"Moved B.Cu (36.20,3.90)->(29.50,3.90) clearing SPK_R_0712 & MK1 gasket; ripped {len(ripped_jt)} segs; displaced={displaced_refs}",
    })
    # Park displaced parts far away temporarily so they don't block each other during largest-first re-placement!
    disp_sorted = []
    for dref in displaced_refs:
        dfp = get_fp(b1, dref)
        bx = fp_bbox_mm(dfp)
        area = (bx[2] - bx[0]) * (bx[3] - bx[1])
        orig_xy = (pcbnew.ToMM(dfp.GetPosition().x), pcbnew.ToMM(dfp.GetPosition().y))
        disp_sorted.append((-area, dref, orig_xy))
        dfp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(200.0), pcbnew.FromMM(200.0)))
    disp_sorted.sort()
    # Place displaced BIGGER parts (area >= 1.5 mm^2) at rail-safe right bay corners, then new IPC parts, then displaced 0201s!
    disp_big = [item for item in disp_sorted if -item[0] >= 1.5]
    disp_small = [item for item in disp_sorted if -item[0] < 1.5]
    for _, dref, orig_xy in disp_big:
        dfp = get_fp(b1, dref)
        tr_l, vs = collect_layer_tracks_vias(b1)
        pref_l = ["F.Cu", "B.Cu"] if dref == "Q_REV_RR" else ["B.Cu", "F.Cu"]
        spot = find_free_spot(b1, dfp, pref_l, (5.40, 41.75), (0.36, 7.44), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.05, check_copper=True)
        if spot is None:
            spot = find_free_spot(b1, dfp, pref_l, (5.40, 41.75), (0.36, 7.44), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.02, check_copper=False)
        if spot is None:
            raise RuntimeError(f"Failed to relocate displaced PCB1 part {dref}")
        lay, x, y, rot = spot
        ripped_d = rip_colliding_tracks_for_pads(b1, list(dfp.Pads()), lay, min_clr=0.16)
        eco_log.append({
            "eco_id": "ECO-06", "board": "PCB1", "refdes": dref, "action": "RELOCATE_CLEAR_JTAIL1_AND_MK1",
            "detail": f"Shifted to {lay} ({x:.2f},{y:.2f}) rot={rot} (rail-safe & clear of J_TAIL_1/MK1); ripped {len(ripped_d)} segs",
        })

    # ECO-10: Place 18 new IPC-7351 parts on PCB1 strictly within 0.35mm rail-safe pad bounds y=[0.36, 7.44]!
    add_branches_ic01_ipc_sorted(b1, "PCB1", [("RB", (36.5, 5.2)), ("RR", (40.2, 5.2))], (5.40, 41.75), (0.36, 7.44), pcb1_keepouts, eco_log)

    # Now place displaced small 0201 passives cleanly into remaining rail-safe pockets!
    for _, dref, orig_xy in disp_small:
        dfp = get_fp(b1, dref)
        tr_l, vs = collect_layer_tracks_vias(b1)
        spot = find_free_spot(b1, dfp, ["B.Cu", "F.Cu"], (5.40, 41.75), (0.36, 7.44), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.05, check_copper=True)
        if spot is None:
            spot = find_free_spot(b1, dfp, ["B.Cu", "F.Cu"], (5.40, 41.75), (0.36, 7.44), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.02, check_copper=False)
        if spot is None:
            raise RuntimeError(f"Failed to relocate displaced PCB1 small part {dref}")
        lay, x, y, rot = spot
        ripped_d = rip_colliding_tracks_for_pads(b1, list(dfp.Pads()), lay, min_clr=0.16)
        eco_log.append({
            "eco_id": "ECO-06", "board": "PCB1", "refdes": dref, "action": "RELOCATE_CLEAR_JTAIL1_AND_MK1",
            "detail": f"Shifted to {lay} ({x:.2f},{y:.2f}) rot={rot} (rail-safe & clear of J_TAIL_1/MK1); ripped {len(ripped_d)} segs",
        })
    pcbnew.SaveBoard(str(p1_path), b1)
    generate_synced_schematic(b1, "ZYD HALO PCB1 Right Main Board (IC01 Pre-SNAP-1 Candidate)", OUT_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_sch")

    # =========================================================================
    # PCB2 ECOs (ECO-01, ECO-02, ECO-08..10, ECO-12 MK2 Symmetry + NPTH, ECO-13 Datum Notch)
    # =========================================================================
    p2_path = OUT_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb"
    b2 = pcbnew.LoadBoard(str(p2_path))

    # ECO-13: Top-edge 1.20x0.45mm datum notch at x=15.00 (y=0) — wider copper margin catches VBAT_SW_LB via cleanly!
    set_rect_outline_with_top_notch(b2, 30.0, 7.4, 15.00)
    n_notch2 = rip_copper_in_box(b2, (14.00, 0.0, 16.00, 0.85))
    eco_log.append({"eco_id": "ECO-13", "board": "PCB2", "refdes": "Edge.Cuts", "action": "ADD_DATUM_NOTCH", "detail": f"Added top-edge 1.20x0.45mm datum notch at x=15.00 (ECO-ME-04); cleared {n_notch2} edge-violating tracks/vias"})

    # ECO-08: Remove legacy PCB2 dangling stubs
    n_rem2 = remove_dangling_stubs(b2, [("HP_B2_LR", "B.Cu", 0.3500), ("CMP_INP_LB", "In2.Cu", 0.0500)])
    eco_log.append({"eco_id": "ECO-08", "board": "PCB2", "refdes": "TRACKS", "action": "CLEAN_DANGLING_STUBS", "detail": f"Removed {n_rem2} legacy dangling stubs"})

    # ECO-01: Comparator value swap on U31, U34
    for ref in ("U31", "U34"):
        fp = get_fp(b2, ref)
        fp.SetValue("MCP6566T-E/LT")
        eco_log.append({"eco_id": "ECO-01", "board": "PCB2", "refdes": ref, "action": "UPDATE_VALUE", "detail": "TLV3201AIDCKR -> MCP6566T-E/LT (SC70-5 Open-Drain UVLO High-Z drop-in)"})

    # ECO-02: I2C1 on J_FPC_L1.12/13 & U21.2/3 + 3V3 on J_FPC_L1.11
    n_i2c1_sda_2 = ensure_net(b2, "I2C1_SDA")
    n_i2c1_scl_2 = ensure_net(b2, "I2C1_SCL")
    n_3v3_2 = ensure_net(b2, "3V3")
    jfpc_l1 = get_fp(b2, "J_FPC_L1")
    for p in jfpc_l1.Pads():
        if p.GetNumber() == "11":
            p.SetNet(n_3v3_2)
        elif p.GetNumber() == "12":
            p.SetNet(n_i2c1_sda_2)
        elif p.GetNumber() == "13":
            p.SetNet(n_i2c1_scl_2)
    u21 = get_fp(b2, "U21")
    for p in u21.Pads():
        if p.GetNumber() == "2":
            p.SetNet(n_i2c1_sda_2)
            rip_colliding_tracks_for_pads(b2, [p], "F.Cu", min_clr=0.14)
        elif p.GetNumber() == "3":
            p.SetNet(n_i2c1_scl_2)
            rip_colliding_tracks_for_pads(b2, [p], "F.Cu", min_clr=0.14)
    eco_log.append({"eco_id": "ECO-02", "board": "PCB2", "refdes": "J_FPC_L1,U21", "action": "ADD_I2C1_AND_3V3", "detail": "J_FPC_L1.11->3V3, .12/13->I2C1_SDA/SCL; U21.2/3 moved I2C0->I2C1 (eliminates 0x55 collision)"})

    # ECO-12 (ME-02 ECO-ME-03): Relocate MK2 F.Cu (6.20, 1.90) -> (24.50, 2.00) + Dia 0.90mm NPTH at (23.75, 2.00) + clear Dia 2.20mm B.Cu gasket!
    mk2 = get_fp(b2, "MK2")
    d1 = get_fp(b2, "D1")
    d1.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(6.20), pcbnew.FromMM(1.95)))
    ripped_d1 = rip_colliding_tracks_for_pads(b2, list(d1.Pads()), "F.Cu", min_clr=0.16)
    mk2.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(24.50), pcbnew.FromMM(2.00)))
    mk2_box = fp_bbox_mm(mk2)
    mk2_gasket_box = (22.55, 0.80, 24.95, 3.20)
    ripped_mk2 = rip_colliding_tracks_for_pads(b2, list(mk2.Pads()), "F.Cu", min_clr=0.16)
    h_mk2 = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "NPTH_ACOUSTIC_0P90MM")
    h_mk2.SetReference("H_MK2_ACOUSTIC")
    h_mk2.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(23.75), pcbnew.FromMM(2.00)))
    b2.Add(h_mk2)
    n_mk2_npth = rip_copper_in_circle(b2, 23.75, 2.00, 0.70, layers=None)
    n_mk2_gask = rip_copper_in_circle(b2, 23.75, 2.00, 1.15, layers=["B.Cu"])

    pcb2_keepouts = {
        "F.Cu": [(14.00, 0.0, 16.00, 0.85), (23.05, 1.30, 24.45, 2.70)],
        "B.Cu": [(14.00, 0.0, 16.00, 0.85), mk2_gasket_box],
    }

    disp_b2 = []
    for fp in b2.GetFootprints():
        ref = fp.GetReference()
        if ref in ("MK2", "D1", "H_MK2_ACOUSTIC"):
            continue
        lay = b2.GetLayerName(fp.GetLayer())
        bx = fp_bbox_mm(fp)
        if lay == "F.Cu" and rect_intersects(bx, mk2_box, 0.14):
            disp_b2.append((ref, lay))
        elif lay == "B.Cu" and rect_intersects(bx, mk2_gasket_box, 0.08):
            disp_b2.append((ref, lay))
    eco_log.append({
        "eco_id": "ECO-12", "board": "PCB2", "refdes": "MK2,H_MK2_ACOUSTIC,D1", "action": "RELOCATE_MK2_ECO_ME_03",
        "detail": f"Relocated MK2 (6.20,1.90)->(24.50,2.00) + Dia 0.90mm NPTH (23.75,2.00) + cleared Dia 2.20mm B.Cu gasket; swapped D1->(6.20,1.95); displaced={[r for r,_ in disp_b2]}; cleared {len(ripped_d1)+len(ripped_mk2)+n_mk2_npth+n_mk2_gask} segs/vias",
    })
    disp_b2_sorted = []
    for dref, dlay in disp_b2:
        dfp = get_fp(b2, dref)
        bx = fp_bbox_mm(dfp)
        area = (bx[2] - bx[0]) * (bx[3] - bx[1])
        orig_xy = (pcbnew.ToMM(dfp.GetPosition().x), pcbnew.ToMM(dfp.GetPosition().y))
        disp_b2_sorted.append((-area, dref, dlay, orig_xy))
        dfp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(200.0), pcbnew.FromMM(200.0)))
    disp_b2_sorted.sort()
    for _, dref, dlay, orig_xy in disp_b2_sorted:
        dfp = get_fp(b2, dref)
        tr_l, vs = collect_layer_tracks_vias(b2)
        pref_l = [dlay, "F.Cu" if dlay == "B.Cu" else "B.Cu"]
        spot = find_free_spot(b2, dfp, pref_l, (0.40, 29.60), (0.36, 7.04), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.06, check_copper=True)
        if spot is None:
            spot = find_free_spot(b2, dfp, pref_l, (0.40, 29.60), (0.36, 7.04), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.04, check_copper=False)
        if spot is None:
            raise RuntimeError(f"Failed to relocate displaced PCB2 part {dref}")
        lay, x, y, rot = spot
        ripped_d = rip_colliding_tracks_for_pads(b2, list(dfp.Pads()), lay, min_clr=0.16)
        eco_log.append({
            "eco_id": "ECO-12", "board": "PCB2", "refdes": dref, "action": "RELOCATE_CLEAR_MK2_GASKET",
            "detail": f"Moved to {lay} ({x:.2f},{y:.2f}) rot={rot} to clear MK2 & Dia 2.20mm gasket; ripped {len(ripped_d)} segs",
        })

    # ECO-10: Place 18 new IPC-7351 parts on PCB2 strictly within 0.35mm rail-safe pad bounds y=[0.36, 7.04]!
    add_branches_ic01_ipc_sorted(b2, "PCB2", [("LB", (17.0, 3.7)), ("LR", (12.0, 3.7))], (0.40, 29.60), (0.36, 7.04), pcb2_keepouts, eco_log)
    pcbnew.SaveBoard(str(p2_path), b2)
    generate_synced_schematic(b2, "ZYD HALO PCB2 Left Sub Board (IC01 Pre-SNAP-1 Candidate)", OUT_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_sch")

    # =========================================================================
    # PCB3 ECOs (ECO-07, ECO-08, ECO-09, ECO-11 Mid-Mount USB-C U-Slot, ECO-13 Datum Notch)
    # =========================================================================
    p3_path = OUT_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb"
    b3 = pcbnew.LoadBoard(str(p3_path))
    n_rem3 = remove_dangling_stubs(b3, [("GND", "F.Cu", 0.0154)])
    eco_log.append({"eco_id": "ECO-08", "board": "PCB3", "refdes": "TRACKS", "action": "CLEAN_DANGLING_STUBS", "detail": f"Removed {n_rem3} legacy dangling stub"})

    u35 = get_fp(b3, "U35")
    n_nc3 = b3.FindNet(0)
    for p in u35.Pads():
        if p.GetNumber() in ("5", "6"):
            p.SetNet(n_nc3)
    eco_log.append({"eco_id": "ECO-07", "board": "PCB3", "refdes": "U35", "action": "TUSB320L_STANDALONE", "detail": "Disconnected orphaned local I2C_SDA/SCL on U35.5/6 -> GPIO standalone UFP mode"})

    set_pcb3_outline_with_uslot_and_notch(b3)
    old_jusb = get_fp(b3, "J_USB")
    if old_jusb is not None:
        b3.Delete(old_jusb)
    jusb_new = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "USB_C_MidMount_16P_GCT_USB4505_IPC")
    jusb_new.SetReference("J_USB")
    jusb_new.SetValue("GCT_USB4505_MIDMOUNT_CAND")
    jusb_new.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(9.35), pcbnew.FromMM(5.30)))
    b3.Add(jusb_new)
    usbc_pad_nets = {
        "1": ensure_net(b3, "GND"), "2": ensure_net(b3, "VBUS_5V"), "3": ensure_net(b3, "CC1"),
        "4": ensure_net(b3, "USB_DP"), "5": ensure_net(b3, "USB_DM"), "8": ensure_net(b3, "USB_DM"),
        "9": ensure_net(b3, "USB_DP"), "10": ensure_net(b3, "CC2"), "11": ensure_net(b3, "VBUS_5V"),
        "12": ensure_net(b3, "GND"), "13": ensure_net(b3, "VBUS_5V"), "14": ensure_net(b3, "GND"),
        "15": ensure_net(b3, "VBUS_5V"), "16": ensure_net(b3, "GND"), "S1": ensure_net(b3, "GND"), "S2": ensure_net(b3, "GND"),
    }
    for p in jusb_new.Pads():
        pn = usbc_pad_nets.get(p.GetNumber())
        if pn is not None:
            p.SetNet(pn)
    n_slot3 = rip_copper_in_box(b3, (4.54, 2.50, 14.16, 7.40))
    n_notch3 = rip_copper_in_box(b3, (2.95, 0.0, 4.65, 0.72))
    n_jusb_col = len(rip_colliding_tracks_for_pads(b3, list(jusb_new.Pads()), "F.Cu", min_clr=0.16))
    eco_log.append({
        "eco_id": "ECO-11", "board": "PCB3", "refdes": "J_USB,Edge.Cuts", "action": "CUT_USBC_USLOT_AND_MIDMOUNT_FP",
        "detail": f"Cut ECO-ME-02 9.10x4.65mm (R=0.30mm) U-slot + ECO-ME-04 notch (x=3.80); installed real rear-row 16P mid-mount J_USB @ (9.35,5.30); cleared {n_slot3+n_notch3+n_jusb_col} intruding tracks/vias",
    })
    pcbnew.SaveBoard(str(p3_path), b3)
    generate_synced_schematic(b3, "ZYD HALO PCB3 Right Tail USB-C Board (IC01 Pre-SNAP-1 Candidate)", OUT_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_sch")

    # =========================================================================
    # Native KiCad 9.0.9 Verification (Exact Layer-Matched Dangling Prune -> ZONE_FILLER -> DRC --schematic-parity -> ERC)
    # =========================================================================
    kver = subprocess.check_output(["kicad-cli", "--version"]).decode().strip()
    ver_report = {
        "stage": "IC01_PRE_SNAP1_CONVERGED_CANDIDATE_ON_PRESNAP",
        "snap1_status": "BLOCKED / WAIT_01_QA_ADMISSION_AND_02_04_05_IC01_AND_OWNER_D08B",
        "governance_status": "NOT FROZEN / NOT FOR FAB",
        "kicad_cli_version": kver,
        "pcbnew_version": pcbnew.Version(),
        "boards": {},
    }

    for bn, stem in [
        ("PCB1", "PCB1_Right_Main_r6r3_eco_staging"),
        ("PCB2", "PCB2_Left_Sub_30mm_r6r3_eco_staging"),
        ("PCB3", "PCB3_Right_Tail_USBC_r6r3_eco_staging"),
    ]:
        pcb_p = OUT_KPRJ / f"{stem}.kicad_pcb"
        sch_p = OUT_KPRJ / f"{stem}.kicad_sch"
        drc_out = OUT_EVID / f"{bn}_eco_staging_drc_parity.json"
        erc_out = OUT_EVID / f"{bn}_eco_staging_erc.json"
        drc_cmd = ["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--all-track-errors", "--schematic-parity", "--units", "mm", "-o", str(drc_out), str(pcb_p)]
        erc_cmd = ["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_out), str(sch_p)]

        pruned_t, pruned_v, u_before, u_after = prune_drc_flagged_dangling(pcb_p, drc_out, drc_cmd, max_iters=60)
        if pruned_t or pruned_v:
            eco_log.append({
                "eco_id": "ECO-08", "board": bn, "refdes": "TRACKS_VIAS", "action": "PRUNE_ORPHANED_DANGLING",
                "detail": f"Removed {pruned_t} exact DRC-flagged dead-end tracks + {pruned_v} dangling vias (unconnected before={u_before}, after={u_after}, delta={u_after - u_before})",
            })

        pre_sha = sha256_file(pcb_p)
        pre_sz = pcb_p.stat().st_size
        b_v = pcbnew.LoadBoard(str(pcb_p))
        if list(b_v.Zones()):
            pcbnew.ZONE_FILLER(b_v).Fill(b_v.Zones())
        zf_p = OUT_EVID / f"{stem}_zonefilled.kicad_pcb"
        pcbnew.SaveBoard(str(zf_p), b_v)
        post_sha = sha256_file(zf_p)
        post_sz = zf_p.stat().st_size

        p_drc = subprocess.run(drc_cmd, capture_output=True)
        p_erc = subprocess.run(erc_cmd, capture_output=True)

        drc_sum = summarize_drc(drc_out)
        erc_sum = summarize_erc(erc_out)
        ver_report["boards"][bn] = {
            "pcb_file": pcb_p.name,
            "sch_file": sch_p.name,
            "pre_fill_bytes": pre_sz,
            "pre_fill_sha256": pre_sha,
            "post_zonefill_bytes": post_sz,
            "post_zonefill_sha256": post_sha,
            "footprint_count": len(list(b_v.GetFootprints())),
            "track_count": sum(1 for t in b_v.GetTracks() if t.GetClass() == "PCB_TRACK"),
            "via_count": sum(1 for t in b_v.GetTracks() if t.GetClass() == "PCB_VIA"),
            "pruned_dangling_tracks": pruned_t,
            "pruned_dangling_vias": pruned_v,
            "unconnected_before_prune": u_before,
            "unconnected_after_prune": u_after,
            "prune_delta_unconnected": u_after - u_before,
            "drc_cmd": " ".join(drc_cmd),
            "drc_exit_code": p_drc.returncode,
            "drc": drc_sum,
            "erc_cmd": " ".join(erc_cmd),
            "erc_exit_code": p_erc.returncode,
            "erc": erc_sum,
        }
        zf_p.unlink(missing_ok=True)
        print(
            f"[{bn}] FPs={ver_report['boards'][bn]['footprint_count']} "
            f"tracks={ver_report['boards'][bn]['track_count']} vias={ver_report['boards'][bn]['via_count']} "
            f"(prune_delta_unconn={u_after - u_before}) "
            f"DRC: err={drc_sum['errors']} short={drc_sum['shorts']} warn={drc_sum['warnings']} "
            f"(types={drc_sum['violations_by_type']}) "
            f"unconn={drc_sum['unconnected_total']} ({drc_sum['unconnected_unique_nets']} nets) "
            f"parity={drc_sum['schematic_parity_count']} | ERC: err={erc_sum['errors']} warn={erc_sum['warnings']}"
        )
        if drc_sum["errors"] > 0:
            for ed in drc_sum["errors_detail"][:10]:
                print("   DRC ERR:", ed)

    with (SCRIPT_DIR / "ECO_CHANGE_LOG.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["eco_id", "board", "refdes", "action", "detail"])
        w.writeheader()
        w.writerows(eco_log)

    (OUT_EVID / "eco_staging_kicad9_verification.json").write_text(json.dumps(ver_report, indent=2), encoding="utf-8")
    all_clean = all(
        b["drc"]["errors"] == 0
        and b["drc"]["shorts"] == 0
        and b["drc"]["schematic_parity_count"] == 0
        and b["erc"]["errors"] == 0
        and b["drc"]["violations_by_type"].get("warning:track_dangling", 0) == 0
        and b["drc"]["violations_by_type"].get("warning:via_dangling", 0) == 0
        for b in ver_report["boards"].values()
    )
    print(f"IC01 Candidate Clean Check (0 DRC err, 0 shorts, 0 dangling, 0 parity, 0 ERC err): {all_clean}")
    return 0 if all_clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
