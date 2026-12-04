#!/usr/bin/env python3
"""
ZYD HALO EDA-03 — Hardened Atomic KiCad 9 Patch Exporter & Applier (`halo_patch_engine_v3.py`).

Implements Phase A safety hardening for 01_QA independent admission & 00_MASTER integration:
  1. Unconditional SHA-256 & manifest lock on target `.kicad_pcb`, `.kicad_sch`, `.kicad_pro`,
     `.kicad_dru`, `fp-lib-table`, `sym-lib-table`, footprint/symbol libraries, pad-net map,
     and stackup/process rules (zero `--skip-sha` or bypass flags).
  2. Isolated temporary workspace staging (preserving `${KIPRJMOD}/../footprints` & `../symbols`
     so library-resolved warning counts and `--schematic-parity` never drift).
  3. Controlled KiCad 9 native `pcbnew.ZONE_FILLER` refill with both `pre_refill_pcb_sha256`
     and `post_refill_pcb_sha256` recorded; dynamic `kicad-cli pcb drc --help` check (never
     hardcoding KiCad 10 `--refill-zones` onto KiCad 9).
  4. Mandatory `--schematic-parity` execution; returns `BLOCKED` (exit code 3) if schematic
     or symbols are unavailable or parity check cannot execute (never substitutes plain DRC).
  5. 7-Gate Zero-Regression Atomic Commit / Rollback:
       - Gate 1: `new_shorts == 0`
       - Gate 2: `new_drc_errors == 0`
       - Gate 3: `new_drc_warnings == 0` (total & per-type)
       - Gate 4: `unconnected_after <= unconnected_before`
       - Gate 5: `unauthorized_copper_mutated_count == 0` (only `00`-approved `authorized_ripup_whitelist` allowed)
       - Gate 6: `rules_and_footprints_unchanged == True`
       - Gate 7: `new_schematic_parity_conflicts == 0` & `pad_net_map_unchanged == True`
  6. Unified CLI supporting BOTH `--target` and `--pcb` aliases, optional `--out` on `--dry-run`,
     and full per-net before/after ledger output.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pcbnew

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_NOT_RUN = 2
EXIT_BLOCKED = 3
EXIT_CLI_ERR = 10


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


def footprint_map(b: pcbnew.BOARD) -> Dict[str, Tuple[Any, ...]]:
    out = {}
    for fp in b.GetFootprints():
        pos = fp.GetPosition()
        out[fp.GetReference()] = (
            b.GetLayerName(fp.GetLayer()),
            round(pcbnew.ToMM(pos.x), 4),
            round(pcbnew.ToMM(pos.y), 4),
            round(fp.GetOrientationDegrees(), 2),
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


def resolve_lib_parent(pcb_path: Path, explicit_lib_root: Optional[Path] = None) -> Path:
    if explicit_lib_root and explicit_lib_root.exists():
        return explicit_lib_root.resolve()
    return pcb_path.resolve().parent.parent


def build_target_manifest(pcb_path: Path, b: pcbnew.BOARD, explicit_lib_root: Optional[Path] = None) -> Dict[str, Any]:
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

    return {
        "target_pcb_name": pcb_path.name,
        "target_pcb_sha256": sha256_file(pcb_path),
        "target_pcb_bytes": pcb_path.stat().st_size,
        "target_sch_name": sch_p.name,
        "target_sch_sha256": sha256_file(sch_p),
        "target_pro_name": pro_p.name,
        "target_pro_sha256": sha256_file(pro_p),
        "target_dru_name": dru_p.name,
        "target_dru_sha256": sha256_file(dru_p),
        "fp_lib_table_sha256": sha256_file(fp_tbl) if fp_tbl.exists() else None,
        "sym_lib_table_sha256": sha256_file(sym_tbl) if sym_tbl.exists() else None,
        "footprint_libs_digest": dir_tree_digest(fp_dir),
        "symbol_libs_digest": dir_tree_digest(sym_dir),
        "pad_net_map_sha256": pad_net_digest(b),
        "footprint_count": len(list(b.GetFootprints())),
        "process_stackup_manifest": extract_process_stackup_manifest(b, pro_p, dru_p),
    }


def probe_kicad_cli() -> Dict[str, Any]:
    cli = shutil.which("kicad-cli")
    if not cli:
        return {"available": False, "error": "kicad-cli not found on PATH"}
    ver = subprocess.check_output([cli, "--version"], text=True).strip()
    hlp = subprocess.check_output([cli, "pcb", "drc", "--help"], text=True)
    return {
        "available": True,
        "binary": cli,
        "version": ver,
        "supports_schematic_parity": "--schematic-parity" in hlp,
        "supports_severity_all": "--severity-all" in hlp,
        "supports_all_track_errors": "--all-track-errors" in hlp,
        "supports_refill_zones_cli": "--refill-zones" in hlp,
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
        "--schematic-parity", "--severity-all", "--all-track-errors",
        "--format", "json", "-o", str(out_json), str(staged_pcb),
    ]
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

    errs = [v for v in d.get("violations", []) if v.get("severity") == "error"]
    warns = [v for v in d.get("violations", []) if v.get("severity") == "warning"]
    shorts = [v for v in errs if "short" in v.get("type", "").lower()]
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

    parity_sigs = set()
    for pv in d.get("schematic_parity", []):
        item_sigs = tuple(
            sorted(
                (
                    it.get("description", ""),
                    round(float(it.get("pos", {}).get("x", 0.0)), 4),
                    round(float(it.get("pos", {}).get("y", 0.0)), 4),
                )
                for it in pv.get("items", [])
            )
        )
        parity_sigs.add((pv.get("type", ""), pv.get("severity", ""), pv.get("description", ""), item_sigs))

    return {
        "status": "OK",
        "cmd": cmd,
        "returncode": cp.returncode,
        "elapsed_s": elapsed,
        "errors_total": len(errs),
        "shorts_total": len(shorts),
        "warnings_total": len(warns),
        "unconnected_total": len(d.get("unconnected_items", [])),
        "error_types": dict(sorted(err_types.items())),
        "warning_types": dict(sorted(warn_types.items())),
        "unconnected_by_net": dict(sorted(unconn_by_net.items())),
        "schematic_parity_total": len(d.get("schematic_parity", [])),
        "parity_signatures": parity_sigs,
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


def export_patch_v3(
    base_pcb: Path,
    after_pcb: Path,
    out_patch: Path,
    patch_name: str,
    whitelist_path: Optional[Path] = None,
    explicit_lib_root: Optional[Path] = None,
) -> Dict[str, Any]:
    b0 = pcbnew.LoadBoard(str(base_pcb))
    b1 = pcbnew.LoadBoard(str(after_pcb))

    manifest = build_target_manifest(base_pcb, b0, explicit_lib_root)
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
        "patch_name": patch_name,
        "base_pcb_name": base_pcb.name,
        "base_pcb_sha256": manifest["target_pcb_sha256"],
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


def apply_patch_v3(
    target_pcb: Path,
    patch_path: Path,
    output_pcb: Optional[Path] = None,
    nets_filter: Optional[Set[str]] = None,
    dry_run: bool = False,
    explicit_lib_root: Optional[Path] = None,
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
    expected_pcb_sha = patch.get("target_manifest", {}).get("target_pcb_sha256") or patch.get("base_pcb_sha256")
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
    live_manifest = build_target_manifest(target_pcb, b_base_orig, explicit_lib_root)
    expected_manifest = patch.get("target_manifest")

    # Enforce all sidecar/library/process manifest hashes when present (mandatory on v3)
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
        for opt_k in ("fp_lib_table_sha256", "sym_lib_table_sha256", "footprint_libs_digest", "symbol_libs_digest"):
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
    allow_bb = live_manifest["process_stackup_manifest"]["allow_blind_buried_vias"]
    allow_uv = live_manifest["process_stackup_manifest"]["allow_microvias"]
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
        b_base = pcbnew.LoadBoard(str(base_stage_pcb))
        base_pre_refill_sha = sha256_file(base_stage_pcb)
        if list(b_base.Zones()):
            pcbnew.ZONE_FILLER(b_base).Fill(b_base.Zones())
            pcbnew.SaveBoard(str(base_stage_pcb), b_base)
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

        authorized_removed_t = Counter()
        authorized_removed_v = Counter()
        for item in list(b_cand.GetTracks()):
            if item.GetClass() == "PCB_TRACK":
                tk = track_key(b_cand, item)
                if rem_track_counter.get(tk, 0) > 0:
                    b_cand.Remove(item)
                    rem_track_counter[tk] -= 1
                    authorized_removed_t[tk] += 1
            elif item.GetClass() == "PCB_VIA":
                vk = via_key(b_cand, item)
                if rem_via_counter.get(vk, 0) > 0:
                    b_cand.Remove(item)
                    rem_via_counter[vk] -= 1
                    authorized_removed_v[vk] += 1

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
                "dry_run": True,
                "patch_name": patch.get("patch_name"),
                "target_pcb_sha256": actual_pcb_sha,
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
                    "unconnected": drc_before["unconnected_total"],
                    "schematic_parity": drc_before["schematic_parity_total"],
                },
            }

        # Save pre-refill board & record SHA-256, then run controlled KiCad 9 ZONE_FILLER & record post-refill SHA-256.
        # Always restore exact .kicad_pro and .kicad_dru bytes after pcbnew.SaveBoard() so KiCad's side-effect
        # project file rewrite never mutates locked project/rule configs.
        orig_pro_bytes = pro_p.read_bytes()
        orig_dru_bytes = dru_p.read_bytes()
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

        # Reload saved candidate board to verify exact persisted copper, footprints, rules, and pad-net map
        b_after = pcbnew.LoadBoard(str(cand_stage_pcb))
        t0_orig = Counter(track_key(b_base_orig, t) for t in b_base_orig.GetTracks() if t.GetClass() == "PCB_TRACK")
        v0_orig = Counter(via_key(b_base_orig, v) for v in b_base_orig.GetTracks() if v.GetClass() == "PCB_VIA")
        t1_after = Counter(track_key(b_after, t) for t in b_after.GetTracks() if t.GetClass() == "PCB_TRACK")
        v1_after = Counter(via_key(b_after, v) for v in b_after.GetTracks() if v.GetClass() == "PCB_VIA")

        unauth_tracks = (t0_orig - t1_after) - authorized_removed_t
        unauth_vias = (v0_orig - v1_after) - authorized_removed_v
        unauth_mutated_count = sum(unauth_tracks.values()) + sum(unauth_vias.values())

        fp_before = footprint_map(b_base_orig)
        fp_after = footprint_map(b_after)
        fp_changed = fp_before != fp_after
        pad_net_unchanged = pad_net_digest(b_base_orig) == pad_net_digest(b_after)
        pro_unchanged = sha256_file(cand_stage_pcb.with_suffix(".kicad_pro")) == live_manifest["target_pro_sha256"]
        dru_unchanged = sha256_file(cand_stage_pcb.with_suffix(".kicad_dru")) == live_manifest["target_dru_sha256"]

        new_shorts = drc_after["shorts_total"]
        new_errors = max(0, drc_after["errors_total"] - drc_before["errors_total"])
        new_warnings_total = max(0, drc_after["warnings_total"] - drc_before["warnings_total"])
        per_type_warn_increase = {
            wt: drc_after["warning_types"].get(wt, 0) - drc_before["warning_types"].get(wt, 0)
            for wt in drc_after["warning_types"]
            if drc_after["warning_types"].get(wt, 0) > drc_before["warning_types"].get(wt, 0)
        }
        unconn_regressed = drc_after["unconnected_total"] > drc_before["unconnected_total"]
        new_parity_sigs = drc_after["parity_signatures"] - drc_before["parity_signatures"]

        failed_gates: List[str] = []
        if new_shorts > 0:
            failed_gates.append(f"GATE1_NEW_SHORTS:{new_shorts}")
        if new_errors > 0 or drc_after["errors_total"] > drc_before["errors_total"]:
            failed_gates.append(f"GATE2_NEW_DRC_ERRORS:{drc_before['errors_total']}->{drc_after['errors_total']}")
        if new_warnings_total > 0 or per_type_warn_increase:
            failed_gates.append(f"GATE3_NEW_DRC_WARNINGS:{drc_before['warnings_total']}->{drc_after['warnings_total']}:{per_type_warn_increase}")
        if unconn_regressed:
            failed_gates.append(f"GATE4_UNCONNECTED_REGRESSION:{drc_before['unconnected_total']}->{drc_after['unconnected_total']}")
        if unauth_mutated_count > 0:
            failed_gates.append(f"GATE5_UNAUTHORIZED_COPPER_MUTATION:{unauth_mutated_count}")
        if fp_changed or not pro_unchanged or not dru_unchanged:
            failed_gates.append(f"GATE6_RULES_OR_FOOTPRINTS_CHANGED:fp={fp_changed},pro={not pro_unchanged},dru={not dru_unchanged}")
        if len(new_parity_sigs) > 0 or not pad_net_unchanged:
            failed_gates.append(f"GATE7_NETLIST_PARITY_CHANGED:new_parity={len(new_parity_sigs)},pad_map_ok={pad_net_unchanged}")

        ledger = build_net_ledger(b_base_orig, b_after, drc_before["unconnected_by_net"], drc_after["unconnected_by_net"])

        passed = len(failed_gates) == 0
        output_sha = None
        if passed and output_pcb is not None:
            output_pcb = output_pcb.resolve()
            output_pcb.parent.mkdir(parents=True, exist_ok=True)
            tmp_out = output_pcb.parent / f".{output_pcb.name}.tmp_{os.getpid()}"
            shutil.copy2(cand_stage_pcb, tmp_out)
            os.replace(tmp_out, output_pcb)
            # Copy sidecars ONLY if writing to a distinct output directory/stem where sidecars don't yet exist
            for ext, orig_p in ((".kicad_pro", pro_p), (".kicad_dru", dru_p), (".kicad_sch", sch_p)):
                dst_s = output_pcb.with_suffix(ext)
                if not dst_s.exists():
                    shutil.copy2(orig_p, dst_s)
            output_sha = sha256_file(output_pcb)

        return {
            "status": "PASS" if passed else "FAIL",
            "exit_code": EXIT_PASS if passed else EXIT_FAIL,
            "passed": passed,
            "rolled_back": not passed,
            "failed_gates": failed_gates,
            "patch_schema": schema,
            "patch_name": patch.get("patch_name"),
            "elapsed_s": round(time.time() - t_start, 3),
            "tool_info": cli_info,
            "hashes": {
                "target_pcb_sha256": actual_pcb_sha,
                "target_sch_sha256": live_manifest["target_sch_sha256"],
                "target_pro_sha256": live_manifest["target_pro_sha256"],
                "target_dru_sha256": live_manifest["target_dru_sha256"],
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
                "unauthorized_copper_mutated_count": unauth_mutated_count,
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
            "drc_detail": {
                "before": {k: v for k, v in drc_before.items() if k != "parity_signatures"},
                "after": {k: v for k, v in drc_after.items() if k != "parity_signatures"},
                "new_schematic_parity_conflicts": len(new_parity_sigs),
            },
            "net_ledger": ledger,
        }


def build_cli_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="ZYD HALO EDA-03 Hardened Atomic KiCad 9 Patch Engine (v3)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pe = sub.add_parser("export", help="Export SHA- and manifest-locked v3 patch")
    pe.add_argument("--base", "--target", "--pcb", dest="base", type=Path, required=True, help="Target baseline .kicad_pcb")
    pe.add_argument("--after", type=Path, required=True, help="Modified candidate .kicad_pcb")
    pe.add_argument("--out", type=Path, required=True, help="Output patch JSON path")
    pe.add_argument("--name", default="halo_v3_patch", help="Patch identifier")
    pe.add_argument("--whitelist", type=Path, default=None, help="Optional 00-approved rip-up whitelist JSON")
    pe.add_argument("--lib-root", type=Path, default=None, help="Optional parent directory containing footprints/ and symbols/")

    pa = sub.add_parser("apply", help="Validate target manifest & atomically apply patch with 7-gate rollback")
    pa.add_argument("--target", "--pcb", dest="target", type=Path, required=True, help="Target baseline .kicad_pcb (--target or --pcb)")
    pa.add_argument("--patch", type=Path, required=True, help="Input patch JSON (v3 or v2)")
    pa.add_argument("--out", type=Path, default=None, help="Destination .kicad_pcb (optional when --dry-run is set)")
    pa.add_argument("--nets", default="", help="Optional comma-separated net subset filter")
    pa.add_argument("--lib-root", type=Path, default=None, help="Optional parent directory containing footprints/ and symbols/")
    pa.add_argument("--report", type=Path, default=None, help="Optional JSON audit & per-net ledger report path")
    pa.add_argument("--dry-run", action="store_true", help="Verify SHA/manifest & baseline DRC without writing output")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_cli_parser()
    args = ap.parse_args(argv)
    if args.cmd == "export":
        patch = export_patch_v3(args.base, args.after, args.out, args.name, args.whitelist, args.lib_root)
        print(json.dumps(patch["summary"], indent=2, ensure_ascii=False))
        return EXIT_PASS

    if not args.dry_run and args.out is None:
        print(json.dumps({"status": "FAIL", "exit_code": EXIT_CLI_ERR, "failure_code": "OUT_REQUIRED_UNLESS_DRY_RUN"}, indent=2))
        return EXIT_CLI_ERR

    nf = {x.strip() for x in args.nets.split(",") if x.strip()} or None
    rep = apply_patch_v3(args.target, args.patch, args.out, nf, args.dry_run, args.lib_root)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return int(rep["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
