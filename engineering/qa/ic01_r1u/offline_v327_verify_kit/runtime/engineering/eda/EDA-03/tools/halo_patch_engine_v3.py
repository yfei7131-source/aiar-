#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-C) — Cryptographically Anchored Atomic KiCad 9 Patch Engine (`halo_patch_engine_v3.py` v3.2.0).

IC01-R1-C Security Closure Release (closes V311-TRUST-01 & V311-CLI-02, preserving all v3.1.1 invariants):
  1. V311-TRUST-01 — INDEPENDENT Ed25519 CRYPTOGRAPHIC TRUST ROOT & REPLAY PROTECTION (`halo_trust_core.py`):
       - Verify-only Ed25519 public-key cryptography (ZERO private keys or signing functions in executor runtime).
       - Formal `apply` unconditionally verifies domain-separated Ed25519 signatures on `--target-manifest`,
         `--auth-manifest`, AND `--trusted-baseline` against the OS-protected production trust root
         (`/etc/zyd-halo/trust_root/master_trust_root.json`), with ZERO fallback to v3.1.1 unsigned JSON.
       - Production trust root cannot be overridden via CLI, env vars, repo configs, or patches; fails closed
         (`EXIT_BLOCKED=3`, `PRODUCTION_TRUST_ROOT_UNDEPLOYED`) when undeployed.
       - Strict `PRODUCTION` vs `--isolated-test-mode` separation (`TEST-ISOLATED-*` keys rejected in production;
         isolated test mode forbidden on formal repository paths).
       - Lock-protected persistent anti-replay nonce ledger (`AUTH_REPLAY_DETECTED`).
  2. V311-CLI-02 — UNIFIED MUTATION GOVERNANCE & MULTI-FILE ATOMIC TRANSACTIONS:
       - All commits execute through `AtomicMultiFileTransaction` (write-ahead journal + fsync + backup +
         mid-commit rollback + post-crash recovery + actual on-disk pre/post SHA-256 verification).
       - `freeze-manifest` explicitly marks output as unsigned draft (`UNSIGNED_DRAFT_REQUIRES_00_MASTER_ED25519_SIGNATURE`).
  3. Preserved v3.1.1 guarantees: 10+ field target binding, KiCad 9 SWIG-safe `board.Delete(item)`,
     normalized 6-bucket DRC + `--severity-exclusions` + `GATE4_PER_NET_UNCONNECTED_REGRESSION`,
     structural invariants (keepout, copper layers, `PCB_ARC`, copper zone delete ban, `008004`, outer pour),
     and `qa_admission_self_signed = false`.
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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pcbnew

_THIS_TOOLS_DIR = Path(__file__).resolve().parent
if str(_THIS_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_TOOLS_DIR))
import halo_trust_core as htc  # noqa: E402

ENGINE_VERSION = "3.2.7"
SUPPORTED_TARGET_MANIFEST_SCHEMAS = {"halo_target_manifest_v2"}
SUPPORTED_TARGET_MANIFEST_VERSIONS = {"2.0.0", "3.2.3", "3.2.4", "3.2.5", "3.2.6", "3.2.7"}
SUPPORTED_AUTH_MANIFEST_SCHEMAS = {"halo_master_authorization_v2"}
SUPPORTED_AUTH_MANIFEST_VERSIONS = {"2.1.0"}
SUPPORTED_TRUSTED_BASELINE_SCHEMAS = {"halo_master_trusted_baseline_v2"}
ALLOWED_RIPUP_OPERATIONS = {"ripup_track", "ripup_via", "ripup_arc"}
FORBIDDEN_APPROVAL_TOKENS = htc.FORBIDDEN_APPROVAL_TOKENS
ALLOWED_TRUSTED_ISSUERS = htc.ALLOWED_SIGNER_ROLES
APPROVAL_ID_RE = htc.APPROVAL_ID_RE
HEX64_RE = htc.HEX64_RE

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

REQUIRED_PROCESS_STACKUP_KEYS = (
    "copper_layers_count",
    "copper_layer_names",
    "allow_blind_buried_vias",
    "allow_microvias",
    "dru_min_clearance_mm",
    "dru_min_track_width_mm",
    "dru_min_hole_to_hole_mm",
    "dru_min_edge_clearance_mm",
    "dru_min_via_diameter_mm",
    "dru_min_hole_size_mm",
    "dru_min_annular_width_mm",
)


def is_valid_sha256(val: Any) -> bool:
    return isinstance(val, str) and bool(HEX64_RE.fullmatch(val.strip().lower()))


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


def arc_key(b: pcbnew.BOARD, a: Any) -> Tuple[Any, ...]:
    s, m, e = a.GetStart(), a.GetMid(), a.GetEnd()
    p1 = (round(pcbnew.ToMM(s.x), 4), round(pcbnew.ToMM(s.y), 4))
    pm = (round(pcbnew.ToMM(m.x), 4), round(pcbnew.ToMM(m.y), 4))
    p2 = (round(pcbnew.ToMM(e.x), 4), round(pcbnew.ToMM(e.y), 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (a.GetNetname(), b.GetLayerName(a.GetLayer()), round(pcbnew.ToMM(a.GetWidth()), 4), p1, pm, p2)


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


def _norm_track_dict(rt: Dict[str, Any]) -> Tuple[Any, ...]:
    p1 = (round(float(rt["x1"]), 4), round(float(rt["y1"]), 4))
    p2 = (round(float(rt["x2"]), 4), round(float(rt["y2"]), 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (str(rt["net"]), str(rt["layer"]), round(float(rt["width_mm"]), 4), p1, p2)


def _norm_via_dict(rv: Dict[str, Any]) -> Tuple[Any, ...]:
    return (
        str(rv["net"]),
        int(rv.get("via_type", int(pcbnew.VIATYPE_THROUGH))),
        str(rv.get("top_layer", "F.Cu")),
        str(rv.get("bot_layer", "B.Cu")),
        round(float(rv["x"]), 4),
        round(float(rv["y"]), 4),
        round(float(rv["diameter_mm"]), 4),
        round(float(rv["drill_mm"]), 4),
    )


def _norm_arc_dict(ra: Dict[str, Any]) -> Tuple[Any, ...]:
    p1 = (round(float(ra["x1"]), 4), round(float(ra["y1"]), 4))
    pm = (round(float(ra["xm"]), 4), round(float(ra["ym"]), 4))
    p2 = (round(float(ra["x2"]), 4), round(float(ra["y2"]), 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (str(ra["net"]), str(ra["layer"]), round(float(ra["width_mm"]), 4), p1, pm, p2)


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
    snapshot_version: str = "UNBOUND_LOCAL_SNAPSHOT",
    target_class: Optional[str] = None,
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

    domain = htc.classify_governed_path_domain(pcb_path)
    if target_class is None:
        eff_target_class = (
            htc.TARGET_CLASS_FORMAL_SNAP1
            if domain == "FORMAL_RELEASE_DOMAIN"
            else htc.TARGET_CLASS_CONTROLLED_TEST
        )
    else:
        if target_class not in htc.SUPPORTED_TARGET_CLASSES:
            raise ValueError(f"Unsupported target_class: {target_class}")
        if target_class == htc.TARGET_CLASS_CONTROLLED_TEST and domain != "NON_FORMAL_TEST_DOMAIN":
            raise PermissionError(
                f"TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION: {target_class} cannot target {domain} ({pcb_path})"
            )
        if target_class == htc.TARGET_CLASS_FORMAL_SNAP1 and domain != "FORMAL_RELEASE_DOMAIN":
            raise PermissionError(
                f"TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION: {target_class} cannot target {domain} ({pcb_path})"
            )
        eff_target_class = target_class

    _, fs_ci = htc.canonical_fs_path_key(pcb_path)
    target_path_binding = {
        "canonical_target_pcb_path_sha256": htc.canonical_fs_path_sha256(pcb_path),
        "canonical_target_sch_path_sha256": htc.canonical_fs_path_sha256(sch_p),
        "canonical_target_dir_sha256": htc.canonical_fs_path_sha256(pcb_dir),
        "fs_case_insensitive": fs_ci,
        "path_domain": domain,
    }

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
        "manifest_schema": "halo_target_manifest_v2",
        "manifest_version": "2.0.0",
        "target_class": eff_target_class,
        "snapshot_version": snapshot_version,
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
        "target_path_binding": target_path_binding,
        "process_stackup_manifest": extract_process_stackup_manifest(b, pro_p, dru_p),
        "qa_admission_target_hashes": qa_bundle_hashes,
    }


def validate_target_manifest_strict(
    manifest_obj: Any,
    live_manifest: Dict[str, Any],
    source_label: str,
    require_schema_version: bool = True,
    enforce_path_binding: Optional[bool] = None,
) -> Tuple[bool, Optional[str], List[Dict[str, Any]]]:
    """
    P0-01 / V3-DEF-02 / GAP-V322-M04-01 strict validator (`v3.2.3`):
    Rejects missing, empty, legacy-v1, version-mismatched, unknown-target_class, incomplete,
    invalid-hex-SHA, live-hash-mismatched, or path-binding-mismatched target manifests.
    NEVER skips validation under any condition.
    """
    if not isinstance(manifest_obj, dict) or len(manifest_obj) == 0:
        return False, f"MISSING_OR_EMPTY_{source_label}", [{"source": source_label, "detail": "Manifest must be a non-empty JSON object"}]

    eff = manifest_obj
    if "target_manifest" in manifest_obj and isinstance(manifest_obj["target_manifest"], dict) and "target_pcb_sha256" not in manifest_obj:
        eff = manifest_obj["target_manifest"]
        if len(eff) == 0:
            return False, f"MISSING_OR_EMPTY_{source_label}", [{"source": source_label, "detail": "Nested target_manifest is empty"}]

    check_path_binding = require_schema_version if enforce_path_binding is None else enforce_path_binding

    # 1. Schema, version, target_class & snapshot_version validation
    if require_schema_version:
        m_schema = eff.get("manifest_schema")
        m_ver = eff.get("manifest_version")
        if m_schema not in SUPPORTED_TARGET_MANIFEST_SCHEMAS:
            return False, "TARGET_MANIFEST_VERSION_MISMATCH", [
                {"source": source_label, "field": "manifest_schema", "expected": sorted(SUPPORTED_TARGET_MANIFEST_SCHEMAS), "actual": m_schema, "reason": "LEGACY_OR_UNSUPPORTED_SCHEMA_REJECTED"}
            ]
        if m_ver not in SUPPORTED_TARGET_MANIFEST_VERSIONS:
            return False, "TARGET_MANIFEST_VERSION_MISMATCH", [
                {"source": source_label, "field": "manifest_version", "expected": sorted(SUPPORTED_TARGET_MANIFEST_VERSIONS), "actual": m_ver, "reason": "LEGACY_OR_UNSUPPORTED_VERSION_REJECTED"}
            ]
        t_cls = eff.get("target_class")
        if t_cls not in htc.SUPPORTED_TARGET_CLASSES:
            return False, "UNKNOWN_OR_MISSING_TARGET_CLASS", [
                {"source": source_label, "field": "target_class", "expected": sorted(htc.SUPPORTED_TARGET_CLASSES), "actual": t_cls}
            ]
        snap_v = eff.get("snapshot_version")
        if not isinstance(snap_v, str) or not snap_v.strip():
            return False, "INCOMPLETE_TARGET_MANIFEST", [
                {"source": source_label, "field": "snapshot_version", "reason": "MISSING_OR_EMPTY"}
            ]
    elif "target_class" in eff and eff.get("target_class") not in htc.SUPPORTED_TARGET_CLASSES:
        return False, "UNKNOWN_OR_MISSING_TARGET_CLASS", [
            {"source": source_label, "field": "target_class", "expected": sorted(htc.SUPPORTED_TARGET_CLASSES), "actual": eff.get("target_class")}
        ]

    # 2. Mandatory core 64-hex SHA-256 fields (PCB, SCH, PRO, DRU, netlist, pad-net map, protected footprint libraries)
    mandatory_sha_fields = [
        "target_pcb_sha256",
        "target_sch_sha256",
        "target_pro_sha256",
        "target_dru_sha256",
        "pad_net_map_sha256",
        "qa_canonical_netlist_sha256",
        "fp_lib_table_sha256",
        "footprint_libs_digest",
    ]
    for sym_f in ("sym_lib_table_sha256", "symbol_libs_digest"):
        if live_manifest.get(sym_f) is not None or sym_f in eff:
            mandatory_sha_fields.append(sym_f)
    if live_manifest.get("process_manifest_sha256") is not None or eff.get("process_manifest_sha256") is not None:
        mandatory_sha_fields.append("process_manifest_sha256")

    missing_or_invalid: List[Dict[str, Any]] = []
    for f in mandatory_sha_fields:
        if f not in eff or eff.get(f) is None:
            missing_or_invalid.append({"source": source_label, "field": f, "reason": "MISSING_OR_NULL"})
        elif not is_valid_sha256(eff.get(f)):
            missing_or_invalid.append({"source": source_label, "field": f, "reason": "INVALID_SHA256_FORMAT", "actual": eff.get(f)})

    if require_schema_version:
        tpb = eff.get("target_path_binding")
        if not isinstance(tpb, dict) or len(tpb) == 0:
            missing_or_invalid.append({"source": source_label, "field": "target_path_binding", "reason": "MISSING_OR_EMPTY"})
        else:
            for pbf in ("canonical_target_pcb_path_sha256", "canonical_target_sch_path_sha256", "canonical_target_dir_sha256"):
                if pbf not in tpb or tpb.get(pbf) is None:
                    missing_or_invalid.append({"source": source_label, "field": f"target_path_binding.{pbf}", "reason": "MISSING_OR_NULL"})
                elif not is_valid_sha256(tpb.get(pbf)):
                    missing_or_invalid.append({"source": source_label, "field": f"target_path_binding.{pbf}", "reason": "INVALID_SHA256_FORMAT"})
            if tpb.get("path_domain") not in ("NON_FORMAL_TEST_DOMAIN", "FORMAL_RELEASE_DOMAIN"):
                missing_or_invalid.append({"source": source_label, "field": "target_path_binding.path_domain", "reason": "INVALID_OR_MISSING_DOMAIN"})

    # 3. Mandatory structural fields: footprint_count & complete process_stackup_manifest
    fp_cnt = eff.get("footprint_count")
    if not isinstance(fp_cnt, int) or isinstance(fp_cnt, bool) or fp_cnt <= 0:
        missing_or_invalid.append({"source": source_label, "field": "footprint_count", "reason": "INVALID_OR_MISSING_INT", "actual": fp_cnt})

    psm = eff.get("process_stackup_manifest")
    if not isinstance(psm, dict) or len(psm) == 0:
        missing_or_invalid.append({"source": source_label, "field": "process_stackup_manifest", "reason": "MISSING_OR_EMPTY"})
    else:
        for pk in REQUIRED_PROCESS_STACKUP_KEYS:
            if pk not in psm or psm.get(pk) is None:
                missing_or_invalid.append({"source": source_label, "field": f"process_stackup_manifest.{pk}", "reason": "MISSING_OR_NULL"})

    # 4. Mandatory `qa_admission_target_hashes` block consistency
    qah = eff.get("qa_admission_target_hashes")
    if not isinstance(qah, dict) or len(qah) == 0:
        missing_or_invalid.append({"source": source_label, "field": "qa_admission_target_hashes", "reason": "MISSING_OR_EMPTY"})
    else:
        qah_pairs = [
            ("pcb_sha256", "target_pcb_sha256"),
            ("sch_sha256", "target_sch_sha256"),
            ("netlist_sha256", "qa_canonical_netlist_sha256"),
            ("dru_sha256", "target_dru_sha256"),
            ("pro_sha256", "target_pro_sha256"),
            ("fp_lib_table_sha256", "fp_lib_table_sha256"),
            ("footprints_tree_sha256", "footprint_libs_digest"),
        ]
        if "sym_lib_table_sha256" in mandatory_sha_fields:
            qah_pairs.append(("sym_lib_table_sha256", "sym_lib_table_sha256"))
        if "symbol_libs_digest" in mandatory_sha_fields:
            qah_pairs.append(("symbols_tree_sha256", "symbol_libs_digest"))
        if "process_manifest_sha256" in mandatory_sha_fields:
            qah_pairs.append(("process_manifest_sha256", "process_manifest_sha256"))
        for qk, mk in qah_pairs:
            qv = qah.get(qk)
            if not is_valid_sha256(qv):
                missing_or_invalid.append({"source": source_label, "field": f"qa_admission_target_hashes.{qk}", "reason": "INVALID_OR_MISSING_SHA256"})
            elif is_valid_sha256(eff.get(mk)) and qv.lower() != str(eff.get(mk)).lower():
                missing_or_invalid.append({"source": source_label, "field": f"qa_admission_target_hashes.{qk}", "reason": "INTERNAL_SPLIT_BRAIN_MISMATCH"})

    if missing_or_invalid:
        has_bad_sha = any("INVALID_SHA256" in x.get("reason", "") or "INVALID_OR_MISSING_SHA256" in x.get("reason", "") for x in missing_or_invalid)
        code = "INVALID_TARGET_MANIFEST_SHA" if has_bad_sha else "INCOMPLETE_TARGET_MANIFEST"
        return False, code, missing_or_invalid

    # 5. Live byte comparison against actual target PCB / SCH / PRO / DRU / netlist / protected libs / rules
    mismatches: List[Dict[str, Any]] = []
    if str(eff["target_pcb_sha256"]).lower() != str(live_manifest["target_pcb_sha256"]).lower():
        return False, "TARGET_PCB_SHA256_MISMATCH", [
            {"source": source_label, "field": "target_pcb_sha256", "expected": eff["target_pcb_sha256"], "actual": live_manifest["target_pcb_sha256"]}
        ]

    for f in mandatory_sha_fields:
        if f == "target_pcb_sha256":
            continue
        live_v = live_manifest.get(f)
        if live_v is None or str(eff[f]).lower() != str(live_v).lower():
            mismatches.append({"source": source_label, "field": f, "expected": eff[f], "actual": live_v})

    if eff["footprint_count"] != live_manifest["footprint_count"]:
        mismatches.append({"source": source_label, "field": "footprint_count", "expected": eff["footprint_count"], "actual": live_manifest["footprint_count"]})
    if eff["process_stackup_manifest"] != live_manifest["process_stackup_manifest"]:
        mismatches.append({"source": source_label, "field": "process_stackup_manifest", "expected": eff["process_stackup_manifest"], "actual": live_manifest["process_stackup_manifest"]})

    if mismatches:
        return False, "TARGET_MANIFEST_MISMATCH", mismatches

    # 6. Canonical target path hash & domain mutual-exclusion check against live target
    if check_path_binding:
        tpb = eff["target_path_binding"]
        live_tpb = live_manifest.get("target_path_binding") or {}
        t_cls = eff["target_class"]
        expected_dom = "FORMAL_RELEASE_DOMAIN" if t_cls == htc.TARGET_CLASS_FORMAL_SNAP1 else "NON_FORMAL_TEST_DOMAIN"
        if tpb.get("path_domain") != expected_dom or live_tpb.get("path_domain") != expected_dom:
            return False, "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION", [
                {"source": source_label, "target_class": t_cls, "manifest_domain": tpb.get("path_domain"), "live_domain": live_tpb.get("path_domain")}
            ]
        for pbf in ("canonical_target_pcb_path_sha256", "canonical_target_sch_path_sha256", "canonical_target_dir_sha256"):
            if str(tpb[pbf]).lower() != str(live_tpb.get(pbf) or "").lower():
                return False, "TARGET_PATH_HASH_BINDING_MISMATCH", [
                    {"source": source_label, "field": f"target_path_binding.{pbf}", "expected": tpb[pbf], "actual": live_tpb.get(pbf)}
                ]

    return True, None, []


def _parse_iso_utc(ts: Any) -> Optional[datetime]:
    if not isinstance(ts, str) or not ts.strip():
        return None
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            return None
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def verify_signed_patch_authorization(
    auth_manifest_path: Optional[Path],
    trusted_baseline_path: Optional[Path],
    target_manifest_path: Optional[Path],
    patch_path: Optional[Path],
    live_manifest: Dict[str, Any],
    b_live: pcbnew.BOARD,
    req_tracks: List[Dict[str, Any]],
    req_vias: List[Dict[str, Any]],
    req_arcs: List[Dict[str, Any]],
    external_target_manifest: Dict[str, Any],
    trust_root: htc.TrustRootContext,
    replay_ledger_path: Optional[Path] = None,
    base_operation: str = "apply_patch",
    target_pcb_path: Optional[Path] = None,
    output_pcb_path: Optional[Path] = None,
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    V311-TRUST-01 / P0-02 / IC01-R1-G cryptographic authorization verifier (`v3.2.3`):
      - NEVER trusts patch-internal `approval_id` or unsigned JSON strings.
      - Verifies Ed25519 signatures on `--trusted-baseline` and `--auth-manifest` against
        pinned `trust_root`, signed `target_class` & `approval_namespace`, canonical path hashes,
        independent QA platform/formal credentials (for `FORMAL_SNAP1`), and continuous `ReplayLedger`.
      - When legacy copper removal is requested, validates `allowed_nets`, live KiCad UUID
        `object_id` + canonical geometry 1-to-1 matching, and removal caps.
    """
    required_ops: Set[str] = {base_operation}
    if req_tracks:
        required_ops.add("ripup_track")
    if req_vias:
        required_ops.add("ripup_via")
    if req_arcs:
        required_ops.add("ripup_arc")

    req_uuids_hint = {
        str(x.get("object_id")).strip()
        for x in (req_tracks + req_vias + req_arcs)
        if isinstance(x, dict) and x.get("object_id")
    }

    live_hashes = {
        "pcb_sha256": live_manifest["target_pcb_sha256"],
        "sch_sha256": live_manifest["target_sch_sha256"],
        "pro_sha256": live_manifest["target_pro_sha256"],
        "dru_sha256": live_manifest["target_dru_sha256"],
        "netlist_sha256": live_manifest["qa_canonical_netlist_sha256"],
        "fp_lib_table_sha256": live_manifest.get("fp_lib_table_sha256"),
        "footprints_tree_sha256": live_manifest.get("footprint_libs_digest"),
    }
    ok_bundle, err_bundle, b_info = htc.verify_signed_authorization_bundle(
        auth_manifest_path=auth_manifest_path,
        trusted_baseline_path=trusted_baseline_path,
        target_manifest_path=target_manifest_path,
        target_manifest_obj=external_target_manifest,
        trust_root=trust_root,
        required_operations=required_ops,
        live_target_hashes=live_hashes,
        patch_path=patch_path,
        replay_ledger_path=replay_ledger_path,
        target_pcb_path=target_pcb_path,
        output_paths=[output_pcb_path] if output_pcb_path is not None else [],
        platform_admission_path=platform_admission_path,
        formal_target_clearance_path=formal_target_clearance_path,
        requested_cleanup_uuids=req_uuids_hint if req_uuids_hint else None,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root,
        replay_checkpoint_path=replay_checkpoint_path,
    )
    if not ok_bundle:
        return False, err_bundle, b_info

    auth = b_info["auth_obj"]
    approved_track_uuids: List[str] = []
    approved_via_uuids: List[str] = []
    approved_arc_uuids: List[str] = []
    allowed_nets_list = auth.get("allowed_nets")
    allowed_nets_set: Optional[Set[str]] = set(allowed_nets_list) if isinstance(allowed_nets_list, list) and allowed_nets_list else None

    if req_tracks or req_vias or req_arcs:
        auth_objs = auth.get("authorized_objects")
        if allowed_nets_set is None:
            return False, "AUTH_INVALID_ALLOWED_NETS", {"allowed_nets": allowed_nets_list}
        if not isinstance(auth_objs, list) or not auth_objs:
            return False, "AUTH_EMPTY_AUTHORIZED_OBJECTS", {}

        # Build live UUID -> canonical geometry index on target board
        live_track_by_uuid: Dict[str, Tuple[Any, ...]] = {}
        live_via_by_uuid: Dict[str, Tuple[Any, ...]] = {}
        live_arc_by_uuid: Dict[str, Tuple[Any, ...]] = {}
        for item in b_live.GetTracks():
            uid = item.m_Uuid.AsString()
            cls = item.GetClass()
            if cls == "PCB_TRACK":
                live_track_by_uuid[uid] = track_key(b_live, item)
            elif cls == "PCB_VIA":
                live_via_by_uuid[uid] = via_key(b_live, item)
            elif cls == "PCB_ARC":
                live_arc_by_uuid[uid] = arc_key(b_live, item)

        auth_track_slots: Dict[Tuple[Any, ...], List[str]] = defaultdict(list)
        auth_via_slots: Dict[Tuple[Any, ...], List[str]] = defaultdict(list)
        auth_arc_slots: Dict[Tuple[Any, ...], List[str]] = defaultdict(list)
        seen_uids: Set[str] = set()

        for obj in auth_objs:
            if not isinstance(obj, dict):
                return False, "AUTH_MALFORMED_OBJECT_ENTRY", {"entry": obj}
            otype = obj.get("object_type")
            oid = str(obj.get("object_id") or "").strip()
            net = str(obj.get("net") or "")
            if not oid:
                return False, "AUTH_OBJECT_MISSING_ID", {"entry": obj}
            if oid in seen_uids:
                return False, "AUTH_DUPLICATE_OBJECT_ID", {"object_id": oid}
            seen_uids.add(oid)
            if net not in allowed_nets_set:
                return False, "AUTH_OBJECT_NET_OUT_OF_SCOPE", {"object_id": oid, "net": net, "allowed_nets": sorted(allowed_nets_set)}
            try:
                if otype == "PCB_TRACK":
                    tk = _norm_track_dict(obj)
                    if oid not in live_track_by_uuid or live_track_by_uuid[oid] != tk:
                        return False, "AUTH_OBJECT_ID_OR_GEOMETRY_MISMATCH", {"object_id": oid, "expected_key": list(tk), "live_key": list(live_track_by_uuid.get(oid, ()))}
                    auth_track_slots[tk].append(oid)
                elif otype == "PCB_VIA":
                    vk = _norm_via_dict(obj)
                    if oid not in live_via_by_uuid or live_via_by_uuid[oid] != vk:
                        return False, "AUTH_OBJECT_ID_OR_GEOMETRY_MISMATCH", {"object_id": oid, "expected_key": list(vk), "live_key": list(live_via_by_uuid.get(oid, ()))}
                    auth_via_slots[vk].append(oid)
                elif otype == "PCB_ARC":
                    ak = _norm_arc_dict(obj)
                    if oid not in live_arc_by_uuid or live_arc_by_uuid[oid] != ak:
                        return False, "AUTH_OBJECT_ID_OR_GEOMETRY_MISMATCH", {"object_id": oid, "expected_key": list(ak), "live_key": list(live_arc_by_uuid.get(oid, ()))}
                    auth_arc_slots[ak].append(oid)
                else:
                    return False, "AUTH_UNSUPPORTED_OBJECT_TYPE", {"object_type": otype}
            except (KeyError, TypeError, ValueError) as exc:
                return False, "AUTH_MALFORMED_OBJECT_GEOMETRY", {"object_id": oid, "error": str(exc)}

        for rt in req_tracks:
            net = str(rt.get("net") or "")
            if net not in allowed_nets_set:
                return False, "AUTH_NET_OUT_OF_SCOPE", {"requested_net": net, "allowed_nets": sorted(allowed_nets_set)}
            tk = _norm_track_dict(rt)
            req_oid = str(rt.get("object_id") or "").strip()
            avail = auth_track_slots.get(tk, [])
            if not avail:
                return False, "AUTH_OBJECT_MISMATCH", {"object_type": "PCB_TRACK", "requested": rt}
            if req_oid:
                if req_oid not in avail:
                    return False, "AUTH_OBJECT_ID_MISMATCH", {"requested_object_id": req_oid, "authorized_ids_for_geom": avail}
                avail.remove(req_oid)
                approved_track_uuids.append(req_oid)
            else:
                approved_track_uuids.append(avail.pop(0))

        for rv in req_vias:
            net = str(rv.get("net") or "")
            if net not in allowed_nets_set:
                return False, "AUTH_NET_OUT_OF_SCOPE", {"requested_net": net, "allowed_nets": sorted(allowed_nets_set)}
            vk = _norm_via_dict(rv)
            req_oid = str(rv.get("object_id") or "").strip()
            avail = auth_via_slots.get(vk, [])
            if not avail:
                return False, "AUTH_OBJECT_MISMATCH", {"object_type": "PCB_VIA", "requested": rv}
            if req_oid:
                if req_oid not in avail:
                    return False, "AUTH_OBJECT_ID_MISMATCH", {"requested_object_id": req_oid, "authorized_ids_for_geom": avail}
                avail.remove(req_oid)
                approved_via_uuids.append(req_oid)
            else:
                approved_via_uuids.append(avail.pop(0))

        for ra in req_arcs:
            net = str(ra.get("net") or "")
            if net not in allowed_nets_set:
                return False, "AUTH_NET_OUT_OF_SCOPE", {"requested_net": net, "allowed_nets": sorted(allowed_nets_set)}
            ak = _norm_arc_dict(ra)
            req_oid = str(ra.get("object_id") or "").strip()
            avail = auth_arc_slots.get(ak, [])
            if not avail:
                return False, "AUTH_OBJECT_MISMATCH", {"object_type": "PCB_ARC", "requested": ra}
            if req_oid:
                if req_oid not in avail:
                    return False, "AUTH_OBJECT_ID_MISMATCH", {"requested_object_id": req_oid, "authorized_ids_for_geom": avail}
                avail.remove(req_oid)
                approved_arc_uuids.append(req_oid)
            else:
                approved_arc_uuids.append(avail.pop(0))

        if "max_removed_tracks" in auth and len(approved_track_uuids) > int(auth["max_removed_tracks"]):
            return False, "AUTH_REMOVAL_CAP_EXCEEDED", {"type": "tracks", "count": len(approved_track_uuids), "cap": auth["max_removed_tracks"]}
        if "max_removed_vias" in auth and len(approved_via_uuids) > int(auth["max_removed_vias"]):
            return False, "AUTH_REMOVAL_CAP_EXCEEDED", {"type": "vias", "count": len(approved_via_uuids), "cap": auth["max_removed_vias"]}
        if "max_removed_arcs" in auth and len(approved_arc_uuids) > int(auth["max_removed_arcs"]):
            return False, "AUTH_REMOVAL_CAP_EXCEEDED", {"type": "arcs", "count": len(approved_arc_uuids), "cap": auth["max_removed_arcs"]}

    if b_info.get("target_class") == htc.TARGET_CLASS_FORMAL_SNAP1 and formal_target_clearance_path is not None:
        all_req_u = set(approved_track_uuids) | set(approved_via_uuids) | set(approved_arc_uuids)
        if all_req_u:
            fc_doc = json.loads(formal_target_clearance_path.read_text(encoding="utf-8"))
            cleared_u = {str(u) for u in (fc_doc.get("approved_cleanup_uuids") or []) if isinstance(u, str)}
            if not all_req_u.issubset(cleared_u):
                return False, "FORMAL_CLEARANCE_CLEANUP_UUID_NOT_CLEARED", {"missing_uuids": sorted(all_req_u - cleared_u)}

    return True, None, {
        "approval_id": b_info["approval_id"],
        "approval_namespace": b_info["approval_namespace"],
        "target_class": b_info["target_class"],
        "target_class_verified": True,
        "admission_stage": b_info["admission_stage"],
        "nonce": b_info["nonce"],
        "approved_by": b_info["approved_by"],
        "snapshot_version": b_info["snapshot_version"],
        "expires_utc": b_info["expires_utc"],
        "auth_manifest_sha256": b_info["auth_manifest_sha256"],
        "trusted_baseline_sha256": b_info["trusted_baseline_sha256"],
        "target_manifest_sha256": b_info["target_manifest_sha256"],
        "qa_trust_root_sha256": b_info.get("qa_trust_root_sha256"),
        "executor_code_bundle_sha256": b_info.get("executor_code_bundle_sha256"),
        "dependency_fingerprint_sha256": b_info.get("dependency_fingerprint_sha256"),
        "platform_capability_admission_sha256": b_info.get("platform_capability_admission_sha256"),
        "formal_target_clearance_sha256": b_info.get("formal_target_clearance_sha256"),
        "allowed_operations": b_info["allowed_operations"],
        "allowed_nets": sorted(allowed_nets_set) if allowed_nets_set else [],
        "auth_signature_meta": b_info["auth_signature_meta"],
        "trusted_baseline_signature_meta": b_info["trusted_baseline_signature_meta"],
        "replay_ledger_path": b_info["replay_ledger_path"],
        "replay_checkpoint_path": b_info.get("replay_checkpoint_path"),
        "replay_ledger_sequence_number": b_info.get("replay_ledger_sequence_number"),
        "replay_checkpoint_sha256": b_info.get("replay_checkpoint_sha256"),
        "approved_track_uuids": approved_track_uuids,
        "approved_via_uuids": approved_via_uuids,
        "approved_arc_uuids": approved_arc_uuids,
    }


def verify_external_ripup_authorization(*args: Any, **kwargs: Any) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """Backward-compatible alias requiring `trust_root` (v3.1.1 unsigned fallback removed)."""
    if "trust_root" not in kwargs or kwargs["trust_root"] is None:
        return False, "MISSING_CRYPTOGRAPHIC_TRUST_ROOT", {"detail": "v3.2.0 strictly requires a verified TrustRootContext."}
    return verify_signed_patch_authorization(*args, **kwargs)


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
    stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"tracks": 0, "arcs": 0, "copper_mm": 0.0, "vias": 0, "zones": 0})
    for t in b.GetTracks():
        n = t.GetNetname()
        if not n:
            continue
        cls = t.GetClass()
        if cls == "PCB_TRACK":
            stats[n]["tracks"] += 1
            stats[n]["copper_mm"] += pcbnew.ToMM(t.GetLength())
        elif cls == "PCB_ARC":
            stats[n]["arcs"] += 1
            stats[n]["copper_mm"] += pcbnew.ToMM(t.GetLength())
        elif cls == "PCB_VIA":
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
    empty = {"tracks": 0, "arcs": 0, "copper_mm": 0.0, "vias": 0, "zones": 0}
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
                "arcs_before": c0["arcs"],
                "arcs_after": c1["arcs"],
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
    forbidden_008004 = []
    for fp in b_cand.GetFootprints():
        hay = f"{fp.GetFPIDAsString()} {fp.GetValue()}".lower()
        if "008004" in hay:
            forbidden_008004.append({"ref": fp.GetReference(), "fp": fp.GetFPIDAsString(), "value": fp.GetValue()})

    # Check blind outer F.Cu/B.Cu full pours (>50% board area)
    bb = b_cand.GetBoardEdgesBoundingBox()
    board_area_mm2 = max(1.0, pcbnew.ToMM(bb.GetWidth()) * pcbnew.ToMM(bb.GetHeight()))
    outer_full_pour_zones = []
    for z in b_cand.Zones():
        if z.GetIsRuleArea():
            continue
        lay = b_cand.GetLayerName(z.GetLayer())
        if lay not in ("F.Cu", "B.Cu"):
            continue
        ol = z.Outline().Outline(0)
        pts = [(pcbnew.ToMM(ol.CPoint(i).x), pcbnew.ToMM(ol.CPoint(i).y)) for i in range(ol.PointCount())]
        if pts:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            area = (max(xs) - min(xs)) * (max(ys) - min(ys))
            if area > 0.50 * board_area_mm2:
                outer_full_pour_zones.append({"name": z.GetZoneName(), "net": z.GetNetname(), "layer": lay, "bbox_area_mm2": round(area, 2)})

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

    smd_pad_boxes = []
    for fp in b_cand.GetFootprints():
        ref = fp.GetReference()
        for pad in fp.Pads():
            if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            bb_p = pad.GetBoundingBox()
            smd_pad_boxes.append((
                ref, pad.GetNumber(),
                pcbnew.ToMM(bb_p.GetLeft()), pcbnew.ToMM(bb_p.GetTop()),
                pcbnew.ToMM(bb_p.GetRight()), pcbnew.ToMM(bb_p.GetBottom()),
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
                added_vias_in_smd_pad.append({"net": net, "x": vx, "y": vy, "drill_mm": vdrill, "smd_pad": f"{ref}.{pnum}"})
                break

    return {
        "process_tier_id": process_rules.get("tier_id"),
        "via_in_pad_allowed": bool(process_rules.get("via_in_pad_allowed", False)),
        "forbidden_008004_hits": forbidden_008004,
        "blind_outer_full_pour_zones": outer_full_pour_zones,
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
    authorized_removed_a: Counter[Tuple[Any, ...]],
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
    a0_orig = Counter(arc_key(b_base_orig, a) for a in b_base_orig.GetTracks() if a.GetClass() == "PCB_ARC")
    t1_after = Counter(track_key(b_after, t) for t in b_after.GetTracks() if t.GetClass() == "PCB_TRACK")
    v1_after = Counter(via_key(b_after, v) for v in b_after.GetTracks() if v.GetClass() == "PCB_VIA")
    a1_after = Counter(arc_key(b_after, a) for a in b_after.GetTracks() if a.GetClass() == "PCB_ARC")

    z0_cu = copper_zone_counter(b_base_orig)
    z1_cu = copper_zone_counter(b_after)
    z0_ko = keepout_zone_counter(b_base_orig)
    z1_ko = keepout_zone_counter(b_after)

    added_tracks = t1_after - t0_orig
    added_vias = v1_after - v0_orig
    added_arcs = a1_after - a0_orig
    unauth_tracks = (t0_orig - t1_after) - authorized_removed_t
    unauth_vias = (v0_orig - v1_after) - authorized_removed_v
    unauth_arcs = (a0_orig - a1_after) - authorized_removed_a
    removed_cu_zones = z0_cu - z1_cu
    unauth_mutated_count = (
        sum(unauth_tracks.values())
        + sum(unauth_vias.values())
        + sum(unauth_arcs.values())
        + sum(removed_cu_zones.values())
    )

    nets_added_cu = sorted({k[0] for k in added_tracks} | {k[0] for k in added_vias} | {k[0] for k in added_arcs})
    nets_removed_cu = sorted({k[0] for k in (t0_orig - t1_after)} | {k[0] for k in (v0_orig - v1_after)} | {k[0] for k in (a0_orig - a1_after)})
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

    # Copper layer enablement immutability check
    cu_layers_before = [b_base_orig.GetLayerName(i) for i in range(pcbnew.PCB_LAYER_ID_COUNT) if b_base_orig.IsLayerEnabled(i) and pcbnew.IsCopperLayer(i)]
    cu_layers_after = [b_after.GetLayerName(i) for i in range(pcbnew.PCB_LAYER_ID_COUNT) if b_after.IsLayerEnabled(i) and pcbnew.IsCopperLayer(i)]
    copper_layers_changed = cu_layers_before != cu_layers_after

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

    # V3-DEF-03: Per-net unconnected regression detection (prevents masking signal regressions via unrelated closures!)
    u0_by_net = drc_before.get("unconnected_by_net", {})
    u1_by_net = drc_after.get("unconnected_by_net", {})
    per_net_unconn_regressed = {
        net: {"before": u0_by_net.get(net, 0), "after": cnt_after}
        for net, cnt_after in sorted(u1_by_net.items())
        if cnt_after > u0_by_net.get(net, 0)
    }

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
    if per_net_unconn_regressed:
        failed_gates.append(f"GATE4_PER_NET_UNCONNECTED_REGRESSION:{sorted(per_net_unconn_regressed.keys())}")
    if unauth_mutated_count > 0 or out_of_whitelist_nets or locked_net_violations:
        failed_gates.append(
            f"GATE5_UNAUTHORIZED_COPPER_MUTATION:mut={unauth_mutated_count},out_wl={out_of_whitelist_nets},locked={locked_net_violations}"
        )
    if fp_changed or keepout_changed or copper_layers_changed or not pro_unchanged or not dru_unchanged:
        failed_gates.append(
            f"GATE6_RULES_FOOTPRINTS_KEEPOUTS_OR_LAYERS_CHANGED:fp={fp_changed},keepout={keepout_changed},cu_layers={copper_layers_changed},pro={not pro_unchanged},dru={not dru_unchanged}"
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
    if strict_sipi and sipi_proc["blind_outer_full_pour_zones"]:
        failed_gates.append(f"GATE8_BLIND_OUTER_FULL_POUR:{len(sipi_proc['blind_outer_full_pour_zones'])}")
    if enforce_process_rules:
        if not sipi_proc["via_in_pad_allowed"] and sipi_proc["added_vias_in_smd_pad"]:
            failed_gates.append(f"GATE8_NEW_VIA_IN_PAD_FORBIDDEN:{len(sipi_proc['added_vias_in_smd_pad'])}")
        if sipi_proc["added_vias_below_process_min"]:
            failed_gates.append(f"GATE8_VIA_BELOW_PROCESS_MIN:{len(sipi_proc['added_vias_below_process_min'])}")

    return {
        "failed_gates": failed_gates,
        "delta_by_bucket": delta_by_bucket,
        "new_ids_sample": new_ids_by_bucket,
        "per_net_unconnected_regressed": per_net_unconn_regressed,
        "unauthorized_copper_mutated_count": unauth_mutated_count,
        "out_of_whitelist_nets": out_of_whitelist_nets,
        "locked_net_violations": locked_net_violations,
        "fp_changed": fp_changed,
        "keepout_changed": keepout_changed,
        "copper_layers_changed": copper_layers_changed,
        "pad_net_unchanged": pad_net_unchanged,
        "qa_netlist_unchanged": qa_netlist_unchanged,
        "sipi_and_process_audit": sipi_proc,
    }


def export_patch_v3(
    base_pcb: Path,
    after_pcb: Path,
    out_patch: Path,
    patch_name: str,
    auth_manifest_path: Optional[Path] = None,
    explicit_lib_root: Optional[Path] = None,
    process_manifest: Optional[Path] = None,
    snapshot_version: str = "UNBOUND_LOCAL_SNAPSHOT",
) -> Dict[str, Any]:
    """
    Exports a manifest-locked v3 patch.
    Note: Export NEVER signs or approves rip-up authority (`authorized_ripup_reference` is purely descriptive metadata;
    formal `apply` enforces independent external MASTER `--auth-manifest` + `--trusted-baseline`).
    Also enforces V3-DEF-04 export invariants: refuses deleted copper zones, keepout changes, footprint changes,
    pad-net changes, 008004 passives, or unauthorized track/via/arc deletions.
    """
    b0 = pcbnew.LoadBoard(str(base_pcb))
    b1 = pcbnew.LoadBoard(str(after_pcb))

    # V3-DEF-04 structural immutability checks on export
    if footprint_map(b0) != footprint_map(b1):
        raise ValueError("Refusing to export patch: footprint placement/value/FPID modified between base and after PCB.")
    if pad_net_digest(b0) != pad_net_digest(b1) or compute_qa_canonical_netlist_sha256(b0) != compute_qa_canonical_netlist_sha256(b1):
        raise ValueError("Refusing to export patch: pad netlist mutated between base and after PCB.")
    if keepout_zone_counter(b0) != keepout_zone_counter(b1):
        raise ValueError("Refusing to export patch: keepout rule-area zones modified between base and after PCB.")
    if copper_zone_counter(b0) - copper_zone_counter(b1):
        raise ValueError("Refusing to export patch: existing legacy copper zone deleted between base and after PCB.")
    for fp in b1.GetFootprints():
        if "008004" in f"{fp.GetFPIDAsString()} {fp.GetValue()}".lower():
            raise ValueError(f"Refusing to export patch: forbidden 008004 passive detected on {fp.GetReference()}.")

    manifest = build_target_manifest(base_pcb, b0, explicit_lib_root, process_manifest, snapshot_version=snapshot_version)

    auth_data = json.loads(auth_manifest_path.read_text(encoding="utf-8")) if auth_manifest_path else {}
    allowed_tracks_norm: Dict[Tuple[Any, ...], List[str]] = defaultdict(list)
    allowed_vias_norm: Dict[Tuple[Any, ...], List[str]] = defaultdict(list)
    allowed_arcs_norm: Dict[Tuple[Any, ...], List[str]] = defaultdict(list)
    for obj in auth_data.get("authorized_objects", []):
        ot = obj.get("object_type")
        oid = str(obj.get("object_id") or "")
        if ot == "PCB_TRACK":
            allowed_tracks_norm[_norm_track_dict(obj)].append(oid)
        elif ot == "PCB_VIA":
            allowed_vias_norm[_norm_via_dict(obj)].append(oid)
        elif ot == "PCB_ARC":
            allowed_arcs_norm[_norm_arc_dict(obj)].append(oid)

    t0 = Counter(track_key(b0, t) for t in b0.GetTracks() if t.GetClass() == "PCB_TRACK")
    t1 = Counter(track_key(b1, t) for t in b1.GetTracks() if t.GetClass() == "PCB_TRACK")
    v0 = Counter(via_key(b0, v) for v in b0.GetTracks() if v.GetClass() == "PCB_VIA")
    v1 = Counter(via_key(b1, v) for v in b1.GetTracks() if v.GetClass() == "PCB_VIA")
    a0 = Counter(arc_key(b0, a) for a in b0.GetTracks() if a.GetClass() == "PCB_ARC")
    a1 = Counter(arc_key(b1, a) for a in b1.GetTracks() if a.GetClass() == "PCB_ARC")

    rem_tracks = []
    for k, cnt in sorted((t0 - t1).items()):
        avail = allowed_tracks_norm.get(k, [])
        if len(avail) < cnt:
            raise ValueError(f"Unauthorized legacy track deletion/modification detected outside external auth manifest: {k}")
        net, lay, w, p1, p2 = k
        for i in range(cnt):
            rem_tracks.append({"object_id": avail[i], "net": net, "layer": lay, "width_mm": w, "x1": p1[0], "y1": p1[1], "x2": p2[0], "y2": p2[1]})

    rem_vias = []
    for k, cnt in sorted((v0 - v1).items()):
        avail = allowed_vias_norm.get(k, [])
        if len(avail) < cnt:
            raise ValueError(f"Unauthorized legacy via deletion/modification detected outside external auth manifest: {k}")
        net, vt, tl, bl, x, y, d, dr = k
        for i in range(cnt):
            rem_vias.append({"object_id": avail[i], "net": net, "via_type": vt, "top_layer": tl, "bot_layer": bl, "x": x, "y": y, "diameter_mm": d, "drill_mm": dr})

    rem_arcs = []
    for k, cnt in sorted((a0 - a1).items()):
        avail = allowed_arcs_norm.get(k, [])
        if len(avail) < cnt:
            raise ValueError(f"Unauthorized legacy arc deletion/modification detected outside external auth manifest: {k}")
        net, lay, w, p1, pm, p2 = k
        for i in range(cnt):
            rem_arcs.append({"object_id": avail[i], "net": net, "layer": lay, "width_mm": w, "x1": p1[0], "y1": p1[1], "xm": pm[0], "ym": pm[1], "x2": p2[0], "y2": p2[1]})

    added_tracks = []
    for k, cnt in sorted((t1 - t0).items()):
        net, lay, w, p1, p2 = k
        for _ in range(cnt):
            added_tracks.append({"net": net, "layer": lay, "width_mm": w, "x1": p1[0], "y1": p1[1], "x2": p2[0], "y2": p2[1]})

    added_arcs = []
    for k, cnt in sorted((a1 - a0).items()):
        net, lay, w, p1, pm, p2 = k
        for _ in range(cnt):
            added_arcs.append({"net": net, "layer": lay, "width_mm": w, "x1": p1[0], "y1": p1[1], "xm": pm[0], "ym": pm[1], "x2": p2[0], "y2": p2[1]})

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
        | {x["net"] for x in added_arcs}
        | {x["net"] for x in added_vias}
        | {x["net"] for x in added_zones}
        | {x["net"] for x in rem_tracks}
        | {x["net"] for x in rem_vias}
        | {x["net"] for x in rem_arcs}
    )

    patch = {
        "schema": "halo_eda_patch_v3",
        "engine_version": ENGINE_VERSION,
        "patch_name": patch_name,
        "base_pcb_name": base_pcb.name,
        "base_pcb_sha256": manifest["target_pcb_sha256"],
        "qa_admission_target_hashes": manifest["qa_admission_target_hashes"],
        "target_manifest": manifest,
        "external_auth_required_for_ripup": bool(rem_tracks or rem_vias or rem_arcs),
        "external_auth_reference_untrusted_hint": {
            "note": "Informational only; formal apply NEVER trusts patch-internal authorization metadata.",
            "referenced_auth_manifest_sha256": sha256_file(auth_manifest_path) if auth_manifest_path else None,
        },
        "summary": {
            "added_tracks": len(added_tracks),
            "added_arcs": len(added_arcs),
            "added_vias": len(added_vias),
            "added_zones": len(added_zones),
            "removed_whitelisted_tracks": len(rem_tracks),
            "removed_whitelisted_vias": len(rem_vias),
            "removed_whitelisted_arcs": len(rem_arcs),
            "nets_touched": nets_touched,
        },
        "removed_whitelisted_tracks": rem_tracks,
        "removed_whitelisted_vias": rem_vias,
        "removed_whitelisted_arcs": rem_arcs,
        "added_tracks": added_tracks,
        "added_arcs": added_arcs,
        "added_vias": added_vias,
        "added_zones": added_zones,
    }
    htc.safe_write_auxiliary_file(
        out_patch,
        json.dumps(patch, indent=2, ensure_ascii=False),
        input_paths=[base_pcb, after_pcb, auth_manifest_path, process_manifest],
        purpose="export_patch_v3",
    )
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
            Counter(), Counter(), Counter(), pro_ok, dru_ok, proc_rules,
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
            "per_net_unconnected_regressed": ev["per_net_unconnected_regressed"],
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
    target_manifest_path: Optional[Path] = None,
    auth_manifest_path: Optional[Path] = None,
    trusted_baseline_path: Optional[Path] = None,
    replay_ledger_path: Optional[Path] = None,
    isolated_test_mode: bool = False,
    isolated_test_trust_root: Optional[Path] = None,
    base_operation: str = "apply_patch",
    tx_fail_after_index: Optional[int] = None,
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
    ledger_fail_before_finalize: bool = False,
) -> Dict[str, Any]:
    """
    Hardened formal patch apply entrypoint (`v3.2.4`).
    Enforces:
      - OS-protected production MASTER & independent 01_QA Ed25519 trust roots (`DEC-09`).
      - Ed25519-signed `--target-manifest`, `--auth-manifest`, and `--trusted-baseline` with signed `target_class`,
        `approval_namespace`, and canonical target/output path hash bindings.
      - Independent `01_QA`-signed `--platform-admission` and `--formal-target-clearance` bound to live code/dependency
        digests, dual trust roots, controlled test evidence, and formal target hashes.
      - Fail-closed lock-protected `halo_replay_ledger_v4` with independent external checkpoint & WAL two-phase reserve/finalize.
      - Isolated KiCad 9.0.9 staging, 8-gate zero-regression validation, and write-ahead multi-file atomic commit.
    """
    t_start = time.time()
    pre_target_sha = sha256_file(target_pcb) if (target_pcb and target_pcb.exists()) else None
    pre_out_sha = sha256_file(output_pcb) if (output_pcb and output_pcb.exists()) else None
    trust_ctx: Optional[htc.TrustRootContext] = None
    verified_auth_info: Optional[Dict[str, Any]] = None
    claimed_tclass: Optional[str] = None

    cred_paths = {
        "trust_root": isolated_test_trust_root if isolated_test_mode else htc.PRODUCTION_TRUST_ROOT_PATH,
        "qa_trust_root": isolated_test_qa_trust_root if isolated_test_mode else htc.PRODUCTION_QA_TRUST_ROOT_PATH,
        "target_manifest": target_manifest_path,
        "auth_manifest": auth_manifest_path,
        "trusted_baseline": trusted_baseline_path,
        "platform_admission": platform_admission_path,
        "formal_target_clearance": formal_target_clearance_path,
        "replay_checkpoint": replay_checkpoint_path if isolated_test_mode else htc.DEFAULT_PRODUCTION_REPLAY_CHECKPOINT,
    }

    def _fail(code: str, exit_code: int = EXIT_FAIL, rolled_back: bool = False, **extra: Any) -> Dict[str, Any]:
        post_target_sha = sha256_file(target_pcb) if (target_pcb and target_pcb.exists()) else None
        post_out_sha = sha256_file(output_pcb) if (output_pcb and output_pcb.exists()) else None
        before_map = {str(target_pcb): pre_target_sha}
        after_map = {str(target_pcb): post_target_sha}
        if output_pcb is not None:
            before_map[str(output_pcb)] = pre_out_sha
            after_map[str(output_pcb)] = post_out_sha
        audit_rec = htc.build_post_execution_audit_record(
            operation_type=base_operation,
            trust_root=trust_ctx,
            auth_info=verified_auth_info,
            target_files_before=before_map,
            target_files_after=after_map,
            status="BLOCKED" if exit_code == EXIT_BLOCKED else "FAIL",
            exit_code=exit_code,
            failure_code=code,
            failure_detail=extra if extra else None,
            credential_paths=cred_paths,
            claimed_target_class=claimed_tclass,
        )
        return {
            "status": "BLOCKED" if exit_code == EXIT_BLOCKED else "FAIL",
            "exit_code": exit_code,
            "engine_version": ENGINE_VERSION,
            "execution_mode": trust_ctx.execution_mode if trust_ctx else ("ISOLATED_TEST_MODE_NOT_PRODUCTION_ADMISSION" if isolated_test_mode else "PRODUCTION"),
            "production_trust_root_verified": bool(trust_ctx and trust_ctx.is_production),
            "qa_admission_self_signed": False,
            "requires_independent_01_qa_signoff": True,
            "failure_code": code,
            "rolled_back": rolled_back,
            "target_bytes_unchanged": (pre_target_sha == post_target_sha),
            "output_bytes_unchanged": (pre_out_sha == post_out_sha),
            "audit_record": audit_rec,
            **extra,
        }

    try:
        if not target_pcb.exists():
            return _fail("TARGET_PCB_NOT_FOUND")
        if not patch_path.exists():
            return _fail("PATCH_FILE_NOT_FOUND")
        if not dry_run and output_pcb is None:
            return _fail("MISSING_OUT_PATH", exit_code=EXIT_CLI_ERR)

        # V311-TRUST-01 + V320-PATH-01 Step 1: Load pinned cryptographic trust root & enforce strict pre-manifest path checks!
        guard_targets = [target_pcb] + ([output_pcb] if output_pcb is not None else [])
        trust_ctx, tr_err, tr_rc, tr_det = htc.load_pinned_trust_root(
            isolated_test_mode=isolated_test_mode,
            isolated_test_trust_root=isolated_test_trust_root,
            target_paths_to_guard=guard_targets,
        )
        if trust_ctx is None:
            return _fail(tr_err or "TRUST_ROOT_LOAD_FAILED", exit_code=tr_rc, trust_root_detail=tr_det)

        ctrl_inputs = [patch_path, target_manifest_path, auth_manifest_path, trusted_baseline_path, replay_ledger_path, replay_checkpoint_path, platform_admission_path, formal_target_clearance_path, isolated_test_qa_trust_root]
        for role_lbl, tp_chk in (("target", target_pcb), ("output", output_pcb)):
            if tp_chk is None:
                continue
            ok_gt, err_gt, det_gt = htc.validate_governed_write_target(
                tp_chk, isolated_test_mode=isolated_test_mode, role=role_lbl,
                control_inputs=ctrl_inputs, require_target_class=False,
            )
            if not ok_gt:
                return _fail(err_gt or "GOVERNED_TARGET_PATH_REJECTED", path_detail=det_gt)

        # P0-01 + V311-TRUST-01 Step 2: Load & Ed25519-verify mandatory external `--target-manifest`!
        ok_tm_env, err_tm_env, ext_manifest_obj, tm_sig_meta = htc.verify_signed_target_manifest_envelope(
            target_manifest_path=target_manifest_path,
            patch_path=patch_path,
            trust_root=trust_ctx,
        )
        if not ok_tm_env or ext_manifest_obj is None:
            return _fail(err_tm_env or "TARGET_MANIFEST_SIGNATURE_INVALID", signature_detail=tm_sig_meta)
        claimed_tclass = str(ext_manifest_obj.get("target_class") or "") or None

        try:
            patch = json.loads(patch_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return _fail("INVALID_PATCH_JSON", error=str(exc))

        if not isinstance(patch, dict):
            return _fail("INVALID_PATCH_STRUCTURE")
        schema = patch.get("schema", "")
        if schema not in ("halo_eda_patch_v3", "halo_eda_patch_v2"):
            return _fail(f"UNSUPPORTED_PATCH_SCHEMA:{schema}")

        # Sidecar & schematic-parity readiness check (must return BLOCKED rc=3 if .kicad_sch missing)
        sch_p = target_pcb.with_suffix(".kicad_sch")
        pro_p = target_pcb.with_suffix(".kicad_pro")
        dru_p = target_pcb.with_suffix(".kicad_dru")
        if not sch_p.exists():
            return _fail(
                "MISSING_SCHEMATIC_PARITY_BLOCKED",
                exit_code=EXIT_BLOCKED,
                detail=f"Required matching schematic not found: {sch_p}",
            )
        if not pro_p.exists() or not dru_p.exists():
            return _fail(
                "MISSING_PROJECT_OR_DRU_SIDECAR",
                detail=f"Both {pro_p.name} and {dru_p.name} must exist next to target PCB.",
            )

        cli_info = probe_kicad_cli()
        if not cli_info.get("available") or not cli_info.get("supports_schematic_parity"):
            return _fail("KICAD_CLI_PARITY_UNAVAILABLE", exit_code=EXIT_BLOCKED, cli_info=cli_info)

        # Build live target bundle manifest (PCB + SCH + PRO + DRU + netlist + pad-net + protected libs + stackup/rules)
        b_base_orig = pcbnew.LoadBoard(str(target_pcb))
        live_manifest = build_target_manifest(target_pcb, b_base_orig, explicit_lib_root, process_manifest)
        proc_rules = load_process_rules_from_manifest(process_manifest, process_tier)

        # P0-01 Check A: Unconditionally validate signed EXTERNAL target manifest against schema, version, SHA format, completeness & live bytes!
        ok_ext, err_ext, det_ext = validate_target_manifest_strict(
            ext_manifest_obj, live_manifest, source_label="EXTERNAL_TARGET_MANIFEST", require_schema_version=True
        )
        if not ok_ext:
            return _fail(err_ext or "TARGET_MANIFEST_MISMATCH", mismatches=det_ext)

        eff_ext_manifest = (
            ext_manifest_obj["target_manifest"]
            if ("target_manifest" in ext_manifest_obj and isinstance(ext_manifest_obj["target_manifest"], dict) and "target_pcb_sha256" not in ext_manifest_obj)
            else ext_manifest_obj
        )

        # P0-01 Check B: On `halo_eda_patch_v3`, embedded `target_manifest` is ALSO mandatory and must agree 100% with external manifest & live target!
        if schema == "halo_eda_patch_v3":
            patch_tm = patch.get("target_manifest")
            ok_pm, err_pm, det_pm = validate_target_manifest_strict(
                patch_tm, live_manifest, source_label="PATCH_TARGET_MANIFEST", require_schema_version=False
            )
            if not ok_pm:
                return _fail(f"PATCH_{err_pm}" if err_pm and not err_pm.startswith("TARGET_PCB_") else (err_pm or "PATCH_TARGET_MANIFEST_MISMATCH"), mismatches=det_pm)
            if isinstance(patch_tm, dict) and patch_tm.get("target_class") and str(patch_tm["target_class"]) != str(eff_ext_manifest.get("target_class")):
                return _fail(
                    "TARGET_CLASS_CROSS_ARTIFACT_MISMATCH",
                    mismatches=[{"field": "target_class", "external": eff_ext_manifest.get("target_class"), "patch": patch_tm.get("target_class")}],
                )
            if isinstance(patch_tm, dict) and patch_tm.get("snapshot_version") and str(patch_tm["snapshot_version"]) != str(eff_ext_manifest.get("snapshot_version")):
                return _fail(
                    "TARGET_MANIFEST_VERSION_MISMATCH",
                    mismatches=[{"field": "snapshot_version", "external": eff_ext_manifest.get("snapshot_version"), "patch": patch_tm.get("snapshot_version")}],
                )
            if not is_valid_sha256(patch.get("base_pcb_sha256")) or patch["base_pcb_sha256"].lower() != eff_ext_manifest["target_pcb_sha256"].lower():
                return _fail("TARGET_PCB_SHA256_MISMATCH", expected_pcb_sha256=eff_ext_manifest["target_pcb_sha256"], actual_pcb_sha256=patch.get("base_pcb_sha256"))
        else:
            if not is_valid_sha256(patch.get("base_pcb_sha256")) or patch["base_pcb_sha256"].lower() != eff_ext_manifest["target_pcb_sha256"].lower():
                return _fail("TARGET_PCB_SHA256_MISMATCH", expected_pcb_sha256=eff_ext_manifest["target_pcb_sha256"], actual_pcb_sha256=patch.get("base_pcb_sha256"))

        # Check via process compliance before touching anything
        allow_bb = live_manifest["process_stackup_manifest"]["allow_blind_buried_vias"] and proc_rules["allow_blind_buried_vias"]
        allow_uv = live_manifest["process_stackup_manifest"]["allow_microvias"] and proc_rules["allow_microvias"]
        for vi in patch.get("added_vias", []):
            vt = int(vi.get("via_type", int(pcbnew.VIATYPE_THROUGH)))
            if vt == int(pcbnew.VIATYPE_BLIND_BURIED) and not allow_bb:
                return _fail("UNAUTHORIZED_BLIND_BURIED_VIA", via=vi)
            if vt == int(pcbnew.VIATYPE_MICROVIA) and not allow_uv:
                return _fail("UNAUTHORIZED_MICROVIA", via=vi)

        rem_tracks_req = patch.get("removed_whitelisted_tracks", [])
        rem_vias_req = patch.get("removed_whitelisted_vias", [])
        rem_arcs_req = patch.get("removed_whitelisted_arcs", [])
        rem_zones_req = patch.get("removed_whitelisted_zones", [])
        if rem_zones_req:
            return _fail("UNAUTHORIZED_COPPER_ZONE_REMOVAL", detail="Copper zone deletion is prohibited on formal apply.")

        if nets_filter:
            rem_tracks_req = [x for x in rem_tracks_req if x.get("net") in nets_filter]
            rem_vias_req = [x for x in rem_vias_req if x.get("net") in nets_filter]
            rem_arcs_req = [x for x in rem_arcs_req if x.get("net") in nets_filter]

        # V311-TRUST-01 + IC01-R1-G Step 3: Unconditionally verify Ed25519-signed `--auth-manifest` + `--trusted-baseline` + QA credentials + anti-replay!
        ok_auth, err_auth, det_auth = verify_signed_patch_authorization(
            auth_manifest_path=auth_manifest_path,
            trusted_baseline_path=trusted_baseline_path,
            target_manifest_path=target_manifest_path,
            patch_path=patch_path,
            live_manifest=live_manifest,
            b_live=b_base_orig,
            req_tracks=rem_tracks_req,
            req_vias=rem_vias_req,
            req_arcs=rem_arcs_req,
            external_target_manifest=eff_ext_manifest,
            trust_root=trust_ctx,
            replay_ledger_path=replay_ledger_path,
            base_operation=base_operation,
            target_pcb_path=target_pcb,
            output_pcb_path=output_pcb,
            platform_admission_path=platform_admission_path,
            formal_target_clearance_path=formal_target_clearance_path,
            isolated_test_qa_trust_root=isolated_test_qa_trust_root,
            replay_checkpoint_path=replay_checkpoint_path,
        )
        if not ok_auth:
            rec_rc = int(det_auth.get("recommended_exit_code", EXIT_FAIL)) if isinstance(det_auth, dict) else EXIT_FAIL
            return _fail(err_auth or "UNAUTHORIZED_OPERATION", exit_code=rec_rc, auth_error_detail=det_auth)
        verified_auth_info = det_auth

        # 3. Isolated temporary workspace execution (never mutates target or output in place!)
        with tempfile.TemporaryDirectory(prefix="halo_pv3_atomic_") as td:
            tdp = Path(td)
            base_stage_pcb = stage_isolated_project(target_pcb, tdp / "base_stage", explicit_lib_root)
            cand_stage_pcb = stage_isolated_project(target_pcb, tdp / "cand_stage", explicit_lib_root)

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
                return _fail("BASELINE_DRC_OR_PARITY_BLOCKED", exit_code=EXIT_BLOCKED, detail=drc_before)

            # Apply verified rip-ups by exact approved UUID (KiCad 9 SWIG-safe b_cand.Delete!)
            b_cand = pcbnew.LoadBoard(str(cand_stage_pcb))
            authorized_removed_t: Counter[Tuple[Any, ...]] = Counter()
            authorized_removed_v: Counter[Tuple[Any, ...]] = Counter()
            authorized_removed_a: Counter[Tuple[Any, ...]] = Counter()

            if verified_auth_info is not None:
                t_uids = set(verified_auth_info["approved_track_uuids"])
                v_uids = set(verified_auth_info["approved_via_uuids"])
                a_uids = set(verified_auth_info["approved_arc_uuids"])
                to_delete = []
                for item in list(b_cand.GetTracks()):
                    uid = item.m_Uuid.AsString()
                    cls = item.GetClass()
                    if cls == "PCB_TRACK" and uid in t_uids:
                        authorized_removed_t[track_key(b_cand, item)] += 1
                        to_delete.append(item)
                        t_uids.remove(uid)
                    elif cls == "PCB_VIA" and uid in v_uids:
                        authorized_removed_v[via_key(b_cand, item)] += 1
                        to_delete.append(item)
                        v_uids.remove(uid)
                    elif cls == "PCB_ARC" and uid in a_uids:
                        authorized_removed_a[arc_key(b_cand, item)] += 1
                        to_delete.append(item)
                        a_uids.remove(uid)
                if t_uids or v_uids or a_uids:
                    return _fail(
                        "AUTH_OBJECT_MISSING_AT_APPLY",
                        rolled_back=True,
                        missing={"tracks": sorted(t_uids), "vias": sorted(v_uids), "arcs": sorted(a_uids)},
                    )
                for item in to_delete:
                    b_cand.Delete(item)

            existing_t = Counter(track_key(b_cand, t) for t in b_cand.GetTracks() if t.GetClass() == "PCB_TRACK")
            existing_a = Counter(arc_key(b_cand, a) for a in b_cand.GetTracks() if a.GetClass() == "PCB_ARC")
            existing_v_v2 = Counter(legacy_v2_via_key(v) for v in b_cand.GetTracks() if v.GetClass() == "PCB_VIA")

            app_t = app_a = app_v = app_z = 0
            unknown_nets: List[str] = []
            for tr in patch.get("added_tracks", []):
                if nets_filter and tr["net"] not in nets_filter:
                    continue
                ni = b_cand.FindNet(tr["net"])
                if not ni or ni.GetNetCode() <= 0:
                    unknown_nets.append(tr["net"])
                    continue
                k = _norm_track_dict(tr)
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

            for ar in patch.get("added_arcs", []):
                if nets_filter and ar["net"] not in nets_filter:
                    continue
                ni = b_cand.FindNet(ar["net"])
                if not ni or ni.GetNetCode() <= 0:
                    unknown_nets.append(ar["net"])
                    continue
                ka = _norm_arc_dict(ar)
                if existing_a.get(ka, 0) > 0:
                    continue
                arc = pcbnew.PCB_ARC(b_cand)
                arc.SetNet(ni)
                arc.SetLayer(b_cand.GetLayerID(ar["layer"]))
                arc.SetWidth(pcbnew.FromMM(float(ar["width_mm"])))
                arc.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(float(ar["x1"])), pcbnew.FromMM(float(ar["y1"]))))
                arc.SetMid(pcbnew.VECTOR2I(pcbnew.FromMM(float(ar["xm"])), pcbnew.FromMM(float(ar["ym"]))))
                arc.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(float(ar["x2"])), pcbnew.FromMM(float(ar["y2"]))))
                b_cand.Add(arc)
                existing_a[ka] += 1
                app_a += 1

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
                return _fail("UNKNOWN_NET_IN_PATCH", rolled_back=True, unknown_nets=sorted(set(unknown_nets)))

            if dry_run:
                post_target_sha = sha256_file(target_pcb)
                return {
                    "status": "NOT_RUN",
                    "exit_code": EXIT_NOT_RUN,
                    "engine_version": ENGINE_VERSION,
                    "execution_mode": trust_ctx.execution_mode,
                    "production_trust_root_verified": trust_ctx.is_production,
                    "qa_admission_self_signed": False,
                    "requires_independent_01_qa_signoff": True,
                    "dry_run": True,
                    "nonce_consumed": False,
                    "target_bytes_unchanged": (pre_target_sha == post_target_sha),
                    "patch_name": patch.get("patch_name"),
                    "target_pcb_sha256": live_manifest["target_pcb_sha256"],
                    "external_target_manifest_sha256": sha256_file(target_manifest_path),
                    "qa_admission_target_hashes": live_manifest["qa_admission_target_hashes"],
                    "manifest_verified": True,
                    "external_auth_verified": verified_auth_info is not None,
                    "external_auth_summary": verified_auth_info,
                    "would_apply": {
                        "tracks": app_t,
                        "arcs": app_a,
                        "vias": app_v,
                        "zones": app_z,
                        "whitelisted_tracks_removed": sum(authorized_removed_t.values()),
                        "whitelisted_vias_removed": sum(authorized_removed_v.values()),
                        "whitelisted_arcs_removed": sum(authorized_removed_a.values()),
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
                return _fail("POST_APPLY_DRC_OR_PARITY_BLOCKED", exit_code=EXIT_BLOCKED, rolled_back=True, detail=drc_after)

            # Reload saved candidate board to verify exact persisted copper, arcs, footprints, keepouts, layers, rules, and netlist
            b_after = pcbnew.LoadBoard(str(cand_stage_pcb))
            pro_unchanged = sha256_file(cand_stage_pcb.with_suffix(".kicad_pro")) == live_manifest["target_pro_sha256"]
            dru_unchanged = sha256_file(cand_stage_pcb.with_suffix(".kicad_dru")) == live_manifest["target_dru_sha256"]

            ev = _evaluate_8gates(
                b_base_orig, b_after, drc_before, drc_after,
                authorized_removed_t, authorized_removed_v, authorized_removed_a,
                pro_unchanged, dru_unchanged, proc_rules,
                locked_nets=locked_nets, whitelist_nets=whitelist_nets,
                strict_sipi=strict_sipi, enforce_process_rules=enforce_process_rules,
            )
            failed_gates = ev["failed_gates"]
            ledger = build_net_ledger(b_base_orig, b_after, drc_before["unconnected_by_net"], drc_after["unconnected_by_net"])

            passed = len(failed_gates) == 0
            output_sha = None
            tx_summary: Optional[Dict[str, Any]] = None
            if passed and output_pcb is not None:
                output_pcb = output_pcb.resolve()
                output_pcb.parent.mkdir(parents=True, exist_ok=True)
                ro_baselines: List[Optional[Path]] = [
                    patch_path, target_manifest_path, auth_manifest_path, trusted_baseline_path,
                    platform_admission_path, formal_target_clearance_path, replay_checkpoint_path,
                    isolated_test_qa_trust_root,
                ]
                if output_pcb != target_pcb.resolve():
                    ro_baselines.append(target_pcb)
                tx = htc.AtomicMultiFileTransaction(
                    output_pcb.parent,
                    allowed_root=output_pcb.parent,
                    isolated_test_mode=isolated_test_mode,
                    readonly_baseline_paths=ro_baselines,
                )
                tx.add_file_from_path(output_pcb, cand_stage_pcb)
                for ext, orig_p in ((".kicad_pro", pro_p), (".kicad_dru", dru_p), (".kicad_sch", sch_p)):
                    dst_s = output_pcb.with_suffix(ext)
                    if not dst_s.exists():
                        tx.add_file_from_path(dst_s, orig_p)

                # Phase 1 WAL-coupled ReplayLedger reservation BEFORE mutating any target byte!
                rl_obj = htc.ReplayLedger(
                    replay_ledger_path or htc.DEFAULT_PRODUCTION_REPLAY_LEDGER,
                    isolated_test_mode=isolated_test_mode,
                    checkpoint_path=replay_checkpoint_path,
                )
                exp_pre = {str(it.dest): it.pre_sha256 for it in tx._items}
                exp_post = {str(it.dest): it.new_sha256 for it in tx._items}
                try:
                    rl_obj.reserve_for_commit(
                        transaction_id=tx.tx_id,
                        approval_id=verified_auth_info["approval_id"],
                        nonce=verified_auth_info["nonce"],
                        auth_sha256=verified_auth_info["auth_manifest_sha256"],
                        operation_type=base_operation,
                        target_sha256=live_manifest["target_pcb_sha256"],
                        expected_files_pre_sha256=exp_pre,
                        expected_files_post_sha256=exp_post,
                        journal_path=tx.journal_path,
                        approval_namespace=verified_auth_info.get("approval_namespace"),
                        target_class=verified_auth_info.get("target_class"),
                        admission_stage=verified_auth_info.get("admission_stage"),
                        target_manifest_sha256=verified_auth_info.get("target_manifest_sha256"),
                        trusted_baseline_sha256=verified_auth_info.get("trusted_baseline_sha256"),
                        platform_capability_admission_sha256=verified_auth_info.get("platform_capability_admission_sha256"),
                        formal_target_clearance_sha256=verified_auth_info.get("formal_target_clearance_sha256"),
                    )
                except htc.ReplayLedgerError as rle:
                    return _fail(rle.failure_code, exit_code=rle.exit_code, rolled_back=True, ledger_detail=rle.detail)

                tx_summary = tx.commit(fail_after_index=tx_fail_after_index)
                if not tx_summary.get("committed"):
                    rb_ok = bool(tx_summary.get("rollback_verification", {}).get("all_restored_exact_sha256", False))
                    if rb_ok:
                        try:
                            rl_obj.abort_reservation_after_verified_rollback(tx.tx_id, rollback_verified=True)
                        except htc.ReplayLedgerError as rle_ab:
                            return _fail(
                                rle_ab.failure_code,
                                exit_code=EXIT_BLOCKED,
                                rolled_back=True,
                                ledger_detail=rle_ab.detail,
                                transaction_summary=tx_summary,
                            )
                    return _fail(
                        "MULTI_FILE_ATOMIC_COMMIT_ROLLED_BACK",
                        rolled_back=True,
                        transaction_summary=tx_summary,
                    )
                output_sha = sha256_file(output_pcb)
                if ledger_fail_before_finalize:
                    return _fail(
                        "SIMULATED_POST_COMMIT_CRASH_BEFORE_LEDGER_FINALIZE",
                        exit_code=EXIT_BLOCKED,
                        rolled_back=False,
                        transaction_summary=tx_summary,
                    )
                # Phase 2 WAL finalize: promote pending_commit -> hash-chained consumed seq=N+1
                try:
                    rl_obj.finalize_consumed(tx.tx_id)
                except htc.ReplayLedgerError as rle_fin:
                    return _fail(
                        rle_fin.failure_code,
                        exit_code=EXIT_BLOCKED,
                        rolled_back=False,
                        ledger_detail=rle_fin.detail,
                        transaction_summary=tx_summary,
                    )

            post_target_sha = sha256_file(target_pcb)
            post_out_sha = sha256_file(output_pcb) if (output_pcb and output_pcb.exists()) else None
            audit_rec = htc.build_post_execution_audit_record(
                operation_type=base_operation,
                trust_root=trust_ctx,
                auth_info=verified_auth_info,
                target_files_before={str(target_pcb): pre_target_sha, **( {str(output_pcb): pre_out_sha} if output_pcb else {} )},
                target_files_after={str(target_pcb): post_target_sha, **( {str(output_pcb): post_out_sha} if output_pcb else {} )},
                status="PASS" if passed else "FAIL",
                exit_code=EXIT_PASS if passed else EXIT_FAIL,
                transaction_summary=tx_summary,
                failure_code=None if passed else "GATE_VERIFICATION_FAILED",
                failure_detail=failed_gates if not passed else None,
                credential_paths=cred_paths,
                claimed_target_class=claimed_tclass,
            )
            return {
                "status": "PASS" if passed else "FAIL",
                "exit_code": EXIT_PASS if passed else EXIT_FAIL,
                "engine_version": ENGINE_VERSION,
                "execution_mode": trust_ctx.execution_mode,
                "production_trust_root_verified": trust_ctx.is_production,
                "qa_admission_self_signed": False,
                "requires_independent_01_qa_signoff": True,
                "passed": passed,
                "rolled_back": not passed,
                "target_bytes_unchanged": (pre_target_sha == post_target_sha),
                "output_bytes_unchanged": (pre_out_sha == post_out_sha),
                "failed_gates": failed_gates,
                "patch_schema": schema,
                "patch_name": patch.get("patch_name"),
                "elapsed_s": round(time.time() - t_start, 3),
                "tool_info": cli_info,
                "external_target_manifest_sha256": sha256_file(target_manifest_path),
                "target_manifest_signature_meta": tm_sig_meta,
                "external_auth_verified": verified_auth_info is not None,
                "external_auth_summary": verified_auth_info,
                "transaction_summary": tx_summary,
                "audit_record": audit_rec,
                "qa_admission_target_hashes": live_manifest["qa_admission_target_hashes"],
                "hashes": {
                    "target_pcb_sha256": live_manifest["target_pcb_sha256"],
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
                    "arcs": app_a,
                    "vias": app_v,
                    "zones": app_z,
                    "whitelisted_tracks_removed": sum(authorized_removed_t.values()),
                    "whitelisted_vias_removed": sum(authorized_removed_v.values()),
                    "whitelisted_arcs_removed": sum(authorized_removed_a.values()),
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
                    "per_net_unconnected_regressed": ev["per_net_unconnected_regressed"],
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
    except Exception as exc:
        return _fail("UNHANDLED_APPLY_EXCEPTION_FAIL_CLOSED", rolled_back=True, error=f"{type(exc).__name__}: {exc}")


def _parse_csv_set(raw: str) -> Optional[Set[str]]:
    vals = {x.strip() for x in raw.split(",") if x.strip()}
    return vals or None


def build_cli_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=f"ZYD HALO EDA-03 Hardened Atomic KiCad 9 Patch Engine (v{ENGINE_VERSION})")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pf = sub.add_parser("freeze-manifest", help="Read-only export of v3.2.3 target hash & path-binding manifest JSON for a baseline PCB")
    pf.add_argument("--target", "--pcb", dest="target", type=Path, required=True)
    pf.add_argument("--out", type=Path, required=True)
    pf.add_argument("--snapshot-version", default="PRE-SNAP", help="Snapshot identifier (e.g. PRE-SNAP, SNAP-1)")
    pf.add_argument("--target-class", dest="target_class", choices=sorted(htc.SUPPORTED_TARGET_CLASSES), default=None, help="Target class (defaults to domain-verified class)")
    pf.add_argument("--lib-root", type=Path, default=None)
    pf.add_argument("--process-manifest", type=Path, default=None)

    pe = sub.add_parser("export", help="Export SHA- and 10-field canonical manifest-locked v3 patch (never signs authorization)")
    pe.add_argument("--base", "--target", "--pcb", dest="base", type=Path, required=True, help="Target baseline .kicad_pcb")
    pe.add_argument("--after", type=Path, required=True, help="Modified candidate .kicad_pcb")
    pe.add_argument("--out", type=Path, required=True, help="Output patch JSON path")
    pe.add_argument("--name", default="halo_v3_patch", help="Patch identifier")
    pe.add_argument("--snapshot-version", default="PRE-SNAP", help="Snapshot version label")
    pe.add_argument("--auth-manifest", "--whitelist", dest="auth_manifest", type=Path, default=None, help="Optional external MASTER rip-up authorization manifest (read-only check)")
    pe.add_argument("--lib-root", type=Path, default=None, help="Optional parent directory containing footprints/ and symbols/")
    pe.add_argument("--process-manifest", type=Path, default=None, help="Optional 05_SCM pcb_process_matrix_r3.json lock")

    pa = sub.add_parser("apply", help="Verify Ed25519-signed manifest/auth/baseline against pinned trust root, then atomically apply with 8-gate rollback")
    pa.add_argument("--target", "--pcb", dest="target", type=Path, required=True, help="Target baseline .kicad_pcb (--target or --pcb)")
    pa.add_argument("--patch", type=Path, required=True, help="Input patch JSON (v3 or v2)")
    pa.add_argument("--target-manifest", "--manifest", dest="target_manifest", type=Path, required=True, help="MANDATORY Ed25519-signed external target hash manifest JSON")
    pa.add_argument("--auth-manifest", "--whitelist", dest="auth_manifest", type=Path, default=None, help="MANDATORY Ed25519-signed external authorization grant JSON (`halo_master_authorization_v2`)")
    pa.add_argument("--trusted-baseline", dest="trusted_baseline", type=Path, default=None, help="MANDATORY Ed25519-signed trusted baseline JSON (`halo_master_trusted_baseline_v2` v2.1.0)")
    pa.add_argument("--platform-admission", dest="platform_admission", type=Path, default=None, help="Stage 4 01_QA-signed platform capability admission JSON (`QA_PLATFORM_CAPABILITY_ADMISSION.json`)")
    pa.add_argument("--formal-target-clearance", dest="formal_target_clearance", type=Path, default=None, help="Stage 6 01_QA-signed formal target clearance JSON (`QA_FORMAL_TARGET_CLEARANCE.json`, mandatory for FORMAL_SNAP1)")
    pa.add_argument("--replay-ledger", dest="replay_ledger", type=Path, default=None, help="Persistent anti-replay nonce ledger JSON path")
    pa.add_argument("--replay-checkpoint", dest="replay_checkpoint", type=Path, default=None, help="Independent external replay checkpoint JSONL (isolated test mode only; production pins /var/log/zyd-halo-audit/ledger_checkpoint.jsonl)")
    pa.add_argument("--isolated-test-mode", action="store_true", help="Explicit isolated test mode (FORBIDDEN on formal targets; never counts as production admission)")
    pa.add_argument("--isolated-test-trust-root", dest="isolated_test_trust_root", type=Path, default=None, help="Isolated test-only MASTER Ed25519 trust root JSON (only valid with --isolated-test-mode)")
    pa.add_argument("--isolated-test-qa-trust-root", dest="isolated_test_qa_trust_root", type=Path, default=None, help="Isolated test-only independent 01_QA Ed25519 trust root JSON (DEC-09; only valid with --isolated-test-mode)")
    pa.add_argument("--out", type=Path, default=None, help="Destination .kicad_pcb (optional when --dry-run is set)")
    pa.add_argument("--nets", default="", help="Optional comma-separated net subset filter")
    pa.add_argument("--locked-nets", default="", help="Optional comma-separated locked-copper nets")
    pa.add_argument("--whitelist-nets", default="", help="Optional comma-separated allowed touched nets")
    pa.add_argument("--lib-root", type=Path, default=None, help="Optional parent directory containing footprints/ and symbols/")
    pa.add_argument("--process-manifest", type=Path, default=None, help="Optional 05_SCM pcb_process_matrix_r3.json lock")
    pa.add_argument("--process-tier", default="R3_DEFAULT_6L_TH_STD", help="Process tier inside process manifest")
    pa.add_argument("--strict-sipi", action="store_true", help="Enforce Gate 8 anti-thin-power-daisy-chain & anti-blind-outer-pour hard fail")
    pa.add_argument("--enforce-process-rules", action="store_true", help="Enforce Gate 8 via-in-pad & min via ring rules")
    pa.add_argument("--report", type=Path, default=None, help="Optional JSON audit & per-net ledger report path")
    pa.add_argument("--dry-run", action="store_true", help="Verify signed manifest, auth, trust root & baseline DRC without writing output or consuming nonce")

    pv = sub.add_parser("verify", help="Read-only 8-gate independent verification of a base vs candidate PCB pair")
    pv.add_argument("--base", "--target", "--pcb", dest="base", type=Path, required=True, help="Target baseline .kicad_pcb")
    pv.add_argument("--candidate", "--after", dest="candidate", type=Path, required=True, help="Candidate .kicad_pcb")
    pv.add_argument("--locked-nets", default="", help="Optional comma-separated locked-copper nets")
    pv.add_argument("--whitelist-nets", default="", help="Optional comma-separated allowed touched nets")
    pv.add_argument("--lib-root", type=Path, default=None, help="Optional parent directory containing footprints/ and symbols/")
    pv.add_argument("--process-manifest", type=Path, default=None, help="Optional 05_SCM pcb_process_matrix_r3.json lock")
    pv.add_argument("--process-tier", default="R3_DEFAULT_6L_TH_STD", help="Process tier inside process manifest")
    pv.add_argument("--strict-sipi", action="store_true", help="Enforce Gate 8 anti-thin-power-daisy-chain & anti-blind-outer-pour hard fail")
    pv.add_argument("--enforce-process-rules", action="store_true", help="Enforce Gate 8 via-in-pad & min via ring rules")
    pv.add_argument("--report", type=Path, default=None, help="Optional JSON report path")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_cli_parser()
    args = ap.parse_args(argv)
    if args.cmd == "freeze-manifest":
        ok_aux, err_aux, det_aux = htc.validate_auxiliary_output_path(
            args.out, input_paths=[args.target, args.process_manifest], purpose="freeze_manifest"
        )
        if not ok_aux:
            print(json.dumps({
                "status": "FAIL",
                "exit_code": EXIT_FAIL,
                "engine_version": ENGINE_VERSION,
                "failure_code": err_aux or "AUX_OUTPUT_REJECTED",
                "detail": det_aux,
            }, indent=2, ensure_ascii=False))
            return EXIT_FAIL
        b = pcbnew.LoadBoard(str(args.target))
        try:
            m = build_target_manifest(
                args.target, b, args.lib_root, args.process_manifest,
                snapshot_version=args.snapshot_version, target_class=args.target_class,
            )
        except (PermissionError, ValueError) as exc:
            print(json.dumps({"status": "FAIL", "exit_code": EXIT_FAIL, "engine_version": ENGINE_VERSION, "failure_code": "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION", "detail": str(exc)}, indent=2, ensure_ascii=False))
            return EXIT_FAIL
        m["signature_status"] = "UNSIGNED_DRAFT_REQUIRES_00_MASTER_ED25519_SIGNATURE"
        try:
            htc.safe_write_auxiliary_file(
                args.out,
                json.dumps(m, indent=2, ensure_ascii=False),
                input_paths=[args.target, args.process_manifest],
                purpose="freeze_manifest",
            )
        except PermissionError as exc:
            print(json.dumps({"status": "FAIL", "exit_code": EXIT_FAIL, "engine_version": ENGINE_VERSION, "failure_code": "AUX_OUTPUT_WRITE_REJECTED", "detail": str(exc)}, indent=2, ensure_ascii=False))
            return EXIT_FAIL
        print(json.dumps({
            "status": "PASS",
            "signature_status": "UNSIGNED_DRAFT_REQUIRES_00_MASTER_ED25519_SIGNATURE",
            "out": str(args.out),
            "manifest_sha256": sha256_file(args.out),
            "target_pcb_sha256": m["target_pcb_sha256"],
        }, indent=2))
        return EXIT_PASS

    if args.cmd == "export":
        ok_aux, err_aux, det_aux = htc.validate_auxiliary_output_path(
            args.out, input_paths=[args.base, args.after, args.auth_manifest, args.process_manifest], purpose="export_patch_v3"
        )
        if not ok_aux:
            print(json.dumps({
                "status": "FAIL",
                "exit_code": EXIT_FAIL,
                "engine_version": ENGINE_VERSION,
                "failure_code": err_aux or "AUX_OUTPUT_REJECTED",
                "detail": det_aux,
            }, indent=2, ensure_ascii=False))
            return EXIT_FAIL
        try:
            patch = export_patch_v3(
                args.base, args.after, args.out, args.name, args.auth_manifest, args.lib_root, args.process_manifest, args.snapshot_version
            )
        except PermissionError as exc:
            print(json.dumps({"status": "FAIL", "exit_code": EXIT_FAIL, "engine_version": ENGINE_VERSION, "failure_code": "AUX_OUTPUT_WRITE_REJECTED", "detail": str(exc)}, indent=2, ensure_ascii=False))
            return EXIT_FAIL
        print(json.dumps(patch["summary"], indent=2, ensure_ascii=False))
        return EXIT_PASS

    if args.cmd == "verify":
        if args.report:
            ok_rep, err_rep, det_rep = htc.validate_auxiliary_output_path(
                args.report, input_paths=[args.base, args.candidate, args.process_manifest], purpose="verify_report"
            )
            if not ok_rep:
                print(json.dumps({"status": "FAIL", "exit_code": EXIT_FAIL, "engine_version": ENGINE_VERSION, "failure_code": err_rep, "detail": det_rep}, indent=2, ensure_ascii=False))
                return EXIT_FAIL
        rep = verify_candidate_pair_v3(
            args.base, args.candidate, args.lib_root, args.process_manifest, args.process_tier,
            _parse_csv_set(args.locked_nets), _parse_csv_set(args.whitelist_nets),
            args.strict_sipi, args.enforce_process_rules,
        )
        if args.report:
            htc.safe_write_auxiliary_file(
                args.report, json.dumps(rep, indent=2, ensure_ascii=False),
                input_paths=[args.base, args.candidate, args.process_manifest], purpose="verify_report",
            )
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return int(rep["exit_code"])

    if not args.dry_run and args.out is None:
        print(json.dumps({"status": "FAIL", "exit_code": EXIT_CLI_ERR, "failure_code": "OUT_REQUIRED_UNLESS_DRY_RUN"}, indent=2))
        return EXIT_CLI_ERR

    if args.report:
        ok_rep, err_rep, det_rep = htc.validate_auxiliary_output_path(
            args.report,
            input_paths=[args.target, args.patch, args.target_manifest, args.auth_manifest, args.trusted_baseline, args.out, args.replay_ledger, args.replay_checkpoint, args.platform_admission, args.formal_target_clearance, args.isolated_test_qa_trust_root],
            isolated_test_mode=args.isolated_test_mode,
            purpose="apply_report",
        )
        if not ok_rep:
            print(json.dumps({"status": "FAIL", "exit_code": EXIT_FAIL, "engine_version": ENGINE_VERSION, "failure_code": err_rep, "detail": det_rep}, indent=2, ensure_ascii=False))
            return EXIT_FAIL

    rep = apply_patch_v3(
        args.target, args.patch, args.out, _parse_csv_set(args.nets), args.dry_run, args.lib_root,
        args.process_manifest, args.process_tier,
        _parse_csv_set(args.locked_nets), _parse_csv_set(args.whitelist_nets),
        args.strict_sipi, args.enforce_process_rules,
        target_manifest_path=args.target_manifest,
        auth_manifest_path=args.auth_manifest,
        trusted_baseline_path=args.trusted_baseline,
        replay_ledger_path=args.replay_ledger,
        isolated_test_mode=args.isolated_test_mode,
        isolated_test_trust_root=args.isolated_test_trust_root,
        platform_admission_path=args.platform_admission,
        formal_target_clearance_path=args.formal_target_clearance,
        isolated_test_qa_trust_root=args.isolated_test_qa_trust_root,
        replay_checkpoint_path=args.replay_checkpoint,
    )
    if args.report:
        htc.safe_write_auxiliary_file(
            args.report,
            json.dumps(rep, indent=2, ensure_ascii=False),
            input_paths=[args.target, args.patch, args.target_manifest, args.auth_manifest, args.trusted_baseline, args.out, args.replay_ledger, args.replay_checkpoint, args.platform_admission, args.formal_target_clearance, args.isolated_test_qa_trust_root],
            isolated_test_mode=args.isolated_test_mode,
            purpose="apply_report",
        )
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return int(rep["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
