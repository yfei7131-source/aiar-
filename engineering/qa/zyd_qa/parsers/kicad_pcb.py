"""Native KiCad PCB (.kicad_pcb), Project (.kicad_pro), and Custom Design Rules (.kicad_dru) parsers."""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from ..sexp import (
    find_children,
    find_first,
    get_properties,
    get_scalar,
    is_tag,
    parse_at,
    parse_sexp,
    parse_sexp_all,
    parse_xy,
)


@dataclass
class PCBPad:
    number: str
    pad_type: str
    shape: str
    net_id: int
    net_name: str
    x: float
    y: float
    size_x: float
    size_y: float
    drill: Optional[float]
    layers: List[str] = field(default_factory=list)


@dataclass
class PCBFootprint:
    reference: str
    value: str
    footprint_lib: str
    layer: str
    x: float
    y: float
    rot: float
    dnp: bool
    uuid: str
    pads: List[PCBPad] = field(default_factory=list)
    properties: Dict[str, str] = field(default_factory=dict)

    @property
    def pad_nets(self) -> Dict[str, str]:
        out: Dict[str, str] = {}
        for p in self.pads:
            if p.number:
                out[p.number] = p.net_name
        return out


@dataclass
class PCBSegment:
    x1: float
    y1: float
    x2: float
    y2: float
    width: float
    layer: str
    net_id: int
    uuid: str

    @property
    def length_mm(self) -> float:
        return math.hypot(self.x2 - self.x1, self.y2 - self.y1)


@dataclass
class PCBVia:
    x: float
    y: float
    size: float
    drill: float
    layers: List[str]
    net_id: int
    uuid: str


@dataclass
class PCBZone:
    net_id: int
    net_name: str
    layers: List[str]
    uuid: str
    name: str = ""
    is_keepout: bool = False
    keepout_rules: Dict[str, str] = field(default_factory=dict)
    outline_pts: List[Tuple[float, float]] = field(default_factory=list)
    pad_connection: str = ""
    filled_polygon_count: int = 0


@dataclass
class NetCopperStats:
    net_id: int
    net_name: str
    pad_count: int = 0
    components: Set[str] = field(default_factory=set)
    segment_count: int = 0
    arc_count: int = 0
    via_count: int = 0
    zone_count: int = 0
    copper_length_mm: float = 0.0
    min_track_width_mm: Optional[float] = None
    min_via_size_mm: Optional[float] = None
    min_via_drill_mm: Optional[float] = None

    @property
    def has_copper(self) -> bool:
        return (self.segment_count + self.arc_count + self.via_count + self.zone_count) > 0


@dataclass
class ParsedPCB:
    path: Path
    version: str
    generator: str
    copper_layers: List[str] = field(default_factory=list)
    nets: Dict[int, str] = field(default_factory=dict)
    footprints: List[PCBFootprint] = field(default_factory=list)
    segments: List[PCBSegment] = field(default_factory=list)
    arc_count: int = 0
    vias: List[PCBVia] = field(default_factory=list)
    zones: List[PCBZone] = field(default_factory=list)
    net_stats: Dict[str, NetCopperStats] = field(default_factory=dict)
    copperless_multipad_nets: List[str] = field(default_factory=list)
    single_pad_nets: List[str] = field(default_factory=list)
    total_copper_length_mm: float = 0.0
    board_bbox_mm: Optional[Dict[str, float]] = None


@dataclass
class DRUConstraint:
    kind: str  # clearance | track_width | hole_to_hole | edge_clearance | via_diameter | hole_size | annular_width | ...
    min_mm: Optional[float] = None
    opt_mm: Optional[float] = None
    max_mm: Optional[float] = None
    raw: str = ""


@dataclass
class DRURule:
    name: str
    condition: str = ""
    severity: str = "error"
    constraints: List[DRUConstraint] = field(default_factory=list)
    referenced_nets: List[str] = field(default_factory=list)


@dataclass
class ParsedDRU:
    path: Path
    version: str
    rules: List[DRURule] = field(default_factory=list)


@dataclass
class ParsedKiCadPro:
    path: Path
    rules: Dict[str, float] = field(default_factory=dict)
    net_classes: List[Dict[str, Any]] = field(default_factory=list)
    severities: Dict[str, str] = field(default_factory=dict)


def _parse_mm(raw: str) -> Optional[float]:
    s = raw.strip().lower()
    m = re.match(r"^([-+]?\d+(?:\.\d+)?)\s*(mm|mil|in|um)?$", s)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2) or "mm"
    if unit == "mm":
        return val
    if unit == "mil":
        return val * 0.0254
    if unit == "in":
        return val * 25.4
    if unit == "um":
        return val * 0.001
    return val


def parse_kicad_pcb(path: Path) -> ParsedPCB:
    """Parse a KiCad .kicad_pcb file into footprints, pads, nets, tracks, vias, zones, and copper stats."""
    text = path.read_text(encoding="utf-8", errors="replace")
    root = parse_sexp(text)
    if not is_tag(root, "kicad_pcb"):
        raise ValueError(f"Not a valid kicad_pcb file: {path}")

    version = get_scalar(root, "version", "") or ""
    generator = get_scalar(root, "generator", "") or ""

    copper_layers: List[str] = []
    layers_node = find_first(root, "layers")
    if layers_node:
        for item in layers_node[1:]:
            if isinstance(item, list) and len(item) >= 3 and str(item[1]).endswith(".Cu"):
                copper_layers.append(str(item[1]))

    nets: Dict[int, str] = {}
    for nnode in find_children(root, "net"):
        if len(nnode) >= 3:
            try:
                nid = int(nnode[1])
                nets[nid] = str(nnode[2])
            except ValueError:
                continue

    net_stats: Dict[str, NetCopperStats] = {}
    for nid, nname in nets.items():
        if nid != 0 and nname:
            net_stats[nname] = NetCopperStats(net_id=nid, net_name=nname)

    # Parse footprints (supports both KiCad 8/9 property and KiCad 6/7 fp_text)
    footprints: List[PCBFootprint] = []
    for fnode in find_children(root, "footprint") + find_children(root, "module"):
        fp_lib = str(fnode[1]) if len(fnode) >= 2 and isinstance(fnode[1], str) else ""
        layer = get_scalar(fnode, "layer", "F.Cu") or "F.Cu"
        at = parse_at(find_first(fnode, "at")) or (0.0, 0.0, 0.0)
        fuuid = get_scalar(fnode, "uuid", "") or ""
        props = get_properties(fnode)
        ref = props.get("Reference", "")
        val = props.get("Value", "")
        if not ref or not val:
            for fpt in find_children(fnode, "fp_text"):
                if len(fpt) >= 3:
                    if fpt[1] == "reference" and not ref:
                        ref = str(fpt[2])
                    elif fpt[1] == "value" and not val:
                        val = str(fpt[2])
        attr_node = find_first(fnode, "attr")
        dnp = bool(attr_node and "dnp" in attr_node[1:])

        pads: List[PCBPad] = []
        for pnode in find_children(fnode, "pad"):
            if len(pnode) < 4:
                continue
            pnum = str(pnode[1])
            ptype = str(pnode[2])
            pshape = str(pnode[3])
            pat = parse_at(find_first(pnode, "at")) or (0.0, 0.0, 0.0)
            psize = parse_xy(find_first(pnode, "size")) or (0.0, 0.0)
            drill_node = find_first(pnode, "drill")
            drill_val: Optional[float] = None
            if drill_node and len(drill_node) >= 2:
                for tok in drill_node[1:]:
                    if isinstance(tok, str):
                        try:
                            drill_val = float(tok)
                            break
                        except ValueError:
                            continue
            layers_n = find_first(pnode, "layers")
            pad_layers = [str(x) for x in layers_n[1:]] if layers_n else []
            pnet_node = find_first(pnode, "net")
            nid = 0
            nname = ""
            if pnet_node and len(pnet_node) >= 2:
                try:
                    nid = int(pnet_node[1])
                except ValueError:
                    nid = 0
                nname = str(pnet_node[2]) if len(pnet_node) >= 3 else nets.get(nid, "")
            pads.append(
                PCBPad(
                    number=pnum,
                    pad_type=ptype,
                    shape=pshape,
                    net_id=nid,
                    net_name=nname,
                    x=pat[0],
                    y=pat[1],
                    size_x=psize[0],
                    size_y=psize[1],
                    drill=drill_val,
                    layers=pad_layers,
                )
            )
            if nid != 0 and nname:
                st = net_stats.setdefault(nname, NetCopperStats(net_id=nid, net_name=nname))
                st.pad_count += 1
                if ref:
                    st.components.add(ref)

        footprints.append(
            PCBFootprint(
                reference=ref,
                value=val,
                footprint_lib=fp_lib,
                layer=layer,
                x=at[0],
                y=at[1],
                rot=at[2],
                dnp=dnp,
                uuid=fuuid,
                pads=pads,
                properties=props,
            )
        )

    # Parse copper segments
    segments: List[PCBSegment] = []
    total_len = 0.0
    for snode in find_children(root, "segment"):
        p1 = parse_xy(find_first(snode, "start"))
        p2 = parse_xy(find_first(snode, "end"))
        if not p1 or not p2:
            continue
        w_s = get_scalar(snode, "width", "0")
        try:
            width = float(w_s or 0.0)
        except ValueError:
            width = 0.0
        layer = get_scalar(snode, "layer", "") or ""
        nid_s = get_scalar(snode, "net", "0")
        try:
            nid = int(nid_s or 0)
        except ValueError:
            nid = 0
        suuid = get_scalar(snode, "uuid", "") or ""
        seg = PCBSegment(p1[0], p1[1], p2[0], p2[1], width, layer, nid, suuid)
        segments.append(seg)
        seg_len = seg.length_mm
        total_len += seg_len
        nname = nets.get(nid, "")
        if nid != 0 and nname:
            st = net_stats.setdefault(nname, NetCopperStats(net_id=nid, net_name=nname))
            st.segment_count += 1
            st.copper_length_mm += seg_len
            if width > 0 and (st.min_track_width_mm is None or width < st.min_track_width_mm):
                st.min_track_width_mm = width

    # Parse copper arcs
    arc_nodes = find_children(root, "arc")
    for anode in arc_nodes:
        nid_s = get_scalar(anode, "net", "0")
        try:
            nid = int(nid_s or 0)
        except ValueError:
            nid = 0
        nname = nets.get(nid, "")
        if nid != 0 and nname:
            st = net_stats.setdefault(nname, NetCopperStats(net_id=nid, net_name=nname))
            st.arc_count += 1

    # Parse vias
    vias: List[PCBVia] = []
    for vnode in find_children(root, "via"):
        at = parse_at(find_first(vnode, "at"))
        if not at:
            continue
        size = float(get_scalar(vnode, "size", "0") or 0.0)
        drill = float(get_scalar(vnode, "drill", "0") or 0.0)
        ln = find_first(vnode, "layers")
        vlayers = [str(x) for x in ln[1:]] if ln else []
        nid = int(get_scalar(vnode, "net", "0") or 0)
        vuuid = get_scalar(vnode, "uuid", "") or ""
        vias.append(PCBVia(at[0], at[1], size, drill, vlayers, nid, vuuid))
        nname = nets.get(nid, "")
        if nid != 0 and nname:
            st = net_stats.setdefault(nname, NetCopperStats(net_id=nid, net_name=nname))
            st.via_count += 1
            if size > 0 and (st.min_via_size_mm is None or size < st.min_via_size_mm):
                st.min_via_size_mm = size
            if drill > 0 and (st.min_via_drill_mm is None or drill < st.min_via_drill_mm):
                st.min_via_drill_mm = drill

    # Parse copper & keepout zones
    zones: List[PCBZone] = []
    for znode in find_children(root, "zone"):
        nid = int(get_scalar(znode, "net", "0") or 0)
        nname = get_scalar(znode, "net_name", "") or nets.get(nid, "")
        zname = get_scalar(znode, "name", "") or ""
        ln = find_first(znode, "layers")
        zlayers = [str(x) for x in ln[1:]] if ln else []
        if not zlayers:
            sl = get_scalar(znode, "layer")
            if sl:
                zlayers = [sl]
        zuuid = get_scalar(znode, "uuid", "") or ""
        ko_node = find_first(znode, "keepout")
        is_ko = ko_node is not None
        ko_rules: Dict[str, str] = {}
        if ko_node:
            for sub in ko_node[1:]:
                if isinstance(sub, list) and len(sub) >= 2:
                    ko_rules[str(sub[0])] = str(sub[1])
        pts_list: List[Tuple[float, float]] = []
        poly_node = find_first(znode, "polygon")
        if poly_node:
            pts_n = find_first(poly_node, "pts")
            if pts_n:
                for xyn in find_children(pts_n, "xy"):
                    pt = parse_xy(xyn)
                    if pt:
                        pts_list.append((round(pt[0], 4), round(pt[1], 4)))
        conn_node = find_first(znode, "connect_pads")
        pad_conn = ""
        if conn_node and len(conn_node) >= 2 and isinstance(conn_node[1], str):
            pad_conn = conn_node[1]
        filled_polys = len(find_children(znode, "filled_polygon"))
        zones.append(
            PCBZone(
                net_id=nid,
                net_name=nname,
                layers=zlayers,
                uuid=zuuid,
                name=zname,
                is_keepout=is_ko,
                keepout_rules=ko_rules,
                outline_pts=pts_list,
                pad_connection=pad_conn,
                filled_polygon_count=filled_polys,
            )
        )
        if not is_ko and nid != 0 and nname and any(l.endswith(".Cu") or l == "*.Cu" for l in zlayers):
            st = net_stats.setdefault(nname, NetCopperStats(net_id=nid, net_name=nname))
            st.zone_count += 1

    # Compute board outline bbox from Edge.Cuts graphic items
    edge_xs: List[float] = []
    edge_ys: List[float] = []
    for tag in ("gr_line", "gr_rect", "gr_poly", "gr_arc"):
        for gnode in find_children(root, tag):
            if get_scalar(gnode, "layer") != "Edge.Cuts":
                continue
            for ptag in ("start", "end", "mid"):
                pt = parse_xy(find_first(gnode, ptag))
                if pt:
                    edge_xs.append(pt[0])
                    edge_ys.append(pt[1])
            pts = find_first(gnode, "pts")
            if pts:
                for xyn in find_children(pts, "xy"):
                    pt = parse_xy(xyn)
                    if pt:
                        edge_xs.append(pt[0])
                        edge_ys.append(pt[1])
    bbox = None
    if edge_xs and edge_ys:
        bbox = {
            "min_x": round(min(edge_xs), 4),
            "max_x": round(max(edge_xs), 4),
            "min_y": round(min(edge_ys), 4),
            "max_y": round(max(edge_ys), 4),
            "width_mm": round(max(edge_xs) - min(edge_xs), 4),
            "height_mm": round(max(edge_ys) - min(edge_ys), 4),
        }

    copperless_multipad = sorted(
        n for n, st in net_stats.items() if st.pad_count >= 2 and not st.has_copper
    )
    single_pad = sorted(n for n, st in net_stats.items() if st.pad_count == 1)

    return ParsedPCB(
        path=path,
        version=version,
        generator=generator,
        copper_layers=copper_layers,
        nets=nets,
        footprints=footprints,
        segments=segments,
        arc_count=len(arc_nodes),
        vias=vias,
        zones=zones,
        net_stats=net_stats,
        copperless_multipad_nets=copperless_multipad,
        single_pad_nets=single_pad,
        total_copper_length_mm=round(total_len, 4),
        board_bbox_mm=bbox,
    )


def parse_kicad_dru(path: Path) -> ParsedDRU:
    """Parse KiCad custom design rules (.kicad_dru) file."""
    text = path.read_text(encoding="utf-8", errors="replace")
    forms = parse_sexp_all(text)
    version = ""
    rules: List[DRURule] = []
    for f in forms:
        if is_tag(f, "version") and len(f) >= 2:
            version = str(f[1])
        elif is_tag(f, "rule") and len(f) >= 2:
            rname = str(f[1])
            cond = get_scalar(f, "condition", "") or ""
            sev = get_scalar(f, "severity", "error") or "error"
            ref_nets = sorted(set(re.findall(r"NetName\s*==\s*'([^']+)'", cond)))
            constraints: List[DRUConstraint] = []
            for cnode in find_children(f, "constraint"):
                if len(cnode) < 2:
                    continue
                ckind = str(cnode[1])
                c_min = c_opt = c_max = None
                for sub in cnode[2:]:
                    if isinstance(sub, list) and len(sub) >= 2:
                        if sub[0] == "min":
                            c_min = _parse_mm(str(sub[1]))
                        elif sub[0] == "opt":
                            c_opt = _parse_mm(str(sub[1]))
                        elif sub[0] == "max":
                            c_max = _parse_mm(str(sub[1]))
                constraints.append(
                    DRUConstraint(
                        kind=ckind,
                        min_mm=c_min,
                        opt_mm=c_opt,
                        max_mm=c_max,
                        raw=str(cnode),
                    )
                )
            rules.append(
                DRURule(
                    name=rname,
                    condition=cond,
                    severity=sev,
                    constraints=constraints,
                    referenced_nets=ref_nets,
                )
            )
    return ParsedDRU(path=path, version=version, rules=rules)


def parse_kicad_pro(path: Path) -> ParsedKiCadPro:
    """Parse KiCad project settings (.kicad_pro) rules, net classes, and severities."""
    data = json.loads(path.read_text(encoding="utf-8"))
    board_ds = data.get("board", {}).get("design_settings", {})
    raw_rules = board_ds.get("rules", {})
    rules: Dict[str, float] = {}
    for k, v in raw_rules.items():
        if isinstance(v, (int, float)):
            rules[k] = float(v)
    severities = {
        str(k): str(v) for k, v in board_ds.get("rule_severities", {}).items()
    }
    net_classes = data.get("net_settings", {}).get("classes", [])
    return ParsedKiCadPro(path=path, rules=rules, net_classes=net_classes, severities=severities)
