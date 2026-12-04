"""BOM CSV and Schematic/PCB/BOM/SPICE Sync Matrix parsers."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set


NON_BOARD_CATEGORIES = {
    "battery",
    "fab_pcb",
    "fab_fpc",
    "fab_pcba",
    "mechanical",
    "dock_atom",
    "rework_val",
    "logistics",
    "reserve",
}

NON_BOARD_SUBS = {
    "brow_fpc",
    "hinge_fpc",
    "hinge_fpc_3x",
    "main_2x",
    "mini_2x",
    "3-board_panel",
    "econ_smt+b_self",
    "frame_temples",
    "hinges_thermal",
    "lenses_a0",
    "dual_dock",
    "rework",
    "verification",
    "shipping",
    "contingency",
}


def expand_refdes_expr(expr: str) -> List[str]:
    """Expand refdes expressions like 'U15,U18,U31,U34', 'Q_REV_RB/RR/LB/LR', or 'C1-C4'."""
    if not expr:
        return []
    raw = expr.strip()
    if "x4" in raw.lower() or "x2" in raw.lower():
        # Pattern notation (e.g. 'R_INPT/B, R_INMT/B x4') is parametric, not literal explicit refdes list
        return []
    tokens: List[str] = []
    for part in re.split(r"[,;\s]+", raw):
        p = part.strip()
        if not p:
            continue
        # Slash-suffixed shorthand: Q_REV_RB/RR/LB/LR -> Q_REV_RB, Q_REV_RR, Q_REV_LB, Q_REV_LR
        if "/" in p and "_" in p:
            segs = p.split("/")
            first = segs[0]
            if "_" in first:
                prefix, first_suf = first.rsplit("_", 1)
                if all(re.match(r"^[A-Za-z0-9]+$", s) for s in segs[1:]):
                    tokens.append(f"{prefix}_{first_suf}")
                    for suf in segs[1:]:
                        tokens.append(f"{prefix}_{suf}")
                    continue
        # Numeric range: C1-C4
        m_range = re.match(r"^([A-Za-z_]+)(\d+)-\1?(\d+)$", p)
        if m_range:
            pfx, a, b = m_range.group(1), int(m_range.group(2)), int(m_range.group(3))
            if b >= a and (b - a) <= 500:
                for n in range(a, b + 1):
                    tokens.append(f"{pfx}{n}")
                continue
        if re.match(r"^[A-Za-z][A-Za-z0-9_]*$", p):
            tokens.append(p)
    return tokens


@dataclass
class BOMRow:
    row_id: str
    category: str
    subsystem: str
    mpn: str
    description: str
    qty: int
    refdes_list: List[str] = field(default_factory=list)
    footprint: str = ""
    boards: List[str] = field(default_factory=list)
    is_board_component: bool = True
    raw: Dict[str, str] = field(default_factory=dict)


@dataclass
class ParsedBOM:
    path: Path
    schema_kind: str  # integrated_master | flat_refdes
    rows: List[BOMRow] = field(default_factory=list)
    refdes_to_row: Dict[str, BOMRow] = field(default_factory=dict)
    total_board_qty: int = 0


@dataclass
class SyncMatrixRow:
    mpn: str
    refdes_expr: str
    expanded_refdes: List[str]
    qty: int
    spice_model: str
    kicad_footprint_and_sch: str
    bom_line: str
    mechanical_cad: str
    sync_status: str


def _detect_boards(sub: str) -> List[str]:
    s = sub.upper()
    boards: List[str] = []
    if "PCB1" in s or "1+2+3" in s:
        boards.append("PCB1")
    if "PCB2" in s or "1+2+3" in s:
        boards.append("PCB2")
    if "PCB3" in s or "1+2+3" in s:
        boards.append("PCB3")
    return boards


def parse_bom_csv(path: Path) -> ParsedBOM:
    """Parse either integrated master BOM CSV or flat RefDes-level BOM CSV."""
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = [h.strip() for h in (reader.fieldnames or [])]
        hl = {h.lower(): h for h in headers}

        def _get(row: Dict[str, str], *keys: str) -> str:
            for k in keys:
                if k in hl:
                    return (row.get(hl[k]) or "").strip()
            return ""

        is_flat = any(k in hl for k in ("refdes", "reference", "designator", "references"))
        schema_kind = "flat_refdes" if is_flat else "integrated_master"

        rows: List[BOMRow] = []
        ref_map: Dict[str, BOMRow] = {}
        total_board_qty = 0

        for idx, raw in enumerate(reader, start=1):
            row_id = _get(raw, "id", "bom_id", "item", "line") or f"ROW-{idx}"
            cat = _get(raw, "cat", "category", "type")
            sub = _get(raw, "sub", "subsystem", "board")
            mpn = _get(raw, "mpn", "part_number", "value", "part")
            desc = _get(raw, "desc", "description", "comment")
            fp = _get(raw, "footprint", "package")
            qty_s = _get(raw, "qty_unit", "qty", "quantity", "count")
            try:
                qty = int(float(qty_s)) if qty_s else 0
            except ValueError:
                qty = 0

            ref_raw = _get(raw, "refdes", "reference", "designator", "references")
            ref_list = expand_refdes_expr(ref_raw) if ref_raw else []
            if not ref_list and desc:
                # Extract explicit refdes in parentheses if clearly enumerated (e.g. Q_REV_RB/RR/LB/LR)
                m_paren = re.search(
                    r"\(([A-Z][A-Z0-9_]+(?:(?:/[A-Z0-9]+){2,}|(?:,[A-Z][A-Z0-9_]+)+))\)",
                    desc,
                )
                if m_paren:
                    ref_list = expand_refdes_expr(m_paren.group(1))
                elif "on U15/U18/U31/U34" in desc:
                    ref_list = ["U15", "U18", "U31", "U34"]
                elif "(Y1)" in desc:
                    ref_list = ["Y1"]
                elif "(L1 " in desc or "(L1)" in desc:
                    ref_list = ["L1"]

            boards = _detect_boards(sub)
            if is_flat:
                is_board = True
                if qty == 0 and ref_list:
                    qty = len(ref_list)
            else:
                is_board = bool(boards) and (cat.lower() not in NON_BOARD_CATEGORIES) and (
                    sub.lower() not in NON_BOARD_SUBS
                )

            brow = BOMRow(
                row_id=row_id,
                category=cat,
                subsystem=sub,
                mpn=mpn,
                description=desc,
                qty=qty,
                refdes_list=ref_list,
                footprint=fp,
                boards=boards,
                is_board_component=is_board,
                raw={k: (v or "").strip() for k, v in raw.items() if k},
            )
            rows.append(brow)
            if is_board:
                total_board_qty += qty
            for r in ref_list:
                ref_map[r] = brow

    return ParsedBOM(
        path=path,
        schema_kind=schema_kind,
        rows=rows,
        refdes_to_row=ref_map,
        total_board_qty=total_board_qty,
    )


def parse_sync_matrix_csv(path: Path) -> List[SyncMatrixRow]:
    """Parse SCHEMATIC_PCB_BOM_SPICE_SYNC_MATRIX.csv."""
    rows: List[SyncMatrixRow] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for raw in csv.DictReader(f):
            ref_expr = (raw.get("refdes") or "").strip()
            try:
                qty = int(float((raw.get("qty") or "0").strip()))
            except ValueError:
                qty = 0
            rows.append(
                SyncMatrixRow(
                    mpn=(raw.get("mpn") or "").strip(),
                    refdes_expr=ref_expr,
                    expanded_refdes=expand_refdes_expr(ref_expr),
                    qty=qty,
                    spice_model=(raw.get("spice_model") or "").strip(),
                    kicad_footprint_and_sch=(raw.get("kicad_footprint_and_sch") or "").strip(),
                    bom_line=(raw.get("bom_line") or "").strip(),
                    mechanical_cad=(raw.get("mechanical_cad") or "").strip(),
                    sync_status=(raw.get("sync_status") or "").strip(),
                )
            )
    return rows
