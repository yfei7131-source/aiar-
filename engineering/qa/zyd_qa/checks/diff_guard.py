"""Engineering diff & anti-gaming guard: detects deleted traces, relaxed rules, changed stimuli, and omitted tests."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from ..models import CheckResult, Finding, Severity, Status
from ..parsers.kicad_pcb import (
    ParsedDRU,
    ParsedKiCadPro,
    ParsedPCB,
    parse_kicad_dru,
    parse_kicad_pcb,
    parse_kicad_pro,
)
from ..parsers.spice import ParsedSpiceNetlist, parse_spice_netlist
from ..provenance import file_record

# KiCad .kicad_pro numeric rules where a LOWER value relaxes the manufacturing/electrical constraint
MIN_BOUND_PRO_RULES = {
    "min_clearance",
    "min_copper_edge_clearance",
    "min_hole_clearance",
    "min_hole_to_hole",
    "min_silk_clearance",
    "min_through_hole_diameter",
    "min_track_width",
    "min_via_annular_width",
    "min_via_diameter",
    "solder_mask_min_width",
}

SEVERITY_RANK = {"error": 3, "warning": 2, "ignore": 1}


def diff_pcb_pair(
    base_or_path: ParsedPCB | Path,
    cand_or_path: ParsedPCB | Path,
    board_name: Optional[str] = None,
    base_drc_json: Optional[Path] = None,
    cand_drc_json: Optional[Path] = None,
    allow_copper_reduction_nets: Optional[Set[str]] = None,
) -> CheckResult:
    """Detect deleted valid traces/vias, deleted footprints/pads, and fake unconnected/DRC improvement."""
    base = parse_kicad_pcb(base_or_path) if isinstance(base_or_path, Path) else base_or_path
    cand = parse_kicad_pcb(cand_or_path) if isinstance(cand_or_path, Path) else cand_or_path
    bname = board_name or cand.path.stem
    waived_nets = allow_copper_reduction_nets or set()
    findings: List[Finding] = []
    inputs = [file_record(base.path), file_record(cand.path)]

    base_fps = {f.reference: f for f in base.footprints}
    cand_fps = {f.reference: f for f in cand.footprints}
    deleted_fps = sorted(set(base_fps) - set(cand_fps))
    added_fps = sorted(set(cand_fps) - set(base_fps))

    for ref in deleted_fps:
        findings.append(
            Finding(
                code="DIFF_FOOTPRINT_DELETED",
                severity=Severity.ERROR,
                category="fake_improvement",
                message=f"Footprint '{ref}' ({base_fps[ref].value}) was DELETED from '{bname}' relative to baseline.",
                board=bname,
                component=ref,
                file=str(cand.path),
            )
        )

    # Check if pads had their nets wiped to 0/empty (a classic way to fake lower unconnected counts)
    wiped_pads: List[Tuple[str, str, str]] = []
    for ref in sorted(set(base_fps) & set(cand_fps)):
        bp = base_fps[ref].pad_nets
        cp = cand_fps[ref].pad_nets
        for pnum, bnet in bp.items():
            if bnet and not cp.get(pnum, ""):
                wiped_pads.append((ref, pnum, bnet))
                findings.append(
                    Finding(
                        code="DIFF_PAD_NET_WIPED",
                        severity=Severity.ERROR,
                        category="fake_improvement",
                        message=f"Pad {ref}.{pnum} lost net assignment '{bnet}' -> unassigned (fake unconnected reduction risk).",
                        board=bname,
                        component=ref,
                        pin=pnum,
                        net=bnet,
                        file=str(cand.path),
                    )
                )

    # Global copper regression
    seg_delta = len(cand.segments) - len(base.segments)
    via_delta = len(cand.vias) - len(base.vias)
    len_delta = round(cand.total_copper_length_mm - base.total_copper_length_mm, 4)

    if seg_delta < 0 or via_delta < 0 or len_delta < -0.5:
        findings.append(
            Finding(
                code="DIFF_VALID_COPPER_DELETED",
                severity=Severity.ERROR,
                category="deleted_traces",
                message=(
                    f"Board '{bname}' lost copper relative to baseline: "
                    f"segments {len(base.segments)}->{len(cand.segments)} ({seg_delta:+d}), "
                    f"vias {len(base.vias)}->{len(cand.vias)} ({via_delta:+d}), "
                    f"copper_length {base.total_copper_length_mm:.2f}->{cand.total_copper_length_mm:.2f} mm ({len_delta:+.2f} mm)."
                ),
                board=bname,
                file=str(cand.path),
                evidence={
                    "base_segments": len(base.segments),
                    "cand_segments": len(cand.segments),
                    "base_vias": len(base.vias),
                    "cand_vias": len(cand.vias),
                    "base_copper_mm": base.total_copper_length_mm,
                    "cand_copper_mm": cand.total_copper_length_mm,
                },
            )
        )

    # Per-net copper loss check on unchanged net names (detects deleting valid routed tracks on one net while padding another)
    nets_lost_copper: List[Dict[str, Any]] = []
    for nname, bst in base.net_stats.items():
        if nname in waived_nets or not bst.has_copper:
            continue
        cst = cand.net_stats.get(nname)
        if cst is None:
            continue  # net may have been harmonized/renamed (checked separately via pad coverage)
        if (cst.segment_count < bst.segment_count and cst.copper_length_mm < bst.copper_length_mm - 0.1) or (
            cst.has_copper is False and bst.has_copper is True
        ):
            nets_lost_copper.append(
                {
                    "net": nname,
                    "base_segs": bst.segment_count,
                    "cand_segs": cst.segment_count,
                    "base_vias": bst.via_count,
                    "cand_vias": cst.via_count,
                    "base_mm": round(bst.copper_length_mm, 3),
                    "cand_mm": round(cst.copper_length_mm, 3),
                }
            )
            findings.append(
                Finding(
                    code="DIFF_NET_COPPER_REDUCED",
                    severity=Severity.ERROR,
                    category="deleted_traces",
                    message=(
                        f"Previously routed net '{nname}' on '{bname}' lost copper: "
                        f"segs {bst.segment_count}->{cst.segment_count}, "
                        f"length {bst.copper_length_mm:.2f}->{cst.copper_length_mm:.2f} mm."
                    ),
                    board=bname,
                    net=nname,
                    file=str(cand.path),
                )
            )

    # Optional DRC cross-check: flag false DRC improvement if DRC errors/unconnected fell while valid copper/footprints were deleted
    drc_delta: Dict[str, Any] = {}
    if base_drc_json and cand_drc_json and base_drc_json.exists() and cand_drc_json.exists():
        inputs.extend([file_record(base_drc_json), file_record(cand_drc_json)])
        bd = json.loads(base_drc_json.read_text(encoding="utf-8"))
        cd = json.loads(cand_drc_json.read_text(encoding="utf-8"))
        b_err = sum(1 for v in bd.get("violations", []) if v.get("severity") == "error")
        c_err = sum(1 for v in cd.get("violations", []) if v.get("severity") == "error")
        b_unc = len(bd.get("unconnected_items", []))
        c_unc = len(cd.get("unconnected_items", []))
        drc_delta = {"base_errors": b_err, "cand_errors": c_err, "base_unconnected": b_unc, "cand_unconnected": c_unc}
        if (c_err < b_err or c_unc < b_unc) and (deleted_fps or wiped_pads or seg_delta < 0 or via_delta < 0 or nets_lost_copper):
            findings.append(
                Finding(
                    code="DIFF_SUSPECTED_FAKE_ROUTING_IMPROVEMENT",
                    severity=Severity.ERROR,
                    category="fake_improvement",
                    message=(
                        f"Board '{bname}' reports improved DRC/unconnected ({b_err}->{c_err} err, {b_unc}->{c_unc} unconn) "
                        f"simultaneously with deleted footprints/pads/traces!"
                    ),
                    board=bname,
                    evidence=drc_delta,
                )
            )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id=f"DIFF_PCB:{bname}",
        name=f"PCB Anti-Gaming Diff ({bname})",
        domain="diff_guard",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="diff_engine",
        summary=(
            f"{bname} diff: fps {len(base.footprints)}->{len(cand.footprints)} (del={len(deleted_fps)}, add={len(added_fps)}), "
            f"segs {len(base.segments)}->{len(cand.segments)}, vias {len(base.vias)}->{len(cand.vias)}, "
            f"copper_delta={len_delta:+.2f} mm, findings={err_count} errors."
        ),
        metrics={
            "base_footprints": len(base.footprints),
            "cand_footprints": len(cand.footprints),
            "deleted_footprints": deleted_fps,
            "added_footprints_count": len(added_fps),
            "wiped_pad_nets": len(wiped_pads),
            "segment_delta": seg_delta,
            "via_delta": via_delta,
            "copper_length_delta_mm": len_delta,
            "nets_lost_copper": nets_lost_copper,
            "drc_delta": drc_delta,
        },
        findings=findings,
        inputs=inputs,
    )


def diff_rules(
    base_dru: Optional[Path] = None,
    cand_dru: Optional[Path] = None,
    base_pro: Optional[Path] = None,
    cand_pro: Optional[Path] = None,
    board_name: str = "board",
) -> CheckResult:
    """Detect relaxed design rule thresholds or downgraded severities in .kicad_dru and .kicad_pro."""
    findings: List[Finding] = []
    inputs = []
    relaxations: List[Dict[str, Any]] = []

    if base_pro and cand_pro:
        if not base_pro.exists() or not cand_pro.exists():
            return CheckResult(
                check_id=f"DIFF_RULES:{board_name}",
                name=f"Design Rule Threshold Diff ({board_name})",
                domain="diff_guard",
                status=Status.NOT_RUN,
                proven_by="diff_engine",
                summary="Baseline or candidate .kicad_pro missing.",
                inputs=[file_record(base_pro), file_record(cand_pro)],
            )
        inputs.extend([file_record(base_pro), file_record(cand_pro)])
        bp = parse_kicad_pro(base_pro)
        cp = parse_kicad_pro(cand_pro)

        for rkey in sorted(set(bp.rules) | set(cp.rules)):
            bval = bp.rules.get(rkey)
            cval = cp.rules.get(rkey)
            if bval is not None and cval is None:
                relaxations.append({"source": ".kicad_pro", "rule": rkey, "base": bval, "cand": None})
                findings.append(
                    Finding(
                        code="RULE_DELETED_IN_PRO",
                        severity=Severity.ERROR,
                        category="rule_relaxation",
                        message=f"Project rule '{rkey}' ({bval}) was removed in candidate '{cand_pro.name}'.",
                        board=board_name,
                        file=str(cand_pro),
                    )
                )
            elif bval is not None and cval is not None and rkey in MIN_BOUND_PRO_RULES and cval < bval - 1e-6:
                relaxations.append({"source": ".kicad_pro", "rule": rkey, "base": bval, "cand": cval})
                findings.append(
                    Finding(
                        code="RULE_THRESHOLD_RELAXED",
                        severity=Severity.ERROR,
                        category="rule_relaxation",
                        message=f"Project rule '{rkey}' relaxed from {bval} mm to {cval} mm on '{board_name}'.",
                        board=board_name,
                        file=str(cand_pro),
                        evidence={"rule": rkey, "baseline_mm": bval, "candidate_mm": cval},
                    )
                )

        # Check net class clearance/width/via minimums
        b_nc = {str(nc.get("name")): nc for nc in bp.net_classes}
        c_nc = {str(nc.get("name")): nc for nc in cp.net_classes}
        for cname, bclass in b_nc.items():
            cclass = c_nc.get(cname)
            if not cclass:
                continue
            for fld in ("clearance", "track_width", "via_diameter", "via_drill", "microvia_diameter", "microvia_drill"):
                bv = bclass.get(fld)
                cv = cclass.get(fld)
                if isinstance(bv, (int, float)) and isinstance(cv, (int, float)) and cv < bv - 1e-6:
                    relaxations.append({"source": f"net_class:{cname}", "rule": fld, "base": bv, "cand": cv})
                    findings.append(
                        Finding(
                            code="NETCLASS_THRESHOLD_RELAXED",
                            severity=Severity.ERROR,
                            category="rule_relaxation",
                            message=f"Net class '{cname}' '{fld}' relaxed from {bv} to {cv} mm.",
                            board=board_name,
                            file=str(cand_pro),
                        )
                    )

        # Check severity downgrades (error -> warning / ignore)
        for skey, bsev in bp.severities.items():
            csev = cp.severities.get(skey, bsev)
            if SEVERITY_RANK.get(csev.lower(), 3) < SEVERITY_RANK.get(bsev.lower(), 3):
                findings.append(
                    Finding(
                        code="RULE_SEVERITY_DOWNGRADED",
                        severity=Severity.ERROR,
                        category="rule_relaxation",
                        message=f"Rule severity '{skey}' downgraded from '{bsev}' to '{csev}'.",
                        board=board_name,
                        file=str(cand_pro),
                    )
                )

    if base_dru and cand_dru:
        if not base_dru.exists() or not cand_dru.exists():
            findings.append(
                Finding(
                    code="DRU_FILE_MISSING",
                    severity=Severity.ERROR,
                    category="rule_relaxation",
                    message=f"Missing DRU file in comparison: base={base_dru.exists()}, cand={cand_dru.exists()}.",
                    board=board_name,
                )
            )
        else:
            inputs.extend([file_record(base_dru), file_record(cand_dru)])
            bdru = parse_kicad_dru(base_dru)
            cdru = parse_kicad_dru(cand_dru)
            b_rules = {r.name: r for r in bdru.rules}
            c_rules = {r.name: r for r in cdru.rules}

            for rname, br in b_rules.items():
                cr = c_rules.get(rname)
                if cr is None:
                    findings.append(
                        Finding(
                            code="DRU_RULE_DELETED",
                            severity=Severity.ERROR,
                            category="rule_relaxation",
                            message=f"Custom DRU rule '{rname}' was DELETED in candidate '{cand_dru.name}'.",
                            board=board_name,
                            file=str(cand_dru),
                        )
                    )
                    continue
                if SEVERITY_RANK.get(cr.severity.lower(), 3) < SEVERITY_RANK.get(br.severity.lower(), 3):
                    findings.append(
                        Finding(
                            code="DRU_RULE_SEVERITY_DOWNGRADED",
                            severity=Severity.ERROR,
                            category="rule_relaxation",
                            message=f"DRU rule '{rname}' severity downgraded '{br.severity}' -> '{cr.severity}'.",
                            board=board_name,
                            file=str(cand_dru),
                        )
                    )
                c_by_kind = {c.kind: c for c in cr.constraints}
                for bc in br.constraints:
                    cc = c_by_kind.get(bc.kind)
                    if cc is None:
                        findings.append(
                            Finding(
                                code="DRU_CONSTRAINT_DELETED",
                                severity=Severity.ERROR,
                                category="rule_relaxation",
                                message=f"Constraint '{bc.kind}' removed from DRU rule '{rname}'.",
                                board=board_name,
                                file=str(cand_dru),
                            )
                        )
                    elif bc.min_mm is not None and cc.min_mm is not None and cc.min_mm < bc.min_mm - 1e-6:
                        relaxations.append({"source": f"DRU:{rname}", "rule": bc.kind, "base": bc.min_mm, "cand": cc.min_mm})
                        findings.append(
                            Finding(
                                code="DRU_THRESHOLD_RELAXED",
                                severity=Severity.ERROR,
                                category="rule_relaxation",
                                message=(
                                    f"DRU rule '{rname}' constraint '{bc.kind}' min relaxed from "
                                    f"{bc.min_mm} mm to {cc.min_mm} mm."
                                ),
                                board=board_name,
                                file=str(cand_dru),
                                evidence={"rule": rname, "constraint": bc.kind, "base_mm": bc.min_mm, "cand_mm": cc.min_mm},
                            )
                        )

    if not inputs and not findings:
        return CheckResult(
            check_id=f"DIFF_RULES:{board_name}",
            name=f"Design Rule Threshold Diff ({board_name})",
            domain="diff_guard",
            status=Status.NOT_RUN,
            proven_by="diff_engine",
            summary="No .kicad_dru or .kicad_pro files provided for rule comparison.",
        )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id=f"DIFF_RULES:{board_name}",
        name=f"Design Rule Threshold Diff ({board_name})",
        domain="diff_guard",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="diff_engine",
        summary=f"{board_name} rule diff: {err_count} rule relaxations/deletions detected.",
        metrics={"relaxations": relaxations, "error_count": err_count},
        findings=findings,
        inputs=inputs,
    )


def diff_spice_stimulus(
    base_cir_or_path: ParsedSpiceNetlist | Path,
    cand_cir_or_path: ParsedSpiceNetlist | Path,
    testbench_name: Optional[str] = None,
    waived_elements: Optional[Set[str]] = None,
) -> CheckResult:
    """Detect altered testbench stimuli (V/I/PWL/loads/.tran/.temp/.meas) causing false SPICE improvement."""
    base = parse_spice_netlist(base_cir_or_path) if isinstance(base_cir_or_path, Path) else base_cir_or_path
    cand = parse_spice_netlist(cand_cir_or_path) if isinstance(cand_cir_or_path, Path) else cand_cir_or_path
    tb = testbench_name or cand.path.stem
    waived = {w.lower() for w in (waived_elements or set())}
    findings: List[Finding] = []
    changes: List[Dict[str, Any]] = []

    bs = base.stimulus
    cs = cand.stimulus

    # 1. Transient analysis window / timestep changes
    if bs.tran_lines != cs.tran_lines:
        changes.append({"kind": "tran", "base": bs.tran_lines, "cand": cs.tran_lines})
        findings.append(
            Finding(
                code="SPICE_TRAN_WINDOW_CHANGED",
                severity=Severity.ERROR,
                category="test_condition_change",
                message=f"Testbench '{tb}' changed .tran settings: {bs.tran_lines} -> {cs.tran_lines}.",
                file=str(cand.path),
                evidence={"base": bs.tran_lines, "cand": cs.tran_lines},
            )
        )

    # 2. Stimulus sources (V*/I* including PWL, PULSE, DC rails, fault switches)
    for src_name, bline in sorted(bs.sources.items()):
        if src_name in waived:
            continue
        cline = cs.sources.get(src_name)
        if cline is None:
            changes.append({"kind": "source_removed", "element": src_name, "base": bline, "cand": None})
            findings.append(
                Finding(
                    code="SPICE_STIMULUS_SOURCE_REMOVED",
                    severity=Severity.ERROR,
                    category="test_condition_change",
                    message=f"Stimulus source '{src_name}' removed in '{tb}': was '{bline}'.",
                    file=str(cand.path),
                )
            )
        elif cline != bline:
            changes.append({"kind": "source_changed", "element": src_name, "base": bline, "cand": cline})
            findings.append(
                Finding(
                    code="SPICE_STIMULUS_SOURCE_CHANGED",
                    severity=Severity.ERROR,
                    category="test_condition_change",
                    message=f"Stimulus source '{src_name}' modified in '{tb}': '{bline}' -> '{cline}'.",
                    file=str(cand.path),
                    evidence={"element": src_name, "base": bline, "cand": cline},
                )
            )

    # 3. Load resistors / fault switches
    for el_name, bline in sorted(bs.load_elements.items()):
        if el_name in waived:
            continue
        cline = cs.load_elements.get(el_name)
        if cline is None:
            changes.append({"kind": "load_removed", "element": el_name, "base": bline, "cand": None})
            findings.append(
                Finding(
                    code="SPICE_LOAD_ELEMENT_REMOVED",
                    severity=Severity.ERROR,
                    category="test_condition_change",
                    message=f"Load/fault element '{el_name}' removed in '{tb}': was '{bline}'.",
                    file=str(cand.path),
                )
            )
        elif cline != bline:
            changes.append({"kind": "load_changed", "element": el_name, "base": bline, "cand": cline})
            findings.append(
                Finding(
                    code="SPICE_LOAD_ELEMENT_CHANGED",
                    severity=Severity.ERROR,
                    category="test_condition_change",
                    message=f"Load/fault element '{el_name}' modified in '{tb}': '{bline}' -> '{cline}'.",
                    file=str(cand.path),
                    evidence={"element": el_name, "base": bline, "cand": cline},
                )
            )

    # 4. Removed .meas assertions
    for mname, mline in sorted(bs.meas_targets.items()):
        if mname not in cs.meas_targets:
            changes.append({"kind": "meas_removed", "element": mname, "base": mline, "cand": None})
            findings.append(
                Finding(
                    code="SPICE_MEASUREMENT_OMITTED",
                    severity=Severity.ERROR,
                    category="test_omitted",
                    message=f"Measurement '{mname}' present in baseline '{base.path.name}' was OMITTED in '{tb}'.",
                    file=str(cand.path),
                )
            )

    # 5. Temperature / initial condition changes
    if bs.temp_lines != cs.temp_lines:
        findings.append(
            Finding(
                code="SPICE_TEMP_CHANGED",
                severity=Severity.ERROR,
                category="test_condition_change",
                message=f"Simulation temperature changed in '{tb}': {bs.temp_lines} -> {cs.temp_lines}.",
                file=str(cand.path),
            )
        )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id=f"DIFF_SPICE_STIMULUS:{tb}",
        name=f"SPICE Test Condition Diff ({tb})",
        domain="diff_guard",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="diff_engine",
        summary=f"{tb} stimulus diff vs {base.path.name}: {len(changes)} stimulus/measurement changes ({err_count} errors).",
        metrics={"baseline_file": base.path.name, "candidate_file": cand.path.name, "changes": changes},
        findings=findings,
        inputs=[file_record(base.path), file_record(cand.path)],
    )


def diff_package_suite(
    base_boards: Dict[str, Dict[str, Optional[Path]]],
    cand_boards: Dict[str, Dict[str, Optional[Path]]],
    base_spice_tbs: Optional[Dict[str, Path]] = None,
    cand_spice_tbs: Optional[Dict[str, Path]] = None,
    base_cad_report: Optional[Path] = None,
    cand_cad_report: Optional[Path] = None,
) -> List[CheckResult]:
    """Full engineering diff across boards (PCB + DRU/PRO), SPICE testbenches, CAD exclusions, and test omissions."""
    results: List[CheckResult] = []
    omission_findings: List[Finding] = []

    # 1. Board omission & per-board PCB + Rule diffs
    for bkey, bpaths in sorted(base_boards.items()):
        cpaths = cand_boards.get(bkey)
        if not cpaths:
            omission_findings.append(
                Finding(
                    code="DIFF_BOARD_OMITTED",
                    severity=Severity.ERROR,
                    category="test_omitted",
                    message=f"Baseline board '{bkey}' is missing from candidate package.",
                    board=bkey,
                )
            )
            continue
        if bpaths.get("pcb") and cpaths.get("pcb"):
            results.append(
                diff_pcb_pair(
                    bpaths["pcb"],  # type: ignore[arg-type]
                    cpaths["pcb"],  # type: ignore[arg-type]
                    board_name=bkey,
                    base_drc_json=bpaths.get("drc"),
                    cand_drc_json=cpaths.get("drc"),
                )
            )
        if any(bpaths.get(k) and cpaths.get(k) for k in ("dru", "pro")):
            results.append(
                diff_rules(
                    base_dru=bpaths.get("dru"),
                    cand_dru=cpaths.get("dru"),
                    base_pro=bpaths.get("pro"),
                    cand_pro=cpaths.get("pro"),
                    board_name=bkey,
                )
            )

    # 2. SPICE testbench omission & stimulus diffs
    if base_spice_tbs:
        ctbs = cand_spice_tbs or {}
        for tb_key, bpath in sorted(base_spice_tbs.items()):
            cpath = ctbs.get(tb_key)
            if not cpath or not cpath.exists():
                omission_findings.append(
                    Finding(
                        code="DIFF_SPICE_TESTBENCH_OMITTED",
                        severity=Severity.ERROR,
                        category="test_omitted",
                        message=f"Baseline SPICE testbench '{tb_key}' ({bpath.name}) is missing from candidate suite.",
                    )
                )
            else:
                results.append(diff_spice_stimulus(bpath, cpath, testbench_name=tb_key))

    # 3. FreeCAD CAD exclusion / pair reduction guard
    if base_cad_report and cand_cad_report and base_cad_report.exists() and cand_cad_report.exists():
        bd = json.loads(base_cad_report.read_text(encoding="utf-8"))
        cd = json.loads(cand_cad_report.read_text(encoding="utf-8"))
        cad_findings: List[Finding] = []
        if cd.get("excluded_pairs", 0) > bd.get("excluded_pairs", 0):
            cad_findings.append(
                Finding(
                    code="DIFF_CAD_EXCLUSIONS_INCREASED",
                    severity=Severity.ERROR,
                    category="test_condition_change",
                    message=(
                        f"FreeCAD excluded_pairs increased from {bd.get('excluded_pairs')} "
                        f"to {cd.get('excluded_pairs')} (potential hidden collision)."
                    ),
                    file=str(cand_cad_report),
                )
            )
        for pair_key in ("total_internal_vs_shell_pairs_checked", "total_internal_vs_internal_pairs_checked"):
            if cd.get(pair_key, 0) < bd.get(pair_key, 0):
                cad_findings.append(
                    Finding(
                        code="DIFF_CAD_PAIRS_REDUCED",
                        severity=Severity.ERROR,
                        category="test_omitted",
                        message=f"FreeCAD {pair_key} decreased from {bd.get(pair_key)} to {cd.get(pair_key)}.",
                        file=str(cand_cad_report),
                    )
                )
        results.append(
            CheckResult(
                check_id="DIFF_CAD_GUARD",
                name="FreeCAD Coverage & Exclusion Guard",
                domain="diff_guard",
                status=Status.PASS if not cad_findings else Status.FAIL,
                proven_by="diff_engine",
                summary=f"CAD diff: {len(cad_findings)} coverage/exclusion regressions.",
                findings=cad_findings,
                inputs=[file_record(base_cad_report), file_record(cand_cad_report)],
            )
        )

    # 4. Omission summary check
    results.append(
        CheckResult(
            check_id="DIFF_TEST_OMISSION_GUARD",
            name="Test & Artifact Omission Guard",
            domain="diff_guard",
            status=Status.PASS if not omission_findings else Status.FAIL,
            proven_by="diff_engine",
            summary=f"Checked suite completeness: {len(omission_findings)} omitted baseline tests/boards.",
            findings=omission_findings,
        )
    )
    return results
