#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-C) — Unified Reusable EDA Execution CLI & Python API (`halo_eda_exec.py` v3.2.0).

V311-CLI-02 Security Closure:
  - Read-only inspection subcommands (`probe`, `inspect`, `check-mech`, `check-drc`, `export-patch`)
    NEVER mutate target PCB or schematic files.
  - ALL mutation subcommands (`apply-patch`, `place`, `edit-sch`, `route-region`) unconditionally enforce
    the unified HALO v3.2.0 7-stage pipeline:
      Input Validation -> Ed25519 Trust Root & Anti-Replay Auth -> Isolated Stage Copy ->
      Scope & Mechanical Validation -> Native KiCad 9.0.9 DRC/ERC/Parity Gates ->
      Multi-File Atomic Transaction Commit -> Post-Execution Audit.
  - `--no-rollback` and `--no-drc` bypass flags have been permanently removed.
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

_EDA03_TOOLS = Path(__file__).resolve().parent.parent / "EDA-03" / "tools"
if str(_EDA03_TOOLS) not in sys.path:
    sys.path.insert(0, str(_EDA03_TOOLS))
import halo_trust_core as htc  # noqa: E402
from halo_unified_mutations import (  # noqa: E402
    governed_edit_schematic_v320,
    governed_place_footprint_v320,
    governed_route_region_v320,
)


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
    if args.out:
        ok_a, err_a, det_a = htc.validate_auxiliary_output_path(
            args.out, input_paths=[args.pcb, args.mech_spec], purpose="check_mech_report"
        )
        if not ok_a:
            print(json.dumps({"status": "FAIL", "exit_code": 1, "engine_version": htc.ENGINE_VERSION, "failure_code": err_a, "detail": det_a}, indent=2, ensure_ascii=False))
            return 1
    reg = tuple(float(v) for v in args.region.split(",")) if args.region else None
    rep = check_board_mechanical(args.pcb, args.mech_spec, reg)
    if args.out:
        htc.safe_write_auxiliary_file(
            args.out, json.dumps(rep, indent=2, ensure_ascii=False),
            input_paths=[args.pcb, args.mech_spec], purpose="check_mech_report",
        )
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0 if rep["passed"] else 2


def cmd_check_drc(args: argparse.Namespace) -> int:
    ok_d, err_d, det_d = htc.validate_auxiliary_output_path(
        args.out_dir / "qa_diff_report.json", input_paths=[args.before, args.after], purpose="qa_diff_out_dir"
    )
    if not ok_d:
        print(json.dumps({"status": "FAIL", "exit_code": 1, "engine_version": htc.ENGINE_VERSION, "failure_code": err_d, "detail": det_d}, indent=2, ensure_ascii=False))
        return 1
    reg = tuple(float(v) for v in args.region.split(",")) if args.region else None
    rep = verify_before_after(
        args.before, args.after, args.out_dir, reg,
        args.qa_repo, args.kicad_cli,
        allow_track_modifications=args.allow_track_mod,
        allow_via_relocations=args.allow_via_reloc,
    )
    htc.safe_write_auxiliary_file(
        args.out_dir / "qa_diff_report.json",
        json.dumps(rep, indent=2, ensure_ascii=False),
        input_paths=[args.before, args.after],
        purpose="qa_diff_report",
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
    """Unified v3.2.0 governed footprint placement (`--no-rollback` permanently removed)."""
    rep = governed_place_footprint_v320(
        target_pcb=args.pcb,
        ref=args.ref,
        x=args.x,
        y=args.y,
        dx=args.dx,
        dy=args.dy,
        rot=args.rot,
        output_pcb=args.out,
        mech_spec=args.mech_spec,
        target_manifest_path=args.target_manifest,
        auth_manifest_path=args.auth_manifest,
        trusted_baseline_path=args.trusted_baseline,
        replay_ledger_path=args.replay_ledger,
        explicit_lib_root=args.lib_root,
        dry_run=args.dry_run,
        isolated_test_mode=args.isolated_test_mode,
        isolated_test_trust_root=args.isolated_test_trust_root,
        platform_admission_path=args.platform_admission,
        formal_target_clearance_path=args.formal_target_clearance,
        isolated_test_qa_trust_root=args.isolated_test_qa_trust_root,
        replay_checkpoint_path=args.replay_checkpoint,
    )
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return int(rep.get("exit_code", 1))


def cmd_route_region(args: argparse.Namespace) -> int:
    """Unified v3.2.3 governed region routing (isolated stage -> v3 patch -> 8-gate atomic commit)."""
    region = tuple(float(v) for v in args.region.split(","))
    target_nets = {x.strip() for x in args.nets.split(",") if x.strip()} if args.nets else None
    exclude_nets = {x.strip() for x in args.exclude_nets.split(",") if x.strip()} if args.exclude_nets else None
    gnd_zones = [l.strip() for l in args.add_gnd_zones.split(",") if l.strip()] if args.add_gnd_zones else None

    if args.report:
        ok_r, err_r, det_r = htc.validate_auxiliary_output_path(
            args.report,
            input_paths=[args.input, args.output, args.target_manifest, args.auth_manifest, args.trusted_baseline, args.replay_ledger, args.platform_admission, args.formal_target_clearance],
            isolated_test_mode=args.isolated_test_mode,
            purpose="route_region_report",
        )
        if not ok_r:
            print(json.dumps({"status": "FAIL", "exit_code": 1, "engine_version": htc.ENGINE_VERSION, "failure_code": err_r, "detail": det_r}, indent=2, ensure_ascii=False))
            return 1

    rep = governed_route_region_v320(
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
        target_manifest_path=args.target_manifest,
        auth_manifest_path=args.auth_manifest,
        trusted_baseline_path=args.trusted_baseline,
        replay_ledger_path=args.replay_ledger,
        explicit_lib_root=args.lib_root,
        dry_run=args.dry_run,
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
            input_paths=[args.input, args.output, args.target_manifest, args.auth_manifest, args.trusted_baseline, args.replay_ledger, args.platform_admission, args.formal_target_clearance],
            isolated_test_mode=args.isolated_test_mode,
            purpose="route_region_report",
        )
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return int(rep.get("exit_code", 1))


def cmd_edit_sch(args: argparse.Namespace) -> int:
    """Unified v3.2.3 governed schematic edit with Ed25519 auth, KiCad 9 ERC & PCB parity gate."""
    rep = governed_edit_schematic_v320(
        target_sch=args.sch,
        rename_label=args.rename_label,
        output_sch=args.out,
        target_manifest_path=args.target_manifest,
        auth_manifest_path=args.auth_manifest,
        trusted_baseline_path=args.trusted_baseline,
        replay_ledger_path=args.replay_ledger,
        explicit_lib_root=args.lib_root,
        dry_run=args.dry_run,
        isolated_test_mode=args.isolated_test_mode,
        isolated_test_trust_root=args.isolated_test_trust_root,
        platform_admission_path=args.platform_admission,
        formal_target_clearance_path=args.formal_target_clearance,
        isolated_test_qa_trust_root=args.isolated_test_qa_trust_root,
        replay_checkpoint_path=args.replay_checkpoint,
    )
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return int(rep.get("exit_code", 1))


def cmd_export_patch(args: argparse.Namespace) -> int:
    reg = tuple(float(v) for v in args.region.split(",")) if args.region else None
    try:
        res = export_patch(args.before, args.after, args.out, args.name, reg)
    except PermissionError as exc:
        print(json.dumps({"status": "FAIL", "exit_code": 1, "engine_version": htc.ENGINE_VERSION, "failure_code": "AUX_OUTPUT_WRITE_REJECTED", "detail": str(exc)}, indent=2, ensure_ascii=False))
        return 1
    print(json.dumps(res["summary"], indent=2))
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

    def _add_v320_auth_flags(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--target-manifest", "--manifest", dest="target_manifest", type=Path, required=True)
        sp.add_argument("--auth-manifest", "--whitelist", dest="auth_manifest", type=Path, default=None)
        sp.add_argument("--trusted-baseline", dest="trusted_baseline", type=Path, default=None)
        sp.add_argument("--platform-admission", dest="platform_admission", type=Path, default=None)
        sp.add_argument("--formal-target-clearance", dest="formal_target_clearance", type=Path, default=None)
        sp.add_argument("--replay-ledger", dest="replay_ledger", type=Path, default=None)
        sp.add_argument("--replay-checkpoint", dest="replay_checkpoint", type=Path, default=None)
        sp.add_argument("--lib-root", type=Path, default=None)
        sp.add_argument("--isolated-test-mode", action="store_true")
        sp.add_argument("--isolated-test-trust-root", dest="isolated_test_trust_root", type=Path, default=None)
        sp.add_argument("--isolated-test-qa-trust-root", dest="isolated_test_qa_trust_root", type=Path, default=None)

    p = sub.add_parser("place", help="Governed v3.2.0 footprint placement (`--no-rollback` removed)")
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
    _add_v320_auth_flags(p)
    p.set_defaults(func=cmd_place)

    p = sub.add_parser("route-region", help="Governed v3.2.0 isolated region routing with 8-gate atomic commit")
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, default=None)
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
    p.add_argument("--dry-run", action="store_true")
    _add_v320_auth_flags(p)
    p.set_defaults(func=cmd_route_region)

    p = sub.add_parser("export-patch")
    p.add_argument("--before", type=Path, required=True)
    p.add_argument("--after", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--name", default="halo_eda_patch")
    p.add_argument("--region", default=None)
    p.set_defaults(func=cmd_export_patch)

    p = sub.add_parser("apply-patch", help="Governed v3.2.0 atomic patch apply")
    p.add_argument("--target", "--pcb", dest="target", type=Path, required=True)
    p.add_argument("--patch", type=Path, required=True)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--nets", default=None)
    p.add_argument("--dry-run", action="store_true")
    _add_v320_auth_flags(p)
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
                replay_ledger_path=a.replay_ledger,
                isolated_test_mode=a.isolated_test_mode,
                isolated_test_trust_root=a.isolated_test_trust_root,
                platform_admission_path=a.platform_admission,
                formal_target_clearance_path=a.formal_target_clearance,
                isolated_test_qa_trust_root=a.isolated_test_qa_trust_root,
                replay_checkpoint_path=a.replay_checkpoint,
            )
        )
    ))

    p = sub.add_parser("edit-sch", help="Governed v3.2.0 schematic edit with Ed25519 auth, ERC & parity gates")
    p.add_argument("sch", type=Path)
    p.add_argument("--rename-label", default=None, help="OLD=NEW")
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    _add_v320_auth_flags(p)
    p.set_defaults(func=cmd_edit_sch)

    return ap


def main() -> int:
    ap = build_parser()
    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
