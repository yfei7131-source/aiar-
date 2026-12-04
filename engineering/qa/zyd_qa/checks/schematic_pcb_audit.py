"""Static schematic, PCB, pin-type, power-device pinout, copperless-net, and DRU coverage audits."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from ..models import CheckResult, Finding, Severity, Status
from ..parsers.kicad_pcb import ParsedDRU, ParsedPCB, parse_kicad_dru, parse_kicad_pcb
from ..parsers.kicad_sch import ParsedSchematic, parse_kicad_sch
from ..provenance import file_record

# Reference pinout specifications for ZYD HALO power-chain & critical ICs.
# Each entry maps part-name substring -> expected pin count + required net-pattern hints per pin.
POWER_DEVICE_SPECS: Dict[str, Dict[str, Any]] = {
    "SGM8199A2": {
        "expected_pins": 6,
        "pin_roles": {
            "1": ("OUT", ("CSA", "OUT")),
            "2": ("GND", ("GND",)),
            "3": ("IN-", ("CSA_IN", "SENSE", "SHUNT", "IN-")),
            "4": ("IN+", ("VBAT", "IN+", "BAT")),
            "5": ("VCC", ("VBAT", "VCC", "VSYS", "3V3")),
            "6": ("REF", ("GND", "REF", "VREF")),
        },
        "source": "SGMICRO SGM8199A2XC6G/TR SC70-6 datasheet",
    },
    "TLV9041": {
        "expected_pins": 5,
        "pin_roles": {
            "1": ("OUT", ("OP_OUT", "OUT")),
            "2": ("IN-", ("ERR_INM", "VREF", "IN-")),
            "3": ("V-", ("GND", "V-")),
            "4": ("IN+", ("ERR_INP", "CSA", "IN+")),
            "5": ("V+", ("VBAT", "VCC", "VSYS", "3V3", "V+")),
        },
        "source": "TI TLV9041IDCKR SC70-5 (SBOS936)",
    },
    "TLV3201": {
        "expected_pins": 5,
        "pin_roles": {
            "1": ("OUT", ("CMP_OUT", "GATE", "OUT")),
            "2": ("GND", ("GND", "V-")),
            "3": ("IN+", ("CMP_INP", "VSYS", "IN+")),
            "4": ("IN-", ("CMP_INM", "DRAIN", "IN-")),
            "5": ("VCC", ("VCC_CMP", "VCC", "VSYS", "V+")),
        },
        "source": "TI TLV3201AIDCKR SC70-5 (SBOS561B)",
    },
    "DMP2160UW": {
        "expected_pins": 3,
        "pin_roles": {
            "1": ("GATE", ("GATE_REV", "CMP_OUT", "GATE")),
            "2": ("SOURCE", ("VSYS", "SOURCE", "S")),
            "3": ("DRAIN", ("DRAIN", "VBAT")),
        },
        "source": "Diodes Inc DMP2160UW-7 SOT-323",
    },
    "DMG2301L": {
        "expected_pins": 3,
        "pin_roles": {
            "1": ("GATE", ("GATE", "OP_OUT")),
            "2": ("SOURCE", ("CSA_IN", "SENSE", "VBAT", "SOURCE")),
            "3": ("DRAIN", ("DRAIN", "VSYS")),
        },
        "source": "Diodes Inc DMG2301L-7 SOT-23-3",
    },
    "BAT54CT": {
        "expected_pins": 3,
        "pin_roles": {
            "1": ("ANODE1", ("DRAIN", "VBAT", "VSYS")),
            "2": ("ANODE2", ("VSYS", "DRAIN", "VBAT")),
            "3": ("CATHODE", ("VCC_CMP", "VCC")),
        },
        "source": "Diodes Inc BAT54CT-7-F SOT-523",
    },
    "MMDT3906V": {
        "expected_pins": 6,
        "pin_roles": {
            "1": ("E1", ("CSA_IN", "VBAT", "E1")),
            "2": ("B1", ("HP_B1", "HP_NODE", "B1")),
            "3": ("C2", ("ERR_INP", "GATE", "C2")),
            "4": ("E2", ("CSA_IN", "VBAT", "E2")),
            "5": ("B2", ("HP_B2", "HP_NODE", "B2")),
            "6": ("C1", ("GATE", "ERR_INP", "C1")),
        },
        "source": "Diodes Inc MMDT3906V-7 SOT-563",
    },
    "BAT54T": {
        "expected_pins": 2,
        "pin_roles": {
            "1": ("ANODE", ("CSA_IN", "HP_NODE", "A")),
            "2": ("CATHODE", ("HP_NODE", "CSA_IN", "K")),
        },
        "source": "Diodes Inc BAT54T-7-F SOD-523",
    },
}

ACTIVE_REF_PREFIXES = ("U", "Q", "IC")
POWER_PIN_NAME_RE = re.compile(
    r"^(GND|AGND|DGND|PGND|VSS|VCC|VDD|VDDA|VDDIO|VBUS|VSYS|VBAT|V\+|V-|3V3|1V8|5V|VIN|VOUT)(_.*)?$",
    re.IGNORECASE,
)
CRITICAL_NET_RE = re.compile(
    r"^(GND|VSYS|VBUS|3V3|1V8|VREF|VBAT|BAT_|CSA_|ERR_|OP_OUT|CMP_|VCC_CMP|GATE|DRAIN|HP_|G_CHG|G_DSG|NTC_|USB_|I2C_|I2S_|SPI_|RF_|SW)",
    re.IGNORECASE,
)


def _match_power_spec(value: str, mpn: str, fp: str) -> Optional[Tuple[str, Dict[str, Any]]]:
    hay = f"{value} {mpn} {fp}".upper()
    for key, spec in POWER_DEVICE_SPECS.items():
        if key in hay:
            return key, spec
    return None


def _is_active_ref(ref: str) -> bool:
    u = ref.upper()
    return any(u.startswith(p) and (len(u) == len(p) or u[len(p)].isdigit() or u[len(p)] == "_") for p in ACTIVE_REF_PREFIXES)


def audit_schematic(
    sch_or_path: ParsedSchematic | Path,
    board_name: Optional[str] = None,
    required_refdes: Optional[Sequence[str]] = None,
    strict_pin_types: bool = True,
    strict_stub_only: bool = False,
) -> CheckResult:
    """Audit a KiCad schematic for empty/formal sheets, dangling labels, pin types, and power device pinouts."""
    sch = parse_kicad_sch(sch_or_path) if isinstance(sch_or_path, Path) else sch_or_path
    bname = board_name or sch.path.stem
    findings: List[Finding] = []
    unknown_items: List[str] = []

    sym_count = len(sch.symbols)
    wire_count = len(sch.wires)
    label_count = len(sch.labels)

    # 1. Empty or formal schematic detection
    if sym_count == 0:
        findings.append(
            Finding(
                code="EMPTY_SCHEMATIC",
                severity=Severity.ERROR,
                category="empty_schematic",
                message=f"Schematic '{bname}' has 0 placed component symbols.",
                board=bname,
                file=str(sch.path),
                evidence={"symbol_count": 0, "wire_count": wire_count, "label_count": label_count},
            )
        )
    elif wire_count == 0 and label_count == 0 and len(sch.power_symbols) == 0:
        findings.append(
            Finding(
                code="FORMAL_UNWIRED_SCHEMATIC",
                severity=Severity.ERROR,
                category="formal_schematic",
                message=f"Schematic '{bname}' places {sym_count} symbols with 0 wires and 0 net labels (formal/unwired placeholder).",
                board=bname,
                file=str(sch.path),
                evidence={"symbol_count": sym_count, "wire_count": 0, "label_count": 0},
            )
        )
    elif sym_count >= 3 and sch.direct_pin_to_pin_clusters == 0 and label_count > 0:
        sev = Severity.ERROR if strict_stub_only else Severity.WARNING
        findings.append(
            Finding(
                code="SCHEMATIC_STUB_LABEL_ONLY",
                severity=sev,
                category="formal_schematic",
                message=(
                    f"Schematic '{bname}' has 0 direct pin-to-pin wire clusters across {sym_count} symbols "
                    f"({wire_count} stub wires, {label_count} net labels); connectivity relies 100% on stub labels."
                ),
                board=bname,
                file=str(sch.path),
                evidence={
                    "symbol_count": sym_count,
                    "wire_count": wire_count,
                    "label_count": label_count,
                    "direct_pin_to_pin_clusters": sch.direct_pin_to_pin_clusters,
                },
            )
        )

    # 2. Detached labels (not touching any wire or pin endpoint)
    for lbl in sch.detached_labels:
        findings.append(
            Finding(
                code="LABEL_DETACHED",
                severity=Severity.ERROR,
                category="dangling_label",
                message=f"Detached {lbl.kind} '{lbl.text}' is not attached to any wire or pin endpoint.",
                board=bname,
                net=lbl.text,
                coord={"x": lbl.x, "y": lbl.y},
                file=str(sch.path),
            )
        )

    # 3. Single-ended local labels (KiCad ERC label_dangling)
    for lbl in sch.single_ended_labels:
        findings.append(
            Finding(
                code="LABEL_DANGLING",
                severity=Severity.ERROR,
                category="dangling_label",
                message=f"Single-ended local label '{lbl.text}' connects to <=1 pin on sheet '{bname}' (KiCad ERC label_dangling).",
                board=bname,
                net=lbl.text,
                coord={"x": lbl.x, "y": lbl.y},
                file=str(sch.path),
            )
        )

    # 4. Unconnected schematic pins (neither net nor no_connect)
    for up in sch.unconnected_pins:
        findings.append(
            Finding(
                code="SCH_PIN_UNCONNECTED",
                severity=Severity.ERROR,
                category="unconnected_pin",
                message=f"Pin {up['pin']} ({up['pin_name']}) of {up['reference']} is unconnected without a no_connect marker.",
                board=bname,
                component=str(up["reference"]),
                pin=str(up["pin"]),
                coord=up["coord"],  # type: ignore[arg-type]
                file=str(sch.path),
            )
        )

    # 5. Wrong / degraded pin types (all-passive active ICs & passive power pins)
    all_passive_active_ics: List[str] = []
    passive_power_pins_count = 0
    pin_type_histogram: Dict[str, int] = {}

    for sym in sch.symbols:
        ptypes = list(sym.pin_types.values())
        for pt in ptypes:
            pin_type_histogram[pt] = pin_type_histogram.get(pt, 0) + 1

        if _is_active_ref(sym.reference) and len(ptypes) >= 3:
            if all(t == "passive" for t in ptypes):
                all_passive_active_ics.append(sym.reference)
                findings.append(
                    Finding(
                        code="WRONG_PIN_TYPE_ALL_PASSIVE_IC",
                        severity=Severity.ERROR if strict_pin_types else Severity.WARNING,
                        category="wrong_pin_type",
                        message=(
                            f"Active device {sym.reference} ({sym.value}) declares all {len(ptypes)} pins as 'passive', "
                            f"disabling KiCad ERC pin-conflict and power-driver checks."
                        ),
                        board=bname,
                        component=sym.reference,
                        file=str(sch.path),
                        evidence={"value": sym.value, "pin_count": len(ptypes), "pin_types": dict(sym.pin_types)},
                    )
                )

            for pnum, pname in sym.pin_names.items():
                ptype = sym.pin_types.get(pnum, "")
                if ptype == "passive" and POWER_PIN_NAME_RE.match(pname or ""):
                    passive_power_pins_count += 1

        # 6. Power-device pinout & pin-count verification
        matched = _match_power_spec(sym.value, sym.mpn, sym.footprint)
        if matched:
            spec_key, spec = matched
            exp_pins = int(spec["expected_pins"])
            actual_pins = set(sym.pin_nets.keys()) | set(sym.pin_numbers)
            if len(actual_pins) != exp_pins:
                findings.append(
                    Finding(
                        code="POWER_DEVICE_PIN_COUNT_MISMATCH",
                        severity=Severity.ERROR,
                        category="power_device_mapping",
                        message=(
                            f"{sym.reference} ({spec_key}) has {len(actual_pins)} pins in schematic, "
                            f"expected {exp_pins} per {spec['source']}."
                        ),
                        board=bname,
                        component=sym.reference,
                        file=str(sch.path),
                        evidence={"expected_pins": exp_pins, "actual_pins": sorted(actual_pins)},
                    )
                )
            for pnum, (role, hints) in spec["pin_roles"].items():
                net = (sym.pin_nets.get(pnum) or "").upper()
                pname = (sym.pin_names.get(pnum) or "").upper()
                if pnum not in actual_pins:
                    findings.append(
                        Finding(
                            code="POWER_DEVICE_MISSING_PIN",
                            severity=Severity.ERROR,
                            category="power_device_mapping",
                            message=f"{sym.reference} ({spec_key}) is missing pin {pnum} ({role}).",
                            board=bname,
                            component=sym.reference,
                            pin=pnum,
                            file=str(sch.path),
                        )
                    )
                    continue
                if net and not any(h in net for h in hints) and not any(h in pname for h in hints):
                    findings.append(
                        Finding(
                            code="POWER_DEVICE_PIN_NET_MISMATCH",
                            severity=Severity.ERROR,
                            category="power_device_mapping",
                            message=(
                                f"{sym.reference} ({spec_key}) pin {pnum} ({role}) maps to net '{sym.pin_nets.get(pnum)}', "
                                f"which does not match expected role hints {list(hints)} ({spec['source']})."
                            ),
                            board=bname,
                            component=sym.reference,
                            pin=pnum,
                            net=sym.pin_nets.get(pnum),
                            file=str(sch.path),
                        )
                    )

    # 7. Required component presence check
    if required_refdes:
        present = {s.reference for s in sch.symbols}
        for req in sorted(set(required_refdes)):
            if req not in present:
                findings.append(
                    Finding(
                        code="MISSING_COMPONENT_SCH",
                        severity=Severity.ERROR,
                        category="missing_component",
                        message=f"Required component '{req}' is missing from schematic '{bname}'.",
                        board=bname,
                        component=req,
                        file=str(sch.path),
                    )
                )

    unknown_items.append(
        "Static schematic audit does not replace native KiCad ERC (run kicad-cli sch erc for full electrical rules)."
    )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    status = Status.PASS if err_count == 0 else Status.FAIL
    return CheckResult(
        check_id=f"SCH_AUDIT:{bname}",
        name=f"Schematic Static Audit ({bname})",
        domain="schematic",
        status=status,
        proven_by="static_parser",
        summary=(
            f"{bname}: {sym_count} symbols, {wire_count} wires, {label_count} labels, "
            f"{len(sch.detached_labels)} detached + {len(sch.single_ended_labels)} dangling labels, "
            f"{len(all_passive_active_ics)} all-passive active ICs, {err_count} errors."
        ),
        metrics={
            "symbol_count": sym_count,
            "wire_count": wire_count,
            "label_count": label_count,
            "detached_labels": len(sch.detached_labels),
            "single_ended_labels": len(sch.single_ended_labels),
            "unconnected_pins": len(sch.unconnected_pins),
            "direct_pin_to_pin_clusters": sch.direct_pin_to_pin_clusters,
            "all_passive_active_ics": len(all_passive_active_ics),
            "passive_power_pins_on_active_ics": passive_power_pins_count,
            "pin_type_histogram": pin_type_histogram,
            "unique_nets": len(sch.nets),
        },
        findings=findings,
        unknown_items=unknown_items,
        inputs=[file_record(sch.path)],
    )


def audit_pcb(
    pcb_or_path: ParsedPCB | Path,
    board_name: Optional[str] = None,
    required_refdes: Optional[Sequence[str]] = None,
    fail_on_copperless_nets: bool = True,
) -> CheckResult:
    """Audit a KiCad PCB for missing components, copperless multi-pad nets, and power-device pad mapping."""
    pcb = parse_kicad_pcb(pcb_or_path) if isinstance(pcb_or_path, Path) else pcb_or_path
    bname = board_name or pcb.path.stem
    findings: List[Finding] = []
    unknown_items: List[str] = []

    if len(pcb.footprints) == 0:
        findings.append(
            Finding(
                code="EMPTY_PCB",
                severity=Severity.ERROR,
                category="empty_pcb",
                message=f"PCB '{bname}' has 0 placed footprints.",
                board=bname,
                file=str(pcb.path),
            )
        )

    # 1. Copperless multi-pad nets (无铜连接网络)
    critical_copperless: List[str] = []
    for nname in pcb.copperless_multipad_nets:
        st = pcb.net_stats[nname]
        is_crit = bool(CRITICAL_NET_RE.match(nname))
        if is_crit:
            critical_copperless.append(nname)
        sev = Severity.ERROR if (fail_on_copperless_nets or is_crit) else Severity.WARNING
        findings.append(
            Finding(
                code="NET_NO_COPPER_CRITICAL" if is_crit else "NET_NO_COPPER",
                severity=sev,
                category="copperless_net",
                message=(
                    f"Multi-pad net '{nname}' ({st.pad_count} pads across {sorted(st.components)}) "
                    f"has 0 copper segments, arcs, vias, or zones on '{bname}'."
                ),
                board=bname,
                net=nname,
                file=str(pcb.path),
                evidence={
                    "pad_count": st.pad_count,
                    "components": sorted(st.components),
                    "critical_net": is_crit,
                },
            )
        )

    # 2. Power-device pad count & pinout mapping verification on PCB
    for fp in pcb.footprints:
        matched = _match_power_spec(fp.value, fp.properties.get("MPN", ""), fp.footprint_lib)
        if not matched:
            continue
        spec_key, spec = matched
        exp_pins = int(spec["expected_pins"])
        pad_nets = fp.pad_nets
        if len(pad_nets) != exp_pins:
            findings.append(
                Finding(
                    code="PCB_POWER_DEVICE_PAD_COUNT_MISMATCH",
                    severity=Severity.ERROR,
                    category="power_device_mapping",
                    message=(
                        f"PCB footprint {fp.reference} ({spec_key}) has {len(pad_nets)} pads, "
                        f"expected {exp_pins} per {spec['source']}."
                    ),
                    board=bname,
                    component=fp.reference,
                    coord={"x": fp.x, "y": fp.y},
                    file=str(pcb.path),
                    evidence={"expected_pins": exp_pins, "actual_pads": sorted(pad_nets.keys())},
                )
            )
        for pnum, (role, hints) in spec["pin_roles"].items():
            if pnum not in pad_nets:
                findings.append(
                    Finding(
                        code="PCB_POWER_DEVICE_MISSING_PAD",
                        severity=Severity.ERROR,
                        category="power_device_mapping",
                        message=f"PCB footprint {fp.reference} ({spec_key}) is missing pad {pnum} ({role}).",
                        board=bname,
                        component=fp.reference,
                        pin=pnum,
                        coord={"x": fp.x, "y": fp.y},
                        file=str(pcb.path),
                    )
                )
                continue
            net = pad_nets[pnum].upper()
            if not net:
                findings.append(
                    Finding(
                        code="PCB_POWER_DEVICE_UNASSIGNED_PAD",
                        severity=Severity.ERROR,
                        category="power_device_mapping",
                        message=f"PCB footprint {fp.reference} ({spec_key}) pad {pnum} ({role}) has no net assigned.",
                        board=bname,
                        component=fp.reference,
                        pin=pnum,
                        coord={"x": fp.x, "y": fp.y},
                        file=str(pcb.path),
                    )
                )
            elif not any(h in net for h in hints):
                findings.append(
                    Finding(
                        code="PCB_POWER_DEVICE_PAD_NET_MISMATCH",
                        severity=Severity.ERROR,
                        category="power_device_mapping",
                        message=(
                            f"PCB footprint {fp.reference} ({spec_key}) pad {pnum} ({role}) connects to net '{pad_nets[pnum]}', "
                            f"expected role hints {list(hints)} ({spec['source']})."
                        ),
                        board=bname,
                        component=fp.reference,
                        pin=pnum,
                        net=pad_nets[pnum],
                        coord={"x": fp.x, "y": fp.y},
                        file=str(pcb.path),
                    )
                )

    # 3. Required components check
    if required_refdes:
        present = {fp.reference for fp in pcb.footprints}
        for req in sorted(set(required_refdes)):
            if req not in present:
                findings.append(
                    Finding(
                        code="MISSING_COMPONENT_PCB",
                        severity=Severity.ERROR,
                        category="missing_component",
                        message=f"Required component '{req}' is missing from PCB '{bname}'.",
                        board=bname,
                        component=req,
                        file=str(pcb.path),
                    )
                )

    # 4. Placeholder value detection
    placeholder_fps = [
        fp.reference for fp in pcb.footprints if "passive" in fp.value.lower() or fp.value.strip() in ("", "~", "TBD", "PLACEHOLDER")
    ]
    if placeholder_fps:
        findings.append(
            Finding(
                code="PCB_PLACEHOLDER_COMPONENT_VALUE",
                severity=Severity.WARNING,
                category="placeholder_component",
                message=f"PCB '{bname}' contains {len(placeholder_fps)} footprints with generic/placeholder values: {placeholder_fps[:10]}",
                board=bname,
                file=str(pcb.path),
                evidence={"references": placeholder_fps},
            )
        )

    unknown_items.append(
        "Static PCB audit checks copper existence and pad nets only; geometric clearances/shorts/annular-ring MUST be proven by native kicad-cli pcb drc."
    )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id=f"PCB_AUDIT:{bname}",
        name=f"PCB Static Copper & Mapping Audit ({bname})",
        domain="pcb",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="static_parser",
        summary=(
            f"{bname}: {len(pcb.footprints)} footprints, {len(pcb.segments)} segments ({pcb.total_copper_length_mm:.2f} mm), "
            f"{len(pcb.vias)} vias, {len(pcb.copperless_multipad_nets)} copperless multi-pad nets "
            f"({len(critical_copperless)} critical), {err_count} errors."
        ),
        metrics={
            "footprints": len(pcb.footprints),
            "segments": len(pcb.segments),
            "arcs": pcb.arc_count,
            "vias": len(pcb.vias),
            "zones": len(pcb.zones),
            "total_copper_length_mm": pcb.total_copper_length_mm,
            "total_nets": len(pcb.net_stats),
            "copperless_multipad_net_count": len(pcb.copperless_multipad_nets),
            "copperless_multipad_nets": pcb.copperless_multipad_nets,
            "critical_copperless_net_count": len(critical_copperless),
            "critical_copperless_nets": critical_copperless,
            "single_pad_net_count": len(pcb.single_pad_nets),
            "placeholder_footprints": placeholder_fps,
        },
        findings=findings,
        unknown_items=unknown_items,
        inputs=[file_record(pcb.path)],
    )


def audit_dru_coverage(
    pcb_or_path: ParsedPCB | Path,
    dru_or_path: ParsedDRU | Path,
    board_name: Optional[str] = None,
) -> CheckResult:
    """Verify that net-specific custom rules in .kicad_dru actually match existing nets on the target PCB."""
    pcb = parse_kicad_pcb(pcb_or_path) if isinstance(pcb_or_path, Path) else pcb_or_path
    dru = parse_kicad_dru(dru_or_path) if isinstance(dru_or_path, Path) else dru_or_path
    bname = board_name or pcb.path.stem
    pcb_net_names = set(pcb.net_stats.keys())
    findings: List[Finding] = []
    rule_coverage: List[Dict[str, Any]] = []

    for rule in dru.rules:
        if not rule.referenced_nets:
            rule_coverage.append({"rule": rule.name, "scope": "global_or_type", "matched_nets": None})
            continue
        matched = sorted(n for n in rule.referenced_nets if n in pcb_net_names)
        unmatched = sorted(n for n in rule.referenced_nets if n not in pcb_net_names)
        rule_coverage.append(
            {
                "rule": rule.name,
                "referenced_nets": rule.referenced_nets,
                "matched_nets": matched,
                "unmatched_nets": unmatched,
            }
        )
        if not matched:
            # Check if board has similarly named nets (e.g. VBUS_5V vs VBUS_5V_MAIN, VSYS vs VSYS_TRUNK)
            likely_board_nets = sorted(
                n
                for n in pcb_net_names
                if any(
                    rn.split("_")[0] == n.split("_")[0] and len(rn.split("_")[0]) >= 3
                    for rn in rule.referenced_nets
                )
            )
            sev = Severity.ERROR if likely_board_nets else Severity.WARNING
            findings.append(
                Finding(
                    code="DRU_RULE_DEAD_NET_CONDITION",
                    severity=sev,
                    category="dru_coverage",
                    message=(
                        f"Custom DRU rule '{rule.name}' targets nets {rule.referenced_nets}, "
                        f"NONE of which exist on '{bname}'"
                        + (f" (board instead has similar nets {likely_board_nets})!" if likely_board_nets else ".")
                    ),
                    board=bname,
                    file=str(dru.path),
                    evidence={
                        "rule": rule.name,
                        "condition": rule.condition,
                        "referenced_nets": rule.referenced_nets,
                        "similar_board_nets": likely_board_nets,
                    },
                )
            )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id=f"DRU_COVERAGE:{bname}",
        name=f"DRU Rule-to-Net Coverage Audit ({bname})",
        domain="pcb_rules",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="static_parser",
        summary=f"{bname}: checked {len(dru.rules)} custom DRU rules; {err_count} dead power/signal rule mismatches.",
        metrics={"rule_count": len(dru.rules), "rule_coverage": rule_coverage},
        findings=findings,
        inputs=[file_record(pcb.path), file_record(dru.path)],
    )
