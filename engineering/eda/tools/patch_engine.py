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
    out_patch.parent.mkdir(parents=True, exist_ok=True)
    out_patch.write_text(json.dumps(patch, indent=2, ensure_ascii=False), encoding="utf-8")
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
) -> Dict[str, Any]:
    """
    Selectively apply a `halo_eda_patch_v1` JSON patch to `target_pcb` (e.g. R5-R6-R2).
    Runs continuous preflight clearance checks against the target board's live copper,
    supports --dry-run and --nets filtering, refills zones, and rolls back automatically
    if native KiCad 9.0.9 DRC regresses!
    """
    patch = json.loads(patch_path.read_text(encoding="utf-8"))
    if patch.get("schema") != "halo_eda_patch_v1":
        raise ValueError(f"Unsupported patch schema: {patch.get('schema')}")

    out_path = output_pcb or target_pcb
    out_path.parent.mkdir(parents=True, exist_ok=True)
    orig_sidecars: Dict[str, bytes] = {}
    for suf in (".kicad_pro", ".kicad_dru"):
        s = target_pcb.with_suffix(suf)
        if s.exists():
            orig_sidecars[suf] = s.read_bytes()
            if out_path.resolve() != target_pcb.resolve():
                out_path.with_suffix(suf).write_bytes(orig_sidecars[suf])

    def _drc_err_count(p: Path) -> Tuple[int, int, int]:
        with tempfile.TemporaryDirectory(prefix="patch_drc_") as td:
            dj = Path(td) / "drc.json"
            subprocess.run(
                [kicad_cli, "pcb", "drc", "--severity-all", "--format", "json", "--output", str(dj), str(p)],
                capture_output=True, text=True, timeout=120,
            )
            d = json.loads(dj.read_text(encoding="utf-8"))
            errs = sum(1 for v in d.get("violations", []) if v.get("severity") == "error")
            shorts = sum(1 for v in d.get("violations", []) if v.get("severity") == "error" and "short" in v.get("type", "").lower())
            unconn = len(d.get("unconnected_items", []))
            return errs, shorts, unconn

    drc_before = _drc_err_count(target_pcb) if verify_drc else (0, 0, 0)
    backup_bytes = target_pcb.read_bytes()

    board = pcbnew.LoadBoard(str(target_pcb))
    bbox = board.GetBoardEdgesBoundingBox()
    outline = (
        round(pcbnew.ToMM(bbox.GetLeft()) + 0.05, 2),
        round(pcbnew.ToMM(bbox.GetTop()) + 0.05, 2),
        round(pcbnew.ToMM(bbox.GetRight()) - 0.05, 2),
        round(pcbnew.ToMM(bbox.GetBottom()) - 0.05, 2),
    )

    # 1. Optional surgical hole_clearance relocations (only if matching old via still exists on target board!)
    relocations_applied = 0
    relocations_skipped = 0
    reloc_vias_set: Set[Tuple[str, float, float]] = set()
    reloc_tracks_set: Set[Tuple[str, str, float, float, float, float]] = set()
    if apply_relocations:
        for rep in patch.get("hole_clearance_repairs", []):
            net = rep["net"]
            if nets_filter and net not in nets_filter:
                continue
            ox, oy = rep["old_pos_mm"]
            nx, ny = rep["new_pos_mm"]
            # Find matching via on target board
            found_via = None
            for item in board.GetTracks():
                if item.GetClass() == "PCB_VIA" and item.GetNetname() == net:
                    p = item.GetPosition()
                    if math.hypot(pcbnew.ToMM(p.x) - ox, pcbnew.ToMM(p.y) - oy) < 0.02:
                        found_via = item
                        break
            if found_via is None:
                relocations_skipped += 1
                continue
            reloc_vias_set.add((net, round(nx, 4), round(ny, 4)))
            if not dry_run:
                found_via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny)))
                # Stretch attached tracks that touched old pos
                for item in list(board.GetTracks()):
                    if item.GetClass() == "PCB_TRACK" and item.GetNetname() == net:
                        s, e = item.GetStart(), item.GetEnd()
                        sx, sy = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
                        ex, ey = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
                        if math.hypot(sx - ox, sy - oy) < 0.02:
                            item.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny)))
                            reloc_tracks_set.add((net, board.GetLayerName(item.GetLayer()), round(nx, 4), round(ny, 4), round(ex, 4), round(ey, 4)))
                        elif math.hypot(ex - ox, ey - oy) < 0.02:
                            item.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny)))
                            reloc_tracks_set.add((net, board.GetLayerName(item.GetLayer()), round(sx, 4), round(sy, 4), round(nx, 4), round(ny, 4)))
            relocations_applied += 1

    idx = SpatialBoardIndex(board, board_outline=outline, safety_margin_mm=0.004)

    # Filter out vias/tracks already handled by relocation stretch
    existing_vias = set(_via_key(v) for v in board.GetTracks() if v.GetClass() == "PCB_VIA")
    existing_tracks = set(_track_key(board, t) for t in board.GetTracks() if t.GetClass() == "PCB_TRACK")

    vias_applied = 0
    vias_skipped_conflict = 0
    vias_skipped_existing = 0
    tracks_applied = 0
    tracks_skipped_conflict = 0
    tracks_skipped_existing = 0
    zones_applied = 0

    for v in patch.get("added_vias", []):
        net = v["net"]
        if nets_filter and net not in nets_filter:
            continue
        x, y = v["pos_mm"]
        diam, drill = v["diameter_mm"], v["drill_mm"]
        vk = (net, round(x, 4), round(y, 4), round(diam, 4), round(drill, 4))
        if vk in existing_vias or (net, round(x, 4), round(y, 4)) in reloc_vias_set:
            vias_skipped_existing += 1
            continue
        net_obj = board.FindNet(net)
        if net_obj is None:
            vias_skipped_conflict += 1
            continue
        if not idx.via_clear(net, x, y, diam / 2.0, drill / 2.0):
            if skip_conflicts:
                vias_skipped_conflict += 1
                continue
            raise RuntimeError(f"Via conflict at ({x},{y}) for net {net}")
        if not dry_run:
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
            via.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(diam))
            via.SetDrill(pcbnew.FromMM(drill))
            via.SetViaType(pcbnew.VIATYPE_THROUGH)
            via.SetNet(net_obj)
            board.Add(via)
        idx.add_via_obs(net, x, y, diam / 2.0, drill / 2.0)
        vias_applied += 1

    for t in patch.get("added_tracks", []):
        net = t["net"]
        if nets_filter and net not in nets_filter:
            continue
        layer = t["layer"]
        li = LAYER_NAME_TO_IDX.get(layer)
        if li is None:
            tracks_skipped_conflict += 1
            continue
        x1, y1 = t["start_mm"]
        x2, y2 = t["end_mm"]
        w = t["width_mm"]
        p1, p2 = (round(x1, 4), round(y1, 4)), (round(x2, 4), round(y2, 4))
        if p2 < p1:
            p1, p2 = p2, p1
        tk = (net, layer, round(w, 4), p1, p2)
        if tk in existing_tracks:
            tracks_skipped_existing += 1
            continue
        net_obj = board.FindNet(net)
        if net_obj is None:
            tracks_skipped_conflict += 1
            continue
        if not idx.segment_clear(net, li, x1, y1, x2, y2, w / 2.0):
            if skip_conflicts:
                tracks_skipped_conflict += 1
                continue
            raise RuntimeError(f"Track conflict on {layer} ({x1},{y1})->({x2},{y2}) for net {net}")
        if not dry_run:
            tr = pcbnew.PCB_TRACK(board)
            tr.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
            tr.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x2), pcbnew.FromMM(y2)))
            tr.SetWidth(pcbnew.FromMM(w))
            tr.SetLayer(LAYER_IDX_TO_PCBNEW[li])
            tr.SetNet(net_obj)
            board.Add(tr)
        idx.add_track_obs(net, li, x1, y1, x2, y2, w / 2.0)
        tracks_applied += 1

    if apply_zones:
        for z in patch.get("added_zones", []):
            net = z["net"]
            if nets_filter and net not in nets_filter:
                continue
            if board.FindNet(net) is None:
                continue
            if not dry_run:
                add_bounded_copper_zone(
                    board, net, z["layer"],
                    [(p[0], p[1]) for p in z["polygon_mm"]],
                    clearance_mm=z.get("clearance_mm", 0.15),
                    min_thickness_mm=z.get("min_thickness_mm", 0.10),
                )
            zones_applied += 1

    rolled_back = False
    drc_after = drc_before
    if not dry_run:
        if zones_applied > 0:
            refill_all_zones(board)
        pcbnew.SaveBoard(str(out_path), board)
        # Restore exact .kicad_pro/.kicad_dru bytes (pcbnew.SaveBoard expands .kicad_pro!)
        for suf, raw in orig_sidecars.items():
            out_path.with_suffix(suf).write_bytes(raw)
        if verify_drc:
            drc_after = _drc_err_count(out_path)
            if drc_after[1] > 0 or drc_after[0] > drc_before[0]:
                # Automatic rollback on any short or DRC error regression!
                if out_path.resolve() == target_pcb.resolve():
                    target_pcb.write_bytes(backup_bytes)
                else:
                    out_path.write_bytes(backup_bytes)
                rolled_back = True

    return {
        "dry_run": dry_run,
        "target_pcb": str(target_pcb),
        "output_pcb": str(out_path),
        "patch_name": patch.get("patch_name"),
        "nets_filter": sorted(nets_filter) if nets_filter else None,
        "applied": {
            "relocations": relocations_applied,
            "vias": vias_applied,
            "tracks": tracks_applied,
            "zones": zones_applied,
        },
        "skipped": {
            "relocations_missing_old_via": relocations_skipped,
            "vias_existing": vias_skipped_existing,
            "vias_conflict": vias_skipped_conflict,
            "tracks_existing": tracks_skipped_existing,
            "tracks_conflict": tracks_skipped_conflict,
        },
        "drc_before_err_short_unconn": list(drc_before),
        "drc_after_err_short_unconn": list(drc_after),
        "rolled_back": rolled_back,
        "passed": not rolled_back,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="ZYD HALO Selective Patch Engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("export")
    p_exp.add_argument("--before", type=Path, required=True)
    p_exp.add_argument("--after", type=Path, required=True)
    p_exp.add_argument("--out", type=Path, required=True)
    p_exp.add_argument("--name", default="halo_eda_patch")
    p_exp.add_argument("--region", default=None)

    p_app = sub.add_parser("apply")
    p_app.add_argument("--target", type=Path, required=True)
    p_app.add_argument("--patch", type=Path, required=True)
    p_app.add_argument("--out", type=Path, default=None)
    p_app.add_argument("--nets", default=None, help="Comma-separated net filter")
    p_app.add_argument("--dry-run", action="store_true")
    p_app.add_argument("--no-zones", action="store_true")
    p_app.add_argument("--no-relocations", action="store_true")
    p_app.add_argument("--no-drc", action="store_true")

    args = ap.parse_args()
    if args.cmd == "export":
        reg = tuple(float(v) for v in args.region.split(",")) if args.region else None
        res = export_patch(args.before, args.after, args.out, args.name, reg)
        print(json.dumps(res["summary"], indent=2))
        return 0
    else:
        nf = set(args.nets.split(",")) if args.nets else None
        res = apply_patch(
            args.target, args.patch, args.out,
            nets_filter=nf, dry_run=args.dry_run,
            apply_zones=not args.no_zones,
            apply_relocations=not args.no_relocations,
            verify_drc=not args.no_drc,
        )
        print(json.dumps(res, indent=2))
        return 0 if res["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
