"""Cross-domain consistency checkers: KiCad SCH <-> PCB <-> BOM <-> SPICE and EasyEDA/JLCEDA."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from ..models import CheckResult, Finding, Severity, Status
from ..parsers.bom import BOMRow, ParsedBOM, SyncMatrixRow, parse_bom_csv, parse_sync_matrix_csv
from ..parsers.jlceda import ParsedJLCEDAProject, parse_jlceda_project
from ..parsers.kicad_pcb import PCBFootprint, ParsedPCB, parse_kicad_pcb
from ..parsers.kicad_sch import ParsedSchematic, parse_kicad_sch
from ..parsers.spice import ParsedSpiceLibrary, ParsedSpiceNetlist, parse_spice_library, parse_spice_netlist
from ..provenance import file_record


def _norm_fp(fp: str) -> str:
    return fp.strip()


def _norm_token(s: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "", s.upper())


def check_sch_pcb_consistency(
    sch_or_path: ParsedSchematic | Path,
    pcb_or_path: ParsedPCB | Path,
    board_name: Optional[str] = None,
) -> CheckResult:
    """Verify 1:1 component, footprint, pin/pad count, and pin-to-net parity between KiCad SCH and PCB."""
    sch = parse_kicad_sch(sch_or_path) if isinstance(sch_or_path, Path) else sch_or_path
    pcb = parse_kicad_pcb(pcb_or_path) if isinstance(pcb_or_path, Path) else pcb_or_path
    bname = board_name or pcb.path.stem

    findings: List[Finding] = []
    sch_map = {s.reference: s for s in sch.symbols if s.on_board and not s.dnp}
    pcb_map = {f.reference: f for f in pcb.footprints if not f.dnp}

    sch_only = sorted(set(sch_map) - set(pcb_map))
    pcb_only = sorted(set(pcb_map) - set(sch_map))
    common = sorted(set(sch_map) & set(pcb_map))

    for ref in sch_only:
        findings.append(
            Finding(
                code="COMPONENT_MISSING_IN_PCB",
                severity=Severity.ERROR,
                category="sch_pcb_consistency",
                message=f"Component {ref} ({sch_map[ref].value}) exists in schematic but is missing from PCB '{bname}'.",
                board=bname,
                component=ref,
                file=str(pcb.path),
            )
        )
    for ref in pcb_only:
        findings.append(
            Finding(
                code="COMPONENT_MISSING_IN_SCH",
                severity=Severity.ERROR,
                category="sch_pcb_consistency",
                message=f"Footprint {ref} ({pcb_map[ref].value}) exists on PCB '{bname}' but is missing from schematic.",
                board=bname,
                component=ref,
                file=str(sch.path),
            )
        )

    fp_mismatches = 0
    pin_count_mismatches = 0
    pin_net_mismatches = 0

    for ref in common:
        s = sch_map[ref]
        p = pcb_map[ref]
        if _norm_fp(s.footprint) != _norm_fp(p.footprint_lib):
            fp_mismatches += 1
            findings.append(
                Finding(
                    code="FOOTPRINT_MISMATCH",
                    severity=Severity.ERROR,
                    category="sch_pcb_consistency",
                    message=(
                        f"{ref} footprint mismatch on '{bname}': schematic='{s.footprint}' vs PCB='{p.footprint_lib}'."
                    ),
                    board=bname,
                    component=ref,
                    evidence={"sch_footprint": s.footprint, "pcb_footprint": p.footprint_lib},
                )
            )

        sch_pins = set(s.pin_nets.keys()) | set(s.pin_numbers)
        pcb_pads = set(p.pad_nets.keys())
        if sch_pins != pcb_pads:
            pin_count_mismatches += 1
            findings.append(
                Finding(
                    code="PIN_PAD_SET_MISMATCH",
                    severity=Severity.ERROR,
                    category="sch_pcb_consistency",
                    message=(
                        f"{ref} pin/pad set mismatch on '{bname}': "
                        f"sch_only={sorted(sch_pins - pcb_pads)}, pcb_only={sorted(pcb_pads - sch_pins)}."
                    ),
                    board=bname,
                    component=ref,
                    evidence={"sch_pins": sorted(sch_pins), "pcb_pads": sorted(pcb_pads)},
                )
            )

        for pin in sorted(sch_pins & pcb_pads):
            snet = s.pin_nets.get(pin) or ""
            pnet = p.pad_nets.get(pin) or ""
            if snet != pnet:
                pin_net_mismatches += 1
                findings.append(
                    Finding(
                        code="PIN_NET_MISMATCH",
                        severity=Severity.ERROR,
                        category="sch_pcb_consistency",
                        message=(
                            f"{ref} pin {pin} net mismatch on '{bname}': "
                            f"schematic='{snet or '<UNCONNECTED>'}' vs PCB='{pnet or '<UNCONNECTED>'}'."
                        ),
                        board=bname,
                        component=ref,
                        pin=pin,
                        net=pnet or snet or None,
                        evidence={"sch_net": snet, "pcb_net": pnet},
                    )
                )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id=f"CONSISTENCY_SCH_PCB:{bname}",
        name=f"Schematic <-> PCB Consistency ({bname})",
        domain="consistency",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="static_parser",
        summary=(
            f"{bname}: {len(common)} matched components, sch_only={len(sch_only)}, pcb_only={len(pcb_only)}, "
            f"fp_mismatches={fp_mismatches}, pin_set_mismatches={pin_count_mismatches}, "
            f"pin_net_mismatches={pin_net_mismatches}."
        ),
        metrics={
            "sch_components": len(sch_map),
            "pcb_components": len(pcb_map),
            "matched_components": len(common),
            "sch_only_count": len(sch_only),
            "pcb_only_count": len(pcb_only),
            "footprint_mismatches": fp_mismatches,
            "pin_set_mismatches": pin_count_mismatches,
            "pin_net_mismatches": pin_net_mismatches,
        },
        findings=findings,
        inputs=[file_record(sch.path), file_record(pcb.path)],
    )


def _match_bom_row_to_footprints(row: BOMRow, all_fps: List[Tuple[str, PCBFootprint]]) -> List[Tuple[str, PCBFootprint]]:
    """Match a BOM row to placed footprints by explicit refdes first, else by MPN/part tokens."""
    if row.refdes_list:
        ref_set = set(row.refdes_list)
        return [(b, fp) for b, fp in all_fps if fp.reference in ref_set]

    # Strip parenthetical notes BEFORE splitting on '/' so values inside '(4.7k/150k/...)' don't leak into MPN tokens
    stripped_mpn = re.sub(r"\([^)]*\)", "", row.mpn).strip()
    alts = [a.strip() for a in re.split(r"\s*/\s*|\s+\+\s+", stripped_mpn) if a.strip()]
    clean_alts = [a for a in alts if len(a) >= 4]
    # Also allow stripping trailing '-SET' / '-MOD' for connector sets (e.g. CN-8PIN-MAG-QR-SET -> CN-8PIN-MAG-QR)
    expanded_alts: List[str] = []
    for a in clean_alts:
        expanded_alts.append(a)
        if a.upper().endswith("-SET") and len(a) > 8:
            expanded_alts.append(a[:-4])

    matched: List[Tuple[str, PCBFootprint]] = []
    for b, fp in all_fps:
        if row.boards and not any(b.upper().startswith(rb) for rb in row.boards):
            continue
        hay = f"{fp.value} {fp.properties.get('MPN', '')} {fp.footprint_lib}".upper()
        hay_norm = _norm_token(hay)
        for cand in expanded_alts:
            c_up = cand.upper()
            c_norm = _norm_token(cand)
            # Handle specialized R6-R1 passive families first (prevent cross-matching 0.1% vs 1%/5% resistors)
            if "ERA-1A" in c_up:
                if "0.1%" in fp.value:
                    matched.append((b, fp))
                break
            if "GRM033" in c_up and row.row_id == "U5-05H":
                if fp.footprint_lib.endswith("PASSIVE_0201") and any(u in fp.value for u in ("pF", "nF")) and "330pF" not in fp.value:
                    matched.append((b, fp))
                break
            if "RC0201" in c_up and row.row_id == "U5-05I":
                if (
                    fp.footprint_lib.endswith("PASSIVE_0201")
                    and re.search(r"(\d+(?:\.\d+)?[kMR])$", fp.value)
                    and "0.1%" not in fp.value
                ):
                    matched.append((b, fp))
                break
            if "SPK_PAD_2P" in row.description.upper() and "SPK_PAD_2P" in hay:
                matched.append((b, fp))
                break
            # Handle ERJ-2BQFRxxxX style wildcard
            if "XXX" in c_up:
                prefix = c_up.split("XXX", 1)[0]
                if len(prefix) >= 5 and prefix in hay:
                    matched.append((b, fp))
                    break
            if c_up in hay or (len(c_norm) >= 6 and c_norm in hay_norm):
                matched.append((b, fp))
                break
    return matched


def check_bom_consistency(
    bom_or_path: ParsedBOM | Path,
    pcbs: Sequence[Tuple[str, ParsedPCB]],
    schematics: Optional[Sequence[Tuple[str, ParsedSchematic]]] = None,
    fail_on_bulk_passive_delta: bool = False,
) -> CheckResult:
    """Verify BOM <-> PCB (and SCH) component, footprint, and quantity consistency."""
    bom = parse_bom_csv(bom_or_path) if isinstance(bom_or_path, Path) else bom_or_path
    findings: List[Finding] = []
    unknown_items: List[str] = []

    all_fps: List[Tuple[str, PCBFootprint]] = []
    fp_by_ref: Dict[str, Tuple[str, PCBFootprint]] = {}
    for bname, pcb in pcbs:
        for fp in pcb.footprints:
            if fp.dnp:
                continue
            all_fps.append((bname, fp))
            fp_by_ref[fp.reference] = (bname, fp)

    inputs = [file_record(bom.path)] + [file_record(p.path) for _, p in pcbs]

    if bom.schema_kind == "flat_refdes":
        bom_refs = set(bom.refdes_to_row.keys())
        pcb_refs = set(fp_by_ref.keys())
        for ref in sorted(bom_refs - pcb_refs):
            row = bom.refdes_to_row[ref]
            findings.append(
                Finding(
                    code="BOM_COMPONENT_MISSING_IN_PCB",
                    severity=Severity.ERROR,
                    category="bom_consistency",
                    message=f"BOM component {ref} ({row.mpn}) is missing from PCB footprints.",
                    component=ref,
                    file=str(bom.path),
                )
            )
        for ref in sorted(pcb_refs - bom_refs):
            bname, fp = fp_by_ref[ref]
            findings.append(
                Finding(
                    code="PCB_COMPONENT_MISSING_IN_BOM",
                    severity=Severity.ERROR,
                    category="bom_consistency",
                    message=f"PCB footprint {ref} ({fp.value}) on '{bname}' is missing from BOM.",
                    board=bname,
                    component=ref,
                    file=str(bom.path),
                )
            )
        for ref in sorted(bom_refs & pcb_refs):
            row = bom.refdes_to_row[ref]
            bname, fp = fp_by_ref[ref]
            if row.footprint and _norm_fp(row.footprint) != _norm_fp(fp.footprint_lib):
                findings.append(
                    Finding(
                        code="BOM_PCB_FOOTPRINT_MISMATCH",
                        severity=Severity.ERROR,
                        category="bom_consistency",
                        message=f"{ref} footprint mismatch: BOM='{row.footprint}' vs PCB='{fp.footprint_lib}'.",
                        board=bname,
                        component=ref,
                    )
                )
            if row.qty and row.refdes_list and row.qty != len(row.refdes_list):
                findings.append(
                    Finding(
                        code="BOM_QTY_REFDES_MISMATCH",
                        severity=Severity.ERROR,
                        category="bom_consistency",
                        message=f"BOM line {row.row_id} declares qty={row.qty} but enumerates {len(row.refdes_list)} refdes.",
                        component=ref,
                    )
                )
    else:
        # Integrated master BOM reconciliation
        verified_rows = 0
        mismatched_rows = 0
        unenumerated_bulk_rows: List[Dict[str, Any]] = []

        for row in bom.rows:
            if not row.is_board_component:
                continue
            is_bulk_allowance = ("~" in row.description) or (row.row_id in ("U5-23", "U5-25"))
            matched = _match_bom_row_to_footprints(row, all_fps)
            if is_bulk_allowance:
                unenumerated_bulk_rows.append(
                    {
                        "row_id": row.row_id,
                        "mpn": row.mpn,
                        "bom_qty": row.qty,
                        "matched_pcb_count": len(matched),
                        "description": row.description,
                    }
                )
                if len(matched) != row.qty:
                    findings.append(
                        Finding(
                            code="BOM_BULK_PASSIVE_QTY_GAP",
                            severity=Severity.ERROR if fail_on_bulk_passive_delta else Severity.WARNING,
                            category="bom_consistency",
                            message=(
                                f"Bulk BOM line {row.row_id} ({row.mpn}) declares qty={row.qty}, "
                                f"but only {len(matched)} matching footprints were identified on PCB1/2/3."
                            ),
                            file=str(bom.path),
                            evidence={"row_id": row.row_id, "bom_qty": row.qty, "pcb_matched": len(matched)},
                        )
                    )
                    unknown_items.append(
                        f"BOM line {row.row_id} ({row.mpn}, qty={row.qty}) lacks explicit RefDes list; cannot prove 1:1 RefDes parity."
                    )
                continue

            if len(matched) == row.qty:
                verified_rows += 1
            else:
                mismatched_rows += 1
                findings.append(
                    Finding(
                        code="BOM_PCB_QTY_MISMATCH",
                        severity=Severity.ERROR,
                        category="bom_consistency",
                        message=(
                            f"BOM line {row.row_id} ({row.mpn}, boards={row.boards}) expects qty={row.qty}, "
                            f"found {len(matched)} placed footprints on PCBs ({[fp.reference for _, fp in matched]})."
                        ),
                        file=str(bom.path),
                        evidence={
                            "row_id": row.row_id,
                            "mpn": row.mpn,
                            "expected_qty": row.qty,
                            "actual_qty": len(matched),
                            "matched_refdes": [fp.reference for _, fp in matched],
                        },
                    )
                )

        if bom.total_board_qty != len(all_fps):
            findings.append(
                Finding(
                    code="BOM_TOTAL_BOARD_QTY_DELTA",
                    severity=Severity.ERROR if fail_on_bulk_passive_delta else Severity.WARNING,
                    category="bom_consistency",
                    message=(
                        f"Integrated BOM declares {bom.total_board_qty} board-level components, "
                        f"whereas PCBs contain {len(all_fps)} placed footprints (delta={len(all_fps) - bom.total_board_qty})."
                    ),
                    file=str(bom.path),
                    evidence={"bom_total_board_qty": bom.total_board_qty, "pcb_total_footprints": len(all_fps)},
                )
            )

    if schematics:
        sch_total = sum(len([s for s in sch.symbols if s.on_board and not s.dnp]) for _, sch in schematics)
        if sch_total != len(all_fps):
            findings.append(
                Finding(
                    code="SCH_TOTAL_QTY_VS_PCB_MISMATCH",
                    severity=Severity.ERROR,
                    category="bom_consistency",
                    message=f"Total schematic symbols ({sch_total}) != total PCB footprints ({len(all_fps)}).",
                )
            )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id="CONSISTENCY_BOM_PCB",
        name="BOM <-> PCB/Schematic Consistency",
        domain="consistency",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="static_parser",
        summary=(
            f"BOM ({bom.schema_kind}, {len(bom.rows)} rows, board_qty={bom.total_board_qty}) vs "
            f"PCB footprints ({len(all_fps)}): {err_count} errors, "
            f"{sum(1 for f in findings if f.severity == Severity.WARNING)} warnings."
        ),
        metrics={
            "bom_schema": bom.schema_kind,
            "bom_rows": len(bom.rows),
            "bom_total_board_qty": bom.total_board_qty,
            "pcb_total_footprints": len(all_fps),
        },
        findings=findings,
        unknown_items=unknown_items,
        inputs=inputs,
    )


def check_spice_hw_consistency(
    spice_lib_or_path: ParsedSpiceLibrary | Path,
    pcbs: Sequence[Tuple[str, ParsedPCB]],
    bom: Optional[ParsedBOM] = None,
    sync_matrix_path: Optional[Path] = None,
    spice_netlists: Optional[Sequence[ParsedSpiceNetlist]] = None,
) -> CheckResult:
    """Verify power-chain device consistency across SPICE library/netlists, KiCad PCBs, and BOM."""
    lib = parse_spice_library(spice_lib_or_path) if isinstance(spice_lib_or_path, Path) else spice_lib_or_path
    findings: List[Finding] = []
    unknown_items: List[str] = []
    inputs = [file_record(lib.path)] + [file_record(p.path) for _, p in pcbs]
    if bom:
        inputs.append(file_record(bom.path))

    all_fps: Dict[str, Tuple[str, PCBFootprint]] = {}
    all_fp_list: List[Tuple[str, PCBFootprint]] = []
    for bname, pcb in pcbs:
        for fp in pcb.footprints:
            if not fp.dnp:
                all_fps[fp.reference] = (bname, fp)
                all_fp_list.append((bname, fp))

    # 1. Check for non-physical behavioral shortcuts inside SPICE power ideal-diode subckt
    for sub_name, sub in lib.subckts.items():
        if "IDEAL_DIODE" in sub_name.upper():
            for bsrc in sub.behavioral_sources:
                if any(k in bsrc.lower() for k in ("b_vsup", "v_rev_th", "b_gate")):
                    findings.append(
                        Finding(
                            code="SPICE_BEHAVIORAL_SHORTCUT_DETECTED",
                            severity=Severity.ERROR,
                            category="spice_hw_consistency",
                            message=(
                                f"SPICE subckt '{sub_name}' uses non-physical behavioral shortcut '{bsrc}' "
                                f"that does not map to a real physical BOM/PCB device."
                            ),
                            file=str(lib.path),
                            evidence={"subckt": sub_name, "line": bsrc},
                        )
                    )

    # 2. Check Sync Matrix rows against SPICE lib + PCBs + BOM
    bom_by_id = {r.row_id: r for r in bom.rows} if bom else {}
    checked_sync_rows = 0
    if sync_matrix_path and sync_matrix_path.exists():
        inputs.append(file_record(sync_matrix_path))
        sync_rows = parse_sync_matrix_csv(sync_matrix_path)
        lib_raw_text = "\n".join(lib.raw_lines)
        netlist_text = ""
        if spice_netlists:
            for nl in spice_netlists:
                netlist_text += "\n" + nl.path.read_text(encoding="utf-8", errors="replace")

        for srow in sync_rows:
            checked_sync_rows += 1
            # 2a. Verify SPICE model exists in .lib or netlists
            smod = srow.spice_model
            if re.match(r"^[A-Za-z][A-Za-z0-9_]+$", smod):
                if smod not in lib.subckts and smod not in lib.models and smod not in lib_raw_text:
                    findings.append(
                        Finding(
                            code="SPICE_MODEL_MISSING_IN_LIB",
                            severity=Severity.ERROR,
                            category="spice_hw_consistency",
                            message=f"Sync matrix device '{srow.mpn}' expects SPICE model '{smod}', not found in '{lib.path.name}'.",
                            file=str(lib.path),
                            evidence={"mpn": srow.mpn, "spice_model": smod},
                        )
                    )
            elif "=" in smod:
                # Parametric element like C_boot=330p or L_1=2.2u + R_L1=0.120
                key_tok = smod.split("=", 1)[0].strip()
                if key_tok not in lib_raw_text and key_tok not in netlist_text:
                    findings.append(
                        Finding(
                            code="SPICE_ELEMENT_MISSING",
                            severity=Severity.ERROR,
                            category="spice_hw_consistency",
                            message=f"Sync matrix passive '{srow.mpn}' expects SPICE element '{key_tok}', not found in SPICE sources.",
                            file=str(lib.path),
                            evidence={"mpn": srow.mpn, "spice_model": smod},
                        )
                    )

            # 2b. Verify PCB footprint existence for explicit refdes
            if srow.expanded_refdes:
                missing_refs = [r for r in srow.expanded_refdes if r not in all_fps]
                if missing_refs:
                    findings.append(
                        Finding(
                            code="SYNC_MATRIX_REFDES_MISSING_IN_PCB",
                            severity=Severity.ERROR,
                            category="spice_hw_consistency",
                            message=(
                                f"Power/SPICE device '{srow.mpn}' refdes {missing_refs} missing from PCBs "
                                f"(expected {srow.expanded_refdes})."
                            ),
                            evidence={"mpn": srow.mpn, "missing_refdes": missing_refs},
                        )
                    )
                if len(srow.expanded_refdes) != srow.qty:
                    findings.append(
                        Finding(
                            code="SYNC_MATRIX_QTY_INCONSISTENT",
                            severity=Severity.ERROR,
                            category="spice_hw_consistency",
                            message=f"Sync matrix '{srow.mpn}' qty={srow.qty} != expanded refdes count {len(srow.expanded_refdes)}.",
                        )
                    )
                # Check PCB footprint library match where explicit HALO_R6R1:xxx given
                m_fp = re.match(r"^(HALO_[A-Z0-9]+:[A-Za-z0-9_]+)$", srow.kicad_footprint_and_sch.split()[0])
                if m_fp:
                    exp_fp = m_fp.group(1)
                    for r in srow.expanded_refdes:
                        if r in all_fps:
                            bname, fp = all_fps[r]
                            if fp.footprint_lib != exp_fp:
                                findings.append(
                                    Finding(
                                        code="SYNC_MATRIX_FOOTPRINT_MISMATCH",
                                        severity=Severity.ERROR,
                                        category="spice_hw_consistency",
                                        message=f"{r} ({srow.mpn}) PCB footprint='{fp.footprint_lib}', expected '{exp_fp}'.",
                                        board=bname,
                                        component=r,
                                    )
                                )

            # 2c. Verify BOM line reference & qty
            if bom and srow.bom_line:
                m_bom = re.match(r"^([A-Za-z0-9-]+)", srow.bom_line)
                if m_bom:
                    bid = m_bom.group(1)
                    brow = bom_by_id.get(bid)
                    if not brow:
                        findings.append(
                            Finding(
                                code="SYNC_MATRIX_BOM_LINE_MISSING",
                                severity=Severity.ERROR,
                                category="spice_hw_consistency",
                                message=f"Sync matrix '{srow.mpn}' references BOM line '{bid}', not found in BOM.",
                                file=str(bom.path),
                            )
                        )
                    elif brow.qty != srow.qty:
                        findings.append(
                            Finding(
                                code="SYNC_MATRIX_BOM_QTY_MISMATCH",
                                severity=Severity.ERROR,
                                category="spice_hw_consistency",
                                message=f"BOM line '{bid}' qty={brow.qty} != sync matrix qty={srow.qty} for '{srow.mpn}'.",
                                file=str(bom.path),
                            )
                        )
    else:
        # Fallback: verify all core R6-R1 subckts in .lib have corresponding active devices on PCB
        sub_to_part = {
            "TLV3201": "TLV3201",
            "TLV9041": "TLV9041",
            "SGM8199A2": "SGM8199A2",
            "DMG2301L": "DMG2301L",
            "DMP2160UW": "DMP2160UW",
            "TPS62A01": "TPS62A01",
            "LP5907": "LP5907",
        }
        for sub_name in lib.subckts:
            for key, part_hint in sub_to_part.items():
                if key in sub_name.upper():
                    found = [fp.reference for _, fp in all_fp_list if part_hint in f"{fp.value} {fp.footprint_lib}".upper()]
                    if not found:
                        findings.append(
                            Finding(
                                code="SPICE_DEVICE_MISSING_ON_PCB",
                                severity=Severity.ERROR,
                                category="spice_hw_consistency",
                                message=f"SPICE subckt '{sub_name}' has no matching '{part_hint}' footprint on any PCB.",
                                file=str(lib.path),
                            )
                        )

    unknown_items.append(
        "Static SPICE-to-PCB check verifies device presence, quantities, and behavioral shortcuts; dynamic electrical equivalence requires native ngspice execution."
    )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id="CONSISTENCY_SPICE_HW",
        name="SPICE <-> Hardware (PCB/BOM) Consistency",
        domain="consistency",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="static_parser",
        summary=(
            f"SPICE lib ({len(lib.subckts)} subckts, {len(lib.models)} models) vs PCBs/BOM "
            f"(sync_rows={checked_sync_rows}): {err_count} errors."
        ),
        metrics={
            "spice_subckts": sorted(lib.subckts.keys()),
            "spice_models": sorted(lib.models.keys()),
            "sync_matrix_rows_checked": checked_sync_rows,
        },
        findings=findings,
        unknown_items=unknown_items,
        inputs=inputs,
    )


def check_jlceda_project(
    project_or_path: ParsedJLCEDAProject | Path,
    bom_path: Optional[Path] = None,
) -> CheckResult:
    """Validate an EasyEDA Pro / JLCPCB EDA native project (.epro2/.eprj3/.eprj2) or Agent 6 JSON export."""
    proj = parse_jlceda_project(project_or_path) if isinstance(project_or_path, Path) else project_or_path
    findings: List[Finding] = []
    unknown_items: List[str] = []
    inputs = [file_record(proj.path)]

    if not proj.documents_parsed:
        findings.append(
            Finding(
                code="JLCEDA_NO_VERIFIABLE_DOCS",
                severity=Severity.ERROR,
                category="jlceda_audit",
                message=f"No verifiable EasyEDA Pro V3 documents or export payloads found in '{proj.path}'.",
                file=str(proj.path),
            )
        )

    # 1. Empty / unwired schematic check
    if len(proj.sch_components) == 0:
        findings.append(
            Finding(
                code="JLCEDA_EMPTY_SCHEMATIC",
                severity=Severity.ERROR,
                category="empty_schematic",
                message=f"JLCEDA project '{proj.project_name}' has 0 schematic components.",
                file=str(proj.path),
            )
        )
    elif proj.sch_wire_count == 0 and len(proj.sch_labels) == 0:
        findings.append(
            Finding(
                code="JLCEDA_UNWIRED_SCHEMATIC",
                severity=Severity.ERROR,
                category="formal_schematic",
                message=f"JLCEDA schematic '{proj.project_name}' has {len(proj.sch_components)} components with 0 wires and 0 labels.",
                file=str(proj.path),
            )
        )

    # 2. Detached labels
    for lbl in proj.sch_labels:
        if lbl.get("connected") is False:
            findings.append(
                Finding(
                    code="JLCEDA_LABEL_DANGLING",
                    severity=Severity.ERROR,
                    category="dangling_label",
                    message=f"JLCEDA dangling label '{lbl.get('name')}'.",
                    net=str(lbl.get("name") or ""),
                    file=str(proj.path),
                )
            )

    # 3. SCH <-> PCB component, footprint, and pin-net parity
    sch_refs = set(proj.sch_components.keys())
    pcb_refs = set(proj.pcb_components.keys())
    for ref in sorted(sch_refs - pcb_refs):
        findings.append(
            Finding(
                code="JLCEDA_COMPONENT_MISSING_IN_PCB",
                severity=Severity.ERROR,
                category="sch_pcb_consistency",
                message=f"JLCEDA component {ref} exists in schematic but is missing in PCB.",
                component=ref,
                file=str(proj.path),
            )
        )
    for ref in sorted(pcb_refs - sch_refs):
        findings.append(
            Finding(
                code="JLCEDA_COMPONENT_MISSING_IN_SCH",
                severity=Severity.ERROR,
                category="sch_pcb_consistency",
                message=f"JLCEDA footprint {ref} exists in PCB but is missing in schematic.",
                component=ref,
                file=str(proj.path),
            )
        )
    for ref in sorted(sch_refs & pcb_refs):
        sc = proj.sch_components[ref]
        pc = proj.pcb_components[ref]
        if sc.footprint and pc.footprint and sc.footprint != pc.footprint:
            findings.append(
                Finding(
                    code="JLCEDA_FOOTPRINT_MISMATCH",
                    severity=Severity.ERROR,
                    category="sch_pcb_consistency",
                    message=f"JLCEDA {ref} footprint mismatch: SCH='{sc.footprint}' vs PCB='{pc.footprint}'.",
                    component=ref,
                )
            )
        if sc.pins and pc.pins:
            for pnum in sorted(set(sc.pins) | set(pc.pins)):
                sn = sc.pins.get(pnum, "")
                pn = pc.pins.get(pnum, "")
                if sn != pn:
                    findings.append(
                        Finding(
                            code="JLCEDA_PIN_NET_MISMATCH",
                            severity=Severity.ERROR,
                            category="sch_pcb_consistency",
                            message=f"JLCEDA {ref} pin {pnum} net mismatch: SCH='{sn}' vs PCB='{pn}'.",
                            component=ref,
                            pin=pnum,
                            net=pn or sn or None,
                        )
                    )

    # 4. Copperless multi-pad PCB nets
    copperless = sorted(n for n, ni in proj.pcb_nets.items() if ni.pad_count >= 2 and not ni.has_copper)
    for nname in copperless:
        ni = proj.pcb_nets[nname]
        findings.append(
            Finding(
                code="JLCEDA_NET_NO_COPPER",
                severity=Severity.ERROR,
                category="copperless_net",
                message=f"JLCEDA PCB multi-pad net '{nname}' ({ni.pad_count} pads) has 0 copper tracks/vias/zones.",
                net=nname,
                file=str(proj.path),
            )
        )

    # 5. Optional BOM cross-check
    if bom_path and bom_path.exists():
        inputs.append(file_record(bom_path))
        bom = parse_bom_csv(bom_path)
        if bom.schema_kind == "flat_refdes":
            bom_refs = set(bom.refdes_to_row.keys())
            for ref in sorted(bom_refs - pcb_refs):
                findings.append(
                    Finding(
                        code="JLCEDA_BOM_MISSING_IN_PCB",
                        severity=Severity.ERROR,
                        category="bom_consistency",
                        message=f"BOM component {ref} missing from JLCEDA PCB.",
                        component=ref,
                    )
                )
            for ref in sorted(pcb_refs - bom_refs):
                findings.append(
                    Finding(
                        code="JLCEDA_PCB_MISSING_IN_BOM",
                        severity=Severity.ERROR,
                        category="bom_consistency",
                        message=f"JLCEDA PCB component {ref} missing from BOM.",
                        component=ref,
                    )
                )

    # 6. Embedded native DRC/ERC check (never fabricate PASS if missing!)
    if proj.drc_report is not None:
        drc_errs = int(proj.drc_report.get("errors", len(proj.drc_report.get("violations", []))))
        if drc_errs > 0:
            findings.append(
                Finding(
                    code="JLCEDA_NATIVE_DRC_FAIL",
                    severity=Severity.ERROR,
                    category="drc",
                    message=f"JLCEDA exported DRC reports {drc_errs} errors.",
                    evidence=proj.drc_report,
                )
            )
    else:
        unknown_items.append("JLCEDA native DRC report not included in artifact; geometric DRC status is UNKNOWN/NOT_RUN.")

    if proj.erc_report is not None:
        erc_errs = int(proj.erc_report.get("errors", len(proj.erc_report.get("violations", []))))
        if erc_errs > 0:
            findings.append(
                Finding(
                    code="JLCEDA_NATIVE_ERC_FAIL",
                    severity=Severity.ERROR,
                    category="erc",
                    message=f"JLCEDA exported ERC reports {erc_errs} errors.",
                    evidence=proj.erc_report,
                )
            )
    else:
        unknown_items.append("JLCEDA native ERC report not included in artifact; electrical ERC status is UNKNOWN/NOT_RUN.")

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    status = Status.FAIL if err_count > 0 else Status.PASS
    return CheckResult(
        check_id=f"JLCEDA_AUDIT:{proj.project_name}",
        name=f"JLCEDA / EasyEDA Pro Verifiable Audit ({proj.project_name})",
        domain="jlceda",
        status=status,
        proven_by="static_parser",
        summary=(
            f"JLCEDA ({proj.source_format}): {len(proj.sch_components)} SCH comps, {len(proj.pcb_components)} PCB comps, "
            f"{proj.pcb_track_count} tracks, {proj.pcb_via_count} vias, {len(copperless)} copperless nets, {err_count} errors."
        ),
        metrics={
            "source_format": proj.source_format,
            "documents_parsed": proj.documents_parsed,
            "sch_components": len(proj.sch_components),
            "pcb_components": len(proj.pcb_components),
            "sch_wires": proj.sch_wire_count,
            "pcb_tracks": proj.pcb_track_count,
            "pcb_vias": proj.pcb_via_count,
            "copperless_nets": copperless,
            "has_drc_report": proj.drc_report is not None,
            "has_erc_report": proj.erc_report is not None,
        },
        findings=findings,
        unknown_items=unknown_items,
        inputs=inputs,
    )
