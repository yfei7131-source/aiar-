"""Real KiCad DRC and ERC JSON analyzer with coordinate, component, net, and category indexing."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..models import CheckResult, Finding, Severity, Status
from ..provenance import file_record

# Extract net names like "[VBUS_5V]" or "Label 'BAT_RR_N'" and RefDes like "of U15", "Footprint R1", "Symbol U13"
_NET_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_LABEL_QUOTE_RE = re.compile(r"Label\s+'([^']+)'")
_COMP_OF_RE = re.compile(r"\bof\s+([A-Za-z][A-Za-z0-9_]*)\b")
_COMP_KIND_RE = re.compile(r"\b(?:Footprint|Symbol|Component)\s+([A-Za-z][A-Za-z0-9_]*)\b")


def _extract_item_meta(items: List[Dict[str, Any]]) -> Tuple[List[str], List[str], Optional[Dict[str, float]]]:
    nets: List[str] = []
    comps: List[str] = []
    coord: Optional[Dict[str, float]] = None

    for it in items:
        desc = str(it.get("description") or "")
        pos = it.get("pos")
        if coord is None and isinstance(pos, dict) and "x" in pos and "y" in pos:
            try:
                coord = {"x": round(float(pos["x"]), 4), "y": round(float(pos["y"]), 4)}
            except (TypeError, ValueError):
                pass
        for m in _NET_BRACKET_RE.finditer(desc):
            n = m.group(1).strip()
            if n and n != "<no net>" and n not in nets:
                nets.append(n)
        for m in _LABEL_QUOTE_RE.finditer(desc):
            n = m.group(1).strip()
            if n and n not in nets:
                nets.append(n)
        for m in _COMP_OF_RE.finditer(desc):
            c = m.group(1).strip()
            if c and c not in comps:
                comps.append(c)
        for m in _COMP_KIND_RE.finditer(desc):
            c = m.group(1).strip()
            if c and c not in comps:
                comps.append(c)
    return comps, nets, coord


def _classify_drc_bucket(vtype: str, sev: str) -> str:
    vt = vtype.lower()
    sv = sev.lower()
    if sv == "exclusion":
        return "exclusion"
    if sv == "warning":
        return "warning"
    if "short" in vt:
        return "short"
    if "unconnected" in vt:
        return "unconnected"
    return "rule_error"


def analyze_drc_json(
    path: Path,
    board_name: Optional[str] = None,
    fail_on_unconnected: bool = False,
    unconnected_baseline: Optional[int] = None,
) -> CheckResult:
    """Analyze a real KiCad pcb drc --format json report and classify every item."""
    bname = board_name or path.stem.replace("_drc", "")
    if not path.exists():
        return CheckResult(
            check_id=f"KICAD_DRC:{bname}",
            name=f"KiCad Native DRC ({bname})",
            domain="drc",
            status=Status.NOT_RUN,
            proven_by="native_tool",
            summary=f"DRC JSON not found for '{bname}': {path}",
            inputs=[file_record(path)],
        )

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return CheckResult(
            check_id=f"KICAD_DRC:{bname}",
            name=f"KiCad Native DRC ({bname})",
            domain="drc",
            status=Status.FAIL,
            proven_by="native_tool",
            summary=f"Failed to parse DRC JSON '{path}': {exc}",
            findings=[
                Finding(
                    code="DRC_JSON_PARSE_ERROR",
                    severity=Severity.ERROR,
                    category="parse_error",
                    message=str(exc),
                    board=bname,
                    file=str(path),
                )
            ],
            inputs=[file_record(path)],
        )

    violations = data.get("violations", [])
    unconnected_items = data.get("unconnected_items", [])
    parity_items = data.get("schematic_parity", [])

    counts_by_bucket: Dict[str, int] = {
        "short": 0,
        "rule_error": 0,
        "warning": 0,
        "exclusion": 0,
        "unconnected": len(unconnected_items),
        "schematic_parity": len(parity_items),
    }
    by_type: Dict[str, int] = {}
    error_by_type: Dict[str, int] = {}
    warning_by_type: Dict[str, int] = {}
    by_component: Dict[str, int] = {}
    by_net: Dict[str, int] = {}
    unconnected_by_net: Dict[str, int] = {}
    findings: List[Finding] = []

    for v in violations:
        vtype = str(v.get("type") or "unknown")
        vsev = str(v.get("severity") or "error").lower()
        vdesc = str(v.get("description") or "")
        items = v.get("items", []) if isinstance(v.get("items"), list) else []
        comps, nets, coord = _extract_item_meta(items)
        bucket = _classify_drc_bucket(vtype, vsev)

        counts_by_bucket[bucket] = counts_by_bucket.get(bucket, 0) + 1
        by_type[vtype] = by_type.get(vtype, 0) + 1
        if vsev == "error":
            error_by_type[vtype] = error_by_type.get(vtype, 0) + 1
        elif vsev == "warning":
            warning_by_type[vtype] = warning_by_type.get(vtype, 0) + 1

        for c in comps:
            by_component[c] = by_component.get(c, 0) + 1
        for n in nets:
            by_net[n] = by_net.get(n, 0) + 1

        sev_enum = Severity.ERROR if bucket in ("short", "rule_error") else (Severity.WARNING if bucket == "warning" else Severity.INFO)
        findings.append(
            Finding(
                code=f"DRC_{vtype.upper()}",
                severity=sev_enum,
                category=bucket,
                message=f"[{vtype}] {vdesc}",
                board=bname,
                component=comps[0] if comps else None,
                net=nets[0] if nets else None,
                coord=coord,
                file=str(path),
                evidence={"type": vtype, "severity": vsev, "components": comps, "nets": nets},
            )
        )

    for u in unconnected_items:
        items = u.get("items", []) if isinstance(u.get("items"), list) else []
        comps, nets, coord = _extract_item_meta(items)
        for n in nets:
            unconnected_by_net[n] = unconnected_by_net.get(n, 0) + 1
            by_net[n] = by_net.get(n, 0) + 1
        for c in comps:
            by_component[c] = by_component.get(c, 0) + 1
        if fail_on_unconnected:
            findings.append(
                Finding(
                    code="DRC_UNCONNECTED_ITEMS",
                    severity=Severity.ERROR,
                    category="unconnected",
                    message=f"Unconnected item on net {nets}: {u.get('description', '')}",
                    board=bname,
                    component=comps[0] if comps else None,
                    net=nets[0] if nets else None,
                    coord=coord,
                    file=str(path),
                    evidence={"components": comps, "nets": nets},
                )
            )

    for sp in parity_items:
        items = sp.get("items", []) if isinstance(sp.get("items"), list) else []
        comps, nets, coord = _extract_item_meta(items)
        findings.append(
            Finding(
                code="DRC_SCHEMATIC_PARITY",
                severity=Severity.ERROR,
                category="schematic_parity",
                message=f"[schematic_parity] {sp.get('description', '')}",
                board=bname,
                component=comps[0] if comps else None,
                net=nets[0] if nets else None,
                coord=coord,
                file=str(path),
            )
        )

    total_errors = counts_by_bucket["short"] + counts_by_bucket["rule_error"]
    ok = (
        total_errors == 0
        and counts_by_bucket["schematic_parity"] == 0
        and (not fail_on_unconnected or counts_by_bucket["unconnected"] == 0)
    )

    metrics: Dict[str, Any] = {
        "kicad_version": data.get("kicad_version", "unknown"),
        "source": data.get("source"),
        "date": data.get("date"),
        "shorts": counts_by_bucket["short"],
        "rule_errors": counts_by_bucket["rule_error"],
        "errors": total_errors,
        "warnings": counts_by_bucket["warning"],
        "exclusions": counts_by_bucket["exclusion"],
        "unconnected": counts_by_bucket["unconnected"],
        "schematic_parity": counts_by_bucket["schematic_parity"],
        "error_types": sorted(error_by_type.keys()),
        "error_counts_by_type": error_by_type,
        "warning_counts_by_type": warning_by_type,
        "unconnected_by_net": dict(sorted(unconnected_by_net.items(), key=lambda kv: (-kv[1], kv[0]))),
        "top_components": dict(sorted(by_component.items(), key=lambda kv: (-kv[1], kv[0]))[:25]),
        "top_nets": dict(sorted(by_net.items(), key=lambda kv: (-kv[1], kv[0]))[:25]),
    }
    if unconnected_baseline is not None:
        metrics["unconnected_baseline"] = unconnected_baseline
        metrics["unconnected_delta"] = counts_by_bucket["unconnected"] - unconnected_baseline

    return CheckResult(
        check_id=f"KICAD_DRC:{bname}",
        name=f"KiCad Native DRC ({bname})",
        domain="drc",
        status=Status.PASS if ok else Status.FAIL,
        proven_by="native_tool",
        summary=(
            f"{bname} DRC (KiCad {metrics['kicad_version']}): shorts={metrics['shorts']}, "
            f"rule_errors={metrics['rule_errors']}, warnings={metrics['warnings']}, "
            f"unconnected={metrics['unconnected']}, parity={metrics['schematic_parity']}."
        ),
        metrics=metrics,
        findings=findings,
        inputs=[file_record(path)],
    )


def analyze_erc_json(path: Path, board_name: Optional[str] = None) -> CheckResult:
    """Analyze a real KiCad sch erc --format json report and categorize by type, coord, component, and net."""
    bname = board_name or path.stem.replace("_erc", "")
    if not path.exists():
        return CheckResult(
            check_id=f"KICAD_ERC:{bname}",
            name=f"KiCad Native ERC ({bname})",
            domain="erc",
            status=Status.NOT_RUN,
            proven_by="native_tool",
            summary=f"ERC JSON not found for '{bname}': {path}",
            inputs=[file_record(path)],
        )

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return CheckResult(
            check_id=f"KICAD_ERC:{bname}",
            name=f"KiCad Native ERC ({bname})",
            domain="erc",
            status=Status.FAIL,
            proven_by="native_tool",
            summary=f"Failed to parse ERC JSON '{path}': {exc}",
            findings=[
                Finding(
                    code="ERC_JSON_PARSE_ERROR",
                    severity=Severity.ERROR,
                    category="parse_error",
                    message=str(exc),
                    board=bname,
                    file=str(path),
                )
            ],
            inputs=[file_record(path)],
        )

    sheets = data.get("sheets", [])
    error_by_type: Dict[str, int] = {}
    warning_by_type: Dict[str, int] = {}
    exclusion_count = 0
    by_net: Dict[str, int] = {}
    by_component: Dict[str, int] = {}
    findings: List[Finding] = []

    for sheet in sheets:
        spath = str(sheet.get("path") or "/")
        for v in sheet.get("violations", []):
            vtype = str(v.get("type") or "unknown")
            vsev = str(v.get("severity") or "error").lower()
            vdesc = str(v.get("description") or "")
            items = v.get("items", []) if isinstance(v.get("items"), list) else []
            comps, nets, coord = _extract_item_meta(items)

            if vsev == "error":
                error_by_type[vtype] = error_by_type.get(vtype, 0) + 1
                sev_enum = Severity.ERROR
                cat = "erc_error"
            elif vsev == "warning":
                warning_by_type[vtype] = warning_by_type.get(vtype, 0) + 1
                sev_enum = Severity.WARNING
                cat = "erc_warning"
            else:
                exclusion_count += 1
                sev_enum = Severity.INFO
                cat = "erc_exclusion"

            for c in comps:
                by_component[c] = by_component.get(c, 0) + 1
            for n in nets:
                by_net[n] = by_net.get(n, 0) + 1

            findings.append(
                Finding(
                    code=f"ERC_{vtype.upper()}",
                    severity=sev_enum,
                    category=cat,
                    message=f"[{vtype}] {vdesc}",
                    board=bname,
                    component=comps[0] if comps else None,
                    net=nets[0] if nets else None,
                    coord=coord,
                    file=str(path),
                    evidence={"sheet": spath, "type": vtype, "severity": vsev, "components": comps, "nets": nets},
                )
            )

    err_total = sum(error_by_type.values())
    warn_total = sum(warning_by_type.values())
    return CheckResult(
        check_id=f"KICAD_ERC:{bname}",
        name=f"KiCad Native ERC ({bname})",
        domain="erc",
        status=Status.PASS if err_total == 0 else Status.FAIL,
        proven_by="native_tool",
        summary=(
            f"{bname} ERC (KiCad {data.get('kicad_version', 'unknown')}): "
            f"errors={err_total} ({sorted(error_by_type.keys())}), warnings={warn_total}."
        ),
        metrics={
            "kicad_version": data.get("kicad_version", "unknown"),
            "date": data.get("date"),
            "sheet_count": len(sheets),
            "errors": err_total,
            "warnings": warn_total,
            "exclusions": exclusion_count,
            "error_types": sorted(error_by_type.keys()),
            "error_counts_by_type": error_by_type,
            "warning_counts_by_type": warning_by_type,
            "top_nets": dict(sorted(by_net.items(), key=lambda kv: (-kv[1], kv[0]))[:25]),
            "top_components": dict(sorted(by_component.items(), key=lambda kv: (-kv[1], kv[0]))[:25]),
        },
        findings=findings,
        inputs=[file_record(path)],
    )


def check_kicad_drc_erc_suite(
    kicad_dir: Path,
    board_baselines: Optional[Dict[str, Optional[int]]] = None,
    include_probes: bool = True,
    fail_on_unconnected: bool = False,
) -> List[CheckResult]:
    """Run full DRC/ERC/probe analysis across a KiCad raw output directory."""
    results: List[CheckResult] = []
    if board_baselines is None:
        # Auto-discover boards from *_drc.json / *_erc.json excluding probe files
        discovered = set()
        if kicad_dir.exists():
            for p in sorted(kicad_dir.glob("*_drc.json")):
                stem = p.stem[:-4]
                if not stem.startswith(("hdi_probe_", "iso_pwr_probe_")):
                    discovered.add(stem)
            for p in sorted(kicad_dir.glob("*_erc.json")):
                stem = p.stem[:-4]
                discovered.add(stem)
        board_baselines = {b: None for b in sorted(discovered)}

    for bname, base_u in board_baselines.items():
        results.append(
            analyze_drc_json(
                kicad_dir / f"{bname}_drc.json",
                board_name=bname,
                fail_on_unconnected=fail_on_unconnected,
                unconnected_baseline=base_u,
            )
        )
        results.append(analyze_erc_json(kicad_dir / f"{bname}_erc.json", board_name=bname))

    if include_probes:
        # Positive probe (0 errors)
        pos_p = kicad_dir / "hdi_probe_positive_drc.json"
        if not pos_p.exists():
            results.append(
                CheckResult(
                    check_id="KICAD_PROBE:positive",
                    name="KiCad HDI Positive Probe",
                    domain="drc_probe",
                    status=Status.NOT_RUN,
                    proven_by="native_tool",
                    summary=f"Missing {pos_p}",
                    inputs=[file_record(pos_p)],
                )
            )
        else:
            pos_res = analyze_drc_json(pos_p, board_name="hdi_probe_positive")
            pos_res.check_id = "KICAD_PROBE:positive"
            pos_res.name = "KiCad HDI Positive Probe"
            pos_res.domain = "drc_probe"
            results.append(pos_res)

        # Negative probe (must fire custom HDI + RF + PWR + via rules)
        neg_p = kicad_dir / "hdi_probe_negative_drc.json"
        if not neg_p.exists():
            results.append(
                CheckResult(
                    check_id="KICAD_PROBE:negative",
                    name="KiCad HDI Negative Rule-Fire Probe",
                    domain="drc_probe",
                    status=Status.NOT_RUN,
                    proven_by="native_tool",
                    summary=f"Missing {neg_p}",
                    inputs=[file_record(neg_p)],
                )
            )
        else:
            d = json.loads(neg_p.read_text(encoding="utf-8"))
            viols = d.get("violations", [])
            descs = " | ".join(str(v.get("description", "")) for v in viols)
            err_types = sorted(set(str(v.get("type", "")) for v in viols if v.get("severity") == "error"))
            has_pwr_w = ("HALO_HDI_PWR_BUS_WIDTH" in descs) or ("0.1800 mm" in descs)
            has_pwr_c = ("HALO_HDI_PWR_BUS_CLEARANCE" in descs) or ("0.1500 mm" in descs)
            has_rf = ("HALO_HDI_RF_CLEARANCE" in descs) or ("0.1200 mm" in descs)
            has_via = any(
                t in err_types
                for t in ("via_hole_smaller_than_min", "hole_size", "drill_out_of_range", "via_diameter", "annular_width")
            )
            ok = (len(err_types) >= 4) and has_pwr_w and has_pwr_c and has_rf and has_via
            findings = []
            if not ok:
                findings.append(
                    Finding(
                        code="HDI_NEGATIVE_PROBE_DID_NOT_FIRE",
                        severity=Severity.ERROR,
                        category="drc_probe",
                        message="Negative HDI probe failed to trigger all required custom DRU rules.",
                        file=str(neg_p),
                    )
                )
            results.append(
                CheckResult(
                    check_id="KICAD_PROBE:negative",
                    name="KiCad HDI Negative Rule-Fire Probe",
                    domain="drc_probe",
                    status=Status.PASS if ok else Status.FAIL,
                    proven_by="native_tool",
                    summary=f"Negative probe error_types={err_types}, all_custom_rules_fired={ok}.",
                    metrics={
                        "error_types": err_types,
                        "pwr_width_fired": has_pwr_w,
                        "pwr_clearance_named_fired": has_pwr_c,
                        "rf_clearance_named_fired": has_rf,
                        "via_geometry_fired": has_via,
                    },
                    findings=findings,
                    inputs=[file_record(neg_p)],
                )
            )

        # Isolated A/B Power Rule Probe Pair
        iso_w = kicad_dir / "iso_pwr_probe_with_dru_drc.json"
        iso_n = kicad_dir / "iso_pwr_probe_no_dru_drc.json"
        if not iso_w.exists() or not iso_n.exists():
            results.append(
                CheckResult(
                    check_id="KICAD_PROBE:isolated_power_ab",
                    name="KiCad Isolated A/B Power Rule Probe",
                    domain="drc_probe",
                    status=Status.NOT_RUN,
                    proven_by="native_tool",
                    summary="Missing A/B isolated power probe DRC JSON files.",
                    inputs=[file_record(iso_w), file_record(iso_n)],
                )
            )
        else:
            dw = json.loads(iso_w.read_text(encoding="utf-8"))
            dn = json.loads(iso_n.read_text(encoding="utf-8"))
            ew = [v for v in dw.get("violations", []) if v.get("severity") == "error"]
            en = [v for v in dn.get("violations", []) if v.get("severity") == "error"]
            dw_descs = " | ".join(str(v.get("description", "")) for v in ew)
            fired_w = ("0.1800 mm" in dw_descs) or ("HALO_HDI_PWR_BUS_WIDTH" in dw_descs)
            fired_c = ("0.1500 mm" in dw_descs) or ("HALO_HDI_PWR_BUS_CLEARANCE" in dw_descs)
            ok = (len(en) == 0) and (len(ew) >= 2) and fired_w and fired_c
            findings = []
            if not ok:
                findings.append(
                    Finding(
                        code="ISO_PWR_AB_PROBE_FAIL",
                        severity=Severity.ERROR,
                        category="drc_probe",
                        message=f"A/B power probe failed: with_dru={len(ew)} errors, no_dru={len(en)} errors.",
                    )
                )
            results.append(
                CheckResult(
                    check_id="KICAD_PROBE:isolated_power_ab",
                    name="KiCad Isolated A/B Power Rule Probe",
                    domain="drc_probe",
                    status=Status.PASS if ok else Status.FAIL,
                    proven_by="native_tool",
                    summary=f"Isolated A/B probe: with_dru={len(ew)} errors (width={fired_w}, clr={fired_c}), no_dru={len(en)} errors.",
                    metrics={
                        "with_dru_errors": len(ew),
                        "no_dru_errors": len(en),
                        "with_dru_fired_width_0p18mm": fired_w,
                        "with_dru_fired_named_clearance_0p15mm": fired_c,
                    },
                    findings=findings,
                    inputs=[file_record(iso_w), file_record(iso_n)],
                )
            )

    return results
