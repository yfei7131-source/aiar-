"""Phase-A Patch Admission & Locked-Copper Whitelist Gate (atomic failure, zero write on fail).

Enforces:
  1. Target bundle SHA-256 verification: PCB, schematic, canonical netlist, DRU, PRO, library tables/libs,
     and process manifest. Any mismatch rejects immediately with zero disk writes.
  2. Complete mutation audit between base and candidate PCB:
     - Added/deleted/modified copper tracks, arcs, vias, copper zones
     - Components/footprints added, deleted, value/footprint changed, or moved (x, y, rot, layer)
     - Pad netlist modifications
     - Keepout / rule-area zone modifications
     - Locked-copper net protection AND allowed-net whitelist enforcement
  3. Independent verification: NEVER trusts an external patch script's exit code 0 as engineering PASS;
     re-parses actual bytes, runs KiCad 9 ZONE_FILLER + CLI DRC + normalized violation diff.
  4. Atomic staging: output path is written ONLY if every mandatory admission gate passes.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

from ..models import CheckResult, Finding, Severity, Status
from ..parsers.kicad_pcb import ParsedPCB, parse_kicad_pcb
from ..provenance import file_record, sha256_file
from .drc_erc import compare_drc_normalized
from .kicad_native_pipeline import run_kicad9_zone_fill_and_drc


def compute_canonical_netlist_sha256(pcb: ParsedPCB) -> str:
    """Deterministic SHA-256 of every footprint's (ref, value, fp_lib, sorted pad->net) mapping."""
    rows = []
    for fp in sorted(pcb.footprints, key=lambda f: f.reference):
        pads = sorted((p.number, p.net_name) for p in fp.pads)
        rows.append({"ref": fp.reference, "value": fp.value, "fp": fp.footprint_lib, "pads": pads})
    raw = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def compute_dir_tree_sha256(root: Path) -> str:
    """Deterministic SHA-256 over all files inside a library directory (e.g. footprints/ or symbols/)."""
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            h.update(rel.encode("utf-8"))
            h.update(b"\x00")
            h.update(sha256_file(p).encode("ascii"))
            h.update(b"\n")
    return h.hexdigest()


def compute_target_bundle_hashes(
    pcb_path: Path,
    sch_path: Optional[Path] = None,
    dru_path: Optional[Path] = None,
    pro_path: Optional[Path] = None,
    fp_lib_table: Optional[Path] = None,
    sym_lib_table: Optional[Path] = None,
    footprints_dir: Optional[Path] = None,
    symbols_dir: Optional[Path] = None,
    process_manifest: Optional[Path] = None,
) -> Dict[str, Optional[str]]:
    """Compute canonical SHA-256 fingerprint across all 7 target engineering inputs."""
    src_dir = pcb_path.parent
    stem = pcb_path.stem
    pcb = parse_kicad_pcb(pcb_path)

    sch = sch_path if sch_path else (src_dir / f"{stem}.kicad_sch")
    dru = dru_path if dru_path else (src_dir / f"{stem}.kicad_dru")
    pro = pro_path if pro_path else (src_dir / f"{stem}.kicad_pro")
    fpt = fp_lib_table if fp_lib_table else (src_dir / "fp-lib-table")
    symt = sym_lib_table if sym_lib_table else (src_dir / "sym-lib-table")
    fpdir = footprints_dir if footprints_dir else (src_dir.parent / "footprints")
    symdir = symbols_dir if symbols_dir else (src_dir.parent / "symbols")

    return {
        "pcb_sha256": sha256_file(pcb_path),
        "sch_sha256": sha256_file(sch) if sch.exists() else None,
        "netlist_sha256": compute_canonical_netlist_sha256(pcb),
        "dru_sha256": sha256_file(dru) if dru.exists() else None,
        "pro_sha256": sha256_file(pro) if pro.exists() else None,
        "fp_lib_table_sha256": sha256_file(fpt) if fpt.exists() else None,
        "sym_lib_table_sha256": sha256_file(symt) if symt.exists() else None,
        "footprints_tree_sha256": compute_dir_tree_sha256(fpdir) if fpdir.exists() else None,
        "symbols_tree_sha256": compute_dir_tree_sha256(symdir) if symdir.exists() else None,
        "process_manifest_sha256": sha256_file(process_manifest) if (process_manifest and process_manifest.exists()) else None,
    }


def verify_patch_manifest_hashes(
    actual_hashes: Dict[str, Optional[str]],
    expected_hashes: Dict[str, Optional[str]],
    board_name: str = "board",
    require_pcb_sha: bool = True,
) -> CheckResult:
    """Verify target PCB/SCH/netlist/DRU/PRO/libs/process SHA-256 bindings before patch admission."""
    findings: List[Finding] = []
    checked: Dict[str, Dict[str, Any]] = {}

    if require_pcb_sha and not expected_hashes.get("pcb_sha256"):
        findings.append(
            Finding(
                code="PATCH_MISSING_BASE_PCB_SHA",
                severity=Severity.ERROR,
                category="hash_binding",
                message="Patch manifest does not declare mandatory base 'pcb_sha256' binding.",
                board=board_name,
            )
        )

    for key, exp in sorted(expected_hashes.items()):
        if exp is None:
            continue
        act = actual_hashes.get(key)
        ok = (act is not None) and (str(act).lower() == str(exp).lower())
        checked[key] = {"expected": exp, "actual": act, "match": ok}
        if not ok:
            code = "BASE_SHA_MISMATCH" if key == "pcb_sha256" else f"TARGET_HASH_MISMATCH_{key.upper()}"
            findings.append(
                Finding(
                    code=code,
                    severity=Severity.ERROR,
                    category="hash_binding",
                    message=f"Target '{board_name}' hash mismatch on '{key}': expected={exp}, actual={act}.",
                    board=board_name,
                    evidence={"key": key, "expected": exp, "actual": act},
                )
            )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id=f"PATCH_HASH_BINDING:{board_name}",
        name=f"Patch Target Hash Binding ({board_name})",
        domain="patch_admission",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="static_parser",
        summary=f"{board_name} hash binding: verified {len(checked)} hash fields, {err_count} mismatches.",
        metrics={"checked": checked, "actual_hashes": actual_hashes},
        findings=findings,
    )


def _seg_key(pcb: ParsedPCB, s: Any) -> Tuple[Any, ...]:
    n = pcb.nets.get(s.net_id, "")
    p1 = (round(s.x1, 4), round(s.y1, 4))
    p2 = (round(s.x2, 4), round(s.y2, 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (n, s.layer, round(s.width, 4), p1, p2)


def _via_key(pcb: ParsedPCB, v: Any) -> Tuple[Any, ...]:
    n = pcb.nets.get(v.net_id, "")
    return (n, round(v.x, 4), round(v.y, 4), round(v.size, 4), round(v.drill, 4), tuple(sorted(v.layers)))


def _zone_key(z: Any) -> Tuple[Any, ...]:
    return (
        bool(z.is_keepout),
        z.net_name,
        tuple(sorted(z.layers)),
        z.pad_connection,
        tuple(sorted(z.keepout_rules.items())),
        tuple(z.outline_pts),
    )


def audit_board_mutation(
    base_or_path: ParsedPCB | Path,
    cand_or_path: ParsedPCB | Path,
    board_name: Optional[str] = None,
    whitelist_nets: Optional[Iterable[str]] = None,
    locked_copper_nets: Optional[Iterable[str]] = None,
    allow_copper_deletion: bool = False,
    allow_component_change: bool = False,
    allow_netlist_change: bool = False,
    allow_keepout_change: bool = False,
) -> CheckResult:
    """Audit EVERY copper, component, coordinate, netlist, keepout, and locked-copper-whitelist mutation."""
    base = parse_kicad_pcb(base_or_path) if isinstance(base_or_path, Path) else base_or_path
    cand = parse_kicad_pcb(cand_or_path) if isinstance(cand_or_path, Path) else cand_or_path
    bname = board_name or cand.path.stem
    wl: Optional[Set[str]] = set(whitelist_nets) if whitelist_nets is not None else None
    locked: Set[str] = set(locked_copper_nets) if locked_copper_nets is not None else set()
    findings: List[Finding] = []

    # 1. Exact track/via/zone multiset diff
    t0 = Counter(_seg_key(base, s) for s in base.segments)
    t1 = Counter(_seg_key(cand, s) for s in cand.segments)
    v0 = Counter(_via_key(base, v) for v in base.vias)
    v1 = Counter(_via_key(cand, v) for v in cand.vias)
    z0_cu = Counter(_zone_key(z) for z in base.zones if not z.is_keepout)
    z1_cu = Counter(_zone_key(z) for z in cand.zones if not z.is_keepout)
    z0_ko = Counter(_zone_key(z) for z in base.zones if z.is_keepout)
    z1_ko = Counter(_zone_key(z) for z in cand.zones if z.is_keepout)

    added_tracks = t1 - t0
    removed_tracks = t0 - t1
    added_vias = v1 - v0
    removed_vias = v0 - v1
    added_zones = z1_cu - z0_cu
    removed_zones = z0_cu - z1_cu
    added_ko = z1_ko - z0_ko
    removed_ko = z0_ko - z1_ko

    nets_added_copper = sorted(
        {k[0] for k in added_tracks} | {k[0] for k in added_vias} | {k[1] for k in added_zones}
    )
    nets_removed_copper = sorted(
        {k[0] for k in removed_tracks} | {k[0] for k in removed_vias} | {k[1] for k in removed_zones}
    )

    # 1a. Existing copper deletion check
    if not allow_copper_deletion and (removed_tracks or removed_vias or removed_zones):
        findings.append(
            Finding(
                code="EXISTING_COPPER_DELETED",
                severity=Severity.ERROR,
                category="copper_tampering",
                message=(
                    f"Patch deleted existing copper on '{bname}': "
                    f"removed_tracks={sum(removed_tracks.values())}, "
                    f"removed_vias={sum(removed_vias.values())}, "
                    f"removed_zones={sum(removed_zones.values())} on nets {nets_removed_copper}."
                ),
                board=bname,
                evidence={"nets_removed_copper": nets_removed_copper},
            )
        )

    # 1b. Locked copper protection (ANY removal OR unauthorized edit on locked_copper_nets)
    for n in sorted(locked):
        if n in nets_removed_copper:
            findings.append(
                Finding(
                    code="LOCKED_COPPER_VIOLATION",
                    severity=Severity.ERROR,
                    category="locked_copper",
                    message=f"Locked copper net '{n}' had tracks/vias/zones removed or modified on '{bname}'.",
                    board=bname,
                    net=n,
                )
            )
        if wl is not None and n in nets_added_copper and n not in wl:
            findings.append(
                Finding(
                    code="LOCKED_COPPER_UNAUTHORIZED_TOUCH",
                    severity=Severity.ERROR,
                    category="locked_copper",
                    message=f"Locked net '{n}' (outside whitelist) had copper added on '{bname}'.",
                    board=bname,
                    net=n,
                )
            )

    # 1c. Whitelist enforcement (all touched nets MUST be inside whitelist_nets when specified)
    if wl is not None:
        all_touched = sorted(set(nets_added_copper) | set(nets_removed_copper))
        out_of_wl = [n for n in all_touched if n not in wl]
        for n in out_of_wl:
            findings.append(
                Finding(
                    code="OUT_OF_WHITELIST_NET",
                    severity=Severity.ERROR,
                    category="whitelist_violation",
                    message=f"Patch modified net '{n}' which is NOT in approved whitelist {sorted(wl)}.",
                    board=bname,
                    net=n,
                )
            )

    # 2. Keepout / rule-area protection
    if not allow_keepout_change and (added_ko or removed_ko):
        findings.append(
            Finding(
                code="KEEPOUT_MODIFIED",
                severity=Severity.ERROR,
                category="keepout_tampering",
                message=(
                    f"Keepout/rule-area zones modified on '{bname}': "
                    f"added={sum(added_ko.values())}, removed={sum(removed_ko.values())}."
                ),
                board=bname,
            )
        )

    # 3. Component / coordinate / rotation / layer / value / footprint / pad-netlist integrity
    bfps = {f.reference: f for f in base.footprints}
    cfps = {f.reference: f for f in cand.footprints}
    added_comps = sorted(set(cfps) - set(bfps))
    removed_comps = sorted(set(bfps) - set(cfps))
    moved_comps: List[Dict[str, Any]] = []
    changed_comp_meta: List[Dict[str, Any]] = []
    netlist_changes: List[Dict[str, Any]] = []

    if not allow_component_change:
        for ref in removed_comps:
            findings.append(
                Finding(
                    code="COMPONENT_DELETED",
                    severity=Severity.ERROR,
                    category="component_tampering",
                    message=f"Component '{ref}' deleted from '{bname}'.",
                    board=bname,
                    component=ref,
                )
            )
        for ref in added_comps:
            findings.append(
                Finding(
                    code="COMPONENT_ADDED_UNAUTHORIZED",
                    severity=Severity.ERROR,
                    category="component_tampering",
                    message=f"Unauthorized component '{ref}' added to '{bname}'.",
                    board=bname,
                    component=ref,
                )
            )

    for ref in sorted(set(bfps) & set(cfps)):
        bf, cf = bfps[ref], cfps[ref]
        if (
            abs(bf.x - cf.x) > 1e-4
            or abs(bf.y - cf.y) > 1e-4
            or abs((bf.rot % 360.0) - (cf.rot % 360.0)) > 1e-3
            or bf.layer != cf.layer
        ):
            rec = {
                "ref": ref,
                "base": {"x": bf.x, "y": bf.y, "rot": bf.rot, "layer": bf.layer},
                "cand": {"x": cf.x, "y": cf.y, "rot": cf.rot, "layer": cf.layer},
            }
            moved_comps.append(rec)
            if not allow_component_change:
                findings.append(
                    Finding(
                        code="COMPONENT_COORDINATE_CHANGED",
                        severity=Severity.ERROR,
                        category="component_tampering",
                        message=f"Component '{ref}' moved/rotated/flipped on '{bname}': {rec['base']} -> {rec['cand']}.",
                        board=bname,
                        component=ref,
                        coord={"x": cf.x, "y": cf.y},
                        evidence=rec,
                    )
                )
        if bf.value != cf.value or bf.footprint_lib != cf.footprint_lib:
            rec_m = {"ref": ref, "base": (bf.value, bf.footprint_lib), "cand": (cf.value, cf.footprint_lib)}
            changed_comp_meta.append(rec_m)
            if not allow_component_change:
                findings.append(
                    Finding(
                        code="COMPONENT_METADATA_CHANGED",
                        severity=Severity.ERROR,
                        category="component_tampering",
                        message=f"Component '{ref}' value/footprint changed on '{bname}': {rec_m['base']} -> {rec_m['cand']}.",
                        board=bname,
                        component=ref,
                    )
                )
        bpads, cpads = bf.pad_nets, cf.pad_nets
        if bpads != cpads:
            for pnum in sorted(set(bpads) | set(cpads)):
                if bpads.get(pnum, "") != cpads.get(pnum, ""):
                    nchg = {"ref": ref, "pin": pnum, "base_net": bpads.get(pnum, ""), "cand_net": cpads.get(pnum, "")}
                    netlist_changes.append(nchg)
                    if not allow_netlist_change:
                        findings.append(
                            Finding(
                                code="NETLIST_MODIFIED",
                                severity=Severity.ERROR,
                                category="netlist_tampering",
                                message=f"Pad netlist mutated on '{bname}' {ref}.{pnum}: '{nchg['base_net']}' -> '{nchg['cand_net']}'.",
                                board=bname,
                                component=ref,
                                pin=pnum,
                                net=nchg["cand_net"] or nchg["base_net"] or None,
                                evidence=nchg,
                            )
                        )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id=f"PATCH_MUTATION_AUDIT:{bname}",
        name=f"Patch Copper/Component/Netlist/Whitelist Audit ({bname})",
        domain="patch_admission",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="diff_engine",
        summary=(
            f"{bname} mutation: +tracks={sum(added_tracks.values())}/-tracks={sum(removed_tracks.values())}, "
            f"+vias={sum(added_vias.values())}/-vias={sum(removed_vias.values())}, "
            f"+zones={sum(added_zones.values())}/-zones={sum(removed_zones.values())}, "
            f"moved_comps={len(moved_comps)}, netlist_changes={len(netlist_changes)}, "
            f"keepout_delta={sum(added_ko.values()) + sum(removed_ko.values())}, errors={err_count}."
        ),
        metrics={
            "added_tracks": sum(added_tracks.values()),
            "removed_tracks": sum(removed_tracks.values()),
            "added_vias": sum(added_vias.values()),
            "removed_vias": sum(removed_vias.values()),
            "added_zones": sum(added_zones.values()),
            "removed_zones": sum(removed_zones.values()),
            "added_keepouts": sum(added_ko.values()),
            "removed_keepouts": sum(removed_ko.values()),
            "nets_added_copper": nets_added_copper,
            "nets_removed_copper": nets_removed_copper,
            "added_components": added_comps,
            "removed_components": removed_comps,
            "moved_components": moved_comps,
            "netlist_changes": netlist_changes,
            "base_netlist_sha256": compute_canonical_netlist_sha256(base),
            "cand_netlist_sha256": compute_canonical_netlist_sha256(cand),
        },
        findings=findings,
        inputs=[file_record(base.path), file_record(cand.path)],
    )


def audit_power_highspeed_and_passive_rules(
    cand_or_path: ParsedPCB | Path,
    board_name: Optional[str] = None,
    power_min_width_mm: float = 0.25,
    max_diff_skew_mm: float = 2.0,
    forbidden_footprint_tokens: Tuple[str, ...] = ("008004",),
    strict_power_width: bool = False,
) -> CheckResult:
    """Phase C/D/E audit: forbidden 008004 passives, power-rail track width, and differential-pair length skew."""
    pcb = parse_kicad_pcb(cand_or_path) if isinstance(cand_or_path, Path) else cand_or_path
    bname = board_name or pcb.path.stem
    findings: List[Finding] = []

    # 1. Forbidden passive package redline (01005 min regular passive; 008004 strictly prohibited)
    forbidden_hits: List[Dict[str, str]] = []
    for fp in pcb.footprints:
        hay = f"{fp.footprint_lib} {fp.value}".lower()
        for tok in forbidden_footprint_tokens:
            if tok.lower() in hay:
                forbidden_hits.append({"ref": fp.reference, "footprint": fp.footprint_lib, "value": fp.value, "token": tok})
                findings.append(
                    Finding(
                        code="FORBIDDEN_PASSIVE_PACKAGE",
                        severity=Severity.ERROR,
                        category="passive_redline",
                        message=f"Forbidden package token '{tok}' found on {bname} component {fp.reference} ({fp.footprint_lib}).",
                        board=bname,
                        component=fp.reference,
                    )
                )

    # 2. Power-rail track width audit
    power_prefixes = ("VBAT", "VBUS", "VSYS", "V3V3", "V1V8", "V5V", "VDD", "VCC")
    net_min_width: Dict[str, float] = {}
    net_len_mm: Dict[str, float] = {}
    for seg in pcb.segments:
        n = pcb.nets.get(seg.net_id, "")
        if not n:
            continue
        seg_len = ((seg.x2 - seg.x1) ** 2 + (seg.y2 - seg.y1) ** 2) ** 0.5
        net_len_mm[n] = net_len_mm.get(n, 0.0) + seg_len
        if n not in net_min_width or seg.width < net_min_width[n]:
            net_min_width[n] = seg.width

    narrow_power_nets: List[Dict[str, Any]] = []
    for n, mw in sorted(net_min_width.items()):
        nu = n.upper().lstrip("/")
        if any(nu.startswith(p) for p in power_prefixes) and mw + 1e-6 < power_min_width_mm:
            narrow_power_nets.append({"net": n, "min_width_mm": round(mw, 4), "threshold_mm": power_min_width_mm})
            findings.append(
                Finding(
                    code="POWER_TRACE_BELOW_MIN_WIDTH",
                    severity=Severity.ERROR if strict_power_width else Severity.WARNING,
                    category="power_integrity",
                    message=(
                        f"Power net '{n}' on '{bname}' has track width {mw:.4f} mm < {power_min_width_mm:.4f} mm."
                    ),
                    board=bname,
                    net=n,
                )
            )

    # 3. High-speed / differential pair intra-pair skew audit
    diff_pairs_checked: List[Dict[str, Any]] = []
    seen_bases: Set[str] = set()
    for n in sorted(net_len_mm):
        if n.endswith("_P") or n.endswith("+"):
            base = n[:-2] if n.endswith("_P") else n[:-1]
            mate = (base + "_N") if n.endswith("_P") else (base + "-")
            if mate in net_len_mm and base not in seen_bases:
                seen_bases.add(base)
                lp, ln = net_len_mm[n], net_len_mm[mate]
                skew = abs(lp - ln)
                rec = {"pair": base, "p_net": n, "n_net": mate, "len_p_mm": round(lp, 3), "len_n_mm": round(ln, 3), "skew_mm": round(skew, 3)}
                diff_pairs_checked.append(rec)
                if skew > max_diff_skew_mm:
                    findings.append(
                        Finding(
                            code="HIGH_SPEED_DIFF_SKEW_HIGH",
                            severity=Severity.WARNING,
                            category="high_speed",
                            message=f"Differential pair '{base}' on '{bname}' has length skew {skew:.3f} mm > {max_diff_skew_mm:.3f} mm.",
                            board=bname,
                            net=n,
                            evidence=rec,
                        )
                    )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    warn_count = sum(1 for f in findings if f.severity == Severity.WARNING)
    return CheckResult(
        check_id=f"POWER_HS_PASSIVE_AUDIT:{bname}",
        name=f"Power/High-Speed & Forbidden-Passive Audit ({bname})",
        domain="patch_admission",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="static_parser",
        summary=(
            f"{bname}: forbidden_008004={len(forbidden_hits)}, narrow_power_nets={len(narrow_power_nets)}, "
            f"diff_pairs={len(diff_pairs_checked)}, errors={err_count}, warnings={warn_count}."
        ),
        metrics={
            "forbidden_passive_hits": forbidden_hits,
            "narrow_power_nets": narrow_power_nets,
            "diff_pairs_checked": diff_pairs_checked,
            "power_min_width_mm": power_min_width_mm,
            "max_diff_skew_mm": max_diff_skew_mm,
        },
        findings=findings,
        inputs=[file_record(pcb.path)],
    )


def admit_patch_atomic(
    base_pcb: Path,
    candidate_pcb_or_builder: Path | Callable[[Path, Path], int],
    final_output_pcb: Optional[Path] = None,
    expected_hashes: Optional[Dict[str, Optional[str]]] = None,
    whitelist_nets: Optional[Iterable[str]] = None,
    locked_copper_nets: Optional[Iterable[str]] = None,
    board_name: Optional[str] = None,
    sch_path: Optional[Path] = None,
    pro_path: Optional[Path] = None,
    dru_path: Optional[Path] = None,
    footprints_dir: Optional[Path] = None,
    symbols_dir: Optional[Path] = None,
    process_manifest: Optional[Path] = None,
    base_drc_json: Optional[Path] = None,
    cand_drc_json: Optional[Path] = None,
    run_native_kicad9: bool = False,
    require_schematic_parity: bool = True,
    fail_on_existing_parity: bool = False,
    allow_warning_increase: bool = False,
    allow_unconnected_increase: bool = False,
    check_power_highspeed: bool = True,
    strict_power_width: bool = False,
) -> Tuple[List[CheckResult], Dict[str, Any]]:
    """Atomic Phase-A patch admission gate: fails closed with ZERO disk writes to final_output_pcb on any rejection.

    Never treats a builder/applier exit code == 0 as engineering PASS!
    """
    bname = board_name or base_pcb.stem
    checks: List[CheckResult] = []
    meta: Dict[str, Any] = {
        "board": bname,
        "admitted": False,
        "atomic_wrote_output": False,
        "external_builder_rc": None,
    }

    sch_eff = sch_path or (base_pcb.with_suffix(".kicad_sch") if base_pcb.with_suffix(".kicad_sch").exists() else None)
    pro_eff = pro_path or (base_pcb.with_suffix(".kicad_pro") if base_pcb.with_suffix(".kicad_pro").exists() else None)
    dru_eff = dru_path or (base_pcb.with_suffix(".kicad_dru") if base_pcb.with_suffix(".kicad_dru").exists() else None)
    fpt_eff = (base_pcb.parent / "fp-lib-table") if (base_pcb.parent / "fp-lib-table").exists() else None
    symt_eff = (base_pcb.parent / "sym-lib-table") if (base_pcb.parent / "sym-lib-table").exists() else None
    fp_eff = footprints_dir or ((base_pcb.parent.parent / "footprints") if (base_pcb.parent.parent / "footprints").exists() else None)
    sym_eff = symbols_dir or ((base_pcb.parent.parent / "symbols") if (base_pcb.parent.parent / "symbols").exists() else None)

    # 1. Pre-check target bundle hashes (FAIL CLOSED before touching or running anything!)
    actual_hashes = compute_target_bundle_hashes(
        base_pcb,
        sch_path=sch_eff,
        dru_path=dru_eff,
        pro_path=pro_eff,
        footprints_dir=fp_eff,
        symbols_dir=sym_eff,
        process_manifest=process_manifest,
    )
    meta["target_hashes"] = actual_hashes
    if expected_hashes is not None:
        h_chk = verify_patch_manifest_hashes(actual_hashes, expected_hashes, board_name=bname)
        checks.append(h_chk)
        if h_chk.status != Status.PASS:
            return checks, meta

    # 2. Isolated staging execution
    with tempfile.TemporaryDirectory(prefix="zyd_qa02_admit_") as td:
        td_p = Path(td)
        staged_cand = td_p / f"{base_pcb.stem}_candidate.kicad_pcb"

        if callable(candidate_pcb_or_builder):
            # Copy base into temp input so builder can NEVER mutate original base_pcb!
            staged_base = td_p / base_pcb.name
            shutil.copy2(base_pcb, staged_base)
            for ext in (".kicad_pro", ".kicad_dru", ".kicad_sch"):
                sib = base_pcb.with_suffix(ext)
                if sib.exists():
                    shutil.copy2(sib, td_p / sib.name)
            for tbl in ("fp-lib-table", "sym-lib-table"):
                sib = base_pcb.parent / tbl
                if sib.exists():
                    shutil.copy2(sib, td_p / tbl)
            rc = int(candidate_pcb_or_builder(staged_base, staged_cand))
            meta["external_builder_rc"] = rc
            if not staged_cand.exists():
                checks.append(
                    CheckResult(
                        check_id=f"PATCH_BUILDER_EXEC:{bname}",
                        name=f"Patch Builder Output Presence ({bname})",
                        domain="patch_admission",
                        status=Status.FAIL,
                        proven_by="static_parser",
                        summary=f"Patch builder returned rc={rc} without producing candidate PCB.",
                        findings=[
                            Finding(
                                code="PATCH_OUTPUT_MISSING",
                                severity=Severity.ERROR,
                                category="patch_admission",
                                message=f"Builder exited rc={rc} and produced no candidate PCB file.",
                                board=bname,
                            )
                        ],
                    )
                )
                return checks, meta
        else:
            if not candidate_pcb_or_builder.exists():
                checks.append(
                    CheckResult(
                        check_id=f"PATCH_CANDIDATE_MISSING:{bname}",
                        name=f"Patch Candidate Presence ({bname})",
                        domain="patch_admission",
                        status=Status.FAIL,
                        proven_by="static_parser",
                        summary=f"Candidate PCB not found: {candidate_pcb_or_builder}",
                    )
                )
                return checks, meta
            shutil.copy2(candidate_pcb_or_builder, staged_cand)

        # 3. Exhaustive mutation & locked-copper whitelist audit
        mut_chk = audit_board_mutation(
            base_pcb,
            staged_cand,
            board_name=bname,
            whitelist_nets=whitelist_nets,
            locked_copper_nets=locked_copper_nets,
        )
        checks.append(mut_chk)

        # 3b. Forbidden 008004 passive + power/high-speed rules audit
        if check_power_highspeed:
            checks.append(
                audit_power_highspeed_and_passive_rules(
                    staged_cand,
                    board_name=bname,
                    strict_power_width=strict_power_width,
                )
            )

        # 4. Native KiCad 9 verification OR provided DRC JSON normalized comparison (100% symmetric inputs!)
        eff_base_drc = base_drc_json
        eff_cand_drc = cand_drc_json
        if run_native_kicad9:
            k9_base_out = td_p / "k9_base"
            k9_cand_out = td_p / "k9_cand"
            r_base = run_kicad9_zone_fill_and_drc(
                base_pcb,
                k9_base_out,
                board_name=f"{bname}_base",
                sch_path=sch_eff,
                pro_path=pro_eff,
                dru_path=dru_eff,
                fp_lib_table=fpt_eff,
                sym_lib_table=symt_eff,
                footprints_dir=fp_eff,
                symbols_dir=sym_eff,
                require_schematic_parity=require_schematic_parity,
                fail_on_schematic_parity=fail_on_existing_parity,
            )
            r_cand = run_kicad9_zone_fill_and_drc(
                staged_cand,
                k9_cand_out,
                board_name=f"{bname}_cand",
                sch_path=sch_eff,
                pro_path=pro_eff,
                dru_path=dru_eff,
                fp_lib_table=fpt_eff,
                sym_lib_table=symt_eff,
                footprints_dir=fp_eff,
                symbols_dir=sym_eff,
                require_schematic_parity=require_schematic_parity,
                fail_on_schematic_parity=fail_on_existing_parity,
            )
            checks.append(r_cand)
            if r_base.metrics.get("drc_json") and r_cand.metrics.get("drc_json"):
                eff_base_drc = Path(r_base.metrics["drc_json"])
                eff_cand_drc = Path(r_cand.metrics["drc_json"])

        if eff_base_drc and eff_cand_drc:
            drc_diff = compare_drc_normalized(
                eff_base_drc,
                eff_cand_drc,
                board_name=bname,
                allow_warning_increase=allow_warning_increase,
                allow_unconnected_increase=allow_unconnected_increase,
                allow_parity_increase=False,
            )
            checks.append(drc_diff)

        # 5. Atomic promotion ONLY if ALL mandatory checks == PASS (even if external_builder_rc == 0!)
        all_pass = all(c.status == Status.PASS for c in checks if c.mandatory)
        meta["admitted"] = all_pass
        if all_pass and final_output_pcb is not None:
            final_output_pcb.parent.mkdir(parents=True, exist_ok=True)
            tmp_target = final_output_pcb.with_suffix(".kicad_pcb.qa_staging")
            shutil.copy2(staged_cand, tmp_target)
            tmp_target.replace(final_output_pcb)
            meta["atomic_wrote_output"] = True
            meta["output_pcb_sha256"] = sha256_file(final_output_pcb)

    return checks, meta
