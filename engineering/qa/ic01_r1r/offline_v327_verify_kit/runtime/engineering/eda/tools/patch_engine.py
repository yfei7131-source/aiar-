#!/usr/bin/env python3
"""
ZYD HALO EDA-01 — Selective Portable Engineering Patch Engine (halo_eda_patch_v1).

Enables Agent 0 to selectively apply verified routing, escape vias, copper zones,
and surgical hole_clearance via relocations from EDA-01 benchmarks onto an active
master PCB (e.g. R5-R6-R2) WITHOUT merging test PCBs directly.

Features:
  - Exports exact delta (added tracks, added vias, added zones, relocated vias, moved footprints)
  - Preflight conflict checking against target board's live geometry before writing
  - Selective --nets filtering & --dry-run preview
  - Automatic backup + zone refill + native KiCad 9.0.9 DRC gate + rollback on regression
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pcbnew

from router_6l_hdi import (
    COPPER_LAYERS,
    LAYER_IDX_TO_PCBNEW,
    LAYER_NAME_TO_IDX,
    SpatialBoardIndex,
    add_bounded_copper_zone,
    refill_all_zones,
)


def _sha256(p: Path) -> Optional[str]:
    if not p.exists():
        return None
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _track_key(b: pcbnew.BOARD, t: Any) -> Tuple[Any, ...]:
    s, e = t.GetStart(), t.GetEnd()
    p1 = (round(pcbnew.ToMM(s.x), 4), round(pcbnew.ToMM(s.y), 4))
    p2 = (round(pcbnew.ToMM(e.x), 4), round(pcbnew.ToMM(e.y), 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (t.GetNetname(), b.GetLayerName(t.GetLayer()), round(pcbnew.ToMM(t.GetWidth()), 4), p1, p2)


def _via_key(v: Any) -> Tuple[Any, ...]:
    p = v.GetPosition()
    return (
        v.GetNetname(),
        round(pcbnew.ToMM(p.x), 4),
        round(pcbnew.ToMM(p.y), 4),
        round(pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)), 4),
        round(pcbnew.ToMM(v.GetDrill()), 4),
    )


def export_patch(
    before_pcb: Path,
    after_pcb: Path,
    out_patch: Path,
    patch_name: str = "halo_eda_patch",
    region: Optional[Tuple[float, float, float, float]] = None,
    hole_repairs: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    b0 = pcbnew.LoadBoard(str(before_pcb))
    b1 = pcbnew.LoadBoard(str(after_pcb))

    t0 = Counter(_track_key(b0, t) for t in b0.GetTracks() if t.GetClass() == "PCB_TRACK")
    t1 = Counter(_track_key(b1, t) for t in b1.GetTracks() if t.GetClass() == "PCB_TRACK")
    v0 = Counter(_via_key(v) for v in b0.GetTracks() if v.GetClass() == "PCB_VIA")
    v1 = Counter(_via_key(v) for v in b1.GetTracks() if v.GetClass() == "PCB_VIA")

    added_tracks = []
    for (net, layer, width, p1, p2), cnt in sorted((t1 - t0).items()):
        for _ in range(cnt):
            added_tracks.append({
                "net": net,
                "layer": layer,
                "width_mm": width,
                "start_mm": [p1[0], p1[1]],
                "end_mm": [p2[0], p2[1]],
            })

    removed_tracks = []
    for (net, layer, width, p1, p2), cnt in sorted((t0 - t1).items()):
        for _ in range(cnt):
            removed_tracks.append({
                "net": net,
                "layer": layer,
                "width_mm": width,
                "start_mm": [p1[0], p1[1]],
                "end_mm": [p2[0], p2[1]],
            })

    added_vias = []
    for (net, x, y, diam, drill), cnt in sorted((v1 - v0).items()):
        for _ in range(cnt):
            added_vias.append({
                "net": net,
                "pos_mm": [x, y],
                "diameter_mm": diam,
                "drill_mm": drill,
            })

    removed_vias = []
    for (net, x, y, diam, drill), cnt in sorted((v0 - v1).items()):
        for _ in range(cnt):
            removed_vias.append({
                "net": net,
                "pos_mm": [x, y],
                "diameter_mm": diam,
                "drill_mm": drill,
            })

    z0_sigs = set()
    for z in b0.Zones():
        z0_sigs.add((z.GetNetname(), tuple(b0.GetLayerName(l) for l in z.GetLayerSet().CuStack())))
    added_zones = []
    for z in b1.Zones():
        if z.GetIsRuleArea():
            continue
        layers = [b1.GetLayerName(l) for l in z.GetLayerSet().CuStack()]
        sig = (z.GetNetname(), tuple(layers))
        if sig in z0_sigs:
            continue
        poly = []
        op = z.Outline()
        if op.OutlineCount() > 0:
            c = op.Outline(0)
            for i in range(c.PointCount()):
                pt = c.GetPoint(i)
                poly.append([round(pcbnew.ToMM(pt.x), 4), round(pcbnew.ToMM(pt.y), 4)])
        added_zones.append({
            "net": z.GetNetname(),
            "layer": layers[0] if layers else "In2.Cu",
            "clearance_mm": round(pcbnew.ToMM(z.GetLocalClearance()), 4),
            "min_thickness_mm": round(pcbnew.ToMM(z.GetMinThickness()), 4),
            "polygon_mm": poly,
        })

    # Footprint moves
    fp0 = {f.GetReference(): (round(pcbnew.ToMM(f.GetPosition().x), 4),
                              round(pcbnew.ToMM(f.GetPosition().y), 4),
                              round(f.GetOrientationDegrees(), 2))
           for f in b0.GetFootprints()}
    moved_fps = []
    for f in b1.GetFootprints():
        ref = f.GetReference()
        cur = (round(pcbnew.ToMM(f.GetPosition().x), 4),
               round(pcbnew.ToMM(f.GetPosition().y), 4),
               round(f.GetOrientationDegrees(), 2))
        if ref in fp0 and fp0[ref] != cur:
            moved_fps.append({
                "ref": ref,
                "old_pos_mm": [fp0[ref][0], fp0[ref][1]],
                "old_rot_deg": fp0[ref][2],
                "new_pos_mm": [cur[0], cur[1]],
                "new_rot_deg": cur[2],
            })

    patch = {
        "schema": "halo_eda_patch_v1",
        "patch_name": patch_name,
        "region_mm": list(region) if region else None,
        "baseline_pcb": before_pcb.name,
        "baseline_pcb_sha256": _sha256(before_pcb),
        "baseline_dru_sha256": _sha256(before_pcb.with_suffix(".kicad_dru")),
        "baseline_pro_sha256": _sha256(before_pcb.with_suffix(".kicad_pro")),
        "after_pcb_sha256": _sha256(after_pcb),
        "summary": {
            "added_tracks": len(added_tracks),
            "added_vias": len(added_vias),
            "added_zones": len(added_zones),
            "removed_or_relocated_tracks": len(removed_tracks),
            "removed_or_relocated_vias": len(removed_vias),
            "moved_footprints": len(moved_fps),
            "hole_clearance_repairs": len(hole_repairs or []),
            "nets_touched": sorted(set(
                [t["net"] for t in added_tracks] +
                [v["net"] for v in added_vias] +
                [z["net"] for z in added_zones]
            )),
        },
        "hole_clearance_repairs": hole_repairs or [],
        "moved_footprints": moved_fps,
        "added_zones": added_zones,
        "added_vias": added_vias,
        "added_tracks": added_tracks,
        "removed_vias_for_relocation": removed_vias,
        "removed_tracks_for_relocation": removed_tracks,
    }
    import sys as _sys
    _v3_dir = Path(__file__).resolve().parents[1] / "EDA-03" / "tools"
    if str(_v3_dir) not in _sys.path:
        _sys.path.insert(0, str(_v3_dir))
    import halo_trust_core as _htc
    _htc.safe_write_auxiliary_file(
        out_patch,
        json.dumps(patch, indent=2, ensure_ascii=False),
        input_paths=[before_pcb, after_pcb],
        purpose="legacy_export_patch",
    )
    return patch


def apply_patch(
    target_pcb: Path,
    patch_path: Path,
    output_pcb: Optional[Path] = None,
    nets_filter: Optional[Set[str]] = None,
    dry_run: bool = False,
    skip_conflicts: bool = True,
    apply_relocations: bool = True,
    apply_zones: bool = True,
    verify_drc: bool = True,
    kicad_cli: str = "kicad-cli",
    target_manifest_path: Optional[Path] = None,
    auth_manifest_path: Optional[Path] = None,
    trusted_baseline_path: Optional[Path] = None,
    explicit_lib_root: Optional[Path] = None,
    replay_ledger_path: Optional[Path] = None,
    isolated_test_mode: bool = False,
    isolated_test_trust_root: Optional[Path] = None,
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    IC01-R1-C Security Lockdown: Legacy EDA-01 `patch_engine.py` apply entrypoint is strictly delegated to
    `halo_patch_engine_v3.py` (`v3.2.0`) so NO alternative CLI, default, or `--no-drc` flag can bypass V311-TRUST-01/CLI-02.
    """
    import sys as _sys
    _v3_dir = Path(__file__).resolve().parent.parent / "EDA-03" / "tools"
    if str(_v3_dir) not in _sys.path:
        _sys.path.insert(0, str(_v3_dir))
    import halo_patch_engine_v3 as _hp3

    if not verify_drc:
        return {
            "status": "FAIL",
            "exit_code": _hp3.EXIT_FAIL,
            "passed": False,
            "rolled_back": False,
            "failure_code": "DRC_BYPASS_PROHIBITED",
            "detail": "Bypassing DRC (`--no-drc`) is strictly prohibited under HALO v3.2.0.",
        }
    return _hp3.apply_patch_v3(
        target_pcb=target_pcb,
        patch_path=patch_path,
        output_pcb=output_pcb,
        nets_filter=nets_filter,
        dry_run=dry_run,
        explicit_lib_root=explicit_lib_root,
        target_manifest_path=target_manifest_path,
        auth_manifest_path=auth_manifest_path,
        trusted_baseline_path=trusted_baseline_path,
        replay_ledger_path=replay_ledger_path,
        isolated_test_mode=isolated_test_mode,
        isolated_test_trust_root=isolated_test_trust_root,
        platform_admission_path=platform_admission_path,
        formal_target_clearance_path=formal_target_clearance_path,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root,
        replay_checkpoint_path=replay_checkpoint_path,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="ZYD HALO Selective Patch Engine (apply locked to HALO v3.2.0)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("export")
    p_exp.add_argument("--before", type=Path, required=True)
    p_exp.add_argument("--after", type=Path, required=True)
    p_exp.add_argument("--out", type=Path, required=True)
    p_exp.add_argument("--name", default="halo_eda_patch")
    p_exp.add_argument("--region", default=None)

    p_app = sub.add_parser("apply")
    p_app.add_argument("--target", "--pcb", dest="target", type=Path, required=True)
    p_app.add_argument("--patch", type=Path, required=True)
    p_app.add_argument("--target-manifest", "--manifest", dest="target_manifest", type=Path, required=True)
    p_app.add_argument("--auth-manifest", "--whitelist", dest="auth_manifest", type=Path, default=None)
    p_app.add_argument("--trusted-baseline", dest="trusted_baseline", type=Path, default=None)
    p_app.add_argument("--platform-admission", dest="platform_admission", type=Path, default=None)
    p_app.add_argument("--formal-target-clearance", dest="formal_target_clearance", type=Path, default=None)
    p_app.add_argument("--replay-ledger", dest="replay_ledger", type=Path, default=None)
    p_app.add_argument("--replay-checkpoint", dest="replay_checkpoint", type=Path, default=None)
    p_app.add_argument("--isolated-test-mode", action="store_true")
    p_app.add_argument("--isolated-test-trust-root", dest="isolated_test_trust_root", type=Path, default=None)
    p_app.add_argument("--isolated-test-qa-trust-root", dest="isolated_test_qa_trust_root", type=Path, default=None)
    p_app.add_argument("--out", type=Path, default=None)
    p_app.add_argument("--nets", default=None, help="Comma-separated net filter")
    p_app.add_argument("--lib-root", type=Path, default=None)
    p_app.add_argument("--dry-run", action="store_true")

    args = ap.parse_args()
    if args.cmd == "export":
        reg = tuple(float(v) for v in args.region.split(",")) if args.region else None
        try:
            res = export_patch(args.before, args.after, args.out, args.name, reg)
        except PermissionError as exc:
            print(json.dumps({"status": "FAIL", "exit_code": 1, "failure_code": "AUX_OUTPUT_WRITE_REJECTED", "detail": str(exc)}, indent=2, ensure_ascii=False))
            return 1
        print(json.dumps(res["summary"], indent=2))
        return 0
    nf = {x.strip() for x in args.nets.split(",") if x.strip()} if args.nets else None
    res = apply_patch(
        args.target,
        args.patch,
        args.out,
        nets_filter=nf,
        dry_run=args.dry_run,
        target_manifest_path=args.target_manifest,
        auth_manifest_path=args.auth_manifest,
        trusted_baseline_path=args.trusted_baseline,
        explicit_lib_root=args.lib_root,
        replay_ledger_path=args.replay_ledger,
        isolated_test_mode=args.isolated_test_mode,
        isolated_test_trust_root=args.isolated_test_trust_root,
        platform_admission_path=args.platform_admission,
        formal_target_clearance_path=args.formal_target_clearance,
        isolated_test_qa_trust_root=args.isolated_test_qa_trust_root,
        replay_checkpoint_path=args.replay_checkpoint,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return int(res.get("exit_code", 1))


if __name__ == "__main__":
    raise SystemExit(main())
