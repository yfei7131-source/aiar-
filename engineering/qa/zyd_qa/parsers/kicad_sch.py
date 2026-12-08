"""Native KiCad 7/8/9/10 schematic (.kicad_sch) parser with exact geometric connectivity tracing."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from ..sexp import (
    find_children,
    find_first,
    get_properties,
    get_scalar,
    is_tag,
    parse_at,
    parse_sexp,
    parse_xy,
)


@dataclass
class LibPin:
    number: str
    name: str
    electrical_type: str
    graphic_style: str
    x: float
    y: float
    angle: float
    length: float
    unit: int = 1


@dataclass
class LibSymbol:
    lib_id: str
    is_power: bool = False
    in_bom: bool = True
    on_board: bool = True
    extends: Optional[str] = None
    pins: List[LibPin] = field(default_factory=list)


@dataclass
class SchSymbol:
    reference: str
    value: str
    lib_id: str
    footprint: str
    mpn: str
    x: float
    y: float
    rot: float
    mirror: Optional[str]
    unit: int
    dnp: bool
    in_bom: bool
    on_board: bool
    is_power: bool
    uuid: str
    properties: Dict[str, str] = field(default_factory=dict)
    pin_numbers: List[str] = field(default_factory=list)
    pin_nets: Dict[str, Optional[str]] = field(default_factory=dict)
    pin_types: Dict[str, str] = field(default_factory=dict)
    pin_names: Dict[str, str] = field(default_factory=dict)
    pin_no_connect: Dict[str, bool] = field(default_factory=dict)
    pin_coords: Dict[str, Tuple[float, float]] = field(default_factory=dict)


@dataclass
class SchLabel:
    kind: str  # label | global_label | hierarchical_label
    text: str
    x: float
    y: float
    rot: float
    uuid: str
    connected_to_wire_or_pin: bool = False
    connected_pin_count: int = 0


@dataclass
class SchWire:
    x1: float
    y1: float
    x2: float
    y2: float
    uuid: str


@dataclass
class ParsedSchematic:
    path: Path
    version: str
    generator: str
    uuid: str
    title: str
    lib_symbols: Dict[str, LibSymbol] = field(default_factory=dict)
    symbols: List[SchSymbol] = field(default_factory=list)
    power_symbols: List[SchSymbol] = field(default_factory=list)
    wires: List[SchWire] = field(default_factory=list)
    junctions: List[Tuple[float, float]] = field(default_factory=list)
    labels: List[SchLabel] = field(default_factory=list)
    no_connects: List[Tuple[float, float]] = field(default_factory=list)
    nets: Dict[str, List[Tuple[str, str]]] = field(default_factory=dict)  # net -> [(ref, pin_num)]
    detached_labels: List[SchLabel] = field(default_factory=list)
    single_ended_labels: List[SchLabel] = field(default_factory=list)
    unconnected_pins: List[Dict[str, object]] = field(default_factory=list)
    direct_pin_to_pin_clusters: int = 0
    total_connected_clusters: int = 0


def _pt_key(x: float, y: float) -> Tuple[int, int]:
    """Quantize sheet coordinate to 0.01 mm grid for robust connectivity matching."""
    return (int(round(x * 100.0)), int(round(y * 100.0)))


def _point_on_segment(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float, tol: float = 0.02
) -> bool:
    min_x, max_x = (x1, x2) if x1 <= x2 else (x2, x1)
    min_y, max_y = (y1, y2) if y1 <= y2 else (y2, y1)
    if px < min_x - tol or px > max_x + tol or py < min_y - tol or py > max_y + tol:
        return False
    dx = x2 - x1
    dy = y2 - y1
    seg_len = math.hypot(dx, dy)
    if seg_len < 1e-9:
        return math.hypot(px - x1, py - y1) <= tol
    dist = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / seg_len
    return dist <= tol


def _transform_pin(
    sx: float, sy: float, srot: float, mirror: Optional[str], px: float, py: float
) -> Tuple[float, float]:
    """Transform KiCad library symbol pin (Y-up) into sheet coordinate space (Y-down)."""
    x, y = px, py
    if mirror == "x":
        y = -y
    elif mirror == "y":
        x = -x
    rad = math.radians(srot)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    rx = x * cos_a - y * sin_a
    ry = x * sin_a + y * cos_a
    return (round(sx + rx, 4), round(sy - ry, 4))


class _UnionFind:
    def __init__(self) -> None:
        self.parent: Dict[object, object] = {}

    def find(self, x: object) -> object:
        if x not in self.parent:
            self.parent[x] = x
            return x
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: object, b: object) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb


def _parse_lib_symbols(root: List) -> Dict[str, LibSymbol]:
    out: Dict[str, LibSymbol] = {}
    lib_node = find_first(root, "lib_symbols")
    if not lib_node:
        return out

    for sym_node in find_children(lib_node, "symbol"):
        if len(sym_node) < 2 or not isinstance(sym_node[1], str):
            continue
        lib_id = sym_node[1]
        is_power = find_first(sym_node, "power") is not None
        in_bom = (get_scalar(sym_node, "in_bom", "yes") or "yes").lower() == "yes"
        on_board = (get_scalar(sym_node, "on_board", "yes") or "yes").lower() == "yes"
        extends = get_scalar(sym_node, "extends")
        pins: List[LibPin] = []

        # Collect pins directly or inside sub-unit symbols (<name>_<unit>_<style>)
        sub_nodes = [sym_node] + find_children(sym_node, "symbol")
        for sub in sub_nodes:
            unit_num = 1
            if sub is not sym_node and len(sub) >= 2 and isinstance(sub[1], str):
                parts = sub[1].rsplit("_", 2)
                if len(parts) == 3 and parts[1].isdigit():
                    unit_num = int(parts[1])
            for pin_node in find_children(sub, "pin"):
                if len(pin_node) < 3:
                    continue
                elec_type = str(pin_node[1])
                graphic = str(pin_node[2])
                at = parse_at(find_first(pin_node, "at"))
                if at is None:
                    continue
                length_s = get_scalar(pin_node, "length", "0")
                try:
                    length = float(length_s or 0.0)
                except ValueError:
                    length = 0.0
                pname = get_scalar(pin_node, "name", "") or ""
                pnum = get_scalar(pin_node, "number", "") or ""
                pins.append(
                    LibPin(
                        number=pnum,
                        name=pname,
                        electrical_type=elec_type,
                        graphic_style=graphic,
                        x=at[0],
                        y=at[1],
                        angle=at[2],
                        length=length,
                        unit=unit_num,
                    )
                )

        out[lib_id] = LibSymbol(
            lib_id=lib_id,
            is_power=is_power,
            in_bom=in_bom,
            on_board=on_board,
            extends=extends,
            pins=pins,
        )

    # Resolve (extends ...) inheritance within same library
    for lib_id, lsym in out.items():
        if lsym.extends and not lsym.pins:
            prefix = lib_id.split(":", 1)[0] + ":" if ":" in lib_id else ""
            parent = out.get(prefix + lsym.extends) or out.get(lsym.extends)
            if parent:
                lsym.pins = list(parent.pins)
    return out


def parse_kicad_sch(path: Path) -> ParsedSchematic:
    """Parse a KiCad .kicad_sch file and resolve pin-to-net connectivity."""
    text = path.read_text(encoding="utf-8", errors="replace")
    root = parse_sexp(text)
    if not is_tag(root, "kicad_sch"):
        raise ValueError(f"Not a valid kicad_sch file: {path}")

    version = get_scalar(root, "version", "") or ""
    generator = get_scalar(root, "generator", "") or ""
    sch_uuid = get_scalar(root, "uuid", "") or ""
    title_block = find_first(root, "title_block")
    title = get_scalar(title_block, "title", "") if title_block else ""

    lib_symbols = _parse_lib_symbols(root)

    # Parse wires
    wires: List[SchWire] = []
    for wnode in find_children(root, "wire"):
        pts_node = find_first(wnode, "pts")
        if not pts_node:
            continue
        xys = [parse_xy(p) for p in find_children(pts_node, "xy")]
        xys = [p for p in xys if p is not None]
        wuuid = get_scalar(wnode, "uuid", "") or ""
        for idx in range(len(xys) - 1):
            wires.append(SchWire(xys[idx][0], xys[idx][1], xys[idx + 1][0], xys[idx + 1][1], wuuid))

    # Parse junctions
    junctions: List[Tuple[float, float]] = []
    for jnode in find_children(root, "junction"):
        at = parse_at(find_first(jnode, "at"))
        if at:
            junctions.append((at[0], at[1]))

    # Parse no_connects
    no_connects: List[Tuple[float, float]] = []
    nc_keys: Set[Tuple[int, int]] = set()
    for nc in find_children(root, "no_connect"):
        at = parse_at(find_first(nc, "at"))
        if at:
            no_connects.append((at[0], at[1]))
            nc_keys.add(_pt_key(at[0], at[1]))

    # Parse labels (local, global, hierarchical)
    labels: List[SchLabel] = []
    for lkind in ("label", "global_label", "hierarchical_label"):
        for lnode in find_children(root, lkind):
            if len(lnode) < 2 or not isinstance(lnode[1], str):
                continue
            at = parse_at(find_first(lnode, "at"))
            if not at:
                continue
            labels.append(
                SchLabel(
                    kind=lkind,
                    text=lnode[1],
                    x=at[0],
                    y=at[1],
                    rot=at[2],
                    uuid=get_scalar(lnode, "uuid", "") or "",
                )
            )

    # Parse placed symbols
    symbols: List[SchSymbol] = []
    power_symbols: List[SchSymbol] = []
    for snode in find_children(root, "symbol"):
        lib_id = get_scalar(snode, "lib_id", "") or ""
        if not lib_id:
            continue
        at = parse_at(find_first(snode, "at"))
        if not at:
            continue
        mirror = get_scalar(snode, "mirror")
        unit_s = get_scalar(snode, "unit", "1")
        try:
            unit = int(unit_s or 1)
        except ValueError:
            unit = 1
        dnp = (get_scalar(snode, "dnp", "no") or "no").lower() == "yes"
        in_bom = (get_scalar(snode, "in_bom", "yes") or "yes").lower() == "yes"
        on_board = (get_scalar(snode, "on_board", "yes") or "yes").lower() == "yes"
        suuid = get_scalar(snode, "uuid", "") or ""
        props = get_properties(snode)
        ref = props.get("Reference", "")
        # Resolve KiCad 7/8/9 instances override if present
        inst_node = find_first(snode, "instances")
        if inst_node:
            for proj_node in find_children(inst_node, "project"):
                for path_node in find_children(proj_node, "path"):
                    inst_ref = get_scalar(path_node, "reference")
                    if inst_ref:
                        ref = inst_ref
                        break

        val = props.get("Value", "")
        fp = props.get("Footprint", "")
        mpn = props.get("MPN", props.get("PartNumber", ""))

        lsym = lib_symbols.get(lib_id)
        is_power = bool((lsym and lsym.is_power) or ref.startswith("#PWR") or ref.startswith("#FLG"))

        pin_numbers_inst = [p[1] for p in find_children(snode, "pin") if len(p) >= 2 and isinstance(p[1], str)]

        sym_obj = SchSymbol(
            reference=ref,
            value=val,
            lib_id=lib_id,
            footprint=fp,
            mpn=mpn,
            x=at[0],
            y=at[1],
            rot=at[2],
            mirror=mirror,
            unit=unit,
            dnp=dnp,
            in_bom=in_bom,
            on_board=on_board,
            is_power=is_power,
            uuid=suuid,
            properties=props,
            pin_numbers=pin_numbers_inst,
        )

        # Resolve library pins for this unit (unit 0 means shared across all units)
        if lsym:
            for lp in lsym.pins:
                if lp.unit not in (0, unit):
                    continue
                px, py = _transform_pin(at[0], at[1], at[2], mirror, lp.x, lp.y)
                sym_obj.pin_coords[lp.number] = (px, py)
                sym_obj.pin_types[lp.number] = lp.electrical_type
                sym_obj.pin_names[lp.number] = lp.name
                sym_obj.pin_no_connect[lp.number] = _pt_key(px, py) in nc_keys
                sym_obj.pin_nets[lp.number] = None
            if not sym_obj.pin_numbers:
                sym_obj.pin_numbers = [lp.number for lp in lsym.pins if lp.unit in (0, unit)]

        if is_power:
            power_symbols.append(sym_obj)
        else:
            symbols.append(sym_obj)

    # Build geometric connectivity graph
    uf = _UnionFind()
    wire_endpoints: Set[Tuple[int, int]] = set()
    pin_points: Dict[Tuple[int, int], List[Tuple[str, str]]] = {}

    for w in wires:
        k1 = _pt_key(w.x1, w.y1)
        k2 = _pt_key(w.x2, w.y2)
        wire_endpoints.add(k1)
        wire_endpoints.add(k2)
        uf.union(k1, k2)

    # Register pins on coordinates
    for sym in symbols:
        for pnum, (px, py) in sym.pin_coords.items():
            pk = _pt_key(px, py)
            pin_points.setdefault(pk, []).append((sym.reference, pnum))
            uf.find(pk)

    # Power symbols attach their Value net to their pin coordinate
    power_net_at_pt: Dict[Tuple[int, int], Set[str]] = {}
    for psym in power_symbols:
        for _, (px, py) in psym.pin_coords.items():
            pk = _pt_key(px, py)
            uf.find(pk)
            if psym.value:
                power_net_at_pt.setdefault(pk, set()).add(psym.value)

    # Connect junctions and points lying on wire segments
    candidate_pts: List[Tuple[float, float, Tuple[int, int]]] = []
    for jx, jy in junctions:
        candidate_pts.append((jx, jy, _pt_key(jx, jy)))
    for lbl in labels:
        candidate_pts.append((lbl.x, lbl.y, _pt_key(lbl.x, lbl.y)))
    for sym in symbols:
        for _, (px, py) in sym.pin_coords.items():
            candidate_pts.append((px, py, _pt_key(px, py)))
    for psym in power_symbols:
        for _, (px, py) in psym.pin_coords.items():
            candidate_pts.append((px, py, _pt_key(px, py)))

    # Connect any candidate point that sits directly on a wire segment
    for cx, cy, ck in candidate_pts:
        if ck in wire_endpoints:
            continue
        for w in wires:
            if _point_on_segment(cx, cy, w.x1, w.y1, w.x2, w.y2):
                uf.union(ck, _pt_key(w.x1, w.y1))
                wire_endpoints.add(ck)

    # Group physical clusters BEFORE merging by label name
    phys_cluster_pins: Dict[object, List[Tuple[str, str]]] = {}
    for pk, plist in pin_points.items():
        root_k = uf.find(pk)
        phys_cluster_pins.setdefault(root_k, []).extend(plist)

    phys_cluster_labels: Dict[object, List[SchLabel]] = {}
    for lbl in labels:
        lk = _pt_key(lbl.x, lbl.y)
        is_attached = (lk in wire_endpoints) or (lk in pin_points)
        lbl.connected_to_wire_or_pin = is_attached
        if is_attached:
            rk = uf.find(lk)
            phys_cluster_labels.setdefault(rk, []).append(lbl)
            lbl.connected_pin_count = len(phys_cluster_pins.get(rk, []))

    # Count direct pin-to-pin physical clusters (without relying purely on labels)
    direct_pin_clusters = sum(1 for plist in phys_cluster_pins.values() if len(plist) >= 2)
    total_connected_clusters = sum(1 for plist in phys_cluster_pins.values() if len(plist) >= 1)

    # Merge clusters sharing label names or power net names
    net_to_roots: Dict[str, Set[object]] = {}
    label_occurrences_by_name: Dict[str, List[SchLabel]] = {}
    for lbl in labels:
        label_occurrences_by_name.setdefault(lbl.text, []).append(lbl)
        if lbl.connected_to_wire_or_pin:
            net_to_roots.setdefault(lbl.text, set()).add(uf.find(_pt_key(lbl.x, lbl.y)))

    for pk, pnames in power_net_at_pt.items():
        rk = uf.find(pk)
        for pn in pnames:
            net_to_roots.setdefault(pn, set()).add(rk)

    for net_name, roots in net_to_roots.items():
        rlist = list(roots)
        for idx in range(1, len(rlist)):
            uf.union(rlist[0], rlist[idx])

    # Assign final net names to merged clusters
    merged_net_names: Dict[object, Set[str]] = {}
    for net_name, roots in net_to_roots.items():
        for r in roots:
            merged_net_names.setdefault(uf.find(r), set()).add(net_name)

    nets: Dict[str, List[Tuple[str, str]]] = {}
    unconnected_pins: List[Dict[str, object]] = []
    anon_counter = 0
    anon_names: Dict[object, str] = {}

    for sym in symbols:
        for pnum, (px, py) in sym.pin_coords.items():
            pk = _pt_key(px, py)
            mr = uf.find(pk)
            names = sorted(merged_net_names.get(mr, set()))
            if names:
                nname = names[0]
                sym.pin_nets[pnum] = nname
                nets.setdefault(nname, []).append((sym.reference, pnum))
            else:
                # Check if connected directly to >=2 pins without a label
                same_cluster_pins = [
                    pair for pt_k, plist in pin_points.items() if uf.find(pt_k) == mr for pair in plist
                ]
                if len(same_cluster_pins) >= 2:
                    if mr not in anon_names:
                        anon_counter += 1
                        anon_names[mr] = f"Net-({sym.reference}-Pad{pnum})"
                    nname = anon_names[mr]
                    sym.pin_nets[pnum] = nname
                    nets.setdefault(nname, []).append((sym.reference, pnum))
                else:
                    sym.pin_nets[pnum] = None
                    if not sym.pin_no_connect.get(pnum, False):
                        unconnected_pins.append(
                            {
                                "reference": sym.reference,
                                "pin": pnum,
                                "pin_name": sym.pin_names.get(pnum, ""),
                                "pin_type": sym.pin_types.get(pnum, ""),
                                "coord": {"x": px, "y": py},
                            }
                        )

    # Identify detached labels & single-ended local labels (KiCad ERC 'label_dangling')
    detached_labels: List[SchLabel] = []
    single_ended_labels: List[SchLabel] = []
    for lbl in labels:
        if not lbl.connected_to_wire_or_pin:
            detached_labels.append(lbl)
            continue
        if lbl.kind == "label":
            all_same_name = label_occurrences_by_name.get(lbl.text, [])
            has_global_or_hier = any(o.kind in ("global_label", "hierarchical_label") for o in all_same_name)
            has_power = lbl.text in {pn for pset in power_net_at_pt.values() for pn in pset}
            net_pins = nets.get(lbl.text, [])
            # KiCad ERC reports label_dangling when a local label only connects to 1 pin / 1 endpoint on the sheet
            if not has_global_or_hier and not has_power and len(all_same_name) == 1 and len(net_pins) <= 1:
                single_ended_labels.append(lbl)

    return ParsedSchematic(
        path=path,
        version=version,
        generator=generator,
        uuid=sch_uuid,
        title=title or "",
        lib_symbols=lib_symbols,
        symbols=symbols,
        power_symbols=power_symbols,
        wires=wires,
        junctions=junctions,
        labels=labels,
        no_connects=no_connects,
        nets=nets,
        detached_labels=detached_labels,
        single_ended_labels=single_ended_labels,
        unconnected_pins=unconnected_pins,
        direct_pin_to_pin_clusters=direct_pin_clusters,
        total_connected_clusters=total_connected_clusters,
    )
