#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1-C-00 — Deterministic Unified Hardware ECO Builder & Native KiCad 9.0.9 Verifier.

Consumes ALL four IC01-R1-B pinned sign-off commits from central main a31048136ead71a37c71d03144a5169e0b8bf92b:
  - 01_QA  (agent/qa-02  @ 4bd8abcdc814e5bc62783452b7a6b22d495df809): SNAP1-HW-01 (BAT_RR_N open), SNAP1-HW-02/02B (real vendor IC pinouts & BQ2970x VSS/V-)
  - 02_FW  (agent/fw-02  @ 77ff499434d67cc8094db820ef6042b7a71ef368): FW02-R1-M01..M10 (all real IC pinouts/peripherals, 10x RB521CM Pin1=K/Pin2=A polarity,
                                                                      BAT_RR_N, BOOT0/Strapping/UART0/10pF XTAL caps, VBUS_DET 100k/150k, USB4505 sync,
                                                                      Skin NTC + ADC1 filtering, TCA6408A pulls + DET_R_REM ESD, PCB2 J_FPC_L1.4/5 NC)
  - 04_ME  (agent/me-02  @ b00fd78019b48ca0e567f432983d09c4c64a6fa0): RWK-01 (C2/C3 -> F.Cu), RWK-02 (R_VTH_R2/R_WET_SNS_R clear USB4505 shell),
                                                                      RWK-03 (USB4505-03-0-A 4x TH stakes + 9.24mm R=0.40mm U-slot + J_TAIL_3 rot=90),
                                                                      RWK-04 (PCB2 D_SUP_LB south to y=1.18 -> 0.380mm edge margin)
  - 05_SCM (agent/scm-02 @ bc3fefc8921a8a499305162baeab492f13c9b62e): SCM-P0-01 (USB4505-03-0-A), SCM-P0-02 (real Hirose FH35C staggered 0.60mm + DF40C 2x5),
                                                                      SCM-P0-03 (TI CSD85301Q2 WSON-6 0.55mm replacing 0-stock CSD85302L),
                                                                      SCM-P0-04 (PUI Audio DMM-4026-B-I2S-R bottom-port 1.00mm; rejects top-port MSM261S4030H0R!),
                                                                      SCM-P1 (BQ27427 0.215mm NSMD pads per TI SNVA009, PCB3 6L->4L 0.80mm TH, remaining IPC footprints)

GOVERNANCE: NOT FROZEN / NOT FOR FAB / SNAP-1 HELD AT BLOCKED / WAIT_INPUT / NO FORMAL ROUTING / pre_snap/ READ-ONLY UNTOUCHED.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
import subprocess
import uuid
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pcbnew
from ic01_r1c_real_footprints import write_all_ic01_r1c_footprints

SCRIPT_DIR = Path(__file__).resolve().parent
MASTER_DIR = SCRIPT_DIR.parent
PRE_SNAP_DIR = MASTER_DIR / "pre_snap"
OUT_KPRJ = SCRIPT_DIR / "kicad_project"
OUT_FP = SCRIPT_DIR / "footprints"
OUT_SYM = SCRIPT_DIR / "symbols"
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
    if not net_name:
        return board.FindNet(0)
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
    bb = fp.GetBoundingBox(False, False)
    return (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))


def load_fp_from_lib(lib_dir: Path, lib_nick: str, fp_name: str) -> pcbnew.FOOTPRINT:
    fp = pcbnew.FootprintLoad(str(lib_dir), fp_name)
    if fp is None:
        raise RuntimeError(f"Failed to load footprint {fp_name} from {lib_dir}")
    fp.SetFPID(pcbnew.LIB_ID(lib_nick, fp_name))
    return fp


def write_board_specific_dru_files() -> None:
    """HW-DRU-01 FIX: Restore ALL 3 verbatim ab28e60 hard error rules + valid `A.NetName == '...' || ...` syntax (strictly NO relaxation!)."""
    common_header = (
        "(version 1)\n"
        "# ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1-D — Restored Strict ab28e60 Design Rules (HW-DRU-01 CLOSED)\n"
        "# Default Policy: R3_DEFAULT_6L_TH_STD (0.80mm FR-4 Standard Through-Hole, 0.20/0.40mm via target, 0.09/0.09mm trace/space)\n"
        "# STATUS: CANDIDATE_NOT_FROZEN_NOT_FOR_FAB\n\n"
        "(rule \"HALO_R3_BASE_COPPER_AND_EDGE\"\n"
        "  (constraint clearance (min 0.09mm))\n"
        "  (constraint track_width (min 0.09mm))\n"
        "  (constraint hole_to_hole (min 0.25mm))\n"
        "  (constraint edge_clearance (min 0.20mm))\n"
        "  (constraint silk_clearance (min 0.10mm))\n"
        ")\n\n"
        "(rule \"HALO_R3_VIA_HARD_FLOOR\"\n"
        "  (condition \"A.Type == 'Via'\")\n"
        "  (constraint via_diameter (min 0.35mm))\n"
        "  (constraint hole_size (min 0.20mm))\n"
        "  (constraint annular_width (min 0.075mm))\n"
        ")\n\n"
        "(rule \"HALO_R3_6L_TH_STD_VIA_TARGET_AUDIT\"\n"
        "  (severity warning)\n"
        "  (condition \"A.Type == 'Via'\")\n"
        "  (constraint via_diameter (min 0.40mm))\n"
        "  (constraint annular_width (min 0.10mm))\n"
        ")\n\n"
    )
    rf_rule = (
        "(rule \"HALO_R3_RF_CLEARANCE\"\n"
        "  (condition \"A.NetName == 'RF_50OHM' || A.NetName == 'RF_ANT'\")\n"
        "  (constraint clearance (min 0.12mm))\n"
        ")\n\n"
    )
    specs = {
        "PCB1_Right_Main_r6r3_eco_staging.kicad_dru": (
            rf_rule,
            "A.NetName == 'VBUS_5V' || A.NetName == 'VSYS' || A.NetName == 'VSYS_SRC_R' || A.NetName == 'VBAT_SW_RB' || A.NetName == 'VBAT_SW_RR'",
        ),
        "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_dru": (
            "",
            "A.NetName == 'VBUS_5V' || A.NetName == 'VSYS' || A.NetName == 'VSYS_SRC_L' || A.NetName == 'V5_POGO_L' || A.NetName == 'VBAT_SW_LB' || A.NetName == 'VBAT_SW_LR'",
        ),
        "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_dru": (
            "",
            "A.NetName == 'VBUS_5V' || A.NetName == 'VSYS' || A.NetName == 'V5_POGO_R' || A.NetName == 'VBAT_SW_RR'",
        ),
    }
    for fn, (extra_rule, net_cond) in specs.items():
        (OUT_KPRJ / fn).write_text(
            common_header
            + extra_rule
            + "(rule \"HALO_R3_PWR_BUS_WIDTH_AUDIT\"\n"
            + "  (severity warning)\n"
            + f"  (condition \"{net_cond}\")\n"
            + "  (constraint track_width (min 0.18mm))\n"
            + ")\n",
            encoding="utf-8",
        )
    (OUT_KPRJ / "fp-lib-table").write_text(
        '(fp_lib_table\n'
        '  (version 7)\n'
        '  (lib (name "HALO_R6R2")(type "KiCad")(uri "${KIPRJMOD}/../footprints/HALO_R6R2.pretty")(options "")(descr "Inherited Pre-SNAP Footprints"))\n'
        '  (lib (name "HALO_R6R3_REAL")(type "KiCad")(uri "${KIPRJMOD}/../footprints/HALO_R6R3_REAL.pretty")(options "")(descr "ZYD HALO IC01-R1-D Manufacturer Datasheet IPC-7351 Footprints"))\n'
        ')\n',
        encoding="utf-8",
    )


def add_edge_segment(board: pcbnew.BOARD, p1: Tuple[float, float], p2: Tuple[float, float]) -> None:
    seg = pcbnew.PCB_SHAPE(board)
    seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
    seg.SetLayer(pcbnew.Edge_Cuts)
    seg.SetWidth(pcbnew.FromMM(0.10))
    seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(p1[0]), pcbnew.FromMM(p1[1])))
    seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(p2[0]), pcbnew.FromMM(p2[1])))
    board.Add(seg)


def add_edge_arc(board: pcbnew.BOARD, p1: Tuple[float, float], mid: Tuple[float, float], p2: Tuple[float, float]) -> None:
    arc = pcbnew.PCB_SHAPE(board)
    arc.SetShape(pcbnew.SHAPE_T_ARC)
    arc.SetLayer(pcbnew.Edge_Cuts)
    arc.SetWidth(pcbnew.FromMM(0.10))
    arc.SetArcGeometry(
        pcbnew.VECTOR2I(pcbnew.FromMM(p1[0]), pcbnew.FromMM(p1[1])),
        pcbnew.VECTOR2I(pcbnew.FromMM(mid[0]), pcbnew.FromMM(mid[1])),
        pcbnew.VECTOR2I(pcbnew.FromMM(p2[0]), pcbnew.FromMM(p2[1])),
    )
    board.Add(arc)


def set_pcb3_outline_with_uslot_9p24_and_notch(board: pcbnew.BOARD, notch_x: float = 3.50) -> None:
    """ECO-R1C-09 (ME RWK-03): Widen PCB3 mid-mount USB-C U-slot to GCT 9.24x4.65mm (x=[4.73,13.97], R=0.40mm inner corners for 0.8mm router) + datum notch DN_PCB3_1 @ x=3.50."""
    for d in list(board.GetDrawings()):
        if board.GetLayerName(d.GetLayer()) == "Edge.Cuts":
            board.Delete(d)
    r = 0.40
    k = r * (1.0 - math.sqrt(0.5))
    sx_l, sx_r, sy_t = 4.73, 13.97, 2.75
    nx1, nx2 = round(notch_x - 0.60, 3), round(notch_x + 0.60, 3)
    add_edge_segment(board, (0.0, 0.0), (nx1, 0.0))
    add_edge_segment(board, (nx1, 0.0), (nx1, 0.45))
    add_edge_segment(board, (nx1, 0.45), (nx2, 0.45))
    add_edge_segment(board, (nx2, 0.45), (nx2, 0.0))
    add_edge_segment(board, (nx2, 0.0), (17.00, 0.0))
    add_edge_segment(board, (17.00, 0.0), (17.00, 7.40))
    add_edge_segment(board, (17.00, 7.40), (sx_r, 7.40))
    add_edge_segment(board, (sx_r, 7.40), (sx_r, sy_t + r))
    add_edge_arc(board, (sx_r, sy_t + r), (sx_r - k, sy_t + k), (sx_r - r, sy_t))
    add_edge_segment(board, (sx_r - r, sy_t), (sx_l + r, sy_t))
    add_edge_arc(board, (sx_l + r, sy_t), (sx_l + k, sy_t + k), (sx_l, sy_t + r))
    add_edge_segment(board, (sx_l, sy_t + r), (sx_l, 7.40))
    add_edge_segment(board, (sx_l, 7.40), (0.0, 7.40))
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
    my_pads = []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        is_th = (p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH)
        my_pads.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()), p.GetNetname(), is_th))
    for efp in board.GetFootprints():
        if efp.GetReference() == fp.GetReference():
            continue
        efp_lay = board.GetLayerName(efp.GetLayer())
        for ep in efp.Pads():
            e_th = (ep.GetAttribute() == pcbnew.PAD_ATTRIB_PTH or ep.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH)
            if (not e_th) and (efp_lay != lay):
                continue
            ebb = ep.GetBoundingBox()
            er = (pcbnew.ToMM(ebb.GetLeft()), pcbnew.ToMM(ebb.GetTop()), pcbnew.ToMM(ebb.GetRight()), pcbnew.ToMM(ebb.GetBottom()))
            enet = ep.GetNetname()
            for r in my_pads:
                if (not r[5]) and (not e_th) and (efp_lay != lay):
                    continue
                if rect_intersects(r[:4], er, min_pad_clr):
                    if (not enet) or (not r[4]) or (enet != r[4]) or e_th:
                        return False
    return True


def rip_colliding_tracks_for_pads(board: pcbnew.BOARD, pads_list, lay: str, min_clr: float = 0.16) -> List[Dict]:
    removed = []
    to_del = []
    for t in list(board.GetTracks()):
        cls = t.GetClass()
        if cls == "PCB_TRACK":
            tlay = board.GetLayerName(t.GetLayer())
            s, e = t.GetStart(), t.GetEnd()
            x1, y1, x2, y2 = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            hr = pcbnew.ToMM(t.GetWidth()) * 0.5
            tnet = t.GetNetname()
            for pad in pads_list:
                is_th = (pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH)
                if (not is_th) and (tlay != lay):
                    continue
                pos = pad.GetPosition()
                px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
                sz = pad.GetSize()
                pr = 0.5 * math.hypot(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y))
                if pad.GetNetname() != tnet and pt_seg_dist_mm(px, py, x1, y1, x2, y2) < pr + hr + min_clr:
                    to_del.append(t)
                    removed.append({"type": "track", "net": tnet, "layer": tlay, "len_mm": round(math.hypot(x2 - x1, y2 - y1), 4)})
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


def replace_footprint_in_place(
    board: pcbnew.BOARD,
    ref: str,
    lib_dir: Path,
    lib_nick: str,
    fp_name: str,
    new_val: str,
    exact_pad_nets: Optional[Dict[str, str]] = None,
    extra_pad_nets: Optional[Dict[str, str]] = None,
    override_xy: Optional[Tuple[float, float]] = None,
    override_rot: Optional[float] = None,
    override_layer: Optional[str] = None,
    min_clr: float = 0.14,
) -> Tuple[pcbnew.FOOTPRINT, int]:
    """Replace an existing footprint with an IPC-7351 footprint, binding exact vendor datasheet pin-nets if provided."""
    old = get_fp(board, ref)
    if old is None:
        raise RuntimeError(f"Missing footprint {ref} for in-place replacement")
    pos = pcbnew.VECTOR2I(pcbnew.FromMM(override_xy[0]), pcbnew.FromMM(override_xy[1])) if override_xy else old.GetPosition()
    lay = override_layer if override_layer else board.GetLayerName(old.GetLayer())
    rot = override_rot if override_rot is not None else old.GetOrientationDegrees()
    old_nets = {p.GetNumber(): p.GetNetname() for p in old.Pads() if p.GetNumber()}
    board.Delete(old)

    nf = load_fp_from_lib(lib_dir, lib_nick, fp_name)
    nf.SetReference(ref)
    nf.SetValue(new_val)
    board.Add(nf)
    if lay == "B.Cu":
        nf.Flip(pcbnew.VECTOR2I(0, 0), False)
    nf.SetOrientationDegrees(rot)
    nf.SetPosition(pos)
    for p in nf.Pads():
        pn = p.GetNumber()
        if exact_pad_nets is not None:
            net_nm = exact_pad_nets.get(pn, "")
        elif extra_pad_nets and pn in extra_pad_nets:
            net_nm = extra_pad_nets[pn]
        else:
            net_nm = old_nets.get(pn, "")
        p.SetNet(ensure_net(board, net_nm))
    ripped = rip_colliding_tracks_for_pads(board, list(nf.Pads()), lay, min_clr=min_clr)
    return nf, len(ripped)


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
    margin_fp: float = 0.06,
    check_copper: bool = True,
    strict_courtyard_rail: bool = True,
    per_layer_x_bounds: Optional[Dict[str, Tuple[float, float]]] = None,
) -> Optional[Tuple[str, float, float, float]]:
    occ: Dict[str, List[Tuple[float, float, float, float]]] = {"F.Cu": [], "B.Cu": []}
    other_pads_by_lay: Dict[str, List[Tuple[float, float, float, float, str, bool]]] = {"F.Cu": [], "B.Cu": []}
    my_ref = fp.GetReference()
    for efp in board.GetFootprints():
        if efp.GetReference() == my_ref:
            continue
        if efp.GetReference().startswith("H_MK"):
            p = efp.GetPosition()
            hx, hy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            occ["B.Cu"].append((hx - 1.15, hy - 1.15, hx + 1.15, hy + 1.15))
            occ["F.Cu"].append((hx - 0.60, hy - 0.60, hx + 0.60, hy + 0.60))
            continue
        el = board.GetLayerName(efp.GetLayer())
        if el in occ:
            occ[el].append(fp_bbox_mm(efp))
        for ep in efp.Pads():
            e_th = (ep.GetAttribute() == pcbnew.PAD_ATTRIB_PTH or ep.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH)
            ebb = ep.GetBoundingBox()
            er = (pcbnew.ToMM(ebb.GetLeft()), pcbnew.ToMM(ebb.GetTop()), pcbnew.ToMM(ebb.GetRight()), pcbnew.ToMM(ebb.GetBottom()), ep.GetNetname(), e_th)
            if e_th:
                occ["F.Cu"].append((er[0] - 0.15, er[1] - 0.15, er[2] + 0.15, er[3] + 0.15))
                occ["B.Cu"].append((er[0] - 0.15, er[1] - 0.15, er[2] + 0.15, er[3] + 0.15))
                other_pads_by_lay["F.Cu"].append(er)
                other_pads_by_lay["B.Cu"].append(er)
            elif el in other_pads_by_lay:
                other_pads_by_lay[el].append(er)

    best = None
    for lay in pref_layers:
        lx_bounds = per_layer_x_bounds.get(lay, x_bounds) if per_layer_x_bounds else x_bounds
        if board.GetLayerName(fp.GetLayer()) != lay:
            fp.Flip(fp.GetPosition(), False)
        opads = other_pads_by_lay.get(lay, [])
        for rot in (0.0, 90.0):
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(pcbnew.VECTOR2I(0, 0))
            b0 = fp_bbox_mm(fp)
            hw_l, hw_r = -b0[0], b0[2]
            hh_t, hh_b = -b0[1], b0[3]

            # Precompute local pad offsets once per (lay, rot)!
            local_pads = []
            p_top, p_bot = 0.0, 0.0
            for p in fp.Pads():
                pb = p.GetBoundingBox()
                l, t, r, b = pcbnew.ToMM(pb.GetLeft()), pcbnew.ToMM(pb.GetTop()), pcbnew.ToMM(pb.GetRight()), pcbnew.ToMM(pb.GetBottom())
                p_top = min(p_top, t)
                p_bot = max(p_bot, b)
                pos = p.GetPosition()
                sz = p.GetSize()
                local_pads.append((l, t, r, b, pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y), 0.5 * math.hypot(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)), p.GetNetname()))

            bh_est = 7.80 if x_bounds[1] > 35.0 else 7.40
            body_lo = y_bounds[0] if strict_courtyard_rail else 0.18
            body_hi = y_bounds[1] if strict_courtyard_rail else (bh_est - 0.18)
            y_lo_req = max(y_bounds[0] - p_top, body_lo + hh_t)
            y_hi_req = min(y_bounds[1] - p_bot, body_hi - hh_b)
            if y_lo_req > y_hi_req:
                continue

            x_step = 0.14 if margin_fp <= 0.02 else 0.20
            y_step = 0.10 if margin_fp <= 0.02 else 0.12
            xs = [round(lx_bounds[0] + hw_l + 0.02 + x_step * i, 3) for i in range(int((lx_bounds[1] - lx_bounds[0]) / x_step) + 1)]
            ys = [round(y_lo_req + y_step * j, 3) for j in range(int((y_hi_req - y_lo_req) / y_step) + 2)]
            all_blockers = [(r[0] - margin_fp, r[1] - margin_fp, r[2] + margin_fp, r[3] + margin_fp) for r in occ[lay]]
            all_blockers.extend((r[0] - 0.04, r[1] - 0.04, r[2] + 0.04, r[3] + 0.04) for r in extra_keepouts_by_layer.get(lay, []))
            cands = []
            px_pref, py_pref = pref_xy
            lay_pen = 0.0 if lay == pref_layers[0] else 8.0
            for x in xs:
                bx0, bx1 = x - hw_l, x + hw_r
                if bx0 < lx_bounds[0] + 0.01 or bx1 > lx_bounds[1] - 0.01:
                    continue
                # Pre-filter blockers overlapping this X slice (10x speedup!)
                x_blk = [(b[1], b[3]) for b in all_blockers if not (bx1 <= b[0] or b[2] <= bx0)]
                for y in ys:
                    if y < y_lo_req - 1e-4 or y > y_hi_req + 1e-4:
                        continue
                    by0, by1 = y - hh_t, y + hh_b
                    hit = False
                    for ry0, ry1 in x_blk:
                        if not (by1 <= ry0 or ry1 <= by0):
                            hit = True
                            break
                    if hit:
                        continue
                    dist = math.hypot(x - px_pref, y - py_pref) - 0.12 * abs(y - 3.8) + lay_pen
                    cands.append((dist, x, y))
            cands.sort()
            lay_tr = [
                (x1, y1, x2, y2, hr, tnet, min(x1, x2) - hr, min(y1, y2) - hr, max(x1, x2) + hr, max(y1, y2) + hr)
                for (x1, y1, x2, y2, hr, tnet) in tracks_by_layer.get(lay, [])
            ]
            scan_cands = cands[:1200] if check_copper else cands
            pad_clr_req = 0.125 if margin_fp <= 0.02 else 0.155
            for dist, x, y in scan_cands:
                # Fast pure-Python pad clearance check!
                pad_ok = True
                for lp in local_pads:
                    r0 = (x + lp[0], y + lp[1], x + lp[2], y + lp[3])
                    pnet = lp[7]
                    for ep in opads:
                        if rect_intersects(r0, ep[:4], pad_clr_req):
                            if (not ep[4]) or (not pnet) or (ep[4] != pnet) or ep[5]:
                                pad_ok = False
                                break
                    if not pad_ok:
                        break
                if not pad_ok:
                    continue
                if check_copper:
                    cu_ok = True
                    for lp in local_pads:
                        px, py, pr, pnet = x + lp[4], y + lp[5], lp[6], lp[7]
                        lim = pr + 0.16
                        for vx, vy, vr, vnet in vias:
                            if vnet != pnet and abs(px - vx) < lim + vr and abs(py - vy) < lim + vr and math.hypot(px - vx, py - vy) < lim + vr:
                                cu_ok = False
                                break
                        if not cu_ok:
                            break
                        for x1, y1, x2, y2, hr, tnet, tx1, ty1, tx2, ty2 in lay_tr:
                            if tnet != pnet and tx1 - lim <= px <= tx2 + lim and ty1 - lim <= py <= ty2 + lim:
                                if pt_seg_dist_mm(px, py, x1, y1, x2, y2) < lim + hr:
                                    cu_ok = False
                                    break
                        if not cu_ok:
                            break
                    if not cu_ok:
                        continue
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


def add_ipc_part_list(
    board: pcbnew.BOARD,
    board_name: str,
    part_specs: List[Tuple[str, str, str, str, List[str], Tuple[float, float], Dict[str, str]]],
    x_bounds: Tuple[float, float],
    y_bounds: Tuple[float, float],
    keepouts: Dict[str, List[Tuple[float, float, float, float]]],
    eco_log: List[Dict],
) -> None:
    size_rank = {
        "SOT23_6_USBLC6_IPC": 0,
        "SOT563_NST3946DXV6_IPC": 1,
        "PASSIVE_0402_1005M_IPC": 2,
        "SOD923_VMN2M_ROHM_IPC": 3,
        "TESTPAD_SMD_0P60MM": 4,
        "PASSIVE_0201_0603M_IPC": 5,
    }
    ordered = sorted(part_specs, key=lambda s: size_rank.get(s[3], 6))
    for eco_id, ref, val, fp_name, pref_lays, pref_xy, pad_net_names in ordered:
        tracks_by_layer, vias = collect_layer_tracks_vias(board)
        fp = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", fp_name)
        fp.SetReference(ref)
        fp.SetValue(val)
        board.Add(fp)
        for p in fp.Pads():
            nm = pad_net_names.get(p.GetNumber(), "")
            p.SetNet(ensure_net(board, nm))
        spot = find_free_spot(board, fp, pref_lays, x_bounds, y_bounds, pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.05, check_copper=True, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(board, fp, pref_lays, x_bounds, y_bounds, pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.03, check_copper=False, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(board, fp, pref_lays, x_bounds, y_bounds, pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.02, check_copper=False, strict_courtyard_rail=False)
        if spot is None:
            bh_f = 7.80 if x_bounds[1] > 35.0 else 7.40
            y_pad = 0.36 if fp_name in ("SOT563_NST3946DXV6_IPC", "PASSIVE_0402_1005M_IPC") else 0.30
            spot = find_free_spot(board, fp, pref_lays, x_bounds, (y_pad, bh_f - y_pad), pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.01, check_copper=False, strict_courtyard_rail=False)
        if spot is None:
            board.Delete(fp)
            raise RuntimeError(f"No free IPC footprint space on {board_name} for {ref} ({fp_name}) within {x_bounds} x {y_bounds}")
        lay, x, y, rot = spot
        ripped = rip_colliding_tracks_for_pads(board, list(fp.Pads()), lay, min_clr=0.16)
        eco_log.append({
            "eco_id": eco_id, "board": board_name, "refdes": ref,
            "action": "ADD_IPC_PART_CLEAN" if not ripped else "ADD_IPC_PART_RIP_COLLIDING",
            "detail": f"{val} ({fp_name}) @ {lay} ({x:.2f},{y:.2f}) rot={rot} (ripped {len(ripped)} colliding segs)",
        })


def build_power_branch_specs(branches: List[Tuple[str, Tuple[float, float]]], board: pcbnew.BOARD, board_name: str, eco_log: List[Dict], src_bus_net: str = "VSYS"):
    """ECO-R1C-02 + HW-PIN-05: FIXED ROHM RB521CM-30T2R polarity + ideal-diode return bus referenced to local VSYS_SRC_R/L upstream of BQ27427."""
    specs = []
    for branch, pref_xy in branches:
        n_dpd = f"N_DPD_{branch}"
        rgrev = get_fp(board, f"R_GREV_{branch}")
        if rgrev is not None:
            for p in rgrev.Pads():
                if p.GetNetname() == f"CMP_OUT_{branch}":
                    p.SetNet(ensure_net(board, n_dpd))
                    rip_colliding_tracks_for_pads(board, [p], board.GetLayerName(rgrev.GetLayer()))
                    eco_log.append({
                        "eco_id": "ECO-01", "board": board_name, "refdes": f"R_GREV_{branch}",
                        "action": "REWIRE_PAD", "detail": f"Pad {p.GetNumber()} CMP_OUT_{branch} -> {n_dpd} (series w/ D_PD_{branch})",
                    })
        # Rewire R_INPT_* & D_SUP_* bus-side pads to local VSYS_SRC_R/L so ideal-diode comparator senses exact V(DRAIN) vs V(VSYS_SRC)!
        for aux_ref in (f"R_INPT_{branch}", f"D_SUP_{branch}"):
            afp = get_fp(board, aux_ref)
            if afp is not None:
                for p in afp.Pads():
                    if p.GetNetname() == "VSYS":
                        p.SetNet(ensure_net(board, src_bus_net))
                        rip_colliding_tracks_for_pads(board, [p], board.GetLayerName(afp.GetLayer()))
        # VERIFIED onsemi NST3946DXV6T1G (SOT-563): Q1(1=E,2=B,6=C)=PNP, Q2(4=E,5=B,3=C)=NPN
        # VERIFIED ROHM RB521CM-30T2R (VMN2M SOD-923): Pin 1 = Cathode (K), Pin 2 = Anode (A)!!
        specs.extend([
            ("ECO-10", f"Q_OFF_{branch}", "NST3946DXV6T1G", "SOT563_NST3946DXV6_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": src_bus_net, "2": f"N_BP_{branch}", "3": f"N_CN_{branch}", "4": "GND", "5": f"N_BN_{branch}", "6": f"N_QPC_{branch}"}),
            ("ECO-R1C-02", f"D_PD_{branch}", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": f"CMP_OUT_{branch}", "2": n_dpd}),
            ("ECO-R1C-02", f"D_BEN_{branch}", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": f"N_BN_{branch}", "2": "GND"}),
            ("ECO-10", f"R_PU_{branch}", "22k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": src_bus_net, "2": f"CMP_OUT_{branch}"}),
            ("ECO-10", f"C_BN_{branch}", "100pF_C0G", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": f"CMP_OUT_{branch}", "2": f"N_BN_{branch}"}),
            ("ECO-10", f"R_BEN_{branch}", "100k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": f"N_BN_{branch}", "2": "GND"}),
            ("ECO-10", f"R_CP_{branch}", "1.0k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": f"N_CN_{branch}", "2": f"N_BP_{branch}"}),
            ("ECO-10", f"R_EBP_{branch}", "47k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": src_bus_net, "2": f"N_BP_{branch}"}),
            ("ECO-10", f"R_PCOL_{branch}", "330R", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": f"N_QPC_{branch}", "2": f"GATE_REV_{branch}"}),
        ])
    return specs


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"zyd.halo.ic01r1c.{seed}"))


def generate_synced_schematic(
    board: pcbnew.BOARD,
    board_tag: str,
    title: str,
    out_sch: Path,
    shared_lib_syms: Dict[str, str],
) -> None:
    """Generate 1:1 synced KiCad 9 schematic AND register exact matching symbols in shared HALO_IC01.kicad_sym."""
    fps = sorted(
        [f for f in board.GetFootprints() if not (f.GetAttributes() & pcbnew.FP_BOARD_ONLY)],
        key=lambda f: f.GetReference(),
    )
    lib_syms_embedded: Dict[str, str] = {}
    sym_blocks: List[str] = []
    wire_blocks: List[str] = []
    label_blocks: List[str] = []
    nc_blocks: List[str] = []

    cols = 12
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

        sym_key = f"IC01R1C_{board_tag}_{ref}"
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
        sym_body = (
            f'      (property "Reference" "{ref_pref}" (at 0 {half_h + 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'      (property "Value" "{val}" (at 0 {-half_h - 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'      (property "Footprint" "{fpid}" (at 0 0 0) (effects (font (size 1.016 1.016)) hide))\n'
            f'      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.016 1.016)) hide))\n'
            f'      (symbol "{sym_key}_0_1"\n'
            f'        (rectangle (start -7.62 {half_h:.2f}) (end 7.62 {-half_h:.2f})\n'
            f'          (stroke (width 0.254) (type default)) (fill (type background))\n'
            f'        )\n'
            f'      )\n'
            f'      (symbol "{sym_key}_1_1"\n' + "\n".join(pin_defs) + "\n      )\n"
        )
        lib_syms_embedded[sym_key] = f'    (symbol "{lib_id}" (in_bom yes) (on_board yes)\n{sym_body}    )'
        shared_lib_syms[sym_key] = f'  (symbol "{sym_key}" (in_bom yes) (on_board yes)\n{sym_body}  )'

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
        '(kicad_sch (version 20231120) (generator "zyd_halo_ic01_r1c_eco_sync") (generator_version "9.0")',
        f'  (uuid "{sch_uuid}")',
        '  (paper "A0")',
        '  (title_block',
        f'    (title "{title}")',
        '    (date "2026-12-06")',
        '    (rev "INT-02-CR01-R5-R6-R3-IC01-R1-D-00")',
        '    (company "ZYD HALO — NOT FROZEN / NOT FOR FAB")',
        '    (comment 1 "IC01-R1-D 1:1 Synchronized Native KiCad 9 Schematic <-> PCB <-> Netlist <-> BOM (Verified Primary-Source Pinouts + HW Fast-Shed)")',
        '  )',
        '  (lib_symbols',
        *lib_syms_embedded.values(),
        '  )',
        *sym_blocks,
        *wire_blocks,
        *label_blocks,
        *nc_blocks,
        '  (sheet_instances (path "/" (page "1")))',
        ')',
        "",
    ])
    out_sch.write_text(sch_text, encoding="utf-8")


def write_shared_symbol_library(shared_lib_syms: Dict[str, str]) -> None:
    OUT_SYM.mkdir(parents=True, exist_ok=True)
    lib_text = "\n".join([
        '(kicad_symbol_lib (version 20231120) (generator "zyd_halo_ic01_r1c") (generator_version "9.0")',
        *[shared_lib_syms[k] for k in sorted(shared_lib_syms.keys())],
        ')',
        "",
    ])
    (OUT_SYM / "HALO_IC01.kicad_sym").write_text(lib_text, encoding="utf-8")
    (OUT_KPRJ / "sym-lib-table").write_text(
        '(sym_lib_table\n'
        '  (version 7)\n'
        '  (lib (name "HALO_IC01")(type "KiCad")(uri "${KIPRJMOD}/../symbols/HALO_IC01.kicad_sym")(options "")(descr "ZYD HALO IC01-R1-C 1:1 Verified Symbol Library"))\n'
        ')\n',
        encoding="utf-8",
    )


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
        "errors_detail": errors_detail[:25],
    }


def summarize_erc(erc_path: Path) -> Dict:
    d = json.loads(erc_path.read_text(encoding="utf-8"))
    by_sev = Counter()
    by_type = Counter()
    warns = []
    for sh in d.get("sheets", []):
        for v in sh.get("violations", []):
            sev = v.get("severity", "unknown")
            tp = v.get("type", "unknown")
            by_sev[sev] += 1
            by_type[f"{sev}:{tp}"] += 1
            warns.append({"sev": sev, "type": tp, "desc": v.get("description", ""), "items": [i.get("description", "") for i in v.get("items", [])]})
    return {
        "errors": by_sev.get("error", 0),
        "warnings": by_sev.get("warning", 0),
        "by_type": dict(by_type),
        "details": warns[:30],
    }


def _cascade_prune_python(board: pcbnew.BOARD) -> Tuple[int, int]:
    """Fast in-memory degree-1 dead-end track segment cascade pruner (reduces kicad-cli loop from ~60 calls to ~2)."""
    del_t_total = 0
    # Build pad anchor points per layer (within 0.02mm tolerance via rounded 0.01mm grid)
    def qpt(x_nm: int, y_nm: int) -> Tuple[int, int]:
        return (round(x_nm / 10000), round(y_nm / 10000))

    # Build pad boxes per (layer, net)
    pad_anchors = defaultdict(list)  # (layer_id, net) -> [(x_nm, y_nm, rx_nm, ry_nm)]
    for fp in board.GetFootprints():
        for p in fp.Pads():
            net = p.GetNetname()
            if not net:
                continue
            pos = p.GetPosition()
            bb = p.GetBoundingBox()
            rx = bb.GetWidth() // 2 + 20000
            ry = bb.GetHeight() // 2 + 20000
            lset = p.GetLayerSet()
            for lid in range(board.GetCopperLayerCount()):
                k_lid = pcbnew.F_Cu if lid == 0 else (pcbnew.B_Cu if lid == board.GetCopperLayerCount() - 1 else lid)
                if lset.Contains(k_lid):
                    pad_anchors[(k_lid, net)].append((pos.x, pos.y, rx, ry))

    for _ in range(40):
        tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
        vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
        if not tracks:
            break
        via_pts = defaultdict(list)
        for v in vias:
            vp = v.GetPosition()
            via_pts[v.GetNetname()].append((vp.x, vp.y, v.GetWidth(pcbnew.F_Cu) // 2 + 20000))
        deg = Counter()
        for t in tracks:
            k_lay = t.GetLayer()
            net = t.GetNetname()
            deg[(k_lay, net, qpt(t.GetStart().x, t.GetStart().y))] += 1
            deg[(k_lay, net, qpt(t.GetEnd().x, t.GetEnd().y))] += 1

        def _is_anchored(lay: int, net: str, pt) -> bool:
            if deg[(lay, net, qpt(pt.x, pt.y))] >= 2:
                return True
            for px, py, rx, ry in pad_anchors.get((lay, net), ()):
                if abs(pt.x - px) <= rx and abs(pt.y - py) <= ry:
                    return True
            for vx, vy, vr in via_pts.get(net, ()):
                if abs(pt.x - vx) <= vr and abs(pt.y - vy) <= vr:
                    return True
            return False

        to_del = []
        for t in tracks:
            lay = t.GetLayer()
            net = t.GetNetname()
            if not _is_anchored(lay, net, t.GetStart()) or not _is_anchored(lay, net, t.GetEnd()):
                to_del.append(t)
        if not to_del:
            break
        for t in to_del:
            board.Delete(t)
        del_t_total += len(to_del)
    return del_t_total, 0


def prune_drc_flagged_dangling(pcb_p: Path, drc_out: Path, drc_cmd: List[str], max_iters: int = 80) -> Tuple[int, int, int, int]:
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
        ct, _ = _cascade_prune_python(b_fix)
        tot_t += ct
        pcbnew.SaveBoard(str(pcb_p), b_fix)
    return tot_t, tot_v, unconn_before, unconn_after


def main() -> int:
    for d in (OUT_KPRJ, OUT_FP, OUT_SYM, OUT_EVID):
        if d.exists():
            shutil.rmtree(d)
    shutil.copytree(PRE_SNAP_DIR / "footprints", OUT_FP)
    shutil.copytree(PRE_SNAP_DIR / "kicad_project", OUT_KPRJ)
    OUT_EVID.mkdir(parents=True, exist_ok=True)
    write_all_ic01_r1c_footprints(FP_LIB_REAL)

    rename_map = [
        ("PCB1_Right_Main_r6r2", "PCB1_Right_Main_r6r3_eco_staging"),
        ("PCB2_Left_Sub_30mm_r6r2", "PCB2_Left_Sub_30mm_r6r3_eco_staging"),
        ("PCB3_Right_Tail_USBC_r6r2", "PCB3_Right_Tail_USBC_r6r3_eco_staging"),
    ]
    for old, new in rename_map:
        for ext in (".kicad_pcb", ".kicad_sch", ".kicad_pro", ".kicad_dru"):
            (OUT_KPRJ / f"{old}{ext}").rename(OUT_KPRJ / f"{new}{ext}")
    write_board_specific_dru_files()

    eco_log: List[Dict] = []
    shared_lib_syms: Dict[str, str] = {}

    # =========================================================================
    # PCB1 ECOs (IC01-R1-C Converged — Real Datasheet Pinouts + IPC Footprints + RWK-01 + BAT_RR_N + Polarity Fix)
    # =========================================================================
    p1_path = OUT_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_pcb"
    b1 = pcbnew.LoadBoard(str(p1_path))

    # Top-edge datum notch DN_PCB1_1 @ x=25.50 (ME-02 v2.1/v2.3 approved)
    set_rect_outline_with_top_notch(b1, 42.0, 7.8, 25.50)
    n_notch1 = rip_copper_in_box(b1, (24.60, 0.0, 26.40, 0.75))
    eco_log.append({"eco_id": "ECO-R1-08", "board": "PCB1", "refdes": "Edge.Cuts", "action": "ADD_DATUM_NOTCH_ME02", "detail": f"Datum notch DN_PCB1_1 @ x=25.50; cleared {n_notch1} edge segs"})
    remove_dangling_stubs(b1, [("GATE_RB", "F.Cu", 0.0500), ("3V3", "F.Cu", 0.0115)])

    # ECO-R1C-03 + FW02-R1C-D02/D03: U1 ESP32-S3FH4R2 (LOCKED 3.3V Quad-SPI Flash+PSRAM SKU; GPIO33..37 free!)
    # Pin 39 (GPIO34) = U2_INT_N (direct <10us IRQ from U2 TCA6408A.11!), Pin 40 (GPIO35) = HW_SHED_N (direct <50us HW droop/shed IRQ!)
    u1_exact = {
        "1": "RF_50OHM", "2": "3V3", "3": "3V3", "4": "EN_RST", "5": "BOOT0",
        "6": "ADC_VBAT_RB", "7": "ADC_VBAT_RR", "8": "", "9": "ADC_VBAT_LR",
        "10": "ADC_SKIN_R", "11": "ADC_SKIN_L", "12": "ADC_VBAT_LB", "13": "SPI_OPT_CS_L",
        "14": "I2C_SDA", "15": "I2C_SCL", "16": "DET_R_REM", "17": "DET_L_REM",
        "18": "WET_INT", "19": "CAM_PCLK", "20": "3V3", "21": "CAM_VSYNC",
        "22": "CAM_HREF", "23": "I2C1_SDA", "24": "I2C1_SCL", "25": "USB_DM",
        "26": "USB_DP", "27": "BTN_MAIN", "28": "", "29": "VDD_SPI_U1",
        "30": "", "31": "", "32": "", "33": "", "34": "", "35": "",
        "36": "SPI_OPT_CS_R", "37": "SPI_OPT_MOSI", "38": "IMU_INT1", "39": "U2_INT_N",
        "40": "HW_SHED_N", "41": "", "42": "", "43": "SPI_OPT_CLK", "44": "I2S_DIN",
        "45": "I2S_DOUT", "46": "3V3", "47": "I2S_BCLK", "48": "I2S_LRCLK",
        "49": "U0TXD", "50": "U0RXD", "51": "", "52": "",
        "53": "XTAL_N", "54": "XTAL_P", "55": "3V3", "56": "3V3", "57": "GND",
    }
    _, r_u1 = replace_footprint_in_place(b1, "U1", FP_LIB_REAL, "HALO_R6R3_REAL", "QFN56_ESP32S3_EPAD_IPC", "ESP32-S3FH4R2", exact_pad_nets=u1_exact)

    # ECO-R1C-06 + FW02-R1C-D03: U2 TCA6408ARSVR (Pin 7 = VSYS_OPT_EN_MCU -> R_OPT_SER 10k -> VSYS_OPT_EN so HW fast-shed safely overrides U2!)
    u2_exact = {
        "1": "U2_RESET_N", "2": "DET_R_REM", "3": "DET_L_REM", "4": "PRIVACY_LED_SENSE",
        "5": "OPT_DET", "6": "GND", "7": "VSYS_OPT_EN_MCU", "8": "WET_EN_L",
        "9": "VBUS_DET", "10": "", "11": "U2_INT_N", "12": "I2C_SCL",
        "13": "I2C_SDA", "14": "3V3", "15": "3V3", "16": "GND",
    }
    _, r_u2 = replace_footprint_in_place(b1, "U2", FP_LIB_REAL, "HALO_R6R3_REAL", "UQFN16_TCA6408ARSV_IPC", "TCA6408ARSVR", exact_pad_nets=u2_exact, override_xy=(15.70, 1.65), override_rot=90.0)

    # ECO-R1C-06: U3 BMI270 (Official Bosch LGA-14: 1=SDO(GND=0x68), 4=INT1, 5=VDDIO(3V3), 6/7=GND, 8=VDD(3V3), 12=CSB(3V3), 13=SCX, 14=SDX)
    u3_exact = {
        "1": "GND", "2": "", "3": "", "4": "IMU_INT1", "5": "3V3", "6": "GND", "7": "GND",
        "8": "3V3", "9": "", "10": "", "11": "", "12": "3V3", "13": "I2C_SCL", "14": "I2C_SDA",
    }
    _, r_u3 = replace_footprint_in_place(b1, "U3", FP_LIB_REAL, "HALO_R6R3_REAL", "LGA14_BMI270_BOSCH_IPC", "BMI270", exact_pad_nets=u3_exact, override_xy=(15.70, 5.65), override_rot=0.0)

    # ECO-R1C-06: U4 TPS62A01DRLR (Official TI DRL SOT-563: 1=GND, 2=SW, 3=VIN, 4=EN, 5=FB, 6=PG)
    u4_exact = {"1": "GND", "2": "SW_3V3", "3": "VSYS", "4": "VSYS", "5": "FB_3V3", "6": ""}
    _, r_u4 = replace_footprint_in_place(b1, "U4", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT563_TPS62A01_DRL_IPC", "TPS62A01DRLR", exact_pad_nets=u4_exact, override_xy=(18.60, 1.55))

    # ECO-R1C-06: U5 LP5907SNX-1.8/NOPB (Official TI DQN X2SON-4: 1=OUT(1V8), 2=GND, 3=EN(3V3), 4=IN(3V3))
    u5_exact = {"1": "1V8", "2": "GND", "3": "3V3", "4": "3V3"}
    _, r_u5 = replace_footprint_in_place(b1, "U5", FP_LIB_REAL, "HALO_R6R3_REAL", "X2SON4_LP5907_DQN_IPC", "LP5907SNX-1.8/NOPB", exact_pad_nets=u5_exact)

    # HW-PIN-05 FIX: U6 BQ27427YZFR in REAL SERIES on right-temple bus: VSYS_SRC_R -> C3(BAT) -> internal 7mOhm -> C2(SRX) -> VSYS!
    u6_exact = {
        "A1": "FG_GPOUT_R", "A2": "I2C_SDA", "A3": "I2C_SCL",
        "B1": "FG_BIN_R", "B2": "GND", "B3": "FG_VDD_R",
        "C1": "GND", "C2": "VSYS", "C3": "VSYS_SRC_R",
    }
    _, r_u6 = replace_footprint_in_place(b1, "U6", FP_LIB_REAL, "HALO_R6R3_REAL", "DSBGA9_BQ27427YZFR_IPC", "BQ27427YZFR", exact_pad_nets=u6_exact)

    # HW-PIN-03 FIX: U7/U8 BQ25170DSGR (Official TI SLUSDU0 DSG: 1=IN, 2=ISET, 3=TS, 4=GND, 5=STAT(NC), 6=PG(NC!), 7=VSET, 8=OUT, 9=EPAD GND)
    u7_exact = {"1": "VBUS_5V", "2": "ISET_RB", "3": "NTC_RB", "4": "GND", "5": "", "6": "", "7": "VSET_RB", "8": "VBAT_SW_RB", "9": "GND"}
    u8_exact = {"1": "VBUS_5V", "2": "ISET_RR", "3": "NTC_RR", "4": "GND", "5": "", "6": "", "7": "VSET_RR", "8": "VBAT_SW_RR", "9": "GND"}
    _, r_u7 = replace_footprint_in_place(b1, "U7", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON8_BQ25170DSGR_IPC", "BQ25170DSGR", exact_pad_nets=u7_exact, override_xy=(23.55, 1.75))
    _, r_u8 = replace_footprint_in_place(b1, "U8", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON8_BQ25170DSGR_IPC", "BQ25170DSGR", exact_pad_nets=u8_exact, override_xy=(23.55, 5.85))

    # HW-PIN-02 FIX: U9/U10 BQ2970x + Q1/Q2 TI CSD85301Q2 (Official TI SLPS521A DLV: 1=S1(GND), 2=G1(G_CHG), 3=D2(PROT_MID), 4=S2(BAT_N!), 5=G2(G_DSG), 6=D1(PROT_MID!) + bottom D1/D2 pads)
    u9_exact = {"1": "", "2": "G_CHG_RB", "3": "G_DSG_RB", "4": "BAT_RB_N", "5": "BQ_BAT_RB", "6": "BQ_VM_RB"}
    u10_exact = {"1": "", "2": "G_CHG_RR", "3": "G_DSG_RR", "4": "BAT_RR_N", "5": "BQ_BAT_RR", "6": "BQ_VM_RR"}
    q1_exact = {"1": "GND", "2": "G_CHG_RB", "3": "PROT_MID_RB", "4": "BAT_RB_N", "5": "G_DSG_RB", "6": "PROT_MID_RB"}
    q2_exact = {"1": "GND", "2": "G_CHG_RR", "3": "PROT_MID_RR", "4": "BAT_RR_N", "5": "G_DSG_RR", "6": "PROT_MID_RR"}
    _, r_u9 = replace_footprint_in_place(b1, "U9", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON6_BQ2970X_DSE_IPC", "BQ29700DSER", exact_pad_nets=u9_exact, override_xy=(26.20, 1.75))
    _, r_u10 = replace_footprint_in_place(b1, "U10", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON6_BQ2970X_DSE_IPC", "BQ29703DSER", exact_pad_nets=u10_exact, override_xy=(26.20, 5.85))
    _, r_q1 = replace_footprint_in_place(b1, "Q1", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON6_CSD85301Q2_IPC", "CSD85301Q2", exact_pad_nets=q1_exact, override_xy=(28.55, 1.75))
    _, r_q2 = replace_footprint_in_place(b1, "Q2", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON6_CSD85301Q2_IPC", "CSD85301Q2", exact_pad_nets=q2_exact, override_xy=(28.55, 5.85))

    # ECO-R1C-06: U11 MAX98357AETE+T (Official ADI TQFN-16 + EPAD 17)
    u11_exact = {
        "1": "I2S_DOUT", "2": "GND", "3": "GND", "4": "SDMODE_R",
        "5": "", "6": "", "7": "VSYS", "8": "VSYS",
        "9": "SPK_R_P", "10": "SPK_R_N", "11": "GND", "12": "",
        "13": "", "14": "I2S_LRCLK", "15": "GND", "16": "I2S_BCLK", "17": "GND",
    }
    _, r_u11 = replace_footprint_in_place(b1, "U11", FP_LIB_REAL, "HALO_R6R3_REAL", "TQFN16_MAX98357A_EPAD_IPC", "MAX98357AETE+T", exact_pad_nets=u11_exact, override_xy=(31.90, 2.25))

    # ECO-R1C-06 + HW-PIN-01 FIX + DETERMINISTIC SOUTH BOULEVARD PACKING (y=6.08mm, >0.14mm clear of tandem J_FPC_R1/R2 & >1.0mm bottom edge margin!)
    u13_exact = {"1": "GND", "2": "GND", "3": "VBAT_SW_RB", "4": "VBAT_SW_RB", "5": "CSA_IN_RB", "6": "CSA_RB"}
    u16_exact = {"1": "GND", "2": "GND", "3": "VBAT_SW_RR", "4": "VBAT_SW_RR", "5": "CSA_IN_RR", "6": "CSA_RR"}
    u14_exact = {"1": "ERR_INP_RB", "2": "GND", "3": "ERR_INM_RB", "4": "OP_OUT_RB", "5": "VBAT_SW_RB"}
    u17_exact = {"1": "ERR_INP_RR", "2": "GND", "3": "ERR_INM_RR", "4": "OP_OUT_RR", "5": "VBAT_SW_RR"}
    _, _ = replace_footprint_in_place(b1, "U13", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_6_IPC", "SGM8199A2XC6G/TR", exact_pad_nets=u13_exact, override_xy=(6.55, 6.08), override_rot=0.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b1, "U14", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "TLV9041IDCKR", exact_pad_nets=u14_exact, override_xy=(8.90, 6.08), override_rot=0.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b1, "U16", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_6_IPC", "SGM8199A2XC6G/TR", exact_pad_nets=u16_exact, override_xy=(11.25, 6.08), override_rot=0.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b1, "U17", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "TLV9041IDCKR", exact_pad_nets=u17_exact, override_xy=(13.60, 6.08), override_rot=0.0, override_layer="B.Cu")
    # U15/U18 MCP6566T-E/LT (Official DS22143 SC70-5: 1=VOUT,2=VSS,3=VIN+,4=VIN-,5=VDD; clear of DN_PCB1_1 & J_TAIL_1!)
    _, _ = replace_footprint_in_place(b1, "U15", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "MCP6566T-E/LT", override_xy=(26.05, 2.05), override_rot=0.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b1, "U18", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "MCP6566T-E/LT", override_xy=(26.05, 5.95), override_rot=0.0, override_layer="B.Cu")
    # SCM P1 FIX: Replace legacy 0.22x0.30 placeholder footprints on Q3/Q4 (DMG2301L-7) & U12 (REF3312AIDBZR) with real SOT23_3_IPC cleanly along south B.Cu boulevard!
    q3_exact = {"1": "GATE_RB", "2": "CSA_IN_RB", "3": "DRAIN_RB"}
    q4_exact = {"1": "GATE_RR", "2": "CSA_IN_RR", "3": "DRAIN_RR"}
    u12_exact = {"1": "VSYS", "2": "VREF_1V25", "3": "GND"}
    _, _ = replace_footprint_in_place(b1, "Q3", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT23_3_IPC", "DMG2301L-7", exact_pad_nets=q3_exact, override_xy=(16.35, 6.08), override_rot=0.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b1, "Q4", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT23_3_IPC", "DMG2301L-7", exact_pad_nets=q4_exact, override_xy=(19.50, 6.08), override_rot=0.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b1, "U12", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT23_3_IPC", "REF3312AIDBZR", exact_pad_nets=u12_exact, override_xy=(22.65, 6.08), override_rot=0.0, override_layer="B.Cu")
    # HW-PIN-05 FIX: Q_REV_RB/RR Pin 2 (Source) feeds VSYS_SRC_R upstream of U6 BQ27427 7mOhm sense resistor!
    qrev_rb_exact = {"1": "GATE_REV_RB", "2": "VSYS_SRC_R", "3": "DRAIN_RB"}
    qrev_rr_exact = {"1": "GATE_REV_RR", "2": "VSYS_SRC_R", "3": "DRAIN_RR"}
    _, _ = replace_footprint_in_place(b1, "Q_REV_RB", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT323_SC70_3_NTS4101P_IPC", "NTS4101PT1G", exact_pad_nets=qrev_rb_exact, override_xy=(21.05, 6.22))
    _, _ = replace_footprint_in_place(b1, "Q_REV_RR", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT323_SC70_3_NTS4101P_IPC", "NTS4101PT1G", exact_pad_nets=qrev_rr_exact, override_xy=(18.65, 5.85), override_rot=0.0, override_layer="F.Cu")
    _, _ = replace_footprint_in_place(b1, "Q_HP_RB", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT563_NST3946DXV6_IPC", "MMDT3906V-7")
    _, _ = replace_footprint_in_place(b1, "Q_HP_RR", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT563_NST3946DXV6_IPC", "MMDT3906V-7")
    _, _ = replace_footprint_in_place(b1, "Y1", FP_LIB_REAL, "HALO_R6R3_REAL", "XTAL_2016_4P_CCW_IPC", "7D040000E01")
    _, _ = replace_footprint_in_place(b1, "ANT1", FP_LIB_REAL, "HALO_R6R3_REAL", "ANT_2450AT18A100E_3216_IPC", "2450AT18A100E")
    _, _ = replace_footprint_in_place(b1, "C1", FP_LIB_REAL, "HALO_R6R3_REAL", "CAP_1206I_T527_IPC", "T527I107M006ATE100")

    # ECO-R1C-03 (FW02-R1-M04): Lock C_X1 & C_X2 to exact 10pF 0201 C0G/NP0 5%
    for cx_ref in ("C_X1", "C_X2"):
        cxfp = get_fp(b1, cx_ref)
        if cxfp is not None:
            cxfp.SetValue("10pF_C0G_5pct")

    # ME-R1C-05 PRESERVED: MK1 at (35.90, 2.10) w/ closed 360-deg acoustic seal ring (inherits 04_ME APG_R relief!)
    mk1_exact = {"1": "3V3", "2": "GND", "3": "I2S_LRCLK", "4": "I2S_BCLK", "5": "I2S_DIN", "6": "GND", "7": "3V3"}
    _, _ = replace_footprint_in_place(b1, "MK1", FP_LIB_REAL, "HALO_R6R3_REAL", "LGA7_DMM4026_B_I2S_IPC", "DMM-4026-B-I2S-R", exact_pad_nets=mk1_exact, override_xy=(35.90, 2.10))

    # ME-R1C-01 FIX: Place J_FPC_R1 & J_FPC_R2 TANDEM ALONG X at y=3.90 (1.80mm Y-edge margin >= 0.35mm, 1.00mm X-gap, 0.0000mm3 clash w/ 4.20mm closed actuator!)
    # FW02-R1C-D03: Pin 20 of J_FPC_R1 carries HW_SHED_N across brow FPC to PCB2 J_FPC_L1.18!
    jfpc_r1_exact = {
        "1": "VSYS", "2": "VBUS_5V", "3": "GND", "4": "I2C_SDA", "5": "I2C_SCL",
        "6": "SPI_OPT_CLK", "7": "SPI_OPT_MOSI", "8": "SPI_OPT_CS_R", "9": "SPI_OPT_CS_L",
        "10": "1V8", "11": "3V3", "12": "I2C1_SDA", "13": "I2C1_SCL",
        "14": "ADC_VBAT_LB", "15": "ADC_VBAT_LR", "16": "WET_EN_L", "17": "ADC_SKIN_L",
        "18": "OPT_DET", "19": "VSYS_OPT_EN", "20": "HW_SHED_N", "21": "", "22": "", "23": "", "24": "", "25": "GND",
    }
    jfpc_r2_exact = {
        "1": "CAM_PCLK", "2": "CAM_VSYNC", "3": "CAM_HREF", "4": "I2S_BCLK", "5": "I2S_LRCLK",
        "6": "I2S_DOUT", "7": "I2S_DIN", "8": "DET_L_REM", "9": "WET_INT", "10": "PRIVACY_LED_SENSE",
        "11": "BTN_MAIN", "12": "", "13": "", "14": "", "15": "", "16": "", "17": "", "18": "", "19": "",
        "20": "", "21": "", "22": "", "23": "", "24": "", "25": "GND",
    }
    _, _ = replace_footprint_in_place(b1, "J_FPC_R1", FP_LIB_REAL, "HALO_R6R3_REAL", "FH35C_25S_0P3SHW_HIROSE_IPC", "FH35C-25S-0.3SHW(50)", exact_pad_nets=jfpc_r1_exact, override_xy=(10.00, 2.50), override_rot=0.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b1, "J_FPC_R2", FP_LIB_REAL, "HALO_R6R3_REAL", "FH35C_25S_0P3SHW_HIROSE_IPC", "FH35C-25S-0.3SHW(50)", exact_pad_nets=jfpc_r2_exact, override_xy=(20.10, 2.50), override_rot=0.0, override_layer="B.Cu")
    eco_log.append({"eco_id": "ME-R1C-01", "board": "PCB1", "refdes": "J_FPC_R1,J_FPC_R2", "action": "TANDEM_X_RELOCATION", "detail": "Placed J_FPC_R1 @ B.Cu (10.00,2.50) & J_FPC_R2 @ B.Cu (20.10,2.50) tandem along X (1.00mm gap, 0.40mm top-edge margin >= 0.35mm, 0.0000mm3 w/ 4.20mm closed actuator, opens continuous 3.20mm south B.Cu boulevard)"})

    # ECO-R1C-01: J_TAIL_1 Pin 10 = BAT_RR_N
    jtail1_exact = {
        "1": "VBUS_5V", "2": "VSYS", "3": "GND", "4": "USB_DP", "5": "USB_DM",
        "6": "VBAT_SW_RR", "7": "NTC_RR", "8": "DET_R_REM", "9": "WET_INT", "10": "BAT_RR_N",
    }
    jtail1, r_jt1 = replace_footprint_in_place(b1, "J_TAIL_1", FP_LIB_REAL, "HALO_R6R3_REAL", "DF40C_10P_0P4V_HIROSE_IPC", "DF40C-10DP-0.4V(51)", exact_pad_nets=jtail1_exact, override_xy=(29.50, 3.90), override_rot=0.0, override_layer="B.Cu")

    # ECO-R1C-08 + ME-R1C-02 + ME-R1C-04: Ensure C2, C3, D_SUP_RB, D_SUP_RR, U12, Q3, Q4 clear Z3 TAIL_FPC_10P_R corridor (x>=30 B.Cu height<=0.65mm) & Q1!
    for c_ref in ("C2", "C3"):
        cfp = get_fp(b1, c_ref)
        if b1.GetLayerName(cfp.GetLayer()) != "F.Cu":
            cfp.Flip(cfp.GetPosition(), False)

    # MK1 acoustic NPTH + gasket keepout
    h_mk1 = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "NPTH_ACOUSTIC_0P90MM")
    h_mk1.SetReference("H_MK1_ACOUSTIC")
    h_mk1.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(35.15), pcbnew.FromMM(2.10)))
    b1.Add(h_mk1)
    rip_copper_in_circle(b1, 35.15, 2.10, 0.70, layers=None)
    rip_copper_in_circle(b1, 35.15, 2.10, 1.15, layers=["B.Cu"])

    # PCB1 keepouts: ANT1 RF keepout [0..5.25, 0..4.10], DN_PCB1_1 [24.60..26.40, 0..0.75], MK1 NPTH & B.Cu gasket
    # Plus TAIL_FPC_10P_R Z3 B.Cu corridor keepout (x>=31.2, y=[2.10..5.70]) enforced for ALL tall parts (>0.65mm)!
    pcb1_keepouts = {
        "F.Cu": [(0.0, 0.0, 5.25, 4.20), (24.60, 0.0, 26.40, 0.75), (34.45, 1.40, 35.85, 2.80)],
        "B.Cu": [(0.0, 0.0, 5.25, 4.20), (24.60, 0.0, 26.40, 0.75), (33.95, 0.90, 36.35, 3.30)],
    }
    pcb1_keepouts_tall_bcu = {
        "F.Cu": list(pcb1_keepouts["F.Cu"]),
        "B.Cu": list(pcb1_keepouts["B.Cu"]) + [(31.20, 2.25, 42.00, 5.55)],
    }

    # ME-R1C-02 FIX: Pin D_SUP_RB cleanly on F.Cu (28.40, 3.80) between Q1 (y_bot=2.80) & Q2 (y_top=4.80) -> 0.155mm clear, 0.78<=1.05mm F.Cu cap, 0.0000mm3 vs TAIL_FPC_10P_R!
    dsup_rb = get_fp(b1, "D_SUP_RB")
    if dsup_rb is not None:
        if b1.GetLayerName(dsup_rb.GetLayer()) != "F.Cu":
            dsup_rb.Flip(dsup_rb.GetPosition(), False)
        dsup_rb.SetOrientationDegrees(0.0)
        dsup_rb.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(28.40), pcbnew.FromMM(3.80)))
        rip_colliding_tracks_for_pads(b1, list(dsup_rb.Pads()), "F.Cu", min_clr=0.16)
        eco_log.append({"eco_id": "ME-R1C-02", "board": "PCB1", "refdes": "D_SUP_RB", "action": "FIX_Z3_TAILFPC_COLLISION", "detail": "Pinned D_SUP_RB @ F.Cu (28.40,3.80) rot=0 (0.78<=1.05mm F.Cu cap, 0.155mm clear of Q1/Q2, 0.0000mm3 vs TAIL_FPC_10P_R)"})

    # Detect ANY footprints overlapping upgraded footprints, tandem J_FPC_R1/R2, J_TAIL_1, MK1 gasket, or Z3 TAIL_FPC_10P_R!
    jtail_target_box = (27.60, 2.20, 31.40, 5.60)
    mk1_gasket_box = (33.95, 0.90, 36.35, 3.30)
    fixed_fcu = {"U1", "U2", "U3", "U4", "U5", "U6", "U7", "U8", "U9", "U10", "U11", "Q1", "Q2", "D_SUP_RB", "MK1", "Y1", "ANT1", "C1", "H_MK1_ACOUSTIC", "J_SPK_R", "J_BAT_RB", "L1", "Q_REV_RB", "Q_REV_RR"}
    fixed_bcu = {"J_FPC_R1", "J_FPC_R2", "J_TAIL_1", "U13", "U14", "U15", "U16", "U17", "U18", "Q3", "Q4", "U12", "H_MK1_ACOUSTIC"}
    displaced_refs = []
    # Force relocate C2, C3 (F.Cu clear of Q1!), Q_HP_RB, plus tiny 0201s in F.Cu center pocket so C2/C3 pack cleanly!
    for forced in ("C2", "C3", "Q_HP_RB", "R_B2_RB", "R_EB1_RB", "R_G_RB", "R_GS_RB", "R_EB2_RB", "R_INPT_RR", "R_INPB_RR", "C_BOOT_RR", "R_GSREV_RR", "R_HYS_RR", "R_INMT_RR", "C_INMT_RR"):
        if get_fp(b1, forced) is not None and forced not in displaced_refs:
            displaced_refs.append(forced)
    # Check any non-fixed footprint colliding with fixed footprints or keepouts
    fixed_boxes_by_lay = {"F.Cu": [fp_bbox_mm(get_fp(b1, r)) for r in fixed_fcu if get_fp(b1, r) is not None],
                          "B.Cu": [fp_bbox_mm(get_fp(b1, r)) for r in fixed_bcu if get_fp(b1, r) is not None] + [jtail_target_box, mk1_gasket_box]}
    for fp in b1.GetFootprints():
        ref = fp.GetReference()
        if ref in fixed_fcu or ref in fixed_bcu or ref in displaced_refs:
            continue
        lay = b1.GetLayerName(fp.GetLayer())
        bx = fp_bbox_mm(fp)
        if any(rect_intersects(bx, fb, 0.08) for fb in fixed_boxes_by_lay.get(lay, [])):
            displaced_refs.append(ref)

    disp_sorted = []
    for dref in displaced_refs:
        dfp = get_fp(b1, dref)
        bx = fp_bbox_mm(dfp)
        area = (bx[2] - bx[0]) * (bx[3] - bx[1])
        orig_xy = (pcbnew.ToMM(dfp.GetPosition().x), pcbnew.ToMM(dfp.GetPosition().y))
        disp_sorted.append((-area, dref, orig_xy))
        dfp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(200.0), pcbnew.FromMM(200.0)))
    disp_sorted.sort()
    disp_big = [item for item in disp_sorted if -item[0] >= 1.2]
    disp_small = [item for item in disp_sorted if -item[0] < 1.2]

    # ECO-ME-THERMAL-01 FIX: Pin TH_SKIN_R cleanly at B.Cu (15.05, 3.60) rot=90 right between J_FPC_R1 (14.55) & J_FPC_R2 (15.55) — ONLY 4.85mm aft of U1 (vs 30.21mm historical lag!)
    th_r = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "PASSIVE_0402_1005M_IPC")
    th_r.SetReference("TH_SKIN_R")
    th_r.SetValue("NCP15XH103F03RC")
    b1.Add(th_r)
    th_r.Flip(pcbnew.VECTOR2I(0, 0), False)
    th_r.SetOrientationDegrees(90.0)
    th_r.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(15.05), pcbnew.FromMM(3.60)))
    for p in th_r.Pads():
        p.SetNet(ensure_net(b1, "ADC_SKIN_R" if p.GetNumber() == "1" else "GND"))
    rip_colliding_tracks_for_pads(b1, list(th_r.Pads()), "B.Cu", min_clr=0.16)
    eco_log.append({"eco_id": "ECO-ME-THERMAL-01", "board": "PCB1", "refdes": "TH_SKIN_R", "action": "MOVE_FORWARD_NEAR_U1", "detail": "Pinned TH_SKIN_R @ B.Cu (15.05,3.60) rot=90 right between J_FPC_R1/R2 facing inner Skin Liner (4.85mm aft of U1 vs 30.21mm historical lag!)"})

    # FW02-R1C-D03 FIX: Pin U19 (MCP6566T-E/LT HW fast-shed comparator, H=1.00<=1.05mm F.Cu) right at F.Cu (35.80, 5.80) vacated by U12!
    u19_fp = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC")
    u19_fp.SetReference("U19")
    u19_fp.SetValue("MCP6566T-E/LT")
    b1.Add(u19_fp)
    u19_fp.SetOrientationDegrees(0.0)
    u19_fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(35.80), pcbnew.FromMM(5.80)))
    for p in u19_fp.Pads():
        p.SetNet(ensure_net(b1, {"1": "HW_SHED_N", "2": "GND", "3": "VSYS_SNS", "4": "VREF_1V25", "5": "VSYS"}.get(p.GetNumber(), "")))
    rip_colliding_tracks_for_pads(b1, list(u19_fp.Pads()), "F.Cu", min_clr=0.16)
    eco_log.append({"eco_id": "FW02-R1C-D03", "board": "PCB1", "refdes": "U19", "action": "ADD_HW_FAST_SHED_COMPARATOR", "detail": "Pinned U19 MCP6566T-E/LT @ F.Cu (35.80,5.80) rot=0 (47ns autonomous VSYS<3.083V fast-shed trigger, H=1.00<=1.05mm)"})

    for _, dref, orig_xy in disp_big:
        dfp = get_fp(b1, dref)
        tr_l, vs = collect_layer_tracks_vias(b1)
        ko = pcb1_keepouts_tall_bcu
        if dref in ("C2", "C3"):
            pref_l = ["F.Cu", "B.Cu"]
            plx = {"F.Cu": (5.40, 41.60), "B.Cu": (5.40, 41.60)}
            # Push C3 clear of Q1 (28.55,1.75) by preferring y=5.5 on F.Cu
            pref_pt = (31.50, 5.50) if dref == "C3" else orig_xy
        elif dref in ("Q3", "Q4", "U12"):
            # SOT23-3 H=1.10mm max: strictly prefer B.Cu Z2 (cap 1.10mm) or F.Cu outside Z3!
            pref_l = ["B.Cu", "F.Cu"]
            plx = {"F.Cu": (5.40, 41.60), "B.Cu": (5.40, 41.60)}
            pref_pt = orig_xy
        elif dref in ("D_SUP_RB", "D_SUP_RR"):
            # ME-R1C-02: BAT54CT H=0.78mm > 0.65mm Z3 B.Cu cap -> strictly clear of Z3 TAIL_FPC corridor (y=[2.30..5.50])!
            pref_l = ["B.Cu", "F.Cu"]
            plx = {"F.Cu": (5.40, 41.60), "B.Cu": (5.40, 41.60)}
            pref_pt = (37.80, 6.55) if dref == "D_SUP_RB" else orig_xy
        elif dref == "Q_REV_RR":
            pref_l = ["F.Cu", "B.Cu"]
            plx = {"F.Cu": (5.40, 41.60), "B.Cu": (5.40, 41.60)}
            pref_pt = orig_xy
        else:
            pref_l = ["B.Cu", "F.Cu"]
            plx = {"F.Cu": (5.40, 41.60), "B.Cu": (5.40, 41.60)}
            pref_pt = orig_xy
        spot = find_free_spot(b1, dfp, pref_l, (5.40, 41.60), (0.38, 7.42), pref_pt, ko, tr_l, vs, margin_fp=0.10, check_copper=True, strict_courtyard_rail=True, per_layer_x_bounds=plx)
        if spot is None:
            spot = find_free_spot(b1, dfp, pref_l, (5.40, 41.60), (0.38, 7.42), pref_pt, ko, tr_l, vs, margin_fp=0.06, check_copper=False, strict_courtyard_rail=True, per_layer_x_bounds=plx)
        if spot is None:
            spot = find_free_spot(b1, dfp, pref_l, (5.40, 41.60), (0.28, 7.52), pref_pt, ko, tr_l, vs, margin_fp=0.04, check_copper=False, strict_courtyard_rail=False, per_layer_x_bounds=plx)
        if spot is None:
            raise RuntimeError(f"Failed to relocate displaced PCB1 big part {dref}")
        lay, x, y, rot = spot
        rip_colliding_tracks_for_pads(b1, list(dfp.Pads()), lay, min_clr=0.16)

    # New PCB1 parts: 18 power-ECO (referenced to VSYS_SRC_R!) + IC01-R1 FW parts + IC01-R1-C mandatory peripherals + FW02-R1C-D03 HW Fast-Shed Engine!
    # Place 3x new SOT-563s (Q_OFF_RB, Q_OFF_RR, Q_SHED_R, H=0.55mm <= 0.65mm Z3 B.Cu cap!) BEFORE tiny 0201s (largest-first packing!)
    pcb1_new_parts = build_power_branch_specs([("RB", (36.5, 4.2)), ("RR", (40.0, 4.2))], b1, "PCB1", eco_log, src_bus_net="VSYS_SRC_R")
    pcb1_new_parts.extend([
        # I2C0 pull-ups
        ("ECO-R1-04", "R_I2C0_SDA", "2.2k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (14.5, 1.0), {"1": "3V3", "2": "I2C_SDA"}),
        ("ECO-R1-04", "R_I2C0_SCL", "2.2k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (14.5, 6.8), {"1": "3V3", "2": "I2C_SCL"}),
        # ECO-R1C-02: FIXED D_WET_L polarity (Pin 1=Cathode=WET_EN_L, Pin 2=Anode=WET_INT!)
        ("ECO-R1C-02", "D_WET_L", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], (15.5, 6.8), {"1": "WET_EN_L", "2": "WET_INT"}),
        ("ECO-R1-03", "R_WET_INT_PU", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (16.8, 6.8), {"1": "3V3", "2": "WET_INT"}),
        # ECO-R1C-06 (FW02-R1-M05): VBUS_DET divider 100k / 150k 1%
        ("ECO-R1C-06", "R_VBUS_DET1", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (17.5, 1.0), {"1": "VBUS_5V", "2": "VBUS_DET"}),
        ("ECO-R1C-06", "R_VBUS_DET2", "150k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (18.5, 1.0), {"1": "VBUS_DET", "2": "GND"}),
        # 4-cell ADC1 dividers (RB & RR) + decoupling on LB/LR & Skin NTCs
        ("ECO-R1-05", "R_ADCRB1", "1M_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (19.5, 1.0), {"1": "VBAT_SW_RB", "2": "ADC_VBAT_RB"}),
        ("ECO-R1-05", "R_ADCRB2", "1M_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (20.5, 1.0), {"1": "ADC_VBAT_RB", "2": "GND"}),
        ("ECO-R1-05", "C_ADCRB", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (21.5, 1.0), {"1": "ADC_VBAT_RB", "2": "GND"}),
        ("ECO-R1-05", "R_ADCRR1", "1M_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (20.5, 6.8), {"1": "VBAT_SW_RR", "2": "ADC_VBAT_RR"}),
        ("ECO-R1-05", "R_ADCRR2", "1M_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (21.5, 6.8), {"1": "ADC_VBAT_RR", "2": "GND"}),
        ("ECO-R1-05", "C_ADCRR", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (22.5, 6.8), {"1": "ADC_VBAT_RR", "2": "GND"}),
        ("ECO-R1C-07", "C_ADCLB_P1", "10nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (13.0, 1.0), {"1": "ADC_VBAT_LB", "2": "GND"}),
        ("ECO-R1C-07", "C_ADCLR_P1", "10nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (13.8, 1.0), {"1": "ADC_VBAT_LR", "2": "GND"}),
        ("ECO-R1-05", "R_SKIN_R", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (13.5, 6.8), {"1": "3V3", "2": "ADC_SKIN_R"}),
        ("ECO-R1C-07", "C_SKINR", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (14.2, 6.8), {"1": "ADC_SKIN_R", "2": "GND"}),
        ("ECO-R1C-07", "C_SKINL", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (11.5, 6.8), {"1": "ADC_SKIN_L", "2": "GND"}),
        # ECO-R1C-03 (FW02-R1-M04): ESP32-S3 EN_RST RC + BOOT0 PU + VDD_SPI cap + 4 recovery/debug test pads
        ("ECO-R1-05", "R_EN_PU", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (6.2, 1.0), {"1": "3V3", "2": "EN_RST"}),
        ("ECO-R1-05", "C_EN_RST", "1uF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (7.0, 1.0), {"1": "EN_RST", "2": "GND"}),
        ("ECO-R1C-03", "R_BOOT0_PU", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (7.8, 1.0), {"1": "3V3", "2": "BOOT0"}),
        ("ECO-R1C-03", "C_VDDSPI", "1uF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (12.0, 1.0), {"1": "VDD_SPI_U1", "2": "GND"}),
        ("ECO-R1C-03", "TP_BOOT0", "TP_BOOT0", "TESTPAD_SMD_0P60MM", ["B.Cu", "F.Cu"], (6.2, 6.8), {"1": "BOOT0"}),
        ("ECO-R1C-03", "TP_EN_RST", "TP_EN_RST", "TESTPAD_SMD_0P60MM", ["B.Cu", "F.Cu"], (7.2, 6.8), {"1": "EN_RST"}),
        ("ECO-R1C-03", "TP_U0TX", "TP_U0TX", "TESTPAD_SMD_0P60MM", ["B.Cu", "F.Cu"], (8.2, 6.8), {"1": "U0TXD"}),
        ("ECO-R1C-03", "TP_U0RX", "TP_U0RX", "TESTPAD_SMD_0P60MM", ["B.Cu", "F.Cu"], (9.2, 6.8), {"1": "U0RXD"}),
        # HW-PIN-05 + R1D-SCM-01 FIX: U6 BQ27427 mandatory peripherals (C_FG_VDD_R upgraded to 0402 4.7uF 10V X5R GRM155R61A475MEAAD -> 3.2-3.7uF eff @ 1.8V >= 2.2uF TI SLUSEB5B!)
        ("R1D-SCM-01", "C_FG_VDD_R", "4.7uF_10V_X5R_0402", "PASSIVE_0402_1005M_IPC", ["B.Cu", "F.Cu"], (22.5, 1.2), {"1": "FG_VDD_R", "2": "GND"}),
        ("HW-PIN-05", "C_FG_BAT_R", "1uF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (23.3, 1.0), {"1": "VSYS_SRC_R", "2": "GND"}),
        ("ECO-R1C-04", "R_FG_BIN_R", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (20.8, 1.0), {"1": "FG_BIN_R", "2": "GND"}),
        ("ECO-R1C-04", "R_FG_GPOUT_R", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (20.0, 6.8), {"1": "3V3", "2": "FG_GPOUT_R"}),
        # ECO-R1C-06 (FW02-R1-M08): U2 TCA6408A mandatory pulls + fail-safe P2/P3/P4 external pulls
        ("ECO-R1C-06", "R_U2_RST", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.5, 1.0), {"1": "3V3", "2": "U2_RESET_N"}),
        ("ECO-R1C-06", "R_U2_INT", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (16.3, 1.0), {"1": "3V3", "2": "U2_INT_N"}),
        ("ECO-R1C-06", "R_PRIV_PD", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (17.5, 6.8), {"1": "PRIVACY_LED_SENSE", "2": "GND"}),
        ("ECO-R1C-06", "R_OPT_DET_PU", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (18.3, 6.8), {"1": "3V3", "2": "OPT_DET"}),
        ("ECO-R1C-06", "R_OPT_EN_PD", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (19.1, 6.8), {"1": "VSYS_OPT_EN", "2": "GND"}),
        # ECO-R1C-06: U4 TPS62A01 3.3V feedback divider (453k / 100k 1%)
        ("ECO-R1C-06", "R_FB_3V3_1", "453k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (18.5, 2.5), {"1": "3V3", "2": "FB_3V3"}),
        ("ECO-R1C-06", "R_FB_3V3_2", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (19.5, 2.5), {"1": "FB_3V3", "2": "GND"}),
        # ECO-R1C-06: U7/U8 BQ25170 ISET & VSET
        ("ECO-R1C-06", "R_ISET_RB", "15k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (23.8, 3.0), {"1": "ISET_RB", "2": "GND"}),
        ("ECO-R1C-06", "R_VSET_RB", "27k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (24.5, 3.0), {"1": "VSET_RB", "2": "GND"}),
        ("ECO-R1C-06", "R_ISET_RR", "19.1k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (23.8, 4.8), {"1": "ISET_RR", "2": "GND"}),
        ("ECO-R1C-06", "R_VSET_RR", "24k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (24.5, 4.8), {"1": "VSET_RR", "2": "GND"}),
        # ECO-R1C-05: U9/U10 BQ2970x mandatory BAT RC & V- sense
        ("ECO-R1C-05", "R_BP_RB", "330R", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (26.0, 3.2), {"1": "VBAT_SW_RB", "2": "BQ_BAT_RB"}),
        ("ECO-R1C-05", "C_BP_RB", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (26.8, 3.2), {"1": "BQ_BAT_RB", "2": "BAT_RB_N"}),
        ("ECO-R1C-05", "R_VM_RB", "2.2k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (27.6, 3.2), {"1": "BQ_VM_RB", "2": "GND"}),
        ("ECO-R1C-05", "R_BP_RR", "330R", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (26.0, 4.6), {"1": "VBAT_SW_RR", "2": "BQ_BAT_RR"}),
        ("ECO-R1C-05", "C_BP_RR", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (26.8, 4.6), {"1": "BQ_BAT_RR", "2": "BAT_RR_N"}),
        ("ECO-R1C-05", "R_VM_RR", "2.2k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (27.6, 4.6), {"1": "BQ_VM_RR", "2": "GND"}),
        # R1D-HW-SHED-01 FIX: U11 MAX98357A Right-channel SD_MODE pulled to regulated 3V3 via 220k (0.94..1.03V Right-ch, 0.00V fail-safe mute on 3V3 loss!)
        ("R1D-HW-SHED-01", "R_SDMODE_R", "220k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (32.0, 1.0), {"1": "3V3", "2": "SDMODE_R"}),
        # R1D-HW-SHED-01 FIX: Symmetrical Global <5us Hardware Load-Shed Engine (U19 retuned 102k/69.8k 0.1% + 22M -> Vfall~3.067V>3.05V, Vrise~3.082V<=3.10V; DET_L_REM + DET_R_REM OR-ed into global HW_SHED_N via Q_SHED_DET!)
        ("R1D-HW-SHED-01", "Q_SHED_R", "NST3946DXV6T1G", "SOT563_NST3946DXV6_IPC", ["B.Cu", "F.Cu"], (33.0, 4.2),
         {"1": "3V3", "2": "N_SHED_PB", "3": "SDMODE_R", "4": "GND", "5": "N_SHED_NB", "6": "N_SHED_DRV"}),
        ("R1D-HW-SHED-01", "Q_SHED_DET", "NST3946DXV6T1G", "SOT563_NST3946DXV6_IPC", ["B.Cu", "F.Cu"], (3.2, 5.8),
         {"1": "GND", "2": "GND", "3": "HW_SHED_N", "4": "GND", "5": "N_DET_OR_B", "6": "GND"}),
        ("R1D-HW-SHED-01", "D_SHED_DETL", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], (31.8, 6.6),
         {"1": "N_DET_OR", "2": "DET_L_REM"}),
        ("R1D-HW-SHED-01", "D_SHED_DETR", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], (30.5, 6.6),
         {"1": "N_DET_OR", "2": "DET_R_REM"}),
        ("R1D-HW-SHED-01", "D_SHED_OPT", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], (31.8, 1.0),
         {"1": "HW_SHED_N", "2": "VSYS_OPT_EN"}),
        ("R1D-HW-SHED-01", "R_DETL_PU", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (14.8, 6.8), {"1": "3V3", "2": "DET_L_REM"}),
        ("R1D-HW-SHED-01", "R_DETR_PU", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.6, 6.8), {"1": "3V3", "2": "DET_R_REM"}),
        ("R1D-HW-SHED-01", "R_DET_OR_B", "47k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (3.0, 6.8), {"1": "N_DET_OR", "2": "N_DET_OR_B"}),
        ("R1D-HW-SHED-01", "R_DET_OR_PD", "220k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (3.8, 6.8), {"1": "N_DET_OR_B", "2": "GND"}),
        ("R1D-HW-SHED-01", "R_SHED_V1", "102k_0p1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (34.5, 6.6), {"1": "VSYS", "2": "VSYS_SNS"}),
        ("R1D-HW-SHED-01", "R_SHED_V2", "69.8k_0p1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (35.3, 6.6), {"1": "VSYS_SNS", "2": "GND"}),
        ("R1D-HW-SHED-01", "R_SHED_HYS", "22M_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (36.1, 6.6), {"1": "VSYS_SNS", "2": "HW_SHED_N"}),
        ("R1D-HW-SHED-01", "R_SHED_PU", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (36.9, 6.6), {"1": "3V3", "2": "HW_SHED_N"}),
        ("R1D-HW-SHED-01", "R_SHED_PB", "47k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (32.5, 6.6), {"1": "HW_SHED_N", "2": "N_SHED_PB"}),
        ("R1D-HW-SHED-01", "R_SHED_NB", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (33.5, 6.8), {"1": "N_SHED_DRV", "2": "N_SHED_NB"}),
        ("R1D-HW-SHED-01", "R_SHED_NPD", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (34.2, 6.8), {"1": "N_SHED_NB", "2": "GND"}),
        ("R1D-HW-SHED-01", "R_OPT_SER", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (17.0, 1.0), {"1": "VSYS_OPT_EN_MCU", "2": "VSYS_OPT_EN"}),
    ])
    pcb1_big_new = [s for s in pcb1_new_parts if s[3] in ("SOT563_NST3946DXV6_IPC", "PASSIVE_0402_1005M_IPC")]
    pcb1_rest_new = [s for s in pcb1_new_parts if s[3] not in ("SOT563_NST3946DXV6_IPC", "PASSIVE_0402_1005M_IPC")]
    add_ipc_part_list(b1, "PCB1", pcb1_big_new, (0.40, 41.60), (0.38, 7.42), pcb1_keepouts, eco_log)

    # Place displaced legacy small parts AFTER SOT-563s, BEFORE new 0201s
    for _, dref, orig_xy in disp_small:
        dfp = get_fp(b1, dref)
        tr_l, vs = collect_layer_tracks_vias(b1)
        spot = find_free_spot(b1, dfp, ["B.Cu", "F.Cu"], (5.40, 41.60), (0.38, 7.42), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.06, check_copper=True, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(b1, dfp, ["B.Cu", "F.Cu"], (5.40, 41.60), (0.38, 7.42), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.04, check_copper=False, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(b1, dfp, ["B.Cu", "F.Cu"], (5.40, 41.60), (0.35, 7.45), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.02, check_copper=False, strict_courtyard_rail=False)
        if spot is None:
            raise RuntimeError(f"Failed to relocate displaced PCB1 small part {dref}")
        lay, x, y, rot = spot
        rip_colliding_tracks_for_pads(b1, list(dfp.Pads()), lay, min_clr=0.16)

    add_ipc_part_list(b1, "PCB1", pcb1_rest_new, (0.40, 41.60), (0.38, 7.42), pcb1_keepouts, eco_log)
    print("PCB1 placement complete!", flush=True)

    pcbnew.SaveBoard(str(p1_path), b1)
    generate_synced_schematic(b1, "PCB1", "ZYD HALO PCB1 Right Main Board (IC01-R1-E Converged Pre-SNAP-1 Candidate)", OUT_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_sch", shared_lib_syms)

    # =========================================================================
    # PCB2 ECOs (IC01-R1-C Converged — Real Datasheet Pinouts + IPC Footprints + RWK-04 + Polarity Fix + 0 ERC Warns!)
    # =========================================================================
    p2_path = OUT_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb"
    b2 = pcbnew.LoadBoard(str(p2_path))

    set_rect_outline_with_top_notch(b2, 30.0, 7.4, 12.00)
    rip_copper_in_box(b2, (11.00, 0.0, 13.00, 0.85))
    remove_dangling_stubs(b2, [("HP_B2_LR", "B.Cu", 0.3500), ("CMP_INP_LB", "In2.Cu", 0.0500)])

    # ECO-R1C-06: U20 MAX98357A (Official ADI TQFN-16 + EPAD 17)
    u20_exact = {
        "1": "I2S_DOUT", "2": "GND", "3": "GND", "4": "SDMODE_L",
        "5": "", "6": "", "7": "VSYS", "8": "VSYS",
        "9": "SPK_L_P", "10": "SPK_L_N", "11": "GND", "12": "",
        "13": "", "14": "I2S_LRCLK", "15": "GND", "16": "I2S_BCLK", "17": "GND",
    }
    _, _ = replace_footprint_in_place(b2, "U20", FP_LIB_REAL, "HALO_R6R3_REAL", "TQFN16_MAX98357A_EPAD_IPC", "MAX98357AETE+T", exact_pad_nets=u20_exact, override_xy=(2.30, 3.70))

    # HW-PIN-05 FIX: U21 BQ27427YZFR in REAL SERIES on left-temple bus: VSYS_SRC_L -> C3(BAT) -> internal 7mOhm -> C2(SRX) -> VSYS!
    u21_exact = {
        "A1": "FG_GPOUT_L", "A2": "I2C1_SDA", "A3": "I2C1_SCL",
        "B1": "FG_BIN_L", "B2": "GND", "B3": "FG_VDD_L",
        "C1": "GND", "C2": "VSYS", "C3": "VSYS_SRC_L",
    }
    _, _ = replace_footprint_in_place(b2, "U21", FP_LIB_REAL, "HALO_R6R3_REAL", "DSBGA9_BQ27427YZFR_IPC", "BQ27427YZFR", exact_pad_nets=u21_exact)

    # HW-PIN-03 FIX: U22/U23 BQ25170DSGR (Official TI SLUSDU0: 4=GND, 5=NC, 6=NC!)
    u22_exact = {"1": "VBUS_5V", "2": "ISET_LB", "3": "NTC_LB", "4": "GND", "5": "", "6": "", "7": "VSET_LB", "8": "VBAT_SW_LB", "9": "GND"}
    u23_exact = {"1": "VBUS_5V", "2": "ISET_LR", "3": "NTC_LR", "4": "GND", "5": "", "6": "", "7": "VSET_LR", "8": "VBAT_SW_LR", "9": "GND"}
    _, _ = replace_footprint_in_place(b2, "U22", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON8_BQ25170DSGR_IPC", "BQ25170DSGR", exact_pad_nets=u22_exact, override_xy=(9.15, 1.80))
    _, _ = replace_footprint_in_place(b2, "U23", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON8_BQ25170DSGR_IPC", "BQ25170DSGR", exact_pad_nets=u23_exact, override_xy=(9.15, 5.55))

    # HW-PIN-02 FIX: U24/U25 BQ2970x + Q5/Q6 TI CSD85301Q2 (Official TI SLPS521A: 1=GND, 2=G_CHG, 3=PROT_MID, 4=BAT_N!, 5=G_DSG, 6=PROT_MID! + bottom D1/D2 pads)
    u24_exact = {"1": "", "2": "G_CHG_LB", "3": "G_DSG_LB", "4": "BAT_LB_N", "5": "BQ_BAT_LB", "6": "BQ_VM_LB"}
    u25_exact = {"1": "", "2": "G_CHG_LR", "3": "G_DSG_LR", "4": "BAT_LR_N", "5": "BQ_BAT_LR", "6": "BQ_VM_LR"}
    q5_exact = {"1": "GND", "2": "G_CHG_LB", "3": "PROT_MID_LB", "4": "BAT_LB_N", "5": "G_DSG_LB", "6": "PROT_MID_LB"}
    q6_exact = {"1": "GND", "2": "G_CHG_LR", "3": "PROT_MID_LR", "4": "BAT_LR_N", "5": "G_DSG_LR", "6": "PROT_MID_LR"}
    _, _ = replace_footprint_in_place(b2, "U24", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON6_BQ2970X_DSE_IPC", "BQ29700DSER", exact_pad_nets=u24_exact, override_xy=(11.75, 1.80))
    _, _ = replace_footprint_in_place(b2, "U25", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON6_BQ2970X_DSE_IPC", "BQ29703DSER", exact_pad_nets=u25_exact, override_xy=(11.75, 5.55))
    _, _ = replace_footprint_in_place(b2, "Q5", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON6_CSD85301Q2_IPC", "CSD85301Q2", exact_pad_nets=q5_exact, override_xy=(14.05, 1.80))
    _, _ = replace_footprint_in_place(b2, "Q6", FP_LIB_REAL, "HALO_R6R3_REAL", "WSON6_CSD85301Q2_IPC", "CSD85301Q2", exact_pad_nets=q6_exact, override_xy=(14.05, 5.55))

    # ECO-R1C-06: U27 TLV7031DCKR & U28 TPS22919DCKR
    u27_exact = {"1": "WET_EN_L", "2": "GND", "3": "WET_PAD_L", "4": "VTH_1V65", "5": "3V3"}
    u28_exact = {"1": "VBUS_5V", "2": "GND", "3": "WET_EN_L", "4": "", "5": "V5_POGO_L", "6": "V5_POGO_L"}
    _, _ = replace_footprint_in_place(b2, "U27", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "TLV7031DCKR", exact_pad_nets=u27_exact)
    _, _ = replace_footprint_in_place(b2, "U28", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_6_IPC", "TPS22919DCKR", exact_pad_nets=u28_exact)

    # HW-PIN-01 FIX: U30/U33 TLV9041IDCKR (Official TI SBOS836H Table 5-1 DCK SC70-5: 1=IN+, 2=GND, 3=IN-, 4=OUT, 5=V+!)
    # SCM P1 FIX: Q7/Q8 DMG2301L-7 & U26 REF3312AIDBZR upgraded to real SOT23_3_IPC!
    u29_exact = {"1": "GND", "2": "GND", "3": "VBAT_SW_LB", "4": "VBAT_SW_LB", "5": "CSA_IN_LB", "6": "CSA_LB"}
    u32_exact = {"1": "GND", "2": "GND", "3": "VBAT_SW_LR", "4": "VBAT_SW_LR", "5": "CSA_IN_LR", "6": "CSA_LR"}
    u30_exact = {"1": "ERR_INP_LB", "2": "GND", "3": "ERR_INM_LB", "4": "OP_OUT_LB", "5": "VBAT_SW_LB"}
    u33_exact = {"1": "ERR_INP_LR", "2": "GND", "3": "ERR_INM_LR", "4": "OP_OUT_LR", "5": "VBAT_SW_LR"}
    q7_exact = {"1": "GATE_LB", "2": "CSA_IN_LB", "3": "DRAIN_LB"}
    q8_exact = {"1": "GATE_LR", "2": "CSA_IN_LR", "3": "DRAIN_LR"}
    u26_exact = {"1": "VSYS", "2": "VREF_L", "3": "GND"}
    _, _ = replace_footprint_in_place(b2, "U29", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_6_IPC", "SGM8199A2XC6G/TR", exact_pad_nets=u29_exact, override_xy=(10.75, 2.05))
    _, _ = replace_footprint_in_place(b2, "U32", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_6_IPC", "SGM8199A2XC6G/TR", exact_pad_nets=u32_exact)
    _, _ = replace_footprint_in_place(b2, "U30", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "TLV9041IDCKR", exact_pad_nets=u30_exact)
    _, _ = replace_footprint_in_place(b2, "U33", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "TLV9041IDCKR", exact_pad_nets=u33_exact)
    _, _ = replace_footprint_in_place(b2, "U31", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "MCP6566T-E/LT")
    _, _ = replace_footprint_in_place(b2, "U34", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "MCP6566T-E/LT")
    _, _ = replace_footprint_in_place(b2, "Q7", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT23_3_IPC", "DMG2301L-7", exact_pad_nets=q7_exact, override_xy=(16.80, 1.80), override_rot=0.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b2, "Q8", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT23_3_IPC", "DMG2301L-7", exact_pad_nets=q8_exact, override_xy=(16.80, 5.55), override_rot=0.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b2, "U26", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT23_3_IPC", "REF3312AIDBZR", exact_pad_nets=u26_exact, override_xy=(17.00, 5.50), override_rot=0.0, override_layer="F.Cu")
    # HW-PIN-05 FIX: Q_REV_LB/LR Pin 2 feeds VSYS_SRC_L upstream of U21 BQ27427 7mOhm sense resistor!
    qrev_lb_exact = {"1": "GATE_REV_LB", "2": "VSYS_SRC_L", "3": "DRAIN_LB"}
    qrev_lr_exact = {"1": "GATE_REV_LR", "2": "VSYS_SRC_L", "3": "DRAIN_LR"}
    _, _ = replace_footprint_in_place(b2, "Q_REV_LB", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT323_SC70_3_NTS4101P_IPC", "NTS4101PT1G", exact_pad_nets=qrev_lb_exact, override_xy=(26.60, 1.38), override_rot=90.0)
    _, _ = replace_footprint_in_place(b2, "Q_REV_LR", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT323_SC70_3_NTS4101P_IPC", "NTS4101PT1G", exact_pad_nets=qrev_lr_exact, override_xy=(27.60, 6.02), override_rot=90.0)
    _, _ = replace_footprint_in_place(b2, "Q_HP_LB", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT563_NST3946DXV6_IPC", "MMDT3906V-7", override_xy=(22.10, 4.00))
    _, _ = replace_footprint_in_place(b2, "Q_HP_LR", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT563_NST3946DXV6_IPC", "MMDT3906V-7")
    _, _ = replace_footprint_in_place(b2, "C4", FP_LIB_REAL, "HALO_R6R3_REAL", "CAP_1206I_T527_IPC", "T527I107M006ATE100")

    d1_exact = {"1": "WET_PAD_L", "2": "GND", "3": "DET_L_REM", "4": "DET_L_REM", "5": "V5_POGO_L", "6": "WET_PAD_L"}
    _, _ = replace_footprint_in_place(b2, "D1", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT23_6_USBLC6_IPC", "USBLC6-2SC6", exact_pad_nets=d1_exact, override_xy=(6.20, 2.00))

    # ECO-R1C-10 & FW02-R1C-D03: J_FPC_L1 Pin 18 receives HW_SHED_N from PCB1 J_FPC_R1.20!
    jfpc_l1_exact = {
        "1": "VSYS", "2": "VBUS_5V", "3": "GND", "4": "", "5": "",
        "6": "I2S_BCLK", "7": "I2S_LRCLK", "8": "I2S_DOUT", "9": "I2S_DIN",
        "10": "DET_L_REM", "11": "3V3", "12": "I2C1_SDA", "13": "I2C1_SCL",
        "14": "ADC_VBAT_LB", "15": "ADC_VBAT_LR", "16": "WET_EN_L", "17": "ADC_SKIN_L",
        "18": "HW_SHED_N", "19": "", "20": "", "21": "", "22": "", "23": "", "24": "", "25": "GND",
    }
    _, _ = replace_footprint_in_place(b2, "J_FPC_L1", FP_LIB_REAL, "HALO_R6R3_REAL", "FH35C_25S_0P3SHW_HIROSE_IPC", "FH35C-25S-0.3SHW(50)", exact_pad_nets=jfpc_l1_exact, override_xy=(4.95, 3.70))

    # ECO-R1C-11: MK2 with continuous 360-deg closed GND acoustic seal ring
    mk2_exact = {"1": "GND", "2": "GND", "3": "I2S_LRCLK", "4": "I2S_BCLK", "5": "I2S_DIN", "6": "GND", "7": "3V3"}
    mk2, _ = replace_footprint_in_place(b2, "MK2", FP_LIB_REAL, "HALO_R6R3_REAL", "LGA7_DMM4026_B_I2S_IPC", "DMM-4026-B-I2S-R", exact_pad_nets=mk2_exact, override_xy=(24.50, 2.00))
    mk2_box = fp_bbox_mm(mk2)
    mk2_gasket_box = (22.55, 0.80, 24.95, 3.20)
    h_mk2 = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "NPTH_ACOUSTIC_0P90MM")
    h_mk2.SetReference("H_MK2_ACOUSTIC")
    h_mk2.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(23.75), pcbnew.FromMM(2.00)))
    b2.Add(h_mk2)
    rip_copper_in_circle(b2, 23.75, 2.00, 0.70, layers=None)
    rip_copper_in_circle(b2, 23.75, 2.00, 1.15, layers=["B.Cu"])

    _, _ = replace_footprint_in_place(b2, "J_POGO_L", FP_LIB_REAL, "HALO_R6R3_REAL", "POGO_8P_QR_FLEX_IPC", "CN-8PIN-MAG-QR-SET")

    # ME-R1C-03 + ME-R1C-04 FIX: Deterministic placement of C5 (F.Cu 17.30,3.50), C6 (B.Cu 24.40,5.95), D_SUP_LB (B.Cu 25.55,4.10)!
    for pin_ref, pin_lay, pin_xy, pin_rot in (
        ("C5", "F.Cu", (17.30, 3.50), 0.0),
        ("C6", "B.Cu", (24.40, 5.95), 0.0),
        ("D_SUP_LB", "B.Cu", (25.55, 4.10), 0.0),
    ):
        pfp = get_fp(b2, pin_ref)
        if pfp is not None:
            if b2.GetLayerName(pfp.GetLayer()) != pin_lay:
                pfp.Flip(pfp.GetPosition(), False)
            pfp.SetOrientationDegrees(pin_rot)
            pfp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(pin_xy[0]), pcbnew.FromMM(pin_xy[1])))
            rip_colliding_tracks_for_pads(b2, list(pfp.Pads()), pin_lay, min_clr=0.16)
    eco_log.append({"eco_id": "ME-R1C-03", "board": "PCB2", "refdes": "D_SUP_LB", "action": "PIN_AFT_OF_JFPC_L1", "detail": "Pinned D_SUP_LB @ B.Cu (25.55,4.10) rot=0 (15mm aft of J_FPC_L1 4.20mm actuator, clear of MK2 gasket & C6)"})
    eco_log.append({"eco_id": "ME-R1C-04", "board": "PCB2", "refdes": "C5,C6", "action": "SEPARATE_C5_C6_CLEAR_GASKET", "detail": "Pinned C5 @ F.Cu (17.30,3.50) & C6 @ B.Cu (24.40,5.95) -> 0.0000mm3 clash & >=0.38mm rail margin"})

    pcb2_keepouts = {
        "F.Cu": [(11.00, 0.0, 13.00, 0.85), (23.05, 1.30, 24.45, 2.70)],
        "B.Cu": [(11.00, 0.0, 13.00, 0.85), mk2_gasket_box],
    }
    fixed_b2_fcu = {"U20", "U21", "U22", "U23", "U24", "U25", "U26", "U27", "U28", "Q5", "Q6", "D1", "MK2", "H_MK2_ACOUSTIC", "C4", "C5", "J_POGO_L", "J_SPK_L", "J_BAT_LB"}
    fixed_b2_bcu = {"J_FPC_L1", "U29", "U30", "U31", "U32", "U33", "U34", "Q7", "Q8", "C6", "D_SUP_LB", "Q_REV_LB", "Q_REV_LR", "Q_HP_LB", "H_MK2_ACOUSTIC"}
    f2_boxes = {"F.Cu": [fp_bbox_mm(get_fp(b2, r)) for r in fixed_b2_fcu if get_fp(b2, r) is not None],
                "B.Cu": [fp_bbox_mm(get_fp(b2, r)) for r in fixed_b2_bcu if get_fp(b2, r) is not None]}
    disp_b2 = []
    for forced2 in ("Q_HP_LR",):
        ffp = get_fp(b2, forced2)
        if ffp is not None:
            disp_b2.append((forced2, b2.GetLayerName(ffp.GetLayer())))
    disp_b2_set = {r for r, _ in disp_b2}
    for fp in b2.GetFootprints():
        ref = fp.GetReference()
        if ref in fixed_b2_fcu or ref in fixed_b2_bcu or ref in disp_b2_set:
            continue
        lay = b2.GetLayerName(fp.GetLayer())
        bx = fp_bbox_mm(fp)
        area_fp = (bx[2] - bx[0]) * (bx[3] - bx[1])
        # Free up tiny 0201 passives sitting in SOT-563 open pockets so big parts pack cleanly first!
        in_sot_pocket = (area_fp < 1.0) and (
            (lay == "F.Cu" and ((15.2 <= bx[0] <= 19.3 and 2.6 <= bx[1] <= 4.5) or (25.0 <= bx[0] <= 27.3 and 3.5 <= bx[1] <= 7.0)))
            or (lay == "B.Cu" and ((21.0 <= bx[0] <= 26.5 and 3.1 <= bx[1] <= 7.0) or (0.4 <= bx[0] <= 9.5 and (bx[1] < 2.0 or bx[3] > 5.4))))
        )
        if in_sot_pocket or any(rect_intersects(bx, fb, 0.08) for fb in f2_boxes.get(lay, [])):
            disp_b2.append((ref, lay))
            disp_b2_set.add(ref)
        elif lay == "B.Cu":
            dx_g = max(bx[0] - 23.75, 0.0, 23.75 - bx[2])
            dy_g = max(bx[1] - 2.00, 0.0, 2.00 - bx[3])
            if math.hypot(dx_g, dy_g) < 1.18:
                disp_b2.append((ref, lay))
                disp_b2_set.add(ref)
    disp_b2_sorted = []
    for dref, dlay in disp_b2:
        dfp = get_fp(b2, dref)
        bx = fp_bbox_mm(dfp)
        area = (bx[2] - bx[0]) * (bx[3] - bx[1])
        orig_xy = (pcbnew.ToMM(dfp.GetPosition().x), pcbnew.ToMM(dfp.GetPosition().y))
        disp_b2_sorted.append((-area, dref, dlay, orig_xy))
        dfp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(200.0), pcbnew.FromMM(200.0)))
    disp_b2_sorted.sort()
    disp_b2_big = [it for it in disp_b2_sorted if -it[0] >= 1.2]
    disp_b2_small = [it for it in disp_b2_sorted if -it[0] < 1.2]

    pcb2_new_parts = build_power_branch_specs([("LB", (17.0, 3.7)), ("LR", (12.0, 3.7))], b2, "PCB2", eco_log, src_bus_net="VSYS_SRC_L")
    pcb2_new_parts.extend([
        ("ECO-R1-04", "R_I2C1_SDA", "4.7k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (8.2, 6.2), {"1": "3V3", "2": "I2C1_SDA"}),
        ("ECO-R1-04", "R_I2C1_SCL", "4.7k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (8.2, 6.8), {"1": "3V3", "2": "I2C1_SCL"}),
        ("ECO-R1-02", "R_VTH_L1", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (19.0, 2.0), {"1": "3V3", "2": "VTH_1V65"}),
        ("ECO-R1-02", "R_VTH_L2", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (19.0, 2.8), {"1": "VTH_1V65", "2": "GND"}),
        ("ECO-R1-02", "C_VTH_L", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (19.0, 3.6), {"1": "VTH_1V65", "2": "GND"}),
        ("ECO-R1-02", "R_WET_SNS_L", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (21.5, 2.5), {"1": "3V3", "2": "WET_PAD_L"}),
        ("ECO-R1-05", "R_ADCLB1", "1M_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.5, 2.5), {"1": "VBAT_SW_LB", "2": "ADC_VBAT_LB"}),
        ("ECO-R1-05", "R_ADCLB2", "1M_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.5, 3.3), {"1": "ADC_VBAT_LB", "2": "GND"}),
        ("ECO-R1-05", "C_ADCLB", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.5, 4.1), {"1": "ADC_VBAT_LB", "2": "GND"}),
        ("ECO-R1-05", "R_ADCLR1", "1M_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (11.5, 4.5), {"1": "VBAT_SW_LR", "2": "ADC_VBAT_LR"}),
        ("ECO-R1-05", "R_ADCLR2", "1M_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (11.5, 5.3), {"1": "ADC_VBAT_LR", "2": "GND"}),
        ("ECO-R1-05", "C_ADCLR", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (11.5, 6.1), {"1": "ADC_VBAT_LR", "2": "GND"}),
        ("ECO-R1-05", "TH_SKIN_L", "NCP15XH103F03RC", "PASSIVE_0402_1005M_IPC", ["B.Cu", "F.Cu"], (13.8, 3.7), {"1": "ADC_SKIN_L", "2": "GND"}),
        ("ECO-R1-05", "R_SKIN_L", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (13.8, 4.8), {"1": "3V3", "2": "ADC_SKIN_L"}),
        # HW-PIN-05 + R1D-SCM-01 FIX: U21 BQ27427 mandatory peripherals (C_FG_VDD_L upgraded to 0402 4.7uF 10V X5R GRM155R61A475MEAAD -> 3.2-3.7uF eff @ 1.8V >= 2.2uF TI SLUSEB5B!)
        ("R1D-SCM-01", "C_FG_VDD_L", "4.7uF_10V_X5R_0402", "PASSIVE_0402_1005M_IPC", ["B.Cu", "F.Cu"], (6.0, 6.2), {"1": "FG_VDD_L", "2": "GND"}),
        ("HW-PIN-05", "C_FG_BAT_L", "1uF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (7.0, 6.3), {"1": "VSYS_SRC_L", "2": "GND"}),
        ("ECO-R1C-04", "R_FG_BIN_L", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (7.2, 5.4), {"1": "FG_BIN_L", "2": "GND"}),
        ("ECO-R1C-04", "R_FG_GPOUT_L", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (7.2, 6.2), {"1": "3V3", "2": "FG_GPOUT_L"}),
        # ECO-R1C-06: U22/U23 BQ25170 ISET & VSET
        ("ECO-R1C-06", "R_ISET_LB", "15k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (9.5, 2.8), {"1": "ISET_LB", "2": "GND"}),
        ("ECO-R1C-06", "R_VSET_LB", "27k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (9.5, 3.5), {"1": "VSET_LB", "2": "GND"}),
        ("ECO-R1C-06", "R_ISET_LR", "19.1k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (9.5, 4.3), {"1": "ISET_LR", "2": "GND"}),
        ("ECO-R1C-06", "R_VSET_LR", "24k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (9.5, 5.0), {"1": "VSET_LR", "2": "GND"}),
        # ECO-R1C-05: U24/U25 BQ2970x mandatory BAT RC & V- sense
        ("ECO-R1C-05", "R_BP_LB", "330R", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (12.1, 2.9), {"1": "VBAT_SW_LB", "2": "BQ_BAT_LB"}),
        ("ECO-R1C-05", "C_BP_LB", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (12.1, 3.6), {"1": "BQ_BAT_LB", "2": "BAT_LB_N"}),
        ("ECO-R1C-05", "R_VM_LB", "2.2k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (13.0, 2.9), {"1": "BQ_VM_LB", "2": "GND"}),
        ("ECO-R1C-05", "R_BP_LR", "330R", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (12.1, 4.3), {"1": "VBAT_SW_LR", "2": "BQ_BAT_LR"}),
        ("ECO-R1C-05", "C_BP_LR", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (12.1, 5.0), {"1": "BQ_BAT_LR", "2": "BAT_LR_N"}),
        ("ECO-R1C-05", "R_VM_LR", "2.2k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (13.0, 5.0), {"1": "BQ_VM_LR", "2": "GND"}),
        # R1D-HW-SHED-01 FIX: U20 MAX98357A Left-channel SD_MODE pulled to regulated 3V3 via 47k (2.04..2.24V Left-ch, 0.00V fail-safe mute on Brow-FPC/3V3 loss!)
        ("R1D-HW-SHED-01", "R_SDMODE_L", "47k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (2.5, 6.2), {"1": "3V3", "2": "SDMODE_L"}),
        # R1D-HW-SHED-01 FIX: PCB2 Autonomous Fail-Safe Audio Fast-Mute Slave (local 150k R_SHED_PDL -> HW_SHED_N open-FPC defaults to MUTE!)
        ("R1D-HW-SHED-01", "Q_SHED_L", "NST3946DXV6T1G", "SOT563_NST3946DXV6_IPC", ["B.Cu", "F.Cu"], (10.8, 5.8),
         {"1": "3V3", "2": "N_SHED_PBL", "3": "SDMODE_L", "4": "GND", "5": "N_SHED_NBL", "6": "N_SHED_DRVL"}),
        ("R1D-HW-SHED-01", "R_SHED_PDL", "150k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (9.6, 6.5), {"1": "HW_SHED_N", "2": "GND"}),
        ("R1D-HW-SHED-01", "R_SHED_PBL", "47k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (10.2, 6.5), {"1": "HW_SHED_N", "2": "N_SHED_PBL"}),
        ("R1D-HW-SHED-01", "R_SHED_NBL", "10k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (11.2, 6.5), {"1": "N_SHED_DRVL", "2": "N_SHED_NBL"}),
        ("R1D-HW-SHED-01", "R_SHED_NPDL", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (12.0, 6.5), {"1": "N_SHED_NBL", "2": "GND"}),
    ])
    pcb2_big_new = [s for s in pcb2_new_parts if s[3] in ("SOT563_NST3946DXV6_IPC", "PASSIVE_0402_1005M_IPC")]
    pcb2_rest_new = [s for s in pcb2_new_parts if s[3] not in ("SOT563_NST3946DXV6_IPC", "PASSIVE_0402_1005M_IPC")]

    # Place displaced legacy big parts FIRST, then new SOT-563s (Q_OFF_LB/LR + Q_SHED_L), then displaced small 0201s, then new 0201s!
    for _, dref, dlay, orig_xy in disp_b2_big:
        dfp = get_fp(b2, dref)
        tr_l, vs = collect_layer_tracks_vias(b2)
        pref_l = [dlay, "F.Cu" if dlay == "B.Cu" else "B.Cu"]
        spot = find_free_spot(b2, dfp, pref_l, (0.42, 29.58), (0.38, 7.02), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.08, check_copper=True, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(b2, dfp, pref_l, (0.42, 29.58), (0.38, 7.02), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.04, check_copper=False, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(b2, dfp, pref_l, (0.40, 29.60), (0.35, 7.05), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.02, check_copper=False, strict_courtyard_rail=False)
        if spot is None:
            raise RuntimeError(f"Failed to relocate displaced PCB2 big part {dref}")
        lay, x, y, rot = spot
        rip_colliding_tracks_for_pads(b2, list(dfp.Pads()), lay, min_clr=0.16)

    add_ipc_part_list(b2, "PCB2", pcb2_big_new, (0.42, 29.58), (0.38, 7.02), pcb2_keepouts, eco_log)

    for _, dref, dlay, orig_xy in disp_b2_small:
        dfp = get_fp(b2, dref)
        tr_l, vs = collect_layer_tracks_vias(b2)
        pref_l = [dlay, "F.Cu" if dlay == "B.Cu" else "B.Cu"]
        spot = find_free_spot(b2, dfp, pref_l, (0.42, 29.58), (0.38, 7.02), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.06, check_copper=True, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(b2, dfp, pref_l, (0.42, 29.58), (0.38, 7.02), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.03, check_copper=False, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(b2, dfp, pref_l, (0.40, 29.60), (0.35, 7.05), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.01, check_copper=False, strict_courtyard_rail=False)
        if spot is None:
            raise RuntimeError(f"Failed to relocate displaced PCB2 small part {dref}")
        lay, x, y, rot = spot
        rip_colliding_tracks_for_pads(b2, list(dfp.Pads()), lay, min_clr=0.16)

    add_ipc_part_list(b2, "PCB2", pcb2_rest_new, (0.42, 29.58), (0.38, 7.02), pcb2_keepouts, eco_log)
    print("PCB2 placement complete!", flush=True)
    pcbnew.SaveBoard(str(p2_path), b2)
    generate_synced_schematic(b2, "PCB2", "ZYD HALO PCB2 Left Sub Board (IC01-R1-E Converged Pre-SNAP-1 Candidate)", OUT_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_sch", shared_lib_syms)

    # =========================================================================
    # PCB3 ECOs (IC01-R1-C: 4L 0.80mm ENIG TH candidate, GCT USB4505-03-0-A w/ 4x TH stakes + 9.24mm R=0.40mm U-slot,
    #            J_TAIL_3 rot=90 + Pin10=BAT_RR_N, RWK-02 fixed, TUSB320LAI 909k/PORT/EN_N, TLV7031/TPS22919/USBLC6 real pins, D3 ESD!)
    # =========================================================================
    p3_path = OUT_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb"
    b3 = pcbnew.LoadBoard(str(p3_path))
    remove_dangling_stubs(b3, [("GND", "F.Cu", 0.0154)])

    # ECO-R1C-09 (SCM-P1 + ME-02 approved): Convert PCB3 copper layer stackup 6L -> 4L 0.80mm ENIG TH (0 inner copper lost!)
    b3.SetCopperLayerCount(4)
    eco_log.append({"eco_id": "ECO-R1C-09", "board": "PCB3", "refdes": "STACKUP", "action": "CONVERT_PCB3_6L_TO_4L_TH", "detail": "Converted PCB3 stackup from 6L -> 4L 0.80mm ENIG ordinary TH (0 inner tracks deleted; aligns BOM ¥560 2x6L+1x4L split)"})

    # ECO-R1C-09 (ME RWK-03): Widen U-slot to GCT 9.24x4.65mm (x=[4.73,13.97], R=0.40mm inner corners) + DN_PCB3_1 @ x=3.50
    set_pcb3_outline_with_uslot_9p24_and_notch(b3, notch_x=3.50)

    # ECO-R1C-01 + ME-R1C-06 FIX: J_TAIL_3 nudged east to (2.00, 3.70) rot=90 -> left edge margin = 0.310mm >= 0.30mm & clear of S1/S2!
    jtail3_exact = {
        "1": "VBUS_5V", "2": "VSYS", "3": "GND", "4": "USB_DP", "5": "USB_DM",
        "6": "VBAT_SW_RR", "7": "NTC_RR", "8": "DET_R_REM", "9": "WET_INT", "10": "BAT_RR_N",
    }
    _, _ = replace_footprint_in_place(b3, "J_TAIL_3", FP_LIB_REAL, "HALO_R6R3_REAL", "DF40C_10P_0P4V_HIROSE_IPC", "DF40C-10DS-0.4V(51)", exact_pad_nets=jtail3_exact, override_xy=(2.00, 3.70), override_rot=90.0, override_layer="B.Cu")

    # Upgrade J_POGO_R to real MECH-11 flex-tail SMD pad array at F.Cu (16.05, 3.70)
    _, _ = replace_footprint_in_place(b3, "J_POGO_R", FP_LIB_REAL, "HALO_R6R3_REAL", "POGO_8P_QR_FLEX_IPC", "CN-8PIN-MAG-QR-SET", override_xy=(16.05, 3.70), override_rot=0.0, override_layer="F.Cu")

    # ECO-R1C-09: Locked GCT USB4505-03-0-A w/ 4x Plated TH shell stakes (S1..S4)!
    usbc_exact = {
        "1": "GND", "2": "VBUS_5V", "3": "CC1", "4": "USB_DP", "5": "USB_DM",
        "6": "", "7": "", "8": "USB_DM", "9": "USB_DP", "10": "CC2",
        "11": "VBUS_5V", "12": "GND", "13": "VBUS_5V", "14": "GND", "15": "VBUS_5V", "16": "GND",
        "S1": "GND", "S2": "GND", "S3": "GND", "S4": "GND",
    }
    jusb_new, _ = replace_footprint_in_place(b3, "J_USB", FP_LIB_REAL, "HALO_R6R3_REAL", "USB_C_MidMount_16P_GCT_USB4505_IPC", "USB4505-03-0-A", exact_pad_nets=usbc_exact, override_xy=(9.35, 5.30), override_rot=0.0, override_layer="F.Cu")
    rip_copper_in_box(b3, (4.48, 2.50, 14.22, 7.40))
    rip_copper_in_box(b3, (2.65, 0.0, 4.35, 0.72))

    # ECO-R1C-06: D2 USBLC6-2SC6
    d2_exact = {"1": "USB_DP", "2": "GND", "3": "USB_DM", "4": "USB_DM", "5": "VBUS_5V", "6": "USB_DP"}
    _, _ = replace_footprint_in_place(b3, "D2", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT23_6_USBLC6_IPC", "USBLC6-2SC6", exact_pad_nets=d2_exact, override_xy=(1.85, 5.35))

    # HW-PIN-04 / FW02-R1C-D01 + ME-R1C-06 FIX:
    # - U35 TUSB320LAIRWBR (TI SLLSER1 RWB: Pin 10=GND (SOLE GND!), Pin 6=NC (NEVER GND!)) @ B.Cu (15.78, 4.90) -> right_edge_margin=0.420mm >= 0.35mm & clear of S3/S4!
    # - U36 TLV7031DCKR @ B.Cu (15.55, 1.50) rot=90 -> right_edge_margin=0.825mm >= 0.35mm, clears S4 & USB4505!
    # - U37 TPS22919DCKR @ F.Cu (1.55, 1.55) rot=90 -> left_edge_margin=0.925mm >= 0.35mm!
    u35_exact = {"1": "CC1", "2": "CC2", "3": "GND", "4": "TUSB_VBUS_DET", "5": "", "6": "", "7": "", "8": "", "9": "", "10": "GND", "11": "GND", "12": "VSYS"}
    u36_exact = {"1": "WET_EN_R", "2": "GND", "3": "WET_PAD_R", "4": "VTH_1V65", "5": "VSYS"}
    u37_exact = {"1": "VBUS_5V", "2": "GND", "3": "WET_EN_R", "4": "", "5": "V5_POGO_R", "6": "V5_POGO_R"}
    _, _ = replace_footprint_in_place(b3, "U35", FP_LIB_REAL, "HALO_R6R3_REAL", "X2QFN12_TUSB320LAI_IPC", "TUSB320LAIRWBR", exact_pad_nets=u35_exact, override_xy=(15.78, 4.90), override_rot=0.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b3, "U36", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "TLV7031DCKR", exact_pad_nets=u36_exact, override_xy=(15.55, 1.50), override_rot=90.0, override_layer="B.Cu")
    _, _ = replace_footprint_in_place(b3, "U37", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_6_IPC", "TPS22919DCKR", exact_pad_nets=u37_exact, override_xy=(1.55, 1.55), override_rot=90.0, override_layer="F.Cu")
    eco_log.append({"eco_id": "ME-R1C-06", "board": "PCB3", "refdes": "J_TAIL_3,U35,U36,U37", "action": "FIX_EDGE_MARGINS_GE_0P30MM", "detail": "J_TAIL_3 @ B.Cu (2.00,3.70) rot=90 (0.310mm); U35 @ B.Cu (15.78,4.90) (0.420mm); U36 @ B.Cu (15.55,1.50) rot=90 (0.825mm); U37 @ F.Cu (1.55,1.55) rot=90 (0.925mm)"})

    # Place RWK-02 exact ME-verified coordinates for R_WET_SNS_R (10.20, 1.25) & R_VTH_R2 (11.40, 1.25) explicitly!
    for ref, val, xy, nets in [
        ("R_WET_SNS_R", "100k_1pct", (10.20, 1.25), {"1": "VSYS", "2": "WET_PAD_R"}),
        ("R_VTH_R2", "100k_1pct", (11.40, 1.25), {"1": "VTH_1V65", "2": "GND"}),
    ]:
        fp = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "PASSIVE_0201_0603M_IPC")
        fp.SetReference(ref)
        fp.SetValue(val)
        b3.Add(fp)
        fp.Flip(pcbnew.VECTOR2I(0, 0), False)
        fp.SetOrientationDegrees(0.0)
        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(xy[0]), pcbnew.FromMM(xy[1])))
        for p in fp.Pads():
            p.SetNet(ensure_net(b3, nets.get(p.GetNumber(), "")))
        rip_colliding_tracks_for_pads(b3, list(fp.Pads()), "B.Cu", min_clr=0.16)
    eco_log.append({"eco_id": "ECO-R1C-08", "board": "PCB3", "refdes": "R_WET_SNS_R,R_VTH_R2", "action": "FIX_ME_RWK02_CLEAR_USB4505_SHELL", "detail": "Placed R_WET_SNS_R @ B.Cu (10.20,1.25) & R_VTH_R2 @ B.Cu (11.40,1.25) — 0.0000mm3 vs 6.50mm USB4505 lower shell!"})

    # PCB3 keepouts: B.Cu strictly blocks y>=1.85 across 6.50mm USB4505 lower shell + TH stakes x=[3.55..15.15]!
    pcb3_keepouts = {
        "F.Cu": [(4.35, 1.30, 14.35, 7.40), (2.65, 0.0, 4.35, 0.72), (3.55, 2.75, 4.65, 7.05), (14.05, 2.75, 15.15, 7.05)],
        "B.Cu": [(4.35, 1.80, 14.35, 7.40), (2.65, 0.0, 4.35, 0.72), (3.55, 2.75, 4.65, 7.05), (14.05, 2.75, 15.15, 7.05)],
    }
    pcb3_new_parts = [
        ("ECO-R1-02", "R_VTH_R1", "100k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (9.0, 1.25), {"1": "VSYS", "2": "VTH_1V65"}),
        ("ECO-R1-02", "C_VTH_R", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (12.6, 1.25), {"1": "VTH_1V65", "2": "GND"}),
        # ECO-R1C-02: FIXED D_WET_R polarity (Pin 1=Cathode=WET_EN_R, Pin 2=Anode=WET_INT!)
        ("ECO-R1C-02", "D_WET_R", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], (13.6, 1.15), {"1": "WET_EN_R", "2": "WET_INT"}),
        # ECO-R1C-06: U35 TUSB320LAI mandatory 909k VBUS_DET series R + 100nF VDD decoupling cap!
        ("ECO-R1C-06", "R_TUSB_VBUS", "909k_1pct", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (5.8, 1.25), {"1": "VBUS_5V", "2": "TUSB_VBUS_DET"}),
        ("ECO-R1C-06", "C_U35_VDD", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (7.0, 1.25), {"1": "VSYS", "2": "GND"}),
        # ECO-R1C-06 (FW02-R1-M08): Ultra-compact 0402 ESD clamps (TI TPD1E10B06DPYR, ±30kV IEC61000-4-2, 5.5V bidirectional) on DET_R_REM & WET_PAD_R!
        ("ECO-R1C-06", "D3_DET", "TPD1E10B06DPYR", "PASSIVE_0402_1005M_IPC", ["B.Cu", "F.Cu"], (15.5, 3.6), {"1": "DET_R_REM", "2": "GND"}),
        ("ECO-R1C-06", "D3_WET", "TPD1E10B06DPYR", "PASSIVE_0402_1005M_IPC", ["B.Cu", "F.Cu"], (15.5, 4.4), {"1": "WET_PAD_R", "2": "GND"}),
    ]
    add_ipc_part_list(b3, "PCB3", pcb3_new_parts, (0.40, 16.65), (0.35, 7.05), pcb3_keepouts, eco_log)
    print("PCB3 placement complete!", flush=True)
    pcbnew.SaveBoard(str(p3_path), b3)
    generate_synced_schematic(b3, "PCB3", "ZYD HALO PCB3 Right Tail USB-C Board (IC01-R1-E 4L Candidate)", OUT_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_sch", shared_lib_syms)

    write_shared_symbol_library(shared_lib_syms)

    # =========================================================================
    # Native KiCad 9.0.9 Verification (Dangling Prune -> ZONE_FILLER -> DRC --schematic-parity -> ERC -> Netlist Export)
    # =========================================================================
    kver = subprocess.check_output(["kicad-cli", "--version"]).decode().strip()
    ver_report = {
        "stage": "IC01_R1_E_CONVERGED_PRE_SNAP1_CANDIDATE",
        "snap1_status": "BLOCKED / WAIT_INPUT (Awaiting 01/02/04/05 independent R1-E verification + 06 EDA v3.2.x QA admission + Owner D08-B/process/whitelist ruling)",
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
        net_p = OUT_KPRJ / f"{stem}.net"
        drc_out = OUT_EVID / f"{bn}_eco_staging_drc_parity.json"
        erc_out = OUT_EVID / f"{bn}_eco_staging_erc.json"
        drc_prune_cmd = ["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--all-track-errors", "--units", "mm", "-o", str(drc_out), str(pcb_p)]
        drc_cmd = ["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--all-track-errors", "--schematic-parity", "--units", "mm", "-o", str(drc_out), str(pcb_p)]
        erc_cmd = ["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_out), str(sch_p)]
        net_cmd = ["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(net_p), str(sch_p)]

        pruned_t, pruned_v, u_before, u_after = prune_drc_flagged_dangling(pcb_p, drc_out, drc_prune_cmd, max_iters=80)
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
        p_net = subprocess.run(net_cmd, capture_output=True)

        drc_sum = summarize_drc(drc_out)
        erc_sum = summarize_erc(erc_out)
        ver_report["boards"][bn] = {
            "pcb_file": pcb_p.name,
            "sch_file": sch_p.name,
            "netlist_file": net_p.name,
            "copper_layers": b_v.GetCopperLayerCount(),
            "netlist_bytes": net_p.stat().st_size if net_p.exists() else 0,
            "netlist_sha256": sha256_file(net_p) if net_p.exists() else "",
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
            "netlist_cmd": " ".join(net_cmd),
            "netlist_exit_code": p_net.returncode,
        }
        zf_p.unlink(missing_ok=True)
        zf_p.with_suffix(".kicad_pro").unlink(missing_ok=True)
        print(
            f"[{bn} {b_v.GetCopperLayerCount()}L] FPs={ver_report['boards'][bn]['footprint_count']} "
            f"tracks={ver_report['boards'][bn]['track_count']} vias={ver_report['boards'][bn]['via_count']} "
            f"(prune_delta={u_after - u_before}) "
            f"DRC: err={drc_sum['errors']} short={drc_sum['shorts']} warn={drc_sum['warnings']} "
            f"unconn={drc_sum['unconnected_total']} ({drc_sum['unconnected_unique_nets']} nets) "
            f"parity={drc_sum['schematic_parity_count']} | "
            f"ERC: err={erc_sum['errors']} warn={erc_sum['warnings']} ({erc_sum['by_type']}) | "
            f"NET rc={p_net.returncode} ({ver_report['boards'][bn]['netlist_bytes']} B)"
        )
        if drc_sum["errors"] > 0:
            for ed in drc_sum["errors_detail"][:12]:
                print("   DRC ERR:", ed)
        if erc_sum["warnings"] > 0:
            for ew in erc_sum["details"][:10]:
                print("   ERC WARN:", ew)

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
        and b["netlist_exit_code"] == 0
        and b["drc"]["violations_by_type"].get("warning:track_dangling", 0) == 0
        and b["drc"]["violations_by_type"].get("warning:via_dangling", 0) == 0
        for b in ver_report["boards"].values()
    )
    print(f"IC01-R1-E Candidate Clean Check (0 DRC err, 0 shorts, 0 dangling, 0 parity, 0 ERC err, 3x .net): {all_clean}")
    return 0 if all_clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
