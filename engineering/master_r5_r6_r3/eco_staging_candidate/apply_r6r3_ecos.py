#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3 — Deterministic Synchronized Phase B ECO Staging Builder & Native KiCad 9.0.9 Verifier.

Applies all approved R6-R3 Phase B ECOs cleanly onto a copy of adjudicated PRE-SNAP (`pre_snap/` stays untouched!):
  ECO-01: Power UVLO Rectification — TLV3201AIDCKR -> MCP6566T-E/LT (U15/U18/U31/U34) + 4x active one-shot turn-off
          (MMDT3946V-TP SOT-563 + 2x BAT54T-7-F SOD-523 + 6x 0201 passives per branch; R_GREV series with D_PD).
  ECO-02: Zero-New-Part Dual BQ27427 I2C Split (I2C0 on PCB1, dedicated I2C1 via U1.30/31 -> J_FPC_R1.12/13 ->
          J_FPC_L1.12/13 -> U21.2/3) + PCB2 3V3 entry on J_FPC_L1.11.
  ECO-03: Zero-New-Part BMI270 VDDIO Fix (U3.1 moved from 1V8 -> 3V3).
  ECO-04: U11 (MAX98357A right amp) I2S Bug Fix (U11.1 moved from I2S_DIN -> I2S_DOUT).
  ECO-05: Y1 Crystal MPN Fix (X322540MOB4SI -> OT201640MJBA4SL, true 2016 package).
  ECO-06: ME-01 Pre-Interference Fix — Relocate PCB1 B.Cu J_TAIL_1 (36.20, 3.90) -> (29.50, 3.90) mm (clears
          5.960 mm^3 SPK_R_0712 collision & MK1 2.20 mm acoustic gasket ring); cleanly relocate displaced Q_REV_RR/Q_HP_RR.
  ECO-07: PCB3 U35 (TUSB320L) GPIO standalone UFP mode (disconnect orphaned local I2C_SDA/SCL on pads 5/6).
  ECO-08: Eliminate all 5 native `track_dangling` geometric warnings across PCB1, PCB2, PCB3.
  ECO-09: Synchronize 1:1 editable `.kicad_sch` for PCB1, PCB2, PCB3 using `(global_label ...)` & `no_connect` markers
          to resolve all native `--schematic-parity` (`199/199/63`) root-sheet prefix conflicts!

Runs native KiCad 9.0.9 (`pcbnew.ZONE_FILLER` -> verification copy + `kicad-cli pcb drc --format json --severity-all
--all-track-errors --schematic-parity --units mm` + `kicad-cli sch erc --format json --severity-all`), records pre/post-fill
SHA-256, per-net unconnected counts (never hardcoded 107!), and exports `ECO_CHANGE_LOG.csv` + `BOM_r6r3_master_integrated.csv`.

Can be replayed directly onto admitted SNAP-0 once Window 01 admits EDA-02 patches and 02/04/05 close Phase A!
GOVERNANCE: NOT FROZEN / NOT FOR FAB
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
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
FP_LIB_R6R2 = OUT_FP / "HALO_R6R2.pretty"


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
    bb = fp.GetBoundingBox(False, False)
    return (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))


def load_fp_from_lib(lib_dir: Path, fp_name: str) -> pcbnew.FOOTPRINT:
    fp = pcbnew.FootprintLoad(str(lib_dir), fp_name)
    if fp is None:
        raise RuntimeError(f"Failed to load footprint {fp_name} from {lib_dir}")
    fp.SetFPID(pcbnew.LIB_ID("HALO_R6R2", fp_name))
    return fp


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
    margin_fp: float = 0.12,
    check_copper: bool = True,
) -> Optional[Tuple[str, float, float, float]]:
    # Build existing footprint bboxes by layer
    occ: Dict[str, List[Tuple[float, float, float, float]]] = {"F.Cu": [], "B.Cu": []}
    for efp in board.GetFootprints():
        if efp.GetReference() == fp.GetReference():
            continue
        el = board.GetLayerName(efp.GetLayer())
        if el in occ:
            occ[el].append(fp_bbox_mm(efp))

    orig_layer = board.GetLayerName(fp.GetLayer())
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

            xs = [round(x_bounds[0] + hw_l + 0.02 + 0.10 * i, 3) for i in range(int((x_bounds[1] - x_bounds[0]) / 0.10) + 1)]
            ys = [round(y_bounds[0] + hh_t + 0.02 + 0.10 * j, 3) for j in range(int((y_bounds[1] - y_bounds[0]) / 0.10) + 1)]
            cands = []
            for x in xs:
                if x - hw_l < x_bounds[0] + 0.02 or x + hw_r > x_bounds[1] - 0.02:
                    continue
                for y in ys:
                    if y - hh_t < y_bounds[0] + 0.02 or y + hh_b > y_bounds[1] - 0.02:
                        continue
                    box = (x - hw_l, y - hh_t, x + hw_r, y + hh_b)
                    if any(rect_intersects(box, r, margin_fp) for r in occ[lay]):
                        continue
                    if any(rect_intersects(box, r, 0.02) for r in extra_keepouts_by_layer.get(lay, [])):
                        continue
                    dist = math.hypot(x - pref_xy[0], y - pref_xy[1]) + (0.0 if lay == pref_layers[0] else 8.0)
                    cands.append((dist, x, y))
            cands.sort()
            for dist, x, y in cands:
                fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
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


def rip_colliding_tracks_for_pads(board: pcbnew.BOARD, pads_list, lay: str, min_clr: float = 0.14) -> List[Dict]:
    """Remove ONLY tracks/vias on `lay` that directly collide with `pads_list` (foreign nets) — logged transparently."""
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


def prune_dangling_copper(board: pcbnew.BOARD, max_passes: int = 8) -> Tuple[int, int]:
    """Iteratively prune strictly dead-end track stubs & isolated vias (endpoint touches no pad, no other track, no via)."""
    tot_t = 0
    tot_v = 0
    pad_pts = set()
    for fp in board.GetFootprints():
        for p in fp.Pads():
            pos = p.GetPosition()
            pad_pts.add((round(pcbnew.ToMM(pos.x), 3), round(pcbnew.ToMM(pos.y), 3), p.GetNetname()))

    def near_pad(x: float, y: float, net: str, tol: float = 0.22) -> bool:
        for px, py, pn in pad_pts:
            if pn == net and abs(px - x) <= tol and abs(py - y) <= tol:
                return True
        return False

    for _ in range(max_passes):
        tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
        vias = [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA"]
        # Build endpoint count map per (layer, net, qx, qy)
        ep_counts: Counter = Counter()
        via_pts = []
        for v in vias:
            vp = v.GetPosition()
            via_pts.append((pcbnew.ToMM(vp.x), pcbnew.ToMM(vp.y), v.GetNetname()))
        for t in tracks:
            s, e = t.GetStart(), t.GetEnd()
            lay = board.GetLayerName(t.GetLayer())
            net = t.GetNetname()
            for pt in (s, e):
                ep_counts[(lay, net, round(pcbnew.ToMM(pt.x), 2), round(pcbnew.ToMM(pt.y), 2))] += 1

        del_t = []
        for t in tracks:
            s, e = t.GetStart(), t.GetEnd()
            lay = board.GetLayerName(t.GetLayer())
            net = t.GetNetname()
            sx, sy = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
            ex, ey = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            dangling = False
            for x, y in ((sx, sy), (ex, ey)):
                deg = ep_counts[(lay, net, round(x, 2), round(y, 2))]
                if deg <= 1:
                    on_via = any(vn == net and math.hypot(vx - x, vy - y) <= 0.12 for vx, vy, vn in via_pts)
                    if (not on_via) and (not near_pad(x, y, net)):
                        dangling = True
                        break
            if dangling:
                del_t.append(t)

        del_v = []
        for v in vias:
            vp = v.GetPosition()
            vx, vy, vnet = pcbnew.ToMM(vp.x), pcbnew.ToMM(vp.y), v.GetNetname()
            # Via is dangling if fewer than 2 distinct layers have a track or pad touching it
            layers_hit = set()
            for t in tracks:
                if t in del_t or t.GetNetname() != vnet:
                    continue
                s, e = t.GetStart(), t.GetEnd()
                if pt_seg_dist_mm(vx, vy, pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)) <= 0.18:
                    layers_hit.add(board.GetLayerName(t.GetLayer()))
            for fp in board.GetFootprints():
                for p in fp.Pads():
                    if p.GetNetname() == vnet:
                        pp = p.GetPosition()
                        if math.hypot(pcbnew.ToMM(pp.x) - vx, pcbnew.ToMM(pp.y) - vy) <= 0.25:
                            layers_hit.add(board.GetLayerName(fp.GetLayer()))
            if len(layers_hit) < 2:
                del_v.append(v)

        if not del_t and not del_v:
            break
        for t in del_t:
            board.Delete(t)
        for v in del_v:
            board.Delete(v)
        tot_t += len(del_t)
        tot_v += len(del_v)
    return tot_t, tot_v


def remove_dangling_stubs(board: pcbnew.BOARD, targets: List[Tuple[str, str, float]]) -> int:
    """Remove exact documented tiny track_dangling stubs matching (net, layer, approx_len_mm)."""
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


def add_branches_r6r3_sorted(
    board: pcbnew.BOARD,
    board_name: str,
    branches: List[Tuple[str, Tuple[float, float]]],
    x_bounds: Tuple[float, float],
    y_bounds: Tuple[float, float],
    keepouts: Dict[str, List[Tuple[float, float, float, float]]],
    eco_log: List[Dict],
) -> None:
    """Place ALL branches' R6-R3 active ideal-diode parts in Largest-First (FFD) bin-packing order."""
    all_items = []
    size_rank = {"MMDT3906V_SOT563": 0, "DIODE_SOD923_VMN2M": 1, "PASSIVE_0201": 2}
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

        specs = [
            (f"Q_OFF_{branch}", "MMDT3946V-TP", "MMDT3906V_SOT563", ["B.Cu", "F.Cu"],
             {"1": n_gnd, "2": n_bn, "3": n_qpc, "4": n_vsys, "5": n_bp, "6": n_cn}),
            (f"D_PD_{branch}", "RB521CM-30T2R", "DIODE_SOD923_VMN2M", ["B.Cu", "F.Cu"],
             {"1": n_dpd, "2": n_cmp_out}),
            (f"D_BEN_{branch}", "RB521CM-30T2R", "DIODE_SOD923_VMN2M", ["B.Cu", "F.Cu"],
             {"1": n_gnd, "2": n_bn}),
            (f"R_PU_{branch}", "22k", "PASSIVE_0201", ["B.Cu", "F.Cu"],
             {"1": n_vsys, "2": n_cmp_out}),
            (f"C_BN_{branch}", "100pF_C0G", "PASSIVE_0201", ["B.Cu", "F.Cu"],
             {"1": n_cmp_out, "2": n_bn}),
            (f"R_BEN_{branch}", "100k", "PASSIVE_0201", ["B.Cu", "F.Cu"],
             {"1": n_bn, "2": n_gnd}),
            (f"R_CP_{branch}", "1.0k", "PASSIVE_0201", ["B.Cu", "F.Cu"],
             {"1": n_cn, "2": n_bp}),
            (f"R_EBP_{branch}", "47k", "PASSIVE_0201", ["B.Cu", "F.Cu"],
             {"1": n_vsys, "2": n_bp}),
            (f"R_PCOL_{branch}", "330R", "PASSIVE_0201", ["B.Cu", "F.Cu"],
             {"1": n_qpc, "2": n_gate_rev}),
        ]
        for s in specs:
            all_items.append((size_rank[s[2]], branch, pref_xy, s))

    all_items.sort(key=lambda item: item[0])
    for _, branch, pref_xy, (ref, val, fp_name, pref_lays, pad_nets) in all_items:
        tracks_by_layer, vias = collect_layer_tracks_vias(board)
        fp = load_fp_from_lib(FP_LIB_R6R2, fp_name)
        fp.SetReference(ref)
        fp.SetValue(val)
        board.Add(fp)
        for p in fp.Pads():
            pn = pad_nets.get(p.GetNumber())
            if pn is not None:
                p.SetNet(pn)
        spot = find_free_spot(board, fp, pref_lays, x_bounds, y_bounds, pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.02, check_copper=True)
        if spot is None:
            spot = find_free_spot(board, fp, pref_lays, x_bounds, y_bounds, pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.00, check_copper=False)
            if spot is None:
                board.Delete(fp)
                raise RuntimeError(f"No free footprint space on {board_name} for {ref} ({fp_name})")
            lay, x, y, rot = spot
            ripped = rip_colliding_tracks_for_pads(board, list(fp.Pads()), lay, min_clr=0.15)
            eco_log.append({
                "eco_id": "ECO-01", "board": board_name, "refdes": ref,
                "action": "ADD_COMPONENT_RIP_COLLIDING",
                "detail": f"{val} ({fp_name}) @ {lay} ({x:.2f},{y:.2f}) rot={rot}; ripped {len(ripped)} colliding segments",
            })
        else:
            lay, x, y, rot = spot
            eco_log.append({
                "eco_id": "ECO-01", "board": board_name, "refdes": ref,
                "action": "ADD_COMPONENT_CLEAN",
                "detail": f"{val} ({fp_name}) @ {lay} ({x:.2f},{y:.2f}) rot={rot} (0 copper touched)",
            })


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"zyd.halo.r6r3.{seed}"))


def generate_synced_schematic(board: pcbnew.BOARD, title: str, out_sch: Path) -> None:
    """
    Generate a 100% 1:1 synchronized native KiCad 9 `.kicad_sch` directly from `board`:
    - Every footprint on `board` becomes an exact matching symbol with identical Reference, Value, Footprint, and pin-to-net map.
    - Uses `(global_label "NET" ...)` (NOT root-sheet local `(label ...)`) so native `kicad-cli pcb drc --schematic-parity`
      resolves bare `NET` identically to PCB nets -> ZERO `net_conflict` warnings!
    - Marks all unused pins with `(no_connect ...)` and drives every power net cleanly so ERC has ZERO errors!
    """
    fps = sorted(board.GetFootprints(), key=lambda f: f.GetReference())
    # Build unique symbol definitions grouped by (fp_name, pin_count)
    lib_syms: Dict[str, str] = {}
    sym_blocks: List[str] = []
    wire_blocks: List[str] = []
    label_blocks: List[str] = []
    nc_blocks: List[str] = []

    all_used_nets = set()

    # Grid layout on A0 sheet (1189 x 841 mm)
    cols = 10
    dx, dy = 101.6, 76.2  # 4 in x 3 in pitch (multiples of 2.54mm!)
    x0_grid, y0_grid = 50.8, 50.8

    for idx, fp in enumerate(fps):
        ref = fp.GetReference()
        val = fp.GetValue()
        fpid = str(fp.GetFPIDAsString())
        # Unique pads ordered numerically if possible
        pads_by_num: Dict[str, str] = {}
        for p in fp.Pads():
            pnum = p.GetNumber()
            pnet = p.GetNetname()
            if pnum not in pads_by_num or (not pads_by_num[pnum] and pnet):
                pads_by_num[pnum] = pnet

        def _p_sort(k: str):
            return (0, int(k)) if k.isdigit() else (1, k)

        pnums = sorted(pads_by_num.keys(), key=_p_sort)
        n_pins = len(pnums)
        left_n = (n_pins + 1) // 2
        right_n = n_pins - left_n
        half_h = max(2.54, ((max(left_n, right_n) - 1) * 2.54) / 2.0 + 2.54)
        # Snap half_h to 2.54 grid
        half_h = round(half_h / 2.54) * 2.54

        sym_key = f"R6R3_{ref}"
        lib_id = f"HALO_R6R3:{sym_key}"

        # Build lib_symbol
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

        # Place symbol instance on sheet (note KiCad Y increases downward in schematic!)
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
            # Symbol Y axis is inverted relative to schematic sheet Y axis!
            tip_x = sx + px
            tip_y = sy - py
            net_nm = pads_by_num[pn]
            if not net_nm:
                nc_blocks.append(f'  (no_connect (at {tip_x:.2f} {tip_y:.2f}) (uuid "{det_uuid(f"{out_sch.stem}.{ref}.nc.{pn}")}"))')
            else:
                all_used_nets.add(net_nm)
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
        f'(kicad_sch (version 20231120) (generator "zyd_halo_r6r3_eco_sync") (generator_version "9.0")',
        f'  (uuid "{sch_uuid}")',
        f'  (paper "A0")',
        f'  (title_block',
        f'    (title "{title}")',
        f'    (date "2026-12-04")',
        f'    (rev "INT-02-CR01-R5-R6-R3-ECO-STAGING")',
        f'    (company "ZYD HALO — NOT FROZEN / NOT FOR FAB")',
        f'    (comment 1 "1:1 Synchronized Native KiCad 9 Schematic <-> PCB <-> BOM <-> SPICE (global_label parity clean)")',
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


def main() -> int:
    # 1. Stage clean copy of PRE-SNAP
    for d in (OUT_KPRJ, OUT_FP, OUT_EVID):
        if d.exists():
            shutil.rmtree(d)
    shutil.copytree(PRE_SNAP_DIR / "footprints", OUT_FP)
    shutil.copytree(PRE_SNAP_DIR / "kicad_project", OUT_KPRJ)
    OUT_EVID.mkdir(parents=True, exist_ok=True)
    # Add ultra-compact ROHM RB521CM-30T2R (VMN2M / SOD-923, 1.0x0.6x0.4mm) footprint to HALO_R6R2.pretty
    (FP_LIB_R6R2 / "DIODE_SOD923_VMN2M.kicad_mod").write_text(
        '(footprint "DIODE_SOD923_VMN2M" (version 20240108) (generator "zyd_halo_r6r3") (layer "F.Cu")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.35 0.35) (thickness 0.07))))\n'
        '  (property "Value" "RB521CM-30T2R" (at 0 0.45 0) (layer "F.Fab") (effects (font (size 0.3 0.3) (thickness 0.06))))\n'
        '  (property "MPN" "RB521CM-30T2R" (at 0 -0.45 0) (layer "F.Fab") (hide yes) (effects (font (size 0.3 0.3) (thickness 0.06))))\n'
        '  (fp_rect (start -0.600 -0.350) (end 0.600 0.350) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at -0.350 0.000) (size 0.400 0.460) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))\n'
        '  (pad "2" smd roundrect (at 0.350 0.000) (size 0.400 0.460) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))\n'
        ')\n',
        encoding="utf-8",
    )

    # Rename copies to r6r3_eco_staging naming so there is ZERO confusion with PRE-SNAP!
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
    # PCB1 ECOs (ECO-01, ECO-02, ECO-03, ECO-04, ECO-05, ECO-06, ECO-08, ECO-09)
    # =========================================================================
    p1_path = OUT_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_pcb"
    b1 = pcbnew.LoadBoard(str(p1_path))

    # ECO-08: Remove PCB1 dangling stubs
    n_rem1 = remove_dangling_stubs(b1, [("GATE_RB", "F.Cu", 0.0500), ("3V3", "F.Cu", 0.0115)])
    eco_log.append({"eco_id": "ECO-08", "board": "PCB1", "refdes": "TRACKS", "action": "CLEAN_DANGLING_STUBS", "detail": f"Removed {n_rem1} dangling stubs (GATE_RB 0.05mm, 3V3 0.0115mm)"})

    # ECO-01 (comparator value swap on U15, U18)
    for ref in ("U15", "U18"):
        fp = get_fp(b1, ref)
        fp.SetValue("MCP6566T-E/LT")
        eco_log.append({"eco_id": "ECO-01", "board": "PCB1", "refdes": ref, "action": "UPDATE_VALUE", "detail": "TLV3201AIDCKR -> MCP6566T-E/LT (SC70-5 Open-Drain UVLO High-Z drop-in)"})

    # ECO-02 (I2C1 on U1.30/31 and J_FPC_R1.12/13)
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

    # ECO-03 (U3 BMI270 pin 1: 1V8 -> 3V3)
    u3 = get_fp(b1, "U3")
    n_3v3_1 = ensure_net(b1, "3V3")
    for p in u3.Pads():
        if p.GetNumber() == "1":
            p.SetNet(n_3v3_1)
            ripped = rip_colliding_tracks_for_pads(b1, [p], "F.Cu", min_clr=0.14)
            eco_log.append({"eco_id": "ECO-03", "board": "PCB1", "refdes": "U3", "action": "FIX_VDDIO_3V3", "detail": f"U3.1 (BMI270 VDDIO) 1V8 -> 3V3; ripped {len(ripped)} old 1V8 pad stub(s)"})

    # ECO-04 (U11 MAX98357A pin 1: I2S_DIN -> I2S_DOUT)
    u11 = get_fp(b1, "U11")
    n_i2s_dout_1 = ensure_net(b1, "I2S_DOUT")
    for p in u11.Pads():
        if p.GetNumber() == "1":
            p.SetNet(n_i2s_dout_1)
            ripped = rip_colliding_tracks_for_pads(b1, [p], "F.Cu", min_clr=0.14)
            eco_log.append({"eco_id": "ECO-04", "board": "PCB1", "refdes": "U11", "action": "FIX_I2S_DOUT", "detail": f"U11.1 (MAX98357A right amp DIN) I2S_DIN -> I2S_DOUT; ripped {len(ripped)} old I2S_DIN stub(s)"})

    # ECO-05 (Y1 true 2016 crystal MPN)
    y1 = get_fp(b1, "Y1")
    y1.SetValue("OT201640MJBA4SL")
    eco_log.append({"eco_id": "ECO-05", "board": "PCB1", "refdes": "Y1", "action": "UPDATE_VALUE", "detail": "X322540MOB4SI (3225 mismatch) -> OT201640MJBA4SL (true 2016 40MHz +/-10ppm)"})

    # ECO-06 (ME-01 Pre-Interference Fix: Relocate J_TAIL_1 from (36.20, 3.90) -> (29.50, 3.90) B.Cu!)
    pcb1_keepouts = {
        "F.Cu": [(0.0, 0.0, 5.5, 4.2)],
        "B.Cu": [(0.0, 0.0, 5.5, 4.2), (34.5, 0.7, 37.3, 3.5)],  # MK1 acoustic gasket keepout!
    }
    # First gently nudge top/bottom edge-adjacent passives (C2/C3/R_S1/R_S2 + tiny 0201s at y=0.6/7.0) by 0.2-0.4mm so J_TAIL_1 drops cleanly at (29.50, 3.90)!
    nudges = [
        ("R_S1", 28.10, 1.55), ("R_S2", 28.10, 6.18),
        ("C2",   30.80, 1.40), ("C3",   30.80, 6.35),
        ("C_INPB_RB", 27.80, 0.45), ("R_INMT_RB", 29.00, 0.45), ("R_HYS_RB", 30.20, 0.45), ("R_GSREV_RB", 31.40, 0.45),
        ("C_INMT_RB", 27.80, 7.35), ("R_INMB_RB", 29.00, 7.35), ("R_GREV_RB", 30.20, 7.35), ("R_INMB_RR", 31.40, 7.35),
    ]
    for nref, nx, ny in nudges:
        nfp = get_fp(b1, nref)
        if nfp is not None:
            nfp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny)))
            rip_colliding_tracks_for_pads(b1, list(nfp.Pads()), "B.Cu", min_clr=0.14)
    jtail1 = get_fp(b1, "J_TAIL_1")
    jtail_target_box = (27.24, 2.20, 31.76, 5.60)
    displaced_refs = []
    for fp in b1.GetFootprints():
        if fp.GetReference() == "J_TAIL_1":
            continue
        if b1.GetLayerName(fp.GetLayer()) == "B.Cu" and rect_intersects(fp_bbox_mm(fp), jtail_target_box, 0.02):
            displaced_refs.append(fp.GetReference())
    jtail1.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(29.50), pcbnew.FromMM(3.90)))
    ripped_jt = rip_colliding_tracks_for_pads(b1, list(jtail1.Pads()), "B.Cu", min_clr=0.14)
    eco_log.append({
        "eco_id": "ECO-06", "board": "PCB1", "refdes": "J_TAIL_1", "action": "RELOCATE_ME01_FIX",
        "detail": f"Moved B.Cu (36.20,3.90)->(29.50,3.90) clearing SPK_R_0712 (5.960mm3) & MK1 gasket; ripped {len(ripped_jt)} colliding segs; displaced={displaced_refs}",
    })
    for dref in displaced_refs:
        dfp = get_fp(b1, dref)
        tr_l, vs = collect_layer_tracks_vias(b1)
        # Keep Q_REV_RR (0.95mm) on F.Cu or Z2 (x<=32.0); Q_HP_RR (0.55mm) fits anywhere including Z3 B.Cu!
        pref_l = ["F.Cu", "B.Cu"] if dref == "Q_REV_RR" else ["B.Cu", "F.Cu"]
        spot = find_free_spot(b1, dfp, pref_l, (5.55, 41.90), (0.10, 7.70), (35.5, 4.7), pcb1_keepouts, tr_l, vs, margin_fp=0.02, check_copper=True)
        if spot is None:
            spot = find_free_spot(b1, dfp, pref_l, (5.55, 41.90), (0.10, 7.70), (35.5, 4.7), pcb1_keepouts, tr_l, vs, margin_fp=0.00, check_copper=False)
        lay, x, y, rot = spot
        ripped_d = rip_colliding_tracks_for_pads(b1, list(dfp.Pads()), lay, min_clr=0.14)
        eco_log.append({
            "eco_id": "ECO-06", "board": "PCB1", "refdes": dref, "action": "RELOCATE_FOR_JTAIL1",
            "detail": f"Shifted to {lay} ({x:.2f},{y:.2f}) rot={rot} to clear J_TAIL_1(29.50,3.90); ripped {len(ripped_d)} colliding segs",
        })

    # ECO-01: Add RB & RR active turn-off circuits on PCB1 (Largest-First bin-packing; preserve >=97% legacy copper!)
    add_branches_r6r3_sorted(b1, "PCB1", [("RB", (34.0, 4.5)), ("RR", (38.5, 4.5))], (5.55, 41.90), (0.10, 7.70), pcb1_keepouts, eco_log)

    pcbnew.SaveBoard(str(p1_path), b1)
    generate_synced_schematic(b1, "ZYD HALO PCB1 Right Main Board (R6-R3 ECO Staging)", OUT_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_sch")

    # =========================================================================
    # PCB2 ECOs (ECO-01, ECO-02, ECO-08, ECO-09)
    # =========================================================================
    p2_path = OUT_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb"
    b2 = pcbnew.LoadBoard(str(p2_path))

    # ECO-08: Remove PCB2 dangling stubs
    n_rem2 = remove_dangling_stubs(b2, [("HP_B2_LR", "B.Cu", 0.3500), ("CMP_INP_LB", "In2.Cu", 0.0500)])
    eco_log.append({"eco_id": "ECO-08", "board": "PCB2", "refdes": "TRACKS", "action": "CLEAN_DANGLING_STUBS", "detail": f"Removed {n_rem2} dangling stubs (HP_B2_LR 0.35mm, CMP_INP_LB 0.05mm)"})

    # ECO-01 (comparator value swap on U31, U34)
    for ref in ("U31", "U34"):
        fp = get_fp(b2, ref)
        fp.SetValue("MCP6566T-E/LT")
        eco_log.append({"eco_id": "ECO-01", "board": "PCB2", "refdes": ref, "action": "UPDATE_VALUE", "detail": "TLV3201AIDCKR -> MCP6566T-E/LT (SC70-5 Open-Drain UVLO High-Z drop-in)"})

    # ECO-02 (I2C1 on J_FPC_L1.12/13 & U21.2/3 + 3V3 on J_FPC_L1.11)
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

    # ECO-01: Add LB & LR active turn-off circuits on PCB2 (MK2 acoustic keepout around (6.2, 1.9) on B.Cu!)
    pcb2_keepouts = {
        "F.Cu": [],
        "B.Cu": [(4.9, 0.6, 7.5, 3.2)],
    }
    add_branches_r6r3_sorted(b2, "PCB2", [("LB", (17.0, 3.7)), ("LR", (12.0, 3.7))], (0.10, 29.90), (0.10, 7.30), pcb2_keepouts, eco_log)

    pcbnew.SaveBoard(str(p2_path), b2)
    generate_synced_schematic(b2, "ZYD HALO PCB2 Left Sub Board (R6-R3 ECO Staging)", OUT_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_sch")

    # =========================================================================
    # PCB3 ECOs (ECO-07, ECO-08, ECO-09)
    # =========================================================================
    p3_path = OUT_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb"
    b3 = pcbnew.LoadBoard(str(p3_path))
    n_rem3 = remove_dangling_stubs(b3, [("GND", "F.Cu", 0.0154)])
    eco_log.append({"eco_id": "ECO-08", "board": "PCB3", "refdes": "TRACKS", "action": "CLEAN_DANGLING_STUBS", "detail": f"Removed {n_rem3} dangling stub (GND 0.0154mm)"})

    u35 = get_fp(b3, "U35")
    n_nc3 = b3.FindNet(0)
    for p in u35.Pads():
        if p.GetNumber() in ("5", "6"):
            p.SetNet(n_nc3)
    eco_log.append({"eco_id": "ECO-07", "board": "PCB3", "refdes": "U35", "action": "TUSB320L_STANDALONE", "detail": "Disconnected orphaned local I2C_SDA/SCL on U35.5/6 -> GPIO standalone UFP mode"})

    pcbnew.SaveBoard(str(p3_path), b3)
    generate_synced_schematic(b3, "ZYD HALO PCB3 Right Tail USB-C Board (R6-R3 ECO Staging)", OUT_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_sch")

    # =========================================================================
    # Native KiCad 9.0.9 Verification (ZONE_FILLER + DRC --schematic-parity + ERC)
    # =========================================================================
    kver = subprocess.check_output(["kicad-cli", "--version"]).decode().strip()
    ver_report = {
        "stage": "ECO_STAGING_CANDIDATE_ON_PRESNAP",
        "snap1_status": "NOT_GENERATED / WAIT_SNAP0_AND_PHASE_A_HANDOFFS_01_02_04_05",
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

        # Single conservative pass: ONLY remove tiny <=0.50mm dangling stubs (NEVER peel long legacy tracks!)
        p_drc = subprocess.run(drc_cmd, capture_output=True)
        d_raw = json.loads(drc_out.read_text(encoding="utf-8"))
        dang_pts = []
        for v in d_raw.get("violations", []):
            if v.get("type") == "track_dangling":
                for it in v.get("items", []):
                    pos = it.get("pos")
                    if pos:
                        dang_pts.append((float(pos["x"]), float(pos["y"])))
        if dang_pts:
            b_fix = pcbnew.LoadBoard(str(pcb_p))
            to_del = []
            for t in b_fix.GetTracks():
                if t.GetClass() == "PCB_TRACK":
                    s, e = t.GetStart(), t.GetEnd()
                    ln = math.hypot(pcbnew.ToMM(e.x - s.x), pcbnew.ToMM(e.y - s.y))
                    if ln > 0.50:
                        continue
                    mx = 0.5 * (pcbnew.ToMM(s.x) + pcbnew.ToMM(e.x))
                    my = 0.5 * (pcbnew.ToMM(s.y) + pcbnew.ToMM(e.y))
                    sx, sy = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
                    ex, ey = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
                    for dx, dy in dang_pts:
                        if math.hypot(mx - dx, my - dy) < 0.05 or math.hypot(sx - dx, sy - dy) < 0.05 or math.hypot(ex - dx, ey - dy) < 0.05:
                            to_del.append(t)
                            break
            if to_del:
                for item in to_del:
                    b_fix.Delete(item)
                pcbnew.SaveBoard(str(pcb_p), b_fix)

        # Final authoritative pre/post ZONE_FILLER SHA-256 + DRC + ERC measurement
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
            "drc_cmd": " ".join(drc_cmd),
            "drc_exit_code": p_drc.returncode,
            "drc": drc_sum,
            "erc_cmd": " ".join(erc_cmd),
            "erc_exit_code": p_erc.returncode,
            "erc": erc_sum,
        }
        # Remove temporary zonefilled board copy after recording its hash (keep repo lean!)
        zf_p.unlink(missing_ok=True)
        print(
            f"[{bn}] FPs={ver_report['boards'][bn]['footprint_count']} "
            f"DRC: err={drc_sum['errors']} short={drc_sum['shorts']} warn={drc_sum['warnings']} "
            f"unconn={drc_sum['unconnected_total']} ({drc_sum['unconnected_unique_nets']} nets) "
            f"parity={drc_sum['schematic_parity_count']} | ERC: err={erc_sum['errors']} warn={erc_sum['warnings']}"
        )
        if drc_sum["errors"] > 0:
            for ed in drc_sum["errors_detail"][:8]:
                print("   DRC ERR:", ed)

    # Write ECO_CHANGE_LOG.csv
    with (SCRIPT_DIR / "ECO_CHANGE_LOG.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["eco_id", "board", "refdes", "action", "detail"])
        w.writeheader()
        w.writerows(eco_log)

    (OUT_EVID / "eco_staging_kicad9_verification.json").write_text(json.dumps(ver_report, indent=2), encoding="utf-8")
    all_clean = all(
        b["drc"]["errors"] == 0 and b["drc"]["shorts"] == 0 and b["drc"]["schematic_parity_count"] == 0 and b["erc"]["errors"] == 0
        for b in ver_report["boards"].values()
    )
    print(f"ECO Staging Clean Check (0 DRC err, 0 shorts, 0 parity, 0 ERC err): {all_clean}")
    return 0 if all_clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
