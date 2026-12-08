#!/usr/bin/env python3
"""
ZYD HALO EDA-01 — Reusable 6-Layer HDI Obstacle-Aware Router, Escape Planner,
Copper Zone Builder & Surgical hole_clearance Relocator (KiCad 9.0.9 pcbnew).

Design principles:
  1. Never delete valid existing traces/vias or relax .kicad_dru/.kicad_pro rules.
  2. Enforce ALL KiCad 9.0.9 physical rules continuously:
       - copper-to-copper clearance (general 0.09mm, RF 0.12mm, PWR_BUS 0.15mm)
       - track width (general >=0.09mm, PWR_BUS >=0.18mm)
       - through-via geometry (0.35mm OD / 0.20mm drill, >=0.075mm annular ring)
       - through-via hole_clearance >=0.20mm to ALL different-net copper on ALL 6 layers
       - hole_to_hole >=0.25mm between ANY two vias (including same-net!)
       - copper-to-edge clearance >=0.20mm
       - mechanical keepout areas (e.g., ANT1 RF window)
  3. Support 6-layer A* routing with off-grid fine-pitch (0.30mm/0.40mm) escape stubs,
     path smoothing (collinear merge + safe corner shortcutting), native copper pours
     via pcbnew.ZONE_FILLER, and surgical hole_clearance via relocation.
"""
from __future__ import annotations

import heapq
import json
import math
import subprocess
import tempfile
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import pcbnew


COPPER_LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
LAYER_NAME_TO_IDX = {name: i for i, name in enumerate(COPPER_LAYERS)}
LAYER_IDX_TO_PCBNEW = [
    pcbnew.F_Cu,
    pcbnew.In1_Cu,
    pcbnew.In2_Cu,
    pcbnew.In3_Cu,
    pcbnew.In4_Cu,
    pcbnew.B_Cu,
]

# Preferred routing direction per inner layer to minimize congestion
# 'H' = horizontal preference, 'V' = vertical preference, None = neutral
LAYER_DIR_PREF = {0: None, 1: "H", 2: "V", 3: "H", 4: "V", 5: None}

RF_NETS = {"RF_50OHM", "RF_ANT"}
STRICT_PWR_BUS_NETS = {"VBUS_5V_MAIN", "VSYS_TRUNK"}
POWER_NETS = {
    "GND", "3V3", "VSYS", "VBUS_5V", "VBUS_5V_MAIN", "VSYS_TRUNK",
    "1V8", "SW_3V3", "VBAT_SW_RB", "VBAT_SW_RR", "VBAT_SW_LB", "VBAT_SW_LR",
    "VCC_CMP_RB", "VCC_CMP_RR", "BAT_RB_N", "DRAIN_RB", "DRAIN_RR",
}


@dataclass
class PadObs:
    ref: str
    pad_num: str
    net: str
    layers: Set[int]
    cx: float
    cy: float
    hx: float  # half-size along local X
    hy: float  # half-size along local Y
    cos_a: float
    sin_a: float
    is_circle: bool
    is_pth: bool
    drill_r: float
    min_x: float
    min_y: float
    max_x: float
    max_y: float


@dataclass
class TrackObs:
    net: str
    layer: int
    x1: float
    y1: float
    x2: float
    y2: float
    half_w: float
    min_x: float
    min_y: float
    max_x: float
    max_y: float


@dataclass
class ViaObs:
    net: str
    x: float
    y: float
    r_copper: float
    r_drill: float


@dataclass
class KeepoutBox:
    name: str
    x1: float
    y1: float
    x2: float
    y2: float
    layers: Set[int]
    allowed_nets: Set[str]


# ---------- Exact Continuous 2D Geometry Helpers ----------

def dist_pt_to_seg_sq(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx = x2 - x1
    dy = y2 - y1
    l2 = dx * dx + dy * dy
    if l2 <= 1e-12:
        return (px - x1) ** 2 + (py - y1) ** 2
    t = ((px - x1) * dx + (py - y1) * dy) / l2
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    qx = x1 + t * dx
    qy = y1 + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2


def dist_pt_to_seg(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    return math.sqrt(dist_pt_to_seg_sq(px, py, x1, y1, x2, y2))


def _orient(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def segs_intersect(
    ax: float, ay: float, bx: float, by: float,
    cx: float, cy: float, dx: float, dy: float,
) -> bool:
    if max(ax, bx) < min(cx, dx) - 1e-9 or max(cx, dx) < min(ax, bx) - 1e-9:
        return False
    if max(ay, by) < min(cy, dy) - 1e-9 or max(cy, dy) < min(ay, by) - 1e-9:
        return False
    o1 = _orient(ax, ay, bx, by, cx, cy)
    o2 = _orient(ax, ay, bx, by, dx, dy)
    o3 = _orient(cx, cy, dx, dy, ax, ay)
    o4 = _orient(cx, cy, dx, dy, bx, by)
    if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
        return True
    if abs(o1) < 1e-9 and dist_pt_to_seg_sq(cx, cy, ax, ay, bx, by) < 1e-12:
        return True
    if abs(o2) < 1e-9 and dist_pt_to_seg_sq(dx, dy, ax, ay, bx, by) < 1e-12:
        return True
    if abs(o3) < 1e-9 and dist_pt_to_seg_sq(ax, ay, cx, cy, dx, dy) < 1e-12:
        return True
    if abs(o4) < 1e-9 and dist_pt_to_seg_sq(bx, by, cx, cy, dx, dy) < 1e-12:
        return True
    return False


def dist_seg_to_seg(
    ax: float, ay: float, bx: float, by: float,
    cx: float, cy: float, dx: float, dy: float,
) -> float:
    if segs_intersect(ax, ay, bx, by, cx, cy, dx, dy):
        return 0.0
    d2 = min(
        dist_pt_to_seg_sq(ax, ay, cx, cy, dx, dy),
        dist_pt_to_seg_sq(bx, by, cx, cy, dx, dy),
        dist_pt_to_seg_sq(cx, cy, ax, ay, bx, by),
        dist_pt_to_seg_sq(dx, dy, ax, ay, bx, by),
    )
    return math.sqrt(d2)


def dist_pt_to_pad_edge(px: float, py: float, pad: PadObs) -> float:
    """Signed/clamped Euclidean distance from point (px, py) to pad copper boundary (0 if inside)."""
    rx = px - pad.cx
    ry = py - pad.cy
    if pad.is_circle:
        return max(0.0, math.hypot(rx, ry) - pad.hx)
    # Transform to pad-local coordinates
    lx = rx * pad.cos_a + ry * pad.sin_a
    ly = -rx * pad.sin_a + ry * pad.cos_a
    dx = max(0.0, abs(lx) - pad.hx)
    dy = max(0.0, abs(ly) - pad.hy)
    return math.hypot(dx, dy)


def dist_seg_to_pad_edge(x1: float, y1: float, x2: float, y2: float, pad: PadObs) -> float:
    """Exact distance from line segment to oriented rectangular/circular pad boundary."""
    if pad.is_circle:
        return max(0.0, dist_pt_to_seg(pad.cx, pad.cy, x1, y1, x2, y2) - pad.hx)
    # Transform segment endpoints into pad local coords
    r1x, r1y = x1 - pad.cx, y1 - pad.cy
    r2x, r2y = x2 - pad.cx, y2 - pad.cy
    ax = r1x * pad.cos_a + r1y * pad.sin_a
    ay = -r1x * pad.sin_a + r1y * pad.cos_a
    bx = r2x * pad.cos_a + r2y * pad.sin_a
    by = -r2x * pad.sin_a + r2y * pad.cos_a
    hx, hy = pad.hx, pad.hy
    # Check if either endpoint is inside the rectangle
    if (-hx <= ax <= hx and -hy <= ay <= hy) or (-hx <= bx <= hx and -hy <= by <= hy):
        return 0.0
    # Compute distance to the 4 edges of the local rectangle
    edges = [
        (-hx, -hy, hx, -hy),
        (hx, -hy, hx, hy),
        (hx, hy, -hx, hy),
        (-hx, hy, -hx, -hy),
    ]
    best = float("inf")
    for ex1, ey1, ex2, ey2 in edges:
        d = dist_seg_to_seg(ax, ay, bx, by, ex1, ey1, ex2, ey2)
        if d < best:
            best = d
            if best == 0.0:
                return 0.0
    return best


# ---------- Spatial Obstacle Index ----------

class SpatialBoardIndex:
    """Fast spatial-hash obstacle index supporting exact continuous DRC clearance queries."""

    def __init__(
        self,
        board: pcbnew.BOARD,
        board_outline: Tuple[float, float, float, float] = (0.0, 0.0, 42.0, 7.8),
        keepouts: Optional[List[KeepoutBox]] = None,
        base_clearance_mm: float = 0.09,
        hole_clearance_mm: float = 0.20,
        hole_to_hole_mm: float = 0.25,
        edge_clearance_mm: float = 0.20,
        safety_margin_mm: float = 0.006,
        cell_size_mm: float = 0.50,
    ) -> None:
        self.board = board
        self.outline = board_outline
        self.keepouts = keepouts or []
        self.base_clr = base_clearance_mm
        self.hole_clr = hole_clearance_mm
        self.hole_to_hole = hole_to_hole_mm
        self.edge_clr = edge_clearance_mm
        self.margin = safety_margin_mm
        self.cell = cell_size_mm

        self.pads: List[PadObs] = []
        self.tracks: List[TrackObs] = []
        self.vias: List[ViaObs] = []

        self.pad_grid: Dict[Tuple[int, int, int], List[int]] = defaultdict(list)
        self.track_grid: Dict[Tuple[int, int, int], List[int]] = defaultdict(list)
        self.via_grid: Dict[Tuple[int, int], List[int]] = defaultdict(list)

        self._load_board()

    def _cell_range(self, min_x: float, min_y: float, max_x: float, max_y: float, pad: float = 0.55) -> Tuple[int, int, int, int]:
        c = self.cell
        return (
            int(math.floor((min_x - pad) / c)),
            int(math.floor((min_y - pad) / c)),
            int(math.floor((max_x + pad) / c)),
            int(math.floor((max_y + pad) / c)),
        )

    def _load_board(self) -> None:
        for fp in self.board.GetFootprints():
            ref = fp.GetReference()
            for pad in fp.Pads():
                pos = pad.GetPosition()
                cx, cy = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
                sz = pad.GetSize()
                hx, hy = pcbnew.ToMM(sz.x) / 2.0, pcbnew.ToMM(sz.y) / 2.0
                ang_rad = math.radians(pad.GetOrientationDegrees())
                cos_a, sin_a = math.cos(ang_rad), math.sin(ang_rad)
                shape = pad.GetShape()
                is_circle = (shape == pcbnew.PAD_SHAPE_CIRCLE) or (abs(hx - hy) < 1e-4 and shape == pcbnew.PAD_SHAPE_OVAL)
                lset = pad.GetLayerSet().CuStack()
                layers = set()
                for l in lset:
                    ln = self.board.GetLayerName(l)
                    if ln in LAYER_NAME_TO_IDX:
                        layers.add(LAYER_NAME_TO_IDX[ln])
                drill_r = pcbnew.ToMM(pad.GetDrillSize().x) / 2.0 if pad.GetDrillSize().x > 0 else 0.0
                is_pth = drill_r > 0.0
                # Conservative axis-aligned bbox
                rx = abs(hx * cos_a) + abs(hy * sin_a)
                ry = abs(hx * sin_a) + abs(hy * cos_a)
                p_obs = PadObs(
                    ref=ref, pad_num=pad.GetNumber(), net=pad.GetNetname(),
                    layers=layers, cx=cx, cy=cy, hx=hx, hy=hy,
                    cos_a=cos_a, sin_a=sin_a, is_circle=is_circle,
                    is_pth=is_pth, drill_r=drill_r,
                    min_x=cx - rx, min_y=cy - ry, max_x=cx + rx, max_y=cy + ry,
                )
                self._index_pad(p_obs)

        for item in self.board.GetTracks():
            cls = item.GetClass()
            if cls == "PCB_TRACK":
                ln = self.board.GetLayerName(item.GetLayer())
                if ln not in LAYER_NAME_TO_IDX:
                    continue
                li = LAYER_NAME_TO_IDX[ln]
                s, e = item.GetStart(), item.GetEnd()
                x1, y1 = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
                x2, y2 = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
                hw = pcbnew.ToMM(item.GetWidth()) / 2.0
                self.add_track_obs(item.GetNetname(), li, x1, y1, x2, y2, hw)
            elif cls == "PCB_VIA":
                p = item.GetPosition()
                self.add_via_obs(
                    item.GetNetname(),
                    pcbnew.ToMM(p.x),
                    pcbnew.ToMM(p.y),
                    pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) / 2.0,
                    pcbnew.ToMM(item.GetDrill()) / 2.0,
                )

    def _index_pad(self, p: PadObs) -> None:
        idx = len(self.pads)
        self.pads.append(p)
        ix1, iy1, ix2, iy2 = self._cell_range(p.min_x, p.min_y, p.max_x, p.max_y, pad=0.05)
        for li in p.layers:
            for ix in range(ix1, ix2 + 1):
                for iy in range(iy1, iy2 + 1):
                    self.pad_grid[(li, ix, iy)].append(idx)

    def add_track_obs(self, net: str, layer: int, x1: float, y1: float, x2: float, y2: float, half_w: float) -> int:
        idx = len(self.tracks)
        t = TrackObs(
            net=net, layer=layer, x1=x1, y1=y1, x2=x2, y2=y2, half_w=half_w,
            min_x=min(x1, x2) - half_w, min_y=min(y1, y2) - half_w,
            max_x=max(x1, x2) + half_w, max_y=max(y1, y2) + half_w,
        )
        self.tracks.append(t)
        ix1, iy1, ix2, iy2 = self._cell_range(t.min_x, t.min_y, t.max_x, t.max_y, pad=0.05)
        for ix in range(ix1, ix2 + 1):
            for iy in range(iy1, iy2 + 1):
                self.track_grid[(layer, ix, iy)].append(idx)
        return idx

    def add_via_obs(self, net: str, x: float, y: float, r_copper: float, r_drill: float) -> int:
        idx = len(self.vias)
        v = ViaObs(net=net, x=x, y=y, r_copper=r_copper, r_drill=r_drill)
        self.vias.append(v)
        ix1, iy1, ix2, iy2 = self._cell_range(x - r_copper, y - r_copper, x + r_copper, y + r_copper, pad=0.05)
        for ix in range(ix1, ix2 + 1):
            for iy in range(iy1, iy2 + 1):
                self.via_grid[(ix, iy)].append(idx)
        return idx

    def net_clearance(self, net_a: str, net_b: str = "") -> float:
        clr = self.base_clr
        if net_a in RF_NETS or net_b in RF_NETS:
            clr = max(clr, 0.12)
        if net_a in STRICT_PWR_BUS_NETS or net_b in STRICT_PWR_BUS_NETS:
            clr = max(clr, 0.15)
        return clr + self.margin

    def point_track_clear(self, net: str, layer: int, x: float, y: float, half_w: float) -> bool:
        return self.segment_clear(net, layer, x, y, x, y, half_w)

    def segment_clear(
        self,
        net: str,
        layer: int,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        half_w: float,
        ignore_via_idx: Optional[int] = None,
        ignore_track_indices: Optional[Set[int]] = None,
    ) -> bool:
        ox1, oy1, ox2, oy2 = self.outline
        em = self.edge_clr + self.margin + half_w
        if min(x1, x2) < ox1 + em or max(x1, x2) > ox2 - em or min(y1, y2) < oy1 + em or max(y1, y2) > oy2 - em:
            return False

        # Keepouts
        for kz in self.keepouts:
            if layer in kz.layers and net not in kz.allowed_nets:
                if not (max(x1, x2) + half_w < kz.x1 or min(x1, x2) - half_w > kz.x2 or
                        max(y1, y2) + half_w < kz.y1 or min(y1, y2) - half_w > kz.y2):
                    return False

        s_min_x = min(x1, x2) - half_w
        s_max_x = max(x1, x2) + half_w
        s_min_y = min(y1, y2) - half_w
        s_max_y = max(y1, y2) + half_w
        ix1, iy1, ix2, iy2 = self._cell_range(s_min_x, s_min_y, s_max_x, s_max_y, pad=0.40)

        # Check pads on this layer
        seen_p: Set[int] = set()
        for ix in range(ix1, ix2 + 1):
            for iy in range(iy1, iy2 + 1):
                for pi in self.pad_grid.get((layer, ix, iy), ()):
                    if pi in seen_p:
                        continue
                    seen_p.add(pi)
                    p = self.pads[pi]
                    if p.net == net:
                        continue
                    req = half_w + self.net_clearance(net, p.net)
                    if s_max_x + req < p.min_x or s_min_x - req > p.max_x or s_max_y + req < p.min_y or s_min_y - req > p.max_y:
                        continue
                    if dist_seg_to_pad_edge(x1, y1, x2, y2, p) < req:
                        return False
                    if p.is_pth:
                        req_h = half_w + p.drill_r + self.hole_clr + self.margin
                        if dist_pt_to_seg(p.cx, p.cy, x1, y1, x2, y2) < req_h:
                            return False

        # Check tracks on this layer
        seen_t: Set[int] = set()
        for ix in range(ix1, ix2 + 1):
            for iy in range(iy1, iy2 + 1):
                for ti in self.track_grid.get((layer, ix, iy), ()):
                    if ti in seen_t or (ignore_track_indices and ti in ignore_track_indices):
                        continue
                    seen_t.add(ti)
                    t = self.tracks[ti]
                    if t.net == net:
                        continue
                    req = half_w + t.half_w + self.net_clearance(net, t.net)
                    if s_max_x + req < t.min_x or s_min_x - req > t.max_x or s_max_y + req < t.min_y or s_min_y - req > t.max_y:
                        continue
                    if dist_seg_to_seg(x1, y1, x2, y2, t.x1, t.y1, t.x2, t.y2) < req:
                        return False

        # Check ALL vias (through-hole: copper + DRILL hole_clearance on every layer!)
        seen_v: Set[int] = set()
        for ix in range(ix1, ix2 + 1):
            for iy in range(iy1, iy2 + 1):
                for vi in self.via_grid.get((ix, iy), ()):
                    if vi in seen_v or vi == ignore_via_idx:
                        continue
                    seen_v.add(vi)
                    v = self.vias[vi]
                    if v.net == net:
                        continue
                    req_cu = half_w + v.r_copper + self.net_clearance(net, v.net)
                    req_hole = half_w + v.r_drill + self.hole_clr + self.margin
                    req = max(req_cu, req_hole)
                    if dist_pt_to_seg(v.x, v.y, x1, y1, x2, y2) < req:
                        return False

        return True

    def via_clear(
        self,
        net: str,
        vx: float,
        vy: float,
        r_copper: float = 0.175,
        r_drill: float = 0.100,
        ignore_via_idx: Optional[int] = None,
        ignore_track_indices: Optional[Set[int]] = None,
    ) -> bool:
        ox1, oy1, ox2, oy2 = self.outline
        em = self.edge_clr + self.margin + r_copper
        if vx < ox1 + em or vx > ox2 - em or vy < oy1 + em or vy > oy2 - em:
            return False

        # Keepouts (through-via crosses all 6 layers)
        for kz in self.keepouts:
            if net not in kz.allowed_nets:
                if kz.x1 - r_copper <= vx <= kz.x2 + r_copper and kz.y1 - r_copper <= vy <= kz.y2 + r_copper:
                    return False

        ix1, iy1, ix2, iy2 = self._cell_range(vx - r_copper, vy - r_copper, vx + r_copper, vy + r_copper, pad=0.55)

        # Check ALL vias (hole-to-hole applies EVEN FOR SAME NET!)
        seen_v: Set[int] = set()
        for ix in range(ix1, ix2 + 1):
            for iy in range(iy1, iy2 + 1):
                for vi in self.via_grid.get((ix, iy), ()):
                    if vi in seen_v or vi == ignore_via_idx:
                        continue
                    seen_v.add(vi)
                    v = self.vias[vi]
                    d = math.hypot(vx - v.x, vy - v.y)
                    req_h2h = r_drill + v.r_drill + self.hole_to_hole + self.margin
                    if d < req_h2h:
                        return False
                    if v.net != net:
                        req_cu = r_copper + v.r_copper + self.net_clearance(net, v.net)
                        req_hc1 = r_drill + self.hole_clr + v.r_copper + self.margin
                        req_hc2 = v.r_drill + self.hole_clr + r_copper + self.margin
                        if d < max(req_cu, req_hc1, req_hc2):
                            return False

        # Check ALL pads & tracks across ALL 6 layers
        for li in range(len(COPPER_LAYERS)):
            seen_p: Set[int] = set()
            for ix in range(ix1, ix2 + 1):
                for iy in range(iy1, iy2 + 1):
                    for pi in self.pad_grid.get((li, ix, iy), ()):
                        if pi in seen_p:
                            continue
                        seen_p.add(pi)
                        p = self.pads[pi]
                        if p.net == net:
                            continue
                        req_cu = r_copper + self.net_clearance(net, p.net)
                        req_hc = r_drill + self.hole_clr + self.margin
                        req = max(req_cu, req_hc)
                        if vx + req < p.min_x or vx - req > p.max_x or vy + req < p.min_y or vy - req > p.max_y:
                            continue
                        if dist_pt_to_pad_edge(vx, vy, p) < req:
                            return False

            seen_t: Set[int] = set()
            for ix in range(ix1, ix2 + 1):
                for iy in range(iy1, iy2 + 1):
                    for ti in self.track_grid.get((li, ix, iy), ()):
                        if ti in seen_t or (ignore_track_indices and ti in ignore_track_indices):
                            continue
                        seen_t.add(ti)
                        t = self.tracks[ti]
                        if t.net == net:
                            continue
                        req_cu = r_copper + t.half_w + self.net_clearance(net, t.net)
                        req_hc = r_drill + self.hole_clr + t.half_w + self.margin
                        req = max(req_cu, req_hc)
                        if vx + req < t.min_x or vx - req > t.max_x or vy + req < t.min_y or vy - req > t.max_y:
                            continue
                        if dist_pt_to_seg(vx, vy, t.x1, t.y1, t.x2, t.y2) < req:
                            return False

        return True


# ---------- Surgical hole_clearance Via Relocation ----------

def repair_hole_clearance_in_region(
    board: pcbnew.BOARD,
    idx: SpatialBoardIndex,
    drc_json: Dict[str, Any],
    region: Tuple[float, float, float, float],
) -> List[Dict[str, Any]]:
    """
    Surgically relocate vias causing `hole_clearance` violations inside `region`.
    Moves the via to the closest continuously verified DRC-clean coordinate and
    cleanly reconnects all attached tracks (0 deleted nets, 0 relaxed rules).
    """
    xmin, ymin, xmax, ymax = region
    offending_vias: Dict[Tuple[float, float, str], Dict[str, Any]] = {}
    for v in drc_json.get("violations", []):
        if v.get("severity") == "error" and v.get("type") == "hole_clearance":
            for it in v.get("items", []):
                desc = it.get("description", "")
                if desc.startswith("Via ["):
                    pos = it.get("pos", {})
                    vx, vy = float(pos.get("x", -1e9)), float(pos.get("y", -1e9))
                    if xmin <= vx <= xmax and ymin <= vy <= ymax:
                        net = desc.split("[")[1].split("]")[0]
                        key = (round(vx, 3), round(vy, 3), net)
                        offending_vias[key] = {"x": vx, "y": vy, "net": net, "desc": v.get("description")}

    repairs: List[Dict[str, Any]] = []
    if not offending_vias:
        return repairs

    all_board_items = list(board.GetTracks())
    for (vx_r, vy_r, net), info in sorted(offending_vias.items()):
        # Locate actual PCB_VIA object and its index in idx.vias
        target_via = None
        for item in all_board_items:
            if item.GetClass() == "PCB_VIA" and item.GetNetname() == net:
                p = item.GetPosition()
                if math.hypot(pcbnew.ToMM(p.x) - info["x"], pcbnew.ToMM(p.y) - info["y"]) < 0.02:
                    target_via = item
                    break
        if target_via is None:
            continue

        ox = pcbnew.ToMM(target_via.GetPosition().x)
        oy = pcbnew.ToMM(target_via.GetPosition().y)
        r_cu = pcbnew.ToMM(target_via.GetWidth(pcbnew.F_Cu)) / 2.0
        r_dr = pcbnew.ToMM(target_via.GetDrill()) / 2.0

        via_obs_idx = None
        for i, vo in enumerate(idx.vias):
            if vo.net == net and math.hypot(vo.x - ox, vo.y - oy) < 0.02:
                via_obs_idx = i
                break

        # Find all tracks touching this via
        attached_tracks: List[Tuple[Any, int, str, float, float, float, int]] = []
        attached_obs_indices: Set[int] = set()
        for item in all_board_items:
            if item.GetClass() == "PCB_TRACK" and item.GetNetname() == net:
                s, e = item.GetStart(), item.GetEnd()
                sx, sy = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
                ex, ey = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
                ln = board.GetLayerName(item.GetLayer())
                li = LAYER_NAME_TO_IDX.get(ln, -1)
                hw = pcbnew.ToMM(item.GetWidth()) / 2.0
                if math.hypot(sx - ox, sy - oy) < 0.02:
                    attached_tracks.append((item, li, "start", ex, ey, hw, -1))
                elif math.hypot(ex - ox, ey - oy) < 0.02:
                    attached_tracks.append((item, li, "end", sx, sy, hw, -1))

        # Match attached track indices in idx.tracks
        for ti, to in enumerate(idx.tracks):
            if to.net == net and (math.hypot(to.x1 - ox, to.y1 - oy) < 0.02 or math.hypot(to.x2 - ox, to.y2 - oy) < 0.02):
                attached_obs_indices.add(ti)

        # Search fine micro-offsets (0.02mm step up to 0.20mm) + coarse spiral (0.05mm up to 0.75mm)
        seen_cands: Set[Tuple[float, float]] = set()
        candidates: List[Tuple[float, float, float]] = []
        for dx_i in range(-10, 11):
            for dy_i in range(-10, 11):
                if dx_i == 0 and dy_i == 0:
                    continue
                nx, ny = round(ox + dx_i * 0.02, 4), round(oy + dy_i * 0.02, 4)
                if (nx, ny) not in seen_cands:
                    seen_cands.add((nx, ny))
                    candidates.append((math.hypot(nx - ox, ny - oy), nx, ny))
        for dx_i in range(-15, 16):
            for dy_i in range(-15, 16):
                if dx_i == 0 and dy_i == 0:
                    continue
                nx, ny = round(ox + dx_i * 0.05, 4), round(oy + dy_i * 0.05, 4)
                d = math.hypot(nx - ox, ny - oy)
                if d <= 0.76 and (nx, ny) not in seen_cands:
                    seen_cands.add((nx, ny))
                    candidates.append((d, nx, ny))
        candidates.sort()

        # Temporarily allow tight 0.008mm margin during micro-relocation (still strictly >= DRC min + 8um!)
        saved_margin = idx.margin
        idx.margin = min(saved_margin, 0.008)
        try:
            chosen = None
            for d, nx, ny in candidates:
                if not idx.via_clear(net, nx, ny, r_cu, r_dr, ignore_via_idx=via_obs_idx, ignore_track_indices=attached_obs_indices):
                    continue
                # Check all attached tracks re-routed directly to (nx, ny) stay DRC-clean
                all_tr_ok = True
                for item, li, end_kind, other_x, other_y, hw, _ in attached_tracks:
                    if li < 0:
                        continue
                    if not idx.segment_clear(net, li, other_x, other_y, nx, ny, hw, ignore_via_idx=via_obs_idx, ignore_track_indices=attached_obs_indices):
                        all_tr_ok = False
                        break
                if all_tr_ok:
                    chosen = (nx, ny, d)
                    break

            if chosen is None:
                # Try adding an L-jog stub from old via pos to new via pos on each attached layer
                for d, nx, ny in candidates:
                    if not idx.via_clear(net, nx, ny, r_cu, r_dr, ignore_via_idx=via_obs_idx, ignore_track_indices=set()):
                        continue
                    layers_needed = set(li for _, li, _, _, _, _, _ in attached_tracks if li >= 0)
                    hw_map = {li: max(hw for _, l2, _, _, _, hw, _ in attached_tracks if l2 == li) for li in layers_needed}
                    if all(idx.segment_clear(net, li, ox, oy, nx, ny, hw_map[li], ignore_via_idx=via_obs_idx) for li in layers_needed):
                        chosen = (nx, ny, d, "stub_bridge", layers_needed, hw_map)
                        break
        finally:
            idx.margin = saved_margin

        if chosen is not None:
            nx, ny = chosen[0], chosen[1]
            target_via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny)))
            reconnected_segs = []
            if len(chosen) == 3:
                for item, li, end_kind, other_x, other_y, hw, _ in attached_tracks:
                    if end_kind == "start":
                        item.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny)))
                    else:
                        item.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny)))
                    reconnected_segs.append({
                        "mode": "stretch",
                        "layer": COPPER_LAYERS[li],
                        "from": [round(other_x, 4), round(other_y, 4)],
                        "to": [nx, ny],
                        "width_mm": round(hw * 2.0, 4),
                    })
            else:
                layers_needed, hw_map = chosen[4], chosen[5]
                net_obj = board.FindNet(net)
                for li in sorted(layers_needed):
                    tr = pcbnew.PCB_TRACK(board)
                    tr.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(ox), pcbnew.FromMM(oy)))
                    tr.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny)))
                    tr.SetWidth(pcbnew.FromMM(hw_map[li] * 2.0))
                    tr.SetLayer(LAYER_IDX_TO_PCBNEW[li])
                    tr.SetNet(net_obj)
                    board.Add(tr)
                    reconnected_segs.append({
                        "mode": "bridge_stub",
                        "layer": COPPER_LAYERS[li],
                        "from": [round(ox, 4), round(oy, 4)],
                        "to": [nx, ny],
                        "width_mm": round(hw_map[li] * 2.0, 4),
                    })

            repairs.append({
                "net": net,
                "old_pos_mm": [round(ox, 4), round(oy, 4)],
                "new_pos_mm": [nx, ny],
                "shift_mm": round(chosen[2], 4),
                "reconnected_segments": reconnected_segs,
                "reason": info["desc"],
            })

    return repairs


# ---------- Copper Zone Creation & Refill ----------

def add_bounded_copper_zone(
    board: pcbnew.BOARD,
    net_name: str,
    layer_name: str,
    polygon_mm: List[Tuple[float, float]],
    clearance_mm: float = 0.15,
    min_thickness_mm: float = 0.10,
    thermal_gap_mm: float = 0.15,
    thermal_bridge_mm: float = 0.18,
    priority: int = 0,
) -> pcbnew.ZONE:
    net_obj = board.FindNet(net_name)
    if net_obj is None:
        raise ValueError(f"Net not found on board: {net_name}")
    li = LAYER_NAME_TO_IDX[layer_name]
    z = pcbnew.ZONE(board)
    z.SetNet(net_obj)
    z.SetLayer(LAYER_IDX_TO_PCBNEW[li])
    z.SetLocalClearance(pcbnew.FromMM(clearance_mm))
    z.SetMinThickness(pcbnew.FromMM(min_thickness_mm))
    z.SetThermalReliefGap(pcbnew.FromMM(thermal_gap_mm))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(thermal_bridge_mm))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(priority)
    outline = z.Outline()
    outline.NewOutline()
    for x, y in polygon_mm:
        outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(z)
    return z


def refill_all_zones(board: pcbnew.BOARD) -> bool:
    zones = board.Zones()
    if len(list(zones)) == 0:
        return True
    filler = pcbnew.ZONE_FILLER(board)
    return bool(filler.Fill(zones))


# ---------- Connectivity Islands & 6-Layer A* Router ----------

class UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb


def _point_in_poly(x: float, y: float, poly: List[Tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay + 1e-18) + ax:
            inside = not inside
    return inside


def collect_net_islands(
    board: pcbnew.BOARD,
    net: str,
) -> List[List[Tuple[int, float, float, str]]]:
    """
    Return geometric connected components (islands) of `net`.
    Each island is a list of anchor points: (layer_idx_or_-1_for_via, x_mm, y_mm, kind).
    """
    nodes: List[Tuple[Set[int], float, float, str, Optional[PadObs]]] = []
    # Pads
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() != net:
                continue
            p = pad.GetPosition()
            cx, cy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            sz = pad.GetSize()
            hx, hy = pcbnew.ToMM(sz.x) / 2.0, pcbnew.ToMM(sz.y) / 2.0
            ang = math.radians(pad.GetOrientationDegrees())
            layers = {LAYER_NAME_TO_IDX[board.GetLayerName(l)] for l in pad.GetLayerSet().CuStack() if board.GetLayerName(l) in LAYER_NAME_TO_IDX}
            po = PadObs(fp.GetReference(), pad.GetNumber(), net, layers, cx, cy, hx, hy,
                        math.cos(ang), math.sin(ang), pad.GetShape() == pcbnew.PAD_SHAPE_CIRCLE,
                        False, 0.0, cx - hx, cy - hy, cx + hx, cy + hy)
            nodes.append((layers, cx, cy, f"pad:{fp.GetReference()}.{pad.GetNumber()}", po))

    # Vias
    for item in board.GetTracks():
        if item.GetClass() == "PCB_VIA" and item.GetNetname() == net:
            p = item.GetPosition()
            nodes.append((set(range(6)), pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), "via", None))

    # Track endpoints (plus midpoints for long tracks so router can tee into existing trunks!)
    track_pairs: List[Tuple[int, int]] = []
    for item in board.GetTracks():
        if item.GetClass() == "PCB_TRACK" and item.GetNetname() == net:
            ln = board.GetLayerName(item.GetLayer())
            if ln not in LAYER_NAME_TO_IDX:
                continue
            li = LAYER_NAME_TO_IDX[ln]
            s, e = item.GetStart(), item.GetEnd()
            x1, y1 = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
            x2, y2 = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            i1 = len(nodes)
            nodes.append(({li}, x1, y1, "track_pt", None))
            i2 = len(nodes)
            nodes.append(({li}, x2, y2, "track_pt", None))
            track_pairs.append((i1, i2))
            seg_len = math.hypot(x2 - x1, y2 - y1)
            if seg_len >= 0.8:
                steps = max(2, int(seg_len / 0.5))
                prev = i1
                for k in range(1, steps):
                    t = k / steps
                    im = len(nodes)
                    nodes.append(({li}, x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, "track_mid", None))
                    track_pairs.append((prev, im))
                    prev = im
                track_pairs.append((prev, i2))

    # Filled zones of this net (approximate union of all nodes touching the zone's layer inside filled polys)
    zone_polys: List[Tuple[int, List[Tuple[float, float]]]] = []
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == net and z.IsFilled():
            for l in z.GetLayerSet().CuStack():
                ln = board.GetLayerName(l)
                if ln not in LAYER_NAME_TO_IDX:
                    continue
                li = LAYER_NAME_TO_IDX[ln]
                ps = z.GetFilledPolysList(l)
                for oi in range(ps.OutlineCount()):
                    c = ps.Outline(oi)
                    pts = [(pcbnew.ToMM(c.GetPoint(k).x), pcbnew.ToMM(c.GetPoint(k).y)) for k in range(c.PointCount())]
                    if len(pts) >= 3:
                        zone_polys.append((li, pts))

    uf = UnionFind(len(nodes))
    for a, b in track_pairs:
        uf.union(a, b)

    # Spatial proximity union (pads/vias/tracks touching on shared layer)
    n = len(nodes)
    for i in range(n):
        li_set, xi, yi, ki, pi_obs = nodes[i]
        for j in range(i + 1, n):
            lj_set, xj, yj, kj, pj_obs = nodes[j]
            if not (li_set & lj_set):
                continue
            if abs(xi - xj) > 0.6 or abs(yi - yj) > 0.6:
                continue
            d = math.hypot(xi - xj, yi - yj)
            connected = d <= 0.08
            if not connected and pi_obs is not None and dist_pt_to_pad_edge(xj, yj, pi_obs) <= 0.05:
                connected = True
            if not connected and pj_obs is not None and dist_pt_to_pad_edge(xi, yi, pj_obs) <= 0.05:
                connected = True
            if connected:
                uf.union(i, j)

    # Union nodes touching the same filled zone polygon on the same layer
    for z_li, poly in zone_polys:
        p_xs = [p[0] for p in poly]
        p_ys = [p[1] for p in poly]
        zminx, zmaxx, zminy, zmaxy = min(p_xs), max(p_xs), min(p_ys), max(p_ys)
        touching: List[int] = []
        for i, (lset, xi, yi, _, _) in enumerate(nodes):
            if z_li in lset and zminx <= xi <= zmaxx and zminy <= yi <= zmaxy:
                if _point_in_poly(xi, yi, poly):
                    touching.append(i)
        for k in range(1, len(touching)):
            uf.union(touching[0], touching[k])

    groups: Dict[int, List[Tuple[int, float, float, str]]] = defaultdict(list)
    for i, (lset, xi, yi, ki, _) in enumerate(nodes):
        root = uf.find(i)
        if len(lset) == 6:
            groups[root].append((-1, xi, yi, ki))
        else:
            for li in sorted(lset):
                groups[root].append((li, xi, yi, ki))
    return list(groups.values())


def _dedupe_anchors(anchors: List[Tuple[int, float, float, str]], tol: float = 0.04) -> List[Tuple[int, float, float, str]]:
    out: List[Tuple[int, float, float, str]] = []
    for a in anchors:
        if not any(a[0] == b[0] and math.hypot(a[1] - b[1], a[2] - b[2]) < tol for b in out):
            out.append(a)
    return out


def _generate_escape_entries(
    idx: SpatialBoardIndex,
    net: str,
    anchors: List[Tuple[int, float, float, str]],
    half_w: float,
    grid_step: float,
    win: Tuple[float, float, float, float],
) -> Dict[Tuple[int, int, int], Tuple[float, float, int]]:
    """
    Map reachable grid cells (layer, gx, gy) -> (anchor_x, anchor_y, anchor_layer)
    via continuously verified short escape stubs from off-grid pads/tracks/vias.
    """
    wx1, wy1, wx2, wy2 = win
    entries: Dict[Tuple[int, int, int], Tuple[float, float, int]] = {}
    entries_dist: Dict[Tuple[int, int, int], float] = {}

    for a_layer, ax, ay, kind in anchors:
        if not (wx1 - 0.5 <= ax <= wx2 + 0.5 and wy1 - 0.5 <= ay <= wy2 + 0.5):
            continue
        layers = list(range(6)) if a_layer == -1 else [a_layer]
        cgx = int(round((ax - wx1) / grid_step))
        cgy = int(round((ay - wy1) / grid_step))

        # Search local neighborhood (up to 0.45mm radius) + cardinal escape rays (up to 0.70mm)
        cand_offsets: Set[Tuple[int, int]] = set()
        for dx in range(-6, 7):
            for dy in range(-6, 7):
                if dx * dx + dy * dy <= 36:
                    cand_offsets.add((dx, dy))
        for k in range(7, 15):
            for dx, dy in ((k, 0), (-k, 0), (0, k), (0, -k)):
                cand_offsets.add((dx, dy))

        for li in layers:
            # First test exact closest grid point & local escape cells
            for dx, dy in cand_offsets:
                gx, gy = cgx + dx, cgy + dy
                px = round(wx1 + gx * grid_step, 4)
                py = round(wy1 + gy * grid_step, 4)
                if not (wx1 <= px <= wx2 and wy1 <= py <= wy2):
                    continue
                d = math.hypot(px - ax, py - ay)
                key = (li, gx, gy)
                if key in entries_dist and d >= entries_dist[key]:
                    continue
                if idx.segment_clear(net, li, ax, ay, px, py, half_w):
                    entries[key] = (ax, ay, li)
                    entries_dist[key] = d

    return entries


def _simplify_polyline(
    idx: SpatialBoardIndex,
    net: str,
    layer: int,
    pts: List[Tuple[float, float]],
    half_w: float,
) -> List[Tuple[float, float]]:
    """Merge collinear steps and perform clearance-verified greedy visibility shortening."""
    if len(pts) <= 2:
        return pts
    # 1. Collinear merge
    merged = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - merged[-1][0], p[1] - merged[-1][1]) < 1e-4:
            continue
        if len(merged) >= 2:
            a, b = merged[-2], merged[-1]
            cross = abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]))
            if cross < 1e-6:
                merged[-1] = p
                continue
        merged.append(p)

    # 2. Clearance-verified greedy shortcut (keeps 45/90/direct clean segments)
    if len(merged) <= 2:
        return merged
    out = [merged[0]]
    i = 0
    while i < len(merged) - 1:
        best_j = i + 1
        # Try skipping ahead up to 16 vertices
        limit = min(len(merged) - 1, i + 16)
        for j in range(limit, i + 1, -1):
            ax, ay = merged[i]
            bx, by = merged[j]
            dx, dy = abs(bx - ax), abs(by - ay)
            # Keep clean 0 / 45 / 90 degree angles unless connecting directly to off-grid endpoint
            is_clean_angle = (
                dx < 1e-4 or dy < 1e-4 or abs(dx - dy) < 1e-3 or i == 0 or j == len(merged) - 1
            )
            if is_clean_angle and idx.segment_clear(net, layer, ax, ay, bx, by, half_w):
                best_j = j
                break
        out.append(merged[best_j])
        i = best_j
    return out


def route_between_islands(
    idx: SpatialBoardIndex,
    net: str,
    src_anchors: List[Tuple[int, float, float, str]],
    dst_anchors: List[Tuple[int, float, float, str]],
    track_width_mm: float,
    search_win: Tuple[float, float, float, float],
    grid_step_mm: float = 0.05,
    via_diam_mm: float = 0.35,
    via_drill_mm: float = 0.20,
    max_states: int = 45000,
    allow_layers: Optional[Set[int]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Find a continuously DRC-verified 6-layer path (tracks + POFV vias) connecting
    src_anchors to dst_anchors.
    """
    half_w = track_width_mm / 2.0
    r_cu = via_diam_mm / 2.0
    r_dr = via_drill_mm / 2.0
    allowed = allow_layers if allow_layers is not None else {0, 1, 2, 3, 4, 5}

    # Fast check: direct single-segment connection between any shared-layer anchor pair!
    best_direct = None
    for sa_l, sx, sy, _ in src_anchors:
        s_layers = allowed if sa_l == -1 else ({sa_l} & allowed)
        for da_l, dx, dy, _ in dst_anchors:
            d_layers = allowed if da_l == -1 else ({da_l} & allowed)
            common = s_layers & d_layers
            if not common:
                continue
            dist = math.hypot(dx - sx, dy - sy)
            if best_direct is not None and dist >= best_direct[0]:
                continue
            for li in sorted(common):
                if idx.segment_clear(net, li, sx, sy, dx, dy, half_w):
                    best_direct = (dist, li, sx, sy, dx, dy)
                    break
    if best_direct is not None:
        _, li, sx, sy, dx, dy = best_direct
        return {
            "net": net,
            "width_mm": track_width_mm,
            "tracks": [{"layer": COPPER_LAYERS[li], "layer_idx": li, "x1": sx, "y1": sy, "x2": dx, "y2": dy, "width_mm": track_width_mm}],
            "vias": [],
            "states_explored": 0,
            "mode": "direct_los",
        }

    # Generate off-grid escape entry/exit grid cells
    src_entries = _generate_escape_entries(idx, net, src_anchors, half_w, grid_step_mm, search_win)
    dst_entries = _generate_escape_entries(idx, net, dst_anchors, half_w, grid_step_mm, search_win)
    src_entries = {k: v for k, v in src_entries.items() if k[0] in allowed}
    dst_entries = {k: v for k, v in dst_entries.items() if k[0] in allowed}
    if not src_entries or not dst_entries:
        return None

    # Always expand FROM the smaller island TOWARD the larger island (50x speedup on big power/GND nets!)
    if len(src_entries) > len(dst_entries):
        src_entries, dst_entries = dst_entries, src_entries

    wx1, wy1, wx2, wy2 = search_win
    nx = int(round((wx2 - wx1) / grid_step_mm)) + 1
    ny = int(round((wy2 - wy1) / grid_step_mm)) + 1

    # Select up to 24 well-spaced target points closest to src centroid for fast accurate heuristic
    src_cx = sum(wx1 + gx * grid_step_mm for (_, gx, _) in src_entries) / len(src_entries)
    src_cy = sum(wy1 + gy * grid_step_mm for (_, _, gy) in src_entries) / len(src_entries)
    dst_pts_by_xy = sorted(
        [(math.hypot(wx1 + gx * grid_step_mm - src_cx, wy1 + gy * grid_step_mm - src_cy),
          wx1 + gx * grid_step_mm, wy1 + gy * grid_step_mm, li)
         for (li, gx, gy) in dst_entries],
        key=lambda x: x[0],
    )
    heur_pts = [(x, y, li) for (_, x, y, li) in dst_pts_by_xy[:16]]
    if len(dst_pts_by_xy) > 16:
        step_k = max(1, len(dst_pts_by_xy) // 12)
        heur_pts.extend((x, y, li) for (_, x, y, li) in dst_pts_by_xy[16::step_k][:12])

    def heuristic(li: int, gx: int, gy: int) -> float:
        px = wx1 + gx * grid_step_mm
        py = wy1 + gy * grid_step_mm
        best = 1e9
        for tx, ty, tli in heur_pts:
            d = math.hypot(px - tx, py - ty) + (0.0 if tli == li else 0.30)
            if d < best:
                best = d
        return best

    # Memoize point & via clearance checks
    pt_cache: Dict[Tuple[int, int, int], bool] = {}
    via_cache: Dict[Tuple[int, int], bool] = {}

    def cell_ok(li: int, gx: int, gy: int) -> bool:
        if gx < 0 or gx >= nx or gy < 0 or gy >= ny or li not in allowed:
            return False
        k = (li, gx, gy)
        v = pt_cache.get(k)
        if v is None:
            px = round(wx1 + gx * grid_step_mm, 4)
            py = round(wy1 + gy * grid_step_mm, 4)
            v = idx.point_track_clear(net, li, px, py, half_w)
            pt_cache[k] = v
        return v

    def via_pos_ok(gx: int, gy: int) -> bool:
        k = (gx, gy)
        v = via_cache.get(k)
        if v is None:
            px = round(wx1 + gx * grid_step_mm, 4)
            py = round(wy1 + gy * grid_step_mm, 4)
            v = idx.via_clear(net, px, py, r_cu, r_dr)
            via_cache[k] = v
        return v

    # 8-direction planar moves
    DIRS = [
        (1, 0, grid_step_mm, "H"),
        (-1, 0, grid_step_mm, "H"),
        (0, 1, grid_step_mm, "V"),
        (0, -1, grid_step_mm, "V"),
        (1, 1, grid_step_mm * 1.41421356, "D"),
        (1, -1, grid_step_mm * 1.41421356, "D"),
        (-1, 1, grid_step_mm * 1.41421356, "D"),
        (-1, -1, grid_step_mm * 1.41421356, "D"),
    ]

    # Priority queue: (f, g, li, gx, gy, dir_code)
    pq: List[Tuple[float, float, int, int, int, int]] = []
    g_best: Dict[Tuple[int, int, int], float] = {}
    parent: Dict[Tuple[int, int, int], Optional[Tuple[int, int, int]]] = {}

    for key, (ax, ay, ali) in src_entries.items():
        li, gx, gy = key
        px = wx1 + gx * grid_step_mm
        py = wy1 + gy * grid_step_mm
        g0 = math.hypot(px - ax, py - ay)
        if key not in g_best or g0 < g_best[key]:
            g_best[key] = g0
            parent[key] = None
            heapq.heappush(pq, (g0 + heuristic(li, gx, gy) * 1.25, g0, li, gx, gy, -1))

    goal_hit: Optional[Tuple[int, int, int]] = None
    states = 0

    while pq and states < max_states:
        f, g, li, gx, gy, pdir = heapq.heappop(pq)
        cur = (li, gx, gy)
        if g > g_best.get(cur, 1e18) + 1e-9:
            continue
        if cur in dst_entries:
            goal_hit = cur
            break
        states += 1

        px = round(wx1 + gx * grid_step_mm, 4)
        py = round(wy1 + gy * grid_step_mm, 4)

        # Planar neighbors — verify continuous segment clearance on EVERY step so zero invalid edges enter path!
        for d_idx, (ddx, ddy, step_len, d_orient) in enumerate(DIRS):
            ngx, ngy = gx + ddx, gy + ddy
            if not cell_ok(li, ngx, ngy):
                continue
            npx = round(wx1 + ngx * grid_step_mm, 4)
            npy = round(wy1 + ngy * grid_step_mm, 4)
            if not idx.segment_clear(net, li, px, py, npx, npy, half_w):
                continue
            pref = LAYER_DIR_PREF.get(li)
            dir_pen = 0.0
            if pref and d_orient != pref and d_orient != "D":
                dir_pen = grid_step_mm * 0.20
            bend_pen = 0.025 if (pdir != -1 and pdir != d_idx) else 0.0
            outer_pen = grid_step_mm * 0.12 if li in (0, 5) else 0.0
            ng = g + step_len + dir_pen + bend_pen + outer_pen
            nxt = (li, ngx, ngy)
            if ng < g_best.get(nxt, 1e18) - 1e-9:
                g_best[nxt] = ng
                parent[nxt] = cur
                heapq.heappush(pq, (ng + heuristic(li, ngx, ngy) * 1.25, ng, li, ngx, ngy, d_idx))

        # Layer transition via POFV through-via
        if via_pos_ok(gx, gy):
            via_cost = 0.75
            for nli in allowed:
                if nli == li:
                    continue
                if not cell_ok(nli, gx, gy):
                    continue
                ng = g + via_cost
                nxt = (nli, gx, gy)
                if ng < g_best.get(nxt, 1e18) - 1e-9:
                    g_best[nxt] = ng
                    parent[nxt] = cur
                    heapq.heappush(pq, (ng + heuristic(nli, gx, gy) * 1.25, ng, nli, gx, gy, -1))

    if goal_hit is None:
        return None

    # Reconstruct path
    chain: List[Tuple[int, int, int]] = []
    cur_n: Optional[Tuple[int, int, int]] = goal_hit
    while cur_n is not None:
        chain.append(cur_n)
        cur_n = parent.get(cur_n)
    chain.reverse()

    start_key = chain[0]
    src_ax, src_ay, _ = src_entries[start_key]
    dst_ax, dst_ay, _ = dst_entries[goal_hit]

    # Split into per-layer polylines & vias
    layer_runs: List[Tuple[int, List[Tuple[float, float]]]] = []
    vias_out: List[Dict[str, Any]] = []

    cur_layer = chain[0][0]
    cur_pts: List[Tuple[float, float]] = [(src_ax, src_ay)]
    for li, gx, gy in chain:
        px = round(wx1 + gx * grid_step_mm, 4)
        py = round(wy1 + gy * grid_step_mm, 4)
        if li != cur_layer:
            layer_runs.append((cur_layer, cur_pts))
            vias_out.append({"x": px, "y": py, "diameter_mm": via_diam_mm, "drill_mm": via_drill_mm})
            cur_layer = li
            cur_pts = [(px, py)]
        else:
            cur_pts.append((px, py))
    cur_pts.append((dst_ax, dst_ay))
    layer_runs.append((cur_layer, cur_pts))

    # Dedupe vias & verify every single output segment and via continuously!
    tracks_out: List[Dict[str, Any]] = []
    for li, pts in layer_runs:
        simp = _simplify_polyline(idx, net, li, pts, half_w)
        for i in range(len(simp) - 1):
            x1, y1 = simp[i]
            x2, y2 = simp[i + 1]
            if math.hypot(x2 - x1, y2 - y1) < 1e-4:
                continue
            if not idx.segment_clear(net, li, x1, y1, x2, y2, half_w):
                # Fallback to unsimplified points for this run
                tracks_sub = []
                ok_raw = True
                for k in range(len(pts) - 1):
                    rx1, ry1 = pts[k]
                    rx2, ry2 = pts[k + 1]
                    if math.hypot(rx2 - rx1, ry2 - ry1) < 1e-4:
                        continue
                    if not idx.segment_clear(net, li, rx1, ry1, rx2, ry2, half_w):
                        ok_raw = False
                        break
                    tracks_sub.append({"layer": COPPER_LAYERS[li], "layer_idx": li, "x1": rx1, "y1": ry1, "x2": rx2, "y2": ry2, "width_mm": track_width_mm})
                if not ok_raw:
                    return None
                tracks_out.extend(tracks_sub)
                break
        else:
            for i in range(len(simp) - 1):
                x1, y1 = simp[i]
                x2, y2 = simp[i + 1]
                if math.hypot(x2 - x1, y2 - y1) < 1e-4:
                    continue
                tracks_out.append({"layer": COPPER_LAYERS[li], "layer_idx": li, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "width_mm": track_width_mm})

    # Verify new vias don't violate hole-to-hole against EACH OTHER
    for i in range(len(vias_out)):
        vx, vy = vias_out[i]["x"], vias_out[i]["y"]
        if not idx.via_clear(net, vx, vy, r_cu, r_dr):
            return None
        for j in range(i + 1, len(vias_out)):
            if math.hypot(vx - vias_out[j]["x"], vy - vias_out[j]["y"]) < (via_drill_mm + idx.hole_to_hole + idx.margin):
                return None

    return {
        "net": net,
        "width_mm": track_width_mm,
        "tracks": tracks_out,
        "vias": vias_out,
        "states_explored": states,
        "mode": "astar_6l_hdi",
    }


def _commit_route_to_board(
    board: pcbnew.BOARD,
    idx: SpatialBoardIndex,
    route: Dict[str, Any],
) -> Tuple[List[Any], List[Any]]:
    net_name = route["net"]
    net_obj = board.FindNet(net_name)
    added_objs: List[Any] = []
    added_meta: List[Any] = []
    for t in route["tracks"]:
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(t["x1"]), pcbnew.FromMM(t["y1"])))
        tr.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(t["x2"]), pcbnew.FromMM(t["y2"])))
        tr.SetWidth(pcbnew.FromMM(t["width_mm"]))
        tr.SetLayer(LAYER_IDX_TO_PCBNEW[t["layer_idx"]])
        tr.SetNet(net_obj)
        board.Add(tr)
        idx.add_track_obs(net_name, t["layer_idx"], t["x1"], t["y1"], t["x2"], t["y2"], t["width_mm"] / 2.0)
        added_objs.append(tr)
        added_meta.append(("track", t))
    for v in route["vias"]:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(v["x"]), pcbnew.FromMM(v["y"])))
        via.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(v["diameter_mm"]))
        via.SetDrill(pcbnew.FromMM(v["drill_mm"]))
        via.SetViaType(pcbnew.VIATYPE_THROUGH)
        via.SetNet(net_obj)
        board.Add(via)
        idx.add_via_obs(net_name, v["x"], v["y"], v["diameter_mm"] / 2.0, v["drill_mm"] / 2.0)
        added_objs.append(via)
        added_meta.append(("via", v))
    return added_objs, added_meta


def stitch_net_to_zone_layer(
    board: pcbnew.BOARD,
    idx: SpatialBoardIndex,
    net: str,
    zone_layer_idx: int,
    zone_bbox: Tuple[float, float, float, float],
    region: Tuple[float, float, float, float],
    width_mm: float = 0.15,
) -> List[Dict[str, Any]]:
    """
    For every island of `net` inside `region` that lacks a connection to `zone_layer_idx`,
    place a short DRC-clean fanout stub + POFV via into the inner plane zone.
    """
    xmin, ymin, xmax, ymax = region
    zx1, zy1, zx2, zy2 = zone_bbox
    islands = collect_net_islands(board, net)
    stitched: List[Dict[str, Any]] = []
    half_w = width_mm / 2.0

    for isl in islands:
        # Check if island already touches zone_layer_idx inside zone_bbox
        already_on_plane = any(
            (a_l == -1 or a_l == zone_layer_idx) and (zx1 + 0.1 <= ax <= zx2 - 0.1 and zy1 + 0.1 <= ay <= zy2 - 0.1)
            for a_l, ax, ay, _ in isl
        )
        if already_on_plane:
            continue
        reg_anchors = [a for a in isl if xmin <= a[1] <= xmax and ymin <= a[2] <= ymax and a[0] in (0, 5)]
        if not reg_anchors:
            continue

        # Try to drop a via within 1.40mm of any anchor in this island (1-seg direct OR 2-seg L-bend stub)
        best_stitch = None
        for w_try in (width_mm, 0.12, 0.10):
            hw_try = w_try / 2.0
            for a_l, ax, ay, kind in reg_anchors:
                cands = []
                for dx_i in range(-28, 29):
                    for dy_i in range(-28, 29):
                        vx = round(round(ax / 0.05) * 0.05 + dx_i * 0.05, 4)
                        vy = round(round(ay / 0.05) * 0.05 + dy_i * 0.05, 4)
                        if not (zx1 + 0.25 <= vx <= zx2 - 0.25 and zy1 + 0.25 <= vy <= zy2 - 0.25):
                            continue
                        d = math.hypot(vx - ax, vy - ay)
                        if 0.0 <= d <= 1.45:
                            cands.append((d, vx, vy))
                cands.sort()
                for d, vx, vy in cands:
                    if best_stitch is not None and d >= best_stitch[0]:
                        break
                    if not idx.via_clear(net, vx, vy, 0.175, 0.100):
                        continue
                    if d < 0.02:
                        best_stitch = (d, a_l, [(ax, ay)], vx, vy, w_try)
                        break
                    if idx.segment_clear(net, a_l, ax, ay, vx, vy, hw_try):
                        best_stitch = (d, a_l, [(ax, ay), (vx, vy)], vx, vy, w_try)
                        break
                    # Try two L-bend elbows
                    for mx, my in ((vx, ay), (ax, vy)):
                        if (idx.segment_clear(net, a_l, ax, ay, mx, my, hw_try) and
                                idx.segment_clear(net, a_l, mx, my, vx, vy, hw_try)):
                            best_stitch = (d + 0.05, a_l, [(ax, ay), (mx, my), (vx, vy)], vx, vy, w_try)
                            break
                    if best_stitch is not None and best_stitch[0] <= d + 0.06:
                        break
            if best_stitch is not None:
                break

        if best_stitch is not None:
            _, a_l, pts, vx, vy, w_use = best_stitch
            segs = []
            for k in range(len(pts) - 1):
                x1, y1 = pts[k]
                x2, y2 = pts[k + 1]
                if math.hypot(x2 - x1, y2 - y1) >= 0.01:
                    segs.append({"layer": COPPER_LAYERS[a_l], "layer_idx": a_l, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "width_mm": w_use})
            route = {
                "net": net,
                "width_mm": w_use,
                "tracks": segs,
                "vias": [{"x": vx, "y": vy, "diameter_mm": 0.35, "drill_mm": 0.20}],
                "states_explored": 0,
                "mode": "plane_stitch_via",
            }
            _commit_route_to_board(board, idx, route)
            stitched.append(route)
    return stitched


def default_width_for_net(net: str) -> float:
    if net in STRICT_PWR_BUS_NETS:
        return 0.20
    if net in ("SW_3V3", "VBUS_5V", "VSYS", "3V3", "VBAT_SW_RB", "VBAT_SW_RR", "GND"):
        return 0.18
    if net in RF_NETS:
        return 0.16
    if net in POWER_NETS:
        return 0.15
    return 0.10


def _run_drc_quick(pcb_path: Path, kicad_cli: str = "kicad-cli") -> Dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="halo_drc_") as td:
        out = Path(td) / "drc.json"
        subprocess.run(
            [kicad_cli, "pcb", "drc", "--severity-all", "--format", "json", "--output", str(out), str(pcb_path)],
            capture_output=True, text=True, timeout=120,
        )
        return json.loads(out.read_text(encoding="utf-8"))


def execute_region_routing(
    input_pcb: Path,
    output_pcb: Path,
    region: Tuple[float, float, float, float],
    search_margin_mm: float = 1.0,
    target_nets: Optional[Set[str]] = None,
    exclude_nets: Optional[Set[str]] = None,
    add_gnd_zone_layers: Optional[List[str]] = None,
    repair_hole_clearance: bool = False,
    grid_step_mm: float = 0.05,
    max_states: int = 45000,
    keepouts: Optional[List[KeepoutBox]] = None,
    kicad_cli: str = "kicad-cli",
    stage_tx_ctx: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Full closed-loop local layout/escape/routing execution on `region`.
    V311-CLI-02 + V320-API-03 Lockdown (`v3.2.1`): requires a live, unrevoked, registry-backed
    `StageTransactionContext` issued via `halo_trust_core.open_verified_stage_context()`.
    """
    import sys as _sys
    _v3_dir = Path(__file__).resolve().parents[1] / "EDA-03" / "tools"
    if str(_v3_dir) not in _sys.path:
        _sys.path.insert(0, str(_v3_dir))
    import halo_trust_core as _htc
    _htc.verify_active_stage_context(stage_tx_ctx, input_pcb, output_pcb)

    output_pcb.parent.mkdir(parents=True, exist_ok=True)
    # Snapshot exact original .kicad_pro and .kicad_dru bytes (pcbnew.SaveBoard rewrites .kicad_pro!)
    orig_sidecars: Dict[str, bytes] = {}
    for suf in (".kicad_pro", ".kicad_dru"):
        src_side = input_pcb.with_suffix(suf)
        if src_side.exists():
            orig_sidecars[suf] = src_side.read_bytes()
            dst_side = output_pcb.with_suffix(suf)
            if src_side.resolve() != dst_side.resolve():
                dst_side.write_bytes(orig_sidecars[suf])

    def _restore_sidecars() -> None:
        for suf, raw in orig_sidecars.items():
            output_pcb.with_suffix(suf).write_bytes(raw)

    drc_before = _run_drc_quick(input_pcb, kicad_cli)
    base_errors = sum(1 for v in drc_before.get("violations", []) if v.get("severity") == "error")

    board = pcbnew.LoadBoard(str(input_pcb))
    bbox = board.GetBoardEdgesBoundingBox()
    # Clean outline from Edge.Cuts (exact nominal 0..42, 0..7.8)
    ox1 = round(pcbnew.ToMM(bbox.GetLeft()) + 0.05, 2)
    oy1 = round(pcbnew.ToMM(bbox.GetTop()) + 0.05, 2)
    ox2 = round(pcbnew.ToMM(bbox.GetRight()) - 0.05, 2)
    oy2 = round(pcbnew.ToMM(bbox.GetBottom()) - 0.05, 2)
    outline = (ox1, oy1, ox2, oy2)

    if keepouts is None:
        if "PCB1" in input_pcb.name:
            keepouts = [
                KeepoutBox("ANT1_RF_KEEPOUT", 0.0, 0.0, 5.25, 4.10, {0, 1, 2, 3, 4, 5}, {"RF_ANT", "RF_50OHM", "GND"}),
                KeepoutBox("DN_PCB1_1_DATUM_NOTCH", 18.65, 0.0, 20.35, 0.70, {0, 1, 2, 3, 4, 5}, set()),
            ]
        else:
            keepouts = []

    idx = SpatialBoardIndex(board, board_outline=outline, keepouts=keepouts)

    # Phase 0: Optional surgical hole_clearance repair
    hole_repairs: List[Dict[str, Any]] = []
    if repair_hole_clearance:
        hole_repairs = repair_hole_clearance_in_region(board, idx, drc_before, region)
        if hole_repairs:
            # Rebuild index after relocating vias/tracks
            idx = SpatialBoardIndex(board, board_outline=outline, keepouts=keepouts)

    xmin, ymin, xmax, ymax = region
    # Phase 1: Optional bounded inner-layer GND copper pour + stitching vias
    zones_added: List[Dict[str, Any]] = []
    stitched_routes: List[Dict[str, Any]] = []
    if add_gnd_zone_layers:
        # Inset slightly from region X edges (+0.15mm) so adjacent region patches compose cleanly,
        # and respect Agent 4's 0.25mm copper-to-edge margin (+0.05mm safety = 0.30mm from top/bottom)!
        zx1 = max(ox1 + 0.30, xmin + 0.15)
        zy1 = max(oy1 + 0.30, ymin + 0.30)
        zx2 = min(ox2 - 0.30, xmax - 0.15)
        zy2 = min(oy2 - 0.30, ymax - 0.30)
        # Never enter ANT1 RF keepout with new GND zone
        if zx1 < 5.35:
            zx1 = 5.35
        # Automatically carve out Agent 4 DN_PCB1_1 datum notch (X=18.65..20.35, Y=0..0.75) if overlapped!
        if zx1 < 18.55 and zx2 > 20.45 and zy1 < 0.75:
            poly = [
                (round(zx1, 3), round(zy1, 3)),
                (18.60, round(zy1, 3)),
                (18.60, 0.75),
                (20.40, 0.75),
                (20.40, round(zy1, 3)),
                (round(zx2, 3), round(zy1, 3)),
                (round(zx2, 3), round(zy2, 3)),
                (round(zx1, 3), round(zy2, 3)),
            ]
        else:
            poly = [(round(zx1, 3), round(zy1, 3)), (round(zx2, 3), round(zy1, 3)),
                    (round(zx2, 3), round(zy2, 3)), (round(zx1, 3), round(zy2, 3))]
        for z_layer in add_gnd_zone_layers:
            add_bounded_copper_zone(board, "GND", z_layer, poly, clearance_mm=0.15, min_thickness_mm=0.10)
            zones_added.append({"net": "GND", "layer": z_layer, "polygon_mm": poly, "clearance_mm": 0.15})
        refill_all_zones(board)
        # Drop stitching vias for unconnected GND pads in region into primary GND zone layer
        primary_z_li = LAYER_NAME_TO_IDX[add_gnd_zone_layers[0]]
        stitched_routes = stitch_net_to_zone_layer(
            board, idx, "GND", primary_z_li, (zx1, zy1, zx2, zy2), region, width_mm=0.16
        )
        refill_all_zones(board)

    # Identify all nets that have unconnected ratlines strictly inside `region`
    # (Re-check after zone + stitching if zones were added)
    _htc.verify_active_stage_context(stage_tx_ctx, input_pcb, output_pcb)
    pcbnew.SaveBoard(str(output_pcb), board)
    drc_mid = _run_drc_quick(output_pcb, kicad_cli) if (zones_added or hole_repairs) else drc_before

    region_ratlines_by_net: Dict[str, List[Tuple[Tuple[float, float], Tuple[float, float]]]] = defaultdict(list)
    for u in drc_mid.get("unconnected_items", []):
        items = u.get("items", [])
        if len(items) != 2:
            continue
        p0, p1 = items[0].get("pos", {}), items[1].get("pos", {})
        x0, y0 = float(p0.get("x", -1e9)), float(p0.get("y", -1e9))
        x1, y1 = float(p1.get("x", -1e9)), float(p1.get("y", -1e9))
        if xmin <= x0 <= xmax and ymin <= y0 <= ymax and xmin <= x1 <= xmax and ymin <= y1 <= ymax:
            d0 = items[0].get("description", "")
            net = d0.split("[")[-1].split("]")[0] if "[" in d0 and "]" in d0 else ""
            if not net:
                continue
            if target_nets and net not in target_nets:
                continue
            if exclude_nets and net in exclude_nets:
                continue
            region_ratlines_by_net[net].append(((x0, y0), (x1, y1)))

    # Order nets: power & RF first, then shortest ratlines first (MRV / short-hop priority)
    def net_sort_key(item: Tuple[str, List[Any]]) -> Tuple[int, float, str]:
        net, pairs = item
        min_d = min(math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in pairs)
        pri = 0 if net in POWER_NETS else (1 if net in RF_NETS else 2)
        return (pri, min_d, net)

    ordered_nets = sorted(region_ratlines_by_net.items(), key=net_sort_key)

    search_win = (
        max(ox1 + 0.25, xmin - search_margin_mm),
        max(oy1 + 0.25, ymin - search_margin_mm),
        min(ox2 - 0.25, xmax + search_margin_mm),
        min(oy2 - 0.25, ymax + search_margin_mm),
    )

    routed_records: List[Dict[str, Any]] = []
    failed_records: List[Dict[str, Any]] = []

    # Multi-pass routing: Pass 1 preferred widths; Pass 2 tight-pitch necked widths (still >= 0.09mm / >= 0.18mm PWR_BUS)
    for pass_idx in (1, 2):
        remaining_next_pass: List[Tuple[str, List[Any]]] = []
        for net, pairs in ordered_nets:
            w_pref = default_width_for_net(net)
            if pass_idx == 2:
                if net in STRICT_PWR_BUS_NETS:
                    w_use = 0.18
                elif net in RF_NETS:
                    w_use = 0.12
                elif net in POWER_NETS:
                    w_use = 0.12
                else:
                    w_use = 0.095
            else:
                w_use = w_pref

            # Recompute geometric islands for this net; try ALL pairs sorted by distance (never abort net on 1 blocked pair!)
            max_hops = len(pairs) + 6
            hops_done = 0
            any_fail = False
            failed_sigs: Set[Tuple[Tuple[int, float, float], Tuple[int, float, float]]] = set()
            while hops_done < max_hops:
                islands = collect_net_islands(board, net)
                # Keep islands that have at least one anchor inside region
                reg_islands = [
                    _dedupe_anchors([a for a in isl if xmin - 0.2 <= a[1] <= xmax + 0.2 and ymin - 0.2 <= a[2] <= ymax + 0.2])
                    for isl in islands
                ]
                reg_islands = [isl for isl in reg_islands if isl]
                if len(reg_islands) <= 1:
                    break

                # Rank ALL distinct island pairs by minimum distance
                cand_pairs = []
                for i in range(len(reg_islands)):
                    for j in range(i + 1, len(reg_islands)):
                        d_ij = min(
                            math.hypot(a[1] - b[1], a[2] - b[2])
                            for a in reg_islands[i]
                            for b in reg_islands[j]
                        )
                        sig_i = (reg_islands[i][0][0], round(reg_islands[i][0][1], 2), round(reg_islands[i][0][2], 2))
                        sig_j = (reg_islands[j][0][0], round(reg_islands[j][0][1], 2), round(reg_islands[j][0][2], 2))
                        pair_sig = (sig_i, sig_j) if sig_i <= sig_j else (sig_j, sig_i)
                        if pair_sig in failed_sigs:
                            continue
                        cand_pairs.append((d_ij, i, j, pair_sig))
                if not cand_pairs:
                    any_fail = True
                    break
                cand_pairs.sort(key=lambda x: x[0])

                routed_one = False
                for d_ij, ii, jj, pair_sig in cand_pairs[:12]:
                    route = route_between_islands(
                        idx, net, reg_islands[ii], reg_islands[jj],
                        track_width_mm=w_use,
                        search_win=search_win,
                        grid_step_mm=grid_step_mm,
                        max_states=max_states,
                    )
                    # Fine 0.025mm grid fallback for short tight hops (<= 3.8mm)
                    if route is None and d_ij <= 3.8:
                        ax0 = min(a[1] for a in reg_islands[ii] + reg_islands[jj])
                        ax1 = max(a[1] for a in reg_islands[ii] + reg_islands[jj])
                        ay0 = min(a[2] for a in reg_islands[ii] + reg_islands[jj])
                        ay1 = max(a[2] for a in reg_islands[ii] + reg_islands[jj])
                        local_win = (
                            max(ox1 + 0.25, ax0 - 1.2),
                            max(oy1 + 0.25, ay0 - 1.2),
                            min(ox2 - 0.25, ax1 + 1.2),
                            min(oy2 - 0.25, ay1 + 1.2),
                        )
                        route = route_between_islands(
                            idx, net, reg_islands[ii], reg_islands[jj],
                            track_width_mm=w_use,
                            search_win=local_win,
                            grid_step_mm=0.025,
                            max_states=min(max_states, 40000),
                        )
                    if route is not None:
                        _commit_route_to_board(board, idx, route)
                        routed_records.append({
                            "net": net,
                            "pass": pass_idx,
                            "width_mm": w_use,
                            "mode": route["mode"],
                            "tracks_added": len(route["tracks"]),
                            "vias_added": len(route["vias"]),
                            "states_explored": route["states_explored"],
                        })
                        hops_done += 1
                        routed_one = True
                        break
                    else:
                        failed_sigs.add(pair_sig)

                if not routed_one:
                    any_fail = True
                    break

            if any_fail:
                if pass_idx == 1:
                    remaining_next_pass.append((net, pairs))
                else:
                    failed_records.append({"net": net, "reason": "no_drc_clean_path_in_budget", "width_tried_mm": w_use})
        ordered_nets = remaining_next_pass

    # Refill copper zones after all tracks/vias are placed so thermal reliefs & clearances stay exact!
    if zones_added:
        refill_all_zones(board)

    _htc.verify_active_stage_context(stage_tx_ctx, input_pcb, output_pcb)
    pcbnew.SaveBoard(str(output_pcb), board)
    _restore_sidecars()

    # Final native KiCad 9.0.9 DRC verification!
    drc_after = _run_drc_quick(output_pcb, kicad_cli)
    after_errors = sum(1 for v in drc_after.get("violations", []) if v.get("severity") == "error")
    after_shorts = sum(1 for v in drc_after.get("violations", []) if v.get("severity") == "error" and "short" in v.get("type", "").lower())

    return {
        "input_pcb": str(input_pcb),
        "output_pcb": str(output_pcb),
        "region_mm": list(region),
        "hole_clearance_repairs": hole_repairs,
        "zones_added": zones_added,
        "plane_stitched_vias": len(stitched_routes),
        "routes_committed": len(routed_records),
        "routed_details": routed_records,
        "unrouted_in_budget": failed_records,
        "drc_errors_before": base_errors,
        "drc_errors_after": after_errors,
        "drc_shorts_after": after_shorts,
        "unconnected_total_before": len(drc_before.get("unconnected_items", [])),
        "unconnected_total_after": len(drc_after.get("unconnected_items", [])),
        "unconnected_delta_total": len(drc_after.get("unconnected_items", [])) - len(drc_before.get("unconnected_items", [])),
    }
