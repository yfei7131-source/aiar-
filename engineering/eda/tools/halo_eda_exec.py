#!/usr/bin/env python3
"""
ZYD HALO EDA-01 — Unified Reusable EDA Execution CLI & Python API for Agent 0.

Runs natively on KiCad 9.0.9 (WSL / Linux `python3` with `pcbnew` + `kicad-cli`),
preserving KiCad 9 file format compatibility, zero-deletion invariants, native DRC/ERC
gates, and mechanical envelope compliance.

Subcommands:
  probe         Empirical capability probe of local KiCad & EasyEDA binaries
  inspect       Inspect board structure, layers, footprints, and region ratlines
  check-mech    Verify board against Agent 4 / R5-R6-R1 mechanical constraints
  check-drc     Verify before/after via Agent 1 QA hook or native KiCad 9.0.9 DRC/ERC
  place         Transactionally move/rotate a footprint with mechanical + DRC rollback
  route-region  Execute 6-layer HDI routing, escape, copper zones, and hole_clearance repair
  export-patch  Export portable selective JSON patch (`halo_eda_patch_v1`)
  apply-patch   Selectively apply JSON patch onto target PCB (dry-run / net-filter / rollback)
  edit-sch      Safe schematic net-label / property inspection & surgical edit with ERC gate
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pcbnew

from mechanical_guard import check_board_mechanical
from patch_engine import apply_patch, export_patch
from qa_bridge import (
    count_unconnected_in_region,
    detect_agent1_interface,
    run_native_kicad_drc,
    run_native_kicad_erc,
    verify_before_after,
)
from router_6l_hdi import execute_region_routing


def cmd_probe(args: argparse.Namespace) -> int:
    kicad_cli = shutil.which("kicad-cli")
    ver = None
    if kicad_cli:
        r = subprocess.run([kicad_cli, "--version"], capture_output=True, text=True, timeout=15)
        ver = (r.stdout or r.stderr).strip().splitlines()[0]
    a1 = detect_agent1_interface(args.qa_repo)
    rep = {
        "primary_engine": "KiCad 9.0.9 Native (pcbnew + kicad-cli)",
        "pcbnew_version": pcbnew.Version(),
        "kicad_cli_path": kicad_cli,
        "kicad_cli_version": ver,
        "capabilities": {
            "load_save_kicad9_format": True,
            "placement_move_rotate_flip": True,
            "track_via_creation": True,
            "zone_creation_and_fill": hasattr(pcbnew, "ZONE_FILLER"),
            "specctra_dsn_export": hasattr(pcbnew, "ExportSpecctraDSN"),
            "specctra_ses_import": hasattr(pcbnew, "ImportSpecctraSES"),
            "native_drc_erc_cli": bool(kicad_cli),
            "headless_zero_gui": True,
        },
        "agent1_qa_interface": a1,
    }
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    board = pcbnew.LoadBoard(str(args.pcb))
    bbox = board.GetBoardEdgesBoundingBox()
    region = tuple(float(v) for v in args.region.split(",")) if args.region else None

    fps = list(board.GetFootprints())
    tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    zones = list(board.Zones())
    cu_layers = [board.GetLayerName(l) for l in board.GetEnabledLayers().CuStack()]

    layer_counts = Counter(board.GetLayerName(t.GetLayer()) for t in tracks)
    reg_fps = []
    if region:
        xmin, ymin, xmax, ymax = region
        for f in fps:
            px, py = pcbnew.ToMM(f.GetPosition().x), pcbnew.ToMM(f.GetPosition().y)
            if xmin <= px <= xmax and ymin <= py <= ymax:
                reg_fps.append({
                    "ref": f.GetReference(),
                    "value": f.GetValue(),
                    "layer": board.GetLayerName(f.GetLayer()),
                    "pos_mm": [round(px, 3), round(py, 3)],
                    "pads": len(list(f.Pads())),
                })

    drc_summary = None
    reg_unconn = None
    if args.with_drc:
        with tempfile.TemporaryDirectory(prefix="halo_insp_") as td:
            dj = Path(td) / "drc.json"
            drc_summary = run_native_kicad_drc(args.pcb, dj)
            reg_unconn = count_unconnected_in_region(dj, region)

    out = {
        "pcb": str(args.pcb),
        "board_bbox_mm": [
            round(pcbnew.ToMM(bbox.GetLeft()), 3),
            round(pcbnew.ToMM(bbox.GetTop()), 3),
            round(pcbnew.ToMM(bbox.GetRight()), 3),
            round(pcbnew.ToMM(bbox.GetBottom()), 3),
        ],
        "copper_layers": cu_layers,
        "counts": {
            "footprints": len(fps),
            "tracks": len(tracks),
            "vias": len(vias),
            "zones": len(zones),
            "zones_filled": sum(1 for z in zones if z.IsFilled()),
        },
        "tracks_per_layer": dict(layer_counts),
        "region_mm": list(region) if region else None,
        "region_footprints_count": len(reg_fps) if region else None,
        "drc_summary": drc_summary,
        "region_unconnected": reg_unconn,
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_check_mech(args: argparse.Namespace) -> int:
    reg = tuple(float(v) for v in args.region.split(",")) if args.region else None
    rep = check_board_mechanical(args.pcb, args.mech_spec, reg)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0 if rep["passed"] else 2


def cmd_check_drc(args: argparse.Namespace) -> int:
    reg = tuple(float(v) for v in args.region.split(",")) if args.region else None
    rep = verify_before_after(
        args.before, args.after, args.out_dir, reg,
        args.qa_repo, args.kicad_cli,
        allow_track_modifications=args.allow_track_mod,
        allow_via_relocations=args.allow_via_reloc,
    )
    (args.out_dir / "qa_diff_report.json").write_text(
        json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "agent1_status": rep["agent1_interface"]["status"],
        "gate_passed": rep["gate_passed"],
        "gate_failures": rep["gate_failures"],
        "drc_errors_before_after": [rep["drc_before"].get("errors"), rep["drc_after"].get("errors")],
        "drc_shorts_after": rep["drc_after"].get("shorts"),
        "unconnected_total_before_after": [rep["drc_before"].get("unconnected"), rep["drc_after"].get("unconnected")],
        "region_unconnected_before_after": [rep["region_unconnected_before"], rep["region_unconnected_after"]],
    }, indent=2, ensure_ascii=False))
    return 0 if rep["gate_passed"] else 2


def cmd_place(args: argparse.Namespace) -> int:
    """Transactional footprint move/rotate with mechanical + native DRC rollback."""
    out_pcb = args.out or args.pcb
    out_pcb.parent.mkdir(parents=True, exist_ok=True)
    orig_sidecars = {}
    for suf in (".kicad_pro", ".kicad_dru"):
        s = args.pcb.with_suffix(suf)
        if s.exists():
            orig_sidecars[suf] = s.read_bytes()
            if out_pcb.resolve() != args.pcb.resolve():
                out_pcb.with_suffix(suf).write_bytes(orig_sidecars[suf])

    backup = args.pcb.read_bytes()
    with tempfile.TemporaryDirectory(prefix="place_drc_") as td:
        d0 = run_native_kicad_drc(args.pcb, Path(td) / "d0.json")
        board = pcbnew.LoadBoard(str(args.pcb))
        fp = board.FindFootprintByReference(args.ref)
        if fp is None:
            print(json.dumps({"ok": False, "error": f"Footprint not found: {args.ref}"}))
            return 2
        old_pos = [round(pcbnew.ToMM(fp.GetPosition().x), 4), round(pcbnew.ToMM(fp.GetPosition().y), 4)]
        old_rot = round(fp.GetOrientationDegrees(), 2)
        nx = old_pos[0] + args.dx if args.x is None else args.x
        ny = old_pos[1] + args.dy if args.y is None else args.y
        nrot = old_rot if args.rot is None else args.rot
        if not args.dry_run:
            fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny)))
            fp.SetOrientationDegrees(nrot)
            pcbnew.SaveBoard(str(out_pcb), board)
            for suf, raw in orig_sidecars.items():
                out_pcb.with_suffix(suf).write_bytes(raw)
            mech = check_board_mechanical(out_pcb, args.mech_spec)
            d1 = run_native_kicad_drc(out_pcb, Path(td) / "d1.json")
            regressed = (not mech["passed"]) or (d1.get("shorts", 1) > 0) or (d1.get("errors", 999) > d0.get("errors", 0))
            if regressed and not args.no_rollback:
                out_pcb.write_bytes(backup)
                print(json.dumps({
                    "ok": False, "rolled_back": True, "ref": args.ref,
                    "old_pos_mm": old_pos, "attempted_pos_mm": [nx, ny],
                    "mech_passed": mech["passed"], "mech_violations": mech["violations"],
                    "drc_errors_before_after": [d0.get("errors"), d1.get("errors")],
                    "drc_shorts_after": d1.get("shorts"),
                }, indent=2, ensure_ascii=False))
                return 2
            print(json.dumps({
                "ok": True, "rolled_back": False, "ref": args.ref,
                "old_pos_mm": old_pos, "new_pos_mm": [nx, ny],
                "old_rot_deg": old_rot, "new_rot_deg": nrot,
                "mech_passed": mech["passed"],
                "drc_errors_before_after": [d0.get("errors"), d1.get("errors")],
            }, indent=2, ensure_ascii=False))
            return 0
        else:
            print(json.dumps({
                "ok": True, "dry_run": True, "ref": args.ref,
                "old_pos_mm": old_pos, "planned_pos_mm": [nx, ny],
                "old_rot_deg": old_rot, "planned_rot_deg": nrot,
            }, indent=2, ensure_ascii=False))
            return 0


def cmd_route_region(args: argparse.Namespace) -> int:
    region = tuple(float(v) for v in args.region.split(","))
    target_nets = set(args.nets.split(",")) if args.nets else None
    exclude_nets = set(args.exclude_nets.split(",")) if args.exclude_nets else None
    gnd_zones = [l.strip() for l in args.add_gnd_zones.split(",") if l.strip()] if args.add_gnd_zones else None

    res = execute_region_routing(
        input_pcb=args.input,
        output_pcb=args.output,
        region=region,
        search_margin_mm=args.search_margin,
        target_nets=target_nets,
        exclude_nets=exclude_nets,
        add_gnd_zone_layers=gnd_zones,
        repair_hole_clearance=args.repair_hole_clearance,
        grid_step_mm=args.grid_step,
        max_states=args.max_states,
        kicad_cli=args.kicad_cli,
    )
    mech = check_board_mechanical(args.output, args.mech_spec, region=region)
    res["mechanical_guard_region"] = {
        "passed": mech["passed"],
        "violation_count": mech["violation_count"],
        "height_zone_summary": mech["height_zone_summary"],
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.export_patch:
        export_patch(
            args.input, args.output, args.export_patch,
            patch_name=args.patch_name or args.output.stem,
            region=region,
            hole_repairs=res.get("hole_clearance_repairs", []),
        )
    print(json.dumps({
        "output_pcb": res["output_pcb"],
        "routes_committed": res["routes_committed"],
        "plane_stitched_vias": res["plane_stitched_vias"],
        "zones_added": len(res["zones_added"]),
        "hole_clearance_repairs": len(res["hole_clearance_repairs"]),
        "unrouted_in_budget": len(res["unrouted_in_budget"]),
        "drc_errors_before_after": [res["drc_errors_before"], res["drc_errors_after"]],
        "drc_shorts_after": res["drc_shorts_after"],
        "unconnected_total_before_after": [res["unconnected_total_before"], res["unconnected_total_after"]],
        "mechanical_passed": mech["passed"],
    }, indent=2, ensure_ascii=False))
    ok = (res["drc_shorts_after"] == 0 and res["drc_errors_after"] <= res["drc_errors_before"] and mech["passed"])
    return 0 if ok else 2


def cmd_edit_sch(args: argparse.Namespace) -> int:
    """Safe programmatic KiCad 9 schematic audit & property/label edit with native ERC verification."""
    text = args.sch.read_text(encoding="utf-8")
    out_sch = args.out or args.sch
    with tempfile.TemporaryDirectory(prefix="sch_erc_") as td:
        erc0 = run_native_kicad_erc(args.sch, Path(td) / "erc0.json", args.kicad_cli)
        labels = re.findall(r'\((?:global_label|label)\s+"([^"]+)"', text)
        refs = re.findall(r'\(property\s+"Reference"\s+"([^"]+)"', text)
        changed = False
        new_text = text
        if args.rename_label:
            old_l, new_l = args.rename_label.split("=", 1)
            pat = re.compile(rf'(\((?:global_label|label)\s+")({re.escape(old_l)})(")')
            new_text, n_sub = pat.subn(rf'\g<1>{new_l}\g<3>', new_text)
            changed = n_sub > 0
        if changed and not args.dry_run:
            out_sch.parent.mkdir(parents=True, exist_ok=True)
            out_sch.write_text(new_text, encoding="utf-8")
            erc1 = run_native_kicad_erc(out_sch, Path(td) / "erc1.json", args.kicad_cli)
        else:
            erc1 = erc0
        print(json.dumps({
            "sch": str(args.sch),
            "out": str(out_sch),
            "dry_run": args.dry_run,
            "changed": changed,
            "label_count": len(labels),
            "unique_labels": len(set(labels)),
            "reference_properties": len(refs),
            "erc_before": {"errors": erc0.get("errors"), "warnings": erc0.get("warnings")},
            "erc_after": {"errors": erc1.get("errors"), "warnings": erc1.get("warnings")},
        }, indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="ZYD HALO EDA-01 Unified Execution CLI (KiCad 9.0.9 Native)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("probe")
    p.add_argument("--qa-repo", type=Path, default=None)
    p.set_defaults(func=cmd_probe)

    p = sub.add_parser("inspect")
    p.add_argument("pcb", type=Path)
    p.add_argument("--region", default=None)
    p.add_argument("--with-drc", action="store_true")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("check-mech")
    p.add_argument("pcb", type=Path)
    p.add_argument("--mech-spec", type=Path, default=None)
    p.add_argument("--region", default=None)
    p.add_argument("--out", type=Path, default=None)
    p.set_defaults(func=cmd_check_mech)

    p = sub.add_parser("check-drc")
    p.add_argument("--before", type=Path, required=True)
    p.add_argument("--after", type=Path, required=True)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--region", default=None)
    p.add_argument("--qa-repo", type=Path, default=None)
    p.add_argument("--kicad-cli", default="kicad-cli")
    p.add_argument("--allow-track-mod", type=int, default=0)
    p.add_argument("--allow-via-reloc", type=int, default=0)
    p.set_defaults(func=cmd_check_drc)

    p = sub.add_parser("place")
    p.add_argument("pcb", type=Path)
    p.add_argument("--ref", required=True)
    p.add_argument("--x", type=float, default=None)
    p.add_argument("--y", type=float, default=None)
    p.add_argument("--dx", type=float, default=0.0)
    p.add_argument("--dy", type=float, default=0.0)
    p.add_argument("--rot", type=float, default=None)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--mech-spec", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-rollback", action="store_true")
    p.set_defaults(func=cmd_place)

    p = sub.add_parser("route-region")
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--region", required=True, help="xmin,ymin,xmax,ymax in mm")
    p.add_argument("--search-margin", type=float, default=1.0)
    p.add_argument("--nets", default=None)
    p.add_argument("--exclude-nets", default=None)
    p.add_argument("--add-gnd-zones", default=None, help="Comma-separated inner layers e.g. In2.Cu")
    p.add_argument("--repair-hole-clearance", action="store_true")
    p.add_argument("--grid-step", type=float, default=0.05)
    p.add_argument("--max-states", type=int, default=45000)
    p.add_argument("--mech-spec", type=Path, default=None)
    p.add_argument("--report", type=Path, default=None)
    p.add_argument("--export-patch", type=Path, default=None)
    p.add_argument("--patch-name", default=None)
    p.add_argument("--kicad-cli", default="kicad-cli")
    p.set_defaults(func=cmd_route_region)

    p = sub.add_parser("export-patch")
    p.add_argument("--before", type=Path, required=True)
    p.add_argument("--after", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--name", default="halo_eda_patch")
    p.add_argument("--region", default=None)
    p.set_defaults(func=lambda a: (
        print(json.dumps(export_patch(a.before, a.after, a.out, a.name,
                                      tuple(float(v) for v in a.region.split(",")) if a.region else None)["summary"], indent=2))
        or 0
    ))

    p = sub.add_parser("apply-patch")
    p.add_argument("--target", "--pcb", dest="target", type=Path, required=True)
    p.add_argument("--patch", type=Path, required=True)
    p.add_argument("--target-manifest", "--manifest", dest="target_manifest", type=Path, required=True)
    p.add_argument("--auth-manifest", "--whitelist", dest="auth_manifest", type=Path, default=None)
    p.add_argument("--trusted-baseline", dest="trusted_baseline", type=Path, default=None)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--nets", default=None)
    p.add_argument("--lib-root", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=lambda a: (
        (lambda r: (print(json.dumps(r, indent=2, ensure_ascii=False)), int(r.get("exit_code", 1)))[1])(
            apply_patch(
                a.target, a.patch, a.out,
                nets_filter={x.strip() for x in a.nets.split(",") if x.strip()} if a.nets else None,
                dry_run=a.dry_run,
                target_manifest_path=a.target_manifest,
                auth_manifest_path=a.auth_manifest,
                trusted_baseline_path=a.trusted_baseline,
                explicit_lib_root=a.lib_root,
            )
        )
    ))

    p = sub.add_parser("edit-sch")
    p.add_argument("sch", type=Path)
    p.add_argument("--rename-label", default=None, help="OLD=NEW")
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--kicad-cli", default="kicad-cli")
    p.set_defaults(func=cmd_edit_sch)

    return ap


def main() -> int:
    ap = build_parser()
    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
