"""Verifiable EasyEDA Pro / JLCPCB EDA (嘉立创EDA) native data & export interface parser.

Supports:
  1. Native `.epro2` (ZIP archive of EasyEDA Pro V3 log documents).
  2. Native `.eprj3` (unpacked folder of EasyEDA Pro V3 log documents).
  3. Native `.eprj2` (read-only SQLite database storing V3 log documents; opened with mode=ro).
  4. Public Agent 6 JSON export format (`format == "jlceda_export_v1"` or EasyEDA Pro CLI dump JSON).

Reference format: EasyEDA Pro V3 log document specification (`{ "type", "id", "ticket" }||{ ... }|`).
Eventual consistency: for identical `(type, id)`, the entry with larger `ticket` wins; inner `""`
or `DELETE_DOC` marks deletion.
"""
from __future__ import annotations

import json
import sqlite3
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class JLCComponent:
    reference: str
    value: str = ""
    mpn: str = ""
    footprint: str = ""
    pins: Dict[str, str] = field(default_factory=dict)  # pin_number -> net_name
    pin_types: Dict[str, str] = field(default_factory=dict)
    source_doc: str = ""


@dataclass
class JLCNetInfo:
    name: str
    pad_count: int = 0
    track_count: int = 0
    via_count: int = 0
    zone_count: int = 0

    @property
    def has_copper(self) -> bool:
        return (self.track_count + self.via_count + self.zone_count) > 0


@dataclass
class ParsedJLCEDAProject:
    path: Path
    source_format: str  # epro2 | eprj3 | eprj2_sqlite | jlceda_export_v1
    project_name: str
    documents_parsed: List[str] = field(default_factory=list)
    sch_components: Dict[str, JLCComponent] = field(default_factory=dict)
    pcb_components: Dict[str, JLCComponent] = field(default_factory=dict)
    sch_wire_count: int = 0
    sch_labels: List[Dict[str, Any]] = field(default_factory=list)
    pcb_nets: Dict[str, JLCNetInfo] = field(default_factory=dict)
    pcb_track_count: int = 0
    pcb_via_count: int = 0
    drc_report: Optional[Dict[str, Any]] = None
    erc_report: Optional[Dict[str, Any]] = None
    parse_warnings: List[str] = field(default_factory=list)


def _replay_v3_log(text: str) -> Tuple[Optional[str], Dict[Tuple[str, str], Dict[str, Any]]]:
    """Replay an EasyEDA Pro V3 log document with eventual-consistency ticket resolution."""
    doctype: Optional[str] = None
    records: Dict[Tuple[str, str], Tuple[int, Optional[Dict[str, Any]]]] = {}
    deleted_doc = False

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.endswith("|") and not line.endswith("||"):
            line = line[:-1]
        if "||" not in line:
            continue
        outer_s, inner_s = line.split("||", 1)
        try:
            outer = json.loads(outer_s)
        except json.JSONDecodeError:
            continue
        rtype = str(outer.get("type", ""))
        rid = str(outer.get("id", ""))
        ticket = int(outer.get("ticket", 0))

        if rtype == "DELETE_DOC":
            deleted_doc = True
            continue
        if rtype == "DOCTYPE":
            try:
                inner = json.loads(inner_s) if inner_s else {}
                doctype = str(inner.get("docType") or inner.get("type") or inner.get("doctype") or "")
            except json.JSONDecodeError:
                pass
            continue

        key = (rtype, rid)
        prev = records.get(key)
        if prev is not None and prev[0] > ticket:
            continue

        if inner_s in ("", '""', "null"):
            records[key] = (ticket, None)
        else:
            try:
                inner_obj = json.loads(inner_s)
                if isinstance(inner_obj, dict):
                    records[key] = (ticket, inner_obj)
            except json.JSONDecodeError:
                continue

    if deleted_doc:
        return (doctype, {})
    live = {k: v for k, (_, v) in records.items() if v is not None}
    return (doctype, live)


def _ingest_v3_doc(doc_name: str, text: str, proj: ParsedJLCEDAProject) -> None:
    doctype, live = _replay_v3_log(text)
    if not doctype and not live:
        return
    proj.documents_parsed.append(f"{doc_name} ({doctype or 'UNKNOWN'})")
    dt_up = (doctype or "").upper()

    if "SCH" in dt_up:
        for (rtype, rid), data in live.items():
            rt = rtype.upper()
            if rt in ("COMPONENT", "SYMBOL", "DEVICE", "PART"):
                ref = str(data.get("designator") or data.get("reference") or data.get("name") or rid)
                val = str(data.get("value") or data.get("name") or "")
                mpn = str(data.get("mpn") or data.get("manufacturerPart") or data.get("supplierPart") or "")
                fp = str(data.get("footprint") or data.get("package") or "")
                pins_raw = data.get("pins") or {}
                pins: Dict[str, str] = {}
                ptypes: Dict[str, str] = {}
                if isinstance(pins_raw, dict):
                    for pk, pv in pins_raw.items():
                        if isinstance(pv, dict):
                            pins[str(pk)] = str(pv.get("net") or "")
                            ptypes[str(pk)] = str(pv.get("type") or pv.get("electricalType") or "passive")
                        else:
                            pins[str(pk)] = str(pv)
                elif isinstance(pins_raw, list):
                    for p in pins_raw:
                        if isinstance(p, dict):
                            pnum = str(p.get("number") or p.get("num") or "")
                            if pnum:
                                pins[pnum] = str(p.get("net") or "")
                                ptypes[pnum] = str(p.get("type") or p.get("electricalType") or "passive")
                proj.sch_components[ref] = JLCComponent(
                    reference=ref,
                    value=val,
                    mpn=mpn,
                    footprint=fp,
                    pins=pins,
                    pin_types=ptypes,
                    source_doc=doc_name,
                )
            elif rt in ("WIRE", "POLYLINE", "LINE"):
                proj.sch_wire_count += 1
            elif rt in ("NETFLAG", "NETLABEL", "NET_LABEL", "LABEL", "NETPORT"):
                proj.sch_labels.append(
                    {
                        "name": str(data.get("net") or data.get("name") or data.get("text") or ""),
                        "x": data.get("x"),
                        "y": data.get("y"),
                        "connected": data.get("connected", True),
                        "source_doc": doc_name,
                    }
                )
    elif "PCB" in dt_up:
        comp_id_to_ref: Dict[str, str] = {}
        for (rtype, rid), data in live.items():
            rt = rtype.upper()
            if rt in ("COMPONENT", "FOOTPRINT"):
                ref = str(data.get("designator") or data.get("reference") or data.get("name") or rid)
                comp_id_to_ref[rid] = ref
                proj.pcb_components[ref] = JLCComponent(
                    reference=ref,
                    value=str(data.get("value") or ""),
                    mpn=str(data.get("mpn") or data.get("manufacturerPart") or ""),
                    footprint=str(data.get("footprint") or data.get("package") or ""),
                    source_doc=doc_name,
                )
        for (rtype, rid), data in live.items():
            rt = rtype.upper()
            if rt == "PAD":
                net = str(data.get("net") or "")
                pnum = str(data.get("number") or data.get("padNumber") or "")
                parent_id = str(data.get("componentId") or data.get("parentId") or "")
                ref = str(data.get("designator") or comp_id_to_ref.get(parent_id) or "")
                if ref and ref in proj.pcb_components and pnum:
                    proj.pcb_components[ref].pins[pnum] = net
                if net:
                    ni = proj.pcb_nets.setdefault(net, JLCNetInfo(name=net))
                    ni.pad_count += 1
            elif rt in ("TRACK", "LINE", "ARC"):
                proj.pcb_track_count += 1
                net = str(data.get("net") or "")
                if net:
                    ni = proj.pcb_nets.setdefault(net, JLCNetInfo(name=net))
                    ni.track_count += 1
            elif rt == "VIA":
                proj.pcb_via_count += 1
                net = str(data.get("net") or "")
                if net:
                    ni = proj.pcb_nets.setdefault(net, JLCNetInfo(name=net))
                    ni.via_count += 1
            elif rt in ("POUR", "COPPER_AREA", "ZONE", "FILL"):
                net = str(data.get("net") or "")
                if net:
                    ni = proj.pcb_nets.setdefault(net, JLCNetInfo(name=net))
                    ni.zone_count += 1


def _parse_json_export(path: Path) -> ParsedJLCEDAProject:
    data = json.loads(path.read_text(encoding="utf-8"))
    fmt = str(data.get("format") or "jlceda_export_v1")
    proj_name = str(data.get("project_name") or data.get("project") or path.stem)
    proj = ParsedJLCEDAProject(
        path=path,
        source_format=fmt,
        project_name=proj_name,
        documents_parsed=[path.name],
    )

    sch = data.get("schematic") or {}
    proj.sch_wire_count = int(sch.get("wire_count", len(sch.get("wires", []))))
    for lbl in sch.get("labels", []):
        if isinstance(lbl, dict):
            proj.sch_labels.append(lbl)
    for comp in sch.get("components", []):
        if not isinstance(comp, dict):
            continue
        ref = str(comp.get("reference") or comp.get("designator") or "")
        if not ref:
            continue
        pins: Dict[str, str] = {}
        ptypes: Dict[str, str] = {}
        raw_pins = comp.get("pins", {})
        if isinstance(raw_pins, dict):
            for k, v in raw_pins.items():
                if isinstance(v, dict):
                    pins[str(k)] = str(v.get("net") or "")
                    ptypes[str(k)] = str(v.get("type") or "passive")
                else:
                    pins[str(k)] = str(v or "")
        elif isinstance(raw_pins, list):
            for p in raw_pins:
                if isinstance(p, dict):
                    pn = str(p.get("number") or "")
                    if pn:
                        pins[pn] = str(p.get("net") or "")
                        ptypes[pn] = str(p.get("type") or "passive")
        proj.sch_components[ref] = JLCComponent(
            reference=ref,
            value=str(comp.get("value") or ""),
            mpn=str(comp.get("mpn") or ""),
            footprint=str(comp.get("footprint") or ""),
            pins=pins,
            pin_types=ptypes,
            source_doc=str(comp.get("sheet") or path.name),
        )

    pcb = data.get("pcb") or {}
    for comp in pcb.get("components", pcb.get("footprints", [])):
        if not isinstance(comp, dict):
            continue
        ref = str(comp.get("reference") or comp.get("designator") or "")
        if not ref:
            continue
        pins = {}
        raw_pads = comp.get("pads", comp.get("pins", {}))
        if isinstance(raw_pads, dict):
            pins = {str(k): str(v or "") for k, v in raw_pads.items()}
        elif isinstance(raw_pads, list):
            for p in raw_pads:
                if isinstance(p, dict):
                    pn = str(p.get("number") or "")
                    if pn:
                        pins[pn] = str(p.get("net") or "")
        proj.pcb_components[ref] = JLCComponent(
            reference=ref,
            value=str(comp.get("value") or ""),
            mpn=str(comp.get("mpn") or ""),
            footprint=str(comp.get("footprint") or ""),
            pins=pins,
            source_doc=path.name,
        )
        for n in pins.values():
            if n:
                ni = proj.pcb_nets.setdefault(n, JLCNetInfo(name=n))
                ni.pad_count += 1

    tracks = pcb.get("tracks", [])
    vias = pcb.get("vias", [])
    zones = pcb.get("zones", [])
    proj.pcb_track_count = int(pcb.get("track_count", len(tracks)))
    proj.pcb_via_count = int(pcb.get("via_count", len(vias)))
    for t in tracks:
        if isinstance(t, dict) and t.get("net"):
            proj.pcb_nets.setdefault(str(t["net"]), JLCNetInfo(name=str(t["net"]))).track_count += 1
    for v in vias:
        if isinstance(v, dict) and v.get("net"):
            proj.pcb_nets.setdefault(str(v["net"]), JLCNetInfo(name=str(v["net"]))).via_count += 1
    for z in zones:
        if isinstance(z, dict) and z.get("net"):
            proj.pcb_nets.setdefault(str(z["net"]), JLCNetInfo(name=str(z["net"]))).zone_count += 1

    # Also allow explicit per-net copper summary table in export JSON
    for net_name, ninfo in (pcb.get("nets") or {}).items():
        if isinstance(ninfo, dict):
            ni = proj.pcb_nets.setdefault(str(net_name), JLCNetInfo(name=str(net_name)))
            ni.pad_count = max(ni.pad_count, int(ninfo.get("pad_count", 0)))
            ni.track_count = max(ni.track_count, int(ninfo.get("track_count", 0)))
            ni.via_count = max(ni.via_count, int(ninfo.get("via_count", 0)))
            ni.zone_count = max(ni.zone_count, int(ninfo.get("zone_count", 0)))

    proj.drc_report = data.get("drc")
    proj.erc_report = data.get("erc")
    return proj


def parse_jlceda_project(path: Path) -> ParsedJLCEDAProject:
    """Parse a verifiable EasyEDA Pro / JLCPCB EDA native artifact or public JSON export."""
    p = path.resolve()
    if not p.exists():
        raise FileNotFoundError(f"JLCEDA artifact not found: {p}")
    if p.is_file() and p.suffix.lower() == ".json":
        return _parse_json_export(p)

    if p.is_file() and p.suffix.lower() in (".epro2", ".epro", ".zip"):
        proj = ParsedJLCEDAProject(path=p, source_format="epro2", project_name=p.stem)
        with zipfile.ZipFile(p, "r") as zf:
            for name in sorted(zf.namelist()):
                if name.endswith("/"):
                    continue
                try:
                    raw = zf.read(name).decode("utf-8", errors="ignore")
                except Exception:
                    continue
                if "||" in raw and '"DOCTYPE"' in raw:
                    _ingest_v3_doc(name, raw, proj)
        return proj

    if p.is_dir():
        proj = ParsedJLCEDAProject(path=p, source_format="eprj3", project_name=p.name)
        for fp in sorted(p.rglob("*")):
            if not fp.is_file():
                continue
            try:
                raw = fp.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            if "||" in raw and '"DOCTYPE"' in raw:
                _ingest_v3_doc(fp.relative_to(p).as_posix(), raw, proj)
        return proj

    if p.is_file() and p.suffix.lower() in (".eprj2", ".eprj", ".sqlite", ".db"):
        proj = ParsedJLCEDAProject(path=p, source_format="eprj2_sqlite", project_name=p.stem)
        # Strictly read-only SQLite URI so we NEVER mutate an EasyEDA Pro project database
        uri = p.as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        try:
            cur = conn.cursor()
            tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            for tbl in tables:
                cols = [c[1] for c in cur.execute(f'PRAGMA table_info("{tbl}")').fetchall()]
                text_cols = [c for c in cols if any(k in c.lower() for k in ("content", "data", "doc", "log", "body"))]
                for col in text_cols:
                    for idx, (val,) in enumerate(cur.execute(f'SELECT "{col}" FROM "{tbl}"').fetchall()):
                        if isinstance(val, bytes):
                            val = val.decode("utf-8", errors="ignore")
                        if isinstance(val, str) and "||" in val and '"DOCTYPE"' in val:
                            _ingest_v3_doc(f"{tbl}:{col}:{idx}", val, proj)
        finally:
            conn.close()
        return proj

    raise ValueError(f"Unsupported EasyEDA/JLCEDA artifact format: {p}")
