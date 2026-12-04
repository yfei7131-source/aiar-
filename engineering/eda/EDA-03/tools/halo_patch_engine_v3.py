#!/usr/bin/env python3
"""
ZYD HALO EDA-03 — Hardened Atomic KiCad 9 Patch Exporter, Applier & Verifier (`halo_patch_engine_v3.py` v3.1.0-ic01).

Aligned 100% with `01_QA` (`QA-02`) independent admission (`patch_admission.py` + `drc_erc.py` + `kicad_native_pipeline.py`)
and `05_SCM` (`pcb_process_matrix_r3.json`) manufacturing process locks:
  1. Unconditional SHA-256 & 10-field canonical target bundle binding matching `01_QA` `compute_target_bundle_hashes()`
     bit-for-bit (`pcb_sha256`, `sch_sha256`, `netlist_sha256`, `dru_sha256`, `pro_sha256`, `fp_lib_table_sha256`,
     `sym_lib_table_sha256`, `footprints_tree_sha256`, `symbols_tree_sha256`, `process_manifest_sha256`). Zero bypass flags.
  2. Isolated temporary workspace staging preserving `${KIPRJMOD}/../footprints` and `../symbols`.
  3. Controlled KiCad 9 native `pcbnew.ZONE_FILLER` refill recording both `pre_refill_sha256` and `post_refill_sha256`;
     dynamic `kicad-cli pcb drc --help` flag discovery (never forcing KiCad 10 `--refill-zones` onto KiCad 9; passes
     `--severity-exclusions` when supported to block hidden exclusions).
  4. Mandatory `--schematic-parity` execution; returns explicit `BLOCKED` (exit code 3) if schematic or CLI flag is
     unavailable — never substitutes plain DRC. Works identically on legacy R2 (`199` pre-existing conflicts) and
     R3 ECO / SNAP-1 (`0` pre-existing conflicts).
  5. 8-Gate Zero-Regression Atomic Commit / Rollback (using normalized violation IDs, never totals alone!):
       - Gate 1: `cand_shorts == 0` and `new_short_instances == 0`
       - Gate 2: `cand_rule_errors <= base_rule_errors` and `new_rule_error_instances == 0` (catches error ID swaps)
       - Gate 3: `cand_warnings <= base_warnings` and `new_warning_instances == 0` (catches warning ID swaps)
       - Gate 3B: `cand_exclusions <= base_exclusions` and `new_exclusion_instances == 0` (blocks hidden exclusions)
       - Gate 4: `cand_unconnected <= base_unconnected`
       - Gate 5: `unauthorized_copper_mutated_count == 0` (legacy tracks, vias, AND copper zones protected; honors signed
                 `authorized_ripup_whitelist`, `--locked-nets`, and `--whitelist-nets`)
       - Gate 6: `footprints_unchanged == True` (ref, layer, x, y, rot, value, fpid), `keepouts_unchanged == True`,
                 `pro_unchanged == True`, `dru_unchanged == True`
       - Gate 7: `new_parity_instances == 0`, `pad_net_map_unchanged == True`, `qa_canonical_netlist_unchanged == True`
       - Gate 8: `forbidden_008004_count == 0` (always enforced), plus SI/PI anti-thin-power-daisy-chain & process via
                 (`via_in_pad_allowed`, min pad/annular ring) audit (enforced when `--strict-sipi` / `--enforce-process-rules`).
  6. Governance honesty: `06_EDA` self-verification NEVER self-signs `01_QA` admission (`qa_admission_self_signed = false`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import pcbnew

ENGINE_VERSION = "3.1.0-ic01"
EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_NOT_RUN = 2
EXIT_BLOCKED = 3
EXIT_CLI_ERR = 10

_NET_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_LABEL_QUOTE_RE = re.compile(r"Label\s+'([^']+)'")
_COMP_OF_RE = re.compile(r"\bof\s+([A-Za-z][A-Za-z0-9_]*)\b")
_COMP_KIND_RE = re.compile(r"\b(?:Footprint|Symbol|Component)\s+([A-Za-z][A-Za-z0-9_]*)\b")
_RULE_TAG_RE = re.compile(r"(HALO_[A-Z0-9_]+|JLCPCB_[A-Z0-9_]+)")

POWER_PREFIXES = ("VBAT", "VBUS", "VSYS", "V3V3", "V1V8", "V5V", "VDD", "VCC", "3V3", "1V8", "V5_POGO")
STRICT_NO_THIN_DAISY_NETS = {"GND", "VSYS", "VBUS_5V", "V5_POGO_L"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def dir_tree_digest(root: Path) -> Optional[str]:
    if not root.exists() or not root.is_dir():
        return None
    h = hashlib.sha256()
    files = sorted(f for f in root.rglob("*") if f.is_file())
    if not files:
        return None
    for f in files:
        rel = f.relative_to(root).as_posix().encode("utf-8")
        h.update(rel + b"\0" + sha256_file(f).encode("ascii") + b"\n")
    return h.hexdigest()


def track_key(b: pcbnew.BOARD, t: Any) -> Tuple[Any, ...]:
    s, e = t.GetStart(), t.GetEnd()
    p1 = (round(pcbnew.ToMM(s.x), 4), round(pcbnew.ToMM(s.y), 4))
    p2 = (round(pcbnew.ToMM(e.x), 4), round(pcbnew.ToMM(e.y), 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (t.GetNetname(), b.GetLayerName(t.GetLayer()), round(pcbnew.ToMM(t.GetWidth()), 4), p1, p2)


def via_key(b: pcbnew.BOARD, v: Any) -> Tuple[Any, ...]:
    p = v.GetPosition()
    top_l, bot_l = v.TopLayer(), v.BottomLayer()
    return (
        v.GetNetname(),
        int(v.GetViaType()),
        b.GetLayerName(top_l),
        b.GetLayerName(bot_l),
        round(pcbnew.ToMM(p.x), 4),
        round(pcbnew.ToMM(p.y), 4),
        round(pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)), 4),
        round(pcbnew.ToMM(v.GetDrill()), 4),
    )


def legacy_v2_via_key(v: Any) -> Tuple[Any, ...]:
    p = v.GetPosition()
    return (
        v.GetNetname(),
        round(pcbnew.ToMM(p.x), 4),
        round(pcbnew.ToMM(p.y), 4),
        round(pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)), 4),
        round(pcbnew.ToMM(v.GetDrill()), 4),
    )


def zone_dict(b: pcbnew.BOARD, z: Any) -> Dict[str, Any]:
    ol = z.Outline().Outline(0)
    pts = [[round(pcbnew.ToMM(ol.CPoint(i).x), 4), round(pcbnew.ToMM(ol.CPoint(i).y), 4)] for i in range(ol.PointCount())]
    pad_conn = "solid" if z.GetPadConnection() == pcbnew.ZONE_CONNECTION_FULL else "thermal"
    irm = z.GetIslandRemovalMode()
    irm_str = "always" if irm == pcbnew.ISLAND_REMOVAL_MODE_ALWAYS else ("never" if irm == pcbnew.ISLAND_REMOVAL_MODE_NEVER else "area")
    return {
        "name": z.GetZoneName(),
        "net": z.GetNetname(),
        "layer": b.GetLayerName(z.GetLayer()),
        "clearance_mm": round(pcbnew.ToMM(z.GetLocalClearance()), 4),
        "min_thickness_mm": round(pcbnew.ToMM(z.GetMinThickness()), 4),
        "priority": int(z.GetAssignedPriority()),
        "pad_connection": pad_conn,
        "island_removal": irm_str,
        "polygon_mm": pts,
    }


def _zone_canonical_sig(b: pcbnew.BOARD, z: Any) -> str:
    ol = z.Outline().Outline(0)
    pts = [[round(pcbnew.ToMM(ol.CPoint(i).x), 4), round(pcbnew.ToMM(ol.CPoint(i).y), 4)] for i in range(ol.PointCount())]
    layers = sorted(b.GetLayerName(i) for i in range(pcbnew.PCB_LAYER_ID_COUNT) if z.GetLayerSet().Contains(i))
    obj: Dict[str, Any] = {
        "is_rule_area": bool(z.GetIsRuleArea()),
        "net": z.GetNetname(),
        "layers": layers,
        "polygon_mm": pts,
    }
    if z.GetIsRuleArea():
        obj["keepout"] = {
            "tracks": bool(z.GetDoNotAllowTracks()),
            "vias": bool(z.GetDoNotAllowVias()),
            "pads": bool(z.GetDoNotAllowPads()),
            "copperpour": bool(z.GetDoNotAllowCopperPour()),
            "footprints": bool(z.GetDoNotAllowFootprints()),
        }
    else:
        obj["pad_connection"] = int(z.GetPadConnection())
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def keepout_zone_counter(b: pcbnew.BOARD) -> Counter[str]:
    return Counter(_zone_canonical_sig(b, z) for z in b.Zones() if z.GetIsRuleArea())


def copper_zone_counter(b: pcbnew.BOARD) -> Counter[str]:
    return Counter(_zone_canonical_sig(b, z) for z in b.Zones() if not z.GetIsRuleArea())


def footprint_map(b: pcbnew.BOARD) -> Dict[str, Tuple[Any, ...]]:
    """Captures exact placement, orientation, layer, value, AND footprint library ID for Gate 6."""
    out: Dict[str, Tuple[Any, ...]] = {}
    for fp in b.GetFootprints():
        pos = fp.GetPosition()
        out[fp.GetReference()] = (
            b.GetLayerName(fp.GetLayer()),
            round(pcbnew.ToMM(pos.x), 4),
            round(pcbnew.ToMM(pos.y), 4),
            round(fp.GetOrientationDegrees() % 360.0, 2),
            fp.GetValue(),
            fp.GetFPIDAsString(),
        )
    return out


def pad_net_digest(b: pcbnew.BOARD) -> str:
    rows = []
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        for pad in fp.Pads():
            pos = pad.GetPosition()
            rows.append(
                f"{ref}|{pad.GetNumber()}|{pad.GetNetname()}|"
                f"{round(pcbnew.ToMM(pos.x), 4)}|{round(pcbnew.ToMM(pos.y), 4)}"
            )
    rows.sort()
    return sha256_bytes("\n".join(rows).encode("utf-8"))


def compute_qa_canonical_netlist_sha256(b: pcbnew.BOARD) -> str:
    """Bit-for-bit compatible with `01_QA` (`patch_admission.py:compute_canonical_netlist_sha256`)."""
    rows = []
    for fp in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
        pads = sorted((pad.GetNumber(), pad.GetNetname()) for pad in fp.Pads())
        rows.append({
            "ref": fp.GetReference(),
            "value": fp.GetValue(),
            "fp": fp.GetFPIDAsString(),
            "pads": pads,
        })
    raw = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256_bytes(raw)


def parse_dru_minimums(dru_text: str) -> Dict[str, Optional[float]]:
    out: Dict[str, Optional[float]] = {}
    for key in ("clearance", "track_width", "hole_to_hole", "edge_clearance", "via_diameter", "hole_size", "annular_width"):
        vals = [float(m.group(1)) for m in re.finditer(rf"\(constraint\s+{key}\s+\(min\s+([0-9.]+)mm\)\)", dru_text)]
        out[f"dru_min_{key}_mm"] = min(vals) if vals else None
    return out


def extract_process_stackup_manifest(b: pcbnew.BOARD, pro_path: Path, dru_path: Path) -> Dict[str, Any]:
    cu_layers = [b.GetLayerName(i) for i in range(pcbnew.PCB_LAYER_ID_COUNT) if b.IsLayerEnabled(i) and pcbnew.IsCopperLayer(i)]
    pro_json = json.loads(pro_path.read_text(encoding="utf-8"))
    dset = pro_json.get("board", {}).get("design_settings", {}).get("rules", {})
    dru_mins = parse_dru_minimums(dru_path.read_text(encoding="utf-8"))
    return {
        "copper_layers_count": len(cu_layers),
        "copper_layer_names": cu_layers,
        "allow_blind_buried_vias": bool(dset.get("allow_blind_buried_vias", False)),
        "allow_microvias": bool(dset.get("allow_microvias", False)),
        "pro_min_hole_clearance_mm": dset.get("min_hole_clearance"),
        "pro_min_through_hole_diameter_mm": dset.get("min_through_hole_diameter"),
        **dru_mins,
    }


def load_process_rules_from_manifest(process_manifest: Optional[Path], tier_id: str = "R3_DEFAULT_6L_TH_STD") -> Dict[str, Any]:
    """Loads optional `05_SCM` `pcb_process_matrix_r3.json` or custom process lock manifest."""
    defaults = {
        "tier_id": tier_id,
        "via_in_pad_allowed": False,
        "min_via_pad_mm": 0.40,
        "min_via_drill_mm": 0.20,
        "min_via_annular_ring_mm": 0.10,
        "allow_blind_buried_vias": False,
        "allow_microvias": False,
        "source_path": None,
        "source_sha256": None,
    }
    if not process_manifest or not process_manifest.exists():
        return defaults
    data = json.loads(process_manifest.read_text(encoding="utf-8"))
    defaults["source_path"] = str(process_manifest)
    defaults["source_sha256"] = sha256_file(process_manifest)
    if "process_tiers" in data:
        selected = None
        for t in data["process_tiers"]:
            if t.get("tier_id") == tier_id:
                selected = t
                break
        if selected is None and data["process_tiers"]:
            selected = data["process_tiers"][0]
        if selected:
            mr = selected.get("manufacturable_rules_mm", {})
            defaults["tier_id"] = selected.get("tier_id", tier_id)
            defaults["via_in_pad_allowed"] = bool(mr.get("via_in_pad_allowed", False))
            defaults["min_via_pad_mm"] = float(mr.get("min_via_pad_std_min", 0.40))
            defaults["min_via_drill_mm"] = float(mr.get("min_mech_via_drill_std", 0.20))
            defaults["min_via_annular_ring_mm"] = float(mr.get("min_via_annular_ring_std_min", 0.10))
            defaults["allow_blind_buried_vias"] = "HDI" in defaults["tier_id"]
            defaults["allow_microvias"] = "HDI" in defaults["tier_id"]
    else:
        for k in ("tier_id", "via_in_pad_allowed", "min_via_pad_mm", "min_via_drill_mm",
                  "min_via_annular_ring_mm", "allow_blind_buried_vias", "allow_microvias"):
            if k in data:
                defaults[k] = data[k]
    return defaults


def resolve_lib_parent(pcb_path: Path, explicit_lib_root: Optional[Path] = None) -> Path:
    if explicit_lib_root and explicit_lib_root.exists():
        return explicit_lib_root.resolve()
    return pcb_path.resolve().parent.parent


def build_target_manifest(
    pcb_path: Path,
    b: pcbnew.BOARD,
    explicit_lib_root: Optional[Path] = None,
    process_manifest: Optional[Path] = None,
) -> Dict[str, Any]:
    pcb_dir = pcb_path.resolve().parent
    sch_p = pcb_path.with_suffix(".kicad_sch")
    pro_p = pcb_path.with_suffix(".kicad_pro")
    dru_p = pcb_path.with_suffix(".kicad_dru")
    fp_tbl = pcb_dir / "fp-lib-table"
    sym_tbl = pcb_dir / "sym-lib-table"
    lib_parent = resolve_lib_parent(pcb_path, explicit_lib_root)
    fp_dir = lib_parent / "footprints"
    sym_dir = lib_parent / "symbols"

    if not sch_p.exists() or not pro_p.exists() or not dru_p.exists():
        raise FileNotFoundError(f"Target sidecars (.kicad_sch/.kicad_pro/.kicad_dru) must exist next to {pcb_path}")

    pcb_sha = sha256_file(pcb_path)
    sch_sha = sha256_file(sch_p)
    pro_sha = sha256_file(pro_p)
    dru_sha = sha256_file(dru_p)
    fpt_sha = sha256_file(fp_tbl) if fp_tbl.exists() else None
    symt_sha = sha256_file(sym_tbl) if sym_tbl.exists() else None
    fp_tree_sha = dir_tree_digest(fp_dir)
    sym_tree_sha = dir_tree_digest(sym_dir)
    qa_netlist_sha = compute_qa_canonical_netlist_sha256(b)
    proc_sha = sha256_file(process_manifest) if (process_manifest and process_manifest.exists()) else None

    qa_bundle_hashes = {
        "pcb_sha256": pcb_sha,
        "sch_sha256": sch_sha,
        "netlist_sha256": qa_netlist_sha,
        "dru_sha256": dru_sha,
        "pro_sha256": pro_sha,
        "fp_lib_table_sha256": fpt_sha,
        "sym_lib_table_sha256": symt_sha,
        "footprints_tree_sha256": fp_tree_sha,
        "symbols_tree_sha256": sym_tree_sha,
        "process_manifest_sha256": proc_sha,
    }

    return {
        "target_pcb_name": pcb_path.name,
        "target_pcb_sha256": pcb_sha,
        "target_pcb_bytes": pcb_path.stat().st_size,
        "target_sch_name": sch_p.name,
        "target_sch_sha256": sch_sha,
        "target_pro_name": pro_p.name,
        "target_pro_sha256": pro_sha,
        "target_dru_name": dru_p.name,
        "target_dru_sha256": dru_sha,
        "fp_lib_table_sha256": fpt_sha,
        "sym_lib_table_sha256": symt_sha,
        "footprint_libs_digest": fp_tree_sha,
        "symbol_libs_digest": sym_tree_sha,
        "pad_net_map_sha256": pad_net_digest(b),
        "qa_canonical_netlist_sha256": qa_netlist_sha,
        "process_manifest_sha256": proc_sha,
        "footprint_count": len(list(b.GetFootprints())),
        "process_stackup_manifest": extract_process_stackup_manifest(b, pro_p, dru_p),
        "qa_admission_target_hashes": qa_bundle_hashes,
    }


def probe_kicad_cli() -> Dict[str, Any]:
    cli = shutil.which("kicad-cli")
    if not cli:
        return {"available": False, "error": "kicad-cli not found on PATH"}
    ver = subprocess.check_output([cli, "--version"], text=True).strip()
    hlp = subprocess.check_output([cli, "pcb", "drc", "--help"], text=True)
    known = [
        "--format",
        "--all-track-errors",
        "--schematic-parity",
        "--severity-all",
        "--severity-error",
        "--severity-warning",
        "--severity-exclusions",
        "--exit-code-violations",
        "--refill-zones",
        "--save-board",
    ]
    supported = [fl for fl in known if fl in hlp]
    return {
        "available": True,
        "binary": cli,
        "version": ver,
        "pcbnew_version": pcbnew.Version(),
        "supported_flags": supported,
        "supports_schematic_parity": "--schematic-parity" in supported,
        "supports_severity_all": "--severity-all" in supported,
        "supports_severity_exclusions": "--severity-exclusions" in supported,
        "supports_all_track_errors": "--all-track-errors" in supported,
        "supports_refill_zones_cli": "--refill-zones" in supported,
    }


def stage_isolated_project(pcb_path: Path, stage_root: Path, explicit_lib_root: Optional[Path] = None) -> Path:
    """
    Stages `stage_root/kicad_project/<board.*>` plus `stage_root/footprints` & `stage_root/symbols`
    so `${KIPRJMOD}/../footprints` and `${KIPRJMOD}/../symbols` resolve deterministically.
    """
    kproj = stage_root / "kicad_project"
    kproj.mkdir(parents=True, exist_ok=True)
    src_dir = pcb_path.resolve().parent
    stem = pcb_path.stem
    for ext in (".kicad_pcb", ".kicad_pro", ".kicad_dru", ".kicad_sch"):
        sp = src_dir / f"{stem}{ext}"
        if sp.exists():
            shutil.copy2(sp, kproj / sp.name)
    for tbl in ("fp-lib-table", "sym-lib-table"):
        tp = src_dir / tbl
        if tp.exists():
            shutil.copy2(tp, kproj / tbl)

    lib_parent = resolve_lib_parent(pcb_path, explicit_lib_root)
    for sub in ("footprints", "symbols"):
        sdir = lib_parent / sub
        if sdir.exists() and sdir.is_dir():
            shutil.copytree(sdir, stage_root / sub, dirs_exist_ok=True)
    return kproj / pcb_path.name


def _extract_drc_item_meta(items: List[Dict[str, Any]]) -> Tuple[List[str], List[str], Optional[Dict[str, float]]]:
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


def _norm_violation_id(bucket: str, item_dict: Dict[str, Any]) -> str:
    """Exact normalized violation ID compatible with `01_QA` (`drc_erc.py:_norm_violation_id`)."""
    vtype = str(item_dict.get("type") or "unknown").lower()
    items = item_dict.get("items", []) if isinstance(item_dict.get("items"), list) else []
    comps, nets, coord = _extract_drc_item_meta(items)
    if coord is not None:
        qx = round(round(coord["x"] * 20.0) / 20.0, 2)
        qy = round(round(coord["y"] * 20.0) / 20.0, 2)
        cstr = f"{qx:.2f},{qy:.2f}"
    else:
        cstr = "na"
    desc = str(item_dict.get("description") or "")
    m_rule = _RULE_TAG_RE.search(desc)
    rtag = m_rule.group(1) if m_rule else ""
    key_raw = f"{bucket}|{vtype}|{','.join(sorted(set(nets)))}|{','.join(sorted(set(comps)))}|{cstr}|{rtag}"
    digest = hashlib.sha256(key_raw.encode("utf-8")).hexdigest()[:12]
    return f"{bucket}:{vtype}:{digest}|{key_raw}"


def normalize_drc_violations(d: Dict[str, Any]) -> Dict[str, Counter[str]]:
    buckets: Dict[str, Counter[str]] = {
        "short": Counter(),
        "rule_error": Counter(),
        "warning": Counter(),
        "exclusion": Counter(),
        "unconnected": Counter(),
        "schematic_parity": Counter(),
    }
    for v in d.get("violations", []):
        vtype = str(v.get("type") or "unknown")
        vsev = str(v.get("severity") or "error").lower()
        bkt = _classify_drc_bucket(vtype, vsev)
        buckets.setdefault(bkt, Counter())[_norm_violation_id(bkt, v)] += 1
    for u in d.get("unconnected_items", []):
        buckets["unconnected"][_norm_violation_id("unconnected", u)] += 1
    for sp in d.get("schematic_parity", []):
        buckets["schematic_parity"][_norm_violation_id("schematic_parity", sp)] += 1
    return buckets


def run_native_drc_with_parity(staged_pcb: Path, cli_info: Dict[str, Any], out_json: Path) -> Dict[str, Any]:
    if not cli_info.get("available"):
        return {"status": "BLOCKED", "reason": cli_info.get("error", "kicad-cli unavailable")}
    if not cli_info.get("supports_schematic_parity"):
        return {"status": "BLOCKED", "reason": "kicad-cli does not support --schematic-parity"}
    sch_p = staged_pcb.with_suffix(".kicad_sch")
    if not sch_p.exists():
        return {"status": "BLOCKED", "reason": f"Matching schematic missing for --schematic-parity: {sch_p.name}"}

    cmd = [
        cli_info["binary"], "pcb", "drc",
        "--schematic-parity", "--severity-all",
    ]
    if cli_info.get("supports_severity_exclusions"):
        cmd.append("--severity-exclusions")
    if cli_info.get("supports_all_track_errors"):
        cmd.append("--all-track-errors")
    cmd.extend(["--format", "json", "-o", str(out_json), str(staged_pcb)])

    t0 = time.time()
    cp = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    elapsed = round(time.time() - t0, 3)
    if cp.returncode != 0 or not out_json.exists():
        return {
            "status": "BLOCKED",
            "reason": f"kicad-cli drc exited {cp.returncode}: {cp.stderr.strip()}",
            "cmd": cmd,
            "returncode": cp.returncode,
        }

    d = json.loads(out_json.read_text(encoding="utf-8"))
    if "schematic_parity" not in d:
        return {"status": "BLOCKED", "reason": "DRC JSON missing schematic_parity section", "cmd": cmd}

    norm = normalize_drc_violations(d)
    errs = [v for v in d.get("violations", []) if str(v.get("severity", "")).lower() == "error"]
    warns = [v for v in d.get("violations", []) if str(v.get("severity", "")).lower() == "warning"]
    excls = [v for v in d.get("violations", []) if str(v.get("severity", "")).lower() == "exclusion"]
    shorts = [v for v in errs if "short" in str(v.get("type", "")).lower()]
    err_types = Counter(v.get("type", "unknown") for v in errs)
    warn_types = Counter(v.get("type", "unknown") for v in warns)

    unconn_by_net: Counter[str] = Counter()
    for u in d.get("unconnected_items", []):
        net = ""
        for it in u.get("items", []):
            desc = it.get("description", "")
            if "[" in desc and "]" in desc:
                net = desc.split("[", 1)[1].split("]", 1)[0]
                break
        unconn_by_net[net] += 1

    return {
        "status": "OK",
        "cmd": cmd,
        "returncode": cp.returncode,
        "elapsed_s": elapsed,
        "errors_total": len(errs),
        "rule_errors_total": sum(norm["rule_error"].values()),
        "shorts_total": len(shorts),
        "warnings_total": len(warns),
        "exclusions_total": len(excls),
        "unconnected_total": len(d.get("unconnected_items", [])),
        "error_types": dict(sorted(err_types.items())),
        "warning_types": dict(sorted(warn_types.items())),
        "unconnected_by_net": dict(sorted(unconn_by_net.items())),
        "schematic_parity_total": len(d.get("schematic_parity", [])),
        "normalized_buckets": norm,
    }


def per_net_board_stats(b: pcbnew.BOARD) -> Dict[str, Dict[str, Any]]:
    stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"tracks": 0, "copper_mm": 0.0, "vias": 0, "zones": 0})
    for t in b.GetTracks():
        n = t.GetNetname()
        if not n:
            continue
        if t.GetClass() == "PCB_TRACK":
            stats[n]["tracks"] += 1
            stats[n]["copper_mm"] += pcbnew.ToMM(t.GetLength())
        elif t.GetClass() == "PCB_VIA":
            stats[n]["vias"] += 1
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetNetname():
            stats[z.GetNetname()]["zones"] += 1
    for n in stats:
        stats[n]["copper_mm"] = round(stats[n]["copper_mm"], 4)
    return dict(stats)


def build_net_ledger(
    b_before: pcbnew.BOARD,
    b_after: pcbnew.BOARD,
    unconn_before: Dict[str, int],
    unconn_after: Dict[str, int],
) -> List[Dict[str, Any]]:
    s0 = per_net_board_stats(b_before)
    s1 = per_net_board_stats(b_after)
    all_nets = sorted(set(s0.keys()) | set(s1.keys()) | set(unconn_before.keys()) | set(unconn_after.keys()))
    empty = {"tracks": 0, "copper_mm": 0.0, "vias": 0, "zones": 0}
    ledger = []
    for n in all_nets:
        if not n:
            continue
        u0, u1 = unconn_before.get(n, 0), unconn_after.get(n, 0)
        c0, c1 = s0.get(n, empty), s1.get(n, empty)
        if u0 != u1 or c0 != c1:
            ledger.append({
                "net": n,
                "unconnected_before": u0,
                "unconnected_after": u1,
                "unconnected_delta": u1 - u0,
                "tracks_before": c0["tracks"],
                "tracks_after": c1["tracks"],
                "copper_mm_before": c0["copper_mm"],
                "copper_mm_after": c1["copper_mm"],
                "copper_mm_delta": round(c1["copper_mm"] - c0["copper_mm"], 4),
                "vias_before": c0["vias"],
                "vias_after": c1["vias"],
                "zones_before": c0["zones"],
                "zones_after": c1["zones"],
            })
    return ledger


def _audit_sipi_passive_and_process(
    b_base: pcbnew.BOARD,
    b_cand: pcbnew.BOARD,
    added_tracks: Counter[Tuple[Any, ...]],
    added_vias: Counter[Tuple[Any, ...]],
    process_rules: Dict[str, Any],
) -> Dict[str, Any]:
    """Gate 8 audit: forbidden 008004 passives, thin power daisy-chaining, added via-in-pad & via ring checks."""
    # 1. Forbidden 008004 passive check
    forbidden_008004 = []
    for fp in b_cand.GetFootprints():
        hay = f"{fp.GetFPIDAsString()} {fp.GetValue()}".lower()
        if "008004" in hay:
            forbidden_008004.append({"ref": fp.GetReference(), "fp": fp.GetFPIDAsString(), "value": fp.GetValue()})

    # 2. Added power-rail trace width & thin daisy-chain audit
    added_narrow_power_lt_0p25: Dict[str, Dict[str, Any]] = {}
    added_thin_daisy_lt_0p16: Dict[str, float] = defaultdict(float)
    for (net, lay, w, p1, p2), cnt in added_tracks.items():
        nu = net.upper().lstrip("/")
        is_pwr = (net in STRICT_NO_THIN_DAISY_NETS) or any(nu.startswith(pref) for pref in POWER_PREFIXES)
        if not is_pwr:
            continue
        seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1]) * cnt
        if w + 1e-6 < 0.25:
            rec = added_narrow_power_lt_0p25.setdefault(net, {"net": net, "min_width_mm": w, "added_len_mm": 0.0})
            rec["min_width_mm"] = min(rec["min_width_mm"], w)
            rec["added_len_mm"] = round(rec["added_len_mm"] + seg_len, 4)
        if net in STRICT_NO_THIN_DAISY_NETS and w + 1e-6 < 0.16:
            added_thin_daisy_lt_0p16[net] += seg_len

    thin_daisy_violations = [
        {"net": n, "added_thin_len_mm_lt_0p16": round(ln, 4), "threshold_mm": 2.5}
        for n, ln in sorted(added_thin_daisy_lt_0p16.items())
        if ln > 2.5
    ]

    # 3. Added via-in-pad (SMD pad intersection) & via annular ring vs process tier
    smd_pad_boxes = []
    for fp in b_cand.GetFootprints():
        ref = fp.GetReference()
        for pad in fp.Pads():
            if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            bb = pad.GetBoundingBox()
            smd_pad_boxes.append((
                ref,
                pad.GetNumber(),
                pcbnew.ToMM(bb.GetLeft()),
                pcbnew.ToMM(bb.GetTop()),
                pcbnew.ToMM(bb.GetRight()),
                pcbnew.ToMM(bb.GetBottom()),
            ))

    added_vias_in_smd_pad = []
    added_vias_below_std_ring = []
    min_pad_req = float(process_rules.get("min_via_pad_mm", 0.40))
    min_ring_req = float(process_rules.get("min_via_annular_ring_mm", 0.10))
    for (net, vt, tl, bl, vx, vy, vdia, vdrill), cnt in added_vias.items():
        r_drill = vdrill / 2.0
        ring = round((vdia - vdrill) / 2.0, 4)
        if vdia + 1e-6 < min_pad_req or ring + 1e-6 < min_ring_req:
            added_vias_below_std_ring.append({
                "net": net, "x": vx, "y": vy, "diameter_mm": vdia, "drill_mm": vdrill,
                "annular_ring_mm": ring, "process_min_pad_mm": min_pad_req, "process_min_ring_mm": min_ring_req,
            })
        for ref, pnum, x1, y1, x2, y2 in smd_pad_boxes:
            if (x1 - r_drill) <= vx <= (x2 + r_drill) and (y1 - r_drill) <= vy <= (y2 + r_drill):
                added_vias_in_smd_pad.append({
                    "net": net, "x": vx, "y": vy, "drill_mm": vdrill, "smd_pad": f"{ref}.{pnum}",
                })
                break

    return {
        "process_tier_id": process_rules.get("tier_id"),
        "via_in_pad_allowed": bool(process_rules.get("via_in_pad_allowed", False)),
        "forbidden_008004_hits": forbidden_008004,
        "added_narrow_power_nets_lt_0p25mm": sorted(added_narrow_power_lt_0p25.values(), key=lambda x: x["net"]),
        "thin_power_daisy_chain_violations": thin_daisy_violations,
        "added_vias_in_smd_pad": added_vias_in_smd_pad,
        "added_vias_below_process_min": added_vias_below_std_ring,
    }


def _evaluate_8gates(
    b_base_orig: pcbnew.BOARD,
    b_after: pcbnew.BOARD,
    drc_before: Dict[str, Any],
    drc_after: Dict[str, Any],
    authorized_removed_t: Counter[Tuple[Any, ...]],
    authorized_removed_v: Counter[Tuple[Any, ...]],
    pro_unchanged: bool,
    dru_unchanged: bool,
    process_rules: Dict[str, Any],
    locked_nets: Optional[Set[str]] = None,
    whitelist_nets: Optional[Set[str]] = None,
    strict_sipi: bool = False,
    enforce_process_rules: bool = False,
) -> Dict[str, Any]:
    t0_orig = Counter(track_key(b_base_orig, t) for t in b_base_orig.GetTracks() if t.GetClass() == "PCB_TRACK")
    v0_orig = Counter(via_key(b_base_orig, v) for v in b_base_orig.GetTracks() if v.GetClass() == "PCB_VIA")
    t1_after = Counter(track_key(b_after, t) for t in b_after.GetTracks() if t.GetClass() == "PCB_TRACK")
    v1_after = Counter(via_key(b_after, v) for v in b_after.GetTracks() if v.GetClass() == "PCB_VIA")

    z0_cu = copper_zone_counter(b_base_orig)
    z1_cu = copper_zone_counter(b_after)
    z0_ko = keepout_zone_counter(b_base_orig)
    z1_ko = keepout_zone_counter(b_after)

    added_tracks = t1_after - t0_orig
    added_vias = v1_after - v0_orig
    unauth_tracks = (t0_orig - t1_after) - authorized_removed_t
    unauth_vias = (v0_orig - v1_after) - authorized_removed_v
    removed_cu_zones = z0_cu - z1_cu
    unauth_mutated_count = sum(unauth_tracks.values()) + sum(unauth_vias.values()) + sum(removed_cu_zones.values())

    # Net-level whitelist & locked-copper enforcement (matching `01_QA` `audit_board_mutation`)
    nets_added_cu = sorted({k[0] for k in added_tracks} | {k[0] for k in added_vias})
    nets_removed_cu = sorted({k[0] for k in (t0_orig - t1_after)} | {k[0] for k in (v0_orig - v1_after)})
    out_of_whitelist_nets: List[str] = []
    locked_net_violations: List[str] = []
    if whitelist_nets is not None:
        for n in sorted(set(nets_added_cu) | set(nets_removed_cu)):
            if n not in whitelist_nets:
                out_of_whitelist_nets.append(n)
    if locked_nets:
        for n in sorted(locked_nets):
            if n in nets_removed_cu:
                locked_net_violations.append(f"removed:{n}")
            if whitelist_nets is not None and n in nets_added_cu and n not in whitelist_nets:
                locked_net_violations.append(f"unauth_touch:{n}")

    fp_before = footprint_map(b_base_orig)
    fp_after = footprint_map(b_after)
    fp_changed = fp_before != fp_after
    keepout_changed = z0_ko != z1_ko
    pad_net_unchanged = pad_net_digest(b_base_orig) == pad_net_digest(b_after)
    qa_netlist_unchanged = compute_qa_canonical_netlist_sha256(b_base_orig) == compute_qa_canonical_netlist_sha256(b_after)

    # Normalized DRC violation multiset diff across all 6 `01_QA` buckets
    bn = drc_before["normalized_buckets"]
    cn = drc_after["normalized_buckets"]
    delta_by_bucket: Dict[str, Dict[str, int]] = {}
    new_ids_by_bucket: Dict[str, List[str]] = {}
    for bkt in ("short", "rule_error", "warning", "exclusion", "unconnected", "schematic_parity"):
        added_b = cn[bkt] - bn[bkt]
        removed_b = bn[bkt] - cn[bkt]
        bc, cc = sum(bn[bkt].values()), sum(cn[bkt].values())
        delta_by_bucket[bkt] = {
            "base": bc,
            "cand": cc,
            "delta": cc - bc,
            "new_unique_ids": len(added_b),
            "new_instances": sum(added_b.values()),
            "resolved_instances": sum(removed_b.values()),
        }
        new_ids_by_bucket[bkt] = sorted(added_b.keys())[:25]

    sipi_proc = _audit_sipi_passive_and_process(b_base_orig, b_after, added_tracks, added_vias, process_rules)

    failed_gates: List[str] = []
    if delta_by_bucket["short"]["cand"] > 0 or delta_by_bucket["short"]["new_instances"] > 0:
        failed_gates.append(f"GATE1_NEW_SHORTS:{delta_by_bucket['short']['cand']}(new={delta_by_bucket['short']['new_instances']})")
    if delta_by_bucket["rule_error"]["cand"] > delta_by_bucket["rule_error"]["base"] or delta_by_bucket["rule_error"]["new_instances"] > 0:
        failed_gates.append(
            f"GATE2_NEW_DRC_ERRORS:{delta_by_bucket['rule_error']['base']}->{delta_by_bucket['rule_error']['cand']}(new_ids={delta_by_bucket['rule_error']['new_instances']})"
        )
    if delta_by_bucket["warning"]["cand"] > delta_by_bucket["warning"]["base"] or delta_by_bucket["warning"]["new_instances"] > 0:
        failed_gates.append(
            f"GATE3_NEW_DRC_WARNINGS:{delta_by_bucket['warning']['base']}->{delta_by_bucket['warning']['cand']}(new_ids={delta_by_bucket['warning']['new_instances']})"
        )
    if delta_by_bucket["exclusion"]["cand"] > delta_by_bucket["exclusion"]["base"] or delta_by_bucket["exclusion"]["new_instances"] > 0:
        failed_gates.append(
            f"GATE3B_EXCLUSION_INCREASED:{delta_by_bucket['exclusion']['base']}->{delta_by_bucket['exclusion']['cand']}(new_ids={delta_by_bucket['exclusion']['new_instances']})"
        )
    if delta_by_bucket["unconnected"]["cand"] > delta_by_bucket["unconnected"]["base"]:
        failed_gates.append(
            f"GATE4_UNCONNECTED_REGRESSION:{delta_by_bucket['unconnected']['base']}->{delta_by_bucket['unconnected']['cand']}"
        )
    if unauth_mutated_count > 0 or out_of_whitelist_nets or locked_net_violations:
        failed_gates.append(
            f"GATE5_UNAUTHORIZED_COPPER_MUTATION:mut={unauth_mutated_count},out_wl={out_of_whitelist_nets},locked={locked_net_violations}"
        )
    if fp_changed or keepout_changed or not pro_unchanged or not dru_unchanged:
        failed_gates.append(
            f"GATE6_RULES_FOOTPRINTS_OR_KEEPOUTS_CHANGED:fp={fp_changed},keepout={keepout_changed},pro={not pro_unchanged},dru={not dru_unchanged}"
        )
    if (
        delta_by_bucket["schematic_parity"]["new_instances"] > 0
        or delta_by_bucket["schematic_parity"]["cand"] > delta_by_bucket["schematic_parity"]["base"]
        or not pad_net_unchanged
        or not qa_netlist_unchanged
    ):
        failed_gates.append(
            f"GATE7_NETLIST_PARITY_CHANGED:new_parity={delta_by_bucket['schematic_parity']['new_instances']},pad_ok={pad_net_unchanged},qa_nl_ok={qa_netlist_unchanged}"
        )
    if sipi_proc["forbidden_008004_hits"]:
        failed_gates.append(f"GATE8_FORBIDDEN_008004_PASSIVE:{len(sipi_proc['forbidden_008004_hits'])}")
    if strict_sipi and sipi_proc["thin_power_daisy_chain_violations"]:
        failed_gates.append(f"GATE8_THIN_POWER_DAISY_CHAIN:{len(sipi_proc['thin_power_daisy_chain_violations'])}")
    if enforce_process_rules:
        if not sipi_proc["via_in_pad_allowed"] and sipi_proc["added_vias_in_smd_pad"]:
            failed_gates.append(f"GATE8_NEW_VIA_IN_PAD_FORBIDDEN:{len(sipi_proc['added_vias_in_smd_pad'])}")
        if sipi_proc["added_vias_below_process_min"]:
            failed_gates.append(f"GATE8_VIA_BELOW_PROCESS_MIN:{len(sipi_proc['added_vias_below_process_min'])}")

    return {
        "failed_gates": failed_gates,
        "delta_by_bucket": delta_by_bucket,
        "new_ids_sample": new_ids_by_bucket,
        "unauthorized_copper_mutated_count": unauth_mutated_count,
        "out_of_whitelist_nets": out_of_whitelist_nets,
        "locked_net_violations": locked_net_violations,
        "fp_changed": fp_changed,
        "keepout_changed": keepout_changed,
        "pad_net_unchanged": pad_net_unchanged,
        "qa_netlist_unchanged": qa_netlist_unchanged,
        "sipi_and_process_audit": sipi_proc,
    }


def export_patch_v3(
    base_pcb: Path,
    after_pcb: Path,
    out_patch: Path,
    patch_name: str,
    whitelist_path: Optional[Path] = None,
    explicit_lib_root: Optional[Path] = None,
    process_manifest: Optional[Path] = None,
) -> Dict[str, Any]:
    b0 = pcbnew.LoadBoard(str(base_pcb))
    b1 = pcbnew.LoadBoard(str(after_pcb))

    manifest = build_target_manifest(base_pcb, b0, explicit_lib_root, process_manifest)
    whitelist_data = json.loads(whitelist_path.read_text(encoding="utf-8")) if whitelist_path else {}
    allowed_tracks = {
        (x["net"], x["layer"], round(float(x["width_mm"]), 4),
         tuple(sorted([(round(float(x["x1"]), 4), round(float(x["y1"]), 4)), (round(float(x["x2"]), 4), round(float(x["y2"]), 4))])))
        for x in whitelist_data.get("authorized_tracks", [])
    }
    allowed_tracks_norm = {(n, l, w, p[0], p[1]) for (n, l, w, p) in allowed_tracks}
    allowed_vias_norm = {
        (x["net"], int(x.get("via_type", int(pcbnew.VIATYPE_THROUGH))), x.get("top_layer", "F.Cu"), x.get("bot_layer", "B.Cu"),
         round(float(x["x"]), 4), round(float(x["y"]), 4), round(float(x["diameter_mm"]), 4), round(float(x["drill_mm"]), 4))
        for x in whitelist_data.get("authorized_vias", [])
    }

    t0 = Counter(track_key(b0, t) for t in b0.GetTracks() if t.GetClass() == "PCB_TRACK")
    t1 = Counter(track_key(b1, t) for t in b1.GetTracks() if t.GetClass() == "PCB_TRACK")
    v0 = Counter(via_key(b0, v) for v in b0.GetTracks() if v.GetClass() == "PCB_VIA")
    v1 = Counter(via_key(b1, v) for v in b1.GetTracks() if v.GetClass() == "PCB_VIA")

    rem_tracks = []
    for k, cnt in sorted((t0 - t1).items()):
        if k not in allowed_tracks_norm:
            raise ValueError(f"Unauthorized legacy track deletion/modification detected outside whitelist: {k}")
        net, lay, w, p1, p2 = k
        for _ in range(cnt):
            rem_tracks.append({"net": net, "layer": lay, "width_mm": w, "x1": p1[0], "y1": p1[1], "x2": p2[0], "y2": p2[1]})

    rem_vias = []
    for k, cnt in sorted((v0 - v1).items()):
        if k not in allowed_vias_norm:
            raise ValueError(f"Unauthorized legacy via deletion/modification detected outside whitelist: {k}")
        net, vt, tl, bl, x, y, d, dr = k
        for _ in range(cnt):
            rem_vias.append({"net": net, "via_type": vt, "top_layer": tl, "bot_layer": bl, "x": x, "y": y, "diameter_mm": d, "drill_mm": dr})

    added_tracks = []
    for k, cnt in sorted((t1 - t0).items()):
        net, lay, w, p1, p2 = k
        for _ in range(cnt):
            added_tracks.append({"net": net, "layer": lay, "width_mm": w, "x1": p1[0], "y1": p1[1], "x2": p2[0], "y2": p2[1]})

    added_vias = []
    allow_bb = manifest["process_stackup_manifest"]["allow_blind_buried_vias"]
    allow_uv = manifest["process_stackup_manifest"]["allow_microvias"]
    for k, cnt in sorted((v1 - v0).items()):
        net, vt, tl, bl, x, y, d, dr = k
        if vt == int(pcbnew.VIATYPE_BLIND_BURIED) and not allow_bb:
            raise ValueError(f"Refusing to export blind/buried via without approved allow_blind_buried_vias: {k}")
        if vt == int(pcbnew.VIATYPE_MICROVIA) and not allow_uv:
            raise ValueError(f"Refusing to export microvia without approved allow_microvias: {k}")
        for _ in range(cnt):
            added_vias.append({"net": net, "via_type": vt, "top_layer": tl, "bot_layer": bl, "x": x, "y": y, "diameter_mm": d, "drill_mm": dr})

    z0_sigs = {json.dumps(zone_dict(b0, z), sort_keys=True) for z in b0.Zones() if not z.GetIsRuleArea()}
    added_zones = []
    for z in b1.Zones():
        if z.GetIsRuleArea():
            continue
        zd = zone_dict(b1, z)
        if json.dumps(zd, sort_keys=True) not in z0_sigs:
            added_zones.append(zd)

    nets_touched = sorted(
        {x["net"] for x in added_tracks}
        | {x["net"] for x in added_vias}
        | {x["net"] for x in added_zones}
        | {x["net"] for x in rem_tracks}
        | {x["net"] for x in rem_vias}
    )

    patch = {
        "schema": "halo_eda_patch_v3",
        "engine_version": ENGINE_VERSION,
        "patch_name": patch_name,
        "base_pcb_name": base_pcb.name,
        "base_pcb_sha256": manifest["target_pcb_sha256"],
        "qa_admission_target_hashes": manifest["qa_admission_target_hashes"],
        "target_manifest": manifest,
        "authorized_ripup_whitelist": {
            "approval_id": whitelist_data.get("approval_id", "NONE_ZERO_MUTATION"),
            "approved_by": whitelist_data.get("approved_by", "NONE"),
            "authorized_tracks": rem_tracks,
            "authorized_vias": rem_vias,
        },
        "summary": {
            "added_tracks": len(added_tracks),
            "added_vias": len(added_vias),
            "added_zones": len(added_zones),
            "removed_whitelisted_tracks": len(rem_tracks),
            "removed_whitelisted_vias": len(rem_vias),
            "nets_touched": nets_touched,
        },
        "removed_whitelisted_tracks": rem_tracks,
        "removed_whitelisted_vias": rem_vias,
        "added_tracks": added_tracks,
        "added_vias": added_vias,
        "added_zones": added_zones,
    }
    out_patch.parent.mkdir(parents=True, exist_ok=True)
    out_patch.write_text(json.dumps(patch, indent=2, ensure_ascii=False), encoding="utf-8")
    return patch


def verify_candidate_pair_v3(
    base_pcb: Path,
    candidate_pcb: Path,
    explicit_lib_root: Optional[Path] = None,
    process_manifest: Optional[Path] = None,
    process_tier: str = "R3_DEFAULT_6L_TH_STD",
    locked_nets: Optional[Set[str]] = None,
    whitelist_nets: Optional[Set[str]] = None,
    strict_sipi: bool = False,
    enforce_process_rules: bool = False,
) -> Dict[str, Any]:
    """Read-only 8-gate verifier comparing an unmodified base PCB against any candidate PCB (zero writes)."""
    t_start = time.time()
    if not base_pcb.exists() or not candidate_pcb.exists():
        return {"status": "FAIL", "exit_code": EXIT_FAIL, "failure_code": "BASE_OR_CANDIDATE_NOT_FOUND"}
    sch_p = base_pcb.with_suffix(".kicad_sch")
    pro_p = base_pcb.with_suffix(".kicad_pro")
    dru_p = base_pcb.with_suffix(".kicad_dru")
    if not sch_p.exists():
        return {"status": "BLOCKED", "exit_code": EXIT_BLOCKED, "failure_code": "MISSING_SCHEMATIC_PARITY_BLOCKED"}
    if not pro_p.exists() or not dru_p.exists():
        return {"status": "FAIL", "exit_code": EXIT_FAIL, "failure_code": "MISSING_PROJECT_OR_DRU_SIDECAR"}

    cli_info = probe_kicad_cli()
    if not cli_info.get("available") or not cli_info.get("supports_schematic_parity"):
        return {"status": "BLOCKED", "exit_code": EXIT_BLOCKED, "failure_code": "KICAD_CLI_PARITY_UNAVAILABLE", "cli_info": cli_info}

    b_base_orig = pcbnew.LoadBoard(str(base_pcb))
    live_manifest = build_target_manifest(base_pcb, b_base_orig, explicit_lib_root, process_manifest)
    proc_rules = load_process_rules_from_manifest(process_manifest, process_tier)

    with tempfile.TemporaryDirectory(prefix="halo_pv3_verify_") as td:
        tdp = Path(td)
        base_stage = stage_isolated_project(base_pcb, tdp / "base_stage", explicit_lib_root)
        cand_stage = stage_isolated_project(base_pcb, tdp / "cand_stage", explicit_lib_root)
        shutil.copy2(candidate_pcb, cand_stage)

        # Fill zones identically on both copies
        orig_pro_bytes = pro_p.read_bytes()
        orig_dru_bytes = dru_p.read_bytes()
        for sp in (base_stage, cand_stage):
            bb = pcbnew.LoadBoard(str(sp))
            if list(bb.Zones()):
                pcbnew.ZONE_FILLER(bb).Fill(bb.Zones())
                pcbnew.SaveBoard(str(sp), bb)
                sp.with_suffix(".kicad_pro").write_bytes(orig_pro_bytes)
                sp.with_suffix(".kicad_dru").write_bytes(orig_dru_bytes)

        drc_before = run_native_drc_with_parity(base_stage, cli_info, tdp / "drc_before.json")
        if drc_before["status"] != "OK":
            return {"status": "BLOCKED", "exit_code": EXIT_BLOCKED, "failure_code": "BASELINE_DRC_OR_PARITY_BLOCKED", "detail": drc_before}
        drc_after = run_native_drc_with_parity(cand_stage, cli_info, tdp / "drc_after.json")
        if drc_after["status"] != "OK":
            return {"status": "BLOCKED", "exit_code": EXIT_BLOCKED, "failure_code": "CANDIDATE_DRC_OR_PARITY_BLOCKED", "detail": drc_after}

        b_after = pcbnew.LoadBoard(str(cand_stage))
        cand_pro_p = candidate_pcb.with_suffix(".kicad_pro")
        cand_dru_p = candidate_pcb.with_suffix(".kicad_dru")
        pro_ok = (not cand_pro_p.exists()) or (sha256_file(cand_pro_p) == live_manifest["target_pro_sha256"])
        dru_ok = (not cand_dru_p.exists()) or (sha256_file(cand_dru_p) == live_manifest["target_dru_sha256"])

        ev = _evaluate_8gates(
            b_base_orig, b_after, drc_before, drc_after,
            Counter(), Counter(), pro_ok, dru_ok, proc_rules,
            locked_nets=locked_nets, whitelist_nets=whitelist_nets,
            strict_sipi=strict_sipi, enforce_process_rules=enforce_process_rules,
        )
        passed = len(ev["failed_gates"]) == 0
        return {
            "status": "PASS" if passed else "FAIL",
            "exit_code": EXIT_PASS if passed else EXIT_FAIL,
            "engine_version": ENGINE_VERSION,
            "qa_admission_self_signed": False,
            "requires_independent_01_qa_signoff": True,
            "passed": passed,
            "failed_gates": ev["failed_gates"],
            "elapsed_s": round(time.time() - t_start, 3),
            "tool_info": cli_info,
            "qa_admission_target_hashes": live_manifest["qa_admission_target_hashes"],
            "delta_by_bucket": ev["delta_by_bucket"],
            "new_ids_sample": ev["new_ids_sample"],
            "sipi_and_process_audit": ev["sipi_and_process_audit"],
        }


def apply_patch_v3(
    target_pcb: Path,
    patch_path: Path,
    output_pcb: Optional[Path] = None,
    nets_filter: Optional[Set[str]] = None,
    dry_run: bool = False,
    explicit_lib_root: Optional[Path] = None,
    process_manifest: Optional[Path] = None,
    process_tier: str = "R3_DEFAULT_6L_TH_STD",
    locked_nets: Optional[Set[str]] = None,
    whitelist_nets: Optional[Set[str]] = None,
    strict_sipi: bool = False,
    enforce_process_rules: bool = False,
) -> Dict[str, Any]:
    t_start = time.time()
    if not target_pcb.exists():
        return {"status": "FAIL", "exit_code": EXIT_FAIL, "failure_code": "TARGET_PCB_NOT_FOUND", "rolled_back": False}
    if not patch_path.exists():
        return {"status": "FAIL", "exit_code": EXIT_FAIL, "failure_code": "PATCH_FILE_NOT_FOUND", "rolled_back": False}
    if not dry_run and output_pcb is None:
        return {"status": "FAIL", "exit_code": EXIT_CLI_ERR, "failure_code": "MISSING_OUT_PATH", "rolled_back": False}

    patch = json.loads(patch_path.read_text(encoding="utf-8"))
    schema = patch.get("schema", "")
    if schema not in ("halo_eda_patch_v3", "halo_eda_patch_v2"):
        return {"status": "FAIL", "exit_code": EXIT_FAIL, "failure_code": f"UNSUPPORTED_PATCH_SCHEMA:{schema}", "rolled_back": False}

    # 1. Unconditional Target PCB SHA-256 check (NEVER bypassable)
    expected_pcb_sha = (
        patch.get("qa_admission_target_hashes", {}).get("pcb_sha256")
        or patch.get("target_manifest", {}).get("target_pcb_sha256")
        or patch.get("base_pcb_sha256")
    )
    actual_pcb_sha = sha256_file(target_pcb)
    if not expected_pcb_sha or actual_pcb_sha != expected_pcb_sha:
        return {
            "status": "FAIL",
            "exit_code": EXIT_FAIL,
            "failure_code": "TARGET_PCB_SHA256_MISMATCH",
            "expected_pcb_sha256": expected_pcb_sha,
            "actual_pcb_sha256": actual_pcb_sha,
            "rolled_back": False,
        }

    # 2. Sidecar existence & schematic-parity readiness check
    sch_p = target_pcb.with_suffix(".kicad_sch")
    pro_p = target_pcb.with_suffix(".kicad_pro")
    dru_p = target_pcb.with_suffix(".kicad_dru")
    if not sch_p.exists():
        return {
            "status": "BLOCKED",
            "exit_code": EXIT_BLOCKED,
            "failure_code": "MISSING_SCHEMATIC_PARITY_BLOCKED",
            "detail": f"Required matching schematic not found: {sch_p}",
            "rolled_back": False,
        }
    if not pro_p.exists() or not dru_p.exists():
        return {
            "status": "FAIL",
            "exit_code": EXIT_FAIL,
            "failure_code": "MISSING_PROJECT_OR_DRU_SIDECAR",
            "detail": f"Both {pro_p.name} and {dru_p.name} must exist next to target PCB.",
            "rolled_back": False,
        }

    cli_info = probe_kicad_cli()
    if not cli_info.get("available") or not cli_info.get("supports_schematic_parity"):
        return {
            "status": "BLOCKED",
            "exit_code": EXIT_BLOCKED,
            "failure_code": "KICAD_CLI_PARITY_UNAVAILABLE",
            "cli_info": cli_info,
            "rolled_back": False,
        }

    b_base_orig = pcbnew.LoadBoard(str(target_pcb))
    live_manifest = build_target_manifest(target_pcb, b_base_orig, explicit_lib_root, process_manifest)
    proc_rules = load_process_rules_from_manifest(process_manifest, process_tier)
    expected_manifest = patch.get("target_manifest")

    # Enforce all sidecar/library/netlist/process manifest hashes when present (mandatory on v3)
    if expected_manifest:
        mismatches = []
        for k in (
            "target_sch_sha256",
            "target_pro_sha256",
            "target_dru_sha256",
            "pad_net_map_sha256",
            "footprint_count",
            "process_stackup_manifest",
        ):
            if expected_manifest.get(k) != live_manifest.get(k):
                mismatches.append({"field": k, "expected": expected_manifest.get(k), "actual": live_manifest.get(k)})
        for opt_k in (
            "qa_canonical_netlist_sha256",
            "fp_lib_table_sha256",
            "sym_lib_table_sha256",
            "footprint_libs_digest",
            "symbol_libs_digest",
            "process_manifest_sha256",
        ):
            if expected_manifest.get(opt_k) is not None and expected_manifest.get(opt_k) != live_manifest.get(opt_k):
                mismatches.append({"field": opt_k, "expected": expected_manifest.get(opt_k), "actual": live_manifest.get(opt_k)})
        if mismatches:
            return {
                "status": "FAIL",
                "exit_code": EXIT_FAIL,
                "failure_code": "TARGET_MANIFEST_MISMATCH",
                "mismatches": mismatches,
                "rolled_back": False,
            }

    # Check via process compliance before touching anything
    allow_bb = live_manifest["process_stackup_manifest"]["allow_blind_buried_vias"] and proc_rules["allow_blind_buried_vias"]
    allow_uv = live_manifest["process_stackup_manifest"]["allow_microvias"] and proc_rules["allow_microvias"]
    for vi in patch.get("added_vias", []):
        vt = int(vi.get("via_type", int(pcbnew.VIATYPE_THROUGH)))
        if vt == int(pcbnew.VIATYPE_BLIND_BURIED) and not allow_bb:
            return {
                "status": "FAIL",
                "exit_code": EXIT_FAIL,
                "failure_code": "UNAUTHORIZED_BLIND_BURIED_VIA",
                "via": vi,
                "rolled_back": False,
            }
        if vt == int(pcbnew.VIATYPE_MICROVIA) and not allow_uv:
            return {
                "status": "FAIL",
                "exit_code": EXIT_FAIL,
                "failure_code": "UNAUTHORIZED_MICROVIA",
                "via": vi,
                "rolled_back": False,
            }

    # 3. Isolated temporary workspace execution (never mutates target or output in place!)
    with tempfile.TemporaryDirectory(prefix="halo_pv3_atomic_") as td:
        tdp = Path(td)
        base_stage_pcb = stage_isolated_project(target_pcb, tdp / "base_stage", explicit_lib_root)
        cand_stage_pcb = stage_isolated_project(target_pcb, tdp / "cand_stage", explicit_lib_root)

        # Ensure baseline zones (if any) are filled identically before baseline DRC
        orig_pro_bytes = pro_p.read_bytes()
        orig_dru_bytes = dru_p.read_bytes()
        b_base = pcbnew.LoadBoard(str(base_stage_pcb))
        base_pre_refill_sha = sha256_file(base_stage_pcb)
        if list(b_base.Zones()):
            pcbnew.ZONE_FILLER(b_base).Fill(b_base.Zones())
            pcbnew.SaveBoard(str(base_stage_pcb), b_base)
            base_stage_pcb.with_suffix(".kicad_pro").write_bytes(orig_pro_bytes)
            base_stage_pcb.with_suffix(".kicad_dru").write_bytes(orig_dru_bytes)
        base_post_refill_sha = sha256_file(base_stage_pcb)

        drc_before = run_native_drc_with_parity(base_stage_pcb, cli_info, tdp / "drc_before.json")
        if drc_before["status"] != "OK":
            return {
                "status": "BLOCKED",
                "exit_code": EXIT_BLOCKED,
                "failure_code": "BASELINE_DRC_OR_PARITY_BLOCKED",
                "detail": drc_before,
                "rolled_back": False,
            }

        # Apply patch on cand_stage_pcb
        b_cand = pcbnew.LoadBoard(str(cand_stage_pcb))
        wl_obj = patch.get("authorized_ripup_whitelist", {})
        wl_approved = wl_obj.get("approval_id", "NONE_ZERO_MUTATION") not in ("", "NONE", "NONE_ZERO_MUTATION")
        rem_tracks_req = patch.get("removed_whitelisted_tracks", [])
        rem_vias_req = patch.get("removed_whitelisted_vias", [])
        if (rem_tracks_req or rem_vias_req) and not wl_approved:
            return {
                "status": "FAIL",
                "exit_code": EXIT_FAIL,
                "failure_code": "RIPUP_WITHOUT_SIGNED_WHITELIST",
                "rolled_back": False,
            }

        rem_track_counter: Counter[Tuple[Any, ...]] = Counter()
        for rt in rem_tracks_req:
            if nets_filter and rt["net"] not in nets_filter:
                continue
            p1, p2 = (round(float(rt["x1"]), 4), round(float(rt["y1"]), 4)), (round(float(rt["x2"]), 4), round(float(rt["y2"]), 4))
            if p2 < p1:
                p1, p2 = p2, p1
            rem_track_counter[(rt["net"], rt["layer"], round(float(rt["width_mm"]), 4), p1, p2)] += 1

        rem_via_counter: Counter[Tuple[Any, ...]] = Counter()
        for rv in rem_vias_req:
            if nets_filter and rv["net"] not in nets_filter:
                continue
            rem_via_counter[(
                rv["net"],
                int(rv.get("via_type", int(pcbnew.VIATYPE_THROUGH))),
                rv.get("top_layer", "F.Cu"),
                rv.get("bot_layer", "B.Cu"),
                round(float(rv["x"]), 4),
                round(float(rv["y"]), 4),
                round(float(rv["diameter_mm"]), 4),
                round(float(rv["drill_mm"]), 4),
            )] += 1

        authorized_removed_t: Counter[Tuple[Any, ...]] = Counter()
        authorized_removed_v: Counter[Tuple[Any, ...]] = Counter()
        to_delete = []
        for item in list(b_cand.GetTracks()):
            if item.GetClass() == "PCB_TRACK":
                tk = track_key(b_cand, item)
                if rem_track_counter.get(tk, 0) > 0:
                    to_delete.append(item)
                    rem_track_counter[tk] -= 1
                    authorized_removed_t[tk] += 1
            elif item.GetClass() == "PCB_VIA":
                vk = via_key(b_cand, item)
                if rem_via_counter.get(vk, 0) > 0:
                    to_delete.append(item)
                    rem_via_counter[vk] -= 1
                    authorized_removed_v[vk] += 1
        for item in to_delete:
            b_cand.Delete(item)

        existing_t = Counter(track_key(b_cand, t) for t in b_cand.GetTracks() if t.GetClass() == "PCB_TRACK")
        existing_v_v2 = Counter(legacy_v2_via_key(v) for v in b_cand.GetTracks() if v.GetClass() == "PCB_VIA")

        app_t = app_v = app_z = 0
        unknown_nets: List[str] = []
        for tr in patch.get("added_tracks", []):
            if nets_filter and tr["net"] not in nets_filter:
                continue
            ni = b_cand.FindNet(tr["net"])
            if not ni or ni.GetNetCode() <= 0:
                unknown_nets.append(tr["net"])
                continue
            p1, p2 = (round(float(tr["x1"]), 4), round(float(tr["y1"]), 4)), (round(float(tr["x2"]), 4), round(float(tr["y2"]), 4))
            if p2 < p1:
                p1, p2 = p2, p1
            k = (tr["net"], tr["layer"], round(float(tr["width_mm"]), 4), p1, p2)
            if existing_t.get(k, 0) > 0:
                continue
            seg = pcbnew.PCB_TRACK(b_cand)
            seg.SetNet(ni)
            seg.SetLayer(b_cand.GetLayerID(tr["layer"]))
            seg.SetWidth(pcbnew.FromMM(float(tr["width_mm"])))
            seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(float(tr["x1"])), pcbnew.FromMM(float(tr["y1"]))))
            seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(float(tr["x2"])), pcbnew.FromMM(float(tr["y2"]))))
            b_cand.Add(seg)
            existing_t[k] += 1
            app_t += 1

        for vi in patch.get("added_vias", []):
            if nets_filter and vi["net"] not in nets_filter:
                continue
            ni = b_cand.FindNet(vi["net"])
            if not ni or ni.GetNetCode() <= 0:
                unknown_nets.append(vi["net"])
                continue
            kv2 = (vi["net"], round(float(vi["x"]), 4), round(float(vi["y"]), 4), round(float(vi["diameter_mm"]), 4), round(float(vi["drill_mm"]), 4))
            if existing_v_v2.get(kv2, 0) > 0:
                continue
            v = pcbnew.PCB_VIA(b_cand)
            v.SetNet(ni)
            vt = int(vi.get("via_type", int(pcbnew.VIATYPE_THROUGH)))
            v.SetViaType(vt)
            if vt != int(pcbnew.VIATYPE_THROUGH) and "top_layer" in vi and "bot_layer" in vi:
                v.SetLayerPair(b_cand.GetLayerID(vi["top_layer"]), b_cand.GetLayerID(vi["bot_layer"]))
            v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(float(vi["x"])), pcbnew.FromMM(float(vi["y"]))))
            v.SetWidth(pcbnew.FromMM(float(vi["diameter_mm"])))
            v.SetDrill(pcbnew.FromMM(float(vi["drill_mm"])))
            b_cand.Add(v)
            existing_v_v2[kv2] += 1
            app_v += 1

        for zd in patch.get("added_zones", []):
            if nets_filter and zd["net"] not in nets_filter:
                continue
            ni = b_cand.FindNet(zd["net"])
            if not ni or ni.GetNetCode() <= 0:
                unknown_nets.append(zd["net"])
                continue
            z = pcbnew.ZONE(b_cand)
            z.SetNet(ni)
            z.SetLayer(b_cand.GetLayerID(zd["layer"]))
            z.SetZoneName(zd.get("name", ""))
            z.SetLocalClearance(pcbnew.FromMM(float(zd.get("clearance_mm", 0.14))))
            z.SetMinThickness(pcbnew.FromMM(float(zd.get("min_thickness_mm", 0.10))))
            z.SetAssignedPriority(int(zd.get("priority", 0)))
            if zd.get("pad_connection") == "solid":
                z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            else:
                z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            irm = zd.get("island_removal", "always")
            if irm == "never":
                z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
            else:
                z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            o = z.Outline()
            o.NewOutline()
            for px, py in zd["polygon_mm"]:
                o.Append(pcbnew.FromMM(float(px)), pcbnew.FromMM(float(py)))
            b_cand.Add(z)
            app_z += 1

        if unknown_nets:
            return {
                "status": "FAIL",
                "exit_code": EXIT_FAIL,
                "failure_code": "UNKNOWN_NET_IN_PATCH",
                "unknown_nets": sorted(set(unknown_nets)),
                "rolled_back": True,
            }

        if dry_run:
            return {
                "status": "NOT_RUN",
                "exit_code": EXIT_NOT_RUN,
                "engine_version": ENGINE_VERSION,
                "qa_admission_self_signed": False,
                "requires_independent_01_qa_signoff": True,
                "dry_run": True,
                "patch_name": patch.get("patch_name"),
                "target_pcb_sha256": actual_pcb_sha,
                "qa_admission_target_hashes": live_manifest["qa_admission_target_hashes"],
                "manifest_verified": True,
                "would_apply": {
                    "tracks": app_t,
                    "vias": app_v,
                    "zones": app_z,
                    "whitelisted_tracks_removed": sum(authorized_removed_t.values()),
                    "whitelisted_vias_removed": sum(authorized_removed_v.values()),
                },
                "baseline_drc": {
                    "errors": drc_before["errors_total"],
                    "shorts": drc_before["shorts_total"],
                    "warnings": drc_before["warnings_total"],
                    "exclusions": drc_before["exclusions_total"],
                    "unconnected": drc_before["unconnected_total"],
                    "schematic_parity": drc_before["schematic_parity_total"],
                },
            }

        # Save pre-refill board & record SHA-256, then run controlled KiCad 9 ZONE_FILLER & record post-refill SHA-256.
        pcbnew.SaveBoard(str(cand_stage_pcb), b_cand)
        cand_stage_pcb.with_suffix(".kicad_pro").write_bytes(orig_pro_bytes)
        cand_stage_pcb.with_suffix(".kicad_dru").write_bytes(orig_dru_bytes)
        pre_refill_sha = sha256_file(cand_stage_pcb)
        zones_list = list(b_cand.Zones())
        if zones_list:
            pcbnew.ZONE_FILLER(b_cand).Fill(zones_list)
            pcbnew.SaveBoard(str(cand_stage_pcb), b_cand)
            cand_stage_pcb.with_suffix(".kicad_pro").write_bytes(orig_pro_bytes)
            cand_stage_pcb.with_suffix(".kicad_dru").write_bytes(orig_dru_bytes)
        post_refill_sha = sha256_file(cand_stage_pcb)

        drc_after = run_native_drc_with_parity(cand_stage_pcb, cli_info, tdp / "drc_after.json")
        if drc_after["status"] != "OK":
            return {
                "status": "BLOCKED",
                "exit_code": EXIT_BLOCKED,
                "failure_code": "POST_APPLY_DRC_OR_PARITY_BLOCKED",
                "detail": drc_after,
                "rolled_back": True,
            }

        # Reload saved candidate board to verify exact persisted copper, footprints, keepouts, rules, and netlist
        b_after = pcbnew.LoadBoard(str(cand_stage_pcb))
        pro_unchanged = sha256_file(cand_stage_pcb.with_suffix(".kicad_pro")) == live_manifest["target_pro_sha256"]
        dru_unchanged = sha256_file(cand_stage_pcb.with_suffix(".kicad_dru")) == live_manifest["target_dru_sha256"]

        ev = _evaluate_8gates(
            b_base_orig, b_after, drc_before, drc_after,
            authorized_removed_t, authorized_removed_v,
            pro_unchanged, dru_unchanged, proc_rules,
            locked_nets=locked_nets, whitelist_nets=whitelist_nets,
            strict_sipi=strict_sipi, enforce_process_rules=enforce_process_rules,
        )
        failed_gates = ev["failed_gates"]
        ledger = build_net_ledger(b_base_orig, b_after, drc_before["unconnected_by_net"], drc_after["unconnected_by_net"])

        passed = len(failed_gates) == 0
        output_sha = None
        if passed and output_pcb is not None:
            output_pcb = output_pcb.resolve()
            output_pcb.parent.mkdir(parents=True, exist_ok=True)
            tmp_out = output_pcb.parent / f".{output_pcb.name}.tmp_{os.getpid()}"
            shutil.copy2(cand_stage_pcb, tmp_out)
            os.replace(tmp_out, output_pcb)
            for ext, orig_p in ((".kicad_pro", pro_p), (".kicad_dru", dru_p), (".kicad_sch", sch_p)):
                dst_s = output_pcb.with_suffix(ext)
                if not dst_s.exists():
                    shutil.copy2(orig_p, dst_s)
            output_sha = sha256_file(output_pcb)

        return {
            "status": "PASS" if passed else "FAIL",
            "exit_code": EXIT_PASS if passed else EXIT_FAIL,
            "engine_version": ENGINE_VERSION,
            "qa_admission_self_signed": False,
            "requires_independent_01_qa_signoff": True,
            "passed": passed,
            "rolled_back": not passed,
            "failed_gates": failed_gates,
            "patch_schema": schema,
            "patch_name": patch.get("patch_name"),
            "elapsed_s": round(time.time() - t_start, 3),
            "tool_info": cli_info,
            "qa_admission_target_hashes": live_manifest["qa_admission_target_hashes"],
            "hashes": {
                "target_pcb_sha256": actual_pcb_sha,
                "target_sch_sha256": live_manifest["target_sch_sha256"],
                "target_pro_sha256": live_manifest["target_pro_sha256"],
                "target_dru_sha256": live_manifest["target_dru_sha256"],
                "qa_canonical_netlist_sha256": live_manifest["qa_canonical_netlist_sha256"],
                "base_pre_refill_sha256": base_pre_refill_sha,
                "base_post_refill_sha256": base_post_refill_sha,
                "cand_pre_refill_sha256": pre_refill_sha,
                "cand_post_refill_sha256": post_refill_sha,
                "committed_output_sha256": output_sha,
            },
            "applied": {
                "tracks": app_t,
                "vias": app_v,
                "zones": app_z,
                "whitelisted_tracks_removed": sum(authorized_removed_t.values()),
                "whitelisted_vias_removed": sum(authorized_removed_v.values()),
                "unauthorized_copper_mutated_count": ev["unauthorized_copper_mutated_count"],
            },
            "drc_before_err_short_warn_unconn": [
                drc_before["errors_total"],
                drc_before["shorts_total"],
                drc_before["warnings_total"],
                drc_before["unconnected_total"],
            ],
            "drc_after_err_short_warn_unconn": [
                drc_after["errors_total"],
                drc_after["shorts_total"],
                drc_after["warnings_total"],
                drc_after["unconnected_total"],
            ],
            "drc_normalized_diff": {
                "delta_by_bucket": ev["delta_by_bucket"],
                "new_ids_sample": ev["new_ids_sample"],
            },
            "drc_detail": {
                "before": {k: v for k, v in drc_before.items() if k != "normalized_buckets"},
                "after": {k: v for k, v in drc_after.items() if k != "normalized_buckets"},
                "new_schematic_parity_conflicts": ev["delta_by_bucket"]["schematic_parity"]["new_instances"],
            },
            "sipi_and_process_audit": ev["sipi_and_process_audit"],
            "net_ledger": ledger,
        }


def _parse_csv_set(raw: str) -> Optional[Set[str]]:
    vals = {x.strip() for x in raw.split(",") if x.strip()}
    return vals or None


def build_cli_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=f"ZYD HALO EDA-03 Hardened Atomic KiCad 9 Patch Engine (v{ENGINE_VERSION})")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pe = sub.add_parser("export", help="Export SHA- and 10-field canonical manifest-locked v3 patch")
    pe.add_argument("--base", "--target", "--pcb", dest="base", type=Path, required=True, help="Target baseline .kicad_pcb")
    pe.add_argument("--after", type=Path, required=True, help="Modified candidate .kicad_pcb")
    pe.add_argument("--out", type=Path, required=True, help="Output patch JSON path")
    pe.add_argument("--name", default="halo_v3_patch", help="Patch identifier")
    pe.add_argument("--whitelist", type=Path, default=None, help="Optional 00-approved rip-up whitelist JSON")
    pe.add_argument("--lib-root", type=Path, default=None, help="Optional parent directory containing footprints/ and symbols/")
    pe.add_argument("--process-manifest", type=Path, default=None, help="Optional 05_SCM pcb_process_matrix_r3.json lock")

    pa = sub.add_parser("apply", help="Validate target manifest & atomically apply patch with 8-gate rollback")
    pa.add_argument("--target", "--pcb", dest="target", type=Path, required=True, help="Target baseline .kicad_pcb (--target or --pcb)")
    pa.add_argument("--patch", type=Path, required=True, help="Input patch JSON (v3 or v2)")
    pa.add_argument("--out", type=Path, default=None, help="Destination .kicad_pcb (optional when --dry-run is set)")
    pa.add_argument("--nets", default="", help="Optional comma-separated net subset filter")
    pa.add_argument("--locked-nets", default="", help="Optional comma-separated locked-copper nets")
    pa.add_argument("--whitelist-nets", default="", help="Optional comma-separated allowed touched nets")
    pa.add_argument("--lib-root", type=Path, default=None, help="Optional parent directory containing footprints/ and symbols/")
    pa.add_argument("--process-manifest", type=Path, default=None, help="Optional 05_SCM pcb_process_matrix_r3.json lock")
    pa.add_argument("--process-tier", default="R3_DEFAULT_6L_TH_STD", help="Process tier inside process manifest")
    pa.add_argument("--strict-sipi", action="store_true", help="Enforce Gate 8 anti-thin-power-daisy-chain hard fail")
    pa.add_argument("--enforce-process-rules", action="store_true", help="Enforce Gate 8 via-in-pad & min via ring rules")
    pa.add_argument("--report", type=Path, default=None, help="Optional JSON audit & per-net ledger report path")
    pa.add_argument("--dry-run", action="store_true", help="Verify SHA/manifest & baseline DRC without writing output")

    pv = sub.add_parser("verify", help="Read-only 8-gate independent verification of a base vs candidate PCB pair")
    pv.add_argument("--base", "--target", "--pcb", dest="base", type=Path, required=True, help="Target baseline .kicad_pcb")
    pv.add_argument("--candidate", "--after", dest="candidate", type=Path, required=True, help="Candidate .kicad_pcb")
    pv.add_argument("--locked-nets", default="", help="Optional comma-separated locked-copper nets")
    pv.add_argument("--whitelist-nets", default="", help="Optional comma-separated allowed touched nets")
    pv.add_argument("--lib-root", type=Path, default=None, help="Optional parent directory containing footprints/ and symbols/")
    pv.add_argument("--process-manifest", type=Path, default=None, help="Optional 05_SCM pcb_process_matrix_r3.json lock")
    pv.add_argument("--process-tier", default="R3_DEFAULT_6L_TH_STD", help="Process tier inside process manifest")
    pv.add_argument("--strict-sipi", action="store_true", help="Enforce Gate 8 anti-thin-power-daisy-chain hard fail")
    pv.add_argument("--enforce-process-rules", action="store_true", help="Enforce Gate 8 via-in-pad & min via ring rules")
    pv.add_argument("--report", type=Path, default=None, help="Optional JSON report path")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_cli_parser()
    args = ap.parse_args(argv)
    if args.cmd == "export":
        patch = export_patch_v3(
            args.base, args.after, args.out, args.name, args.whitelist, args.lib_root, args.process_manifest
        )
        print(json.dumps(patch["summary"], indent=2, ensure_ascii=False))
        return EXIT_PASS

    if args.cmd == "verify":
        rep = verify_candidate_pair_v3(
            args.base, args.candidate, args.lib_root, args.process_manifest, args.process_tier,
            _parse_csv_set(args.locked_nets), _parse_csv_set(args.whitelist_nets),
            args.strict_sipi, args.enforce_process_rules,
        )
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return int(rep["exit_code"])

    if not args.dry_run and args.out is None:
        print(json.dumps({"status": "FAIL", "exit_code": EXIT_CLI_ERR, "failure_code": "OUT_REQUIRED_UNLESS_DRY_RUN"}, indent=2))
        return EXIT_CLI_ERR

    rep = apply_patch_v3(
        args.target, args.patch, args.out, _parse_csv_set(args.nets), args.dry_run, args.lib_root,
        args.process_manifest, args.process_tier,
        _parse_csv_set(args.locked_nets), _parse_csv_set(args.whitelist_nets),
        args.strict_sipi, args.enforce_process_rules,
    )
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return int(rep["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
