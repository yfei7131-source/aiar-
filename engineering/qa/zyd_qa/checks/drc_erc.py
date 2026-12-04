"""Real KiCad DRC and ERC JSON analyzer with coordinate, component, net, and category indexing."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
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


def classify_schematic_parity(parity_items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Classify KiCad --schematic-parity items into leading-slash, unconnected-pad, and true net mismatches."""
    leading_slash = 0
    unconnected_pad = 0
    field_mismatch = 0
    true_mismatch = 0
    by_type: Dict[str, int] = {}

    for sp in parity_items:
        ptype = str(sp.get("type") or "unknown")
        desc = str(sp.get("description") or "")
        by_type[ptype] = by_type.get(ptype, 0) + 1
        if ptype == "footprint_symbol_field_mismatch":
            field_mismatch += 1
            continue
        m_slash = re.search(r"Pad net \(([^)]+)\) doesn't match net given by schematic \((/[^)]+)\)", desc)
        if m_slash and ("/" + m_slash.group(1) == m_slash.group(2)):
            leading_slash += 1
        elif "unconnected-(" in desc and "Pad missing net" in desc:
            unconnected_pad += 1
        else:
            true_mismatch += 1

    return {
        "total": len(parity_items),
        "by_type": by_type,
        "leading_slash_prefix_mismatch": leading_slash,
        "unconnected_pad_label_mismatch": unconnected_pad,
        "footprint_symbol_field_mismatch": field_mismatch,
        "true_net_or_part_mismatch": true_mismatch,
    }


def _norm_violation_id(bucket: str, item_dict: Dict[str, Any]) -> str:
    """Compute a stable canonical violation ID independent of transient UUIDs or report ordering."""
    vtype = str(item_dict.get("type") or "unknown").lower()
    items = item_dict.get("items", []) if isinstance(item_dict.get("items"), list) else []
    comps, nets, coord = _extract_item_meta(items)
    # Quantize coordinate to 0.05 mm grid so minor floating-point round-trip noise matches same physical defect
    if coord is not None:
        qx = round(round(coord["x"] * 20.0) / 20.0, 2)
        qy = round(round(coord["y"] * 20.0) / 20.0, 2)
        cstr = f"{qx:.2f},{qy:.2f}"
    else:
        cstr = "na"
    # Extract custom rule name if present in description (e.g. 'Rule HALO_HDI_...')
    desc = str(item_dict.get("description") or "")
    m_rule = re.search(r"(HALO_[A-Z0-9_]+|JLCPCB_[A-Z0-9_]+)", desc)
    rtag = m_rule.group(1) if m_rule else ""
    key_raw = f"{bucket}|{vtype}|{','.join(sorted(set(nets)))}|{','.join(sorted(set(comps)))}|{cstr}|{rtag}"
    digest = hashlib.sha256(key_raw.encode("utf-8")).hexdigest()[:12]
    return f"{bucket}:{vtype}:{digest}|{key_raw}"


def normalize_drc_violations(data: Dict[str, Any]) -> Dict[str, Counter]:
    """Return multiset Counters of canonical normalized violation IDs grouped by bucket."""
    buckets: Dict[str, Counter] = {
        "short": Counter(),
        "rule_error": Counter(),
        "warning": Counter(),
        "exclusion": Counter(),
        "unconnected": Counter(),
        "schematic_parity": Counter(),
    }
    for v in data.get("violations", []):
        vtype = str(v.get("type") or "unknown")
        vsev = str(v.get("severity") or "error").lower()
        bkt = _classify_drc_bucket(vtype, vsev)
        vid = _norm_violation_id(bkt, v)
        buckets.setdefault(bkt, Counter())[vid] += 1
    for u in data.get("unconnected_items", []):
        vid = _norm_violation_id("unconnected", u)
        buckets["unconnected"][vid] += 1
    for sp in data.get("schematic_parity", []):
        vid = _norm_violation_id("schematic_parity", sp)
        buckets["schematic_parity"][vid] += 1
    return buckets


def compare_drc_normalized(
    base_drc_path: Path,
    cand_drc_path: Path,
    board_name: Optional[str] = None,
    allow_warning_increase: bool = False,
    allow_unconnected_increase: bool = False,
    allow_parity_increase: bool = False,
) -> CheckResult:
    """Compare two KiCad DRC JSON files by normalized violation IDs (not totals alone).

    Explicitly detects:
      - Any newly introduced short (`NEW_SHORT_INTRODUCED`)
      - Any newly introduced rule error ID even if totals stayed flat (`NEW_DRC_ERROR_INTRODUCED`)
      - Any hidden/added exclusion (`DRC_EXCLUSION_INCREASED`)
      - Any warning increase or newly introduced warning ID (`DRC_WARNING_INCREASED` / `NEW_DRC_WARNING_INTRODUCED`)
      - Any unconnected count degradation (`DRC_UNCONNECTED_DEGRADED`)
      - Any schematic parity degradation (`DRC_PARITY_DEGRADED`)
    """
    bname = board_name or cand_drc_path.stem.replace("_drc", "")
    if not base_drc_path.exists() or not cand_drc_path.exists():
        return CheckResult(
            check_id=f"DRC_NORM_DIFF:{bname}",
            name=f"Normalized DRC Violation ID Diff ({bname})",
            domain="drc_diff",
            status=Status.NOT_RUN,
            proven_by="diff_engine",
            summary=f"Missing DRC JSON for normalized diff: base={base_drc_path.exists()}, cand={cand_drc_path.exists()}.",
            inputs=[file_record(base_drc_path), file_record(cand_drc_path)],
        )

    bd = json.loads(base_drc_path.read_text(encoding="utf-8"))
    cd = json.loads(cand_drc_path.read_text(encoding="utf-8"))
    bn = normalize_drc_violations(bd)
    cn = normalize_drc_violations(cd)

    findings: List[Finding] = []
    delta_summary: Dict[str, Dict[str, int]] = {}
    new_ids_by_bucket: Dict[str, List[str]] = {}
    resolved_ids_by_bucket: Dict[str, List[str]] = {}

    for bkt in ("short", "rule_error", "warning", "exclusion", "unconnected", "schematic_parity"):
        added = cn[bkt] - bn[bkt]
        removed = bn[bkt] - cn[bkt]
        base_cnt = sum(bn[bkt].values())
        cand_cnt = sum(cn[bkt].values())
        delta_summary[bkt] = {
            "base": base_cnt,
            "cand": cand_cnt,
            "delta": cand_cnt - base_cnt,
            "new_unique_ids": len(added),
            "new_instances": sum(added.values()),
            "resolved_instances": sum(removed.values()),
        }
        new_ids_by_bucket[bkt] = sorted(added.keys())[:50]
        resolved_ids_by_bucket[bkt] = sorted(removed.keys())[:50]

    # 1. Any new short -> FAIL
    if delta_summary["short"]["new_instances"] > 0 or delta_summary["short"]["cand"] > 0:
        findings.append(
            Finding(
                code="NEW_SHORT_INTRODUCED",
                severity=Severity.ERROR,
                category="drc_regression",
                message=(
                    f"Board '{bname}' has {delta_summary['short']['cand']} shorts "
                    f"({delta_summary['short']['new_instances']} newly introduced)."
                ),
                board=bname,
                evidence={"new_short_ids": new_ids_by_bucket["short"]},
            )
        )

    # 2. Any new rule_error ID (even if total errors stayed equal!) -> FAIL
    if delta_summary["rule_error"]["new_instances"] > 0:
        findings.append(
            Finding(
                code="NEW_DRC_ERROR_INTRODUCED",
                severity=Severity.ERROR,
                category="drc_regression",
                message=(
                    f"Board '{bname}' introduced {delta_summary['rule_error']['new_instances']} new DRC rule error(s) "
                    f"(total {delta_summary['rule_error']['base']}->{delta_summary['rule_error']['cand']})."
                ),
                board=bname,
                evidence={"new_error_ids": new_ids_by_bucket["rule_error"]},
            )
        )

    # 3. Any added/hidden exclusion -> FAIL
    if delta_summary["exclusion"]["delta"] > 0 or delta_summary["exclusion"]["new_instances"] > 0:
        findings.append(
            Finding(
                code="DRC_EXCLUSION_INCREASED",
                severity=Severity.ERROR,
                category="hidden_exclusion",
                message=(
                    f"Board '{bname}' added {delta_summary['exclusion']['new_instances']} DRC exclusion(s) "
                    f"({delta_summary['exclusion']['base']}->{delta_summary['exclusion']['cand']}); hiding violations is prohibited."
                ),
                board=bname,
                evidence={"new_exclusion_ids": new_ids_by_bucket["exclusion"]},
            )
        )

    # 4. Warning increase or brand-new warning IDs -> FAIL unless explicitly waived
    if not allow_warning_increase and (
        delta_summary["warning"]["delta"] > 0 or delta_summary["warning"]["new_instances"] > 0
    ):
        findings.append(
            Finding(
                code="DRC_WARNING_INCREASED" if delta_summary["warning"]["delta"] > 0 else "NEW_DRC_WARNING_INTRODUCED",
                severity=Severity.ERROR,
                category="warning_regression",
                message=(
                    f"Board '{bname}' warnings regressed: total {delta_summary['warning']['base']}->{delta_summary['warning']['cand']} "
                    f"(+{delta_summary['warning']['new_instances']} new normalized warning IDs)."
                ),
                board=bname,
                evidence={"new_warning_ids": new_ids_by_bucket["warning"]},
            )
        )

    # 5. Unconnected degradation -> FAIL
    if not allow_unconnected_increase and delta_summary["unconnected"]["delta"] > 0:
        findings.append(
            Finding(
                code="DRC_UNCONNECTED_DEGRADED",
                severity=Severity.ERROR,
                category="unconnected_regression",
                message=(
                    f"Board '{bname}' unconnected items degraded from {delta_summary['unconnected']['base']} "
                    f"to {delta_summary['unconnected']['cand']} ({delta_summary['unconnected']['delta']:+d})."
                ),
                board=bname,
                evidence={"new_unconnected_ids": new_ids_by_bucket["unconnected"]},
            )
        )

    # 6. Schematic parity degradation -> FAIL
    if not allow_parity_increase and (
        delta_summary["schematic_parity"]["delta"] > 0 or delta_summary["schematic_parity"]["new_instances"] > 0
    ):
        findings.append(
            Finding(
                code="DRC_PARITY_DEGRADED",
                severity=Severity.ERROR,
                category="parity_regression",
                message=(
                    f"Board '{bname}' schematic parity degraded: "
                    f"{delta_summary['schematic_parity']['base']}->{delta_summary['schematic_parity']['cand']} "
                    f"(+{delta_summary['schematic_parity']['new_instances']} new IDs)."
                ),
                board=bname,
                evidence={"new_parity_ids": new_ids_by_bucket["schematic_parity"]},
            )
        )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id=f"DRC_NORM_DIFF:{bname}",
        name=f"Normalized DRC Violation ID Diff ({bname})",
        domain="drc_diff",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="diff_engine",
        summary=(
            f"{bname} normalized DRC diff: err {delta_summary['rule_error']['base']}->{delta_summary['rule_error']['cand']} "
            f"(new={delta_summary['rule_error']['new_instances']}), shorts={delta_summary['short']['cand']}, "
            f"warn {delta_summary['warning']['base']}->{delta_summary['warning']['cand']} (new={delta_summary['warning']['new_instances']}), "
            f"excl {delta_summary['exclusion']['base']}->{delta_summary['exclusion']['cand']}, "
            f"unconn {delta_summary['unconnected']['base']}->{delta_summary['unconnected']['cand']}."
        ),
        metrics={
            "delta_by_bucket": delta_summary,
            "new_ids_sample": new_ids_by_bucket,
            "resolved_ids_sample": resolved_ids_by_bucket,
            "base_parity_breakdown": classify_schematic_parity(bd.get("schematic_parity", [])),
            "cand_parity_breakdown": classify_schematic_parity(cd.get("schematic_parity", [])),
        },
        findings=findings,
        inputs=[file_record(base_drc_path), file_record(cand_drc_path)],
    )
